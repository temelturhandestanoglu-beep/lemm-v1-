# Extra start after the standard tests. Both images come from the mod on
# one synthetic frame in the WARP window. No desktop capture.
param([Parameter(Mandatory)][string]$Game, [ValidateSet('dx11','dx12','x86')][string]$Api)
$ErrorActionPreference = 'Stop'
$live = if ($Api -eq 'x86') { Join-Path $Game 'OptiScaler64' } else { $Game }
$mode = if ($Api -eq 'x86') { 'dx11' } else { $Api }
$ini = Join-Path $live 'OptiScaler.ini'
$log = Join-Path $live 'OptiScaler.log'
$dir = Join-Path $live 'menu220'
if (Test-Path -LiteralPath $dir) { throw 'Probe directory must be new' }
$original = [IO.File]::ReadAllBytes($ini)
try {
    $config = Get-Content -LiteralPath $ini
    $config -replace '^ScreenshotPath=.*','ScreenshotPath=menu220' -replace '^ScreenshotWithMenu=.*','ScreenshotWithMenu=true' -replace '^LogToFile=.*','LogToFile=true' -replace '^LogLevel=.*','LogLevel=1' | Set-Content -LiteralPath $ini
    if ($mode -eq 'dx11' -and !($config -match '^FGOutput=xefg$')) { throw 'XeFG was not selected' }
    $env:ACILIS_MENU_PROBE = '1'
    $acks = Join-Path $live 'dxgi-x86.log'
    for ($attempt = 1; $attempt -le 2; ++$attempt) {
        if (Test-Path -LiteralPath $log) { Move-Item -LiteralPath $log -Destination "$log.before-probe-$attempt" }
        $count = if ($Api -eq 'x86') { @(Get-Content -LiteralPath $acks).Count } else { 0 }
        & (Join-Path $Game 'acilis217.exe') 1 $mode
        if ($LASTEXITCODE -ne 0) { throw "Window probe failed ($LASTEXITCODE)" }
        $events = @(Get-Content -LiteralPath $log | Where-Object { $_ -match 'menu visibility changed|INSERT skipped|frame generation takes optical-flow motion|Screenshot:|Saved screenshot' })
        $events | Select-Object -Last 25 | Write-Host
        if ($mode -eq 'dx11' -and !($events -match 'frame generation takes optical-flow motion')) { throw 'The legacy FG path did not run' }
        $shots = @(Get-ChildItem -LiteralPath $dir -Filter '* (menu).png' -File -ErrorAction SilentlyContinue)
        if ($shots.Count -or ($events -match 'menu visibility changed|INSERT skipped')) { break }
        if ($attempt -eq 1) { Write-Warning 'No input seen, retry once in a new process' }
    }
    if ($shots.Count -ne 2) { throw "Expected two menu captures on $Api before and after resize, got $($shots.Count)" }
    $changes = @($events | Where-Object { $_ -match 'menu visibility changed' })
    if ($changes.Count -ne 4) { throw 'Expected two complete open/close cycles' }
    foreach ($i in 0,2) {
        if ($changes[$i] -notmatch '0 -> 1' -or $changes[($i+1)] -notmatch '1 -> 0 blockMouse:0 blockKeyboard:0 blockCursor:0') {
            throw 'Missing closure or controls are still blocked'
        }
    }
    if ($Api -eq 'x86') {
        $tail = @(Get-Content -LiteralPath $acks | Select-Object -Skip $count)
        $forward = @($tail | Where-Object { $_ -match 'INSERT acknowledged open=' })
        $forward | Write-Host
        if (($forward -join '|') -notmatch 'open=1.*open=0.*open=1.*open=0' -or ($tail -match 'host lost|failed|natively')) {
            throw 'No paired host acknowledgement or the bridge lost frames'
        }
    }
    Add-Type -AssemblyName System.Drawing
    $sizes = @()
    foreach ($shot in $shots) {
    $plain = [Drawing.Bitmap]::new(($shot.FullName -replace ' \(menu\)\.png$','.png'))
    $menu = [Drawing.Bitmap]::new($shot.FullName)
    try {
        if ($plain.Size -ne $menu.Size -or $plain.Width -lt 640 -or $plain.Height -lt 360) { throw 'Invalid pair' }
        $sizes += "$($plain.Width)x$($plain.Height)"
        $n = 0
        $different = 0
        for ($y = 1; $y -lt $plain.Height; $y += 4) {
            for ($x = 1; $x -lt $plain.Width; $x += 4) {
                $a = $plain.GetPixel($x,$y)
                $b = $menu.GetPixel($x,$y)
                $n++
                if ([Math]::Abs([int]$a.R-$b.R) + [Math]::Abs([int]$a.G-$b.G) + [Math]::Abs([int]$a.B-$b.B) -gt 24) { $different++ }
            }
        }
        if ($different * 100 -le $n) { throw "Empty or too small menu image ($different / $n)" }
        Write-Host "PASS INSERT pixels $Api $($plain.Width)x$($plain.Height) $different/$n changed by more than 24 RGB codes"
    } finally { $plain.Dispose(); $menu.Dispose() }
    }
    if ($sizes -notcontains '1280x720' -or $sizes -notcontains '960x540') { throw "Missing resize evidence: $sizes" }
    Write-Host "PASS INSERT $Api two cycles, resized, keyboard delivered after close"
} finally {
    [IO.File]::WriteAllBytes($ini,$original)
    Remove-Item Env:ACILIS_MENU_PROBE -ErrorAction SilentlyContinue
}
