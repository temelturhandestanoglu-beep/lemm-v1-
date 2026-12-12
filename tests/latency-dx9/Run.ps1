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
        $Options+=@('--expect-bridged')
    }
    Push-Location $Name
    try {
        Write-Host "CASE $Name $Options"
        $out=& .\dx9_x86_smoke.exe --size 640x360 --timeout 100 --frames $N @Options
        $rc=$LASTEXITCODE
        $out | Write-Host
        $report=$out -join ' '
        if ($rc -ne 0) { throw "$Name exit $rc" }
        if ($Name -ne 'native') {
            if ($report -notmatch 'faults=0 disabled=0 transport=2' -or $report -notmatch 'unhooked=0') {
                throw 'Host did not present without failures on shared memory'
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
Write-Host 'D3D9 end-to-end passed with NR, FG and experiments off'
