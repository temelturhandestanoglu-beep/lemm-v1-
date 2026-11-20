[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$OutDir)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$PSNativeCommandUseErrorActionPreference = $false
$root = $PSScriptRoot
$OutDir = [IO.Path]::GetFullPath($OutDir)
if (Test-Path -LiteralPath $OutDir) { throw 'A fresh evidence directory is required.' }
[IO.Directory]::CreateDirectory($OutDir) | Out-Null
$utf8 = [Text.UTF8Encoding]::new($false)
function Write-Text([string]$Path, [string]$Content) { [IO.File]::WriteAllText($Path, $Content, $utf8) }
function Write-Json([string]$Path, $Value) { Write-Text $Path ($Value | ConvertTo-Json -Depth 30) }
function Directory([string]$Path) { [IO.Directory]::CreateDirectory($Path) | Out-Null }
function Extended-Path([string]$Path) {
    if ($Path.StartsWith('\\?\')) { return $Path }
    if ($Path.StartsWith('\\')) { return '\\?\UNC\' + $Path.Substring(2) }
    return '\\?\' + $Path
}
$cases = @('drive-root-parent', 'unicode-case-trailing', 'actual-exe-path', 'actual-dll-path',
    'long-exe-path', 'long-dll-path', 'entry-kind', 'local-preferred', 'split-root',
    'no-data-retains-module', 'unsafe-local-no-fallback', 'unsafe-fallback',
    'owned-junction-refused', 'ancestor-junction-allowed', 'failed-read-repair',
    'failed-bind-repair', 'bound-root-invalidation-repair', 'late-local-no-switch',
    'early-valid-read-pins-root', 'requested-root-boundary')
$summary = [ordered]@{
    schema = 1
    source_subset_only = $true
    native_windows_filesystem_executed = $false
    source_hashes_verified = $false
    compile_pass = $false
    private_host_loaded = $false
    model_loaded = $false
    gpu_executed = $false
    game_executed = $false
    full_product_executed = $false
    full_product_long_paths_verified = $false
    expected_cases = $cases
    cases = @()
    pass = $false
}
function Save-Summary { Write-Json (Join-Path $OutDir 'results.json') $summary }
function Invoke-GitDiagnostic([string[]]$Arguments) {
    $output = @(& git -C $root @Arguments 2>&1)
    $code = $LASTEXITCODE
    return [ordered]@{ arguments = $Arguments; exit_code = $code; output = (($output | ForEach-Object { $_.ToString() }) -join "`n") }
}
function Invoke-Compiler([string]$Name, [string[]]$Arguments) {
    Write-Json (Join-Path $OutDir ($Name + '-command.json')) $Arguments
    $output = @(& cl.exe @Arguments 2>&1)
    $code = $LASTEXITCODE
    Write-Text (Join-Path $OutDir ($Name + '.log')) (($output | ForEach-Object { $_.ToString() }) -join "`n")
    if ($code -ne 0) { $output | Write-Host; throw "$Name compilation failed: $code" }
}
function Invoke-Case([string]$Executable, [string]$Name, [string]$FixtureRoot, [string]$Dll, [string]$LongExecutable) {
    $start = [Diagnostics.ProcessStartInfo]::new()
    $start.FileName = $Executable
    $start.WorkingDirectory = $OutDir
    $start.UseShellExecute = $false
    $start.CreateNoWindow = $true
    $start.RedirectStandardOutput = $true
    $start.RedirectStandardError = $true
    if ($Name -eq 'long-exe-path') {
        $start.ArgumentList.Add('--launch-long-exe')
        $start.ArgumentList.Add($LongExecutable)
        $start.ArgumentList.Add($FixtureRoot)
        $start.ArgumentList.Add($Dll)
    } else {
        $start.ArgumentList.Add($Name)
        $start.ArgumentList.Add($FixtureRoot)
        $start.ArgumentList.Add($Dll)
    }
    $process = [Diagnostics.Process]::new()
    $process.StartInfo = $start
    $null = $process.Start()
    $stdoutTask = $process.StandardOutput.ReadToEndAsync()
    $stderrTask = $process.StandardError.ReadToEndAsync()
    $timedOut = -not $process.WaitForExit(60000)
    if ($timedOut) { $process.Kill($true); $process.WaitForExit() }
    $stdout = $stdoutTask.GetAwaiter().GetResult()
    $stderr = $stderrTask.GetAwaiter().GetResult()
    $code = $process.ExitCode
    $process.Dispose()
    Write-Text (Join-Path $OutDir ($Name + '.jsonl')) $stdout
    Write-Text (Join-Path $OutDir ($Name + '.stderr.log')) $stderr
    $events = @($stdout -split "`r?`n" | Where-Object { $_.StartsWith('{') } | ForEach-Object { $_ | ConvertFrom-Json })
    $final = @($events | Where-Object { $_.event -eq 'final' })
    $pass = -not $timedOut -and $code -eq 0 -and $final.Count -eq 1
    if ($pass) {
        $pass = $final[0].case -eq $Name -and $final[0].pass -eq $true -and
            $final[0].native_windows_filesystem_executed -eq $true -and $final[0].source_subset_only -eq $true -and
            $final[0].private_host_loaded -eq $false -and $final[0].model_loaded -eq $false -and
            $final[0].gpu_executed -eq $false -and $final[0].game_executed -eq $false -and $final[0].full_product_executed -eq $false
    }
    if ($pass -and $Name -in @('long-exe-path', 'long-dll-path')) {
        $queries = @($events | Where-Object { $_.event -eq 'module_query' })
        $pass = $queries.Count -eq 1
        if ($pass) { $pass = $queries[0].actual_utf16_units -gt 260 -and $queries[0].callback_calls -ge 2 -and $queries[0].long_path_required -eq $true }
    }
    if ($pass -and $Name -eq 'long-exe-path') {
        $launch = @($events | Where-Object { $_.event -eq 'native_long_exe_launch' })
        $childExit = @($events | Where-Object { $_.event -eq 'native_long_exe_exit' })
        $pass = $launch.Count -eq 1 -and $childExit.Count -eq 1
        if ($pass) {
            $pass = $launch[0].explicit_application_name -eq $true -and $launch[0].application_utf16_units -gt 260 -and
                $childExit[0].wait_succeeded -eq $true -and $childExit[0].child_exit_code -eq 0
        }
    }
    Write-Host "$Name exit=$code timeout=$timedOut pass=$pass"
    return [ordered]@{ case = $Name; exit_code = $code; timed_out = $timedOut; pass = [bool]$pass; final = $final }
}
try {
    Save-Summary
    if (-not $IsWindows) { throw 'Native Windows is required; no emulated OS success is accepted.' }
    $sourceManifestPath = Join-Path $root 'source-manifest.json'
    $sourceManifest = Get-Content -LiteralPath $sourceManifestPath -Raw | ConvertFrom-Json
    if ($sourceManifest.source_commit -notmatch '^[0-9a-f]{40}$' -or $sourceManifest.source_tree -notmatch '^[0-9a-f]{40}$') {
        throw 'A frozen source commit and tree are required.'
    }
    $summary['source_commit'] = $sourceManifest.source_commit
    $summary['source_tree'] = $sourceManifest.source_tree
    $checkoutDiagnostics = [ordered]@{
        core_autocrlf = Invoke-GitDiagnostic -Arguments @('config', '--show-origin', '--get', 'core.autocrlf')
        core_eol = Invoke-GitDiagnostic -Arguments @('config', '--show-origin', '--get', 'core.eol')
        files = @()
    }
    $checkoutDiagnosticsPath = Join-Path $OutDir 'checkout-source-diagnostics.json'
    Write-Json $checkoutDiagnosticsPath $checkoutDiagnostics
    $verified = @()
    foreach ($file in @($sourceManifest.source_files) + @($sourceManifest.harness_files)) {
        if ($file.package_path -match '(^|[/\\])\.\.([/\\]|$)' -or [IO.Path]::IsPathRooted($file.package_path)) { throw 'Manifest path escaped source package.' }
        $path = Join-Path $root $file.package_path
        $actual = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
        $actualBytes = (Get-Item -LiteralPath $path).Length
        $raw = [IO.File]::ReadAllBytes($path)
        $lf = 0; $crlf = 0
        for ($i = 0; $i -lt $raw.Length; $i++) {
            if ($raw[$i] -eq 10) { $lf++; if ($i -gt 0 -and $raw[$i - 1] -eq 13) { $crlf++ } }
        }
        $repoPath = 'ci/storage-roots-native/' + $file.package_path.Replace('\', '/')
        $checkoutDiagnostics.files += [ordered]@{
            path = $file.package_path
            expected_sha256 = $file.sha256; actual_sha256 = $actual
            expected_bytes = $file.bytes; actual_bytes = $actualBytes
            lf_count = $lf; crlf_count = $crlf
            committed_blob = Invoke-GitDiagnostic -Arguments @('rev-parse', '--verify', ('HEAD:' + $repoPath))
            raw_worktree_blob = Invoke-GitDiagnostic -Arguments @('hash-object', '--no-filters', '--', $path)
            git_eol = Invoke-GitDiagnostic -Arguments @('ls-files', '--eol', '--', $path)
            attributes = Invoke-GitDiagnostic -Arguments @('check-attr', 'text', 'eol', 'filter', 'working-tree-encoding', '--', $path)
        }
        Write-Json $checkoutDiagnosticsPath $checkoutDiagnostics
        if ($actual -ne $file.sha256 -or $actualBytes -ne $file.bytes) {
            throw "Pinned input differs: $($file.package_path); expected bytes=$($file.bytes) sha256=$($file.sha256); actual bytes=$actualBytes sha256=$actual"
        }
        $verified += [ordered]@{ path = $file.package_path; sha256 = $actual; bytes = $file.bytes }
    }
    if (@($sourceManifest.source_files).Count -ne 1 -or $sourceManifest.source_files[0].source_path -ne 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiStorageRoots.h') {
        throw 'This probe accepts exactly the unchanged Mochi storage helper header.'
    }
    $summary.source_hashes_verified = $true
    Copy-Item -LiteralPath $sourceManifestPath -Destination (Join-Path $OutDir 'source-manifest.json')
    Write-Json (Join-Path $OutDir 'verified-source-files.json') $verified
    $workflowCommit = (& git rev-parse HEAD).Trim()
    Write-Json (Join-Path $OutDir 'ci-provenance.json') ([ordered]@{
        workflow_commit = $workflowCommit; production_commit = $sourceManifest.source_commit;
        production_tree = $sourceManifest.source_tree; source_subset_only = $true;
        os = [Environment]::OSVersion.VersionString; powershell = $PSVersionTable.PSVersion.ToString();
        dotnet_runtime = [Runtime.InteropServices.RuntimeInformation]::FrameworkDescription;
        long_path_scope = 'Exact shared Mochi path helper, harmless DLL and this probe EXE; not the full OptiScaler startup chain.'
    })
    $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
    if (-not (Test-Path -LiteralPath $vswhere)) { throw 'vswhere.exe is unavailable.' }
    $installation = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if (-not $installation) { throw 'MSVC x64 tools unavailable.' }
    & (Join-Path $installation 'Common7/Tools/Launch-VsDevShell.ps1') -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
    $compiler = (Get-Command cl.exe -ErrorAction Stop).Source
    Write-Json (Join-Path $OutDir 'toolchain-provenance.json') ([ordered]@{
        compiler = $compiler; compiler_version = (Get-Item -LiteralPath $compiler).VersionInfo.ProductVersion;
        vc_tools_version = $env:VCToolsVersion; windows_sdk_version = $env:WindowsSDKVersion;
        runner_os = $env:RUNNER_OS; runner_image = $env:ImageVersion
    })
    Push-Location $OutDir
    try {
        $common = @('/nologo', '/std:c++20', '/EHsc', '/O2', '/W4', '/utf-8', '/MD', ('/I' + $root))
        $fixture = Join-Path $OutDir 'mochi-storage-fixture.dll'
        $exe = Join-Path $OutDir 'mochi-storage-native.exe'
        Invoke-Compiler 'compile-fixture' ($common + @('/LD', (Join-Path $root 'fixture.cpp'), ('/Fo' + (Join-Path $OutDir 'fixture.obj')),
            ('/Fe' + $fixture), '/link', ('/IMPLIB:' + (Join-Path $OutDir 'fixture.lib'))))
        Invoke-Compiler 'compile-native-driver' ($common + @((Join-Path $root 'native_driver.cpp'), ('/Fo' + (Join-Path $OutDir 'native_driver.obj')),
            ('/Fe' + $exe), '/link', '/MANIFEST:EMBED', ('/MANIFESTINPUT:' + (Join-Path $root 'driver.manifest'))))
        $summary.compile_pass = $true
        $binaryRecords = @()
        foreach ($binary in @($fixture, $exe)) {
            $binaryRecords += [ordered]@{ path = [IO.Path]::GetFileName($binary); sha256 = (Get-FileHash -LiteralPath $binary -Algorithm SHA256).Hash.ToLowerInvariant(); bytes = (Get-Item -LiteralPath $binary).Length }
        }
        Write-Json (Join-Path $OutDir 'binary-hashes.json') $binaryRecords
        $fixtureArea = Join-Path $OutDir 'isolated-fixtures'
        Directory $fixtureArea
        $longDirectory = Join-Path $fixtureArea 'Mochi-Ü-Ж-猫'
        while ($longDirectory.Length -lt 330) { $longDirectory = Join-Path $longDirectory 'Mochi-path-segment-0123456789' }
        Directory (Extended-Path $longDirectory)
        $longDll = Extended-Path (Join-Path $longDirectory 'mochi-storage-fixture.dll')
        $longExe = Extended-Path (Join-Path $longDirectory 'mochi-storage-native.exe')
        [IO.File]::Copy($fixture, $longDll, $false)
        [IO.File]::Copy($exe, $longExe, $false)
        Write-Json (Join-Path $OutDir 'long-path-fixtures.json') ([ordered]@{
            dll_utf16_units = $longDll.Length; exe_utf16_units = $longExe.Length;
            dll_sha256 = (Get-FileHash -LiteralPath $longDll -Algorithm SHA256).Hash.ToLowerInvariant();
            exe_sha256 = (Get-FileHash -LiteralPath $longExe -Algorithm SHA256).Hash.ToLowerInvariant();
            copied_from_freshly_compiled_harmless_fixtures = $true
        })
        foreach ($case in $cases) {
            $caseRoot = Join-Path $fixtureArea $case
            Directory $caseRoot
            if ($case -eq 'owned-junction-refused') {
                Directory (Join-Path $caseRoot 'module')
                $target = Join-Path $caseRoot 'junction-target'; Directory $target
                New-Item -ItemType Junction -Path (Join-Path $caseRoot 'module/dlssnr-amd') -Target $target | Out-Null
            }
            if ($case -eq 'ancestor-junction-allowed') {
                $target = Join-Path $caseRoot 'library-target'
                Directory (Join-Path $target 'game/_storage_')
                Directory (Join-Path $target 'game/dlssnr-amd')
                New-Item -ItemType Junction -Path (Join-Path $caseRoot 'library-link') -Target $target | Out-Null
            }
            if ($case -eq 'bound-root-invalidation-repair') {
                $target = Join-Path $caseRoot 'junction-target'; Directory $target
                New-Item -ItemType Junction -Path (Join-Path $caseRoot 'replacement-junction') -Target $target | Out-Null
            }
            $runDll = if ($case -eq 'long-dll-path') { $longDll } else { $fixture }
            $record = Invoke-Case $exe $case $caseRoot $runDll $longExe
            $summary.native_windows_filesystem_executed = $true
            $summary.cases += $record
            Save-Summary
        }
    } finally { Pop-Location }
    $summary.pass = $summary.cases.Count -eq $cases.Count -and @($summary.cases | Where-Object { -not $_.pass }).Count -eq 0
    Save-Summary
    if (-not $summary.pass) { throw 'At least one real Windows filesystem/path boundary case failed.' }
    Write-Host 'Exact Mochi storage helper passed native Windows filesystem cases. Full product, GPU, models and games were not executed.'
    exit 0
} catch {
    $summary.pass = $false
    $summary['error'] = $_.Exception.Message
    Save-Summary
    Write-Error $_.Exception.Message
    exit 1
}
