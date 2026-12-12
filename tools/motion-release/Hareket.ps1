# Lemmylevni H1. Update just the owned core of an identified 2.1.2 x86 installation.
[CmdletBinding()]
param(
    [string]$OyunKlasoru = '',
    [string]$Exe = '',
    [ValidateSet('', 'd3d9', 'dxgi', 'opengl32')][string]$Api = '',
    [switch]$GeriAl,
    [switch]$Sessiz
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$paket = $PSScriptRoot
# INSERT_HELPERS
# INSERT_HASHES

function Dogrula([string]$ad) {
    $kaynak = Join-Path $paket $ad
    if (-not (Test-Path -LiteralPath $kaynak -PathType Leaf) -or (Sha256 $kaynak) -ne $beklenen[$ad]) {
        throw "Paket dosyası eksik veya değişmiş. $ad"
    }
    return $kaynak
}

try {
    if (-not $OyunKlasoru) {
        if ($Sessiz) { throw 'Oyun klasörü gerekli.' }
        Yaz 'Oyun EXE dosyasının bulunduğu klasörü seçin.' 'Yellow'
        $OyunKlasoru = KlasorSec
        if (-not $OyunKlasoru) { Bitir 0 }
    }
    $oyun = (Resolve-Path -LiteralPath $OyunKlasoru).ProviderPath
    if ($oyun.TrimEnd('\') -ieq $paket.TrimEnd('\')) { throw 'Paket klasörü oyun klasörü olamaz.' }
    $h = Join-Path $oyun 'OptiScaler64'
    $hedef = Join-Path $h 'OptiScaler.dll'
    $sunucu = Join-Path $h 'OptiScalerDx9Host.exe'
    $kayit = Join-Path $h 'Lemmylevni-kurulum.txt'
    if (-not (Test-Path -LiteralPath $h)) {
        if ($GeriAl) { throw 'Geri alınacak 32 bit kurulum bulunamadı.' }
        # INSERT_EXE
        if ($makine -ne 0x14c) { throw 'H1 yalnız 32 bit oyunlar içindir. 64 bit oyunlar için KUR.bat kullanın.' }
        $null = Dogrula 'H1\OptiScaler.dll'
        $temel = Dogrula 'Kur.ps1'
        $secimler = @('-OyunKlasoru', $oyun, '-Exe', $exeYol, '-Motor', 'mochizuki')
        if ($Api) { $secimler += @('-Api', $Api) }
        if ($Sessiz) { $secimler += '-Sessiz' }
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $temel @secimler
        if ($LASTEXITCODE -ne 0) { throw 'Temel kurulum tamamlanamadı.' }
    }
    foreach ($dosya in $h,$hedef,$sunucu,$kayit) {
        if (-not (Test-Path -LiteralPath $dosya) -or
            ((Get-Item -LiteralPath $dosya).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw "Eksik veya yönlendirilmiş kurulum yolu. $dosya"
        }
    }
    $satirlar = [IO.File]::ReadAllLines($kayit)
    if ($satirlar -notcontains 'dosya=OptiScaler64\OptiScaler.dll' -or
        $satirlar -notcontains 'dosya=OptiScaler64\OptiScalerDx9Host.exe') {
        throw 'Kurulum kaydı eşleşmedi. Dosya değiştirilmedi.'
    }
    $kimlik = Sha256 $sunucu
    if ($kimlik -eq $beklenen['XeFG-E4\OptiScalerDx9Host.exe']) {
        $profil = 'XeFG-E4'
        $eski = 'XeFG-E4\OptiScaler.dll'
        $yeni = 'H1-E4\OptiScaler.dll'
    } elseif ($kimlik -eq $beklenen['x86\OptiScalerDx9Host.exe']) {
        $profil = 'x86'
        $eski = 'OptiScaler.dll'
        $yeni = 'H1\OptiScaler.dll'
    } else { throw 'Sunucu 2.1.2 veya E4 ile eşleşmedi. Dosya değiştirilmedi.' }
    $eslesme = $false
    foreach ($tur in 'd3d9','dxgi','opengl32') {
        $vekil = Join-Path $oyun "$tur.dll"
        if ($satirlar -contains "dosya=$tur.dll" -and (Test-Path -LiteralPath $vekil -PathType Leaf)) {
            if ((Sha256 $vekil) -ne $beklenen["$profil\$tur.dll"]) {
                throw "Köprü sürümleri karışık veya kare kaydı etkin. $tur.dll korunuyor."
            }
            $eslesme = $true
        }
    }
    if (-not $eslesme) { throw 'Eşleşen köprü bulunamadı.' }
    $once = Sha256 $hedef
    if ($once -ne $beklenen[$eski] -and $once -ne $beklenen[$yeni]) {
        throw 'OptiScaler.dll beklenen sürümle eşleşmedi. Mevcut dosya korundu.'
    }
    $secim = if ($GeriAl) { $eski } else { $yeni }
    $dosya = Dogrula $secim
    if ($once -ne $beklenen[$secim]) {
        $gecici = Join-Path $h ([Guid]::NewGuid().ToString('N') + '.tmp')
        $yedek = "$gecici.bak"
        try {
            [IO.File]::Copy($dosya, $gecici, $false)
            if ((Sha256 $gecici) -ne $beklenen[$secim] -or (Sha256 $hedef) -ne $once) {
                throw 'Kopyalama sırasında dosya değişti. Kurulum durdu.'
            }
            [IO.File]::Replace($gecici, $hedef, $yedek)
            if ((Sha256 $hedef) -ne $beklenen[$secim] -or (Sha256 $yedek) -ne $once) {
                [IO.File]::Replace($yedek, $hedef, $gecici)
                throw 'Son doğrulama başarısız. Önceki dosya geri alındı.'
            }
            [IO.File]::Delete($yedek)
        } finally { if ([IO.File]::Exists($gecici)) { [IO.File]::Delete($gecici) } }
    }
    if ($GeriAl) { Yaz "H1 kaldırıldı. Özgün $profil çekirdeği etkin." 'Green' }
    else {
        Yaz "H1 kuruldu. $profil köprüsü ve mevcut ayarlar korundu." 'Green'
        Yaz 'Insert > Upscaling olmadan NR > Hareket motoru > F5 > XeFG 3×/4× hareket düzeltmesi (deneysel).'
        Yaz 'Ayar her açılışta kapalıdır. Yalnız sabit 3× veya 4× ve Mochizuki NR ile çalışır.'
    }
    Bitir 0
} catch { Yaz $_.Exception.Message 'Red'; Bitir 1 }
