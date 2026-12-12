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
            if ($report -notmatch $expected -or $report -notmatch 'unhooked=0' -or $report -match 'SKIP') {
                throw 'Host did not present without failures on shared memory'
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
Invoke-Scene 'native' @('--native') 120
Invoke-Scene 'pipelined' @('--vsync')
Invoke-Scene 'resize' @('--reset-at','150','800x450') 480
Invoke-Scene 'lost' @('--lose-device-at','120') 450
Invoke-Scene 'window' @('--window-thread','--vsync')
Invoke-Scene 'recreate' @('--recreate-at','200') 520
Invoke-Scene 'input' @('--vsync','--menu-at','80','--poll-key','0x57') 450
Invoke-Scene 'minimize' @('--vsync','--minimize-at','120','220') 450
Invoke-Scene 'restart' @('--vsync','--work','10','--kill-host-at','200') 900
Invoke-Scene 'borderless' @('--fullscreen','--interval','1','--work','3') 7200
Write-Host 'D3D9 end-to-end passed with NR, FG and experiments off'
