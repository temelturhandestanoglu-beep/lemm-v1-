# Run in the worker's own Windows PowerShell process. Never execute the game's PE stub.
param([Parameter(Mandatory=$true)][string]$Package)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$Package = (Resolve-Path -LiteralPath $Package).ProviderPath
$thread = [Threading.Thread]::CurrentThread
$original = $thread.CurrentCulture
$originalUI = $thread.CurrentUICulture
function Confirm-Tr {
    if ($thread.CurrentCulture.Name -cne 'tr-TR' -or $thread.CurrentUICulture.Name -cne 'tr-TR') { throw 'Lost Turkish culture' }
}
function Digest([string]$path) { (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash }
$game = Join-Path ([IO.Path]::GetTempPath()) ("WaW $([char]0x130) $([char]0x131) " + [guid]::NewGuid().ToString('N'))
$index = Join-Path $Package 'SHA256SUMS.txt'
$bytes = [IO.File]::ReadAllBytes($index)
$worker = Join-Path $Package 'kurulum/Kur.ps1'
function Install-Waw {
    Confirm-Tr
    & $worker -OyunKlasoru $game -Exe CoDWaW.exe -Api d3d9 -Islem Kur -Motor mochizuki -Sessiz
    Confirm-Tr
}
try {
    $thread.CurrentCulture = $thread.CurrentUICulture = [Globalization.CultureInfo]::GetCultureInfo('tr-TR')
    Confirm-Tr
    [void][IO.Directory]::CreateDirectory($game)
    $exe = Join-Path $game 'CoDWaW.exe'
    $saved = Join-Path $game 'Player.sav'
    Copy-Item -LiteralPath (Join-Path $Package 'x86/d3d9.dll') -Destination $exe
    $stock = Digest $exe
    [IO.File]::WriteAllText($saved,'untouched')
    try {
        [IO.File]::AppendAllText($index,"`r`nbad *../escape`r`n")
        Install-Waw
        if ($LASTEXITCODE -eq 0 -or @(Get-ChildItem -LiteralPath $game -Recurse -Force).Count -ne 2) { throw 'Bad index accepted or game modified' }
    } finally { [IO.File]::WriteAllBytes($index,$bytes) }
    $live = Join-Path $game 'OptiScaler64'
    $ini = Join-Path $live 'OptiScaler.ini'
    foreach ($pass in 1,2) {
        Install-Waw
        if ($LASTEXITCODE -ne 0 -or (Digest (Join-Path $game 'd3d9.dll')) -ne $stock) { throw 'No proxy' }
        foreach ($file in 'OptiScalerDx9Host.exe','OptiScaler.dll','dlssnr-amd/dlssnr.bin','dlssnr-amd/dlssnr-small.bin') {
            $src = if ($file -like '*.exe') { "x86/$file" } else { $file }
            if ((Digest (Join-Path $live $file)) -ne (Digest (Join-Path $Package $src))) { throw $file }
        }
        if (Get-ChildItem -LiteralPath $game -Filter 'nvngx*.dll' -Recurse) { throw 'Unexpected NVIDIA files' }
        if ($pass -eq 1) {
            if ($env:RUNNER_TEMP) {
                python -X utf8 -B "$PSScriptRoot/inventory222.py" --installed "$game" "222-x86" "$env:RUNNER_TEMP/inventory"
                if ($LASTEXITCODE -ne 0) { throw 'Clean inventory' }
            }
            [IO.File]::AppendAllText($ini,"`r`n[Player]`r`nMySetting=1`r`n")
            $profileHash = Digest $ini
        }
        if ((Digest $ini) -ne $profileHash) { throw 'User settings overwritten' }
    }
    $damaged = Join-Path $live 'dlssnr-amd/dlssnr-small.bin'
    [IO.File]::WriteAllBytes($damaged,[byte[]](1,2,3))
    & (Join-Path $Package 'kurulum/ONAR.ps1') -GamePath $game
    Confirm-Tr
    if ($LASTEXITCODE -ne 0 -or (Digest $damaged) -ne (Digest (Join-Path $Package 'dlssnr-amd/dlssnr-small.bin'))) { throw 'Small model not repaired' }
    & (Join-Path $Package 'kurulum/Kaldir.ps1') -OyunKlasoru $game -Sessiz
    Confirm-Tr
    if ($LASTEXITCODE -ne 0 -or (Test-Path (Join-Path $game 'd3d9.dll')) -or (Test-Path (Join-Path $live 'OptiScaler.dll')) -or
        (Digest $ini) -ne $profileHash -or (Digest $exe) -ne $stock -or [IO.File]::ReadAllText($saved) -cne 'untouched') { throw 'Unsafe uninstall' }
    Write-Host "PASS tr-TR PowerShell $($PSVersionTable.PSVersion) CoDWaW x86 D3D9 install, update, repair, removal"
} finally {
    $thread.CurrentCulture = $original
    $thread.CurrentUICulture = $originalUI
    if (Test-Path -LiteralPath $game) { Remove-Item -LiteralPath $game -Recurse -Force }
}
