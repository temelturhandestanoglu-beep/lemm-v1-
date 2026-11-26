#requires -Version 7.0
<#!
Lemmylevni 1.03 dış zamanlama yakalaması. FrameType ve display metadata destekli PresentMon gerektirir.
DRED, oyunun D3D12 cihazı kurulmadan önce INI'de seçilmiş olmalıdır. Bu betik çalışan
cihazda DRED etkinleştiğini varsaymaz; oyun ayarlarını değiştirmez.
!#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$PresentMonPath,
    [Parameter(Mandatory)][ValidateRange(1,2147483647)][int]$GameProcessId,
    [ValidateRange(5,7200)][int]$DurationSeconds = 60,
    [Parameter(Mandatory)][string]$OutputDirectory,
    [string[]]$LogPath = @(),
    [ValidateSet("stability","benchmark")][string]$Mode="benchmark",
    [string]$SpawnedHostPath,
    [switch]$PlanOnly
)
$ErrorActionPreference = 'Stop'
$sessionName = 'Lemmylevni103-' + [guid]::NewGuid().ToString('N')
$csvPath = Join-Path $OutputDirectory 'presentmon.csv'
$arguments = @('--process_id', [string]$GameProcessId, '--output_file', $csvPath,
    '--track_frame_type', '--write_display_metadata', '--qpc_time', '--timed', [string]$DurationSeconds,
    '--terminate_after_timed', '--terminate_on_proc_exit', '--no_console_stats', '--session_name', $sessionName)
if($SpawnedHostPath){
    # Start ETW before the x86 game resumes. Bind the spawned process using its actual
    # parent, full image path, creation time and PID before any rows are accepted.
    $arguments[0]='--process_name';$arguments[1]=[IO.Path]::GetFileName($SpawnedHostPath)
}
if ($PlanOnly) {
    @{ executable=$PresentMonPath; arguments=$arguments; output=$OutputDirectory; executed=$false } |
        ConvertTo-Json -Depth 5
    exit 0
}
if (-not $IsWindows) { throw 'ETW yakalaması Windows gerektirir.' }
$exe = (Resolve-Path -LiteralPath $PresentMonPath).Path
if (Test-Path -LiteralPath $OutputDirectory) { throw 'Çıktı dizini yeni olmalı; önceki kanıtın üzerine yazılmaz.' }
$target = Get-Process -Id $GameProcessId -ErrorAction Stop
$targetStart = $target.StartTime.ToUniversalTime().ToString('o')
$offsets = @()
foreach ($path in $LogPath) {
    $item = Get-Item -LiteralPath $path -ErrorAction Stop
    if ($item.PSIsContainer) { throw 'Günlük yolu dosya olmalı.' }
    $offsets += @{path=$item.FullName;length=$item.Length;created=$item.CreationTimeUtc.Ticks}
}
New-Item -ItemType Directory -Path $OutputDirectory | Out-Null
$OutputDirectory = (Resolve-Path -LiteralPath $OutputDirectory).Path
$arguments[3] = Join-Path $OutputDirectory 'presentmon.csv'
function FileRecord([string]$path) {
    $file = Get-Item -LiteralPath $path
    return @{file=$file.Name;bytes=$file.Length;sha256=(Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()}
}
$metadata = [ordered]@{ schema=103; collector_version='1.03'; mode=$Mode; os='Windows'; capture_completed=$false;
    process_id=$GameProcessId; process_name=$target.ProcessName; process_start_utc=$targetStart;
    duration_seconds=$DurationSeconds; diagnostics=@(); started_utc=[datetime]::UtcNow.ToString('o');
    qpc_frequency=[Diagnostics.Stopwatch]::Frequency; qpc_start=[Diagnostics.Stopwatch]::GetTimestamp();
    presentmon_path=$exe; presentmon_sha256=(Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLowerInvariant();
    presentmon_version=[Diagnostics.FileVersionInfo]::GetVersionInfo($exe).FileVersion;
    arguments=$arguments; timed_out=$false; logs=@(); log_errors=@(); product_stability_verified=$false }
$process = [Diagnostics.Process]::new()
$didStart=$false
try {
    $process.StartInfo.FileName=$exe
    $process.StartInfo.UseShellExecute=$false
    $process.StartInfo.RedirectStandardOutput=$true
    $process.StartInfo.RedirectStandardError=$true
    foreach ($argument in $arguments) { $process.StartInfo.ArgumentList.Add($argument) }
    if (-not $process.Start()) { throw 'PresentMon başlatılamadı.' }
    $didStart=$true
    $stdout=$process.StandardOutput.ReadToEndAsync();$stderr=$process.StandardError.ReadToEndAsync()
    $ready=$false
    $limit=[Diagnostics.Stopwatch]::StartNew()
    while(-not $process.HasExited -and $limit.Elapsed.TotalSeconds -lt 12) {
        & "$env:SystemRoot/System32/logman.exe" query $sessionName -ets *> $null
        if($LASTEXITCODE -eq 0){$ready=$true;break}
        [Threading.Thread]::Sleep(50)
    }
    if($ready){
        [IO.File]::WriteAllText((Join-Path $OutputDirectory 'etw-ready'),$sessionName)
    }
    $metadata.etw_session_observed=$ready
    if($SpawnedHostPath) {
        $hostImage=(Resolve-Path -LiteralPath $SpawnedHostPath).Path
        $metadata.parent_process_id=$GameProcessId
        $metadata.parent_process_start_utc=$targetStart
        $metadata.host_path=$hostImage
        $metadata.process_id=0
        $hostTimer=[Diagnostics.Stopwatch]::StartNew()
        while($hostTimer.Elapsed.TotalSeconds -lt [Math]::Min(60,$DurationSeconds) -and -not $process.HasExited) {
            $children=@(Get-CimInstance Win32_Process -Filter "ParentProcessId=$GameProcessId" |
                Where-Object {$_.ExecutablePath -and $_.ExecutablePath -eq $hostImage})
            if($children.Count -gt 1){throw 'Birden fazla çizim host süreci var.'}
            if($children.Count -eq 1) {
                $target=Get-Process -Id $children[0].ProcessId -ErrorAction Stop
                $targetStart=$target.StartTime.ToUniversalTime().ToString('o')
                $metadata.process_id=$target.Id;$metadata.process_name=$target.ProcessName
                $metadata.process_start_utc=$targetStart
                $metadata.host_sha256=(Get-FileHash -LiteralPath $hostImage -Algorithm SHA256).Hash.ToLowerInvariant()
                break
            }
            [Threading.Thread]::Sleep(100)
        }
        if(-not $metadata.process_id){throw 'Doğrulanmış oyun alt süreci gözlenmedi.'}
    }
    if (-not $process.WaitForExit(($DurationSeconds+30)*1000)) {
        $metadata.timed_out=$true
        $process.Kill($true)
        if (-not $process.WaitForExit(5000)) { throw 'PresentMon kapanışı bekleme sınırını aştı.' }
    }
    if (-not $stdout.Wait(5000) -or -not $stderr.Wait(5000)) {
        $metadata.timed_out=$true
        throw 'PresentMon günlük akışı kapanmadı.'
    }
    [IO.File]::WriteAllText((Join-Path $OutputDirectory 'presentmon-stdout.log'),$stdout.GetAwaiter().GetResult())
    [IO.File]::WriteAllText((Join-Path $OutputDirectory 'presentmon-stderr.log'),$stderr.GetAwaiter().GetResult())
    $metadata.presentmon_exit_code=$process.ExitCode
    $metadata.capture_completed=($process.ExitCode -eq 0 -and -not $metadata.timed_out -and (Test-Path -LiteralPath $arguments[3]))
} catch {
    $metadata.error=$_.Exception.Message
    if ($null -eq $metadata.presentmon_exit_code) { $metadata.presentmon_exit_code=-1 }
} finally {
    $metadata.qpc_end=[Diagnostics.Stopwatch]::GetTimestamp()
    $metadata.ended_utc=[datetime]::UtcNow.ToString('o')
    if($didStart -and -not $process.HasExited){$process.Kill($true);[void]$process.WaitForExit(5000)}
    $process.Dispose()
    if (Test-Path -LiteralPath $arguments[3]) { $metadata.csv=FileRecord $arguments[3] }
    $index=0
    foreach ($entry in $offsets) {
        try {
            $file=Get-Item -LiteralPath $entry.path
            $rotated=($file.CreationTimeUtc.Ticks -ne $entry.created -or $file.Length -lt $entry.length)
            $begin=if ($rotated) {0L} else {[long]$entry.length}
            $count=[long]$file.Length-$begin
            $truncated=$count -gt 2GB
            if ($truncated) {$begin=$file.Length-2GB;$count=2GB}
            $stream=[IO.File]::Open($entry.path,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::ReadWrite)
            $destination=Join-Path $OutputDirectory ('internal-{0:D2}.log' -f $index)
            try {
                [void]$stream.Seek($begin,[IO.SeekOrigin]::Begin)
                $dest=[IO.File]::Create($destination)
                try {
                    $buffer=[byte[]]::new(128KB)
                    while($count -gt 0) {
                        $n=$stream.Read($buffer,0,[int][Math]::Min($count,$buffer.Length))
                        if($n -eq 0){throw 'Günlük kopyası eksik.'}
                        $dest.Write($buffer,0,$n); $count-=$n
                    }
                } finally {$dest.Dispose()}
            } finally {$stream.Dispose()}
            $record=FileRecord $destination;$record.truncated=$truncated;$record.rotated=$rotated;$record.source=$entry.path
            $metadata.logs+=,$record;$index++
        } catch { $metadata.log_errors+=,$_.Exception.Message }
    }
    foreach ($name in @('presentmon-stdout.log','presentmon-stderr.log')) {
        $path=Join-Path $OutputDirectory $name
        if(Test-Path -LiteralPath $path){$metadata.diagnostics+=,(FileRecord $path)}
    }
    try {
        $gpus=@(Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion,PNPDeviceID)
        $gpuFile=Join-Path $OutputDirectory 'windows-adapters.json'
        ConvertTo-Json -InputObject $gpus -Depth 5 | Set-Content -LiteralPath $gpuFile -Encoding utf8
        $metadata.adapter_inventory=FileRecord $gpuFile
    } catch {$metadata.inventory_error=$_.Exception.Message}
    try {
        # EventLogReader returns an empty set on a successful zero-event query.
        $start=[DateTimeOffset]::Parse($metadata.started_utc).UtcDateTime.ToString('o')
        $end=[DateTimeOffset]::Parse($metadata.ended_utc).UtcDateTime.ToString('o')
        $xpath="*[System[(EventID=4101 or EventID=1001) and TimeCreated[@SystemTime >= '$start' and @SystemTime <= '$end']]]"
        $rows=@()
        foreach($channel in @('System','Application')) {
            $query=[Diagnostics.Eventing.Reader.EventLogQuery]::new($channel,[Diagnostics.Eventing.Reader.PathType]::LogName,$xpath)
            $reader=[Diagnostics.Eventing.Reader.EventLogReader]::new($query)
            try {
                while($null -ne ($item=$reader.ReadEvent())){
                    try {$rows+=@{channel=$channel;id=$item.Id;provider=$item.ProviderName;xml=$item.ToXml()}}
                    finally {$item.Dispose()}
                }
            } finally {$reader.Dispose()}
        }
        $osFile=Join-Path $OutputDirectory 'windows-events.json'
        ConvertTo-Json -InputObject $rows -Depth 5 | Set-Content -LiteralPath $osFile -Encoding utf8
        $metadata.windows_events=FileRecord $osFile
    } catch {$metadata.windows_events_error=$_.Exception.Message}
    try {
        $same=Get-Process -Id $metadata.process_id -ErrorAction Stop
        $metadata.process_continuous=($targetStart -eq $same.StartTime.ToUniversalTime().ToString('o'))
    } catch {$metadata.process_continuous=$false}
    $metadata | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $OutputDirectory 'capture.json') -Encoding utf8
}
$manifest=Join-Path $OutputDirectory 'capture.json'
(Get-FileHash -LiteralPath $manifest -Algorithm SHA256).Hash.ToLowerInvariant() |
    Set-Content -LiteralPath (Join-Path $OutputDirectory 'capture.sha256') -Encoding ascii
if (-not $metadata.capture_completed) { throw 'Yakalama tamamlanmadı; capture.json hata kaydını içeriyor.' }
Write-Output (Join-Path $OutputDirectory 'capture.json')
