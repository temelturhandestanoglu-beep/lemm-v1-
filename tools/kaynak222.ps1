# Harici ve sonlu ölçüm. Sistem veya oyun ayarlarını değiştirmez.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][int]$GamePid,
    [int]$HelperPid = 0,
    [Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_.+-]{1,64}$')][string]$Scenario,
    [Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_.+-]{1,64}$')][string]$Mode,
    [Parameter(Mandatory)][ValidateSet('1080p','1440p','2160p','variable')][string]$Resolution,
    [Parameter(Mandatory)][string]$OutFile,
    [ValidateRange(8,86400)][int]$Seconds = 7200,
    [ValidateRange(1,60)][int]$Interval = 5,
    [ValidateRange(0,3600)][int]$WarmSeconds = 120
)
$ErrorActionPreference = 'Stop'
if ($GamePid -le 0 -or $HelperPid -lt 0 -or $GamePid -eq $HelperPid -or
    $GamePid -eq $PID -or $HelperPid -eq $PID) { throw 'Geçersiz hedef PID' }
if ($Seconds -lt $WarmSeconds + 8*$Interval) { throw 'Isınmadan sonra en az sekiz örnek gerekli' }
if (Test-Path -LiteralPath $OutFile) { throw 'Var olan kayıt değiştirilemez' }
if ($Mode -eq 'off') { $Mode = 'off' }
$Resolution = $Resolution.ToLowerInvariant()
$targets = @{'game' = $GamePid}
if ($HelperPid) {
    $helper = Get-CimInstance Win32_Process -Filter "ProcessId=$HelperPid"
    if ($helper.Name -ne 'OptiScalerDx9Host.exe' -or $helper.ParentProcessId -ne $GamePid) {
        throw 'Yardımcı bu oyuna ait değil'
    }
    $targets['host'] = $HelperPid
}
$birth = @{}
foreach ($id in $targets.Values) {
    $birth[$id] = (Get-Process -Id $id).StartTime.ToUniversalTime().Ticks
}
if ($HelperPid -and $birth[$HelperPid] -lt $birth[$GamePid]) {
    throw 'Yardımcı oyun sürecinden daha eski'
}
$session = [guid]::NewGuid().ToString('N')
$clock = [Diagnostics.Stopwatch]::StartNew()
function New-Sample([string]$Name, [string]$Unit, [UInt64]$Value) {
    [pscustomobject][ordered]@{
        session=$session; pid=$id; role=$role; scenario=$Scenario; resolution=$Resolution
        mode=$Mode; t_ms=$stamp; cycle=0; phase=$phase; metric=$Name; unit=$Unit
        value=$Value; owner=''; generation=''; allocation=''
    }
}
$unavailable = @{}
$reported = @{}
$sampleCount = 0
while ($clock.Elapsed.TotalSeconds -lt $Seconds) {
    $stamp = $clock.ElapsedMilliseconds
    $phase = if ($stamp -lt $WarmSeconds*1000) { 'warm' } else { 'sample' }
    foreach ($role in $targets.Keys) {
        $id = $targets[$role]
        $p = Get-Process -Id $id
        if ($birth[$id] -ne $p.StartTime.ToUniversalTime().Ticks) { throw 'Hedef süreç değişti' }
        $sample = @(
            New-Sample 'private' 'B' $p.PrivateMemorySize64
            New-Sample 'handles' 'count' $p.HandleCount
            New-Sample 'threads' 'count' $p.Threads.Count
        )
        if (-not $unavailable[$role]) {
            try {
                $rows = Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUProcessMemory -Filter "Name LIKE 'pid_${id}_%'" -OperationTimeoutSec 10
                foreach ($row in $rows) {
                    if ($row.Name -notmatch "^pid_${id}_(?<device>[A-Za-z0-9_]+)$") { continue }
                    $device = $Matches.device
                    foreach ($counter in 'DedicatedUsage','SharedUsage','LocalUsage','NonLocalUsage') {
                        if ($null -ne $row.$counter) {
                            $sample += New-Sample "$counter.$device" 'B' $row.$counter
                            if ($phase -eq 'sample') { $reported[$role] = $true }
                        }
                    }
                }
            } catch {
                $unavailable[$role] = $true
                Write-Warning "$role WDDM süreç sayaçları alınamadı. Eksik GPU verisi sıfır sayılmadı."
            }
        }
        if ($p.HasExited) { throw 'Örnek alınırken süreç sonlandı' }
        $sample | Export-Csv -LiteralPath $OutFile -Encoding UTF8 -NoTypeInformation -Append
        $p.Dispose()
    }
    if ($phase -eq 'sample') { ++$sampleCount }
    $left = $Seconds*1000 - $clock.ElapsedMilliseconds
    if ($left -gt 0) { Start-Sleep -Milliseconds ([Math]::Min([long]($Interval*1000),[long]$left)) }
}
foreach ($role in $targets.Keys) {
    if (-not $reported[$role]) { Write-Warning "$role GPU ölçülemedi" }
}
if ($sampleCount -lt 8) { throw 'Yetersiz örnek' }
Write-Output "$session $sampleCount örnek. GPU işinin tamamlanması için bağımsız kayıt gerekli."
