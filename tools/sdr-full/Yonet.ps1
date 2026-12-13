# One installer for the standard core on both architectures. Windows PowerShell 5.1.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][ValidateSet('Kur','Geri','Kaldir')][string]$Islem,
    [string]$Exe,
    [ValidateSet('ac','kapat','koru')][string]$Olcum,
    [ValidateSet('dxgi','d3d9','opengl32')][string]$Api,
    [switch]$Sessiz
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$utf = [Text.UTF8Encoding]::new($false)
$base = $PSScriptRoot

# @SharedFunctions@

function Open-Game {
    if ($Exe) { return [IO.Path]::GetFullPath($Exe) }
    if ($Sessiz) { throw 'Oyun için -Exe gerekiyor.' }
    Add-Type -AssemblyName System.Windows.Forms
    $dialog = New-Object System.Windows.Forms.OpenFileDialog
    $dialog.Filter = 'Oyunun çalıştırılabilir dosyası (*.exe)|*.exe'
    $dialog.Title = 'Oyunun EXE dosyasını seçin. World at War için CoDWaW.exe'
    try {
        if ($dialog.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) { return $dialog.FileName }
    } finally { $dialog.Dispose() }
}

function Ensure-Parent([string]$file) {
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($file))
}

function Check-Path([string]$path) {
    # Never follow junctions or symlinks below the chosen game folder.
    $parent = $path
    while ($parent -and $parent -ine $game) {
        if ([IO.Directory]::Exists($parent) -or [IO.File]::Exists($parent)) {
            if (([IO.File]::GetAttributes($parent) -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
                throw "Bağlantılı dosya veya klasör atlandı. $parent"
            }
        }
        $parent = [IO.Path]::GetDirectoryName($parent)
    }
    if ($parent -ine $game) { throw 'Oyun klasörü dışına çıkılamaz.' }
}

function Select-Proxy {
    if ($is32) {
        if ($Api) { return "$Api.dll" }
        if ([IO.Path]::GetFileName($gameExe) -ieq 'CoDWaW.exe') { return 'd3d9.dll' }
        $record = Join-Path $game 'OptiScaler64\Lemmylevni-kurulum.txt'
        if ([IO.File]::Exists($record)) {
            foreach ($line in [IO.File]::ReadLines($record)) {
                if ($line -match '^dosya=((?:dxgi|d3d9|opengl32)\.dll)$') { return $Matches[1] }
            }
        }
        $text = [Text.Encoding]::ASCII.GetString([IO.File]::ReadAllBytes($gameExe))
        if ($text -match 'd3d9\.dll' -and $text -notmatch 'd3d11\.dll') { return 'd3d9.dll' }
        if ($text -match 'opengl32\.dll' -and $text -notmatch 'd3d1[01]\.dll|dxgi\.dll') { return 'opengl32.dll' }
    } else {
        $record = Join-Path $game 'amd-presr-install.txt'
        if ([IO.File]::Exists($record)) {
            foreach ($line in [IO.File]::ReadLines($record)) {
                if ($line -match '^proxy=([a-z0-9_]+\.dll)$' -and $Matches[1] -in $proxyNames) { return $Matches[1] }
            }
        }
        foreach ($leaf in $proxyNames) {
            $file = Join-Path $game $leaf
            if ([IO.File]::Exists($file) -and [Diagnostics.FileVersionInfo]::GetVersionInfo($file).ProductName -eq 'OptiScaler') { return $leaf }
        }
    }
    return 'dxgi.dll'
}

function Get-Layout([string]$proxy) {
    if ($proxy -notin $proxyNames) { throw 'Geçersiz köprü kaydı.' }
    $map = @{}
    foreach ($file in $hashes.Keys) {
        if ($file -match '^Licenses\\') { continue }
        if ($file.StartsWith('x86\')) {
            if ($is32 -and $file -ieq "x86\$proxy") { $map[$proxy] = $file }
            if ($is32 -and $file -ieq 'x86\OptiScalerDx9Host.exe') { $map[$prefix+'OptiScalerDx9Host.exe'] = $file }
            continue
        }
        if (-not $is32 -and $file -eq 'OptiScaler.dll') { $map[$proxy] = $file; continue }
        $map[$prefix+$file] = $file
        if ($is32 -and $file -match '^OptiScaler\\([^\\]+\.dll)$') { $map[$prefix+$Matches[1]] = $file }
    }
    if (-not $map.ContainsKey($proxy)) { throw 'Köprü pakette bulunamadı.' }
    return $map
}

function Read-Choice([string]$ini) {
    $old = IniOku $ini 'DlssNr' 'LemmyPassiveSdr'
    if ($Olcum -eq 'ac') { return 'true' }
    if ($Olcum -eq 'kapat') { return 'false' }
    $default = if ($old -eq 'true') { '2' } else { '1' }
    if (-not $Sessiz -and $Olcum -ne 'koru') {
        Write-Host 'Pasif SDR renk ölçümü' -ForegroundColor Cyan
        Write-Host '  [1] Kapalı'
        Write-Host '  [2] Aç. Yalnızca sayıları OptiScaler.log dosyasına yaz.'
        do { $n = Read-Host "Numara (Enter = $default)" } while ($n -notin @('','1','2'))
        if ($n) { $default = $n }
    }
    if ($default -eq '2') { return 'true' }
    return 'false'
}

function Make-Ini([string]$path, [string]$value) {
    $original = Join-Path $game $iniName
    if ([IO.File]::Exists($original)) {
        [IO.File]::Copy($original,$path)
    } else {
        [IO.File]::Copy((Join-Path $base 'OptiScaler.ini'),$path)
        IniYaz $path 'DlssNr' ([ordered]@{ Enabled='true'; PresentWithoutUpscaler='true'; NrBackend='mochizuki' })
        if ($is32) { IniYaz $path 'FrameGen' ([ordered]@{ Enabled='true'; FGInput='upscaler'; FGOutput='xefg' }) }
    }
    IniYaz $path 'DlssNr' ([ordered]@{ LemmyPassiveSdr=$value })
    if ($value -eq 'true') {
        $log = [ordered]@{LogToFile='true'}
        if ((IniOku $path 'Log' 'LogLevel') -notin @('0','1','2','auto')) { $log['LogLevel']='2' }
        IniYaz $path 'Log' $log
    }
}

function Get-TestHistory {
    if ([IO.Directory]::Exists($root)) {
        Get-ChildItem -LiteralPath $root -Directory | Where-Object {
            $_.Name -match '^T-[0-9]{21}-[a-f0-9]{8}$' -and [IO.File]::Exists((Join-Path $_.FullName 'active.tsv'))
        } | Sort-Object Name -Descending
    }
}

function Read-Proxy([string]$dir) {
    Check-Path $dir
    $file = Join-Path $dir 'proxy.txt'
    $p = [IO.File]::ReadAllText($file)
    if ($p -notin $proxyNames) { throw 'Yedekteki köprü kaydı okunamadı.' }
    return $p
}

function Preserve-File([string]$path,[string]$to) {
    Check-Path $to
    Ensure-Parent $to
    if ([IO.File]::Exists($to)) { $to += '.'+[guid]::NewGuid().ToString('N') }
    [IO.File]::Move($path,$to)
}

function Prune-Empty($map) {
    $dirs = @{}
    foreach ($name in $map.Keys) {
        $path = [IO.Path]::GetDirectoryName($name)
        while ($path -and -not $dirs.ContainsKey($path)) {
            $dirs[$path]=$true
            $path=[IO.Path]::GetDirectoryName($path)
        }
    }
    foreach ($d in ($dirs.Keys | Sort-Object Length -Descending)) {
        $path = Join-Path $game $d
        Check-Path $path
        if ([IO.Directory]::Exists($path) -and [IO.Directory]::GetFileSystemEntries($path).Length -eq 0) {
            [IO.Directory]::Delete($path,$false)
        }
    }
}

function Undo-Install([string]$dir) {
    $layout = Get-Layout (Read-Proxy $dir)
    $journal = Join-Path $dir 'active.tsv'
    $records = @{}
    foreach ($line in [IO.File]::ReadLines($journal)) {
        $cols = $line.Split([char]9)
        if ($cols.Length -ne 3 -or -not $layout.ContainsKey($cols[0]) -or $records.ContainsKey($cols[0]) -or
            $cols[1] -notmatch '^(-|[a-f0-9]{64})$' -or $cols[2] -notmatch '^[a-f0-9]{64}$') { throw 'Yedek kaydı bozuk.' }
        $rel = $cols[0]
        $saved = Join-Path $dir "once\$rel"
        $dest = Join-Path $game $rel
        Check-Path $dest
        Check-Path $saved
        if ($cols[1] -ne '-' -and (Sha256 $saved) -ne $cols[1]) { throw "Yedek doğrulanamadı. $rel" }
        $records[$rel] = $cols
    }
    foreach ($rel in $records.Keys) {
        $cols = $records[$rel]
        $dest = Join-Path $game $rel
        if ([IO.File]::Exists($dest)) {
            $current = Sha256 $dest
            if ($current -eq $cols[1]) { continue }
            if ($current -eq $cols[2]) { [IO.File]::Delete($dest) }
            else { Preserve-File $dest (Join-Path $dir "sonra\$rel") }
        }
        if ($cols[1] -ne '-') {
            Ensure-Parent $dest
            [IO.File]::Copy((Join-Path $dir "once\$rel"),$dest)
            if ((Sha256 $dest) -ne $cols[1]) { throw "Geri yükleme doğrulanamadı. $rel" }
        }
    }
    Prune-Empty $records
    [IO.File]::Move($journal,(Join-Path $dir 'restored.tsv'))
}

function Install-Test {
    $previous = @(Get-TestHistory)
    if ($previous.Count) {
        $last = $previous[0].FullName
        if (-not [IO.File]::Exists((Join-Path $last 'ok'))) { throw 'Yarım kalmış kurulum var. Önce GERI-AL.bat çalıştırın.' }
        $proxy = Read-Proxy $last
    } else { $proxy = Select-Proxy }
    $layout = Get-Layout $proxy
    $target = Join-Path $game $proxy
    Check-Path $target
    if ([IO.File]::Exists($target) -and -not $previous.Count) {
        $known = if ($is32) {
            [IO.File]::Exists((Join-Path $game 'OptiScaler64\OptiScalerDx9Host.exe')) -and
            [IO.File]::Exists((Join-Path $game 'OptiScaler64\Lemmylevni-kurulum.txt')) -and
            ([IO.File]::ReadAllLines((Join-Path $game 'OptiScaler64\Lemmylevni-kurulum.txt')) -contains "dosya=$proxy")
        } else { [Diagnostics.FileVersionInfo]::GetVersionInfo($target).ProductName -eq 'OptiScaler' }
        if (-not $known -and (Sha256 $target) -ne $hashes[$layout[$proxy]]) { throw "$proxy başka bir kuruluma ait. Üzerine yazılmadı." }
    }
    Write-Host "Oyun $gameExe ($arch bit, $proxy)"
    $ini = Join-Path $game $iniName
    Check-Path $ini
    $value = Read-Choice $ini
    Write-Host 'Modeller ve kurulum dosyaları doğrulanıyor...'
    foreach ($src in $hashes.Keys) {
        if ((Sha256 (Join-Path $base $src)) -ne $hashes[$src]) { throw "Eksik veya bozuk dosya. $src" }
    }
    $dir = Join-Path $root ('T-'+[datetime]::UtcNow.ToString('yyyyMMddHHmmssfffffff')+'-'+[guid]::NewGuid().ToString('N').Substring(0,8))
    [void][IO.Directory]::CreateDirectory($dir)
    $newIni = Join-Path $dir 'kurulum.ini'
    Make-Ini $newIni $value
    $journal = Join-Path $dir 'active.tsv'
    $rows = [Collections.Generic.List[string]]::new()
    $changes = @{}
    foreach ($rel in $layout.Keys) {
        $src = Join-Path $base $layout[$rel]
        $new = $hashes[$layout[$rel]]
        if ($rel -eq $iniName) { $src = $newIni; $new = Sha256 $src }
        $dest = Join-Path $game $rel
        Check-Path $dest
        if ([IO.Directory]::Exists($dest)) { throw "Hedefte dosya yerine klasör var. $dest" }
        $old = '-'
        if ([IO.File]::Exists($dest)) {
            $old = Sha256 $dest
            if ($old -eq $new -and $rel -ne $iniName) { continue }
            $saved = Join-Path $dir "once\$rel"
            Ensure-Parent $saved
            [IO.File]::Copy($dest,$saved)
            if ((Sha256 $saved) -ne $old) { throw "Yedek alınamadı. $rel" }
        }
        $rows.Add((($rel,$old,$new) -join [char]9))
        $changes[$rel] = $src
    }
    [IO.File]::WriteAllText((Join-Path $dir 'proxy.txt'),$proxy,$utf)
    [IO.File]::WriteAllLines((Join-Path $dir 'plan.tsv'),$rows,$utf)
    [IO.File]::Move((Join-Path $dir 'plan.tsv'),$journal)
    try {
        foreach ($rel in $changes.Keys) {
            $dest = Join-Path $game $rel
            Ensure-Parent $dest
            [IO.File]::Copy($changes[$rel],$dest,$true)
            $want = if ($rel -eq $iniName) { Sha256 $newIni } else { $hashes[$layout[$rel]] }
            if ((Sha256 $dest) -ne $want) { throw "Kopya doğrulanamadı. $rel" }
        }
        [IO.File]::WriteAllText((Join-Path $dir 'ok'),'2.1.2-SDR',$utf)
    } catch {
        $reason = $_.Exception.Message
        Undo-Install $dir
        throw "Kurulum geri alındı. $reason"
    }
    Write-Host "Kurulum tamamlandı. Pasif renk ölçümü = $value" -ForegroundColor Green
    Write-Host ('Günlük '+(Join-Path $game ($prefix+'OptiScaler.log')))
    Write-Host "Geri alma kaydı $dir"
}

# KALDIR also retires a recognized pre-test install. Never run code found in a game directory.
function Remove-Previous {
    $marker = if ($is32) { 'OptiScaler64\Lemmylevni-kurulum.txt' } else { 'amd-presr-install.txt' }
    $record = Join-Path $game $marker
    Check-Path $record
    if (-not [IO.File]::Exists($record)) { return }
    $lines = [IO.File]::ReadAllLines($record)
    $proxy = Select-Proxy
    $layout = Get-Layout $proxy
    $owned = @{}
    $backups = @()
    if ($is32) {
        if ($lines -notcontains "dosya=$proxy" -or $lines -notcontains 'dosya=OptiScaler64\OptiScaler.dll') { return }
        foreach ($line in $lines) {
            if ($line -match '^dosya=(.+)$' -and $layout.ContainsKey($Matches[1])) { $owned[$Matches[1]]=$true }
            if ($line -match '^yedek=(Lemmylevni-yedek-\d{8}-\d{6}-\d{3}(-\d+)?)$') { $backups += $Matches[1] }
        }
        if ($lines -notcontains 'ini=yeni') { $owned.Remove($iniName) }
    } else {
        $core = Join-Path $game $proxy
        Check-Path $core
        if ($lines -notcontains "proxy=$proxy" -or -not [IO.File]::Exists($core) -or
            [Diagnostics.FileVersionInfo]::GetVersionInfo($core).ProductName -ne 'OptiScaler') { return }
        $owned[$proxy]=$true
        foreach ($rel in $layout.Keys) {
            $dest = Join-Path $game $rel
            Check-Path $dest
            if ($rel -eq $iniName -or -not [IO.File]::Exists($dest)) { continue }
            $key = $layout[$rel]
            $actual = Sha256 $dest
            if ($actual -eq $hashes[$key] -or $actual -eq $legacy[$key]) { $owned[$rel]=$true }
        }
        foreach ($k in @('Uninstall_OptiScaler_NR.ps1','Uninstall_OptiScaler_NR.bat','Mochizuki-install.sha256')) {
            $file=Join-Path $game $k
            Check-Path $file
            if ([IO.File]::Exists($file) -and ($k -eq 'Mochizuki-install.sha256' -or (Sha256 $file) -eq $legacy[$k])) { $owned[$k]=$true }
        }
    }
    $stash = Join-Path $root ('Eski-'+[guid]::NewGuid().ToString('N'))
    foreach ($rel in $owned.Keys) {
        $dest = Join-Path $game $rel
        Check-Path $dest
        if ([IO.File]::Exists($dest)) { Preserve-File $dest (Join-Path $stash $rel) }
        foreach ($folder in ($backups | Sort-Object)) {
            $file = Join-Path $game "$folder\$rel"
            Check-Path $file
            if ([IO.File]::Exists($file)) {
                Ensure-Parent $dest
                [IO.File]::Copy($file,$dest)
                break
            }
        }
    }
    Preserve-File $record (Join-Path $stash $marker)
    Prune-Empty $owned
    Write-Host "Önceki kurulumun dosyaları saklandı. $stash"
}

function Read-List([string]$name,[string]$expected) {
    $file = Join-Path $base $name
    if ((Sha256 $file) -ne $expected) { throw "Paket dosya listesi doğrulanamadı. $name" }
    $table = @{}
    foreach ($line in [IO.File]::ReadLines($file)) {
        if ($line -notmatch '^([a-f0-9]{64}) \*([^:\\]+)$') { throw 'Dosya listesi okunamadı.' }
        $key = $Matches[2].Replace('/','\')
        $digest = $Matches[1]
        if ($key.StartsWith('\') -or $key.Split('\') -contains '..' -or $table.ContainsKey($key)) { throw 'Geçersiz dosya adı.' }
        $table[$key]=$digest
    }
    return $table
}

$code = 0
$mutex = $null
$locked = $false
try {
    $hashes = Read-List 'Dosyalar.sha256' '@ManifestDigest@'
    $legacy = Read-List 'Eski.sha256' '@LegacyDigest@'
    $gameExe = Open-Game
    if (-not $gameExe) { exit 0 }
    $game = [IO.Path]::GetDirectoryName($gameExe)
    if ([IO.Path]::GetExtension($gameExe) -ine '.exe' -or
        $gameExe.StartsWith(([IO.Path]::GetDirectoryName($base)+'\'),[StringComparison]::OrdinalIgnoreCase)) {
        throw 'ZIP dosyasını oyun klasörü dışında açın ve oyunun EXE dosyasını seçin.'
    }
    Check-Path $gameExe
    $machine = PeMakine $gameExe
    if ($machine -notin @(0x14c,0x8664)) { throw '32 veya 64 bit Windows oyunu seçin.' }
    $is32 = $machine -eq 0x14c
    if ($is32) {
        $arch = '32'
        $prefix = 'OptiScaler64\'
        $proxyNames = @('d3d9.dll','dxgi.dll','opengl32.dll')
    } else {
        $arch = '64'
        $prefix = ''
        $proxyNames = @('dxgi.dll','winmm.dll','version.dll','winhttp.dll','wininet.dll','dbghelp.dll','d3d12.dll','d3d9.dll','opengl32.dll')
    }
    $iniName = $prefix+'OptiScaler.ini'
    $root = Join-Path $game "Lemmylevni-Test-Yedek\$arch"
    Check-Path $root
    $mutex = [Threading.Mutex]::new($false,'Local\LemmylevniSdrTestInstall')
    try { $locked = $mutex.WaitOne(0) } catch [Threading.AbandonedMutexException] { $locked=$true }
    if (-not $locked) { throw 'Diğer kurulum işlemi bitene kadar bekleyin.' }
    if ([Diagnostics.Process]::GetProcessesByName([IO.Path]::GetFileNameWithoutExtension($gameExe)).Length -or
        ($is32 -and [Diagnostics.Process]::GetProcessesByName('OptiScalerDx9Host').Length)) { throw 'Önce oyunu kapatın.' }
    if ($Islem -eq 'Kur') { Install-Test }
    else {
        $entries = @(Get-TestHistory)
        if ($Islem -eq 'Geri') {
            if (-not $entries.Count) { throw 'Geri alınacak test kurulumu yok.' }
            Undo-Install $entries[0].FullName
            Write-Host 'Son kurulum geri alındı.' -ForegroundColor Green
        } else {
            foreach ($entry in $entries) { Undo-Install $entry.FullName }
            Remove-Previous
            Write-Host 'Kaldırma tamamlandı. Yedekler ve günlükler saklandı.' -ForegroundColor Green
        }
    }
} catch {
    $code = 1
    Write-Host $_.Exception.Message -ForegroundColor Red
    if ($Sessiz) { Write-Host $_.ScriptStackTrace }
} finally {
    if ($locked) { $mutex.ReleaseMutex() }
    if ($mutex) { $mutex.Dispose() }
}
if (-not $Sessiz) { [void](Read-Host 'Kapatmak için Enter') }
exit $code
