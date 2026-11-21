param([Parameter(Mandatory=$true)][ValidateSet('prepare','probes','smoke','soak','export')][string]$Phase)
$ErrorActionPreference = 'Stop'
$repo = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$native = Join-Path $repo 'ci/game-simulation'
$out = Join-Path $env:RUNNER_TEMP 'lemmylevni-21-native'
$build = Join-Path $out 'build'
function Sha([string]$path) { (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() }
function WriteJson([string]$path,$value) {
    [IO.File]::WriteAllText($path, (ConvertTo-Json -InputObject $value -Depth 20))
}
function Invoke-R7Python([string[]]$argv) {
    $pythonApplication = Get-Command python.exe -CommandType Application | Select-Object -First 1
    & $pythonApplication.Source -B @argv
    if ($LASTEXITCODE -ne 0) { throw "Python command failed: $($argv -join ' ')" }
}
function Build([string]$name,[string[]]$argv) {
    WriteJson (Join-Path $out "$name-command.json") $argv
    $log = @(& cl.exe @argv 2>&1)
    $code = $LASTEXITCODE
    [IO.File]::WriteAllLines((Join-Path $out "$name.log"), [string[]]$log)
    if ($code -ne 0) { $log | Write-Host; throw "$name failed $code" }
}
if ($Phase -eq 'export') {
    if (Test-Path -LiteralPath $out) { Invoke-R7Python @((Join-Path $PSScriptRoot 'emit_evidence.py'), '--root', $out) }
    exit 0
}
if (-not $IsWindows) { throw 'Native Windows is required' }
if ($Phase -eq 'prepare') {
    if (Test-Path -LiteralPath $out) { throw '2.1 evidence directory already exists' }
    $null = New-Item -ItemType Directory -Path $build
    $pin = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'source-pin.json') -Raw | ConvertFrom-Json
    if ($pin.production -ne 'eb013cee3ed9aafc044c56f6ae94d079b497654b' -or
        $pin.productionTree -ne '14af5e7e3b209d8a16b6ae061f963ce84d26ab6b' -or
        $pin.ciBase -ne '5c387b7cf2886889283a128d6db16fbd41ff0275') { throw '2.1 source lineage' }
    foreach ($entry in $pin.files.PSObject.Properties) {
        $file = Join-Path $repo $entry.Name
        if ((Get-Item -LiteralPath $file).Length -ne $entry.Value.bytes -or
            (Sha $file) -ne $entry.Value.sha256) { throw "2.1 source identity mismatch: $($entry.Name)" }
    }
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'source-pin.json') -Destination $out
    Copy-Item -LiteralPath (Join-Path $native 'source-manifest.json') -Destination (Join-Path $out 'production-manifest.json')
    Invoke-R7Python @((Join-Path $repo 'ci/game-simulation-tools/check_payload.py'), '--root', $native,
             '--manifest', (Join-Path $repo 'ci/game-simulation-tools/payload-manifest.json'))
    Invoke-R7Python @((Join-Path $native 'test_oracle.py'))
    Invoke-R7Python @((Join-Path $repo 'ci/lifecycle-churn/verify.py'), '--self-test')
    Invoke-R7Python @((Join-Path $PSScriptRoot 'test_oracle.py'))
    Invoke-R7Python @((Join-Path $repo 'ci/native21/pending-gpu/test_oracle.py'))
    $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
    $vs = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if (-not $vs) { throw 'MSVC unavailable' }
    & (Join-Path $vs 'Common7/Tools/Launch-VsDevShell.ps1') -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
    $compiler = (Get-Command cl.exe).Source
    WriteJson (Join-Path $out 'build.json') ([ordered]@{
        compiler=$compiler; compilerVersion=(Get-Item $compiler).VersionInfo.ProductVersion;
        sdk=$env:WindowsSDKVersion; vc=$env:VCToolsVersion; runnerImage=$env:ImageVersion;
        os=[Environment]::OSVersion.VersionString; workflowCommit=$env:GITHUB_SHA; workflowRun=$env:GITHUB_RUN_ID;
        repository=$env:GITHUB_REPOSITORY; serverUrl=$env:GITHUB_SERVER_URL;
        productionRepository='temelturhandestanoglu-beep/lemm-v1-';
        production=$pin.production; privateHost=$false; physicalGpu=$false
    })
    $common = @('/nologo','/std:c++20','/O2','/W4','/EHsc','/MD','/utf-8','/DUSE_LOCAL_MUTEX')
    foreach ($dir in @('shim','production/OptiScaler/framegen/nvngx','production/OptiScaler','production/external/nvngx_dlss_sdk','.')) {
        $common += '/I' + (Join-Path $native $dir)
    }
    Push-Location $build
    try {
        Build 'caller-build' ($common + @('/LD',(Join-Path $native 'caller_fixture.cpp'),'/Fegame-caller.dll'))
        $sources = @((Join-Path $PSScriptRoot 'churn.cpp'))
        $sources += @('backend.cpp','seams.cpp','runtime_identity.cpp',
            'production/OptiScaler/framegen/nvngx/Nvngx_Daniel.cpp',
            'production/OptiScaler/framegen/nvngx/DanielSwapchainInterop.cpp') | ForEach-Object { Join-Path $native $_ }
        Build 'driver-build' ($common + $sources + @('/Fegame.exe','/link','d3d12.lib','dxgi.lib','dxguid.lib','user32.lib'))
        $probes = Join-Path $repo 'ci/native21'
        $probeCommon = @('/nologo','/std:c++20','/O2','/W4','/EHsc','/MD','/utf-8')
        Build 'nonblocking-build' ($probeCommon + @((Join-Path $probes 'nonblocking/nonblocking_present21.cpp'),'/Fenonblocking.exe'))
        Build 'pending-gpu-build' ($probeCommon + @(('/I'+(Join-Path $probes 'pending-gpu')),(Join-Path $probes 'pending-gpu/probe.cpp'),'/Fepending-gpu.exe','/link','d3d12.lib','dxgi.lib','dxguid.lib','user32.lib'))
    } finally { Pop-Location }
    $binaries = @{}
    foreach ($name in @('game.exe','game-caller.dll','nonblocking.exe','pending-gpu.exe')) {
        $file = Join-Path $build $name
        $binaries[$name] = @{bytes=(Get-Item $file).Length; sha256=(Sha $file)}
    }
    WriteJson (Join-Path $out 'binary-receipts.json') $binaries
    Write-Host '2.1 source seals, inherited oracles and native builds passed'
    exit 0
}
if ($Phase -eq 'probes') {
    Invoke-R7Python @((Join-Path $repo 'ci/native21/run_probes.py'), '--repo', $repo, '--out', $out)
    exit 0
}
$caseDir = Join-Path $out $Phase
if (Test-Path -LiteralPath $caseDir) { throw '2.1 case evidence already exists' }
$null = New-Item -ItemType Directory -Path $caseDir
$events = Join-Path $caseDir "$Phase.jsonl"
$proc = [Diagnostics.Process]::new()
$proc.StartInfo.FileName = Join-Path $build 'game.exe'
$proc.StartInfo.WorkingDirectory = $build
$proc.StartInfo.UseShellExecute = $false
$proc.StartInfo.RedirectStandardError = $true
$proc.StartInfo.RedirectStandardOutput = $true
foreach ($arg in @('--mode',$Phase,'--out',$events)) { $proc.StartInfo.ArgumentList.Add($arg) }
$limit = if ($Phase -eq 'soak') { 420000 } else { 180000 }
$timer = [Diagnostics.Stopwatch]::StartNew()
$null = $proc.Start()
$childId = $proc.Id
$errors = $proc.StandardError.ReadToEndAsync()
$stdout = $proc.StandardOutput.ReadToEndAsync()
$finished = $proc.WaitForExit($limit)
if (-not $finished) { $proc.Kill($true); $proc.WaitForExit() }
$code = $proc.ExitCode
$timer.Stop()
$stderrText = $errors.GetAwaiter().GetResult()
[IO.File]::WriteAllText((Join-Path $caseDir "$Phase.stderr.log"), $stderrText)
[IO.File]::WriteAllText((Join-Path $caseDir "$Phase.stdout.log"), $stdout.GetAwaiter().GetResult())
$proc.Dispose()
WriteJson (Join-Path $caseDir 'process.json') ([ordered]@{
    schema=1; mode=$Phase; pid=$childId; exit=$code; timeout=(-not $finished);
    elapsedMs=$timer.ElapsedMilliseconds; limitMs=$limit; realWindows=$true; warp=$true;
    privateHost=$false; actualGame=$false; physicalGpu=$false
})
Write-Host "2.1 $Phase exit=$code timeout=$(-not $finished) elapsedMs=$($timer.ElapsedMilliseconds)"
if (-not $finished -or $code -ne 0) {
    $stderrText | Write-Host
    throw "2.1 native $Phase failed"
}
Invoke-R7Python @((Join-Path $PSScriptRoot 'verify.py'), '--events', $events, '--mode', $Phase,
         '--record', (Join-Path $caseDir 'verification.json'))
