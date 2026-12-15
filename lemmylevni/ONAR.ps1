param([string]$GamePath)

$ErrorActionPreference = 'Stop'
$paket = Split-Path -Parent $PSScriptRoot
if (-not $GamePath -and (Split-Path -Leaf $PSScriptRoot) -eq 'kurulum') { throw 'KUR.bat ile Onar secenegini kullanin.' }
if (-not $GamePath) {
    Add-Type -AssemblyName System.Windows.Forms
    $picker = New-Object System.Windows.Forms.FolderBrowserDialog
    $picker.Description = 'Mochizuki kurulu olan oyun klasorunu secin.'
    $picker.ShowNewFolderButton = $false
    try {
        if ($picker.ShowDialog() -ne [System.Windows.Forms.DialogResult]::OK) { exit 1 }
        $GamePath = $picker.SelectedPath
    } finally { $picker.Dispose() }
}

$target = @((Join-Path $GamePath 'OptiScaler64'), $GamePath) | Where-Object {
    (Test-Path -LiteralPath (Join-Path $_ 'MochizukiNrRuntime.dll') -PathType Leaf) -and
    (Test-Path -LiteralPath (Join-Path $_ 'dlssnr-amd') -PathType Container)
} | Select-Object -First 1
if (-not $target) { throw "Bu klasorde Mochizuki kurulumu bulunamadi: $GamePath" }

$models = @{
    'dlssnr.bin' = '2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd'
    'dlssnr-small.bin' = '7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33'
}
foreach ($name in $models.Keys) {
    $source = Join-Path $paket "dlssnr-amd\$name"
    $dest = Join-Path $target "dlssnr-amd\$name"
    if ((Test-Path -LiteralPath $dest -PathType Leaf) -and (Get-FileHash -LiteralPath $dest).Hash -eq $models[$name]) {
        Write-Host "Dogrulandi: $name"
        continue
    }
    if (-not (Test-Path -LiteralPath $source -PathType Leaf) -or (Get-FileHash -LiteralPath $source).Hash -ne $models[$name]) {
        throw "Pakette gecerli model yok: $name"
    }
    $temp = Join-Path (Split-Path -Parent $dest) ([guid]::NewGuid().ToString('N') + '.part')
    try {
        Copy-Item -LiteralPath $source -Destination $temp
        if ((Get-FileHash -LiteralPath $temp).Hash -ne $models[$name]) { throw "Kopyalama dogrulanamadi: $name" }
        if (Test-Path -LiteralPath $dest -PathType Leaf) {
            [IO.File]::Replace($temp, $dest, [System.Management.Automation.Language.NullString]::Value)
        } else { [IO.File]::Move($temp, $dest) }
        Write-Host "Kuruldu ve dogrulandi: $name"
    } finally {
        if (Test-Path -LiteralPath $temp -PathType Leaf) { Remove-Item -LiteralPath $temp -Force }
    }
}
Write-Host 'Mochizuki modelleri hazir.'
