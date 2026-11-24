# The original vendor setup owns the per-user runtime. Only exact pre.1 assets may run.
function H238-NeuralHubRegistration {
    $state = [ordered]@{ RuntimePath=''; StorePath=''; InstallLocation='' }
    if (-not (Get-PSProvider -PSProvider Registry -ErrorAction SilentlyContinue)) { return [pscustomobject]$state }
    $vendorInstallDirectory = ''
    $vendorKey = 'Software\Danielblnc\NeuralHub'
    $uninstallKey = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\NeuralHub'
    foreach ($view in @([Microsoft.Win32.RegistryView]::Registry64,[Microsoft.Win32.RegistryView]::Registry32)) {
        $hive = [Microsoft.Win32.RegistryKey]::OpenBaseKey([Microsoft.Win32.RegistryHive]::CurrentUser,$view)
        try {
            foreach ($name in @($vendorKey,$uninstallKey)) {
                $key = $hive.OpenSubKey($name)
                if ($null -eq $key) { continue }
                try {
                    if ($name -eq $vendorKey -and -not $vendorInstallDirectory) {
                        $vendorInstallDirectory = [string]$key.GetValue('','')
                    }
                    $fields = if ($name -eq $vendorKey) { @('RuntimePath','StorePath','InstallLocation') } else { @('InstallLocation') }
                    foreach ($field in $fields) {
                        if (-not $state[$field]) { $state[$field] = [string]$key.GetValue($field,'') }
                    }
                } finally { $key.Dispose() }
            }
        } finally { $hive.Dispose() }
    }
    if (-not $state.InstallLocation) { $state.InstallLocation = $vendorInstallDirectory }
    [pscustomobject]$state
}

function H238-NeuralHubFile([string]$Path,[long]$Bytes,[string]$Digest) {
    $stream = [IO.File]::Open($Path,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
    try {
        if ($stream.Length -ne $Bytes) { throw "Unexpected file size: $Path" }
        $sha = [Security.Cryptography.SHA256]::Create()
        try { $actual = [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','') }
        finally { $sha.Dispose() }
        if ($actual -ine $Digest) { throw "Unexpected SHA-256: $Path" }
        $stream.Position = 0
        return $stream
    } catch { $stream.Dispose(); throw }
}

function H238-NeuralHubRuntime([string]$Directory,[switch]$Explicit) {
    if (-not $Directory -or -not [IO.Path]::IsPathRooted($Directory)) { return }
    $path = Join-Path $Directory 'neuralhub_host.dll'
    if (-not [IO.File]::Exists($path)) { return }
    try {
        if ($Explicit -and ([IO.FileInfo]$path).Length -eq 12127744) {
            $stream = H238-NeuralHubFile $path 12127744 '5f807877e0a148a293fa6327c308de2ce198266004fe7bd6d5ed401ac37d3b2b'
            Write-Warning 'Seçili NeuralHub 0.9.0-pre3 yalnız Daniel FG destekler. Daniel NR için 0.10.0-pre.1 gerekir.'
        } else {
            $stream = H238-NeuralHubFile $path 15724544 '2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89'
        }
        $stream.Dispose()
        return [IO.Path]::GetFullPath($Directory)
    } catch { return }
}

function H238-FindNeuralHubRuntime($Registration,[string]$Game,[string]$OptiDllPath='') {
    if (-not $OptiDllPath) { $OptiDllPath = 'OptiScaler' }
    if (-not [IO.Path]::IsPathRooted($OptiDllPath)) { $OptiDllPath = Join-Path $Game $OptiDllPath }
    $candidates = @((Join-Path $Game 'DanielMFG/runtime'),(Join-Path $OptiDllPath 'DanielMFG/runtime'),$Registration.RuntimePath)
    if ($Registration.StorePath -and [IO.Path]::IsPathRooted($Registration.StorePath)) {
        $candidates += Join-Path $Registration.StorePath 'runtime/v0.10.0-pre.1'
    }
    if ($env:LOCALAPPDATA) {
        $candidates += Join-Path $env:LOCALAPPDATA 'Danielblnc/NeuralHub/runtime/v0.10.0-pre.1'
    }
    foreach ($candidate in $candidates) {
        $runtime = H238-NeuralHubRuntime $candidate
        if ($runtime) { return $runtime }
    }
}

function H238-RunNeuralHubProcess([string]$Path,[string]$Argument) {
    $start = New-Object Diagnostics.ProcessStartInfo
    $start.FileName = $Path
    $start.Arguments = $Argument
    $start.WorkingDirectory = [IO.Path]::GetDirectoryName($Path)
    $start.UseShellExecute = $false
    $process = [Diagnostics.Process]::Start($start)
    try {
        $process.WaitForExit()
        if ($process.ExitCode -ne 0) { throw "NeuralHub $Argument failed (exit $($process.ExitCode))." }
    } finally { $process.Dispose() }
}

function H238-DeployNeuralHubManager($Registration) {
    # Tauri NSIS writes a quoted InstallLocation in its uninstall registry key.
    $folder = ([string]$Registration.InstallLocation).Trim()
    if ($folder.Length -ge 2 -and $folder[0] -eq '"' -and $folder[$folder.Length-1] -eq '"') {
        $folder = $folder.Substring(1,$folder.Length-2)
    }
    if (-not $folder -or -not [IO.Path]::IsPathRooted($folder)) { return $false }
    $manager = Join-Path $folder 'neuralhub.exe'
    if (-not [IO.File]::Exists($manager)) { return $false }
    if (([IO.FileInfo]$manager).Length -eq 32789504) {
        # The supported earlier manager cannot deploy pre.1. Let the original
        # installer perform its own upgrade. An unknown same-size image fails here.
        $old = H238-NeuralHubFile $manager 32789504 '6e8132903f46506bf009681bdbbddb4c7bedfe792e9b4ecfe790bacb8f049fef'
        $old.Dispose()
        return $false
    }
    $locked = H238-NeuralHubFile $manager 52377088 '51f979967ecf308c8e49f1703fdc8762640bd0159698a64b8556756b4d98b860'
    try { H238-RunNeuralHubProcess $manager '--deploy-runtime' } finally { $locked.Dispose() }
    return $true
}

function H238-InstallNeuralHubSetup([string]$Package) {
    $source = Join-Path $Package 'Ekler/NeuralHub_v0.10.0-pre.1.zip'
    $locked = H238-NeuralHubFile $source 46927379 '0c6f9a8a517fe3a09a9501333de046319a7ec9641eaabeaca5f827b0f6df170e'
    $temp = Join-Path ([IO.Path]::GetTempPath()) ('Lemmylevni-NeuralHub-'+[guid]::NewGuid().ToString('N'))
    try {
        Add-Type -AssemblyName System.IO.Compression
        $zip = [IO.Compression.ZipArchive]::new($locked,[IO.Compression.ZipArchiveMode]::Read,$true)
        try {
            $member = 'NeuralHub_v0.10.0-pre.1_setup.exe'
            if ($zip.Entries.Count -ne 1 -or $zip.Entries[0].FullName -cne $member -or $zip.Entries[0].Length -ne 46929505) {
                throw "Unexpected contents of $source"
            }
            [IO.Directory]::CreateDirectory($temp) | Out-Null
            $setup = Join-Path $temp $member
            $inputStream = $zip.Entries[0].Open()
            try {
                $out = [IO.File]::Open($setup,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
                try { $inputStream.CopyTo($out) } finally { $out.Dispose() }
            } finally { $inputStream.Dispose() }
        } finally { $zip.Dispose() }
        $image = H238-NeuralHubFile $setup 46929505 'c18f28f5ad39a6cab7ac42a0afdd1e31465a69d61fce7e7c9f9144d68c29301f'
        try { H238-RunNeuralHubProcess $setup '/S' } finally { $image.Dispose() }
    } finally {
        $locked.Dispose()
        if ([IO.Directory]::Exists($temp)) { [IO.Directory]::Delete($temp,$true) }
    }
}

function H238-EnsureNeuralHub([string]$Package,[string]$Game,[string]$ExplicitRuntime='',[string]$OptiDllPath='') {
    if ($ExplicitRuntime) {
        $runtime = H238-NeuralHubRuntime $ExplicitRuntime -Explicit
        if ($runtime) { return $runtime }
        throw "Daniel RuntimePath does not contain a supported verified NeuralHub host: $ExplicitRuntime"
    }
    $mutex = [Threading.Mutex]::new($false,'Local\Lemmylevni-NeuralHub-010pre1')
    $held = $false
    try {
        try { $held = $mutex.WaitOne([TimeSpan]::FromMinutes(10)) }
        catch [Threading.AbandonedMutexException] { $held = $true }
        if (-not $held) { throw 'Timed out waiting for the other NeuralHub installation.' }
        $registration = H238-NeuralHubRegistration
        $runtime = H238-FindNeuralHubRuntime $registration $Game $OptiDllPath
        if ($runtime) { return $runtime }
        if (-not (H238-DeployNeuralHubManager $registration)) {
            H238-InstallNeuralHubSetup $Package
            $registration = H238-NeuralHubRegistration
            $runtime = H238-FindNeuralHubRuntime $registration $Game $OptiDllPath
            if ($runtime) { return $runtime }
            if (-not (H238-DeployNeuralHubManager $registration)) {
                throw 'NeuralHub setup finished without a verified runtime or installed manager.'
            }
        }
        $runtime = H238-FindNeuralHubRuntime (H238-NeuralHubRegistration) $Game $OptiDllPath
        if ($runtime) { return $runtime }
        throw 'NeuralHub deployment finished without the required v0.10.0-pre.1 runtime.'
    } finally {
        if ($held) { $mutex.ReleaseMutex() }
        $mutex.Dispose()
    }
}
