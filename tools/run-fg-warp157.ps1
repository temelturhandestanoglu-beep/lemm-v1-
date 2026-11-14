[CmdletBinding()]
param(
    [Alias("Out")][string]$OutDir = "",
    [string]$ProductSource = "",
    [string]$CandidateShader = "",
    [switch]$EnableGraphicsTools
)
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
if (-not $OutDir) { $OutDir = Join-Path $repo "evidence157/warp" }
if (-not $ProductSource) { $ProductSource = Join-Path $repo "OptiScaler/dlssnr/amd/LegacyFsrStage.cpp" }
$OutDir = [IO.Path]::GetFullPath($OutDir)
[IO.Directory]::CreateDirectory($OutDir) | Out-Null
$utf8 = New-Object Text.UTF8Encoding($false)
function Write-Utf8([string]$Path, [string]$Content) { [IO.File]::WriteAllText($Path, $Content, $utf8) }
function Sha256-Text([string]$Text) {
    $hash = [Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($hash.ComputeHash($utf8.GetBytes($Text)))).Replace("-", "").ToLowerInvariant() }
    finally { $hash.Dispose() }
}
try {
    if ($EnableGraphicsTools) {
        $cap = Get-WindowsCapability -Online -Name "Tools.Graphics.DirectX*" | Select-Object -First 1
        if ($cap -and $cap.State -ne "Installed") {
            # Optional Windows feature only; no third-party runtime downloads.
            Add-WindowsCapability -Online -Name $cap.Name | Out-Null
        }
    }
    if (-not (Get-Command cl.exe -ErrorAction SilentlyContinue)) {
        $vswhere = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio/Installer/vswhere.exe"
        if (-not (Test-Path $vswhere)) { throw "MSVC cl.exe unavailable and vswhere.exe was not found." }
        $installation = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
        if (-not $installation) { throw "No installed MSVC x64 tools found." }
        $devcmd = Join-Path $installation "Common7/Tools/VsDevCmd.bat"
        # Import environment values only; never print the developer environment.
        $lines = & $env:ComSpec /d /s /c "`"`"$devcmd`" -no_logo -arch=x64 >nul && set`""
        foreach ($line in $lines) { if ($line -match '^([^=]+)=(.*)$') { [Environment]::SetEnvironmentVariable($matches[1], $matches[2], "Process") } }
    }
    $source = [IO.File]::ReadAllText($ProductSource)
    $guideStart = $source.IndexOf('bool GuideResources(')
    if ($guideStart -lt 0) { throw "Production GuideResources function not found." }
    $guide = $source.Substring($guideStart)
    $shaderMatch = [regex]::Match($guide, '(?s)const char\* cs\s*=\s*R"shader\((.*?)\)shader";')
    if (-not $shaderMatch.Success) { throw "Exact production raw shader region not found; refusing to test a substitute." }
    $shader = $shaderMatch.Groups[1].Value
    $shaderFile = Join-Path $OutDir "production-exact.hlsl"
    Write-Utf8 $shaderFile $shader
    $fixtureDir = Join-Path $repo "tests/fg_surface_warp157"
    $baseline = Join-Path $fixtureDir "baseline.hlsl"
    $baselineMeta = Get-Content (Join-Path $fixtureDir "baseline-source.json") -Raw | ConvertFrom-Json
    $baselineText = [IO.File]::ReadAllText($baseline)
    if ((Sha256-Text $baselineText) -ne $baselineMeta.shader_sha256) { throw "Pinned preservation-control shader hash mismatch." }
    $manifest = [ordered]@{
        source_path = $ProductSource
        source_sha256 = (Get-FileHash -LiteralPath $ProductSource -Algorithm SHA256).Hash.ToLowerInvariant()
        extracted_shader_sha256 = Sha256-Text $shader
        baseline_git_ref = $baselineMeta.git_ref
        baseline_shader_sha256 = $baselineMeta.shader_sha256
        extraction = "Unmodified raw shader body in production GuideResources; D3DCompile cs_5_0 flags 0 at runtime"
        physical_gpu_tested = $false
        anr_tested = $false
        xefg_tested = $false
    }
    Write-Utf8 (Join-Path $OutDir "source-manifest.json") ($manifest | ConvertTo-Json -Depth 6)
    $exe = Join-Path $OutDir "fg-surface-warp157.exe"
    $obj = Join-Path $OutDir "fg-surface-warp157.obj"
    $cpp = Join-Path $fixtureDir "warp.cpp"
    $compile = @(& cl.exe /nologo /std:c++17 /EHsc /W4 /O2 "/Fo$obj" "/Fe$exe" $cpp /link d3d12.lib dxgi.lib d3dcompiler.lib 2>&1)
    $compileExit = $LASTEXITCODE
    Write-Utf8 (Join-Path $OutDir "compile.log") (($compile | ForEach-Object { $_.ToString() }) -join "`n")
    if ($compileExit -ne 0) { $compile | Write-Host; throw "MSVC compilation failed with exit code $compileExit." }
    $resultFile = Join-Path $OutDir "results.json"
    if (-not $CandidateShader) {
        $optional = Join-Path $repo "docs/experiments/fg-depth-weighted157.hlsl"
        if (Test-Path $optional) { $CandidateShader = $optional }
    }
    $runArguments = @($shaderFile, $baseline, $resultFile)
    if ($CandidateShader) { $runArguments += $CandidateShader }
    $run = @(& $exe @runArguments 2>&1)
    $runExit = $LASTEXITCODE
    Write-Utf8 (Join-Path $OutDir "run.log") (($run | ForEach-Object { $_.ToString() }) -join "`n")
    $run | Write-Host
    if (-not (Test-Path $resultFile)) { throw "WARP harness did not write results.json." }
    $result = Get-Content $resultFile -Raw | ConvertFrom-Json
    if ($runExit -ne 0 -or -not $result.pass -or -not $result.adapter.software -or @($result.cases).Count -ne 11 -or -not $result.baseline_control.all_pass) {
        throw "Real WARP execution failed or did not complete all eleven cases. Inspect results.json and run.log."
    }
    Write-Host "WARP GPU-command verification passed. This is not a physical GPU or ANR/XeFG execution claim."
    exit 0
}
catch {
    Write-Utf8 (Join-Path $OutDir "runner-error.json") (([ordered]@{ pass = $false; error = $_.Exception.Message; software_test_required = $true; skipped_as_success = $false }) | ConvertTo-Json)
    Write-Error $_.Exception.Message
    exit 1
}
