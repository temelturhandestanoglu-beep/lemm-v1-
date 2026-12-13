param([string]$Full, [string]$Package)
$ErrorActionPreference = 'Stop'
$root = Join-Path $env:TEMP ('sdr-' + [guid]::NewGuid().ToString('N'))
foreach ($arch in @('86','64')) {
    $game = Join-Path $root "game$arch"
    $homeDir = if ($arch -eq '86') { Join-Path $game 'OptiScaler64' } else { $game }
    $models = Join-Path $homeDir 'dlssnr-amd'
    New-Item -ItemType Directory -Path $models -Force | Out-Null
    $exe = if ($arch -eq '86') { 'x86\dxgi.dll' } else { 'x86\OptiScalerDx9Host.exe' }
    Copy-Item (Join-Path $Full $exe) (Join-Path $game 'Game.exe')
    $ini = Join-Path $homeDir 'OptiScaler.ini'
    Set-Content -LiteralPath $ini -Value @('[DlssNr]', 'NrBackend=mochizuki','PresentWithoutUpscaler=true','Enabled=true','MochizukiFrameReuseMode=2','[Log]','LogToFile=false','LogLevel=5') -Encoding ASCII
    $a = @('-OyunKlasoru',$game,'-Exe','Game.exe','-Motor','koru','-Sessiz','-Olcum','ac')
    if ($arch -eq '86') { $a += @('-Api','d3d9') }
    $kur = Join-Path $Package 'Kur.ps1'
    $original = (Get-FileHash $ini).Hash
    foreach ($file in @('dlssnr.bin','dlssnr-small.bin')) {
        Set-Content -LiteralPath (Join-Path $models $file) -Value 'bad'
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $kur @a
        if ($LASTEXITCODE -ne 1 -or (Get-FileHash $ini).Hash -ne $original -or (Test-Path (Join-Path $homeDir 'MochizukiNrRuntime.dll'))) { throw 'Bad model not refused before writes' }
        Copy-Item -LiteralPath (Join-Path $Full "dlssnr-amd\$file") -Destination $models -Force
    }
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $kur @a
    if ($LASTEXITCODE -ne 0) { throw "Update $arch failed" }
    $lines = Get-Content -LiteralPath $ini
    foreach ($key in @('LemmyPassiveSdr=true','MochizukiFrameReuseMode=2','LogToFile=true','LogLevel=2')) {
        if ($lines -notcontains $key) { throw "INI $arch missing $key" }
    }
    foreach ($file in @('MochizukiNrRuntime.dll','dlssnr-amd\dlssnr.bin','dlssnr-amd\dlssnr-small.bin')) {
        if ((Get-FileHash (Join-Path $Full $file)).Hash -ne (Get-FileHash (Join-Path $homeDir $file)).Hash) { throw "Update changed $file" }
    }
    Write-Host "SDR upgrade x$arch passed"
}
Remove-Item -LiteralPath $root -Recurse -Force
