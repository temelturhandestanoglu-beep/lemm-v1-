param(
    [Parameter(Mandatory=$true)][string]$HostDll,
    [Parameter(Mandatory=$true)][string]$OutDirectory,
    [ValidateRange(15,60)][int]$TimeoutSeconds = 35
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$fixture = $PSScriptRoot
$out = [IO.Path]::GetFullPath($OutDirectory)
if (Test-Path -LiteralPath $out) { throw "Refusing reused evidence directory: $out" }
New-Item -ItemType Directory -Path $out | Out-Null
$manifest = Get-Content -LiteralPath (Join-Path $fixture 'source-manifest.json') -Raw | ConvertFrom-Json
if ($manifest.schema -ne 1) { throw 'Unsupported fixture source manifest' }
foreach ($row in $manifest.production_files) {
    $path = Join-Path $fixture $row.fixture
    $file = Get-Item -LiteralPath $path
    if ($file.Length -ne $row.bytes -or (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash.ToLowerInvariant() -cne $row.sha256) {
        throw "Production source identity mismatch: $($row.fixture)"
    }
}
$source = Get-Item -LiteralPath $HostDll
if ($source.Length -ne $manifest.host.bytes -or
    (Get-FileHash -Algorithm SHA256 -LiteralPath $source.FullName).Hash.ToLowerInvariant() -cne $manifest.host.sha256) {
    throw 'Not the exact pinned v0.10.0-pre.1 host'
}
$runtime = Join-Path $out 'runtime'
$carrierDirectory = Join-Path $runtime 'carrier'
$build = Join-Path $out 'build'
New-Item -ItemType Directory -Path $runtime, $carrierDirectory, $build | Out-Null
$hostCopy = Join-Path $runtime 'neuralhub_host.dll'
Copy-Item -LiteralPath $source.FullName -Destination $hostCopy
$carrier = Join-Path $carrierDirectory 'amd_fidelityfx_dx12.dll'
[IO.File]::WriteAllBytes($carrier, [Convert]::FromBase64String(
    [IO.File]::ReadAllText((Join-Path $fixture 'carrier.b64'))))
if ((Get-Item -LiteralPath $carrier).Length -ne $manifest.carrier.bytes -or
    (Get-FileHash -Algorithm SHA256 -LiteralPath $carrier).Hash.ToLowerInvariant() -cne $manifest.carrier.sha256) {
    throw 'Exact shipped HF7 carrier identity mismatch'
}
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $hostCopy).Hash.ToLowerInvariant() -cne $manifest.host.sha256) {
    throw 'Copied host identity differs'
}
if (-not (Get-Command cl.exe -ErrorAction SilentlyContinue)) {
    $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
    $install = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if (-not $install) { throw 'Visual Studio x64 compiler is unavailable' }
    Import-Module (Join-Path $install 'Common7/Tools/Microsoft.VisualStudio.DevShell.dll')
    Enter-VsDevShell -VsInstallPath $install -SkipAutomaticLocation -DevCmdArguments '-arch=x64 -host_arch=x64' | Out-Null
}
if ($env:VSCMD_ARG_TGT_ARCH -ne 'x64') { throw 'This probe requires the x64 Visual Studio shell' }
$compiler = (Get-Command cl.exe).Source
$inputs = [ordered]@{
    schema = 1
    product_revision = $manifest.product_revision
    host = $manifest.host
    carrier = $manifest.carrier
    production_files = $manifest.production_files
    probe_sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $fixture 'probe.cpp')).Hash.ToLowerInvariant()
    runner_script_sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $PSCommandPath).Hash.ToLowerInvariant()
    source_manifest_sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $fixture 'source-manifest.json')).Hash.ToLowerInvariant()
    compiler_sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $compiler).Hash.ToLowerInvariant()
    visual_studio_shell_version = $env:VSCMD_VER
    windows_sdk_version = $env:WindowsSDKVersion
    native_execution_requested = $true
    model_files_present = $false
    inference_claimed = $false
}
$inputs | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $out 'input-manifest.json') -Encoding utf8
Push-Location $build
try {
    $flags = @('/nologo','/std:c++20','/EHsc','/utf-8','/O2','/MT','/DUNICODE','/D_UNICODE',"/I$fixture")
    & cl @flags (Join-Path $fixture 'probe.cpp') (Join-Path $fixture 'production/DanielHostScope.cpp') /Fe:probe.exe /link d3d12.lib dxgi.lib dxguid.lib user32.lib bcrypt.lib > (Join-Path $out 'build.log') 2>&1
    $compileExit = $LASTEXITCODE
} finally { Pop-Location }
if ($compileExit) {
    Get-Content -LiteralPath (Join-Path $out 'build.log')
    throw "Native probe compilation failed: $compileExit"
}
$results = @()
foreach ($case in @('initial-on', 'off-to-on')) {
    $caseDir = Join-Path $out $case
    New-Item -ItemType Directory -Path $caseDir | Out-Null
    $info = [Diagnostics.ProcessStartInfo]::new()
    $info.FileName = Join-Path $build 'probe.exe'
    $info.WorkingDirectory = $caseDir
    $info.UseShellExecute = $false
    $info.RedirectStandardOutput = $true
    $info.RedirectStandardError = $true
    $info.CreateNoWindow = $true
    foreach ($argument in @($case, $hostCopy, $carrier, $caseDir)) { $info.ArgumentList.Add($argument) }
    $process = [Diagnostics.Process]::new()
    $process.StartInfo = $info
    if (-not $process.Start()) { throw "Could not start case $case" }
    $stdoutTask = $process.StandardOutput.ReadToEndAsync()
    $stderrTask = $process.StandardError.ReadToEndAsync()
    $finished = $process.WaitForExit($TimeoutSeconds * 1000)
    if (-not $finished) {
        $process.Kill($true)
        if (-not $process.WaitForExit(5000)) { throw "Timed-out case could not be terminated: $case" }
    }
    $stdout = $stdoutTask.GetAwaiter().GetResult()
    $stderr = $stderrTask.GetAwaiter().GetResult()
    $stdout | Set-Content -LiteralPath (Join-Path $caseDir 'stdout.log') -Encoding utf8
    $stderr | Set-Content -LiteralPath (Join-Path $caseDir 'stderr.log') -Encoding utf8
    $resultPath = Join-Path $caseDir 'result.json'
    $observation = if (Test-Path -LiteralPath $resultPath) { Get-Content -LiteralPath $resultPath -Raw | ConvertFrom-Json } else { $null }
    $eventPath = Join-Path $caseDir 'events.jsonl'
    $events = @()
    $invalidEventLines = 0
    if (Test-Path -LiteralPath $eventPath) {
        foreach ($line in Get-Content -LiteralPath $eventPath) {
            try { $events += $line | ConvertFrom-Json } catch { $invalidEventLines++ }
        }
    }
    $caseResult = [ordered]@{
        case = $case
        child_finished = $finished
        child_exit = $process.ExitCode
        watchdog_timeout_seconds = $TimeoutSeconds
        event_count = $events.Count
        invalid_event_lines = $invalidEventLines
        hoststart_returned_started = @($events | Where-Object { $_.event -eq 'hoststart_end' -and $_.started }).Count -gt 0
        last_event = if ($events.Count) { $events[-1] } else { $null }
        observation = $observation
    }
    $results += [pscustomobject]$caseResult
    $caseResult | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $caseDir 'runner-result.json') -Encoding utf8
    Write-Output "BOOTSTRAP_CASE case=$case finished=$finished exit=$($process.ExitCode) events=$($events.Count) invalid-event-lines=$invalidEventLines"
    if ($stdout) { Write-Output $stdout.Trim() }
    if ($stderr) { Write-Output $stderr.Trim() }
    $process.Dispose()
}
$allCompleted = @($results | Where-Object { -not $_.child_finished -or $_.child_exit -ne 0 -or $_.invalid_event_lines -ne 0 }).Count -eq 0
$hasObservations = $null -ne $results[0].observation -and $null -ne $results[1].observation
$controlsObserved = $hasObservations -and
    $results[0].observation.initial_no_present_hooks -and
    -not $results[1].observation.initial_no_present_hooks -and
    $results[0].observation.scope_intact -and $results[1].observation.scope_intact
$offHostCallbackObserved = $hasObservations -and $results[1].observation.initial_provider_host_present_marker_observed
$lateOutcome = if (-not $hasObservations) { 'missing_observation' }
    elseif ($results[1].observation.final_hooks) { 'carrier_hooks_observed_after_public_on_and_presents' }
    else { 'carrier_unpatched_in_bounded_warp_run_without_models' }
$comparison = [ordered]@{
    schema = 1
    controls_observed = [bool]$controlsObserved
    children_completed_with_zero_exit = [bool]$allCompleted
    off_period_host_present_marker_observed = [bool]$offHostCallbackObserved
    late_activation_observation = $lateOutcome
    exact_vendor_host_input = $true
    public_hoststart_completed_by_both_children = [bool]($results[0].hoststart_returned_started -and $results[1].hoststart_returned_started)
    exact_shipped_carrier = $true
    product_source_modified = $false
    model_files_present = $false
    physical_amd_gpu = $false
    suitable_host_callback_count_known = $false
    inference_claimed = $false
    game_fix_claimed = $false
    limitations = @(
        'WARP and absent model weights can reject the late activation prerequisites; unpatched late case alone is not a product regression verdict.',
        'A raw Present count does not prove the same count of suitable vendor callbacks.',
        'The native swapchain is created after HostStart; pre-existing-game/bridge chains and competing Mochi/FG hooks are not reproduced.',
        'Initial-on exit 42 means the static early-install hypothesis was not observed; it is not a regression RED.',
        'These observations concern public startup and hook installation, never NR inference, output quality or game stability.'
    )
    results = $results
}
$comparison | ConvertTo-Json -Depth 16 | Set-Content -LiteralPath (Join-Path $out 'comparison.json') -Encoding utf8
$fileRows = @(Get-ChildItem -LiteralPath $out -File -Recurse | Where-Object { $_.Name -ne 'evidence-files.json' } | ForEach-Object {
    [ordered]@{
        path = [IO.Path]::GetRelativePath($out, $_.FullName).Replace('\','/')
        bytes = $_.Length
        sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $_.FullName).Hash.ToLowerInvariant()
    }
})
$fileRows | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $out 'evidence-files.json') -Encoding utf8
Write-Output "BOOTSTRAP_COMPARISON controls=$controlsObserved children-complete=$allCompleted off-host-callback=$offHostCallbackObserved late=$lateOutcome inference=0 game-fix=0"
if (-not $allCompleted -or -not $controlsObserved -or -not $offHostCallbackObserved) {
    throw 'Characterization controls or native execution did not complete as required; inspect recorded evidence.'
}
