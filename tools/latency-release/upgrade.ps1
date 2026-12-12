param([string]$Package,[string]$Previous)
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$false
$dir = Join-Path $env:RUNNER_TEMP 'Previous E3 install'
$here = Join-Path $dir 'OptiScaler64'
New-Item -ItemType Directory -Path $here -Force | Out-Null
Copy-Item "$Package\x86\dxgi.dll" "$dir\game.exe"
Copy-Item "$Previous\d3d9.dll" $dir
Copy-Item "$Previous\OptiScalerDx9Host.exe","$Package\XeFG-E4\OptiScaler.dll" $here
$ini = "$here\OptiScaler.ini"
[IO.File]::WriteAllLines($ini,[string[]]@('[DlssNr]','NrBackend=mochizuki','[FrameGen]','Enabled=true','FGOutput=xefg','[User]','Label=Kuşadası'))
Set-Content -Path "$here\XeFG-old.csv" -Encoding ASCII -Value "previous trace"
function Digest($p) { (Get-FileHash -LiteralPath $p).Hash }
$hash=Digest $ini
$csv=Digest "$here\XeFG-old.csv"
$old=Digest "$dir\d3d9.dll"
if ($old -eq (Digest "$Package\XeFG-E4\d3d9.dll")) { throw 'Previous and current proxies must differ' }
foreach ($run in 1,2) {
    & "$Package\DENEYSEL-KUR.bat" -OyunKlasoru "$dir" -Exe game.exe -Api d3d9 -Motor koru -Sessiz
    if ($LASTEXITCODE) { throw 'Upgrade failed' }
    if ((Digest "$dir\d3d9.dll") -ne (Digest "$Package\XeFG-E4\d3d9.dll")) { throw 'Wrong E4 proxy' }
    if ((Digest $ini) -ne $hash -or (Digest "$here\XeFG-old.csv") -ne $csv) {throw 'Settings or logs changed'}
}
$backups = @(Get-ChildItem "$dir\Lemmylevni-yedek-*\d3d9.dll" -File)
if ($backups.Count -ne 1 -or (Digest $backups[0].FullName) -ne $old) { throw 'Missing original E3 proxy backup' }
Write-Host 'E3 to E4 upgrade and repeated BAT install verified with INI, previous CSV and proxy backup'
foreach ($case in 'x64','record') {
    $reject=Join-Path $env:RUNNER_TEMP "E4-refuse-$case"
    New-Item -ItemType Directory -Path $reject | Out-Null
    $extra=@()
    if ($case -eq 'record') {
        Copy-Item "$Package\x86\dxgi.dll" "$reject\game.exe"
        $extra=@('-KareKaydi')
    } else { Copy-Item "$Package\OptiScaler.dll" "$reject\game.exe" }
    $gameHash=Digest "$reject\game.exe"
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$Package\XeFG-E4.ps1" -OyunKlasoru $reject -Exe game.exe -Api d3d9 -Motor koru -Sessiz @extra
    if ($LASTEXITCODE -ne 1 -or @(Get-ChildItem -Force $reject).Count -ne 1 -or (Digest "$reject\game.exe") -ne $gameHash) {throw "Refusal failed for $case"}
    Write-Host "Correctly refused $case and preserved directory"
}
exit 0
