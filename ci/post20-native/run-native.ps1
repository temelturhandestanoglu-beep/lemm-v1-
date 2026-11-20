[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$OutDir)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$PSNativeCommandUseErrorActionPreference = $false
$root = $PSScriptRoot
$OutDir = [IO.Path]::GetFullPath($OutDir)
[IO.Directory]::CreateDirectory($OutDir) | Out-Null
$utf8 = [Text.UTF8Encoding]::new($false)
function Write-Text([string]$Path, [string]$Content) { [IO.File]::WriteAllText($Path, $Content, $utf8) }
function Write-Json([string]$Path, $Value) { Write-Text $Path ($Value | ConvertTo-Json -Depth 20) }
$sourceManifest = Get-Content -LiteralPath (Join-Path $root 'source-manifest.json') -Raw | ConvertFrom-Json
$cases = @('bootstrap-abi', 'native-private-data-clear', 'native-binding', 'selection-input', 'rebind-lifetime', 'resize-implicit', 'resize-explicit', 'resize-failure', 'manual-unbind', 'resize-cancel-isolation', 'resize-repeat-isolation', 'pending-retry-present', 'pending-resize-cancel')
$summary = [ordered]@{
    schema = 1
    source_commit = $sourceManifest.source_commit
    source_tree = $sourceManifest.source_tree
    source_subset_only = $true
    native_windows_executed = $false
    real_vendor_host_loaded = $false
    physical_gpu_executed = $false
    frame_generation_executed = $false
    full_product_executed = $false
    controlled_atomic_gate_cases = @('pending-retry-present', 'pending-resize-cancel')
    concurrent_installer_executed = $false
    source_hashes_verified = $false
    compile_pass = $false
    expected_cases = $cases
    cases = @()
    pass = $false
}
function Save-Summary { Write-Json (Join-Path $OutDir 'results.json') $summary }
function Invoke-Compiler([string]$Name, [string[]]$Arguments) {
    Write-Json (Join-Path $OutDir ($Name + '-command.json')) $Arguments
    $output = @(& cl.exe @Arguments 2>&1)
    $code = $LASTEXITCODE
    Write-Text (Join-Path $OutDir ($Name + '.log')) (($output | ForEach-Object { $_.ToString() }) -join "`n")
    if ($code -ne 0) { $output | Write-Host; throw "$Name compilation failed: $code" }
}
function Invoke-Case([string]$Executable, [string]$Name, [string]$Fixture) {
    $start = [Diagnostics.ProcessStartInfo]::new()
    $start.FileName = $Executable
    $start.WorkingDirectory = $OutDir
    $start.UseShellExecute = $false
    $start.CreateNoWindow = $true
    $start.RedirectStandardOutput = $true
    $start.RedirectStandardError = $true
    $start.ArgumentList.Add($Name)
    $start.ArgumentList.Add($Fixture)
    $process = [Diagnostics.Process]::new()
    $process.StartInfo = $start
    $null = $process.Start()
    $stdoutTask = $process.StandardOutput.ReadToEndAsync()
    $stderrTask = $process.StandardError.ReadToEndAsync()
    $timedOut = -not $process.WaitForExit(90000)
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
    if ($pass) { $pass = $final[0].pass -eq $true -and $final[0].native_windows_executed -eq $true -and $final[0].real_vendor_host_loaded -eq $false -and $final[0].physical_gpu_executed -eq $false }
    if ($pass -and $Name -in @('native-binding', 'pending-retry-present')) {
        $pass = $final[0].first_native_present_called -eq $true -and $final[0].binding_survived_first_present -eq $true -and $final[0].displayed_frame_observed -eq $false -and $final[0].vendor_evaluate_executed -eq $false
    }
    if ($pass -and $Name -in @('pending-retry-present', 'pending-resize-cancel')) {
        $pass = $final[0].controlled_atomic_gate_used -eq $true -and $final[0].concurrent_installer_executed -eq $false -and $final[0].full_wrapper_executed -eq $false -and $final[0].warp_copy_executed -eq $true
    }
    $record = [ordered]@{ case = $Name; exit_code = $code; timed_out = $timedOut; pass = [bool]$pass; final = $final }
    Write-Host "$Name exit=$code timeout=$timedOut pass=$pass"
    return $record
}
try {
    Save-Summary
    if (-not $IsWindows) { throw 'Native Windows is required; this is not a portable fake-OS test.' }
    if ($sourceManifest.source_commit -ne '59b2160d596caa6050e85a92b13043108a278688') { throw 'Unexpected source commit identity.' }
    if ($sourceManifest.source_tree -ne '3e1563d9f9b9635b20c61072ceb594357b8f7ce8') { throw 'Unexpected source tree identity.' }
    $verified = @()
    foreach ($file in $sourceManifest.source_files) {
        $path = Join-Path $root $file.package_path
        $actual = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($actual -ne $file.sha256 -or (Get-Item -LiteralPath $path).Length -ne $file.bytes) { throw "Pinned production file differs: $($file.package_path)" }
        $verified += [ordered]@{ path = $file.package_path; sha256 = $actual; bytes = $file.bytes }
    }
    $summary.source_hashes_verified = $true
    Copy-Item -LiteralPath (Join-Path $root 'source-manifest.json') -Destination (Join-Path $OutDir 'source-manifest.json')
    Write-Json (Join-Path $OutDir 'verified-source-files.json') $verified
    $harnessInputs = @()
    foreach ($relative in @('caller_fixture.cpp', 'fixture_identity.h', 'native_driver.cpp', 'runtime_identity.cpp', 'shim/State.h', 'shim/pch.h', 'run-native.ps1')) {
        $path = Join-Path $root $relative
        $harnessInputs += [ordered]@{ path = $relative; sha256 = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant(); bytes = (Get-Item -LiteralPath $path).Length }
    }
    Write-Json (Join-Path $OutDir 'harness-source-files.json') $harnessInputs
    $workflowCommit = (& git rev-parse HEAD).Trim()
    Write-Json (Join-Path $OutDir 'ci-provenance.json') ([ordered]@{ workflow_commit = $workflowCommit; production_commit = $sourceManifest.source_commit; production_tree = $sourceManifest.source_tree; source_subset_only = $true; production_interop_compilation = 'unchanged complete cpp included once by runtime_identity.cpp; no separate interop TU'; controlled_gate_fixture = $true; os = [Environment]::OSVersion.VersionString; powershell = $PSVersionTable.PSVersion.ToString() })
    $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
    if (-not (Test-Path -LiteralPath $vswhere)) { throw 'vswhere.exe is unavailable.' }
    $installation = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if (-not $installation) { throw 'MSVC x64 tools unavailable.' }
    & (Join-Path $installation 'Common7/Tools/Launch-VsDevShell.ps1') -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
    $compiler = (Get-Command cl.exe -ErrorAction Stop).Source
    Write-Json (Join-Path $OutDir 'toolchain-provenance.json') ([ordered]@{ compiler = $compiler; compiler_version = (Get-Item -LiteralPath $compiler).VersionInfo.ProductVersion; vc_tools_version = $env:VCToolsVersion; windows_sdk_version = $env:WindowsSDKVersion; runner_os = $env:RUNNER_OS; runner_image = $env:ImageVersion })
    $production = Join-Path $root 'production/OptiScaler/framegen/nvngx'
    $common = @('/nologo', '/std:c++20', '/EHsc', '/O2', '/W4', '/utf-8', '/MD', ('/I' + (Join-Path $root 'shim')), ('/I' + $production), ('/I' + $root))
    $fixture = Join-Path $OutDir 'lemmylevni-20-caller-fixture.dll'
    $exe = Join-Path $OutDir 'lemmylevni-20-native-driver.exe'
    Invoke-Compiler 'compile-caller-fixture' ($common + @('/LD', (Join-Path $root 'caller_fixture.cpp'), ('/Fo' + (Join-Path $OutDir 'caller_fixture.obj')), ('/Fe' + $fixture)))
    Invoke-Compiler 'compile-native-driver' ($common + @((Join-Path $root 'native_driver.cpp'), (Join-Path $root 'runtime_identity.cpp'), ('/Fo' + $OutDir + '\'), ('/Fe' + $exe), '/link', 'd3d12.lib', 'dxgi.lib', 'dxguid.lib', 'user32.lib'))
    $summary.compile_pass = $true
    $binaryRecords = @()
    foreach ($binaryPath in @($fixture, $exe)) {
        $binaryRecords += [ordered]@{ path = [IO.Path]::GetFileName($binaryPath); sha256 = (Get-FileHash -LiteralPath $binaryPath -Algorithm SHA256).Hash.ToLowerInvariant(); bytes = (Get-Item -LiteralPath $binaryPath).Length }
    }
    Write-Json (Join-Path $OutDir 'binary-hashes.json') $binaryRecords
    foreach ($case in $cases) {
        $record = Invoke-Case $exe $case $fixture
        $summary.native_windows_executed = $true
        $summary.cases += $record
        Save-Summary
    }
    $summary.pass = $summary.cases.Count -eq $cases.Count -and @($summary.cases | Where-Object { -not $_.pass }).Count -eq 0
    Save-Summary
    if (-not $summary.pass) { throw 'At least one native Windows/WARP boundary case failed. Inspect results.json and per-case logs.' }
    Write-Host 'Native Windows/WARP boundary cases passed. No vendor host, physical GPU, MFG or game execution is claimed.'
    exit 0
} catch {
    $summary.pass = $false
    $summary['error'] = $_.Exception.Message
    Save-Summary
    Write-Error $_.Exception.Message
    exit 1
}
