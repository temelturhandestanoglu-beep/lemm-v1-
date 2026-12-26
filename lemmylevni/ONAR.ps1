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

$GamePath = (Resolve-Path -LiteralPath $GamePath).ProviderPath
$bridge = Join-Path $GamePath 'OptiScaler64'
$x86 = Test-Path -LiteralPath (Join-Path $bridge 'Lemmylevni-kurulum.txt') -PathType Leaf
$x64 = (Test-Path -LiteralPath (Join-Path $GamePath 'amd-presr-install.txt') -PathType Leaf) -or
       (Test-Path -LiteralPath (Join-Path $GamePath 'Mochizuki-install.sha256') -PathType Leaf)
if ($x86 -and $x64) { throw 'Birden fazla kurulum kaydi var. Onarim yapilmadi.' }
if (!$x86 -and !$x64) { throw 'Bu klasorde kurulum kaydi bulunamadi.' }
$target = if ($x86) { $bridge } else { $GamePath }
if (!(Test-Path -LiteralPath (Join-Path $target 'MochizukiNrRuntime.dll') -PathType Leaf) -or
    !(Test-Path -LiteralPath (Join-Path $target 'dlssnr-amd') -PathType Container)) {
    throw "Bu klasorde Mochizuki kurulumu bulunamadi: $GamePath"
}
# Refuse to repair through a linked directory or file.
$nr = Join-Path $target 'dlssnr-amd'
$cache = Join-Path $nr 'aco-cache'
foreach ($check in @($GamePath, $target, $nr, $cache, (Join-Path $nr 'dlssnr.bin'), (Join-Path $nr 'dlssnr-small.bin'),
                     (Join-Path $cache 'r4-small.nrb'), (Join-Path $cache 'r4-silver.nrb'))) {
    if ((Test-Path -LiteralPath $check) -and ([IO.File]::GetAttributes($check) -band [IO.FileAttributes]::ReparsePoint)) {
        throw "Baglantili yol: $check"
    }
}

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
# PrepareRdna4 checks the generated weights independently of the two source models.
# Only quarantine a known, readable file with a proven mismatch. Leave unrelated caches alone.
$optimized = @{
    'r4-small.nrb' = 'd0e0a91cb3b399dbc006805b4a17ec63141d27f71922a031383c9909216d2829'
    'r4-silver.nrb' = 'b9825303819d493e6ee007675ddef382f0326952570595a1b9b56084e0b3b649'
}
foreach ($name in $optimized.Keys) {
    $cached = Join-Path $cache $name
    if (!(Test-Path -LiteralPath $cached -PathType Leaf)) { continue }
    $digest = (Get-FileHash -LiteralPath $cached -Algorithm SHA256 -ErrorAction Stop).Hash
    if ($digest -notmatch '^[a-f0-9]{64}$') { throw "Onbellek okunamadi: $cached" }
    if ($digest -ne $optimized[$name]) {
        $saved = "$cached.invalid-" + [guid]::NewGuid().ToString('N')
        [IO.File]::Move($cached, $saved)
        Write-Host "Bozuk onbellek saklandi: $saved. Model secildiginde yeniden olusturulacak."
    }
}
Write-Host 'Mochizuki modelleri hazir.'
