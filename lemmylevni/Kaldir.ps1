# Internal 32-bit bridge removal, called by KUR.bat after confirmation.
[CmdletBinding()]
param([string]$OyunKlasoru = '', [switch]$Sessiz)
$ErrorActionPreference = 'Stop'
function Yaz([string]$m, [string]$renk = 'Gray') { Write-Host $m -ForegroundColor $renk }
function Bitir([int]$kod) { if (-not $Sessiz) { Write-Host ''; Read-Host 'Kapatmak için Enter tuşuna basın' | Out-Null }; exit $kod }
function Hata([string]$m) { Write-Host ''; Write-Host "HATA: $m" -ForegroundColor Red; Bitir 1 }

if ([string]::IsNullOrWhiteSpace($OyunKlasoru)) { Hata 'KUR.bat içindeki Kaldır seçeneğini kullanın.' }
$oyun = (Resolve-Path -LiteralPath $OyunKlasoru).ProviderPath
$kayit = Join-Path $oyun 'OptiScaler64\Lemmylevni-kurulum.txt'
if (-not (Test-Path -LiteralPath $kayit -PathType Leaf)) {
    Hata "32 bit kurulum kaydı bulunamadı: $kayit"
}
$satirlar = [IO.File]::ReadAllLines($kayit)
# Birden fazla kurulumun yedekleri: yeniden eskiye geri konur, en eski yedek (ilk kurulumdan önceki asıl dosyalar) son
# yazılır.
$yedekAdlari = @($satirlar | Where-Object { $_ -like 'yedek=?*' } | ForEach-Object { $_.Substring(6) } | Sort-Object -Descending)
$iniDurumu = ($satirlar | Where-Object { $_ -like 'ini=*' } | Select-Object -First 1) -replace '^ini=', ''
$dosyalar = @($satirlar | Where-Object { $_ -like 'dosya=*' } | ForEach-Object { $_.Substring(6) })
# Bilinen mod güncellemeleri yalnızca yedek olarak tutulur. Eski kayıtların yedekleri aynen geri yüklenir.
$guncellemeler = @{}
$ozetler = @{}
$degisenler = @{}
foreach ($s in $satirlar) {
    if ($s -like 'guncelleme=?*') { $guncellemeler[$s.Substring(11)] = $true }
    elseif ($s -match '^ozet=([a-f0-9]{64}) \*(.+)$') { $ozetler[$Matches[2]] = $Matches[1] }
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
                $goreli = $_.FullName.Substring($yedek.Length).TrimStart('\', '/')
                Kontrol $goreli
                if ($dosyalar -notcontains $goreli) { Hata "Kayıt dışı yedek: $goreli" }
            }
        }
    }
}
$silinen = 0
foreach ($d in $dosyalar) {
    if ($d -ieq 'OptiScaler64\OptiScaler.ini' -and $iniDurumu -ne 'yeni') { continue }
    $yol = Join-Path $oyun $d
    if (Test-Path -LiteralPath $yol -PathType Leaf) {
        if ($ozetler.ContainsKey($d) -and (Get-FileHash -LiteralPath $yol -Algorithm SHA256).Hash -ne $ozetler[$d]) {
            $degisenler[$d] = $true
            Yaz "Kurulumdan sonra değişmiş, korundu: $d" 'Yellow'
            continue
        }
        try { Remove-Item -LiteralPath $yol -Force; $silinen++ }
        catch { Hata "$d silinemedi: $($_.Exception.Message). Oyunu kapatıp tekrar deneyin." }
    }
}
$geri = 0
foreach ($yedekAdi in $yedekAdlari) {
    $yedek = Join-Path $oyun $yedekAdi
    if (Test-Path -LiteralPath $yedek -PathType Container) {
        Get-ChildItem -LiteralPath $yedek -Recurse -File | ForEach-Object {
            $goreli = $_.FullName.Substring($yedek.Length).TrimStart('\', '/')
            if ($guncellemeler.ContainsKey("$yedekAdi|$goreli") -or $degisenler.ContainsKey($goreli)) { return }
            $hedef = Join-Path $oyun $goreli
            [void][IO.Directory]::CreateDirectory((Split-Path -Parent $hedef))
            Copy-Item -LiteralPath $_.FullName -Destination $hedef -Force
            $geri++
        }
    }
}
Remove-Item -LiteralPath $kayit -Force
# Boşalan klasörler, en derinden başlayarak.
$h = Join-Path $oyun 'OptiScaler64'
if (Test-Path -LiteralPath $h -PathType Container) {
    Get-ChildItem -LiteralPath $h -Recurse -Directory | Sort-Object { $_.FullName.Length } -Descending | ForEach-Object {
        if (-not (Get-ChildItem -LiteralPath $_.FullName -Force)) { Remove-Item -LiteralPath $_.FullName -Force }
    }
    if (-not (Get-ChildItem -LiteralPath $h -Force)) { Remove-Item -LiteralPath $h -Force }
}
Yaz ("Kaldırıldı: {0} dosya silindi, {1} dosya yedekten geri kondu." -f $silinen, $geri) 'Green'
foreach ($yedekAdi in $yedekAdlari) { Yaz "Yedek klasörü silinmedi: $yedekAdi" }
Bitir 0
