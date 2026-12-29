# Internal 32-bit bridge removal, called by KUR.bat after confirmation.
[CmdletBinding()]
param([string]$OyunKlasoru = '', [switch]$Sessiz)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Recovery.ps1')
trap { Hata $_.Exception.Message }
function Yaz([string]$m, [string]$renk = 'Gray') { Write-Host $m -ForegroundColor $renk }
function Bitir([int]$kod) { Close-LmRecovery; if (-not $Sessiz) { Write-Host ''; Read-Host 'Kapatmak için Enter tuşuna basın' | Out-Null }; exit $kod }
function Hata([string]$m) { Undo-LmChanges; Write-Host ''; Write-Host "HATA: $m" -ForegroundColor Red; Bitir 1 }

if ([string]::IsNullOrWhiteSpace($OyunKlasoru)) { Hata 'KUR.bat içindeki Kaldır seçeneğini kullanın.' }
$oyun = (Resolve-Path -LiteralPath $OyunKlasoru).ProviderPath
Open-LmRecovery $oyun
$kayit = Join-Path $oyun 'OptiScaler64\Lemmylevni-kurulum.txt'
if (-not (Test-Path -LiteralPath $kayit -PathType Leaf)) {
    Hata "32 bit kurulum kaydı bulunamadı: $kayit"
}
if ((Test-Path -LiteralPath (Join-Path $oyun 'amd-presr-install.txt')) -or
    (Test-Path -LiteralPath (Join-Path $oyun 'Mochizuki-install.sha256'))) { Hata 'Çift kurulum kaydı. İşlem yapılmadı.' }
$kayitOzeti = Get-LmHash $kayit
$satirlar = [IO.File]::ReadAllLines($kayit)
# Birden fazla kurulumun yedekleri: yeniden eskiye geri konur, en eski yedek (ilk kurulumdan önceki asıl dosyalar) son
# yazılır.
$yedekAdlari = @($satirlar | Where-Object { $_ -like 'yedek=?*' } | ForEach-Object { $_.Substring(6) } | Sort-Object -Descending)
$iniDurumu = ($satirlar | Where-Object { $_ -like 'ini=*' } | Select-Object -First 1) -replace '^ini=', ''
$dosyalar = @($satirlar | Where-Object { $_ -like 'dosya=*' } | ForEach-Object { $_.Substring(6) })
# Bilinen mod güncellemeleri yalnızca yedek olarak tutulur. Eski kayıtların yedekleri aynen geri yüklenir.
$guncellemeler = @{}
$ozetler = @{}
$yedekOzetleri = @{}
$dogrulanan = @{}
$kayitliYedekler = @{}
$degisenler = @{}
foreach ($s in $satirlar) {
    if ($s -like 'guncelleme=?*') { $guncellemeler[$s.Substring(11)] = $true }
    elseif ($s -match '^ozet=([a-f0-9]{64}) \*(.+)$') { $ozetler.Add($Matches[2],$Matches[1]) }
    elseif ($s -like 'yedekozet=*') {
        if ($s -notmatch '^yedekozet=([a-f0-9]{64}) \*([^|]+)\|([^|]+)$') { Hata 'Geçersiz yedek özeti.' }
        $yedekOzetleri.Add(($Matches[2] + '|' + $Matches[3]),$Matches[1])
        $kayitliYedekler[$Matches[2]] = $true
    }
}
# Validate the complete record before touching a file. Only the 32-bit proxy and our host tree belong here.
function Kontrol([string]$d) {
    if ($d -notmatch '^(?:(?:dxgi|d3d9|opengl32)\.dll|OptiScaler64\\.+)$' -or
        $d -match '[:/]|(?:^|\\)\.{1,2}(?:\\|$)' -or $d -match '[ .](?:\\|$)') {
        Hata "Geçersiz kurulum kaydı: $d"
    }
    $path = $oyun
    foreach ($part in $d.Split('\')) {
        $path = Join-Path $path $part
        $item = Get-Item -LiteralPath $path -Force -ErrorAction SilentlyContinue
        if ($item -and ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { Hata "Bağlantılı dosya: $path" }
    }
}
Kontrol 'OptiScaler64\Lemmylevni-kurulum.txt'
foreach ($d in $dosyalar) { Kontrol $d }
foreach ($yedekAdi in $yedekAdlari) {
    if ($yedekAdi -notmatch '^Lemmylevni-yedek-\d{8}-\d{6}(?:-\d+)*$') { Hata "Geçersiz yedek adı: $yedekAdi" }
    $yedek = Join-Path $oyun $yedekAdi
    $dir = Get-Item -LiteralPath $yedek -Force -ErrorAction SilentlyContinue
    if ($dir -and ($dir.Attributes -band [IO.FileAttributes]::ReparsePoint)) { Hata "Bağlantılı yedek: $yedek" }
    if ($dir) {
        Get-ChildItem -LiteralPath $yedek -Recurse -Force | ForEach-Object {
            if ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) { Hata "Bağlantılı yedek: $($_.FullName)" }
            if (-not $_.PSIsContainer) {
                $goreli = $_.FullName.Substring($yedek.Length).TrimStart('\', '/').Replace('/','\')
                Kontrol $goreli
                if ($dosyalar -notcontains $goreli) { Hata "Kayıt dışı yedek: $goreli" }
                $id = "$yedekAdi|$goreli"
                if ($kayitliYedekler[$yedekAdi] -and (Get-LmHash $_.FullName) -ne $yedekOzetleri[$id]) {
                    Hata "Yedek değişmiş: $goreli"
                }
                $dogrulanan[$id] = $true
            }
        }
    }
}
foreach ($id in $yedekOzetleri.Keys) {
    if (!$dogrulanan[$id] -and !$guncellemeler[$id]) { Hata "Geri yüklenecek yedek eksik: $id" }
}
# OptiScaler\custom oyuncuya aittir. Eski kurulum kaydı ve eşleşen özet bile
# bu dizinde silme, eski bir yedeği geri yazma veya klasör temizleme izni vermez.
function KullaniciDizini([string]$d) {
    return $d.StartsWith('OptiScaler64\OptiScaler\custom\',[StringComparison]::OrdinalIgnoreCase)
}
$silinen = 0
foreach ($d in $dosyalar) {
    if (KullaniciDizini $d) {
        $degisenler[$d] = $true
        continue
    }
    if ($d -ieq 'OptiScaler64\OptiScaler.ini' -and $iniDurumu -ne 'yeni') {
        $degisenler[$d] = $true
        continue
    }
    $yol = Join-Path $oyun $d
    if (Test-Path -LiteralPath $yol -PathType Leaf) {
        if (!$ozetler.ContainsKey($d) -or (Get-FileHash -LiteralPath $yol -Algorithm SHA256).Hash -ne $ozetler[$d]) {
            $degisenler[$d] = $true
            Yaz "Özeti eksik veya değişmiş, korundu: $d" 'Yellow'
            continue
        }
        try { Set-LmTarget $yol -Remove -Expected $ozetler[$d]; $silinen++ }
        catch { Hata "$d silinemedi: $($_.Exception.Message). Oyunu kapatıp tekrar deneyin." }
    }
}
$geri = 0
foreach ($yedekAdi in $yedekAdlari) {
    $yedek = Join-Path $oyun $yedekAdi
    if (Test-Path -LiteralPath $yedek -PathType Container) {
        Get-ChildItem -LiteralPath $yedek -Recurse -File -Force | ForEach-Object {
            $goreli = $_.FullName.Substring($yedek.Length).TrimStart('\', '/').Replace('/','\')
            if ($guncellemeler.ContainsKey("$yedekAdi|$goreli") -or $degisenler.ContainsKey($goreli)) { return }
            $hedef = Join-Path $oyun $goreli
            [void][IO.Directory]::CreateDirectory((Split-Path -Parent $hedef))
            $staged = New-LmStage
            [IO.File]::Copy($_.FullName, $staged)
            $pin = $yedekOzetleri["$yedekAdi|$goreli"]
            if (!$pin) { $pin = Get-LmHash $_.FullName }
            Set-LmTarget $hedef -Expected $pin
            $geri++
        }
    }
}
Set-LmTarget $kayit -Remove -Expected $kayitOzeti
# Yalnız kayıttaki dosyaların üst klasörlerini denetle. Diğer klasörleri ve bağlantıları tarama.
$h = Join-Path $oyun 'OptiScaler64'
$folders = @{}
$folders[$h] = $true
foreach ($d in $dosyalar) {
    if ($d -notlike 'OptiScaler64\*') { continue }
    if (KullaniciDizini $d) { continue }
    $parent = [IO.Path]::GetDirectoryName((Join-Path $oyun $d))
    while ($parent -and $parent -ine $h) {
        $folders[$parent] = $true
        $parent = [IO.Path]::GetDirectoryName($parent)
    }
}
foreach ($folder in @($folders.Keys | Sort-Object { $_.Length } -Descending)) {
    if (![IO.Directory]::Exists($folder)) { continue }
    $relative = $folder.Substring($oyun.Length).TrimStart('\','/').Replace('/','\')
    Kontrol "$relative\Lemmylevni-kurulum.txt"
    if (!(Get-ChildItem -LiteralPath $folder -Force)) { [IO.Directory]::Delete($folder, $false) }
}
Complete-LmChanges
Yaz ("Kaldırıldı: {0} dosya silindi, {1} dosya yedekten geri kondu." -f $silinen, $geri) 'Green'
foreach ($yedekAdi in $yedekAdlari) { Yaz "Yedek klasörü silinmedi: $yedekAdi" }
Bitir 0
