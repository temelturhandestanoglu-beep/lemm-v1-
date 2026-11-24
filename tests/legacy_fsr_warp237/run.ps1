param(
    [string]$SourceRoot = $PSScriptRoot,
    [Parameter(Mandatory=$true)][string]$OutDirectory
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$root = [IO.Path]::GetFullPath($SourceRoot)
$out = [IO.Path]::GetFullPath($OutDirectory)
if (Test-Path -LiteralPath $out) { throw 'Refusing reused native output directory' }
New-Item -ItemType Directory -Path $out | Out-Null
$manifest = Get-Content -Raw -LiteralPath (Join-Path $root 'source-identity.json') | ConvertFrom-Json
if ($manifest.schema -ne 1 -or $manifest.physical_gpu -or $manifest.amd_inference) { throw 'Invalid evidence scope' }
function Verify-Inputs {
    foreach ($label in @('baseline','fixed')) {
        foreach ($row in $manifest.variants.$label.files) {
            $file = Get-Item -LiteralPath (Join-Path (Join-Path $root $label) $row.path)
            if ($file.Length -ne $row.bytes -or
                (Get-FileHash -Algorithm SHA256 -LiteralPath $file.FullName).Hash.ToLowerInvariant() -cne $row.sha256) {
                throw "Source hash mismatch: $label/$($row.path)"
            }
        }
    }
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $root 'run.ps1')).Hash.ToLowerInvariant() -cne $manifest.runner_sha256) {
        throw 'Native runner differs from identity manifest'
    }
}
Verify-Inputs
if (-not (Get-Command cl.exe -ErrorAction SilentlyContinue)) {
    $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
    $install = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if (-not $install) { throw 'Visual Studio x64 tools unavailable' }
    Import-Module (Join-Path $install 'Common7/Tools/Microsoft.VisualStudio.DevShell.dll')
    Enter-VsDevShell -VsInstallPath $install -SkipAutomaticLocation -DevCmdArguments '-arch=x64 -host_arch=x64' | Out-Null
}
if ($env:VSCMD_ARG_TGT_ARCH -ne 'x64') { throw 'Expected native x64 MSVC' }
$records = @()
foreach ($label in @('baseline','fixed')) {
    $source = Join-Path $root $label
    $dir = Join-Path $out $label
    New-Item -ItemType Directory -Path $dir | Out-Null
    $sources = @($manifest.variants.$label.sources | ForEach-Object { Join-Path $source $_ })
    Push-Location $dir
    try {
        $flags = @('/nologo','/std:c++20','/EHsc','/utf-8','/O2','/MT','/fp:precise','/DNOMINMAX',"/I$source/OptiScaler")
        & cl @flags @sources /Fe:probe.exe /link d3d12.lib dxgi.lib dxguid.lib d3dcompiler.lib > build.log 2>&1
        if ($LASTEXITCODE) { Get-Content build.log; throw "Native build failed: $label" }
        $start = [Diagnostics.ProcessStartInfo]::new()
        $start.FileName = Join-Path $dir 'probe.exe'
        $start.WorkingDirectory = $dir
        $start.UseShellExecute = $false
        $start.RedirectStandardOutput = $true
        $start.RedirectStandardError = $true
        $start.CreateNoWindow = $true
        $process = [Diagnostics.Process]::new(); $process.StartInfo = $start
        if (-not $process.Start()) { throw 'Native process did not start' }
        $stdout = $process.StandardOutput.ReadToEndAsync()
        $stderr = $process.StandardError.ReadToEndAsync()
        if (-not $process.WaitForExit(120000)) { $process.Kill($true); throw "Native timeout: $label" }
        $text = $stdout.GetAwaiter().GetResult()
        $err = $stderr.GetAwaiter().GetResult()
        [IO.File]::WriteAllText((Join-Path $dir 'stdout.log'), $text)
        [IO.File]::WriteAllText((Join-Path $dir 'stderr.log'), $err)
        Write-Output $text
        $exit = $process.ExitCode
        if ($label -eq 'baseline') {
            if ($exit -ne 1 -or -not $text.Contains('SDK colour state differs from the actual input state') -or
                -not $text.Contains('native-resolution-full-production-draw')) { throw 'Original source did not reproduce the intended state defect' }
        } else {
            $line = @($text -split "`n" | Where-Object { $_.StartsWith('LEMMY_FSR237_SUMMARY ') })
            if ($exit -ne 0 -or $line.Count -ne 1) { throw 'Fixed native probe did not complete' }
            $summary = $line[0].Substring('LEMMY_FSR237_SUMMARY '.Length) | ConvertFrom-Json
            $caseLines = @($text -split "`n" | Where-Object { $_.StartsWith('LEMMY_FSR237 {') })
            if (-not $summary.passed -or $summary.cases -ne 10 -or $caseLines.Count -ne 10 -or
                -not $summary.debug_layer -or $summary.physical_gpu -or $summary.amd_inference) { throw 'Invalid native coverage summary' }
        }
        $records += [ordered]@{variant=$label;source_commit=$manifest.variants.$label.source_commit;exit_code=$exit;
            executable_sha256=(Get-FileHash -Algorithm SHA256 probe.exe).Hash.ToLowerInvariant();
            stdout_sha256=(Get-FileHash -Algorithm SHA256 stdout.log).Hash.ToLowerInvariant();
            build_sha256=(Get-FileHash -Algorithm SHA256 build.log).Hash.ToLowerInvariant()}
    } finally { Pop-Location }
}
Verify-Inputs
$result = [ordered]@{schema=1;passed=$true;source_unchanged=$true;physical_gpu=$false;amd_inference=$false;
    platform='native Windows x64, D3D12 WARP and debug layer';fixture_sha256=$manifest.fixture_sha256;records=$records}
$json = $result | ConvertTo-Json -Depth 20
[IO.File]::WriteAllText((Join-Path $out 'results.json'), $json)
Write-Output "LEMMY_FSR237_RESULTS $($result | ConvertTo-Json -Depth 20 -Compress)"
