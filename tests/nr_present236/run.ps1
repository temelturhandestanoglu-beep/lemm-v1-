param(
    [string]$SourceRoot = (Resolve-Path "$PSScriptRoot/../..").Path,
    [Parameter(Mandatory=$true)][string]$HostDll,
    [Parameter(Mandatory=$true)][string]$OutDirectory,
    [ValidateRange(15,60)][int]$TimeoutSeconds = 40,
    [switch]$BaselineOnly
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$fixture = $PSScriptRoot
$out = [IO.Path]::GetFullPath($OutDirectory)
if (Test-Path -LiteralPath $out) { throw "Refusing reused evidence directory $out" }
New-Item -ItemType Directory -Path $out | Out-Null
$source = Get-Item -LiteralPath $HostDll
if ($source.Length -ne 15724544 -or
    (Get-FileHash -Algorithm SHA256 -LiteralPath $source.FullName).Hash.ToLowerInvariant() -cne
    '2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89') {
    throw 'Host input is not exact NeuralHub v0.10.0-pre.1'
}
$runtime = Join-Path $out 'runtime'
New-Item -ItemType Directory -Path $runtime | Out-Null
$hostCopy = Join-Path $runtime 'neuralhub_host.dll'
Copy-Item -LiteralPath $source.FullName -Destination $hostCopy
if (-not (Get-Command cl.exe -ErrorAction SilentlyContinue)) {
    $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
    $install = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if (-not $install) { throw 'Visual Studio x64 tools were not found' }
    Import-Module (Join-Path $install 'Common7/Tools/Microsoft.VisualStudio.DevShell.dll')
    Enter-VsDevShell -VsInstallPath $install -SkipAutomaticLocation -DevCmdArguments '-arch=x64 -host_arch=x64' | Out-Null
}
if ($env:VSCMD_ARG_TGT_ARCH -ne 'x64') { throw 'The native regression requires x64 MSVC' }

function Run-Snapshot([string]$label, [bool]$baseline) {
    $dir = Join-Path $out $label
    $prepare = @("$fixture/prepare.py", '--repo', $SourceRoot, '--out', $dir)
    if ($baseline) { $prepare += '--baseline' }
    & python @prepare | Write-Host
    if ($LASTEXITCODE) { throw "Snapshot preparation failed: $label" }
    Push-Location $dir
    try {
        $flags = @('/nologo','/std:c++20','/EHsc','/utf-8','/O2','/MT','/DUNICODE','/D_UNICODE',"/I$dir","/I$dir/OptiScaler")
        & rc /nologo /fo carrier.res carrier.rc > resource-build.log 2>&1
        if ($LASTEXITCODE) { Get-Content resource-build.log; throw 'Carrier version resource build failed' }
        & cl @flags /LD OptiScaler/dlssnr/transport/DanielNrFfxIdentity.cpp carrier.res /Fe:amd_fidelityfx_dx12.dll /link d3d12.lib dxgi.lib dxguid.lib > carrier-build.log 2>&1
        if ($LASTEXITCODE) { Get-Content carrier-build.log; throw 'Production carrier compilation failed' }
        & cl @flags probe.cpp OptiScaler/framegen/nvngx/DanielSwapchainInterop.cpp OptiScaler/framegen/nvngx/DanielHostScope.cpp OptiScaler/dlssnr/backend/Selector.cpp /Fe:probe.exe /link d3d12.lib dxgi.lib dxguid.lib user32.lib dbghelp.lib > build.log 2>&1
        if ($LASTEXITCODE) { Get-Content build.log; throw 'Native present fixture compilation failed' }
        $results = @()
        foreach ($case in @('nr-only','daniel-fg','neither')) {
            $caseDir = Join-Path $dir $case
            New-Item -ItemType Directory -Path $caseDir | Out-Null
            $start = [Diagnostics.ProcessStartInfo]::new()
            $start.FileName = Join-Path $dir 'probe.exe'
            $start.WorkingDirectory = $caseDir
            $start.UseShellExecute = $false
            $start.RedirectStandardOutput = $true
            $start.RedirectStandardError = $true
            $start.CreateNoWindow = $true
            foreach ($argument in @($case, $hostCopy, (Join-Path $dir 'amd_fidelityfx_dx12.dll'), $caseDir)) {
                $start.ArgumentList.Add($argument)
            }
            $process = [Diagnostics.Process]::new()
            $process.StartInfo = $start
            if (-not $process.Start()) { throw "Could not start $label/$case" }
            $stdoutTask = $process.StandardOutput.ReadToEndAsync()
            $stderrTask = $process.StandardError.ReadToEndAsync()
            $finished = $process.WaitForExit($TimeoutSeconds * 1000)
            $dumped = $false
            if (-not $finished) {
                # Separate bounded helper: it calls only DbgHelp, never the host.
                $dumpInfo = [Diagnostics.ProcessStartInfo]::new()
                $dumpInfo.FileName = Join-Path $dir 'probe.exe'
                $dumpInfo.UseShellExecute = $false
                foreach ($argument in @('--dump-pid', "$($process.Id)", (Join-Path $caseDir 'timeout.dmp'))) {
                    $dumpInfo.ArgumentList.Add($argument)
                }
                $dumper = [Diagnostics.Process]::Start($dumpInfo)
                if (-not $dumper.WaitForExit(5000)) { $dumper.Kill($true); $dumper.WaitForExit() }
                $dumped = $dumper.ExitCode -eq 0
                $process.Kill($true)
                $process.WaitForExit()
            }
            $stdout = $stdoutTask.GetAwaiter().GetResult()
            $stderr = $stderrTask.GetAwaiter().GetResult()
            $stdout | Set-Content -LiteralPath (Join-Path $caseDir 'stdout.log') -Encoding utf8
            $stderr | Set-Content -LiteralPath (Join-Path $caseDir 'stderr.log') -Encoding utf8
            Write-Host "CASE $label/$case exit=$($process.ExitCode) completed=$finished"
            Write-Host $stdout
            Write-Host $stderr
            $hostLog = Join-Path $caseDir 'neuralhub.log'
            if (Test-Path -LiteralPath $hostLog) { Get-Content -LiteralPath $hostLog | Write-Host }
            $expected = if ($baseline -and $case -eq 'nr-only') {42} else {0}
            $passed = $finished -and $process.ExitCode -eq $expected
            if ($expected -eq 42) {
                $passed = $passed -and $stderr -match '(?m)^REGRESSION nr-only: launch-selected NR lost native creation queue; actual host ignored Present\r?$' -and
                    $stdout -match 'host-device=1 host-queue-resolved=0 ignored=1 downstream-init=0'
            } elseif ($case -eq 'neither') {
                $passed = $passed -and $stdout -match '(?m)^PASS neither native GetDevice unchanged; host not started\r?$'
            } else {
                $passed = $passed -and $stdout -match "(?m)^PASS $case actual host queue discovery and downstream initialization; no inference claim\r?$" -and
                    $stdout -match 'host-device=1 host-queue-resolved=1 ignored=0 downstream-init=1'
            }
            $results += [pscustomobject]@{
                case=$case; exit=$process.ExitCode; expected_exit=$expected; completed=$finished;
                timed_out_dump_written=$dumped; passed=$passed; stdout=$stdout; stderr=$stderr
            }
        }
        $summary = [pscustomobject]@{
            schema='nr-present-native-results-1'; label=$label; baseline=$baseline;
            windows_executed=$true; exact_vendor_host_executed=$true; real_native_warp=$true;
            production_interop_unmodified=$true; inference_verified=$false; full_game_verified=$false;
            host_sha256='2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89'; results=$results
        }
        $summary | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath results.json -Encoding utf8
        $failures = @($results | Where-Object {-not $_.passed})
        if ($failures.Count) { throw "Unexpected native present result: $label ($($failures.case -join ', '))" }
        return $summary
    } finally { Pop-Location }
}
$runs = @()
$runs += Run-Snapshot 'baseline' $true
if (-not $BaselineOnly) { $runs += Run-Snapshot 'fixed' $false }
$runs | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $out 'comparison.json') -Encoding utf8

