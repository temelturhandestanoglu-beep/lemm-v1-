<#
.SYNOPSIS
  Lemmylevni 2.1.3 kurulumu (OpenNR v0.7.2 tabanı).
.DESCRIPTION
  KUR.bat'e çift tıklayın ya da: Kur.ps1 -OyunKlasoru 'D:\Oyunlar\Black Ops II'
  - 32-bit oyun (D3D9, D3D10, D3D11, OpenGL): oyunun yanına 32-bit köprü (x86\dxgi.dll, d3d9.dll ya da
    opengl32.dll) ve OptiScaler64\ klasörüne 64-bit OptiScaler ile köprü hostu kurulur.
  - 64-bit oyun: OpenNR'nin kendi kurulumu (Setup.ps1, İngilizce) açılır.
  Üzerine yazılan her dosya önce oyun klasöründeki Lemmylevni-yedek-<tarih> klasörüne kopyalanır. Kurulan dosyaların
  listesi OptiScaler64\Lemmylevni-kurulum.txt (64-bit kurulumda oyun klasörü) dosyasına yazılır; KALDIR.bat onu
  kullanır. Mevcut OptiScaler.ini korunur; seçtiğiniz NR motoru ve isteğe bağlı renk ölçümü yazılır.
  NeuralHub (danielblnc) dosyalarının hiçbiri pakette yoktur ve hiçbirine dokunulmaz.
#>
[CmdletBinding()]
param(
    [string]$OyunKlasoru = '',
    [string]$Exe = '',
    [ValidateSet('', 'dxgi', 'd3d9', 'opengl32')]
    [string]$Api = '',
    [ValidateSet('', 'daniel010', 'mochizuki', 'koru')]
    [string]$Motor = '',
    [string]$NvngxDlssg = '',
    [string]$NvngxDlss = '',
    [ValidateSet('ac','kapat','koru')][string]$Olcum,
    [switch]$KareKaydi,
    [switch]$Sessiz
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$paket = $PSScriptRoot

function Yaz([string]$m, [string]$renk = 'Gray') { Write-Host $m -ForegroundColor $renk }
function Bitir([int]$kod) {
    if (-not $Sessiz) {
        Write-Host ''
        Read-Host 'Kapatmak için Enter tuşuna basın' | Out-Null
    }
    exit $kod
}
function Hata([string]$m) {
    Write-Host ''
    Write-Host "HATA: $m" -ForegroundColor Red
    Bitir 1
}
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
function KlasorSec {
    try {
        Add-Type -AssemblyName System.Windows.Forms
        $dlg = New-Object System.Windows.Forms.FolderBrowserDialog
        $dlg.Description = 'Oyunun .exe dosyasının bulunduğu klasörü seçin'
        $dlg.ShowNewFolderButton = $false
        if ($dlg.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) { return $dlg.SelectedPath }
    } catch { }
    return $null
}
function IniYaz([string]$ini, [string]$bolum, [System.Collections.IDictionary]$ayarlar) {
    $satirlar = [System.Collections.Generic.List[string]]::new()
    if (Test-Path -LiteralPath $ini -PathType Leaf) { $satirlar.AddRange([IO.File]::ReadAllLines($ini)) }
    $bas = -1
    for ($i = 0; $i -lt $satirlar.Count; ++$i) {
        if ($satirlar[$i] -match ('^\s*\[' + [regex]::Escape($bolum) + '\]\s*$')) { $bas = $i; break }
    }
    if ($bas -lt 0) {
        $satirlar.Add('')
        $satirlar.Add("[$bolum]")
        foreach ($k in $ayarlar.Keys) { $satirlar.Add("$k=$($ayarlar[$k])") }
    } else {
        $son = $bas + 1
        while ($son -lt $satirlar.Count -and $satirlar[$son] -notmatch '^\s*\[') { ++$son }
        foreach ($k in $ayarlar.Keys) {
            $bulundu = $false
            for ($i = $bas + 1; $i -lt $son; ++$i) {
                if ($satirlar[$i] -match ('^\s*' + [regex]::Escape($k) + '\s*=')) {
                    $satirlar[$i] = "$k=$($ayarlar[$k])"; $bulundu = $true; break
                }
            }
            if (-not $bulundu) { $satirlar.Insert($son, "$k=$($ayarlar[$k])"); ++$son }
        }
    }
    [IO.File]::WriteAllLines($ini, $satirlar, [Text.UTF8Encoding]::new($false))
}
function IniOku([string]$ini, [string]$bolum, [string]$anahtar) {
    if (-not (Test-Path -LiteralPath $ini -PathType Leaf)) { return $null }
    $icinde = $false
    foreach ($s in [IO.File]::ReadAllLines($ini)) {
        if ($s -match '^\s*\[(.+)\]\s*$') { $icinde = ($Matches[1] -eq $bolum); continue }
        if ($icinde -and $s -match ('^\s*' + [regex]::Escape($anahtar) + '\s*=\s*(.*)$')) { return $Matches[1].Trim() }
    }
    return $null
}

# NeuralHub v0.10.0-pre.1: OptiScaler'ın Daniel010 motorunun aradığı yerler (dlssnr\daniel010\Paths.h).
$neuralHub010Boyut = 15724544
$neuralHub010Sha = '2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89'
function NeuralHub010Bul([string]$oyun) {
    $adaylar = @((Join-Path $oyun 'DanielMFG\runtime'), (Join-Path $oyun 'OptiScaler64\DanielMFG\runtime'))
    try {
        $k = Get-ItemProperty -LiteralPath 'HKCU:\Software\Danielblnc\NeuralHub' -ErrorAction Stop
        if ($k.PSObject.Properties['RuntimePath'] -and $k.RuntimePath) { $adaylar += [string]$k.RuntimePath }
    } catch { }
    foreach ($d in $adaylar) {
        $h = Join-Path $d 'neuralhub_host.dll'
        if ((Test-Path -LiteralPath $h -PathType Leaf) -and (Get-Item -LiteralPath $h).Length -eq $neuralHub010Boyut -and
            (Sha256 $h) -eq $neuralHub010Sha) { return $h }
    }
    return $null
}

# --- Paket ---
Yaz ''
Yaz 'Lemmylevni 2.1.3 kurulumu (OpenNR v0.7.2 tabanı)' 'Cyan'
$gerekli = @('OptiScaler.dll', 'OptiScaler.ini', 'MochizukiNrRuntime.dll', 'dlssnr-amd\shaders\frame-reuse\guides.spv', 'x86\OptiScalerDx9Host.exe', 'x86\dxgi.dll', 'x86\d3d9.dll',
             'x86\opengl32.dll', 'OptiScaler\Daniel010\amd_fidelityfx_dx12.dll',
             'OptiScaler\Daniel010\amd_fidelityfx_dx12.dll.sha256')
foreach ($g in $gerekli) {
    if (-not (Test-Path -LiteralPath (Join-Path $paket $g) -PathType Leaf)) {
        Hata "Paket eksik: $g. Zip'in tamamını bir klasöre çıkarıp KUR.bat'i oradan çalıştırın."
    }
}

$MochizukiModels = @{
    'dlssnr.bin' = '2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd'
    'dlssnr-small.bin' = '7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33'
}
# --- Oyun klasörü ve exe ---
if ([string]::IsNullOrWhiteSpace($OyunKlasoru)) {
    if ($Sessiz) { Hata 'Sessiz kurulumda -OyunKlasoru gerekir.' }
    Yaz 'Oyunun .exe dosyasının bulunduğu klasörü seçin...' 'Yellow'
    $OyunKlasoru = KlasorSec
    if ([string]::IsNullOrWhiteSpace($OyunKlasoru)) { Yaz 'Klasör seçilmedi; kurulum yapılmadı.'; Bitir 0 }
}
if (-not (Test-Path -LiteralPath $OyunKlasoru -PathType Container)) { Hata "Klasör yok: $OyunKlasoru" }
$oyun = (Resolve-Path -LiteralPath $OyunKlasoru).ProviderPath
if ($oyun.TrimEnd('\') -ieq $paket.TrimEnd('\')) { Hata 'Paket klasörü oyun klasörü olamaz.' }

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

# Check both model hashes before writing anything, also for upgrades without bundled models.
$guncelleme = Test-Path -LiteralPath (Join-Path $paket 'GUNCELLEME.txt') -PathType Leaf
$modelKoku = if ($makine -eq 0x14c) { Join-Path $oyun 'OptiScaler64' } else { $oyun }
foreach ($ad in $MochizukiModels.Keys) {
    $model = Join-Path $paket "dlssnr-amd\$ad"
    if ($guncelleme) {
        if (Test-Path -LiteralPath $model) { Hata 'Güncelleme dosyalarını boş bir klasöre çıkarın.' }
        $model = Join-Path $modelKoku "dlssnr-amd\$ad"
    }
    if (-not (Test-Path -LiteralPath $model -PathType Leaf) -or (Sha256 $model) -ne $MochizukiModels[$ad]) {
        if ($guncelleme) { Hata "Kurulu Mochizuki modeli bulunamadı veya farklı ($ad). Mevcut Lemmylevni kurulumunun olduğu oyun klasörünü seçin." }
        Hata "Mochizuki modeli eksik veya bozuk: $ad. ZIP'in tamamını yeniden çıkarın."
    }
}

$tarih = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
$yedek = Join-Path $oyun "Lemmylevni-yedek-$tarih"
# Aynı anda yapılmış iki kurulumun yedeği birbirinin üzerine yazılmasın.
for ($n = 2; Test-Path -LiteralPath $yedek; $n++) { $yedek = Join-Path $oyun ("Lemmylevni-yedek-$tarih-{0:D2}" -f $n) }
$kurulanlar = [System.Collections.Generic.List[string]]::new()
$yedeklendi = $false

function Kopyala([string]$kaynak, [string]$goreli) {
    $hedef = Join-Path $oyun $goreli
    if (Test-Path -LiteralPath $hedef -PathType Leaf) {
        if ((Sha256 $hedef) -eq (Sha256 $kaynak)) { $kurulanlar.Add($goreli); return }
        $y = Join-Path $yedek $goreli
        [void][IO.Directory]::CreateDirectory((Split-Path -Parent $y))
        Copy-Item -LiteralPath $hedef -Destination $y -Force
        $script:yedeklendi = $true
    }
    [void][IO.Directory]::CreateDirectory((Split-Path -Parent $hedef))
    try { Copy-Item -LiteralPath $kaynak -Destination $hedef -Force }
    catch [IO.IOException] { Hata "$goreli yazılamadı: $($_.Exception.Message). Oyunu tamamen kapatıp tekrar deneyin." }
    $kurulanlar.Add($goreli)
}
function KlasorKopyala([string]$kaynak, [string]$goreliHedef) {
    if (-not (Test-Path -LiteralPath $kaynak -PathType Container)) { return }
    Get-ChildItem -LiteralPath $kaynak -Recurse -File | ForEach-Object {
        $ic = $_.FullName.Substring($kaynak.Length).TrimStart('\', '/')
        Kopyala $_.FullName (Join-Path $goreliHedef $ic)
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
if ($nvRuntimeVar) {
    $nvDlssg = NvngxSor 'nvngx_dlssg.dll' 'OpenFG (kare üretimi)' $NvngxDlssg
    $nvDlss = NvngxSor 'nvngx_dlss.dll' 'OpenSR (ölçekleme)' $NvngxDlss
}

# --- NR motoru ---
$nh = NeuralHub010Bul $oyun
function MotorSec([string]$mevcut) {
    if ($Motor) { return $Motor }
    $durum = if ($nh) { "bulundu: $nh" } else { 'bulunamadı; NeuralHub v0.10.0-pre.1 kurulu ve NR modeli içe aktarılmış olmalı' }
    $koru = if ($mevcut) { "INI'deki seçim kalsın (NrBackend=$mevcut)" } else { 'Paketin varsayılanı kalsın' }
    # Enter: çalışan bir kurulumun seçimi kalır; yeni kurulumda NeuralHub 0.10 bulunduysa Daniel 0.10.
    $n = Sec 'NR motoru:' @("Daniel 0.10 (NeuralHub v0.10.0-pre.1; $durum)", $koru, 'Mochizuki (Frame Reuse)') $(if ($mevcut) { 2 } elseif ($nh) { 1 } else { 3 })
    return @('daniel010', 'koru', 'mochizuki')[$n - 1]
}

function RenkOlcumu([string]$yol, [string]$onceki) {
    # Kör test (LemmyGameTest) yalnız test paketinin kurucusuyla açılır. Ana kurulum onu kapatır; açık kalırsa
    # oyun sırasında ayarlar kendiliğinden değişir.
    if ((IniOku $yol 'DlssNr' 'LemmyGameTest') -eq 'true') {
        IniYaz $yol 'DlssNr' ([ordered]@{ LemmyGameTest = 'false' })
        Yaz 'Test paketinin kör test modu kapatıldı.' 'Yellow'
    }
    $sec = $Olcum
    if (-not $sec) {
        $n = Sec 'Pasif SDR renk ölçümü (ölçeklemesiz 8 bit SDR, görüntü kaydetmez)' @('Kapalı', 'Aç ve OptiScaler.log dosyasına yaz') $(if ($onceki -eq 'true') { 2 } else { 1 })
        $sec = @('kapat', 'ac')[$n - 1]
        if ($Sessiz) { $sec = 'koru' }
    }
    if ($sec -eq 'koru') {
        if ($onceki -notin @('true', 'false')) { return }
        $sec = if ($onceki -eq 'true') { 'ac' } else { 'kapat' }
    }
    $deger = if ($sec -eq 'ac') { 'true' } else { 'false' }
    IniYaz $yol 'DlssNr' ([ordered]@{ LemmyPassiveSdr = $deger })
    if ($sec -eq 'ac') {
        $duzey = IniOku $yol 'Log' 'LogLevel'
        $log = [ordered]@{ LogToFile = 'true' }
        if ($duzey -notin @('0', '1', '2', 'auto')) { $log['LogLevel'] = '2' }
        IniYaz $yol 'Log' $log
        Yaz 'Pasif renk ölçümü açık. Normal oynayın. Ölçümler OptiScaler.log içinde LemmySDR adıyla görünür.' 'Green'
    }
}

if ($makine -eq 0x8664) {
    # --- 64-bit: OpenNR'nin kurulumu ---
    Yaz ''
    Yaz '64-bit oyun: OpenNR''nin kendi kurulumu (Setup.ps1) açılıyor. Soruları İngilizcedir:' 'Cyan'
    Yaz '  - Proxy için dxgi.dll önerilir (Enter).'
    Yaz '  - "Enter number" sorularında numarayı yazıp Enter''a basın.'
    $ini = Join-Path $oyun 'OptiScaler.ini'
    $oncekiOlcum = IniOku $ini 'DlssNr' 'LemmyPassiveSdr'
    $oncekiMotor = IniOku $ini 'DlssNr' 'NrBackend'
    $secim = MotorSec $oncekiMotor
    $setup = Join-Path $paket 'Setup.ps1'
    $args64 = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-STA', '-File', $setup, '-GameDir', $oyun, '-NoPause')
    if ($Sessiz) { $args64 += '-NonInteractive' }
    & powershell.exe @args64
    if ($LASTEXITCODE -ne 0) { Hata "OpenNR kurulumu hata verdi (çıkış kodu $LASTEXITCODE)." }
    if ($secim -in @('daniel010', 'mochizuki')) {
        IniYaz $ini 'DlssNr' ([ordered]@{ NrBackend = $secim; PresentWithoutUpscaler = 'true'; Enabled = 'true' })
    } elseif ($oncekiMotor) {
        IniYaz $ini 'DlssNr' ([ordered]@{ NrBackend = $oncekiMotor })
    }
    RenkOlcumu $ini $oncekiOlcum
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
            if ((Test-Path -LiteralPath $hedef -PathType Leaf) -and -not $nvBizim.ContainsKey($nv[1])) {
                Yaz "Oyunda zaten $($nv[1]) var; ona dokunulmadı, runtime onu kullanır." 'Yellow'
                continue
            }
            [void][IO.Directory]::CreateDirectory((Split-Path -Parent $hedef))
            try { Copy-Item -LiteralPath $nv[0] -Destination $hedef -Force }
            catch [IO.IOException] { Hata "$($nv[1]) yazılamadı: $($_.Exception.Message). Oyunu tamamen kapatıp tekrar deneyin." }
            $nvBizim[$nv[1]] = Sha256 $hedef
            Yaz "$($nv[1]) kopyalandı." 'Green'
        }
        if ($nvBizim.Count) {
            [IO.File]::WriteAllLines($nvListe, [string[]]@($nvBizim.Keys | Sort-Object | ForEach-Object { '{0} *{1}' -f $nvBizim[$_], $_ }), [Text.UTF8Encoding]::new($false))
        }
    }
    $carrier = Join-Path $oyun 'OptiScaler\Daniel010\amd_fidelityfx_dx12.dll'
    if (-not (Test-Path -LiteralPath $carrier -PathType Leaf)) { Yaz 'UYARI: OptiScaler\Daniel010 kopyalanmadı; Daniel 0.10 çalışmaz.' 'Yellow' }
    Yaz ''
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
$proxy = "$secilenApi.dll"
Yaz "Köprü: x86\$proxy -> oyun klasörü, 64-bit taraf: OptiScaler64\" 'Green'

$mevcutProxy = Join-Path $oyun $proxy
if (Test-Path -LiteralPath $mevcutProxy -PathType Leaf) {
    $vi = (Get-Item -LiteralPath $mevcutProxy).VersionInfo
    $bizim = (Sha256 $mevcutProxy) -eq (Sha256 (Join-Path $paket "x86\$proxy")) -or
             [string]$vi.FileDescription -match '(?i)optiscaler|bridge|proxy' -or (Test-Path -LiteralPath (Join-Path $oyun 'OptiScaler64'))
    if (-not $bizim) {
        $n = Sec "Oyun klasöründe başka bir $proxy var (ReShade ya da başka bir mod olabilir). Yedeklenip değiştirilsin mi?" @('Evet', 'Hayır, kurulumu durdur') 2
        if ($n -ne 1) { Yaz 'Kurulum durduruldu; hiçbir dosya değişmedi.'; Bitir 0 }
    }
}

# Kare kaydı sürümü (araştırma; yalnız Direct3D 9): normal köprünün üstüne Pause renk, Scroll Lock renk + derinlik
# kaydı ekleyen ayrı d3d9.dll. Varsayılan normal köprü.
$proxyKaynak = Join-Path $paket "x86\$proxy"
$kayitDll = Join-Path $paket 'x86\kare-kaydi\d3d9.dll'
if ($secilenApi -eq 'd3d9' -and (Test-Path -LiteralPath $kayitDll -PathType Leaf)) {
    $kayit = [bool]$KareKaydi
    if (-not $kayit -and -not $Sessiz) {
        $kayit = (Sec 'Kare kaydı sürümü kurulsun mu? (araştırma: Pause renk, Scroll Lock renk + derinlik kaydı)' @('Hayır, normal köprü', 'Evet, kare kaydı sürümü') 1) -eq 2
    }
    if ($kayit) { $proxyKaynak = $kayitDll; Yaz 'Köprü: kare kaydı sürümü (Pause renk, Scroll Lock renk + derinlik).' 'Green' }
}
Kopyala $proxyKaynak $proxy
$h = 'OptiScaler64'
Kopyala (Join-Path $paket 'x86\OptiScalerDx9Host.exe') "$h\OptiScalerDx9Host.exe"
Kopyala (Join-Path $paket 'OptiScaler.dll') "$h\OptiScaler.dll"
# Bağımlılıklar hem OptiScaler64\OptiScaler\ altına (Daniel010 taşıyıcısı dahil) hem de OptiScaler.dll'in yanına.
KlasorKopyala (Join-Path $paket 'OptiScaler') "$h\OptiScaler"
Get-ChildItem -LiteralPath (Join-Path $paket 'OptiScaler') -Filter '*.dll' -File | ForEach-Object { Kopyala $_.FullName "$h\$($_.Name)" }
$lmxxf = Join-Path $paket 'LmxxfNrRuntime.dll'
if (Test-Path -LiteralPath $lmxxf -PathType Leaf) {
    Kopyala $lmxxf "$h\LmxxfNrRuntime.dll"
    foreach ($d in @('lmxxf-modules', 'lmxxf-modules-gfx1200', 'shaders')) { KlasorKopyala (Join-Path $paket $d) "$h\$d" }
}

Kopyala (Join-Path $paket 'MochizukiNrRuntime.dll') "$h\MochizukiNrRuntime.dll"
KlasorKopyala (Join-Path $paket 'dlssnr-amd') "$h\dlssnr-amd"
# OpenFG ve OpenSR (OpenNeuralRendering, kaynaktan derlendi): 64-bit OptiScaler'ın yanına.
foreach ($rt in @(@('OpenFgRuntime.dll', 'openfg'), @('OpenSrRuntime.dll', 'opensr'))) {
    $rtDll = Join-Path $paket $rt[0]
    if (Test-Path -LiteralPath $rtDll -PathType Leaf) {
        Kopyala $rtDll "$h\$($rt[0])"
        KlasorKopyala (Join-Path $paket $rt[1]) "$h\$($rt[1])"
    }
}
# Kullanıcının verdiği NVIDIA dosyaları: kayda girer, KALDIR siler; üzerine yazılan önceki kopya yedeklenir.
if ($nvDlssg) { Kopyala $nvDlssg "$h\nvngx_dlssg.dll"; Yaz 'nvngx_dlssg.dll kopyalandı (OpenFG).' 'Green' }
if ($nvDlss) { Kopyala $nvDlss "$h\opensr\nvngx_dlss.dll"; Yaz 'nvngx_dlss.dll kopyalandı (OpenSR).' 'Green' }

$ini = Join-Path $oyun "$h\OptiScaler.ini"
$yeniIni = -not (Test-Path -LiteralPath $ini -PathType Leaf)
if ($yeniIni) {
    Kopyala (Join-Path $paket 'OptiScaler.ini') "$h\OptiScaler.ini"
    IniYaz $ini 'DlssNr' ([ordered]@{ Enabled = 'true'; PresentWithoutUpscaler = 'true' })
    IniYaz $ini 'FrameGen' ([ordered]@{ Enabled = 'true'; FGInput = 'upscaler'; FGOutput = 'xefg' })
    Yaz 'Yeni OptiScaler.ini: NR ölçeklemesiz yolda açık, kare üretimi XeFG.' 'Green'
} else {
    Yaz 'Mevcut OptiScaler64\OptiScaler.ini korundu.' 'Green'
}
RenkOlcumu $ini (IniOku $ini 'DlssNr' 'LemmyPassiveSdr')
$secim = MotorSec $(if (-not $yeniIni) { IniOku $ini 'DlssNr' 'NrBackend' })
if ($secim -in @('daniel010', 'mochizuki')) {
    IniYaz $ini 'DlssNr' ([ordered]@{ NrBackend = $secim })
    Yaz "NrBackend=$secim yazıldı." 'Green'
}

# Kayıt, önceki kurulumların kaydıyla birleşir: KALDIR ilk kurulumun yedeğini ve INI'yi kimin oluşturduğunu bilmeli.
$kayit = Join-Path $oyun "$h\Lemmylevni-kurulum.txt"
$yedekler = [System.Collections.Generic.List[string]]::new()
$iniBizim = $yeniIni
if (Test-Path -LiteralPath $kayit -PathType Leaf) {
    foreach ($s in [IO.File]::ReadAllLines($kayit)) {
        if ($s -like 'yedek=?*') { $yedekler.Add($s.Substring(6)) }
        elseif ($s -eq 'ini=yeni') { $iniBizim = $true }
        elseif ($s -like 'dosya=?*') { $kurulanlar.Add($s.Substring(6)) }
    }
}
if ($yedeklendi) { $yedekler.Add((Split-Path -Leaf $yedek)) }
$icerik = @("# Lemmylevni 2.1.3 kurulumu, son: $tarih", "ini=$(if ($iniBizim) { 'yeni' } else { 'korundu' })") +
          ($yedekler | Sort-Object -Unique | ForEach-Object { "yedek=$_" }) +
          ($kurulanlar | Sort-Object -Unique | ForEach-Object { "dosya=$_" })
[IO.File]::WriteAllLines($kayit, $icerik, [Text.UTF8Encoding]::new($false))

Yaz ''
Yaz ('Kurulum bitti: {0} dosya.' -f ($kurulanlar | Sort-Object -Unique).Count) 'Green'
if ($yedeklendi) { Yaz "Üzerine yazılan dosyaların yedeği: $yedek" }
if ($secim -eq 'daniel010' -and -not $nh) {
    Yaz 'UYARI: NeuralHub v0.10.0-pre.1 bulunamadı. NeuralHub''ı kurup bir NR modeli içe aktarın ya da OptiScaler.ini''de [DanielMFG] RuntimePath ve DataPath yazın.' 'Yellow'
}
Yaz 'Oyunda menü: Insert. Günlükler: OptiScaler64\OptiScaler.log, dx9-host.log.'
Bitir 0
