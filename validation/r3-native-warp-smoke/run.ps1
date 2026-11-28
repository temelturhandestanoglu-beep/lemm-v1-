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
$started = [DateTime]::UtcNow.ToString('o')
$manifest = Get-Content -Raw -LiteralPath (Join-Path $root 'source-identity.json') | ConvertFrom-Json
if ($manifest.schema -ne 1 -or $manifest.scope -cne 'native-environment-smoke' -or
    $manifest.physical_gpu -or $manifest.neural_inference -or $manifest.r3_product_executed) {
    throw 'Invalid evidence scope'
}
function Verify-Inputs {
    foreach ($row in $manifest.files) {
        $file = Get-Item -LiteralPath (Join-Path $root $row.path)
        if ($file.Length -ne $row.bytes -or
            (Get-FileHash -Algorithm SHA256 -LiteralPath $file.FullName).Hash.ToLowerInvariant() -cne $row.sha256) {
            throw "Source hash mismatch: $($row.path)"
        }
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
Push-Location $out
try {
    $source = Join-Path $root 'smoke.cpp'
    & cl /nologo /std:c++20 /EHsc /utf-8 /O2 /MT /W4 /WX $source /Fe:smoke.exe /link d3d12.lib dxgi.lib dxguid.lib > build.log 2>&1
    if ($LASTEXITCODE) { Get-Content build.log; throw 'Native smoke build failed' }
    $start = [Diagnostics.ProcessStartInfo]::new()
    $start.FileName = Join-Path $out 'smoke.exe'
    $start.WorkingDirectory = $out
    $start.UseShellExecute = $false
    $start.RedirectStandardOutput = $true
    $start.RedirectStandardError = $true
    $start.CreateNoWindow = $true
    $process = [Diagnostics.Process]::new()
    $process.StartInfo = $start
    if (-not $process.Start()) { throw 'Native process did not start' }
    $stdoutTask = $process.StandardOutput.ReadToEndAsync()
    $stderrTask = $process.StandardError.ReadToEndAsync()
    if (-not $process.WaitForExit(30000)) { $process.Kill($true); throw 'Native smoke process timeout' }
    $stdout = $stdoutTask.GetAwaiter().GetResult()
    $stderr = $stderrTask.GetAwaiter().GetResult()
    [IO.File]::WriteAllText((Join-Path $out 'stdout.log'), $stdout)
    [IO.File]::WriteAllText((Join-Path $out 'stderr.log'), $stderr)
    Write-Output $stdout
    if ($stderr) { Write-Output $stderr }
    $exitCode = $process.ExitCode
    $process.Dispose()
    $lines = @($stdout -split "`n" | Where-Object { $_.StartsWith('LEMMY_NATIVE_SMOKE ') })
    if ($exitCode -ne 0 -or $lines.Count -ne 1) { throw 'Native smoke did not complete successfully' }
    $native = $lines[0].Substring('LEMMY_NATIVE_SMOKE '.Length) | ConvertFrom-Json
    if (-not $native.passed -or -not $native.debug_layer -or -not $native.adapter_software -or
        $native.physical_gpu -or $native.neural_inference -or $native.r3_product_executed -or
        $native.verified_bytes -ne 4096 -or $native.mismatches -ne 0 -or
        $native.fence_completed -ne 1 -or $native.debug_errors -ne 0 -or $native.debug_corruptions -ne 0 -or
        $native.fnv1a64 -cne $manifest.expected_fnv1a64) { throw 'Native smoke evidence gate failed' }
    Verify-Inputs
    $result = [ordered]@{
        schema=1; passed=$true; scope='native-environment-smoke'; started_utc=$started;
        finished_utc=[DateTime]::UtcNow.ToString('o'); source_unchanged=$true;
        commit=$env:GITHUB_SHA; run_id=$env:GITHUB_RUN_ID; run_attempt=$env:GITHUB_RUN_ATTEMPT;
        physical_gpu=$false; neural_inference=$false; r3_product_executed=$false;
        native=$native; exit_code=$exitCode;
        manifest_sha256=(Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $root 'source-identity.json')).Hash.ToLowerInvariant();
        executable_sha256=(Get-FileHash -Algorithm SHA256 smoke.exe).Hash.ToLowerInvariant();
        build_log_sha256=(Get-FileHash -Algorithm SHA256 build.log).Hash.ToLowerInvariant();
        stdout_sha256=(Get-FileHash -Algorithm SHA256 stdout.log).Hash.ToLowerInvariant();
        stderr_sha256=(Get-FileHash -Algorithm SHA256 stderr.log).Hash.ToLowerInvariant()
    }
    [IO.File]::WriteAllText((Join-Path $out 'results.json'), ($result | ConvertTo-Json -Depth 20))
    Write-Output "LEMMY_NATIVE_SMOKE_RESULT $($result | ConvertTo-Json -Depth 20 -Compress)"
} finally { Pop-Location }
