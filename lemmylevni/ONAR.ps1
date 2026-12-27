param([string]$GamePath)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Recovery.ps1')
trap {
    Undo-LmChanges
    Close-LmRecovery
    Write-Host "Onarim durdu: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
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
Open-LmRecovery $GamePath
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

# Match the canonical (path-sorted, LF-separated, no trailing LF) tools/rdna4_219.tsv.
# Existing installations may contain user-owned identical files. Never take ownership.
function Check-RepairPath([string]$path) {
    $p = [IO.Path]::GetFullPath($path)
    while ($p) {
        try {
            if ([IO.File]::GetAttributes($p) -band [IO.FileAttributes]::ReparsePoint) {
                throw "Baglantili yol: $p"
            }
        } catch [IO.FileNotFoundException] {
        } catch [IO.DirectoryNotFoundException] {
        }
        $p = [IO.Path]::GetDirectoryName($p)
    }
}
function Copy-RepairFile([string]$Source, [string]$Dest, [string]$Pin, [string]$Old = '-') {
    Check-RepairPath $Source
    Check-RepairPath $Dest
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Dest))
    $temp = New-LmStage
    [IO.File]::Copy($Source,$temp,$false)
    Set-LmTarget $Dest -Expected $Pin -Previous $Old
}
function Repair-Optimized {
    $index = Join-Path $paket 'SHA256SUMS.txt'
    Check-RepairPath $index
    $files = @{}
    foreach ($row in [IO.File]::ReadAllLines($index)) {
        if ($row -cmatch '^([a-fA-F0-9]{64}) \*(dlssnr-amd/aco/r4(?:-small|-silver)?/[a-zA-Z0-9_.\/-]+)$') {
            $files.Add($Matches[2],$Matches[1].ToLowerInvariant())
        }
    }
    [string[]]$keys = @($files.Keys)
    [Array]::Sort($keys, [StringComparer]::Ordinal)
    $canonical = ($keys | ForEach-Object { $files[$_] + [char]9 + $_ }) -join [char]10
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        $pin = [BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($canonical))).Replace('-','')
    } finally { $sha.Dispose() }
    if ($keys.Count -ne 232 -or $pin -ne '3abfe6fb1593f3fe8bad829390d36aefaf06a7502aed939430ec71e489e78f86') {
        throw 'Pakette OPTIMIZED listesi eksik veya uyumsuz. Ayni surumun tam paketini kullanin.'
    }
    $runtime = Join-Path $target 'MochizukiNrRuntime.dll'
    $core = Join-Path $paket 'MochizukiNrRuntime.dll'
    Check-RepairPath $runtime
    Check-RepairPath $core
    if (!(Test-Path -LiteralPath $core -PathType Leaf) -or
        (Get-FileHash -LiteralPath $runtime).Hash -ne (Get-FileHash -LiteralPath $core).Hash) {
        throw 'Mochizuki surumu uyusmuyor. Once bu paketi oyun uzerine kurun.'
    }
    $record = if ($x86) { Join-Path $target 'Lemmylevni-kurulum.txt' } else { Join-Path $target 'Mochizuki-install.sha256' }
    Check-RepairPath $record
    $rows = [IO.File]::ReadAllLines($record)
    if (($x86 -and $rows[0] -notlike '# Lemmylevni 2.1.21 kurulumu,*') -or
        (!$x86 -and $rows -notcontains '# Lemmylevni-owned-v1')) { throw 'Uyumsuz kurulum kaydi.' }
    $owned = @{}
    $installed = @{}
    $pattern = if ($x86) { '^ozet=([a-f0-9]{64}) \*OptiScaler64/(dlssnr-amd/aco/r4.+)$' }
               else { '^([a-f0-9]{64}) \*(dlssnr-amd/aco/r4.+)$' }
    foreach ($row in $rows) {
        $rel = $row.Replace('\','/')
        if ($rel -match $pattern) { $owned.Add($Matches[2], $Matches[1]) }
        elseif ($rel -match '^dosya=OptiScaler64/(dlssnr-amd/aco/r4.+)$') { $installed[$Matches[1]] = $true }
    }
    $plan = [Collections.Generic.List[object]]::new()
    foreach ($name in $keys) {
        $dest = Join-Path $target $name
        $source = Join-Path $paket $name
        Check-RepairPath $dest
        $old = $null
        if (Test-Path -LiteralPath $dest -PathType Leaf) {
            $old = (Get-FileHash -LiteralPath $dest -ErrorAction Stop).Hash
            if ($old -eq $files[$name]) { continue }
        }
        if ($owned[$name] -ne $files[$name] -or ($x86 -and !$installed[$name])) {
            throw "Dosya kurulum kaydina ait degil veya surumu farkli: $name"
        }
        Check-RepairPath $source
        if (!(Test-Path -LiteralPath $source -PathType Leaf) -or
            (Get-FileHash -LiteralPath $source).Hash -ne $files[$name]) { throw "Pakette kaynak bozuk: $name" }
        $plan.Add(@{Dest=$dest; Source=$source; Pin=$files[$name]; Old=$old})
    }
    foreach ($item in $plan) {
        $dest = $item.Dest
        if ($item.Old) {
            $saved = "$dest.invalid-" + [guid]::NewGuid().ToString('N')
            Copy-RepairFile $dest $saved $item.Old
            Write-Host "Bozuk dosya saklandi: $saved"
        }
        $old = if ($item.Old) { $item.Old } else { '-' }
        Copy-RepairFile $item.Source $dest $item.Pin $old
    }
    Write-Host "OPTIMIZED: 232 dosya dogrulandi, $($plan.Count) dosya onarildi."
}
if ((Split-Path -Leaf $PSScriptRoot) -eq 'kurulum' -or (Test-Path -LiteralPath (Join-Path $nr 'aco/r4')) -or
    (Test-Path -LiteralPath (Join-Path $paket 'SHA256SUMS.txt'))) {
    Repair-Optimized
} else { Write-Warning 'Tam paket disinda OPTIMIZED ek dosyalari dogrulanamadi.' }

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
    $old = '-'
    if ([IO.File]::Exists($dest)) {
        # Identical files present before installation may belong to another mod.
        # Only replace an existing model if this installation recorded its digest.
        $record = if ($x86) { Join-Path $target 'Lemmylevni-kurulum.txt' } else { Join-Path $target 'Mochizuki-install.sha256' }
        Check-RepairPath $record
        $rows = [IO.File]::ReadAllLines($record).Replace('\','/')
        $pin = $models[$name]
        $owned = if ($x86) {
            ($rows -contains "dosya=OptiScaler64/dlssnr-amd/$name") -and
            ($rows -contains "ozet=$pin *OptiScaler64/dlssnr-amd/$name")
        } else {
            ($rows -contains '# Lemmylevni-owned-v1') -and ($rows -contains "$pin *dlssnr-amd/$name")
        }
        if (!$owned) { throw "Kayitsiz model korundu: $name" }
        $old = Get-LmHash $dest
        $saved = Join-Path $GamePath ("Lemmylevni-$name.invalid-" + [guid]::NewGuid().ToString('N'))
        Copy-RepairFile $dest $saved $old
        Write-Host "Eski model saklandi: $saved"
    }
    Copy-RepairFile $source $dest $models[$name] $old
    Write-Host "Kuruldu ve dogrulandi: $name"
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
        Copy-RepairFile $cached $saved $digest
        Set-LmTarget $cached -Remove -Expected $digest
        Write-Host "Bozuk onbellek saklandi: $saved. Model secildiginde yeniden olusturulacak."
    }
}
Complete-LmChanges
Close-LmRecovery
Write-Host 'Mochizuki modelleri hazir.'
