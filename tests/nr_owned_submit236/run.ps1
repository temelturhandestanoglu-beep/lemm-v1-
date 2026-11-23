param(
    [string]$SourceRoot = (Resolve-Path "$PSScriptRoot/../..").Path,
    [Parameter(Mandatory=$true)][string]$OutDirectory,
    [string]$BaselineRoot = "",
    [switch]$ExpectRegression
)
$ErrorActionPreference = 'Stop'
$fixture = $PSScriptRoot
$out = [IO.Path]::GetFullPath($OutDirectory)
New-Item -ItemType Directory -Force -Path $out | Out-Null
$cases = @('allocation-cmd','allocation-post','allocation-second','exception-scopes',
    'reject-bound-single','reject-bound-mixed','reject-unbound-single','reject-unbound-mixed',
    'reject-null-bound-single','reject-null-bound-mixed','reject-null-unbound-single','reject-null-unbound-mixed',
    'native-bound','native-unbound','expanded-game')
$controls = @('exception-scopes','expanded-game')
$golden = [byte[]](0x13,0x47,0xA9,0x01,0xF0,0x5C,0x21,0x82,0xBE,0x76,0x0D,0xE3,0x99,0x24,0x68,0xDB)

function Run-Snapshot([string]$repo,[string]$label,[bool]$red) {
    $dir = Join-Path $out $label
    if(Test-Path $dir){throw "Refusing reused evidence directory $dir"}
    & python "$fixture/prepare.py" --repo $repo --out $dir | Write-Host
    if($LASTEXITCODE){throw "Snapshot preparation failed"}
    Push-Location $dir
    try {
        & cl /nologo /std:c++20 /EHsc /MD /O2 /DUNICODE /D_UNICODE "/I$dir" "/I$dir/OptiScaler" "/I$dir/OptiScaler/include" owned_submit.cpp /Fe:owned_submit.exe /link d3d12.lib dxgi.lib dxguid.lib advapi32.lib OptiScaler/library/detours/detours.lib > build.log 2>&1
        if($LASTEXITCODE){Get-Content build.log;throw "Native fixture compilation failed"}
        $results = @()
        foreach($case in $cases) {
            $caseDir = Join-Path $dir $case
            New-Item -ItemType Directory -Path $caseDir | Out-Null
            $process = Start-Process -FilePath "$dir/owned_submit.exe" -ArgumentList $case -WorkingDirectory $caseDir -PassThru -NoNewWindow -RedirectStandardOutput "$dir/$case.out" -RedirectStandardError "$dir/$case.err"
            if(!$process.WaitForExit(60000)){$process.Kill();throw "Timeout: $case"}
            $process.WaitForExit()
            $stdout = Get-Content -Raw "$dir/$case.out"
            $stderr = Get-Content -Raw "$dir/$case.err"
            Write-Host $stdout
            Write-Host $stderr
            $expected = if($red -and $case -notin $controls){42}else{0}
            $passed = $process.ExitCode -eq $expected
            if($expected -eq 0){$passed = $passed -and $stdout -match "(?m)^PASS $case\r?$" -and $stdout -match '(?m)^debug-errors=0\r?$'}
            else {
                $passed = $passed -and $stderr -match "(?m)^REGRESSION ${case}:" -and $stdout -match '(?m)^debug-errors=0\r?$'
                if($case.StartsWith('allocation-')) {
                    $passed = $passed -and $stdout -match '(?m)^owned-logical=1 suppression=0\r?$' -and $stderr -match 'owned allocation became CommandListProxy'
                } elseif($case.StartsWith('reject-')) {
                    $passed = $passed -and $stdout -match '(?m)^accepted=1\r?$' -and $stderr -match 'ExecuteOwned forwarded a logical or mixed batch'
                    $counts = if($case.Contains('unbound')){'raw=0 virtual=1 native=0 unsafe=1'}else{'raw=1 virtual=0 native=0 unsafe=1'}
                    $passed = $passed -and $stdout -match "(?m)^$counts\r?$"
                } else {
                    $passed = $passed -and $stdout -match '(?m)^native-owned-logical=1\r?$' -and $stderr -match 'native copy received a proxied owner list'
                }
            }
            $readbackHash = $null
            $readback = Join-Path $caseDir 'readback.bin'
            if($expected -eq 0 -and $case -in @('native-bound','native-unbound','expanded-game')) {
                if(!(Test-Path $readback)){$passed=$false}
                else {
                    $bytes = [IO.File]::ReadAllBytes($readback)
                    if($bytes.Length -ne 4096){$passed=$false}
                    for($i=0;$i -lt $bytes.Length;$i++){if($bytes[$i] -ne $golden[$i % 16]){$passed=$false;break}}
                    $readbackHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $readback).Hash.ToLowerInvariant()
                }
            }
            $results += [pscustomobject]@{case=$case;exit=$process.ExitCode;expected_exit=$expected;passed=$passed;stdout=$stdout;stderr=$stderr;readback_sha256=$readbackHash}
        }
        $summary = [pscustomobject]@{schema='nr-owned-submit-native-results-1';label=$label;expected_regression=$red;windows_executed=$true;real_proxy_executed=$true;vendor_host_executed=$false;results=$results}
        $summary | ConvertTo-Json -Depth 6 | Set-Content -Encoding utf8 results.json
        if(($results | Where-Object {!$_.passed}).Count){throw "Unexpected native regression results: $label"}
        return $summary
    } finally {Pop-Location}
}
$runs=@()
if($BaselineRoot){$runs += Run-Snapshot ([IO.Path]::GetFullPath($BaselineRoot)) 'baseline' $true}
$label = if($ExpectRegression){'baseline'}else{'fixed'}
$runs += Run-Snapshot ([IO.Path]::GetFullPath($SourceRoot)) $label ([bool]$ExpectRegression)
$runs | ConvertTo-Json -Depth 8 | Set-Content -Encoding utf8 (Join-Path $out 'comparison.json')
