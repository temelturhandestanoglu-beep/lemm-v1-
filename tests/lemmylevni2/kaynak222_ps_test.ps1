# İki kontrollü süreç. Yardımcıdaki WDDM hatası oyun ölçümünü kesmemeli.
param([Parameter(Mandatory)][string]$OutputCsv)
$ErrorActionPreference = 'Stop'
$gameId = $PID + 1
$hostId = $PID + 2
function Get-Process([int]$Id) {
    $process = [pscustomobject]@{
        StartTime=[datetime]::new(2026,1,1); PrivateMemorySize64=4096
        HandleCount=8; Threads=@(1,2); HasExited=$false
    }
    $process | Add-Member -MemberType ScriptMethod -Name Dispose -Value {}
    return $process
}
function Get-CimInstance([string]$Class, [string]$Filter, [int]$OperationTimeoutSec) {
    if ($Class -eq 'Win32_Process' -and $Filter -eq "ProcessId=$hostId") {
        return [pscustomobject]@{Name='OptiScalerDx9Host.exe'; ParentProcessId=$gameId}
    }
    if ($Filter -notmatch "pid_${gameId}_%") { throw 'Yardımcı sayaçları yok' }
    [pscustomobject]@{Name="pid_${gameId}_luid_0_phys_0"; DedicatedUsage=42}
    [pscustomobject]@{Name="pid_${hostId}_luid_0_phys_0"; DedicatedUsage=99}
}
& (Join-Path $PSScriptRoot '../../tools/kaynak222.ps1') -GamePid $gameId -HelperPid $hostId -Scenario double -Mode OFF -Resolution 1440p -Seconds 11 -WarmSeconds 1 -Interval 1 -OutFile $OutputCsv
$samples = @(Import-Csv -LiteralPath $OutputCsv | Where-Object { $_.phase -eq 'sample' })
$gpu = @($samples | Where-Object { $_.metric -like 'DedicatedUsage.*' })
if ($gpu.Count -lt 8 -or @($gpu | Where-Object { $_.role -ne 'game' -or $_.value -ne '42' }).Count) {
    throw 'Oyun ve yardımcı GPU sayaçları karıştı veya örnek eksik'
}
if (@($samples | Where-Object { $_.role -eq 'host' -and $_.metric -eq 'private' }).Count -ne $gpu.Count) {
    throw 'Yardımcı RAM örnekleri eksik'
}
Write-Output 'PASS iki rol, bir WDDM hatası, diğer süreç korunuyor'
