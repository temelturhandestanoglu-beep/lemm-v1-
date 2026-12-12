$ErrorActionPreference = 'Stop'
$root = (Get-Location).Path
$bin = Join-Path $root 'bin'
$exe = Join-Path $root 'dx9_x86_smoke.exe'
function Invoke-Scene([string]$Name,[string[]]$Options,[int]$N=320) {
    $hostdir=Join-Path $root "$Name\OptiScaler64"
    New-Item -Force -ItemType Directory -Path $hostdir | Out-Null
    Copy-Item $exe $Name
    if ($Name -ne 'native') {
        Copy-Item "$bin\d3d9.dll" $Name
        Copy-Item "$bin\OptiScalerDx9Host.exe","$bin\OptiScaler.dll" $hostdir
        @('[Log]','LogToFile=true','LogLevel=1','[Menu]','Language=en','[DlssNr]','Enabled=false',
          '[FrameGen]','Enabled=false','[Dx9X86]','SharedMemory=1') | Set-Content "$hostdir\OptiScaler.ini" -Encoding ascii
        if ($Name -ne 'restart') { $Options+=@('--expect-bridged') }
        $Options+=@('--screen')
    }
    Push-Location $Name
    try {
        Write-Host "CASE $Name $Options"
        $out=& .\dx9_x86_smoke.exe --size 640x360 --timeout 240 --frames $N @Options
        $rc=$LASTEXITCODE
        $out | Write-Host
        $report=$out -join ' '
        if ($rc -ne 0) { throw "$Name exit $rc" }
        if ($Name -ne 'native') {
            $expected=if ($Name -eq 'restart') { 'hostStarts=2 faults=1 disabled=0 transport=2' } else { 'faults=0 disabled=0 transport=2' }
            if ($report -notmatch $expected -or $report -notmatch 'unhooked=0' -or $report -cmatch '\bSKIP\b' -or $report -match 'keysSkipped=[1-9]') {
                throw 'Host did not present without failures on shared memory'
            }
            if ($Name -eq 'input' -or $Name -eq 'debounce') {
                if ($report -notmatch 'state=4 menuFrames=(\d+) ') { throw 'Menu did not return to closed state' }
                $openFrames=[int]$Matches[1]
                $target=if ($Name -eq 'debounce') {150} else {60}
                if ([math]::Abs($openFrames-$target) -gt 6) { throw "Unexpected menu duration $openFrames vs $target" }
                $toggles=@(Select-String -Path "$hostdir\OptiScaler.log" -Pattern 'Menu key pressed, (opening|closing) ImGui')
                $toggles.Line | Write-Host
                if ($toggles.Count -ne 2) { throw "Expected two actual toggles, got $($toggles.Count)" }
                Write-Host "MENU $Name open frames $openFrames, two transitions"
            }
            if ($Name -eq 'borderless') {
                if ($report -notmatch 'created with windowed 1' -or !(Select-String -Path "$hostdir\dx9-host.log" -Pattern 'at interval 1,')) {throw 'Unexpected fullscreen conversion'}
            }
            if (Get-ChildItem -Path $hostdir -Filter 'XeFG-*.csv') { throw 'Off path left a trace' }
            if (!(Select-String -Path "$hostdir\dx9-host.log" -Pattern 'presented')) { throw 'No host presentation' }
        }
    } finally {
        foreach($log in 'dx9-host.log','dx9-x86.log','OptiScaler.log') {
            if(Test-Path "$hostdir\$log") { Get-Content "$hostdir\$log" -Tail 8 | Write-Host }
        }
        Pop-Location
    }
}
$caseFailures = [System.Collections.Generic.List[string]]::new()
function Check-Scene([string]$Name,[string[]]$Options,[int]$N=320) {
    try { Invoke-Scene $Name $Options $N }
    catch { $caseFailures.Add("$Name failed with $($_.Exception.Message)") }
}
Check-Scene 'native' @('--native') 120
Check-Scene 'pipelined' @('--vsync')
Check-Scene 'resize' @('--reset-at','150','800x450') 480
Check-Scene 'lost' @('--lose-device-at','120') 450
Check-Scene 'window' @('--window-thread','--vsync')
Check-Scene 'recreate' @('--recreate-at','200') 520
# menu_common.cpp rejects shortcut releases within 1000 ms. This program sends
# the second Insert 60 frames later. Give that pair >1 second even on fast CI.
Check-Scene 'input' @('--vsync','--work','22','--menu-at','80','--poll-key','0x57') 450
# Keep fast polling in its own run. Only keys at 60 and 210 should toggle.
Check-Scene 'debounce' @('--vsync','--key-at','60','0x2D','--key-at','72','0x2D','--key-at','210','0x2D') 340
Check-Scene 'minimize' @('--vsync','--minimize-at','120','220') 450
Check-Scene 'restart' @('--vsync','--work','10','--kill-host-at','200') 900
Check-Scene 'borderless' @('--fullscreen','--interval','1','--work','3') 7200
if ($caseFailures.Count) { throw ($caseFailures -join ' / ') }
Write-Host 'D3D9 end-to-end passed with NR, FG and experiments off'
