Set-StrictMode -Version 2.0

$script:DanielHostSha256 = '5f807877e0a148a293fa6327c308de2ce198266004fe7bd6d5ed401ac37d3b2b'
$script:DanielProtocol = 'LEMMYLEVNI_PROBE_JSONL_V1'
$script:ReportNames = @('SONUC.txt', 'sonuc.json', 'stdout.txt', 'stderr.txt', 'input-sha.json', 'sistem.json')

function Get-DanielField {
    param($Object, [string]$Name)
    if ($null -eq $Object) { return $null }
    $property = $Object.PSObject.Properties[$Name]
    if ($null -eq $property) { return $null }
    return $property.Value
}

function Test-DanielInteger {
    param($Value)
    return ($Value -is [int] -or $Value -is [long])
}

function Get-DanielFileSha256 {
    param([Parameter(Mandatory=$true)][string]$Path)
    $stream = [IO.File]::Open($Path, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::Read)
    try {
        $algorithm = [Security.Cryptography.SHA256]::Create()
        try { return ([BitConverter]::ToString($algorithm.ComputeHash($stream))).Replace('-', '').ToLowerInvariant() }
        finally { $algorithm.Dispose() }
    } finally { $stream.Dispose() }
}

function Test-DanielArtifact {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory=$true)][string]$Path,
        [Parameter(Mandatory=$true)][string]$ExpectedSha256,
        [ValidateSet('Dll', 'Exe')][string]$ImageKind = 'Dll'
    )
    $answer = [ordered]@{ valid=$false; path=$Path; sha256=$null; size=$null; reason=$null; machine=$null; image_kind=$ImageKind }
    try {
        if ($ExpectedSha256 -notmatch '^[0-9a-fA-F]{64}$') { throw 'invalid_expected_hash' }
        if (-not [IO.File]::Exists($Path)) { throw 'file_missing' }
        $stream = [IO.File]::Open($Path, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::Read)
        try {
            $answer.size = $stream.Length
            if ($stream.Length -lt 64 -or $stream.Length -gt 268435456) { throw 'invalid_image_size' }
            $reader = New-Object IO.BinaryReader($stream)
            try {
                if ($reader.ReadUInt16() -ne 0x5a4d) { throw 'not_pe_mz' }
                $stream.Position = 0x3c
                $pe = [long]$reader.ReadUInt32()
                if ($pe -lt 64 -or $pe -gt ($stream.Length - 26)) { throw 'invalid_pe_offset' }
                $stream.Position = $pe
                if ($reader.ReadUInt32() -ne 0x4550) { throw 'not_pe_signature' }
                $machine = $reader.ReadUInt16()
                $answer.machine = ('0x{0:x4}' -f $machine)
                if ($machine -ne 0x8664) { throw 'not_amd64' }
                $stream.Position = $pe + 20
                $optionalSize = $reader.ReadUInt16()
                $characteristics = $reader.ReadUInt16()
                if ($optionalSize -lt 112 -or ($pe + 24 + $optionalSize) -gt $stream.Length) { throw 'truncated_optional_header' }
                if ($reader.ReadUInt16() -ne 0x20b) { throw 'not_pe32_plus' }
                $isDll = ($characteristics -band 0x2000) -ne 0
                if (($ImageKind -eq 'Dll') -ne $isDll) { throw 'wrong_image_kind' }
                if (($characteristics -band 0x0002) -eq 0) { throw 'not_executable_image' }
                $stream.Position = 0
                $algorithm = [Security.Cryptography.SHA256]::Create()
                try { $answer.sha256 = ([BitConverter]::ToString($algorithm.ComputeHash($stream))).Replace('-', '').ToLowerInvariant() }
                finally { $algorithm.Dispose() }
                if ($answer.sha256 -ne $ExpectedSha256.ToLowerInvariant()) { throw 'hash_mismatch' }
            } finally { $reader.Dispose() }
        } finally { $stream.Dispose() }
        $answer.valid = $true
    } catch { $answer.reason = $_.Exception.Message }
    return [pscustomobject]$answer
}

function Test-DanielHostInput {
    param([Parameter(Mandatory=$true)][string]$Path)
    $name=[IO.Path]::GetFileName($Path)
    if ($name -ieq 'version.dll' -or $name -ilike '*stub*') {
        return [pscustomobject]@{ valid=$false; path=$Path; sha256=$null; size=$null;
            reason='host_filename_disallowed'; machine=$null; image_kind='Dll' }
    }
    return Test-DanielArtifact -Path $Path -ExpectedSha256 $script:DanielHostSha256 -ImageKind Dll
}

# Packaging metadata (never inferred from a directory scan):
# { schema_version:1, probe_filename:"DanielHostProbe.exe", probe_sha256:<64hex>,
#   host_sha256:<fixed pre3 hash>, protocol:"LEMMYLEVNI_PROBE_JSONL_V1" }
# build_id/source_commit are optional provenance. The known probe CLI takes
# exactly two positional absolute paths: host DLL, then log/data directory.
function Read-DanielBuildMetadata {
    param([Parameter(Mandatory=$true)][string]$Path)
    if (-not [IO.File]::Exists($Path)) { throw 'probe-build.json eksik; tanılama programı çalıştırılmadı.' }
    if ((Get-Item -LiteralPath $Path).Length -gt 65536) { throw 'Derleme kaydı boyutu geçersiz.' }
    $metadata = Get-Content -LiteralPath $Path -Raw -Encoding UTF8 | ConvertFrom-Json
    if (-not (Test-DanielInteger (Get-DanielField $metadata 'schema_version')) -or $metadata.schema_version -ne 1) {
        throw 'Derleme kaydı sürümü desteklenmiyor.'
    }
    if ((Get-DanielField $metadata 'probe_filename') -cne 'DanielHostProbe.exe') {
        throw 'Derleme kaydındaki program adı geçersiz; yalnız DanielHostProbe.exe kabul edilir.'
    }
    if ((Get-DanielField $metadata 'probe_sha256') -notmatch '^[0-9a-fA-F]{64}$') { throw 'Probe SHA-256 kaydı eksik veya geçersiz.' }
    if ((Get-DanielField $metadata 'host_sha256') -ne $script:DanielHostSha256) { throw 'Derleme kaydı farklı bir host istiyor.' }
    if ((Get-DanielField $metadata 'protocol') -cne $script:DanielProtocol) { throw 'Probe protokolü desteklenmiyor.' }
    return $metadata
}

function ConvertTo-DanielWindowsArgument {
    param([Parameter(Mandatory=$true)][AllowEmptyString()][string]$Value)
    if ($Value.IndexOf([char]0) -ge 0 -or $Value.Contains("`r") -or $Value.Contains("`n")) { throw 'Geçersiz komut argümanı.' }
    # Windows CRT argv quoting.  These arguments are never given to a shell.
    $builder = New-Object Text.StringBuilder
    [void]$builder.Append('"')
    $slashes = 0
    foreach ($character in $Value.ToCharArray()) {
        if ($character -eq [char]92) { $slashes++; continue }
        if ($character -eq [char]34) {
            [void]$builder.Append([char]92, (2 * $slashes + 1))
            [void]$builder.Append([char]34)
        } else {
            if ($slashes -gt 0) { [void]$builder.Append([char]92, $slashes) }
            [void]$builder.Append($character)
        }
        $slashes = 0
    }
    if ($slashes -gt 0) { [void]$builder.Append([char]92, (2 * $slashes)) }
    [void]$builder.Append('"')
    return $builder.ToString()
}

function Get-DanielProbeAssessment {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory=$true)][string]$StdoutPath,
        [Parameter(Mandatory=$true)][string]$StderrPath,
        [AllowNull()]$ExitCode,
        [bool]$TimedOut=$false,
        [string]$StartError='',
        [bool]$OsSupported=$true,
        [bool]$LogsComplete=$true,
        [bool]$OutputTruncated=$false
    )
    $errors = New-Object 'Collections.Generic.List[string]'
    $answer = [ordered]@{
        accepted=$false; status='protocol_error'; native_exit_code=$ExitCode; failure_stage=$null
        scope=$null; final=$null; selected_adapter=$null; protocol_event_count=0; errors=@()
        measurements=[ordered]@{
            feature_create='not_tested'; feature_evaluate='not_tested'; present='not_tested'
            game='not_tested'; mfg_working='unknown'; generated_frame_count=$null
            hook_isolation='unknown'; actual_configuration='unknown'; gpu_feature_work='not_tested'
            resource_pointer_roundtrip='not_tested'
        }
    }
    if (-not $OsSupported) { $answer.status='unsupported_os'; return [pscustomobject]$answer }
    if ($TimedOut) { $answer.status='timeout'; return [pscustomobject]$answer }
    if ($StartError) { $answer.status='start_failed'; $answer.errors=@($StartError); return [pscustomobject]$answer }
    if (-not $LogsComplete) { $answer.status='capture_incomplete'; return [pscustomobject]$answer }
    if ($OutputTruncated) { $answer.status='output_limit'; return [pscustomobject]$answer }
    if ($null -eq $ExitCode -or -not (Test-DanielInteger $ExitCode)) {
        $answer.errors=@('native_exit_code_missing'); return [pscustomobject]$answer
    }
    # A process can print a passing final event and then fault in DLL shutdown.
    if ([long]$ExitCode -lt 0 -or [long]$ExitCode -ge 2147483648) {
        $answer.status='process_crash'; return [pscustomobject]$answer
    }
    $failureStages = @{ 2='arguments'; 10='load_library'; 11='exports'; 12='dxgi_factory'; 13='amd_device';
        20='ngx_init'; 21='capability'; 22='allocate_parameters'; 23='parameter_roundtrip';
        24='destroy_parameters'; 25='shutdown'; 90='structured_exception' }
    if ($failureStages.ContainsKey([int]$ExitCode)) { $answer.failure_stage=$failureStages[[int]$ExitCode] }
    $events = New-Object 'Collections.Generic.List[object]'
    $allowedEvents = @('scope','stage','module','export','adapter','result','capability','capability_read','callback','callback_read','roundtrip','configuration','final','exception')
    try {
        foreach ($path in @($StdoutPath,$StderrPath)) {
            if (-not [IO.File]::Exists($path)) { throw 'capture_file_missing' }
            if ((Get-Item -LiteralPath $path).Length -gt 8388608) { throw 'capture_file_too_large' }
        }
        $reader = New-Object IO.StreamReader($StdoutPath, [Text.Encoding]::UTF8, $true)
        try {
            while ($null -ne ($line = $reader.ReadLine())) {
                if (-not $line.StartsWith('LEMMYLEVNI_PROBE ', [StringComparison]::Ordinal)) { continue }
                if ($line.Length -gt 32768 -or $events.Count -ge 2000) { throw 'protocol_limit' }
                try {
                    $event = $line.Substring('LEMMYLEVNI_PROBE '.Length) | ConvertFrom-Json -ErrorAction Stop
                    $name = Get-DanielField $event 'event'
                    if ($name -isnot [string] -or $name -cnotin $allowedEvents) { throw 'unknown_event' }
                    [void]$events.Add($event)
                } catch { [void]$errors.Add('malformed_protocol_line') }
            }
        } finally { $reader.Dispose() }
    } catch { [void]$errors.Add($_.Exception.Message) }
    $answer.protocol_event_count=$events.Count
    $scopes=@($events | Where-Object { $_.event -ceq 'scope' })
    $finals=@($events | Where-Object { $_.event -ceq 'final' })
    $selected=@($events | Where-Object { $_.event -ceq 'adapter' -and (Get-DanielField $_ 'phase') -ceq 'selected' })
    if ($selected.Count -eq 1) { $answer.selected_adapter=$selected[0] }
    elseif ($selected.Count -gt 1) { [void]$errors.Add('multiple_selected_adapters') }
    if ($scopes.Count -ne 1) { [void]$errors.Add('scope_count_must_be_one') }
    if ($finals.Count -ne 1) { [void]$errors.Add('final_count_must_be_one') }
    if ($scopes.Count -eq 1) {
        $scope=$scopes[0]; $answer.scope=$scope
        if (-not (Test-DanielInteger (Get-DanielField $scope 'version')) -or $scope.version -ne 2) { [void]$errors.Add('unsupported_scope_version') }
        foreach ($name in @('private_host_calls','game_injection','writes_game_or_global_settings','explicit_FreeLibrary','application_id_is_assigned',
                            'feature_create_called','feature_evaluate_called','present_called','gpu_feature_work_exercised')) {
            $value=Get-DanielField $scope $name
            if ($value -isnot [bool] -or $value) { [void]$errors.Add('unexpected_scope_' + $name) }
        }
        if (-not (Test-DanielInteger (Get-DanielField $scope 'application_id')) -or $scope.application_id -ne 0x0F71CA1E) { [void]$errors.Add('unexpected_application_id') }
        if ((Get-DanielField $scope 'pointer_roundtrip_scope') -cne 'null_only') { [void]$errors.Add('unexpected_pointer_roundtrip_scope') }
        if ($events.Count -gt 0 -and $events[0].event -cne 'scope') { [void]$errors.Add('scope_must_be_first') }
    }
    if ($finals.Count -eq 1) {
        $final=$finals[0]; $answer.final=$final
        if ($events[$events.Count-1].event -cne 'final') { [void]$errors.Add('final_must_be_last') }
        $reportedExit=Get-DanielField $final 'exit_code'
        if (-not (Test-DanielInteger $reportedExit) -or $reportedExit -ne $ExitCode) { [void]$errors.Add('exit_code_mismatch') }
        foreach ($name in @('init_success','device_created','roundtrip_executed')) {
            if ((Get-DanielField $final $name) -isnot [bool]) { [void]$errors.Add('boolean_missing_' + $name) }
        }
        foreach ($name in @('feature_create_called','feature_evaluate_called','present_called','gpu_feature_work_exercised')) {
            $value=Get-DanielField $final $name
            if ($value -isnot [bool] -or $value) { [void]$errors.Add('unexpected_work_' + $name) }
        }
        if ((Get-DanielField $final 'init_success') -eq $true -and (Get-DanielField $final 'device_created') -ne $true) { [void]$errors.Add('init_without_device') }
        if ((Get-DanielField $final 'roundtrip_executed') -eq $true -and (Get-DanielField $final 'init_success') -ne $true) { [void]$errors.Add('roundtrip_after_failed_init') }
        $outcome=Get-DanielField $final 'outcome'
        if ((Get-DanielField $final 'pointer_roundtrip_scope') -cne 'null_only') { [void]$errors.Add('unexpected_final_pointer_roundtrip_scope') }
        if ($ExitCode -eq 0) {
            if ($outcome -cne 'cpu_abi_pass') { [void]$errors.Add('zero_exit_outcome_mismatch') }
            foreach ($name in @('init_success','device_created','roundtrip_executed')) {
                $value=Get-DanielField $final $name
                if ($value -isnot [bool] -or -not $value) { [void]$errors.Add('success_missing_' + $name) }
            }
            if ($selected.Count -ne 1) { [void]$errors.Add('selected_adapter_missing') }
            else {
                $preHost=Get-DanielField $selected[0] 'pre_host_load'
                $vendor=Get-DanielField $selected[0] 'vendor_id'
                if ($preHost -isnot [bool] -or -not $preHost -or -not (Test-DanielInteger $vendor) -or $vendor -ne 0x1002) {
                    [void]$errors.Add('selected_adapter_identity_unconfirmed')
                }
            }
            foreach ($event in $events) {
                if ($event.event -ceq 'result') {
                    $success=Get-DanielField $event 'success'
                    if ($success -isnot [bool] -or -not $success) { [void]$errors.Add('failed_result_before_success') }
                }
                if ($event.event -ceq 'exception') { [void]$errors.Add('exception_before_success') }
                if ($event.event -cin @('capability','callback')) {
                    $match=Get-DanielField $event 'surfaces_match'
                    if ($match -isnot [bool] -or -not $match) { [void]$errors.Add('capability_surfaces_mismatch') }
                }
                if ($event.event -cin @('callback','callback_read')) {
                    $invoked=Get-DanielField $event 'invoked'
                    if ($invoked -isnot [bool] -or $invoked) { [void]$errors.Add('callback_invocation_outside_scope') }
                }
                if ($event.event -ceq 'roundtrip') {
                    foreach ($name in @('c_set_virtual_get_pass','virtual_set_c_get_pass')) {
                        $value=Get-DanielField $event $name
                        if ($value -isnot [bool] -or -not $value) { [void]$errors.Add('roundtrip_result_inconsistent') }
                    }
                }
            }
        } elseif ($ExitCode -eq 90) {
            if ($outcome -cne 'exception') { [void]$errors.Add('exception_outcome_mismatch') }
        } elseif ($outcome -cne 'failed') { [void]$errors.Add('nonzero_exit_outcome_mismatch') }
    }
    $answer.errors=$errors.ToArray()
    if ($errors.Count -gt 0) { return [pscustomobject]$answer }
    if ($ExitCode -eq 0) { $answer.accepted=$true; $answer.status='initialization_accepted'; $answer.measurements.resource_pointer_roundtrip='null_only' }
    elseif ($ExitCode -eq 90) { $answer.status='probe_exception' }
    elseif ($failureStages.ContainsKey([int]$ExitCode)) { $answer.status='probe_failed' }
    else { $answer.status='unexpected_exit' }
    return [pscustomobject]$answer
}

function Export-DanielReportZip {
    param([Parameter(Mandatory=$true)][string]$RunDirectory, [Parameter(Mandatory=$true)][string]$Destination)
    Add-Type -AssemblyName System.IO.Compression
    $output=[IO.File]::Open($Destination, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
    try {
        $archive=New-Object IO.Compression.ZipArchive($output, [IO.Compression.ZipArchiveMode]::Create, $true)
        try {
            foreach ($name in $script:ReportNames) {
                $path=Join-Path $RunDirectory $name
                if (-not [IO.File]::Exists($path)) { throw ('Rapor dosyası eksik: ' + $name) }
                if (((Get-Item -LiteralPath $path).Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw ('Bağlantı dosyası rapora eklenmedi: ' + $name) }
                $entry=$archive.CreateEntry($name, [IO.Compression.CompressionLevel]::Fastest)
                $source=[IO.File]::OpenRead($path)
                $target=$entry.Open()
                try { $source.CopyTo($target) } finally { $target.Dispose(); $source.Dispose() }
            }
        } finally { $archive.Dispose() }
    } finally { $output.Dispose() }
    return $Destination
}

function Initialize-DanielCaptureType {
    if ('Lemmylevni.Diagnostics.BoundedCapture' -as [type]) { return }
    # The helper uses .NET 4.5 APIs available to Windows PowerShell 5.1.
    # It drains both pipes asynchronously, retaining a bounded amount on disk.
    Add-Type -TypeDefinition @'
using System;
using System.IO;
using System.Threading;
using System.Threading.Tasks;
namespace Lemmylevni.Diagnostics {
    public sealed class BoundedCapture {
        private long total;
        public long Written { get; private set; }
        public string Error { get; private set; }
        public Task Completion { get; private set; }
        public long Total { get { return Interlocked.Read(ref total); } }
        public static BoundedCapture Start(Stream input, string path, long limit) {
            var capture = new BoundedCapture();
            capture.Completion = capture.Pump(input, path, limit);
            return capture;
        }
        private async Task Pump(Stream input, string path, long limit) {
            try {
                using (var output = new FileStream(path, FileMode.Create, FileAccess.Write, FileShare.Read)) {
                    byte[] buffer = new byte[8192];
                    int count;
                    while ((count = await input.ReadAsync(buffer, 0, buffer.Length).ConfigureAwait(false)) > 0) {
                        Interlocked.Add(ref total, count);
                        int keep = (int)Math.Min((long)count, Math.Max(0L, limit - Written));
                        if (keep > 0) {
                            await output.WriteAsync(buffer, 0, keep).ConfigureAwait(false);
                            Written += keep;
                        }
                    }
                    await output.FlushAsync().ConfigureAwait(false);
                }
            } catch (Exception error) { Error = error.GetType().Name + ": " + error.Message; }
        }
    }
}
'@
}

function Invoke-DanielProbeProcess {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory=$true)][string]$ProbePath,
        [Parameter(Mandatory=$true)][string]$HostPath,
        [Parameter(Mandatory=$true)][string]$LogDirectory,
        [Parameter(Mandatory=$true)][string]$RunDirectory,
        [Parameter(Mandatory=$true)][string]$StdoutPath,
        [Parameter(Mandatory=$true)][string]$StderrPath,
        [Parameter(Mandatory=$true)][string]$ExpectedProbeSha256,
        [Parameter(Mandatory=$true)][string]$ExpectedHostSha256,
        [ValidateRange(1,120)][int]$TimeoutSeconds=120,
        [ValidateRange(1024,8388608)][long]$MaxLogBytes=8388608
    )
    $answer=[ordered]@{ started=$false; timed_out=$false; exit_code=$null; start_error=$null;
        logs_complete=$false; output_truncated=$false; elapsed_ms=0; kill_error=$null;
        verified_probe_sha256=$null; verified_host_sha256=$null; capture_errors=@();
        stdout_bytes=0; stderr_bytes=0 }
    $watch=[Diagnostics.Stopwatch]::StartNew()
    $held=New-Object 'Collections.Generic.List[System.IDisposable]'
    $process=$null; $stdoutCapture=$null; $stderrCapture=$null
    try {
        Initialize-DanielCaptureType
        # Hold read handles to deny file replacement/writes until the child exits.
        # Check the actual executable copy, not only the source package file.
        foreach ($entry in @(@($ProbePath,$ExpectedProbeSha256,'verified_probe_sha256'), @($HostPath,$ExpectedHostSha256,'verified_host_sha256'))) {
            if ($entry[1] -notmatch '^[0-9a-fA-F]{64}$') { throw 'Invalid expected hash.' }
            $stream=[IO.File]::Open($entry[0], [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::Read)
            [void]$held.Add($stream)
            $algorithm=[Security.Cryptography.SHA256]::Create()
            try { $actual=([BitConverter]::ToString($algorithm.ComputeHash($stream))).Replace('-','').ToLowerInvariant() }
            finally { $algorithm.Dispose() }
            $answer[$entry[2]]=$actual
            if ($actual -ne $entry[1].ToLowerInvariant()) { throw ('Hash mismatch before process start: ' + $entry[0]) }
        }
        $start=New-Object Diagnostics.ProcessStartInfo
        $start.FileName=[IO.Path]::GetFullPath($ProbePath)
        $start.Arguments=(ConvertTo-DanielWindowsArgument -Value ([IO.Path]::GetFullPath($HostPath))) + ' ' +
                         (ConvertTo-DanielWindowsArgument -Value ([IO.Path]::GetFullPath($LogDirectory)))
        $start.WorkingDirectory=[IO.Path]::GetFullPath($RunDirectory)
        $start.UseShellExecute=$false
        $start.CreateNoWindow=$true
        $start.RedirectStandardOutput=$true
        $start.RedirectStandardError=$true
        $process=New-Object Diagnostics.Process
        $process.StartInfo=$start
        if (-not $process.Start()) { throw 'Process.Start returned false.' }
        $answer.started=$true
        $stdoutCapture=[Lemmylevni.Diagnostics.BoundedCapture]::Start($process.StandardOutput.BaseStream,$StdoutPath,$MaxLogBytes)
        $stderrCapture=[Lemmylevni.Diagnostics.BoundedCapture]::Start($process.StandardError.BaseStream,$StderrPath,$MaxLogBytes)
        if (-not $process.WaitForExit($TimeoutSeconds * 1000)) {
            $answer.timed_out=$true
            try { $process.Kill() } catch { $answer.kill_error=$_.Exception.Message }
            [void]$process.WaitForExit(3000)
        }
        if ($process.HasExited) { $answer.exit_code=$process.ExitCode }
        # Descendant/inherited pipe handles cannot hold the wrapper indefinitely.
        $complete=[Threading.Tasks.Task]::WaitAll([Threading.Tasks.Task[]]@($stdoutCapture.Completion,$stderrCapture.Completion),3000)
        $answer.logs_complete=$complete -and -not $stdoutCapture.Error -and -not $stderrCapture.Error
        $answer.stdout_bytes=$stdoutCapture.Total
        $answer.stderr_bytes=$stderrCapture.Total
        $answer.output_truncated=($stdoutCapture.Total -gt $MaxLogBytes) -or ($stderrCapture.Total -gt $MaxLogBytes)
        $answer.capture_errors=@(@($stdoutCapture.Error,$stderrCapture.Error) | Where-Object { $_ })
    } catch {
        $answer.start_error=$_.Exception.Message
    } finally {
        if ($null -ne $process) {
            if ($answer.started) {
                try { if (-not $process.HasExited) { $process.Kill(); [void]$process.WaitForExit(3000) } } catch { $answer.kill_error=$_.Exception.Message }
                try { $process.StandardOutput.Dispose(); $process.StandardError.Dispose() } catch { }
            }
            $process.Dispose()
        }
        foreach ($stream in $held) { $stream.Dispose() }
        $watch.Stop(); $answer.elapsed_ms=$watch.ElapsedMilliseconds
    }
    return [pscustomobject]$answer
}

function Get-DanielSystemInfo {
    $info=[ordered]@{
        collected_utc=[DateTime]::UtcNow.ToString('o')
        os_version=[Environment]::OSVersion.VersionString
        os_64bit=[Environment]::Is64BitOperatingSystem
        process_64bit=[Environment]::Is64BitProcess
        powershell_version=$PSVersionTable.PSVersion.ToString()
        video_controllers=@(); video_query_status='not_available'
    }
    if ([Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT) {
        try {
            $controllers=@(Get-CimInstance -ClassName Win32_VideoController -ErrorAction Stop |
                Select-Object Name, AdapterCompatibility, DriverVersion, AdapterRAM, VideoProcessor)
            $info.video_controllers=$controllers
            $info.video_query_status='queried'
        } catch { $info.video_query_status='query_failed' }
    }
    return [pscustomobject]$info
}

function Write-DanielReportFiles {
    param([Parameter(Mandatory=$true)][string]$RunDirectory, [Parameter(Mandatory=$true)]$Report,
          [Parameter(Mandatory=$true)]$InputIdentity, [Parameter(Mandatory=$true)]$SystemInfo)
    $utf8=New-Object Text.UTF8Encoding($false)
    [IO.File]::WriteAllText((Join-Path $RunDirectory 'sonuc.json'),($Report | ConvertTo-Json -Depth 24),$utf8)
    [IO.File]::WriteAllText((Join-Path $RunDirectory 'input-sha.json'),($InputIdentity | ConvertTo-Json -Depth 16),$utf8)
    [IO.File]::WriteAllText((Join-Path $RunDirectory 'sistem.json'),($SystemInfo | ConvertTo-Json -Depth 12),$utf8)
    $status=$Report.assessment.status
    $meaning=switch ($status) {
        'initialization_accepted' { 'Standart core NGX başlangıcı ve parametre round-trip işlemleri bu bağımsız süreçte kabul edildi.' }
        'unsupported_os' { 'Araç Windows x64 ve 64 bit PowerShell istiyor. Host çalıştırılmadı.' }
        'input_rejected' { 'Dosya/derleme kaydı doğrulaması geçmedi. Probe başlatılmadı.' }
        'timeout' { 'Probe zaman sınırına ulaştı. Bu, MFG veya FPS sonucu değildir.' }
        'process_crash' { 'Probe süreci çöktü. Önceden yazılmış bir başarı satırı kabul edilmedi.' }
        'probe_exception' { 'Probe bir yapılandırılmış istisna kaydetti; başarılı sayılmadı.' }
        'probe_failed' { 'Probe bir başlangıç veya parametre aşamasını reddetti. Aşama ve kod JSON raporundadır.' }
        'protocol_error' { 'Probe çıktısı eksik veya tutarsız. Başarı sonucu verilmedi.' }
        'output_limit' { 'Çıktı boyutu sınırı aşıldı. Kısaltılmış kayıtla başarı sonucu verilmedi.' }
        'capture_incomplete' { 'Çıktı toplama tamamlanmadı. Başarı sonucu verilmedi.' }
        'start_failed' { 'Probe başlatılamadı veya denetleyici işlemi tamamlanamadı.' }
        default { 'Denetleyici sonucu tamamlayamadı. Ayrıntı JSON raporundadır.' }
    }
    $adapterText='Probe tarafından seçilen GPU: bilinmiyor.'
    $adapter=Get-DanielField $Report.assessment 'selected_adapter'
    if ($null -ne $adapter) {
        $description=Get-DanielField $adapter 'description'
        $memory=Get-DanielField $adapter 'dedicated_video_memory'
        $luidHigh=Get-DanielField $adapter 'luid_high'
        $luidLow=Get-DanielField $adapter 'luid_low'
        $adapterText="Probe tarafından seçilen GPU: $description`r`nAyrılmış video belleği (bayt): $memory`r`nLUID (high, low): $luidHigh, $luidLow`r`nBu kayıt, sistemdeki bütün ekran kartlarının listesiyle aynı değildir."
    }
    $text=@"
LEMMYLEVNİ — DANIEL BAĞIMSIZ ÖN KONTROL

Bu araç 1.6.4 ana paket değildir; oyun/mod kurulumu yapmaz.

Durum: $status
$meaning

$adapterText

FG CreateFeature: çalıştırılmadı / bu araç tarafından sınanmadı.
FG EvaluateFeature: çalıştırılmadı / bu araç tarafından sınanmadı.
Present ve oyun: çalıştırılmadı / bu araç tarafından sınanmadı.
MFG'nin çalışması, üretilen kare sayısı ve FPS: bilinmiyor.
SR/Mochi korunumu ve hook izolasyonu: bilinmiyor.
Hostun gerçekten okuduğu config: bilinmiyor; hazırlanmış INI, okunma kanıtı değildir.
Kaynak pointer round-trip kapsamı yalnız null değerlerdir; gerçek GPU kaynakları sınanmadı.

Sarmalayıcı oyun INI'sine, NeuralHub global ayarlarına veya registry'ye yazmaz.
Yüklenen üçüncü taraf hostun bağımsız dosya/hook yan etkileri bu araçla doğrulanmadı.
Herhangi bir dosya veya rapor otomatik gönderilmez.

Bu klasördeki stdout/stderr ham kayıtlardır. ZIP yalnız SONUC.txt, sonuc.json,
stdout.txt, stderr.txt, input-sha.json ve sistem.json içerir. Host/model DLL'i,
INI, bellek dump'ı ve hostun kendi log klasörü otomatik ZIP'e eklenmez.
Yerel yollar ve temel ekran kartı/sürücü bilgileri raporda bulunabilir.

Rapor klasörü: $RunDirectory
"@
    [IO.File]::WriteAllText((Join-Path $RunDirectory 'SONUC.txt'),$text,(New-Object Text.UTF8Encoding($true)))
}

Export-ModuleMember -Function Get-DanielFileSha256, Test-DanielArtifact, Test-DanielHostInput, Read-DanielBuildMetadata, ConvertTo-DanielWindowsArgument, Get-DanielProbeAssessment, Export-DanielReportZip, Invoke-DanielProbeProcess, Get-DanielSystemInfo, Write-DanielReportFiles
