#requires -Version 7.0
<#!
Lemmylevni 1.02 dış zamanlama yakalaması. PresentMon 2.x veya 3.x console gerektirir.
DRED, oyunun D3D12 cihazı kurulmadan önce INI'de seçilmiş olmalıdır. Bu betik çalışan
cihazda DRED etkinleştiğini varsaymaz; oyun ayarlarını değiştirmez.
!#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$PresentMonPath,
    [Parameter(Mandatory)][ValidateRange(1,2147483647)][int]$GameProcessId,
    [ValidateRange(5,3600)][int]$DurationSeconds = 60,
    [Parameter(Mandatory)][string]$OutputDirectory,
    [string[]]$LogPath = @(),
    [switch]$PlanOnly
)
$ErrorActionPreference = 'Stop'
$sessionName = 'Lemmylevni102-' + [guid]::NewGuid().ToString('N')
$csvPath = Join-Path $OutputDirectory 'presentmon.csv'
$arguments = @('--process_id', [string]$GameProcessId, '--output_file', $csvPath,
    '--v1_metrics', '--qpc_time', '--timed', [string]$DurationSeconds,
    '--terminate_after_timed', '--terminate_on_proc_exit', '--no_console_stats', '--session_name', $sessionName)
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
$metadata = [ordered]@{ schema=1; version='1.02'; os='Windows'; capture_completed=$false;
    process_id=$GameProcessId; process_name=$target.ProcessName; process_start_utc=$targetStart;
    duration_seconds=$DurationSeconds; started_utc=[datetime]::UtcNow.ToString('o');
    qpc_frequency=[Diagnostics.Stopwatch]::Frequency; qpc_start=[Diagnostics.Stopwatch]::GetTimestamp();
    presentmon_path=$exe; presentmon_sha256=(Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLowerInvariant();
    presentmon_version=[Diagnostics.FileVersionInfo]::GetVersionInfo($exe).FileVersion;
    arguments=$arguments; timed_out=$false; logs=@(); log_errors=@(); product_stability_verified=$false }
$process = [Diagnostics.Process]::new()
try {
    $process.StartInfo.FileName=$exe
    $process.StartInfo.UseShellExecute=$false
    $process.StartInfo.RedirectStandardOutput=$true
    $process.StartInfo.RedirectStandardError=$true
    foreach ($argument in $arguments) { $process.StartInfo.ArgumentList.Add($argument) }
    if (-not $process.Start()) { throw 'PresentMon başlatılamadı.' }
    $stdout=$process.StandardOutput.ReadToEndAsync();$stderr=$process.StandardError.ReadToEndAsync()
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
    $process.Dispose()
    if (Test-Path -LiteralPath $arguments[3]) { $metadata.csv=FileRecord $arguments[3] }
    $index=0
    foreach ($entry in $offsets) {
        try {
            $file=Get-Item -LiteralPath $entry.path
            $rotated=($file.CreationTimeUtc.Ticks -ne $entry.created -or $file.Length -lt $entry.length)
            $begin=if ($rotated) {0L} else {[long]$entry.length}
            $count=[long]$file.Length-$begin;$truncated=$count -gt 16MB
            if ($truncated) {$begin=$file.Length-16MB;$count=16MB}
            $stream=[IO.File]::Open($entry.path,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::ReadWrite)
            try {
                [void]$stream.Seek($begin,[IO.SeekOrigin]::Begin)
                $buffer=[byte[]]::new([int]$count);$read=0
                while ($read -lt $buffer.Length) {$n=$stream.Read($buffer,$read,$buffer.Length-$read);if ($n -eq 0) {break};$read+=$n}
                $destination=Join-Path $OutputDirectory ('internal-{0:D2}.log' -f $index)
                if ($read -eq 0) {[IO.File]::WriteAllBytes($destination,[byte[]]::new(0))}
                else {[IO.File]::WriteAllBytes($destination,$buffer[0..($read-1)])}
            } finally {$stream.Dispose()}
            $record=FileRecord $destination;$record.truncated=$truncated;$record.rotated=$rotated;$record.source=$entry.path
            $metadata.logs+=,$record;$index++
        } catch { $metadata.log_errors+=,$_.Exception.Message }
    }
    $metadata | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $OutputDirectory 'capture.json') -Encoding utf8
}
if (-not $metadata.capture_completed) { throw 'Yakalama tamamlanmadı; capture.json hata kaydını içeriyor.' }
Write-Output (Join-Path $OutputDirectory 'capture.json')
