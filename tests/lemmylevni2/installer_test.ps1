# Exercise the single Turkish entry point on Windows PowerShell, on the actual full package.
#   powershell -NoProfile -ExecutionPolicy Bypass -File installer_test.ps1 -Package <unzipped Lemmylevni-2.1.20>
# Fresh install, a second run, a foreign proxy that must stop the install, an update over an older layout with the
# user's own files, and KALDIR for both. Exit code 0 only when every check holds.
# -Aday: the 2.1.20 candidate over the published 2.1.19 installer, and the way back.
param([Parameter(Mandatory = $true)][string]$Package, [string]$PreviousZip, [switch]$Aday)
$ErrorActionPreference = 'Stop'
if ($Aday -and -not $PreviousZip) { throw 'The 2.1.20 candidate requires the published 2.1.19 ZIP' }
$failures = 0
function Check([bool]$cond, [string]$what) {
    if ($cond) { Write-Host "  ok   $what" } else { Write-Host "  FAIL $what" -ForegroundColor Red; $script:failures++ }
}
function Hash([string]$p) { (Get-FileHash -Algorithm SHA256 -LiteralPath $p).Hash }
function RunInstaller([string[]]$arguments) {
    & (Join-Path $Package 'KUR.bat') @arguments | Out-Host
    return $LASTEXITCODE
}
function CheckNrCopies([string]$base, [string]$arch) {
    $nr = Join-Path $base 'dlssnr-amd'
    foreach ($shader in $verifiedShaders) {
        Check ((Hash (Join-Path $nr $shader)) -eq (Hash (Join-Path $packageNr $shader))) "$arch verified $shader"
    }
    $total = @(Get-ChildItem -LiteralPath $nr -Recurse -File -Force).Count
    $wanted = 2324   # 2090 published + 2 black-level + 232 reviewed RDNA4 files
    Check ($total -eq $wanted) "$arch NR tree contains $wanted files (found $total)"
    $seen = @{}
    $bad = @()
    foreach ($line in [IO.File]::ReadAllLines($copyList)) {
        $fields = $line -split '\t'
        if ($fields.Count -ne 3 -or $fields[0] -notmatch '^[a-f0-9]{64}$') { throw "Invalid NR copy row: $line" }
        $target = $fields[2]
        $installed = Join-Path $nr $target
        if ($seen.ContainsKey($target) -or
            -not (Test-Path -LiteralPath (Join-Path $packageNr $fields[1]) -PathType Leaf) -or
            (Test-Path -LiteralPath (Join-Path $packageNr $target)) -or
            -not (Test-Path -LiteralPath $installed -PathType Leaf) -or
            (Hash $installed) -ne $fields[0]) { $bad += $target }
        $seen[$target] = $true
    }
    Check ($seen.Count -eq 863 -and $bad.Count -eq 0) "$arch reconstructed NR files: $($seen.Count) distinct targets, $($bad.Count) invalid (expected 863 verified SHA256)"
    if ($bad.Count) { Write-Host "First invalid target: $($bad[0])" }
}
function Ini([string]$path, [string]$section, [string]$key) {
    $in = $false
    foreach ($l in [IO.File]::ReadAllLines($path)) {
        if ($l -match '^\s*\[(.+)\]\s*$') { $in = ($Matches[1] -eq $section); continue }
        if ($in -and $l -match ('^\s*' + [regex]::Escape($key) + '\s*=\s*(.*)$')) { return $Matches[1].Trim() }
    }
    return $null
}

$root = Join-Path ([IO.Path]::GetTempPath()) ('l2kur-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $root | Out-Null
$x86 = Join-Path $Package 'x86\dxgi.dll'   # a 32-bit PE: stands in for a 32-bit game exe

$launchers = @(Get-ChildItem -LiteralPath $Package -File | Where-Object { $_.Extension -in @('.bat', '.cmd', '.ps1', '.exe') })
Check ($launchers.Count -eq 1 -and $launchers[0].Name -eq 'KUR.bat') 'one KUR.bat launcher at package root'
Check (-not (Get-ChildItem -LiteralPath $Package -File -Recurse -Filter 'Setup.*')) 'no duplicate Setup files'
$rc = RunInstaller @('-OyunKlasoru', $root, '-Islem', 'Kaldir', '-Sessiz')
Check ($rc -ne 0) 'unknown directory cannot be uninstalled'
$copyList = Join-Path $Package 'kurulum\nr-copies.txt'
$packageNr = Join-Path $Package 'dlssnr-amd'
$verifiedShaders = @('shaders\renodx\renodx_il.spv', 'shaders\renodx\renodx_il_ga.spv')   # as published
# No shader changes since 2.1.19. Check all eight against the published package on both architectures.
if ($Aday) {
    $verifiedShaders += @(
        'shaders\renodx\renodx_il_sade.spv', 'shaders\renodx\renodx_il_sade_ga.spv',
        'shaders\renodx\renodx_st_apply.spv', 'shaders\renodx\renodx_st_prep.spv',
        'shaders\renodx\renodx_legacy_dark_decode.spv', 'shaders\renodx\renodx_legacy_dark_reduce.spv'
    )
}
$listBytes = [IO.File]::ReadAllBytes($copyList)
$listHash = Hash $copyList
foreach ($fault in @('missing', 'modified')) {
    $probe = Join-Path $root "Game-$fault"
    [void][IO.Directory]::CreateDirectory($probe)
    Copy-Item -LiteralPath $x86 -Destination (Join-Path $probe 'Game.exe')
    try {
        if ($fault -eq 'missing') {
            Remove-Item -LiteralPath $copyList -Force
        } else {
            # Keep valid TSV, line endings and length. Change a single checksum digit.
            $mutated = $listBytes.Clone()
            $offset = if ($mutated[0] -eq 0xef) { 3 } else { 0 }
            $mutated[$offset] = if ($mutated[$offset] -eq 48) { 49 } else { 48 }
            [IO.File]::WriteAllBytes($copyList, $mutated)
        }
        $rc = RunInstaller @('-OyunKlasoru', $probe, '-Exe', 'Game.exe', '-Api', 'dxgi', '-Sessiz')
        Check ($rc -ne 0 -and -not (Get-ChildItem -LiteralPath $probe -File -Filter '*.dll' -Force) -and
            -not (Test-Path -LiteralPath (Join-Path $probe 'OptiScaler64'))) "$fault NR list rejected before installing a proxy or host"
    } finally {
        [IO.File]::WriteAllBytes($copyList, $listBytes)
    }
    Check ((Hash $copyList) -eq $listHash) "NR list restored byte for byte after $fault case"
}
Write-Host 'A. fresh 32-bit install'
$game = Join-Path $root ('Game space ' + [char]0x015F + [char]0x0131 + [char]0x00E7)
New-Item -ItemType Directory -Path $game | Out-Null
Copy-Item $x86 (Join-Path $game 'Game.exe')
$rc = RunInstaller @('-OyunKlasoru', $game, '-Exe', 'Game.exe', '-Api', 'dxgi', '-Motor', 'koru', '-Sessiz')
Check ($rc -eq 0) 'Kur.ps1 exit 0'
$h = Join-Path $game 'OptiScaler64'
CheckNrCopies $h 'x86'
Check ((Hash (Join-Path $game 'dxgi.dll')) -eq (Hash $x86)) 'proxy dxgi.dll beside the game'
Check ((Hash (Join-Path $h 'OptiScaler.dll')) -eq (Hash (Join-Path $Package 'OptiScaler.dll'))) 'OptiScaler64\OptiScaler.dll'
Check ((Hash (Join-Path $h 'MochizukiNrRuntime.dll')) -eq (Hash (Join-Path $Package 'MochizukiNrRuntime.dll'))) 'x86 host gets matching Mochizuki runtime'
Check (@(Get-ChildItem (Join-Path $h 'dlssnr-amd\shaders\frame-reuse') -Filter '*.spv').Count -eq 32) 'x86 host gets all Frame Reuse shaders'
foreach ($m in @('dlssnr.bin', 'dlssnr-small.bin')) {
    Check ((Hash (Join-Path $h "dlssnr-amd\$m")) -eq (Hash (Join-Path $Package "dlssnr-amd\$m"))) "x86 host gets the packaged model $m"
}
Check (Test-Path (Join-Path $h 'OptiScalerDx9Host.exe')) 'OptiScaler64\OptiScalerDx9Host.exe'
foreach ($rt in @(@('OpenFgRuntime.dll', 'openfg'), @('OpenSrRuntime.dll', 'opensr'))) {
    Check ((Hash (Join-Path $h $rt[0])) -eq (Hash (Join-Path $Package $rt[0]))) "x86 host gets $($rt[0])"
    $n = @(Get-ChildItem -LiteralPath (Join-Path $Package $rt[1]) -Recurse -File).Count
    Check ($n -gt 0 -and @(Get-ChildItem -LiteralPath (Join-Path $h $rt[1]) -Recurse -File).Count -eq $n) "x86 host gets all of $($rt[1])\ ($n files)"
}
Check (-not (Test-Path (Join-Path $h 'OptiScaler\Daniel010'))) 'no retired carrier'
$ini = Join-Path $h 'OptiScaler.ini'
Check ((Ini $ini 'DlssNr' 'Enabled') -eq 'true' -and (Ini $ini 'DlssNr' 'PresentWithoutUpscaler') -eq 'true') 'new ini: NR on the final image'
Check ((Ini $ini 'FrameGen' 'Enabled') -eq 'true' -and (Ini $ini 'FrameGen' 'FGOutput') -eq 'xefg') 'new ini: XeFG'
Check ((Ini $ini 'DlssNr' 'NrBackend') -eq 'mochizuki') 'Mochizuki is the default'
Check ((Ini $ini 'DlssNr' 'MochizukiContinuity') -eq 'auto') 'x86 clean profile inherits automatic continuity'
$record = Join-Path $h 'Lemmylevni-kurulum.txt'
$lines = [IO.File]::ReadAllLines($record)
Check ($lines -contains 'ini=yeni' -and -not ($lines -like 'yedek=*') -and $lines -contains 'dosya=dxgi.dll') 'install record'
Check (-not (Get-ChildItem $game -Directory -Filter 'Lemmylevni-yedek-*')) 'no backup on a fresh install'

Write-Host 'A2. repair a damaged model through the same KUR.bat'
$damaged = Join-Path $h 'dlssnr-amd\dlssnr-small.bin'
[IO.File]::WriteAllBytes($damaged, [byte[]](4..48))
$iniHash = Hash $ini
$rc = RunInstaller @('-Islem', 'Onar', '-OyunKlasoru', $game, '-Sessiz')
Check ($rc -eq 0 -and (Hash $damaged) -eq (Hash (Join-Path $Package 'dlssnr-amd\dlssnr-small.bin'))) 'model repaired'
Check ((Hash $ini) -eq $iniHash) 'model repair keeps existing settings'

Write-Host 'B. migrate a retired engine on upgrade'
[IO.File]::WriteAllText($ini, ([IO.File]::ReadAllText($ini) -replace '(?im)^NrBackend\s*=\s*mochizuki', 'NrBackend=daniel010'))
Check ((Ini $ini 'DlssNr' 'NrBackend') -eq 'daniel010') 'legacy setup'
$rc = RunInstaller @('-OyunKlasoru', $game, '-Exe', 'Game.exe', '-Api', 'dxgi', '-Motor', 'koru', '-Sessiz')
Check ($rc -eq 0) 'Kur.ps1 exit 0'
Check ((Ini $ini 'DlssNr' 'NrBackend') -eq 'mochizuki') 'retired engine migrated'
Check ((Ini $ini 'DlssNr' 'PresentWithoutUpscaler') -eq 'true') 'existing ini otherwise kept'
Check (-not (Get-ChildItem $game -Directory -Filter 'Lemmylevni-yedek-*')) 'identical files are not backed up'
Check ([IO.File]::ReadAllLines($record) -contains 'ini=yeni') 'a rerun keeps that the first install made the ini'

Write-Host 'C. a foreign dxgi.dll stops the install'
$game2 = Join-Path $root 'Game2'
New-Item -ItemType Directory -Path $game2 | Out-Null
Copy-Item $x86 (Join-Path $game2 'Game.exe')
[IO.File]::WriteAllBytes((Join-Path $game2 'dxgi.dll'), [byte[]](1..64))
$before = Hash (Join-Path $game2 'dxgi.dll')
$rc = RunInstaller @('-OyunKlasoru', $game2, '-Exe', 'Game.exe', '-Api', 'dxgi', '-Motor', 'koru', '-Sessiz')
Check ($rc -eq 0) 'Kur.ps1 exit 0 (stopped)'
Check ((Hash (Join-Path $game2 'dxgi.dll')) -eq $before) 'foreign dxgi.dll untouched'
Check (-not (Test-Path (Join-Path $game2 'OptiScaler64'))) 'nothing installed'

Write-Host 'D. KALDIR after a fresh install'
$invalidRecord = [IO.File]::ReadAllBytes($record)
[IO.File]::AppendAllText($record, 'dosya=..\Game2\Game.exe' + [Environment]::NewLine)
$rc = RunInstaller @('-Islem', 'Kaldir', '-OyunKlasoru', $game, '-Sessiz')
Check ($rc -ne 0 -and (Test-Path -LiteralPath (Join-Path $game2 'Game.exe')) -and (Test-Path -LiteralPath $ini)) 'invalid record stops before deletions'
[IO.File]::WriteAllBytes($record, $invalidRecord)
$rc = RunInstaller @('-Islem', 'Kaldir', '-OyunKlasoru', $game, '-Sessiz')
Check ($rc -eq 0) 'Kaldir.ps1 exit 0'
Check (-not (Test-Path (Join-Path $game 'dxgi.dll'))) 'proxy removed'
Check (-not (Test-Path $h)) 'OptiScaler64 removed (it held only installed files)'
Check (Test-Path (Join-Path $game 'Game.exe')) 'game untouched'

Write-Host 'G. fresh x64 install with Mochizuki'
$game64 = Join-Path $root 'Game64'
New-Item -ItemType Directory -Path $game64 | Out-Null
Copy-Item (Join-Path $Package 'x86\OptiScalerDx9Host.exe') (Join-Path $game64 'Game.exe')
$otherUninstaller = Join-Path $game64 'Uninstall_OptiScaler_NR.bat'
[IO.File]::WriteAllText($otherUninstaller, 'preexisting file')
$otherHash = Hash $otherUninstaller
$rc = RunInstaller @('-OyunKlasoru', $game64, '-Exe', 'Game.exe', '-Motor', 'mochizuki', '-Sessiz')
Check ($rc -eq 0) 'x64 installer exit 0'
CheckNrCopies $game64 'x64'
Check ((Hash (Join-Path $game64 'MochizukiNrRuntime.dll')) -eq (Hash (Join-Path $Package 'MochizukiNrRuntime.dll'))) 'x64 game gets matching Mochizuki runtime'
Check (@(Get-ChildItem (Join-Path $game64 'dlssnr-amd\shaders\frame-reuse') -Filter '*.spv').Count -eq 32) 'x64 game gets all Frame Reuse shaders'
foreach ($m in @('dlssnr.bin', 'dlssnr-small.bin')) {
    Check ((Hash (Join-Path $game64 "dlssnr-amd\$m")) -eq (Hash (Join-Path $Package "dlssnr-amd\$m"))) "x64 game gets the packaged model $m"
}
Check ((Ini (Join-Path $game64 'OptiScaler.ini') 'DlssNr' 'NrBackend') -eq 'mochizuki') 'Mochizuki selected'
Check ((Ini (Join-Path $game64 'OptiScaler.ini') 'DlssNr' 'MochizukiContinuity') -eq 'auto') 'x64 clean profile inherits automatic continuity'
foreach ($rt in @(@('OpenFgRuntime.dll', 'openfg'), @('OpenSrRuntime.dll', 'opensr'))) {
    Check ((Hash (Join-Path $game64 $rt[0])) -eq (Hash (Join-Path $Package $rt[0]))) "x64 game gets $($rt[0])"
    $n = @(Get-ChildItem -LiteralPath (Join-Path $Package $rt[1]) -Recurse -File).Count
    Check (@(Get-ChildItem -LiteralPath (Join-Path $game64 $rt[1]) -Recurse -File).Count -eq $n) "x64 game gets all of $($rt[1])\"
}

Check (-not (Get-ChildItem -LiteralPath $game64 -Directory -Filter 'backup-amd-presr-*')) 'no empty backup on a fresh x64 install'
Write-Host 'G2. update x64 with an existing nonstandard proxy and custom INI'
$ini64 = Join-Path $game64 'OptiScaler.ini'
[IO.File]::WriteAllLines($ini64, [string[]]@('[DlssNr]', 'NrBackend=off', 'Enabled=false', 'MochizukiContinuity=false', '[XeFG]', 'InterpolationCount=4'))
$customIniHash = Hash $ini64
$rc = RunInstaller @('-OyunKlasoru', $game64, '-Proxy', 'winmm.dll', '-Sessiz')
Check ($rc -eq 0 -and (Test-Path -LiteralPath (Join-Path $game64 'winmm.dll')) -and
    -not (Test-Path -LiteralPath (Join-Path $game64 'dxgi.dll'))) 'x64 replacement proxy'
$firstBackup = @(Get-ChildItem -LiteralPath $game64 -Directory -Filter 'backup-amd-presr-*')
Check ($firstBackup.Count -eq 1) 'only one x64 backup for changing the proxy'
$backupFiles = @(Get-ChildItem -LiteralPath $firstBackup[0].FullName -Recurse -File)
Check ($backupFiles.Count -eq 1 -and $backupFiles[0].Name -eq 'dxgi.dll' -and
    (Hash $backupFiles[0].FullName) -eq (Hash (Join-Path $Package 'OptiScaler.dll'))) 'x64 moved only the original proxy, verified by hash'
$rc = RunInstaller @('-OyunKlasoru', $game64, '-Sessiz')
Check ($rc -eq 0 -and (Hash (Join-Path $game64 'winmm.dll')) -eq (Hash (Join-Path $Package 'OptiScaler.dll')) -and
    -not (Test-Path -LiteralPath (Join-Path $game64 'dxgi.dll'))) 'x64 update preserves previous proxy name'
Check ((Ini $ini64 'DlssNr' 'NrBackend') -eq 'off' -and (Ini $ini64 'XeFG' 'InterpolationCount') -eq '4') 'x64 update keeps disabled NR and FG settings'
Check ((Ini $ini64 'DlssNr' 'MochizukiContinuity') -eq 'false') 'x64 update preserves explicit continuity opt-out'
Check (@(Get-ChildItem -LiteralPath $game64 -Directory -Filter 'backup-amd-presr-*').Count -eq 1) 'same x64 install creates no duplicate backups'
$foreign = Join-Path $game64 'Uninstall.bat'
[IO.File]::WriteAllText($foreign, 'unrelated game uninstaller')
$foreignHash = Hash $foreign
$model64 = Join-Path $game64 'dlssnr-amd\dlssnr.bin'
[IO.File]::WriteAllBytes($model64, [byte[]](3..55))
$modelHash = Hash $model64
$custom = Join-Path $game64 'dlssnr-amd\shaders\frame-reuse\guides.spv'
[IO.File]::WriteAllBytes($custom, [byte[]](22..64))
$customHash = Hash $custom
$userLibrary = Join-Path $game64 'OptiScaler\libxell.dll'
[IO.File]::WriteAllBytes($userLibrary, [byte[]](5..88))
$userLibraryHash = Hash $userLibrary
$rc = RunInstaller @('-Islem', 'Kaldir', '-OyunKlasoru', $game64, '-Sessiz')
Check ($rc -eq 0) 'x64 uninstaller exit 0'
Check ((Hash $ini64) -eq $customIniHash) 'x64 user-edited INI survives updates and removal byte for byte'
Check ((Hash $otherUninstaller) -eq $otherHash) 'preexisting uninstaller untouched across install, update and removal'
Check ((Hash $foreign) -eq $foreignHash) 'generic game uninstaller untouched'
Check (@(Get-ChildItem -LiteralPath $game64 -Directory -Filter 'backup-amd-presr-*').Count -gt 0) 'x64 backups retained'
Check (-not (Test-Path (Join-Path $game64 'MochizukiNrRuntime.dll'))) 'x64 installed runtime removed'
Check (-not (Test-Path (Join-Path $game64 'OpenFgRuntime.dll')) -and -not (Test-Path (Join-Path $game64 'OpenSrRuntime.dll'))) 'x64 OpenFG / OpenSR removed'
Check (@(Get-ChildItem -LiteralPath (Join-Path $game64 'openfg'), (Join-Path $game64 'opensr') -Recurse -File -ErrorAction SilentlyContinue).Count -eq 0) 'x64 openfg\ and opensr\ files removed'
Check ((Hash $userLibrary) -eq $userLibraryHash) 'x64 user replacement dependency survives uninstall'
Check (-not (Test-Path -LiteralPath (Join-Path $game64 'OptiScaler\amd_fidelityfx_denoiser_dx12.dll'))) 'x64 owned denoiser removed'
Check (-not (Test-Path -LiteralPath (Join-Path $game64 'dlssnr-amd\dlssnr-small.bin'))) 'x64 unchanged installed model removed'
Check (@(Get-ChildItem -LiteralPath (Join-Path $game64 'dlssnr-amd') -Recurse -File).Count -eq 2) 'x64 only the changed model and shader remain, including after removal of ACO and INT4 data'
Check ((Hash $model64) -eq $modelHash) 'x64 user model survives uninstall'
Check ((Hash $custom) -eq $customHash) 'x64 user replacement shader survives uninstall'

Write-Host 'E. update over an older layout with the user''s files, then KALDIR'
$game3 = Join-Path $root 'Game3'
$h3 = Join-Path $game3 'OptiScaler64'
New-Item -ItemType Directory -Path $h3 -Force | Out-Null
Copy-Item $x86 (Join-Path $game3 'Game.exe')
[IO.File]::WriteAllBytes((Join-Path $h3 'OptiScaler.dll'), [byte[]](10..90))
$oldOpti = Hash (Join-Path $h3 'OptiScaler.dll')
[IO.File]::WriteAllLines((Join-Path $h3 'OptiScaler.ini'), [string[]]@('[DlssNr]', 'Enabled=true', 'NrBackend=mochizuki', 'PresentWithoutUpscaler=true', 'MochizukiContinuity=false'))
[IO.File]::WriteAllBytes((Join-Path $h3 'MochizukiNrRuntime.dll'), [byte[]](5..50))
$oldMochi = Hash (Join-Path $h3 'MochizukiNrRuntime.dll')
Copy-Item $x86 (Join-Path $game3 'dxgi.dll')
$rc = RunInstaller @('-OyunKlasoru', $game3, '-Exe', 'Game.exe', '-Api', 'dxgi', '-Motor', 'koru', '-Sessiz')
Check ($rc -eq 0) 'Kur.ps1 exit 0'
$backup = @(Get-ChildItem $game3 -Directory -Filter 'Lemmylevni-yedek-*')
Check ($backup.Count -eq 1 -and (Hash (Join-Path $backup[0].FullName 'OptiScaler64\OptiScaler.dll')) -eq $oldOpti) 'old OptiScaler.dll backed up'
Check ((Hash (Join-Path $h3 'OptiScaler.dll')) -eq (Hash (Join-Path $Package 'OptiScaler.dll'))) 'OptiScaler.dll updated'
Check ((Ini (Join-Path $h3 'OptiScaler.ini') 'DlssNr' 'NrBackend') -eq 'mochizuki') 'user ini kept'
Check ((Ini (Join-Path $h3 'OptiScaler.ini') 'DlssNr' 'MochizukiContinuity') -eq 'false') 'x86 update preserves explicit continuity opt-out'
Check ((Hash (Join-Path $h3 'MochizukiNrRuntime.dll')) -eq (Hash (Join-Path $Package 'MochizukiNrRuntime.dll'))) 'Mochizuki runtime updated'
$rc = RunInstaller @('-Islem', 'Kaldir', '-OyunKlasoru', $game3, '-Sessiz')
Check ($rc -eq 0) 'Kaldir.ps1 exit 0'
Check ((Hash (Join-Path $game3 'dxgi.dll')) -eq (Hash $x86)) 'same preexisting x86 proxy left untouched'
Check ((Hash (Join-Path $h3 'OptiScaler.dll')) -eq $oldOpti) 'old OptiScaler.dll restored'
Check ((Ini (Join-Path $h3 'OptiScaler.ini') 'DlssNr' 'NrBackend') -eq 'mochizuki') 'user ini still there'
Check ((Hash (Join-Path $h3 'MochizukiNrRuntime.dll')) -eq $oldMochi) 'old Mochizuki runtime restored'

Write-Host 'F. two installs over a foreign OptiScaler.dll: KALDIR puts back the one from before the first'
$game4 = Join-Path $root 'Game4'
$h4 = Join-Path $game4 'OptiScaler64'
New-Item -ItemType Directory -Path $h4 -Force | Out-Null
Copy-Item $x86 (Join-Path $game4 'Game.exe')
[IO.File]::WriteAllBytes((Join-Path $h4 'OptiScaler.dll'), [byte[]](20..70))
$original = Hash (Join-Path $h4 'OptiScaler.dll')
$rc = RunInstaller @('-OyunKlasoru', $game4, '-Exe', 'Game.exe', '-Api', 'dxgi', '-Motor', 'koru', '-Sessiz')
Check ($rc -eq 0) 'first Kur.ps1 exit 0'
[IO.File]::WriteAllBytes((Join-Path $h4 'OptiScaler.dll'), [byte[]](30..80))
$rc = RunInstaller @('-OyunKlasoru', $game4, '-Exe', 'Game.exe', '-Api', 'dxgi', '-Motor', 'koru', '-Sessiz')
Check ($rc -eq 0) 'second Kur.ps1 exit 0'
Check (@(Get-ChildItem $game4 -Directory -Filter 'Lemmylevni-yedek-*').Count -eq 2) 'two separate backups'
Check (@([IO.File]::ReadAllLines((Join-Path $h4 'Lemmylevni-kurulum.txt')) -like 'yedek=*').Count -eq 2) 'both backups recorded'
$rc = RunInstaller @('-Islem', 'Kaldir', '-OyunKlasoru', $game4, '-Sessiz')
Check ($rc -eq 0) 'Kaldir.ps1 exit 0'
Check ((Hash (Join-Path $h4 'OptiScaler.dll')) -eq $original) 'the OptiScaler.dll from before the first install is back'

Write-Host 'H. the user''s own nvngx_dlssg.dll / nvngx_dlss.dll (stand-ins: x64 PE files with an NVIDIA-like version)'
function FakeNv([string]$out, [string]$ver) {
    # Compiled with csc, not Add-Type: Add-Type loads each assembly, and two with one file name collide.
    $csc = Join-Path ([Runtime.InteropServices.RuntimeEnvironment]::GetRuntimeDirectory()) 'csc.exe'
    $src = [IO.Path]::ChangeExtension($out, '.cs')
    [IO.File]::WriteAllText($src, "[assembly: System.Reflection.AssemblyFileVersion(`"$ver`")] class N {}")
    & $csc /nologo /target:library /platform:x64 "/out:$out" $src | Out-Host
    Remove-Item -LiteralPath $src
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $out)) { throw "csc failed for $out" }
}
$nvDir = Join-Path $root 'nv'
$nvOld = Join-Path $root 'nvold'
New-Item -ItemType Directory -Path $nvDir, $nvOld | Out-Null
# NVIDIA writes a build number in OriginalFilename ("CL 37453033"): build under another name, then rename.
FakeNv (Join-Path $nvDir 'CL37453033.dll') '310.7.0.0'
Rename-Item -LiteralPath (Join-Path $nvDir 'CL37453033.dll') -NewName 'nvngx_dlssg.dll'
FakeNv (Join-Path $nvDir 'nvngx_dlss.dll') '310.5.0.0'
FakeNv (Join-Path $nvOld 'nvngx_dlssg.dll') '3.5.0.0'
$dlssgHash = Hash (Join-Path $nvDir 'nvngx_dlssg.dll')
$dlssHash = Hash (Join-Path $nvDir 'nvngx_dlss.dll')

$game5 = Join-Path $root 'Game5'
$h5 = Join-Path $game5 'OptiScaler64'
New-Item -ItemType Directory -Path $game5 | Out-Null
Copy-Item $x86 (Join-Path $game5 'Game.exe')
$rc = RunInstaller @('-OyunKlasoru', $game5, '-Exe', 'Game.exe', '-Api', 'dxgi', '-Motor', 'koru', '-Sessiz', '-NvngxDlssg', (Join-Path $nvOld 'nvngx_dlssg.dll'))
Check ($rc -ne 0) 'x86: a 3.5.0 nvngx_dlssg.dll is refused'
Check (-not (Test-Path $h5)) 'x86: refused before anything is installed'
$rc = RunInstaller @('-OyunKlasoru', $game5, '-Exe', 'Game.exe', '-Api', 'dxgi', '-Motor', 'koru', '-Sessiz', '-NvngxDlssg', $nvDir, '-NvngxDlss', (Join-Path $nvDir 'nvngx_dlss.dll'))
Check ($rc -eq 0) 'x86: Kur.ps1 with both NVIDIA files exit 0 (dlssg with a foreign OriginalFilename accepted)'
Check ((Test-Path (Join-Path $h5 'nvngx_dlssg.dll')) -and (Hash (Join-Path $h5 'nvngx_dlssg.dll')) -eq $dlssgHash) 'x86: nvngx_dlssg.dll beside the 64-bit OptiScaler (folder path accepted)'
Check ((Test-Path (Join-Path $h5 'opensr\nvngx_dlss.dll')) -and (Hash (Join-Path $h5 'opensr\nvngx_dlss.dll')) -eq $dlssHash) 'x86: nvngx_dlss.dll in opensr\'
Check (-not (Test-Path (Join-Path $h5 'nvngx_dlss.dll'))) 'x86: no nvngx_dlss.dll where OptiScaler''s own DLSS lookup goes'
$lines5 = [IO.File]::ReadAllLines((Join-Path $h5 'Lemmylevni-kurulum.txt'))
Check ($lines5 -contains 'dosya=OptiScaler64\nvngx_dlssg.dll' -and $lines5 -contains 'dosya=OptiScaler64\opensr\nvngx_dlss.dll') 'x86: both recorded for KALDIR'
$rc = RunInstaller @('-Islem', 'Kaldir', '-OyunKlasoru', $game5, '-Sessiz')
Check ($rc -eq 0) 'x86: Kaldir.ps1 exit 0'
Check (-not (Test-Path $h5)) 'x86: KALDIR removes the NVIDIA copies with the rest'
Check ((Hash (Join-Path $nvDir 'nvngx_dlssg.dll')) -eq $dlssgHash) 'the user''s source file is untouched'

$game6 = Join-Path $root 'Game6'
New-Item -ItemType Directory -Path $game6 | Out-Null
Copy-Item (Join-Path $Package 'x86\OptiScalerDx9Host.exe') (Join-Path $game6 'Game.exe')
[IO.File]::WriteAllBytes((Join-Path $game6 'nvngx_dlssg.dll'), [byte[]](40..99))
$existingIni = Join-Path $game6 'OptiScaler.ini'
[IO.File]::WriteAllLines($existingIni, [string[]]@('[DlssNr]', 'NrBackend=mochizuki', '[XeFG]', 'InterpolationCount=3'))
$previousGuide = Join-Path $game6 'dlssnr-amd\shaders\frame-reuse\guides.spv'
[void][IO.Directory]::CreateDirectory((Split-Path -Parent $previousGuide))
Copy-Item -LiteralPath (Join-Path $Package 'dlssnr-amd\shaders\frame-reuse\guides.spv') -Destination $previousGuide
$previousGuideHash = Hash $previousGuide
$priorModel = Join-Path $game6 'dlssnr-amd\dlssnr-small.bin'
Copy-Item -LiteralPath (Join-Path $Package 'dlssnr-amd\dlssnr-small.bin') -Destination $priorModel
$priorModelHash = Hash $priorModel
[IO.File]::WriteAllText((Join-Path $game6 'Mochizuki-install.sha256'), $priorModelHash + ' *dlssnr-amd\dlssnr-small.bin')
$gameDlssg = Hash (Join-Path $game6 'nvngx_dlssg.dll')
$rc = RunInstaller @('-OyunKlasoru', $game6, '-Exe', 'Game.exe', '-Motor', 'mochizuki', '-Sessiz', '-NvngxDlssg', (Join-Path $nvDir 'nvngx_dlssg.dll'), '-NvngxDlss', (Join-Path $nvDir 'nvngx_dlss.dll'))
Check ($rc -eq 0) 'x64: Kur.ps1 with both NVIDIA files exit 0'
Check ((Hash (Join-Path $game6 'nvngx_dlssg.dll')) -eq $gameDlssg) 'x64: the game''s own nvngx_dlssg.dll is not overwritten'
Check ((Hash (Join-Path $game6 'opensr\nvngx_dlss.dll')) -eq $dlssHash) 'x64: nvngx_dlss.dll in opensr\'
$nvList = [IO.File]::ReadAllLines((Join-Path $game6 'Lemmylevni-nvngx.sha256'))
Check ($nvList.Count -eq 1 -and $nvList[0] -like '* *opensr\nvngx_dlss.dll') 'x64: only the copied file is listed'
$rc = RunInstaller @('-Islem', 'Kaldir', '-OyunKlasoru', $game6, '-Sessiz')
Check ($rc -eq 0) 'x64: uninstaller exit 0'
Check ((Hash $priorModel) -eq $priorModelHash) 'legacy manifest without model ownership keeps an existing model'
Check ((Hash $previousGuide) -eq $previousGuideHash) 'identical preexisting shader is not claimed or removed'
Check ((Ini $existingIni 'XeFG' 'InterpolationCount') -eq '3') 'x64: preexisting INI is preserved'
Check (-not (Test-Path (Join-Path $game6 'opensr\nvngx_dlss.dll'))) 'x64: the copied nvngx_dlss.dll removed'
Check (-not (Test-Path (Join-Path $game6 'Lemmylevni-nvngx.sha256'))) 'x64: its list removed'
Check ((Hash (Join-Path $game6 'nvngx_dlssg.dll')) -eq $gameDlssg) 'x64: the game''s own nvngx_dlssg.dll survives uninstall'

Write-Host 'I. Direct3D 9 bridge (World at War route): install and KALDIR'
Check (-not (Test-Path -LiteralPath (Join-Path $Package 'x86\kare-kaydi'))) 'package carries no frame capture build'
$game7 = Join-Path $root 'Game7'
New-Item -ItemType Directory -Path $game7 | Out-Null
Copy-Item $x86 (Join-Path $game7 'Game.exe')
$rc = RunInstaller @('-OyunKlasoru', $game7, '-Exe', 'Game.exe', '-Api', 'd3d9', '-Motor', 'koru', '-Sessiz')
Check ($rc -eq 0) 'd3d9: Kur.ps1 exit 0'
Check ((Hash (Join-Path $game7 'd3d9.dll')) -eq (Hash (Join-Path $Package 'x86\d3d9.dll'))) 'd3d9: the normal bridge'
$ini7 = Join-Path $game7 'OptiScaler64\OptiScaler.ini'
Check ((Ini $ini7 'DlssNr' 'LemmyPassiveSdr') -eq $null -and (Ini $ini7 'DlssNr' 'LemmyGameTest') -eq $null) 'd3d9: no measurement or test keys written'
$rc = RunInstaller @('-Islem', 'Kaldir', '-OyunKlasoru', $game7, '-Sessiz')
Check ($rc -eq 0 -and -not (Test-Path (Join-Path $game7 'd3d9.dll')) -and -not (Test-Path (Join-Path $game7 'OptiScaler64'))) 'd3d9: removed with the rest'

if ($PreviousZip) {
    Write-Host 'J. Upgrade from the SHA-256 verified published full installer'
    if ($Aday -and (Hash $PreviousZip) -ne '1cece6cf5deb8fc5e1234eb1130c853fb0b003cee8d1304c8c76f364191cffda') {
        throw 'Expected the published 2.1.19 installer'
    }
    if ($Aday) {
        Check ([IO.File]::ReadAllLines((Join-Path $Package 'OKU.md'))[0] -eq '# Lemmylevni 2.1.20') '2.1.20 candidate'
    }
    $previous = Join-Path $root 'previous'
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::ExtractToDirectory($PreviousZip, $previous)
    if ($Aday) {
        Check ([IO.File]::ReadAllLines((Join-Path $previous 'OKU.md'))[0] -eq '# Lemmylevni 2.1.19') '2.1.19 published source'
    }
    $oldCoreHash = Hash (Join-Path $previous 'OptiScaler.dll')
    $newCoreHash = Hash (Join-Path $Package 'OptiScaler.dll')
    Check ($oldCoreHash -ne $newCoreHash) 'upgrade uses two distinct builds'
    foreach ($arch in @('x86', 'x64')) {
        $dir = Join-Path $root "Upgrade-$arch"
        [void][IO.Directory]::CreateDirectory($dir)
        $opts = @('-OyunKlasoru', $dir, '-Exe', 'Game.exe', '-Motor', 'mochizuki', '-Sessiz')
        if ($arch -eq 'x86') {
            $opts += @('-Api', 'dxgi')
            $stub = Join-Path $previous 'x86\dxgi.dll'
            $live = Join-Path $dir 'OptiScaler64'
            $core = Join-Path $live 'OptiScaler.dll'
        } else {
            $opts += @('-Proxy', 'dxgi.dll')
            $stub = Join-Path $previous 'x86\OptiScalerDx9Host.exe'
            $live = $dir
            $core = Join-Path $live 'dxgi.dll'
        }
        $gameExe = Join-Path $dir 'Game.exe'
        Copy-Item -LiteralPath $stub -Destination $gameExe
        & (Join-Path $previous 'KUR.bat') @opts | Out-Host
        Check ($LASTEXITCODE -eq 0 -and (Hash $core) -eq $oldCoreHash) "$arch previous release installed"
        foreach ($shader in $verifiedShaders) {
            $prior = Hash (Join-Path $previous "dlssnr-amd\$shader")
            Check ((Hash (Join-Path $live "dlssnr-amd\$shader")) -eq $prior) "$arch previous $shader installed"
            Check ((Hash (Join-Path $packageNr $shader)) -eq $prior) "$arch keeps the published $shader"
        }
        $settings = Join-Path $live 'OptiScaler.ini'
        Check ((Ini $settings 'DlssNr' 'MochizukiContinuity') -eq 'auto') "$arch continuity default"
        if ($Aday) {
            # A real Sade profile. The installer must leave the entire file to the game's settings reader.
            $text = [IO.File]::ReadAllText($settings)
            $profile = "[DlssNr]`r`nMochizukiRenoPassesMode=1`r`nMochizukiRenoFastUseExtrapolation=false`r`nMochizukiRenoFastStrength=2.75"
            [IO.File]::WriteAllText($settings, [regex]::Replace($text, '(?m)^\[DlssNr\](?=\r?$)', $profile))
            Check ((Ini $settings 'DlssNr' 'MochizukiRenoPassesMode') -eq '1') "$arch previous Sade profile"
        }
        $settingsHash = Hash $settings
        $rc = RunInstaller $opts
        Check ($rc -eq 0 -and (Hash $core) -eq $newCoreHash) "$arch upgrade installed new core"
        Check ((Hash $settings) -eq $settingsHash) "$arch upgrade preserved the entire previous INI byte for byte"
        CheckNrCopies $live "$arch upgrade"
        foreach ($item in @('MochizukiNrRuntime.dll', 'dlssnr-amd\dlssnr.bin', 'dlssnr-amd\dlssnr-small.bin')) {
            Check ((Hash (Join-Path $live $item)) -eq (Hash (Join-Path $Package $item))) "$arch upgraded $item"
        }
        if ($Aday) {
            # The way back: the published package over the candidate, then the candidate again for the checks below.
            & (Join-Path $previous 'KUR.bat') @opts | Out-Host
            Check ($LASTEXITCODE -eq 0 -and (Hash $core) -eq $oldCoreHash) "$arch published release is back over the candidate"
            foreach ($item in @('MochizukiNrRuntime.dll') + @($verifiedShaders | ForEach-Object { "dlssnr-amd\$_" })) {
                Check ((Hash (Join-Path $live $item)) -eq (Hash (Join-Path $previous $item))) "$arch published $item is back"
            }
            foreach ($item in @('OpenFgRuntime.dll', 'OpenSrRuntime.dll')) {
                Check ((Hash (Join-Path $live $item)) -eq (Hash (Join-Path $previous $item))) "$arch published $item restored"
            }
            Check ((Hash $settings) -eq $settingsHash) "$arch going back preserved the INI byte for byte"
            $rc = RunInstaller $opts
            Check ($rc -eq 0 -and (Hash $core) -eq $newCoreHash) "$arch candidate installed again"
            Check ((Hash $settings) -eq $settingsHash) "$arch repeated upgrade preserved the INI"
            CheckNrCopies $live "$arch repeated upgrade"
        }
        # All three families of auxiliary assets must be restored through the real entry point.
        $recordPath = if ($arch -eq 'x86') { Join-Path $live 'Lemmylevni-kurulum.txt' } else { Join-Path $live 'Mochizuki-install.sha256' }
        $recordDigest = Hash $recordPath
        $shared = (Get-ChildItem -LiteralPath (Join-Path $live 'dlssnr-amd\aco\r4\records') -File -Recurse -Filter '*.nrp' | Select-Object -First 1).FullName
        $silver = Join-Path $live 'dlssnr-amd\aco\r4-silver\shaders\g_fswin32p.spv'
        $small = Join-Path $live 'dlssnr-amd\aco\r4-small\shaders\block-routes.txt'
        $pins = @{}
        foreach ($item in @($shared,$small,$silver)) { $pins[$item] = Hash $item }
        [IO.File]::WriteAllText($shared,'damaged shared')
        [IO.File]::WriteAllText($small,'damaged small')
        [IO.File]::Delete($silver)
        $damaged = Join-Path $live 'dlssnr-amd\dlssnr-small.bin'
        [IO.File]::WriteAllBytes($damaged, [byte[]](4..48))
        $rc = RunInstaller @('-Islem', 'Onar', '-OyunKlasoru', $dir, '-Sessiz')
        Check ($rc -eq 0 -and (Hash $damaged) -eq (Hash (Join-Path $Package 'dlssnr-amd\dlssnr-small.bin'))) "$arch repair after upgrade"
        foreach ($item in @($shared,$small,$silver)) { Check ((Hash $item) -eq $pins[$item]) "$arch OPTIMIZED restored $item" }
        foreach ($item in @($shared,$small)) {
            $saved = @(Get-ChildItem -LiteralPath (Split-Path -Parent $item) -Filter ((Split-Path -Leaf $item) + '.invalid-*'))
            Check ($saved.Count -eq 1 -and [IO.File]::ReadAllText($saved[0].FullName) -like 'damaged *') "$arch damaged asset retained"
        }
        Check ((Hash $recordPath) -eq $recordDigest) "$arch ownership preserved"
        Check ((Hash $settings) -eq $settingsHash) "$arch repair retained the previous INI byte for byte"
        $rc = RunInstaller @('-Islem', 'Kaldir', '-OyunKlasoru', $dir, '-Sessiz')
        Check ($rc -eq 0 -and -not (Test-Path $core) -and -not (Test-Path (Join-Path $dir 'dxgi.dll'))) "$arch uninstalled after upgrade"
        if ($Aday) {
            Check ((Hash $settings) -eq $settingsHash) "$arch edited 2.1.19 profile survives removal byte for byte"
            $left = @($verifiedShaders | Where-Object { Test-Path -LiteralPath (Join-Path $live "dlssnr-amd\$_") })
            Check ($left.Count -eq 0) "$arch no shader of its own left after removal"
            $left = @('openfg', 'opensr' | ForEach-Object { Get-ChildItem -LiteralPath (Join-Path $live $_) -Recurse -File -ErrorAction SilentlyContinue })
            Check ($left.Count -eq 0) "$arch no OpenFG or OpenSR file left after removal"
        }
        Check ((Hash $gameExe) -eq (Hash $stub)) "$arch game executable retained"
    }
}

Remove-Item -LiteralPath $root -Recurse -Force -ErrorAction SilentlyContinue
if ($failures) { Write-Host "$failures check(s) failed" -ForegroundColor Red; exit 1 }
Write-Host 'installer: all checks passed' -ForegroundColor Green
exit 0
