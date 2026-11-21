#Requires -Version 7.2
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string] $EvidenceRoot,
    [Parameter(Mandatory)]
    [ValidatePattern('\A[0-9a-f]{40}\z')]
    [string] $CiHead
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$source = '6746634143d6690866a6d5a352a854d1686fe65a'
$limitMs = 45000

function Write-JsonFile {
    param([string] $Path, $Value)
    $json = ConvertTo-Json -InputObject $Value -Depth 12
    [IO.File]::WriteAllText($Path, "$json`n")
}

function Get-Sha256 {
    param([string] $Path)
    (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Invoke-CapturedProcess {
    param(
        [string] $Executable,
        [string[]] $Arguments,
        [string] $WorkingDirectory,
        [string] $LogStem,
        [System.Collections.IDictionary] $Receipt,
        [string] $ReceiptPath = "$LogStem.json"
    )

    $Receipt['command'] = @($Executable) + $Arguments
    $Receipt['cwd'] = $WorkingDirectory
    $Receipt['exitCode'] = $null
    $Receipt['timedOut'] = $false
    $Receipt['limitMs'] = $limitMs
    $process = [Diagnostics.Process]::new()
    $startInfo = $process.StartInfo
    $startInfo.FileName = $Executable
    $startInfo.WorkingDirectory = $WorkingDirectory
    $startInfo.UseShellExecute = $false
    $startInfo.RedirectStandardOutput = $true
    $startInfo.RedirectStandardError = $true
    $startInfo.CreateNoWindow = $true
    foreach ($argument in $Arguments) {
        $startInfo.ArgumentList.Add($argument)
    }

    $stdout = $null
    $stderr = $null
    $copies = $null
    $started = $false
    $clock = [Diagnostics.Stopwatch]::StartNew()
    try {
        $stdout = [IO.File]::Open("$LogStem.stdout", [IO.FileMode]::CreateNew)
        $stderr = [IO.File]::Open("$LogStem.stderr", [IO.FileMode]::CreateNew)
        $started = $process.Start()
        if (!$started) { throw 'Could not start process' }

        $copies = [Threading.Tasks.Task[]] @(
            $process.StandardOutput.BaseStream.CopyToAsync($stdout)
            $process.StandardError.BaseStream.CopyToAsync($stderr)
        )
        $remaining = [int] [Math]::Max(0, $limitMs - $clock.ElapsedMilliseconds)
        $exited = $process.WaitForExit($remaining)
        $remaining = [int] [Math]::Max(0, $limitMs - $clock.ElapsedMilliseconds)
        $Receipt['timedOut'] = !$exited -or ![Threading.Tasks.Task]::WaitAll($copies, $remaining) -or
            $clock.ElapsedMilliseconds -gt $limitMs
    }
    catch {
        $Receipt['captureError'] = $_.Exception.Message
    }
    finally {
        $clock.Stop()
        $Receipt['elapsedMs'] = $clock.ElapsedMilliseconds
        try {
            if ($started -and !$process.HasExited) {
                try {
                    $process.Kill($true)
                }
                catch {
                    if (!$process.HasExited) { throw }
                }
                if (!$process.WaitForExit(5000)) { throw 'Process tree did not exit after termination' }
            }
            if ($started -and $process.HasExited) {
                $Receipt['exitCode'] = $process.ExitCode
            }
            if ($Receipt['timedOut'] -and $null -ne $copies) {
                # Drain available bytes from the terminated process before closing the files.
                [void] [Threading.Tasks.Task]::WaitAll($copies, 5000)
            }
        }
        catch {
            $Receipt['cleanupError'] = $_.Exception.Message
        }
        finally {
            if ($null -ne $stdout) { $stdout.Dispose() }
            if ($null -ne $stderr) { $stderr.Dispose() }
            $process.Dispose()
            Write-JsonFile -Path $ReceiptPath -Value $Receipt
        }
    }

    $Receipt
}

function Assert-CapturedSuccess {
    param([System.Collections.IDictionary] $Receipt)
    if ($Receipt.timedOut -or $Receipt.exitCode -ne 0 -or
        $Receipt.Contains('captureError') -or $Receipt.Contains('cleanupError')) {
        throw "Failed $($Receipt.kind) (exit=$($Receipt.exitCode), timeout=$($Receipt.timedOut)); see captured evidence"
    }
}

if (!$IsWindows -or [Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture -ne 'X64') {
    throw 'W1 requires 64-bit Windows PowerShell 7'
}
if ([string]::IsNullOrWhiteSpace($env:RUNNER_TEMP)) { throw 'RUNNER_TEMP is required' }

$runnerTemp = [IO.Path]::TrimEndingDirectorySeparator((Get-Item -LiteralPath $env:RUNNER_TEMP).FullName)
$root = [IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetFullPath($EvidenceRoot))
$work = "$root-work"
if ([IO.Path]::GetDirectoryName($root) -ine $runnerTemp -or !(Test-Path -LiteralPath $runnerTemp -PathType Container)) {
    throw 'EvidenceRoot must be a direct child of RUNNER_TEMP'
}
if ((Test-Path -LiteralPath $root) -or (Test-Path -LiteralPath $work)) {
    throw 'Evidence and work directories must be new'
}
[void] [IO.Directory]::CreateDirectory($root)

try {
    [void] [IO.Directory]::CreateDirectory($work)
    $inputRoot = Join-Path $root 'inputs'
    $inputs = [ordered] @{}
    $paths = @(
        'native.cpp.in'
        'fixture_cleanup.h'
        'test_fixture_cleanup.cpp'
        'export_boundary.h'
        'test_export_boundary.cpp'
        'compose.py'
        'source-manifest.json'
        'check_results.py'
        'test_oracle.py'
        'evidence.py'
        'run-ci.ps1'
        'source/OptiScaler/dlssnr/backend/LmxxfBackend.cpp'
        'source/OptiScaler/dlssnr/backend/LmxxfBackend.h'
        'source/OptiScaler/dlssnr/backend/MochizukiIdle.h'
        'source/OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp'
        'source/OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrControls.h'
        'source/OptiScaler/dlssnr/backend/lmxxf_runtime/LmxxfNrApi.h'
    )
    $checkout = (Get-Item -LiteralPath (Join-Path $PSScriptRoot '../..')).FullName
    $workflow = Join-Path $checkout '.github/workflows/lemmylevni-22-native-idle-w1.yml'
    foreach ($name in $paths + 'workflow.yml') {
        $original = if ($name -eq 'workflow.yml') { $workflow } else { Join-Path $PSScriptRoot $name }
        $target = Join-Path $inputRoot $name
        [void] [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($target))
        [IO.File]::Copy($original, $target)
        $inputs[$name] = Get-Sha256 $target
    }

    $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
    $discovery = Join-Path $root 'vswhere'
    $receipt = Invoke-CapturedProcess -Executable $vswhere -Arguments @(
        '-latest', '-products', '*', '-requires', 'Microsoft.VisualStudio.Component.VC.Tools.x86.x64',
        '-property', 'installationPath', '-utf8'
    ) -WorkingDirectory $root -LogStem $discovery -Receipt ([ordered] @{
        kind = 'vswhere'; ciHead = $CiHead; source = $source
    })
    Assert-CapturedSuccess $receipt
    $installation = [IO.File]::ReadAllText("$discovery.stdout").Trim()
    if ([string]::IsNullOrWhiteSpace($installation)) { throw 'MSVC installation missing' }
    $devShell = Join-Path $installation 'Common7\Tools\Launch-VsDevShell.ps1'
    & $devShell -Arch amd64 -HostArch amd64 -SkipAutomaticLocation | Out-Null
    $compiler = (Get-Command cl.exe -CommandType Application | Select-Object -First 1).Source
    $python = (Get-Command python.exe -CommandType Application | Select-Object -First 1).Source
    $compilerVersion = [Diagnostics.FileVersionInfo]::GetVersionInfo($compiler).ProductVersion
    $sdkVersion = "$env:WindowsSDKVersion".TrimEnd('\')
    if ($compiler -notmatch '\\Hostx64\\x64\\cl\.exe$' -or $compilerVersion -notmatch '^\d+\.\d+' -or
        $sdkVersion -notmatch '^\d+\.\d+\.\d+\.\d+$') {
        throw 'MSVC x64 compiler or Windows SDK identity is missing'
    }
    foreach ($name in 'CL', '_CL_', 'LINK', '_LINK_', 'PYTHONHOME', 'PYTHONPATH') {
        [Environment]::SetEnvironmentVariable($name, $null, 'Process')
    }
    $env:PYTHONNOUSERSITE = '1'
    $env:TEMP = $work
    $env:TMP = $work

    $receipt = Invoke-CapturedProcess -Executable $python -Arguments @('-B', (Join-Path $inputRoot 'test_oracle.py')) `
        -WorkingDirectory $root -LogStem (Join-Path $root 'selftest') -Receipt ([ordered] @{
            kind = 'oracle-self-test'; ciHead = $CiHead; source = $source
        })
    Assert-CapturedSuccess $receipt

    $scope = [ordered] @{
        windowsNative = $true
        warp = $true
        physicalGpu = $false
        actualGame = $false
        privateHost = $false
        realVulkan = $false
        neuralInference = $false
    }
    $cases = [ordered] @{
        'good' = @('blocked_host_queue', 'completed_host_queue', 'producer_escape_throw', 'builder_busy_retry')
        'omit-host-queue' = @('blocked_host_queue')
        'skip-secondary-proof' = @('blocked_host_queue')
    }
    $compilerFlags = @('/nologo', '/Bv', '/std:c++20', '/EHsc', '/MT', '/utf-8', '/W4', '/O2')
    $linkLibraries = @('d3d12.lib', 'dxgi.lib', 'dxguid.lib', 'user32.lib', 'kernel32.lib')
    $build = [ordered] @{
        kind = 'w1-windows-build'
        ciHead = $CiHead
        source = $source
        root = $root
        workRoot = $work
        checkout = $checkout
        compiler = $compiler
        python = $python
        compilerVersion = $compilerVersion
        windowsSdkVersion = $sdkVersion
        osVersion = [Environment]::OSVersion.VersionString
        architecture = 'X64'
        scope = $scope
        inputs = $inputs
        variants = [ordered] @{}
    }
    $buildPath = Join-Path $root 'build.json'
    Write-JsonFile -Path $buildPath -Value $build
    foreach ($variant in $cases.Keys) {
        $folder = Join-Path $root "build\$variant"
        [void] [IO.Directory]::CreateDirectory($folder)
        $unit = Join-Path $folder 'native.cpp'
        $binary = Join-Path $folder 'native.exe'
        $provenance = Join-Path $folder 'provenance.json'
        $object = Join-Path $work "$variant.obj"
        $importLibrary = Join-Path $work "$variant.lib"

        $receipt = Invoke-CapturedProcess -Executable $python -Arguments @(
            '-B', (Join-Path $inputRoot 'compose.py'), '--out', $folder, '--variant', $variant
        ) -WorkingDirectory $root -LogStem (Join-Path $folder 'compose') -Receipt ([ordered] @{
            kind = 'compose'; ciHead = $CiHead; source = $source; variant = $variant
        })
        Assert-CapturedSuccess $receipt
        $receipt = Invoke-CapturedProcess -Executable $compiler -Arguments (
            $compilerFlags + @($unit, "/Fo$object", "/Fe$binary", '/link', "/IMPLIB:$importLibrary") + $linkLibraries
        ) -WorkingDirectory $work -LogStem (Join-Path $folder 'compile') -Receipt ([ordered] @{
            kind = 'compile'; ciHead = $CiHead; source = $source; variant = $variant
        })
        Assert-CapturedSuccess $receipt
        $hashes = [ordered] @{
            nativeSha256 = Get-Sha256 $unit
            binarySha256 = Get-Sha256 $binary
            provenanceSha256 = Get-Sha256 $provenance
        }
        $build.variants[$variant] = $hashes
        Write-JsonFile -Path $buildPath -Value $build

        $caseFolder = Join-Path $root "cases\$variant"
        [void] [IO.Directory]::CreateDirectory($caseFolder)
        foreach ($case in $cases[$variant]) {
            $receipt = Invoke-CapturedProcess -Executable $binary -Arguments @('--case', $case) `
                -WorkingDirectory $folder -LogStem (Join-Path $caseFolder $case) -Receipt ([ordered] @{
                    kind = 'windows-native'; ciHead = $CiHead; source = $source; variant = $variant; case = $case
                    binarySha256 = $hashes.binarySha256; nativeSha256 = $hashes.nativeSha256; scope = $scope
                })
            Write-Host "$variant/$case exit=$($receipt.exitCode) timeout=$($receipt.timedOut) elapsed=$($receipt.elapsedMs)ms"
        }
    }

    $oracle = Join-Path $PSScriptRoot 'check_results.py'
    $oracleArguments = @('-B', $oracle, $root, '--ci-head', $CiHead)
    $receipt = Invoke-CapturedProcess -Executable $python -Arguments ($oracleArguments + '--record') `
        -WorkingDirectory $root -LogStem (Join-Path $root 'verification') `
        -ReceiptPath (Join-Path $root 'verification.process.json') -Receipt ([ordered] @{
            kind = 'oracle'; ciHead = $CiHead; source = $source
        })
    Assert-CapturedSuccess $receipt

    $replayLog = Join-Path $work 'replay'
    $receipt = Invoke-CapturedProcess -Executable $python -Arguments ($oracleArguments + '--replay') `
        -WorkingDirectory $root -LogStem $replayLog -Receipt ([ordered] @{
            kind = 'oracle-replay'; ciHead = $CiHead; source = $source
        })
    if ($receipt.timedOut -or $receipt.exitCode -ne 0 -or
        $receipt.Contains('captureError') -or $receipt.Contains('cleanupError')) {
        foreach ($extension in 'json', 'stdout', 'stderr') {
            [IO.File]::Copy("$replayLog.$extension", (Join-Path $root "replay.$extension"))
        }
    }
    Assert-CapturedSuccess $receipt
    Write-Host ([IO.File]::ReadAllText("$replayLog.stdout").Trim())
}
catch {
    [IO.File]::WriteAllText((Join-Path $root 'failure.txt'), "$($_.Exception.Message)`n")
    throw
}
