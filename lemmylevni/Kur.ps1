<#
.SYNOPSIS
  Lemmylevni 2.2.1 — tek kurulum ve bakım menüsü.
.DESCRIPTION
  KUR.bat veya KUR.bat -OyunKlasoru 'D:\Oyunlar\Oyun' -Islem Kur
  -Islem Onar modelleri doğrular. -Islem Kaldir kurulum kaydına göre 32 veya 64 bit kaldırmayı seçer.
#>
[CmdletBinding()]
param(
    [string]$OyunKlasoru = '',
    [string]$Exe = '',
    [ValidateSet('', 'dxgi', 'd3d9', 'opengl32')]
    [string]$Api = '',
    [ValidateSet('', 'mochizuki', 'koru')]
    [string]$Motor = '',
    [string]$NvngxDlssg = '',
    [string]$NvngxDlss = '',
    [switch]$Sessiz,
    [ValidateSet('Kur', 'Onar', 'Kaldir')]
    [string]$Islem,
    [ValidateSet('dxgi.dll','winmm.dll','d3d12.dll','winhttp.dll','wininet.dll','dbghelp.dll','d3d9.dll')]
    [string]$Proxy,
    [ValidateSet('', 'AmdMfg', 'AmdMfgLegacy', 'XeFG')]
    [string]$KareUretimi = ''
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$paket = Split-Path -Parent $PSScriptRoot
$psExe = Join-Path $PSHOME 'powershell.exe'

$kurulumKilidi = $null
$geriAl = [Collections.Stack]::new()
function Yaz([string]$m, [string]$renk = 'Gray') { Write-Host $m -ForegroundColor $renk }
function Bitir([int]$kod) {
    if ($null -ne $kurulumKilidi) { $kurulumKilidi.Dispose() }
    if (-not $Sessiz) {
        Write-Host ''
        Read-Host 'Kapatmak için Enter tuşuna basın' | Out-Null
    }
    exit $kod
}
function GeriAl {
    # Replay only successful writes from this invocation, in reverse order.
    while ($geriAl.Count) {
        $kayit = $geriAl.Pop()
        try {
            if ((Sha256 $kayit.Hedef) -ne $kayit.Ozet) {
                Yaz "Kurulum sırasında değişen dosya korundu: $($kayit.Hedef)" 'Yellow'
            } elseif ($null -ne $kayit.Ini) {
                DosyaYaz $kayit.Hedef { param($yol) [IO.File]::WriteAllBytes($yol, $kayit.Ini) }
            } elseif ($kayit.Yedek) {
                DosyaYaz $kayit.Hedef { param($yol) [IO.File]::Copy($kayit.Yedek, $yol) }
            } else { [IO.File]::Delete($kayit.Hedef) }
        } catch { Yaz "Geri alınamadı: $($kayit.Hedef) $($_.Exception.Message)" 'Yellow' }
    }
}
function Hata([string]$m) {
    GeriAl
    Write-Host ''
    Write-Host "HATA: $m" -ForegroundColor Red
    Bitir 1
}
trap { Hata $_.Exception.Message }
function Sec([string]$baslik, [string[]]$secenekler, [int]$varsayilan = 1) {
    if ($Sessiz) { return $varsayilan }
    Write-Host ''
    Write-Host $baslik -ForegroundColor Yellow
    for ($i = 0; $i -lt $secenekler.Count; $i++) { Write-Host ("  [{0}] {1}" -f ($i + 1), $secenekler[$i]) }
    while ($true) {
        $cevap = Read-Host "Numara (Enter = $varsayilan)"
        if ([string]::IsNullOrWhiteSpace($cevap)) { return $varsayilan }
        $n = 0
        if ([int]::TryParse($cevap, [ref]$n) -and $n -ge 1 -and $n -le $secenekler.Count) { return $n }
        Write-Host 'Geçersiz seçim.'
    }
}
function Sha256([string]$yol) {
    $alg = [System.Security.Cryptography.SHA256]::Create()
    $fs = [IO.File]::OpenRead($yol)
    try { return ([BitConverter]::ToString($alg.ComputeHash($fs))).Replace('-', '').ToLowerInvariant() }
    finally { $fs.Dispose(); $alg.Dispose() }
}
# Write beside the destination. A failed copy never truncates a working DLL or a manifest.
function DosyaYaz([string]$hedef, [scriptblock]$yazici, [string]$beklenen = '') {
    $tmp = Join-Path (Split-Path -Parent $hedef) ([IO.Path]::GetRandomFileName())
    try {
        & $yazici $tmp
        if ($beklenen -and (Sha256 $tmp) -ne $beklenen) { throw "Dosya doğrulanamadı: $hedef" }
        if ([IO.File]::Exists($hedef)) { [IO.File]::Replace($tmp, $hedef, [System.Management.Automation.Language.NullString]::Value) }
        else { [IO.File]::Move($tmp, $hedef) }
    } finally { if ([IO.File]::Exists($tmp)) { [IO.File]::Delete($tmp) } }
}
function Yazilabilir([string]$hedef) {
    if (Test-Path -LiteralPath $hedef) {
        $f = [IO.File]::Open($hedef, 'Open', 'ReadWrite', 'None')
        $f.Dispose()
    }
}
function NvDosyaBizim([string]$hedef, [string]$ad, [hashtable]$kayitlar) {
    return -not [IO.File]::Exists($hedef) -or ($kayitlar.ContainsKey($ad) -and (Sha256 $hedef) -eq $kayitlar[$ad])
}
# PE başlığındaki makine: 0x14c 32-bit, 0x8664 64-bit, 0 okunamadı.
function PeMakine([string]$yol) {
    try {
        $fs = [IO.File]::OpenRead($yol)
        try {
            $br = New-Object IO.BinaryReader($fs)
            [void]$fs.Seek(0x3C, 'Begin')
            $pe = $br.ReadInt32()
            if ($pe -le 0 -or $pe -gt $fs.Length - 6) { return 0 }
            [void]$fs.Seek($pe, 'Begin')
            if ($br.ReadUInt32() -ne 0x4550) { return 0 }
            return [int]$br.ReadUInt16()
        } finally { $fs.Dispose() }
    } catch { return 0 }
}
# Both install paths carry the x64 provider for later selection in the FG menu.
# Validate the pair before any writes, without loading code from the installer.
function AmdPaketDogrula {
    $liste = Join-Path $paket 'SHA256SUMS.txt'
    if (-not [IO.File]::Exists($liste)) { Hata 'SHA256SUMS.txt eksik. Tam paketi yeniden çıkarın.' }
    $ozet = @{}
    foreach ($satir in [IO.File]::ReadAllLines($liste)) {
        if ($satir -match '^([a-f0-9]{64}) \*OptiScaler/AmdMfg/(LemmyAmdMfg|LemmyFsr402)\.dll$') {
            $ad = $Matches[2]
            if ($ozet.ContainsKey($ad)) { Hata "Tekrarlanan AMD MFG kaydı: $ad.dll" }
            $ozet[$ad] = $Matches[1]
        }
    }
    if ($ozet['LemmyFsr402'] -ne 'e6843252f58b0341a0d80f6a20bc0d840643ee95bc48c22cac08745344577bb6') {
        Hata 'AMD MFG için gereken FSR 4.0.2 çekirdeğinin özeti geçersiz.'
    }
    foreach ($ad in @('LemmyAmdMfg', 'LemmyFsr402')) {
        $yol = Join-Path $paket "OptiScaler\AmdMfg\$ad.dll"
        if (-not $ozet[$ad] -or (PeMakine $yol) -ne 0x8664 -or (Sha256 $yol) -ne $ozet[$ad]) {
            Hata "AMD MFG dosyası eksik veya bozuk: $ad.dll. Tam paketi yeniden çıkarın."
        }
        if ($ad -eq 'LemmyAmdMfg') {
            # The release build verifies the actual exports. Catch a mixed 2.2
            # installation here even if the old DLL and its digest were copied together.
            $dll = [Text.Encoding]::ASCII.GetString([IO.File]::ReadAllBytes($yol))
            foreach ($api in @('LemmyAmdRead222', 'LemmyAmdGet221', 'LemmyAmdSet221', 'LemmyAmdReady22', 'LemmyAmdMultiplier22',
                              'ffxCreateContext', 'ffxDestroyContext', 'ffxQuery', 'ffxConfigure', 'ffxDispatch')) {
                if (-not $dll.Contains($api + [char]0)) { Hata "AMD MFG sürümü uyumsuz. $api eksik." }
            }
        }
    }
}
function KlasorSec {
    try {
        Add-Type -AssemblyName System.Windows.Forms
        $dlg = New-Object System.Windows.Forms.FolderBrowserDialog
        $dlg.Description = 'Oyunun .exe dosyasının bulunduğu klasörü seçin'
        $dlg.ShowNewFolderButton = $false
        try {
            if ($dlg.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) { return $dlg.SelectedPath }
        } finally { $dlg.Dispose() }
    } catch { }
    return $null
}
function IniYaz([string]$ini, [string]$bolum, [System.Collections.IDictionary]$ayarlar) {
    $satirlar = [System.Collections.Generic.List[string]]::new()
    if (Test-Path -LiteralPath $ini -PathType Leaf) { $satirlar.AddRange([IO.File]::ReadAllLines($ini)) }
    # SimpleIni merges repeated sections and gives the last value priority.
    # Update every occurrence of the requested keys, leaving all others alone.
    $icinde = $false
    $son = -1
    $bulunan = @{}
    for ($i = 0; $i -lt $satirlar.Count; ++$i) {
        if ($satirlar[$i] -match '^\s*\[([^\]]*)\]') {
            $icinde = ($Matches[1].Trim() -eq $bolum)
            if ($icinde) { $son = $i + 1 }
            continue
        }
        if (-not $icinde) { continue }
        $son = $i + 1
        # Regex IgnoreCase can treat "FGInput" and "fginput" as different in tr-TR.
        $esit = $satirlar[$i].IndexOf('=')
        if ($esit -lt 1) { continue }
        $ad = $satirlar[$i].Substring(0, $esit).Trim()
        foreach ($k in $ayarlar.Keys) {
            if ($ad -eq $k) {
                $satirlar[$i] = "$k=$($ayarlar[$k])"
                $bulunan[$k] = $true
                break
            }
        }
    }
    if ($son -lt 0) {
        $satirlar.Add('')
        $satirlar.Add("[$bolum]")
        $son = $satirlar.Count
    }
    foreach ($k in $ayarlar.Keys) {
        if (-not $bulunan.ContainsKey($k)) { $satirlar.Insert($son, "$k=$($ayarlar[$k])"); ++$son }
    }
    DosyaYaz $ini { param($yol) [IO.File]::WriteAllLines($yol, $satirlar, [Text.UTF8Encoding]::new($false)) }
}
function IniOku([string]$ini, [string]$bolum, [string]$anahtar) {
    if (-not (Test-Path -LiteralPath $ini -PathType Leaf)) { return $null }
    $icinde = $false
    $deger = $null
    foreach ($s in [IO.File]::ReadAllLines($ini)) {
        if ($s -match '^\s*\[([^\]]*)\]') { $icinde = ($Matches[1].Trim() -eq $bolum); continue }
        if (-not $icinde) { continue }
        $esit = $s.IndexOf('=')
        if ($esit -gt 0 -and $s.Substring(0, $esit).Trim() -eq $anahtar) { $deger = $s.Substring($esit + 1).Trim() }
    }
    return $deger
}

# One profile editor for native games and the 64-bit host of a 32-bit game.
# Leave user NR, latency, multiplier and XeFG settings alone. Switching back to
# XeFG keeps the selected guide source (final image or the game's upscaler).
function KareAyarla([string]$ini, [string]$secenek) {
    if (-not $secenek) { return }
    $cikis = if ($secenek -eq 'XeFG') { 'XeFG' } else { 'AmdMfg' }
    IniYaz $ini 'FrameGen' ([ordered]@{ Enabled = 'true'; FGInput = 'upscaler'; FGOutput = $cikis })
    if ($secenek -eq 'AmdMfg') {
        IniYaz $ini 'DlssNr' ([ordered]@{ PresentWithoutUpscaler = 'false'; RunBeforeSR = 'true' })
    } elseif ($secenek -eq 'AmdMfgLegacy') {
        IniYaz $ini 'DlssNr' ([ordered]@{ PresentWithoutUpscaler = 'true' })
    }
}

function KareBilgisi {
    if ($KareUretimi -eq 'AmdMfg') { Yaz 'AMD MFG seçildi. Oyunun kendi yükselticisini açın.' 'Green' }
    if ($KareUretimi -eq 'AmdMfgLegacy') { Yaz 'Deneysel AMD MFG seçildi. Hareket bilgisi son görüntüden hesaplanır.' 'Green' }
    if ($KareUretimi -eq 'XeFG') { Yaz 'XeFG seçildi.' 'Green' }
    Yaz 'Oyunda Insert tuşuyla menüyü açın. Kare üretimi ve çarpan ayarları FG sekmesinde.'
}

# Ignore obsolete runtime files left in a reused installer directory.
function AktifDosya([string]$yol) {
    return $yol -notmatch '(?i)(?:^|[\\/])(?:daniel[^\\/]*|neuralhub[^\\/]*|lmxxf[^\\/]*|dlssnr_amd_[^\\/]*|rdna2nrruntime[^\\/]*)(?:[\\/]|$)'
}

Yaz ''
Yaz 'Lemmylevni 2.2.1' 'Cyan'
# A command-line folder keeps its original meaning. A double-click shows the single menu.
if (-not $Islem) {
    $Islem = 'Kur'
    if (-not $OyunKlasoru -and -not $Sessiz) {
        $n = Sec 'Oyunu kapatın ve işlem seçin' @('Kur / güncelle', 'Mochizuki modellerini onar', 'Kaldır', 'Çıkış')
        if ($n -eq 4) { exit 0 }
        $Islem = @('Kur', 'Onar', 'Kaldir')[$n - 1]
    }
}

# --- Oyun klasörü ve exe ---
if ([string]::IsNullOrWhiteSpace($OyunKlasoru)) {
    if ($Sessiz) { Hata 'Sessiz kurulumda -OyunKlasoru gerekir.' }
    Yaz 'Oyunun .exe dosyasının bulunduğu klasörü seçin...' 'Yellow'
    $OyunKlasoru = KlasorSec
    if ([string]::IsNullOrWhiteSpace($OyunKlasoru)) { Yaz 'Klasör seçilmedi; işlem yapılmadı.'; exit 0 }
}
if (-not (Test-Path -LiteralPath $OyunKlasoru -PathType Container)) { Hata "Klasör yok: $OyunKlasoru" }
$oyun = (Resolve-Path -LiteralPath $OyunKlasoru).ProviderPath
if ($oyun.TrimEnd('\') -ieq $paket.TrimEnd('\')) { Hata 'Paket klasörü oyun klasörü olamaz.' }

# At most one KUR operation per game folder, including repair and removal.
# No lock file is left on cancellation or process termination.
$alg = [Security.Cryptography.SHA256]::Create()
try { $anahtar = [BitConverter]::ToString($alg.ComputeHash([Text.Encoding]::UTF8.GetBytes($oyun.TrimEnd('\').ToUpperInvariant()))) }
finally { $alg.Dispose() }
$yeniKilit = $false
$kurulumKilidi = [Threading.Mutex]::new($false, "Local\Lemmylevni-$anahtar", [ref]$yeniKilit)
if (-not $yeniKilit) { Hata 'Bu klasörde başka bir kurulum veya bakım işlemi sürüyor.' }

# Maintenance must still work when a model is missing from the distribution.
if ($Islem -eq 'Onar') {
    & $psExe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'ONAR.ps1') -GamePath $oyun
    if ($LASTEXITCODE -ne 0) { Hata 'Model onarımı tamamlanamadı.' }
    Bitir 0
}
if ($Islem -eq 'Kaldir') {
    $x86 = Test-Path -LiteralPath (Join-Path $oyun 'OptiScaler64\Lemmylevni-kurulum.txt') -PathType Leaf
    $x64 = (Test-Path -LiteralPath (Join-Path $oyun 'amd-presr-install.txt') -PathType Leaf) -or
           (Test-Path -LiteralPath (Join-Path $oyun 'Mochizuki-install.sha256') -PathType Leaf)
    if ($x86 -and $x64) { Hata 'Bu klasörde iki kurulum kaydı var. Hiçbir dosya kaldırılmadı.' }
    if (-not $x86 -and -not $x64) { Hata 'Bu klasörde Lemmylevni kurulum kaydı bulunamadı.' }
    if (-not $Sessiz) {
        Yaz "Oyun klasörü  $oyun"
        if ($x86) { Yaz 'İlk kurulumdan önce yedeklenen dosyalar geri yüklenir.' }
        else { Yaz '64 bit kurulum kaldırılır. Yedek klasörleri saklanır.' }
        if ((Sec 'Kayıtlı mod dosyaları ve modun ayarları kaldırılsın mı?' @('Vazgeç', 'Kaldır')) -ne 2) { exit 0 }
    }
    if ($x86) {
        & $psExe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'Kaldir.ps1') -OyunKlasoru $oyun -Sessiz
    } else {
        $log = & $psExe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'uninstall-amd-presr.ps1') -GameDir $oyun -NonInteractive -NoPause
        if ($LASTEXITCODE -ne 0) { $log | Out-Host }
    }
    if ($LASTEXITCODE -ne 0) { Hata 'Kaldırma tamamlanamadı.' }
    Yaz 'Kaldırma tamamlandı.' 'Green'
    Bitir 0
}

# --- Kurulum paketi ---
$gerekli = @('OptiScaler.dll', 'OptiScaler.ini', 'MochizukiNrRuntime.dll', 'dlssnr-amd\shaders\frame-reuse\guides.spv', 'x86\OptiScalerDx9Host.exe', 'x86\dxgi.dll', 'x86\d3d9.dll',
             'x86\opengl32.dll')
foreach ($g in $gerekli) {
    if (-not (Test-Path -LiteralPath (Join-Path $paket $g) -PathType Leaf)) {
        Hata "Paket eksik: $g. Zip'in tamamını bir klasöre çıkarıp KUR.bat'i oradan çalıştırın."
    }
}

$MochizukiModels = @{
    'dlssnr.bin' = '2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd'
    'dlssnr-small.bin' = '7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33'
}
foreach ($ad in $MochizukiModels.Keys) {
    $model = Join-Path $paket "dlssnr-amd\$ad"
    if (-not (Test-Path -LiteralPath $model -PathType Leaf) -or (Sha256 $model) -ne $MochizukiModels[$ad]) {
        Hata "Mochizuki modeli eksik veya bozuk: $ad. ZIP'in tamamını yeniden çıkarın."
    }
}

if ($Exe) {
    $exeYol = if ([IO.Path]::IsPathRooted($Exe)) { $Exe } else { Join-Path $oyun $Exe }
    if (-not (Test-Path -LiteralPath $exeYol -PathType Leaf)) { Hata "Exe yok: $exeYol" }
} else {
    $exeler = @(Get-ChildItem -LiteralPath $oyun -Filter '*.exe' -File |
        Where-Object { $_.Name -notmatch '(?i)^(unins|uninstall|setup|crash|report|launcher|vc_?redist|dxsetup)' } |
        Sort-Object Length -Descending)
    if ($exeler.Count -eq 0) { Hata "Bu klasörde oyun .exe dosyası yok: $oyun" }
    $exeYol = $exeler[0].FullName
    if ($exeler.Count -gt 1) {
        $n = Sec 'Hangi .exe oyunun kendisi?' @($exeler | ForEach-Object { '{0} ({1:N0} MB)' -f $_.Name, ($_.Length / 1MB) }) 1
        $exeYol = $exeler[$n - 1].FullName
    }
}
$makine = PeMakine $exeYol
if ($makine -ne 0x14c -and $makine -ne 0x8664) { Hata "Exe okunamadı: $exeYol" }
Yaz ('Oyun: {0} ({1})' -f (Split-Path -Leaf $exeYol), $(if ($makine -eq 0x14c) { '32-bit' } else { '64-bit' })) 'Green'

if ($makine -eq 0x14c -and $KareUretimi -eq 'AmdMfg') {
    Hata '32 bit oyunlarda doğrudan DX12 seçilemez. Eski oyunlar için AmdMfgLegacy veya XeFG kullanın.'
}
AmdPaketDogrula
if (-not $KareUretimi -and -not $Sessiz) {
    $secenekler = @('Mevcut ayarı veya paket varsayılanını koru', 'XeFG')
    $degerler = @('', 'XeFG')
    $yapi = Get-ItemPropertyValue -LiteralPath 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' -Name CurrentBuildNumber -ErrorAction SilentlyContinue
    if ([int]$yapi -ge 22000) {
        if ($makine -eq 0x8664) {
            $secenekler += 'AMD MFG (Windows 11, RX 9000, doğrudan DX12 ve oyun içi yükseltici)'
            $degerler += 'AmdMfg'
        }
        $secenekler += 'AMD MFG, eski oyunlar (deneysel, Windows 11, RX 9000, yükseltici olmadan son görüntü)'
        $degerler += 'AmdMfgLegacy'
    }
    $n = Sec 'Kare üretimi' $secenekler
    $KareUretimi = $degerler[$n - 1]
}

$tarih = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
$yedek = Join-Path $oyun "Lemmylevni-yedek-$tarih"
# Aynı anda yapılmış iki kurulumun yedeği birbirinin üzerine yazılmasın.
for ($n = 2; Test-Path -LiteralPath $yedek; $n++) { $yedek = Join-Path $oyun ("Lemmylevni-yedek-$tarih-{0:D2}" -f $n) }
$kurulanlar = [System.Collections.Generic.List[string]]::new()
$yedeklendi = $false

function Kopyala([string]$kaynak, [string]$goreli) {
    $hedef = Join-Path $oyun $goreli
    $ozet = Sha256 $kaynak
    $y = $null
    if (Test-Path -LiteralPath $hedef -PathType Leaf) {
        # Aynı dosya önceden kullanıcıya aitse onu üstlenme.
        if ((Sha256 $hedef) -eq $ozet) {
            if ($onceki.ContainsKey($goreli)) { $ozetler[$goreli] = $ozet }
            return
        }
        $y = Join-Path $yedek $goreli
        [void][IO.Directory]::CreateDirectory((Split-Path -Parent $y))
        Copy-Item -LiteralPath $hedef -Destination $y -Force
        # Modun önceki sürümünü sakla ama kaldırmada oyuna geri koyma.
        if ($onceki.ContainsKey($goreli)) { $guncellemeler.Add("$yedekAdi|$goreli") }
        $script:yedeklendi = $true
    }
    [void][IO.Directory]::CreateDirectory((Split-Path -Parent $hedef))
    try { DosyaYaz $hedef { param($yol) [IO.File]::Copy($kaynak, $yol) } $ozet }
    catch [IO.IOException] { Hata "$goreli yazılamadı: $($_.Exception.Message). Oyunu tamamen kapatıp tekrar deneyin." }
    $geriAl.Push(@{ Hedef=$hedef; Yedek=$y; Ozet=$ozet; Ini=$null })
    $kurulanlar.Add($goreli)
    $ozetler[$goreli] = $ozet
}
function KlasorKopyala([string]$kaynak, [string]$goreliHedef) {
    if (-not (Test-Path -LiteralPath $kaynak -PathType Container)) { return }
    Get-ChildItem -LiteralPath $kaynak -Recurse -File | ForEach-Object {
        $ic = $_.FullName.Substring($kaynak.Length).TrimStart('\', '/')
        if (AktifDosya $ic) { Kopyala $_.FullName (Join-Path $goreliHedef $ic) }
    }
}

# --- NVIDIA dosyaları (kullanıcının kendi kopyası; pakette yok) ---
# OpenFG ağ ağırlıklarını nvngx_dlssg.dll'den, OpenSR nvngx_dlss.dll'den okur. Dosya kullanıcıdan istenir, denetlenir
# ve yalnız runtime'ların baktığı yere kopyalanır: dlssg OptiScaler'ın yanına, dlss opensr\ klasörüne (OptiScaler'ın
# kendi DLSS araması oraya bakmaz).
function NvngxDenetle([string]$yol, [string]$ad) {
    if (-not (Test-Path -LiteralPath $yol -PathType Leaf)) { return 'dosya yok' }
    if ((PeMakine $yol) -ne 0x8664) { return '64-bit bir DLL değil' }
    $vi = [Diagnostics.FileVersionInfo]::GetVersionInfo($yol)
    $asil = [string]$vi.OriginalFilename
    # NVIDIA OriginalFilename alanına dosya adı değil derleme numarası yazar ("CL 37453033"); ad, dosya adından denetlenir.
    if ((Split-Path -Leaf $yol) -ine $ad -and $asil -ine $ad) { return "dosyanın adı $ad değil" }
    if ($vi.FileMajorPart -lt 310) { return "sürüm $($vi.FileVersion); 310.x ya da yenisi gerekir" }
    return $null
}
function NvngxSor([string]$ad, [string]$kim, [string]$verilen) {
    if ($verilen) {
        $y = $verilen.Trim().Trim('"')
        if (Test-Path -LiteralPath $y -PathType Container) { $y = Join-Path $y $ad }
        $neden = NvngxDenetle $y $ad
        if ($neden) { Hata "$ad kullanılamaz: $neden ($y)" }
        return (Resolve-Path -LiteralPath $y).ProviderPath
    }
    if ($Sessiz) { return $null }
    Write-Host ''
    Write-Host "$kim için $ad (isteğe bağlı, pakette yok)." -ForegroundColor Yellow
    Write-Host '  Dosyanın ya da içinde bulunduğu klasörün yolunu yazın veya dosyayı bu pencereye sürükleyin.'
    Write-Host '  Enter: atla.'
    while ($true) {
        $cevap = Read-Host "$ad yolu"
        if ([string]::IsNullOrWhiteSpace($cevap)) { Yaz "$ad atlandı."; return $null }
        $y = $cevap.Trim().Trim('"').Trim("'")
        if (Test-Path -LiteralPath $y -PathType Container) { $y = Join-Path $y $ad }
        $neden = NvngxDenetle $y $ad
        if (-not $neden) { $y = (Resolve-Path -LiteralPath $y).ProviderPath; Yaz ("{0}: {1} (sürüm {2})" -f $ad, $y, [Diagnostics.FileVersionInfo]::GetVersionInfo($y).FileVersion) 'Green'; return $y }
        Write-Host "Kullanılamaz: $neden. Tekrar deneyin ya da Enter ile atlayın." -ForegroundColor Red
    }
}
$nvRuntimeVar = Test-Path -LiteralPath (Join-Path $paket 'OpenFgRuntime.dll') -PathType Leaf
$nvDlssg = $null; $nvDlss = $null
if ($nvRuntimeVar -and ($NvngxDlssg -or $NvngxDlss -or
    (-not $Sessiz -and (Sec 'OpenFG / OpenSR için kendi NVIDIA dosyalarınızı eklemek ister misiniz?' @('Atla', 'Dosyaları seç')) -eq 2))) {
    $nvDlssg = NvngxSor 'nvngx_dlssg.dll' 'OpenFG (kare üretimi)' $NvngxDlssg
    $nvDlss = NvngxSor 'nvngx_dlss.dll' 'OpenSR (ölçekleme)' $NvngxDlss
}

# --- NR motoru ---
function MotorSec([string]$mevcut) {
    if ($Motor -ne 'mochizuki' -and ([string]$mevcut) -match '^\s*(off|none)\s*(?:[;#].*)?$') { return 'off' }
    return 'mochizuki'
}

if ($makine -eq 0x8664) {
    $ini = Join-Path $oyun 'OptiScaler.ini'
    $oncekiIni = $null
    if ([IO.File]::Exists($ini)) { $oncekiIni = [IO.File]::ReadAllBytes($ini) }
    $oncekiMotor = IniOku $ini 'DlssNr' 'NrBackend'
    $secim = MotorSec $oncekiMotor
    if (-not $Proxy) {
        $adlar = @('dxgi.dll', 'winmm.dll', 'd3d12.dll', 'winhttp.dll', 'wininet.dll', 'dbghelp.dll', 'd3d9.dll')
        $varsayilan = 1
        $kayit64 = Join-Path $oyun 'amd-presr-install.txt'
        if (Test-Path -LiteralPath $kayit64 -PathType Leaf) {
            foreach ($s in [IO.File]::ReadAllLines($kayit64)) {
                if ($s -match '^proxy=(.+)$') {
                    $index = [Array]::IndexOf($adlar, $Matches[1].Trim().ToLowerInvariant())
                    if ($index -ge 0) { $varsayilan = $index + 1 }
                    break
                }
            }
        }
        $n = Sec '64 bit bağlantı dosyası (Direct3D 9 için d3d9.dll, Enter ile önerilen seçim)' $adlar $varsayilan
        $Proxy = $adlar[$n - 1]
    }
    Yaz "Kuruluyor  $Proxy" 'Cyan'
    # No second wizard. The worker backs up an older OptiScaler and refuses to replace other mods.
    $setup = Join-Path $PSScriptRoot 'install-amd-presr.ps1'
    $log = & $psExe -NoProfile -ExecutionPolicy Bypass -File $setup -Root $paket -GameDir $oyun -Proxy $Proxy -NonInteractive -NoPause
    if ($LASTEXITCODE -ne 0) {
        $log | Out-Host
        Hata "64 bit kurulum tamamlanamadı. $Proxy başka bir moda aitse farklı bir bağlantı dosyası seçin."
    }
    # The worker normalizes NrBackend and encoding. Keep an existing profile byte for
    # byte unless a migration or an explicit choice needs changes. Stage both sections
    # in one file and keep rollback data until optional NVIDIA copies finish.
    if ($null -eq $oncekiIni) { $oncekiIni = [IO.File]::ReadAllBytes($ini) }
    $geriAl.Push(@{ Hedef=$ini; Ozet=(Sha256 $ini); Ini=$oncekiIni })
    DosyaYaz $ini {
        param($ayarDosyasi)
        [IO.File]::WriteAllBytes($ayarDosyasi, $oncekiIni)
        if ($oncekiMotor -ne $secim) { IniYaz $ayarDosyasi 'DlssNr' ([ordered]@{ NrBackend = $secim }) }
        KareAyarla $ayarDosyasi $KareUretimi
    }
    $geriAl.Peek().Ozet = Sha256 $ini
    # Kullanıcının NVIDIA dosyaları. Oyunun kendi nvngx_dlssg.dll'ine dokunulmaz; KALDIR yalnız bu listedekini,
    # özeti tutuyorsa siler.
    if ($nvDlssg -or $nvDlss) {
        $nvListe = Join-Path $oyun 'Lemmylevni-nvngx.sha256'
        $nvBizim = @{}
        if (Test-Path -LiteralPath $nvListe -PathType Leaf) {
            foreach ($s in [IO.File]::ReadAllLines($nvListe)) { if ($s -match '^([a-f0-9]{64}) \*(.+)$') { $nvBizim[$Matches[2]] = $Matches[1] } }
        }
        foreach ($nv in @(@($nvDlssg, 'nvngx_dlssg.dll'), @($nvDlss, 'opensr\nvngx_dlss.dll'))) {
            if (-not $nv[0]) { continue }
            if (-not (Test-Path -LiteralPath (Join-Path $oyun 'OpenSrRuntime.dll') -PathType Leaf)) { Yaz "UYARI: OpenFG/OpenSR kurulmamış; $($nv[1]) kopyalanmadı." 'Yellow'; break }
            $hedef = Join-Path $oyun $nv[1]
            if (-not (NvDosyaBizim $hedef $nv[1] $nvBizim)) {
                Yaz "Oyunda zaten $($nv[1]) var; ona dokunulmadı, runtime onu kullanır." 'Yellow'
                continue
            }
            [void][IO.Directory]::CreateDirectory((Split-Path -Parent $hedef))
            $nvOzet = Sha256 $nv[0]
            try { DosyaYaz $hedef { param($yol) [IO.File]::Copy($nv[0], $yol) } $nvOzet }
            catch [IO.IOException] { Hata "$($nv[1]) yazılamadı: $($_.Exception.Message). Oyunu tamamen kapatıp tekrar deneyin." }
            $nvBizim[$nv[1]] = $nvOzet
            Yaz "$($nv[1]) kopyalandı." 'Green'
        }
        if ($nvBizim.Count) {
            $nvSatirlar = [string[]]@($nvBizim.Keys | Sort-Object | ForEach-Object { '{0} *{1}' -f $nvBizim[$_], $_ })
            DosyaYaz $nvListe { param($yol) [IO.File]::WriteAllLines($yol, $nvSatirlar, [Text.UTF8Encoding]::new($false)) }
        }
    }
    Yaz ''
    $geriAl.Clear()
    KareBilgisi
    Yaz 'Kurulum bitti.' 'Green'
    Bitir 0
}

# --- 32-bit: köprü ---
$bytes = [IO.File]::ReadAllBytes($exeYol)
$metin = [Text.Encoding]::ASCII.GetString($bytes)
$bulunan = @()
if ($metin -match '(?i)d3d11\.dll|d3d10(_1)?\.dll|dxgi\.dll') { $bulunan += 'dxgi' }
if ($metin -match '(?i)d3d9\.dll') { $bulunan += 'd3d9' }
if ($metin -match '(?i)opengl32\.dll') { $bulunan += 'opengl32' }
$secilenApi = $Api
if (-not $secilenApi) {
    if ($bulunan.Count -eq 1) { $secilenApi = $bulunan[0] }
    else {
        $varsayilan = if ($bulunan -contains 'dxgi') { 1 } elseif ($bulunan -contains 'd3d9') { 2 } elseif ($bulunan -contains 'opengl32') { 3 } else { 1 }
        $n = Sec 'Oyunun grafik API''si (exe''de birden fazla ya da hiçbiri bulundu):' @(
            'Direct3D 10/11 (x86\dxgi.dll)', 'Direct3D 9 (x86\d3d9.dll)', 'OpenGL (x86\opengl32.dll)') $varsayilan
        $secilenApi = @('dxgi', 'd3d9', 'opengl32')[$n - 1]
    }
}
$kopru = "$secilenApi.dll"
Yaz "Köprü: x86\$kopru -> oyun klasörü, 64-bit taraf: OptiScaler64\" 'Green'

$nrCopies = @(& (Join-Path $PSScriptRoot 'NrCopies.ps1') -PackageRoot $paket)
$h = 'OptiScaler64'
# Kayıt, önceki kurulumların kaydıyla birleşir: KALDIR ilk kurulumun yedeğini ve INI'yi kimin oluşturduğunu bilmeli.
$kayit = Join-Path $oyun "$h\Lemmylevni-kurulum.txt"
$yedekler = [System.Collections.Generic.List[string]]::new()
$iniBizim = $false
$onceki = @{}
$ozetler = @{}
$guncellemeler = [System.Collections.Generic.List[string]]::new()
$yedekAdi = Split-Path -Leaf $yedek
if (Test-Path -LiteralPath $kayit -PathType Leaf) {
    foreach ($s in [IO.File]::ReadAllLines($kayit)) {
        if ($s -like 'yedek=?*') { $yedekler.Add($s.Substring(6)) }
        elseif ($s -eq 'ini=yeni') { $iniBizim = $true }
        elseif ($s -like 'dosya=?*') {
            $onceki[$s.Substring(6)] = $true
            $kurulanlar.Add($s.Substring(6))
        }
        elseif ($s -like 'guncelleme=?*') { $guncellemeler.Add($s.Substring(11)) }
        elseif ($s -match '^ozet=([a-f0-9]{64}) \*(.+)$') { $ozetler[$Matches[2]] = $Matches[1] }
    }
}
$mevcutProxy = Join-Path $oyun $kopru
if (Test-Path -LiteralPath $mevcutProxy -PathType Leaf) {
    $mevcutOzet = Sha256 $mevcutProxy
    # 2.1.9 recorded the proxy name without a digest. A host folder by itself proves nothing.
    $bizim = $mevcutOzet -eq (Sha256 (Join-Path $paket "x86\$kopru")) -or
             ($onceki.ContainsKey($kopru) -and (-not $ozetler.ContainsKey($kopru) -or $ozetler[$kopru] -eq $mevcutOzet))
    if (-not $bizim) {
        $n = Sec "Oyun klasöründe başka bir $kopru var (ReShade ya da başka bir mod olabilir). Yedeklenip değiştirilsin mi?" @('Evet', 'Hayır, kurulumu durdur') 2
        if ($n -ne 1) { Yaz 'Kurulum durduruldu; hiçbir dosya değişmedi.'; Bitir 0 }
        # On explicit replacement the current DLL belongs to the user.
        $onceki.Remove($kopru)
    }
}

Yazilabilir $kayit
Yazilabilir $mevcutProxy
foreach ($ad in @('OptiScalerDx9Host.exe', 'OptiScaler.dll', 'MochizukiNrRuntime.dll', 'OptiScaler.ini')) {
    Yazilabilir (Join-Path $oyun "$h\$ad")
}
Kopyala (Join-Path $paket 'x86\OptiScalerDx9Host.exe') "$h\OptiScalerDx9Host.exe"
Kopyala (Join-Path $paket 'OptiScaler.dll') "$h\OptiScaler.dll"
KlasorKopyala (Join-Path $paket 'OptiScaler') "$h\OptiScaler"
Get-ChildItem -LiteralPath (Join-Path $paket 'OptiScaler') -Filter '*.dll' -File | Where-Object { AktifDosya $_.Name } | ForEach-Object { Kopyala $_.FullName "$h\$($_.Name)" }

Kopyala (Join-Path $paket 'MochizukiNrRuntime.dll') "$h\MochizukiNrRuntime.dll"
KlasorKopyala (Join-Path $paket 'dlssnr-amd') "$h\dlssnr-amd"
foreach ($copy in $nrCopies) { Kopyala $copy.Source (Join-Path $h $copy.Target) }
# OpenFG ve OpenSR (OpenNeuralRendering, kaynaktan derlendi): 64-bit OptiScaler'ın yanına.
foreach ($rt in @(@('OpenFgRuntime.dll', 'openfg'), @('OpenSrRuntime.dll', 'opensr'))) {
    $rtDll = Join-Path $paket $rt[0]
    if (Test-Path -LiteralPath $rtDll -PathType Leaf) {
        Kopyala $rtDll "$h\$($rt[0])"
        KlasorKopyala (Join-Path $paket $rt[1]) "$h\$($rt[1])"
    }
}
# Mevcut NVIDIA dosyalarından yalnız kurulumdaki özeti eşleşen kopyaları güncelle.
foreach ($nv in @(@($nvDlssg, "$h\nvngx_dlssg.dll"), @($nvDlss, "$h\opensr\nvngx_dlss.dll"))) {
    if (-not $nv[0]) { continue }
    if (NvDosyaBizim (Join-Path $oyun $nv[1]) $nv[1] $ozetler) {
        Kopyala $nv[0] $nv[1]
        Yaz "$($nv[1]) kopyalandı." 'Green'
    } else { Yaz "Mevcut $($nv[1]) korundu." 'Yellow' }
}

$ini = Join-Path $oyun "$h\OptiScaler.ini"
$yeniIni = -not (Test-Path -LiteralPath $ini -PathType Leaf)
if ($yeniIni) {
    Kopyala (Join-Path $paket 'OptiScaler.ini') "$h\OptiScaler.ini"
    if (-not $KareUretimi) { Yaz 'Yeni OptiScaler.ini dosyasında son görüntü için NR ve XeFG açık.' 'Green' }
}
$oncekiMotor = IniOku $ini 'DlssNr' 'NrBackend'
$secim = MotorSec $oncekiMotor
if ($yeniIni -or $KareUretimi -or $oncekiMotor -ne $secim) {
    # Stage both sections together. A second edit must never leave only half
    # of the selected profile on disk or invalidate the rollback digest.
    $oncekiIni = [IO.File]::ReadAllBytes($ini)
    DosyaYaz $ini {
        param($ayarDosyasi)
        [IO.File]::WriteAllBytes($ayarDosyasi, $oncekiIni)
        if ($yeniIni) {
            IniYaz $ayarDosyasi 'DlssNr' ([ordered]@{ Enabled = 'true'; PresentWithoutUpscaler = 'true' })
            if (-not $KareUretimi) {
                IniYaz $ayarDosyasi 'FrameGen' ([ordered]@{ Enabled = 'true'; FGInput = 'upscaler'; FGOutput = 'xefg' })
            }
        }
        if ($oncekiMotor -ne $secim) { IniYaz $ayarDosyasi 'DlssNr' ([ordered]@{ NrBackend = $secim }) }
        KareAyarla $ayarDosyasi $KareUretimi
    }
    if ($yeniIni) { $geriAl.Peek().Ozet = Sha256 $ini }
    else { $geriAl.Push(@{ Hedef=$ini; Ozet=(Sha256 $ini); Ini=$oncekiIni }) }
}

# Activate the bridge only after the matching host and runtime have been verified.
Kopyala (Join-Path $paket "x86\$kopru") $kopru
# INI değişebilen bir ayar dosyasıdır. Sahipliği ini=yeni ile izlenir.
$iniBizim = $iniBizim -or $yeniIni
$ozetler.Remove("$h\OptiScaler.ini")
if ($yedeklendi) { $yedekler.Add((Split-Path -Leaf $yedek)) }
$icerik = @("# Lemmylevni 2.2.1 kurulumu, son: $tarih", "ini=$(if ($iniBizim) { 'yeni' } else { 'korundu' })") +
          ($yedekler | Sort-Object -Unique | ForEach-Object { "yedek=$_" }) +
          ($kurulanlar | Sort-Object -Unique | ForEach-Object { "dosya=$_" }) +
          ($guncellemeler | Sort-Object -Unique | ForEach-Object { "guncelleme=$_" }) +
          ($ozetler.Keys | Sort-Object | ForEach-Object { "ozet=$($ozetler[$_]) *$_" })
DosyaYaz $kayit { param($yol) [IO.File]::WriteAllLines($yol, $icerik, [Text.UTF8Encoding]::new($false)) }
$geriAl.Clear()

Yaz ''
Yaz ('Kurulum bitti: {0} dosya.' -f ($kurulanlar | Sort-Object -Unique).Count) 'Green'
if ($yedeklendi) { Yaz "Üzerine yazılan dosyaların yedeği: $yedek" }
KareBilgisi
Yaz 'Günlükler: OptiScaler64\OptiScaler.log, dx9-host.log.'
Bitir 0
