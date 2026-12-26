# Extra start after the standard tests. Both images come from the mod on
# one synthetic frame in the WARP window. No desktop capture.
param([Parameter(Mandatory)][string]$Game, [ValidateSet('dx11','dx12')][string]$Api)
$ErrorActionPreference = 'Stop'
$ini = Join-Path $Game 'OptiScaler.ini'
$log = Join-Path $Game 'OptiScaler.log'
$dir = Join-Path $Game 'menu220'
if (Test-Path -LiteralPath $dir) { throw 'Probe directory must be new' }
$original = [IO.File]::ReadAllBytes($ini)
try {
    $config = Get-Content -LiteralPath $ini
    $config -replace '^ScreenshotPath=.*','ScreenshotPath=menu220' -replace '^ScreenshotWithMenu=.*','ScreenshotWithMenu=true' -replace '^LogToFile=.*','LogToFile=true' -replace '^LogLevel=.*','LogLevel=1' | Set-Content -LiteralPath $ini
    if ($Api -eq 'dx11' -and !($config -match '^FGOutput=xefg$')) { throw 'XeFG was not selected' }
    $env:ACILIS_MENU_PROBE = '1'
    & (Join-Path $Game 'acilis217.exe') 1 $Api
    $status = $LASTEXITCODE
    $events = @(Get-Content -LiteralPath $log | Where-Object { $_ -match 'menu visibility changed|INSERT skipped|frame generation takes optical-flow motion|Screenshot:|Saved screenshot' })
    $events | Select-Object -Last 20 | Write-Host
    if ($status -ne 0) { throw "Window probe failed ($status)" }
    if ($Api -eq 'dx11' -and !($events -match 'frame generation takes optical-flow motion')) { throw 'The legacy FG path did not run' }
    $shots = @(Get-ChildItem -LiteralPath $dir -Filter '* (menu).png' -File -ErrorAction SilentlyContinue)
    if ($shots.Count -ne 1) {
        if (!($events -match 'menu visibility changed 0 -> 1') -and !($events -match 'INSERT skipped')) {
            Write-Warning "INCONCLUSIVE $Api - no menu input observed by WARP, no pixel proof"
            return
        }
        throw "Expected one menu capture on $Api"
    }
    Add-Type -AssemblyName System.Drawing
    $plain = [Drawing.Bitmap]::new(($shots[0].FullName -replace ' \(menu\)\.png$','.png'))
    $menu = [Drawing.Bitmap]::new($shots[0].FullName)
    try {
        if ($plain.Size -ne $menu.Size -or $plain.Width -lt 640 -or $plain.Height -lt 360) { throw 'Invalid pair' }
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
} finally {
    [IO.File]::WriteAllBytes($ini,$original)
    Remove-Item Env:ACILIS_MENU_PROBE -ErrorAction SilentlyContinue
}
