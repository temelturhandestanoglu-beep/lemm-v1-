param(
    [Parameter(Mandatory=$true)][string]$OutDir,
    [Parameter(Mandatory=$true)][ValidateSet('smoke','soak')][string]$Profile
)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$OutDir = [IO.Path]::GetFullPath($OutDir)
if (Test-Path -LiteralPath $OutDir) {
    if (@(Get-ChildItem -LiteralPath $OutDir -Force).Count) { throw "Output must be empty: $OutDir" }
} else { $null = New-Item -ItemType Directory -Path $OutDir }
function WriteJson($name,$value) {
    [IO.File]::WriteAllText((Join-Path $OutDir $name), (ConvertTo-Json -InputObject $value -Depth 10))
}
function Sha($path) { (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() }
$caseNames = if ($Profile -eq 'soak') { @('soak') } else { @('early','injected','game') }
$summary = [ordered]@{ schema=1; profile=$Profile; cases=@(); files=@{}; binaries=@{}; pass=$false }
function Build($name,[string[]]$argv) {
    WriteJson "$name-command.json" $argv
    $log = @(& cl.exe @argv 2>&1)
    $code = $LASTEXITCODE
    [IO.File]::WriteAllLines((Join-Path $OutDir "$name.log"), [string[]]$log)
    if ($code -ne 0) { $log | Write-Host; throw "$name failed $code" }
}
try {
    if (-not $IsWindows) { throw 'Native Windows is required' }
    $manifest = Get-Content -LiteralPath (Join-Path $root 'source-manifest.json') -Raw | ConvertFrom-Json
    if ($manifest.revision -ne '0682aaf702b94386e37fbe94720b37cd69c7f7ad' -or
        $manifest.tree -ne 'f644d8640f68550d35feaeda20dc6502c3995261') { throw 'Production identity' }
    foreach ($p in $manifest.production) {
        if ((Sha (Join-Path $root $p.output)) -ne $p.sha256) { throw "Production source mismatch $($p.output)" }
    }
    foreach ($p in $manifest.fixture_sha256.PSObject.Properties) {
        if ((Sha (Join-Path $root $p.Name)) -ne $p.Value) { throw "Fixture source mismatch $($p.Name)" }
    }
    Copy-Item -LiteralPath (Join-Path $root 'source-manifest.json') -Destination $OutDir
    $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
    $vs = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if (-not $vs) { throw 'MSVC unavailable' }
    & (Join-Path $vs 'Common7/Tools/Launch-VsDevShell.ps1') -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
    $compiler = (Get-Command cl.exe).Source
    WriteJson 'build.json' ([ordered]@{compiler=$compiler; version=(Get-Item $compiler).VersionInfo.ProductVersion;
        sdk=$env:WindowsSDKVersion; vc=$env:VCToolsVersion; runner=$env:ImageVersion; os=[Environment]::OSVersion.VersionString;
        workflowCommit=$env:GITHUB_SHA; workflowRun=$env:GITHUB_RUN_ID; production=$manifest.revision})
    $fg = Join-Path $root 'production/OptiScaler/framegen/nvngx'
    $argsCommon = @('/nologo','/std:c++20','/O2','/W4','/EHsc','/MD','/utf-8','/DUSE_LOCAL_MUTEX')
    foreach ($dir in @('shim','production/OptiScaler/framegen/nvngx','production/OptiScaler','production/external/nvngx_dlss_sdk','.')) {
        $argsCommon += '/I' + (Join-Path $root $dir)
    }
    # Both PE images stay in this machine-local working directory. Export hashes and text evidence.
    Push-Location $OutDir
    try {
        Build 'caller-build' ($argsCommon + @('/LD',(Join-Path $root 'caller_fixture.cpp'),'/Fegame-caller.dll'))
        $sources = @('driver.cpp','backend.cpp','seams.cpp','runtime_identity.cpp') | ForEach-Object { Join-Path $root $_ }
        Build 'driver-build' ($argsCommon + $sources + @((Join-Path $fg 'Nvngx_Daniel.cpp'),
            (Join-Path $fg 'DanielSwapchainInterop.cpp'),'/Fegame.exe','/link','d3d12.lib','dxgi.lib','dxguid.lib','user32.lib'))
    } finally { Pop-Location }
    foreach ($binary in @('game.exe','game-caller.dll')) {
        $path = Join-Path $OutDir $binary
        $summary.binaries[$binary] = @{sha256=(Sha $path); bytes=(Get-Item $path).Length}
    }
    $budget = [Diagnostics.Stopwatch]::StartNew()
    foreach ($case in $caseNames) {
        $limit = if ($Profile -eq 'soak') {420000} else {[Math]::Min(120000,300000-$budget.ElapsedMilliseconds)}
        if ($limit -le 0) { throw 'smoke total budget exceeded' }
        $proc = [Diagnostics.Process]::new()
        $proc.StartInfo.FileName = Join-Path $OutDir 'game.exe'
        $proc.StartInfo.WorkingDirectory = $OutDir
        $proc.StartInfo.UseShellExecute = $false
        $proc.StartInfo.RedirectStandardError = $true
        foreach ($arg in @('--case',$case,'--out',(Join-Path $OutDir "$case.jsonl"))) { $proc.StartInfo.ArgumentList.Add($arg) }
        if ($case -eq 'soak') {
            $proc.StartInfo.ArgumentList.Add('--seconds'); $proc.StartInfo.ArgumentList.Add('300')
        }
        $null = $proc.Start()
        $childId = $proc.Id
        $errorText = $proc.StandardError.ReadToEndAsync()
        $finished = $proc.WaitForExit([int]$limit)
        if (-not $finished) { $proc.Kill($true); $proc.WaitForExit() }
        $code = $proc.ExitCode
        $proc.Dispose()
        $stderr = $errorText.GetAwaiter().GetResult()
        [IO.File]::WriteAllText((Join-Path $OutDir "$case.stderr.log"), $stderr)
        $summary.cases += @{name=$case; exit=$code; timeout=(-not $finished); pid=$childId}
        Write-Host "$case exit=$code timeout=$(-not $finished)"
        if (-not $finished -or $code -ne 0) { throw "$case failed: $stderr" }
    }
    $summary.pass = $true
} catch {
    $summary.error = $_.Exception.Message
    Write-Host $summary.error
} finally {
    foreach ($file in (Get-ChildItem -LiteralPath $OutDir -File | Where-Object { $_.Extension -in '.json','.jsonl','.ppm','.log' -and $_.Name -ne 'evidence.json' })) {
        $summary.files[$file.Name] = @{sha256=(Sha $file.FullName); bytes=$file.Length}
    }
    WriteJson 'evidence.json' $summary
}
if (-not $summary.pass) { exit 1 }
