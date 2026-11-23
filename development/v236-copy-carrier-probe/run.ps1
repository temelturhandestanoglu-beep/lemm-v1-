param(
    [Parameter(Mandatory = $true)][string]$HostDll,
    [string]$FfxCompanion = '',
    [string]$OutDir = (Join-Path $PSScriptRoot 'out'),
    [ValidateRange(10, 60)][int]$TimeoutSeconds = 45
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$sourceRoot = [IO.Path]::GetFullPath($PSScriptRoot)
$outRoot = [IO.Path]::GetFullPath($OutDir)
New-Item -ItemType Directory -Force -Path $outRoot | Out-Null

function Check-Artifact([string]$Path, [long]$Size, [string]$Sha256) {
    $item = Get-Item -LiteralPath $Path
    if ($item.Length -ne $Size) { throw "Wrong artifact size: $($item.Name)" }
    $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $item.FullName).Hash.ToLowerInvariant()
    if ($actual -ne $Sha256) { throw "Wrong artifact SHA256: $($item.Name)" }
    return $item.FullName
}

$hostSource = Check-Artifact $HostDll 15724544 '2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89'
$runtimeDir = Join-Path $outRoot 'runtime'
New-Item -ItemType Directory -Force -Path $runtimeDir | Out-Null
$hostCopy = Join-Path $runtimeDir 'neuralhub_host.dll'
Copy-Item -LiteralPath $hostSource -Destination $hostCopy -Force
if ($FfxCompanion) {
    $ffxSource = Check-Artifact $FfxCompanion 57664272 'aad4fccccb29084a655f9a4f9f613bd22c8c03fb4a0f8840148cc6543b4ccace'
    Copy-Item -LiteralPath $ffxSource -Destination (Join-Path $runtimeDir 'amd_fidelityfx_upscaler_dx12.dll') -Force
}

if (-not (Get-Command cl.exe -ErrorAction SilentlyContinue)) {
    $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
    if (-not (Test-Path -LiteralPath $vswhere)) { throw 'Visual Studio vswhere.exe not found' }
    $install = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if (-not $install) { throw 'Visual Studio x64 C++ tools not found' }
    Import-Module (Join-Path $install 'Common7\Tools\Microsoft.VisualStudio.DevShell.dll')
    Enter-VsDevShell -VsInstallPath $install -SkipAutomaticLocation -DevCmdArguments '-arch=x64 -host_arch=x64' | Out-Null
}
if ($env:VSCMD_ARG_TGT_ARCH -and $env:VSCMD_ARG_TGT_ARCH -ne 'x64') { throw 'The probe requires the x64 MSVC environment' }

$buildLog = Join-Path $outRoot 'build.log'
'' | Set-Content -LiteralPath $buildLog -Encoding utf8
function Build([string[]]$Arguments) {
    & cl.exe @Arguments 2>&1 | Tee-Object -FilePath $buildLog -Append
    if ($LASTEXITCODE -ne 0) { throw "MSVC failed with code $LASTEXITCODE" }
}
$common = @('/nologo', '/std:c++20', '/EHsc', '/MT', '/O2', '/W4', '/DUNICODE', '/D_UNICODE')
$carrierSource = Join-Path $sourceRoot 'carrier.cpp'
$resourceTemplate = Get-Content -LiteralPath (Join-Path $sourceRoot 'carrier.rc.in') -Raw

function Build-Carrier([string]$Directory, [string]$Filename, [int]$ModuleId, [bool]$Mutant) {
    New-Item -ItemType Directory -Force -Path $Directory | Out-Null
    $resourceSource = Join-Path $Directory 'carrier.rc'
    $resourceBinary = Join-Path $Directory 'carrier.res'
    $resourceTemplate.Replace('@CARRIER_FILENAME@', $Filename) | Set-Content -LiteralPath $resourceSource -Encoding ascii
    & rc.exe /nologo "/fo$resourceBinary" $resourceSource 2>&1 | Tee-Object -FilePath $buildLog -Append
    if ($LASTEXITCODE -ne 0) { throw "Resource compilation failed with code $LASTEXITCODE" }
    $dll = Join-Path $Directory $Filename
    $carrierArguments = $common + @('/LD', "/DLEMMY_COPY_MODULE_ID=$ModuleId", $carrierSource, $resourceBinary,
                        "/Fo$(Join-Path $Directory 'carrier.obj')", "/Fe$dll")
    if ($Mutant) { $carrierArguments += '/DLEMMY_COPY_MUTANT_NO_COPY' }
    $carrierArguments += @('/link', 'd3d12.lib', 'dxgi.lib', 'dxguid.lib', "/IMPLIB:$(Join-Path $Directory 'carrier.lib')")
    Build $carrierArguments
}

$aDir = Join-Path $outRoot 'good/a'
$bDir = Join-Path $outRoot 'good/b'
$mutantDir = Join-Path $outRoot 'mutant/a'
Build-Carrier $aDir 'amd_fidelityfx_dx12.dll' 1 $false
Build-Carrier $bDir 'amd_fidelityfx_upscaler_dx12.dll' 2 $false
Build-Carrier $mutantDir 'amd_fidelityfx_dx12.dll' 1 $true
$moduleA = Join-Path $aDir 'amd_fidelityfx_dx12.dll'
$moduleB = Join-Path $bDir 'amd_fidelityfx_upscaler_dx12.dll'
$mutantA = Join-Path $mutantDir 'amd_fidelityfx_dx12.dll'
$probeExe = Join-Path $outRoot 'copy_carrier_probe.exe'
Build ($common + @((Join-Path $sourceRoot 'probe.cpp'), "/Fo$(Join-Path $outRoot 'probe.obj')", "/Fe$probeExe",
                    '/link', 'd3d12.lib', 'dxgi.lib', 'dxguid.lib', 'user32.lib'))
$unscopedExe = Join-Path $outRoot 'copy_carrier_unscoped_mutant.exe'
Build ($common + @('/DLEMMY_SCOPE_MUTANT_UNSCOPED', (Join-Path $sourceRoot 'probe.cpp'), "/Fo$(Join-Path $outRoot 'unscoped.obj')", "/Fe$unscopedExe",
                    '/link', 'd3d12.lib', 'dxgi.lib', 'dxguid.lib', 'user32.lib'))
$policyExe = Join-Path $outRoot 'test_policy.exe'
Build ($common + @((Join-Path $sourceRoot 'test_policy.cpp'), "/Fo$(Join-Path $outRoot 'test_policy.obj')", "/Fe$policyExe"))
& $policyExe 2>&1 | Tee-Object -FilePath (Join-Path $outRoot 'policy.log')
if ($LASTEXITCODE -ne 0) { throw 'Copy admission policy test failed' }
$scopePolicyExe = Join-Path $outRoot 'test_scope_policy.exe'
Build ($common + @((Join-Path $sourceRoot 'test_scope_policy.cpp'), "/Fo$(Join-Path $outRoot 'scope_policy.obj')", "/Fe$scopePolicyExe"))
& $scopePolicyExe 2>&1 | Tee-Object -FilePath (Join-Path $outRoot 'scope-policy.log')
if ($LASTEXITCODE -ne 0) { throw 'Scoped export admission policy test failed' }

function Run-Probe([string]$Name, [string]$Mode, [string]$FirstModule, [bool]$ExpectGpuMismatch,
                   [string]$Executable = $probeExe, [bool]$ExpectScopeLeak = $false) {
    $caseDir = Join-Path $outRoot $Name
    if (Test-Path -LiteralPath $caseDir) { throw "Probe case already exists; choose a clean OutDir: $caseDir" }
    New-Item -ItemType Directory -Path $caseDir | Out-Null
    $start = [Diagnostics.ProcessStartInfo]::new()
    $start.FileName = $Executable
    $start.WorkingDirectory = $caseDir
    $start.UseShellExecute = $false
    $start.RedirectStandardOutput = $true
    $start.RedirectStandardError = $true
    $start.CreateNoWindow = $true
    foreach ($arg in @($Mode, $FirstModule, $moduleB, $hostCopy, $caseDir)) { $start.ArgumentList.Add($arg) }
    $process = [Diagnostics.Process]::new()
    $process.StartInfo = $start
    if (-not $process.Start()) { throw "Could not start case $Name" }
    $stdout = $process.StandardOutput.ReadToEndAsync()
    $stderr = $process.StandardError.ReadToEndAsync()
    $finished = $process.WaitForExit($TimeoutSeconds * 1000)
    if (-not $finished) { $process.Kill($true); $process.WaitForExit() }
    $outText = $stdout.GetAwaiter().GetResult()
    $errText = $stderr.GetAwaiter().GetResult()
    $outText | Set-Content -LiteralPath (Join-Path $caseDir 'stdout.log') -Encoding utf8
    $errText | Set-Content -LiteralPath (Join-Path $caseDir 'stderr.log') -Encoding utf8
    $events = @($outText -split "`r?`n" | Where-Object { $_.StartsWith('LEMMY_COPY_PROBE ') } | ForEach-Object {
        $_.Substring('LEMMY_COPY_PROBE '.Length) | ConvertFrom-Json
    })
    $events | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $caseDir 'events.json') -Encoding utf8
    $exitCode = $process.ExitCode
    $gpuMismatch = @($events | Where-Object { $_.event -eq 'gpu_copy' -and $_.byte_equal -eq $false }).Count -gt 0
    $passedFinal = @($events | Where-Object { $_.event -eq 'final' -and $_.pass -eq $true }).Count -eq 1
    $scopeLeak = @($events | Where-Object { $_.event -eq 'scope_gate' -and $_.foreign_hooked -eq $true -and $_.owned_hooked -eq $true }).Count -gt 0
    $accepted = $finished -and $(if ($ExpectGpuMismatch) { $exitCode -ne 0 -and $gpuMismatch }
        elseif ($ExpectScopeLeak) { $exitCode -ne 0 -and $scopeLeak }
        else { $exitCode -eq 0 -and $passedFinal })
    $result = [ordered]@{ name=$Name; mode=$Mode; finished=$finished; exit_code=$exitCode;
        expected_gpu_mismatch=$ExpectGpuMismatch; gpu_mismatch_observed=$gpuMismatch;
        expected_scope_leak=$ExpectScopeLeak; foreign_hook_leak_observed=$scopeLeak; accepted=$accepted }
    $result | ConvertTo-Json -Compress | Write-Host
    return [pscustomobject]$result
}

$results = @()
$results += Run-Probe 'red-no-copy' 'baseline' $mutantA $true
# Failure of a mutant to reach the GPU oracle is not an expected RED result.
if (-not $results[-1].accepted) { throw 'The no-copy mutant did not fail at the real GPU byte oracle' }
$results += Run-Probe 'baseline' 'baseline' $moduleA $false
if ($results[-1].accepted) {
    $results += Run-Probe 'red-unscoped-host' 'host-missing' $moduleA $false $unscopedExe $true
    # Each mode has an independent process and fresh private store/model directory.
    $results += Run-Probe 'host-off' 'host-off' $moduleA $false
    $results += Run-Probe 'host-missing' 'host-missing' $moduleA $false
}
$acceptedAll = @($results | Where-Object { -not $_.accepted }).Count -eq 0 -and $results.Count -eq 5
$report = [ordered]@{
    schema=2; experiment='Lemmylevni public FFX copy carrier with host-only named IAT scope'; transport_controls_pass=$acceptedAll;
    host_sha256='2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89';
    companion_supplied=[bool]$FfxCompanion; software_adapter=$true; model_present=$false;
    actual_nr_pass_verified=$false; native_double_nr_verified=$false; product_hook_coexistence_verified=$false;
    scoped_foreign_provider_controls_pass=$acceptedAll; direct_public_ngx_controls_pass=$acceptedAll;
    cases=$results
}
$report | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $outRoot 'report.json') -Encoding utf8
Get-ChildItem -LiteralPath $outRoot -File -Recurse | Where-Object { $_.Name -ne 'artifacts.sha256' } |
    Sort-Object FullName | ForEach-Object { "{0}  {1}" -f (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant(),
        [IO.Path]::GetRelativePath($outRoot, $_.FullName) } | Set-Content -LiteralPath (Join-Path $outRoot 'artifacts.sha256') -Encoding ascii
if (-not $acceptedAll) { throw 'A copy carrier transport control failed; inspect report.json and per-case logs' }
Write-Host 'Scoped public copy transport controls passed. Actual NR/FG, double-NR, and product hook coexistence remain unverified.'
