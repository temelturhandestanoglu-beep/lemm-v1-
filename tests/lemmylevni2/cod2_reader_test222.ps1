# Controlled reader faults. The fixture owns its own scratch file and process.
param([string]$Fixture)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if ($Fixture) {
    $lock = [IO.File]::Open((Join-Path $Fixture 'locked.log'), 'Create', 'Write', 'None')
    try {
        [IO.File]::WriteAllText((Join-Path $Fixture 'ready'), '1')
        $timer = [Diagnostics.Stopwatch]::StartNew()
        while (![IO.File]::Exists((Join-Path $Fixture 'finish'))) {
            if ($timer.ElapsedMilliseconds -gt 20000) { throw 'Fixture release timeout' }
            [Threading.Thread]::Sleep(20)
        }
        $bytes = [Text.Encoding]::ASCII.GetBytes("complete`n")
        $lock.Write($bytes,0,$bytes.Length)
    } finally { $lock.Dispose() }
    exit 0
}

. (Join-Path $PSScriptRoot 'cod2_reader222.ps1')
$case = 'test'
$dir = Join-Path ([IO.Path]::GetTempPath()) ('cod2-reader-' + [guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($dir)
$timeline = Join-Path $dir 'events.jsonl'
$rejected = 0
function Reject([string]$Reason, [scriptblock]$Check) {
    try { & $Check | Out-Null } catch {
        if ($_.Exception.Message -notlike "$Reason*") { throw }
        $script:rejected++
        Write-Host "Expected failure: $Reason"
        return
    }
    throw "False negative: $Reason"
}

# Synthetic Ex session with 108 generations and both sampled Present records.
$stamp = '09:00:00.000'
$client = @('DX9 pid=10 ex=1 ready=2 native_startup=18')
$proxy = @("$stamp first frame presented by the host")
$helper = @("$stamp host 11 for game 10, OptiScaler.dll loaded", "$stamp device ready for window 001200A8 of pid 10")
foreach ($i in 1..108) {
    $client += "DX9 generation=$i size=1024x768 format=22 transport=1 reset_us=1 input_gap_us=1 first_ack_us=1 frames=8 fg_flagged=0"
    $proxy += "$stamp stage ${i}: 1024x768 D3D9 format 22 through a shared texture: ready"
    $helper += "$stamp stage ${i}: 1024x768 format 87 through a shared texture"
    if ($i -eq 1 -or $i -eq 75) {
        $n = if ($i -eq 1) { 1 } else { 600 }
        $helper += "$stamp frame $n presented ($n so far) at interval 0, Present 00000000, menu 0, frame generation 0"
    }
}
$client += 'DX9 drained=867 utc_filetime=133725585250000000'
$client += 'PASS DX9 bridge stages=108 frames=864 native_after_startup=0 host_starts=1 present_us max=1 p95=1 p99=1 above_33.3ms=0 above_50ms=0 above_100ms=0'
$client += 'DX9 shutdown utc_filetime=133725585250000010'
$ok = @{Client=$client; Proxy=$proxy; Helper=$helper; GameId=10; HelperId=11; GameExit=0; HelperExit=0; Mode='ex'; Rounds=12; Frames=8; NoFg=$true}
$verified = Confirm-Dx9Record @ok
if ($verified.acks -ne 867 -or $verified.samples -ne 2 -or $verified.generations -ne 108) { throw 'Wrong clean counts' }
function Change([string]$Field, $Value) {
    $bad = $ok.Clone()
    $bad[$Field] = $Value
    Confirm-Dx9Record @bad
}
Reject 'DX9 client exit' { Change GameExit 1 }
Reject 'DX9 helper exit' { Change HelperExit 7 }
Reject 'DX9 helper exit' {
    $failed = $ok.Clone()
    $failed.HelperExit = 1
    $failed.Helper = $helper + "$stamp pipe closed or malformed request; leaving" + "$stamp host leaving with 1 after 867 frames"
    Confirm-Dx9Record @failed
}
Reject 'DX9 wrong host identity' { Change HelperId 12 }
Reject 'DX9 wrong host identity' { Change Helper ($helper + $helper[0]) }
Reject 'DX9 unexpected surface generations' { Change Helper $helper[0..($helper.Count-2)] }
Reject 'DX9 unmatched host generation' { Change Helper ($helper -replace 'stage 108:', 'stage 107:') }
Reject 'DX9 unmatched client generation' { Change Client ($client -replace 'generation=108 ', 'generation=107 ') }
Reject 'DX9 Present status' { Change Helper ($helper -replace 'Present 00000000', 'Present 887A0005') }
Reject 'DX9 incomplete Present count' { Change Helper ($helper -notmatch ' frame 600 ') }
Reject 'DX9 incomplete drain' { Change Client ($client -replace 'drained=867','drained=866') }
Reject 'DX9 client identity or length' { Change Client @($client[-2]) }
Reject 'DX9 incomplete host trailer' { Change Helper ($helper + "$stamp host leaving with 0 after 100 frames") }
Reject 'DX9 incomplete host record' { Change Helper ($helper + "$stamp host leav") }

$path = Join-Path $dir 'partial.log'
Reject 'DX9 log timeout' { Read-Dx9Record $path 50 }
[IO.File]::WriteAllText($path,'truncated')
Reject 'DX9 incomplete line' { Read-Dx9Record $path }
$child = Start-Process -FilePath (Get-Process -Id $PID).Path -PassThru -ArgumentList @(
    '-NoProfile','-NonInteractive','-File',('"' + $PSCommandPath + '"'),'-Fixture',('"' + $dir + '"'))
[void]$child.Handle
try {
    $timer = [Diagnostics.Stopwatch]::StartNew()
    while (![IO.File]::Exists((Join-Path $dir 'ready'))) {
        if ($child.WaitForExit(20) -or $timer.ElapsedMilliseconds -gt 15000) { throw 'Fixture did not start' }
    }
    $path = Join-Path $dir 'locked.log'
    Reject 'DX9 log timeout' { Read-Dx9Record $path 100 }
    Reject 'DX9 helper timeout' { Wait-Dx9Child $child 100 }
    [IO.File]::WriteAllText((Join-Path $dir 'finish'), '1')
    Wait-Dx9Child $child 5000
    if ($child.ExitCode -ne 0 -or (Read-Dx9Record $path) -ne 'complete') { throw 'Delayed release was not read' }
} finally {
    if (!$child.HasExited) {
        $child.Kill()
        if (!$child.WaitForExit(5000)) { throw 'Fixture cleanup timeout' }
    }
    $child.Dispose()
}
if ($rejected -ne 18) { throw "Negative test count: $rejected" }
Write-Host "PASS DX9 reader clean=1 delayed=1 rejected=$rejected missed=0 false_positives=0"
