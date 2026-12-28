# Internal data index. Verify it and each distinct source before touching the game.
param([Parameter(Mandatory=$true)][string]$PackageRoot)
$ErrorActionPreference = 'Stop'
$index = Join-Path $PSScriptRoot 'nr-copies.txt'
$pin = '2c4256823815510e0e5fa36c7d6a631cdb360d5d0b5aa820f30b1f2bf80e27f9'
if (!(Test-Path -LiteralPath $index -PathType Leaf) -or (Get-FileHash -LiteralPath $index -Algorithm SHA256).Hash -ne $pin) {
    throw 'NR dosya listesi eksik veya bozuk. ZIP paketini bos bir klasore tekrar cikarin.'
}
$data = Join-Path $PackageRoot 'dlssnr-amd'
$seen = @{}
foreach ($line in [IO.File]::ReadAllLines($index)) {
    $hash, $src, $dst = $line.Split([char]9)
    $source = Join-Path $data $src
    if (!$seen.ContainsKey($src)) {
        if (!(Test-Path -LiteralPath $source -PathType Leaf) -or (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash -ne $hash) {
            throw "NR verisi eksik veya bozuk: $src"
        }
        $seen[$src] = $true
    }
    [pscustomobject]@{ Source = $source; Target = (Join-Path 'dlssnr-amd' $dst) }
}
