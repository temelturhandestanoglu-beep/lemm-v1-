<#
.SYNOPSIS
  Lemmylevni 2.0'ın 32-bit kurulumunu kaldırır (KUR.bat'in kurduklarını).
.DESCRIPTION
  KALDIR.bat'e çift tıklayın ya da: Kaldir.ps1 -OyunKlasoru 'D:\Oyunlar\Black Ops II'
  OptiScaler64\Lemmylevni-kurulum.txt'deki dosyaları siler ve kurulumun aldığı yedeği geri koyar. Kurulumdan önce
  var olan OptiScaler.ini ve kurulumun eklemediği dosyalar (NR motorları, modeller, günlükler) yerinde kalır.
  64-bit oyunlarda OpenNR'nin Uninstall_OptiScaler_NR.bat dosyasını kullanın.
#>
[CmdletBinding()]
param([string]$OyunKlasoru = '', [switch]$Sessiz)
$ErrorActionPreference = 'Stop'
function Yaz([string]$m, [string]$renk = 'Gray') { Write-Host $m -ForegroundColor $renk }
function Bitir([int]$kod) { if (-not $Sessiz) { Write-Host ''; Read-Host 'Kapatmak için Enter tuşuna basın' | Out-Null }; exit $kod }
function Hata([string]$m) { Write-Host ''; Write-Host "HATA: $m" -ForegroundColor Red; Bitir 1 }

if ([string]::IsNullOrWhiteSpace($OyunKlasoru)) {
    if ($Sessiz) { Hata 'Sessiz kaldırmada -OyunKlasoru gerekir.' }
    Add-Type -AssemblyName System.Windows.Forms
    $dlg = New-Object System.Windows.Forms.FolderBrowserDialog
    $dlg.Description = 'Lemmylevni''nin kurulu olduğu oyun klasörünü seçin'
    $dlg.ShowNewFolderButton = $false
    if ($dlg.ShowDialog() -ne [System.Windows.Forms.DialogResult]::OK) { Yaz 'Klasör seçilmedi.'; Bitir 0 }
    $OyunKlasoru = $dlg.SelectedPath
}
$oyun = (Resolve-Path -LiteralPath $OyunKlasoru).ProviderPath
$kayit = Join-Path $oyun 'OptiScaler64\Lemmylevni-kurulum.txt'
if (-not (Test-Path -LiteralPath $kayit -PathType Leaf)) {
    Hata "Lemmylevni 2.0 kurulum kaydı yok: $kayit. 64-bit oyunlarda Uninstall_OptiScaler_NR.bat kullanın."
}
$satirlar = [IO.File]::ReadAllLines($kayit)
# Birden fazla kurulumun yedekleri: yeniden eskiye geri konur, en eski yedek (ilk kurulumdan önceki asıl dosyalar) son
# yazılır.
$yedekAdlari = @($satirlar | Where-Object { $_ -like 'yedek=?*' } | ForEach-Object { $_.Substring(6) } | Sort-Object -Descending)
$iniDurumu = ($satirlar | Where-Object { $_ -like 'ini=*' } | Select-Object -First 1) -replace '^ini=', ''
$dosyalar = @($satirlar | Where-Object { $_ -like 'dosya=*' } | ForEach-Object { $_.Substring(6) })
$silinen = 0
foreach ($d in $dosyalar) {
    if ($d -ieq 'OptiScaler64\OptiScaler.ini' -and $iniDurumu -ne 'yeni') { continue }
    $yol = Join-Path $oyun $d
    if (Test-Path -LiteralPath $yol -PathType Leaf) {
        try { Remove-Item -LiteralPath $yol -Force; $silinen++ }
        catch { Hata "$d silinemedi: $($_.Exception.Message). Oyunu kapatıp tekrar deneyin." }
    }
}
Remove-Item -LiteralPath $kayit -Force
$geri = 0
foreach ($yedekAdi in $yedekAdlari) {
    $yedek = Join-Path $oyun $yedekAdi
    if (Test-Path -LiteralPath $yedek -PathType Container) {
        Get-ChildItem -LiteralPath $yedek -Recurse -File | ForEach-Object {
            $goreli = $_.FullName.Substring($yedek.Length).TrimStart('\', '/')
            $hedef = Join-Path $oyun $goreli
            [void][IO.Directory]::CreateDirectory((Split-Path -Parent $hedef))
            Copy-Item -LiteralPath $_.FullName -Destination $hedef -Force
            $geri++
        }
    }
}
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
