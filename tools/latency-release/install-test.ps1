param([string]$Package)
$ErrorActionPreference='Stop'
function Same($a,$b) {
    if ((Get-FileHash -LiteralPath $a).Hash -ne (Get-FileHash -LiteralPath $b).Hash) { throw "$a <> $b" }
}
foreach($api in 'd3d9','dxgi','opengl32') {
    $dir = Join-Path $env:RUNNER_TEMP "e4-$api"
    New-Item -Type Directory -Path $dir | Out-Null
    Copy-Item "$Package\x86\dxgi.dll" "$dir\game.exe"
    foreach($test in 1,0) {
        $script = if($test) {'XeFG-E4.ps1'} else {'Kur.ps1'}
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$Package\$script" -OyunKlasoru $dir -Exe game.exe -Api $api -Motor koru -Sessiz
        if ($LASTEXITCODE) { throw "install $api" }
        $here = "$dir\OptiScaler64"
        $bridge = if($test) {"$Package\XeFG-E4"} else {"$Package\x86"}
        $core = if($test) {$bridge} else {$Package}
        Same "$dir\$api.dll" "$bridge\$api.dll"
        Same "$here\OptiScalerDx9Host.exe" "$bridge\OptiScalerDx9Host.exe"
        Same "$here\OptiScaler.dll" "$core\OptiScaler.dll"
        if($test) { Copy-Item "$here\OptiScaler.ini" "$dir\first.ini" }
        else { Same "$here\OptiScaler.ini" "$dir\first.ini" }
    }
    Write-Host "$api restored exact binaries and preserved INI"
}
python tools/latency-release/test-report.py
if ($LASTEXITCODE) { throw "test data" }
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$Package\Ozet.ps1" -Csv "$PWD\XeFG-test.csv"
if ($LASTEXITCODE) { throw "summary failed" }
$file = Get-Item 'XeFG-test.ozet-*.txt'
$content = [IO.File]::ReadAllText($file.FullName)
foreach ($value in '6.123','2.468','3.702','0.800','Bekleme uygulanan 3','VRR isteği 3','FG uyarı koşulu 1','geçersiz 1') {
    if (!$content.Contains($value)) { throw "Bad summary: $value" }
}
Write-Host "E4 report tests passed"
