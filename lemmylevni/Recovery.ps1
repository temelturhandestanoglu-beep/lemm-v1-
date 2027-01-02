# One write-ahead log per user and canonical game path, never read instructions
# from the game directory. All renames (including backups) stay on one volume.
# An independent worker lock survives loss of the menu's process and mutex.
$script:lmTx = $null
function Get-LmHash([string]$Path, [switch]$Persist) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        $fs = if ($Persist) { [IO.File]::Open($Path,'Open','ReadWrite','None') } else { [IO.File]::OpenRead($Path) }
        try {
            if ($Persist) { $fs.Flush($true) }
            return [BitConverter]::ToString($sha.ComputeHash($fs)).Replace('-','')
        }
        finally { $fs.Dispose() }
    } finally { $sha.Dispose() }
}
# Both packaged installers use the same source list. Do not sweep a reused
# extraction folder into a game. The source-only workers have no distribution.
function Get-LmPackageIndex([string]$Root) {
    $index = Join-Path $Root 'SHA256SUMS.txt'
    if (![IO.File]::Exists($index)) {
        if ((Split-Path -Leaf $PSScriptRoot) -ne 'kurulum') { return $null }
        throw 'SHA256SUMS.txt eksik. ZIP dosyasını boş bir klasöre yeniden çıkarın.'
    }
    $listed = @{}
    $lineNumber = 0
    foreach ($line in [IO.File]::ReadAllLines($index)) {
        ++$lineNumber
        # The manifest uses ASCII. Never fold I/i using the user's regional settings.
        if ($line -cnotmatch '^([a-fA-F0-9]{64}) \*([A-Za-z0-9_./-]+)$') {
            throw "SHA256SUMS.txt satırı geçersiz. Satır numarası: $lineNumber"
        }
        $hash = $Matches[1]
        $name = $Matches[2]
        if ($name -match '(^|/)(\.*|[^/]*\.)(/|$)' -or $listed.ContainsKey($name)) {
            throw "Geçersiz veya yinelenen paket yolu: $name"
        }
        $listed.Add($name,$hash)
        if ($name -notmatch '^(?:OptiScaler|dlssnr-amd|openfg|opensr|x86)/|^[^/]+\.dll$') { continue }
        $path = Join-Path $Root $name
        Assert-LmPath $path $Root
        if (![IO.File]::Exists($path) -or (Get-LmHash $path) -ne $hash) {
            throw "Paket dosyası eksik veya bozuk: $name"
        }
    }
    # Exact path set of the full 2.1.23 ZIP, excluding SHA256SUMS.txt itself.
    # Stable across rebuilds. A truncated map must not silently skip a shader.
    [string[]]$names = @($listed.Keys)
    [Array]::Sort($names,[StringComparer]::Ordinal)
    $layout = 'd68d7971059346bb1c280c311a6a7ef7092786e9b884007a9cc89ff1a586bfba'
    if ((Get-LmDigest ($names -join [char]10)) -ne $layout) { throw 'Paket dosya listesi 2.1.23 ile eşleşmiyor.' }
    return $listed
}

function Get-LmDigest([string]$Text) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try { return [BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($Text))).Replace('-','') }
    finally { $sha.Dispose() }
}
# A reused extraction directory and even a replacement SHA256SUMS.txt must
# never be able to nominate files for deletion. The package layout includes
# this map, while source workers without a package have no retirement plan.
function Get-LmRetired([string]$Root, $Index) {
    $key = 'kurulum/nr-retired.txt'
    $pins = [Collections.Hashtable]::new([StringComparer]::OrdinalIgnoreCase)
    if ($null -eq $Index -or !$Index.ContainsKey($key)) { return $pins }
    $pin = '17542cf4f3a1f06f5bc9dbea83f7a20171ec734e0776ad83078f91d5ddd8b5eb'
    $path = Join-Path $Root $key
    Assert-LmPath $path $Root
    $bytes = [IO.File]::ReadAllBytes($path)
    $sha = [Security.Cryptography.SHA256]::Create()
    try { $actual = [BitConverter]::ToString($sha.ComputeHash($bytes)).Replace('-','') }
    finally { $sha.Dispose() }
    if ($actual -ne $pin -or $Index[$key] -ne $pin) { throw 'Eski paket dosya listesi doğrulanamadı.' }
    foreach ($line in [Text.Encoding]::ASCII.GetString($bytes).TrimEnd([char]10).Split([char]10)) {
        if ($line -cnotmatch '^([a-f0-9]{64}) \*(dlssnr-amd/[A-Za-z0-9_./-]+)$') {
            throw 'Eski paket dosya özeti geçersiz.'
        }
        $name = $Matches[2]
        $digest = $Matches[1]
        if ($name -match '(^|/)(\.*|[^/]*\.)(/|$)' -or $Index.ContainsKey($name) -or $pins.ContainsKey($name)) {
            throw "Geçersiz veya çakışan eski paket yolu: $name"
        }
        $pins.Add($name, @{ Name=$name; Hash=$digest })
    }
    return $pins
}

# Only a previous ownership receipt can authorize retirement. Match the
# entire receipt before the first move. Never build a target from its text.
function Remove-LmRetired($Pins, [string[]]$Receipt, [switch]$X86) {
    if (!$Pins.Count -or !$Receipt) { return }
    if ($X86) {
        if ($Receipt[0] -cnotmatch '^# Lemmylevni 2\.1\.(19|20|21) kurulumu, son: [0-9]{8}-[0-9]{6}-[0-9]{3}$') { return }
        $prefix = 'OptiScaler64/'
        $pattern = '^(?:dosya=|ozet=([a-fA-F0-9]{64}) \*)OptiScaler64/(.+)$'
    } else {
        if ($Receipt[0] -cne '# Lemmylevni-owned-v1') { return }
        $prefix = ''
        $pattern = '^([a-fA-F0-9]{64}) \*(.+)$'
    }
    $parser = [regex]::new($pattern, 'IgnoreCase, CultureInvariant')
    $seen = [Collections.Hashtable]::new([StringComparer]::OrdinalIgnoreCase)
    for ($i = 1; $i -lt $Receipt.Length; ++$i) {
        $row = $Receipt[$i].Replace('\','/')
        if ($row -like '# Lemmylevni*') { return }
        $match = $parser.Match($row)
        if (!$match.Success) { continue }
        $key = $match.Groups[2].Value
        $hash = $match.Groups[1].Value
        if (!$Pins.ContainsKey($key)) { continue }
        $pin = $Pins[$key]
        if (!$seen.ContainsKey($key)) { $seen.Add($key, @{ Files=0; Digests=0; Valid=$true }) }
        $item = $seen[$key]
        # A duplicate or a case variant is ambiguous even on a case-sensitive volume.
        if ($row -cnotmatch $pattern -or ![string]::Equals($key, $pin.Name, [StringComparison]::Ordinal)) {
            $item.Valid = $false
        }
        if ($hash) {
            ++$item.Digests
            if ($hash -ne $pin.Hash) { $item.Valid = $false }
        } else { ++$item.Files }
    }
    foreach ($key in $seen.Keys) {
        $item = $seen[$key]
        if (!$item.Valid -or $item.Digests -ne 1 -or ($X86 -and $item.Files -ne 1)) { continue }
        $pin = $Pins[$key]
        $target = Get-LmTarget (($prefix + $pin.Name).Replace('/',[IO.Path]::DirectorySeparatorChar))
        if ([IO.File]::Exists($target) -and (Get-LmHash $target) -eq $pin.Hash) {
            Set-LmTarget $target -Remove -Expected $pin.Hash
        }
    }
}

function Assert-LmPath([string]$Path, [string]$Base) {
    $full = [IO.Path]::GetFullPath($Path)
    if (!$full.StartsWith($Base + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Geçersiz kurtarma hedefi: $Path"
    }
    $item = $full
    while ($item) {
        try {
            if ([IO.File]::GetAttributes($item) -band [IO.FileAttributes]::ReparsePoint) {
                throw "Bağlantılı kurtarma hedefi: $item"
            }
        } catch [IO.FileNotFoundException] {
        } catch [IO.DirectoryNotFoundException] {}
        if ($item.TrimEnd('\','/') -ieq $Base) { return }
        $item = [IO.Path]::GetDirectoryName($item)
    }
    throw "Geçersiz kurtarma yolu: $Path"
}
function Get-LmTarget([string]$Relative) {
    if ($Relative -match '[:|*\x00-\x1f?]|(^|[\\/])([. ]*|[^\\/]*[ .])([\\/]|$)' -or
        $Relative -notmatch '^((dxgi|d3d9|opengl32|winmm|d3d12|winhttp|wininet|dbghelp|MochizukiNrRuntime|OpenFgRuntime|OpenSrRuntime|nvngx_dlssg)\.dll|Lemmylevni-dlssnr(-small)?\.bin\.invalid-[a-f0-9]{32}|OptiScaler\.ini|amd-presr-install\.txt|(Mochizuki-install|Lemmylevni-nvngx)\.sha256|(OptiScaler64|dlssnr-amd|openfg|opensr|OptiScaler)[\\/].+)$') {
        throw "Geçersiz kurtarma kaydı: $Relative"
    }
    $target = [IO.Path]::Combine($lmTx.Root, $Relative)
    Assert-LmPath $target $lmTx.Root
    if ([IO.Directory]::Exists($target)) { throw "Dosya yerine klasör: $target" }
    return $target
}
function Add-LmRecord([string]$Data) {
    $digest = Get-LmDigest ($lmTx.Chain + $Data)
    $bytes = [Text.Encoding]::UTF8.GetBytes($digest + '|' + $Data + [char]10)
    $offset = $lmTx.Stream.Position
    try {
        $lmTx.Stream.Write($bytes,0,$bytes.Length)
        $lmTx.Stream.Flush($true)
    } catch {
        # The target hasn't been touched yet. Keep the existing prefix usable
        # on a short write (for instance if the system drive filled up).
        $lmTx.Stream.SetLength($offset)
        throw
    }
    $lmTx.Chain = $digest
}
function Start-LmChanges {
    if ($lmTx.Stream) { return }
    $lmTx.Stream = [IO.File]::Open($lmTx.Log,'CreateNew','Write','None')
    $lmTx.Id = [guid]::NewGuid().ToString('N')
    $lmTx.Temp = [IO.Path]::Combine($lmTx.Stage,"$($lmTx.Id).tmp")
    Add-LmRecord ('v1|' + $lmTx.Key + '|' + $lmTx.Id)
    [void][IO.Directory]::CreateDirectory($lmTx.Stage)
    Assert-LmPath $lmTx.Stage $lmTx.Root
}
function New-LmStage {
    Start-LmChanges
    Assert-LmPath $lmTx.Temp $lmTx.Root
    if ([IO.File]::Exists($lmTx.Temp)) { throw 'Geçici kurulum dosyası kullanımda.' }
    return $lmTx.Temp
}
# One mutation per durable intent. No delete/recreate window for replacements.
function Set-LmTarget([string]$Path, [switch]$Remove, [string]$Expected = '', [string]$Previous = '') {
    $full = [IO.Path]::GetFullPath($Path)
    $relative = $full.Substring($lmTx.Root.Length + 1)
    if ((Get-LmTarget $relative) -cne $full) { throw "Geçersiz hedef: $Path" }
    $before = if ([IO.File]::Exists($full)) { Get-LmHash $full } else { '-' }
    if ($Previous -and $before -ne $Previous) { throw "Dosya değişti: $Path" }
    if ($lmTx.Last.ContainsKey($full) -and $lmTx.Last[$full] -ne $before) { throw "Dosya değişti: $Path" }
    $after = '-'
    if ($Remove) {
        if ($before -eq '-') { throw "Dosya artık yok: $Path" }
        if ($Expected -and $before -ne $Expected) { throw "Dosya değişti: $Path" }
        Start-LmChanges
    } else {
        Assert-LmPath $lmTx.Temp $lmTx.Root
        $after = Get-LmHash $lmTx.Temp -Persist
        if ($Expected -and $after -ne $Expected) { throw "Dosya doğrulanamadı: $Path" }
        if ($before -eq $after) { [IO.File]::Delete($lmTx.Temp); return }
    }
    $slot = [IO.Path]::Combine($lmTx.Stage, "$($lmTx.Id).$($lmTx.Index).old")
    Assert-LmPath $slot $lmTx.Root
    if ([IO.File]::Exists($slot)) { throw "Geçici yedek zaten var: $slot" }
    Add-LmRecord "$before|$after|$relative"
    if ($before -ne '-') { $lmTx.Slots[$slot] = $before }
    ++$lmTx.Index
    $lmTx.Last[$full] = $after
    if ($Remove) { [IO.File]::Move($full,$slot) }
    elseif ($before -eq '-') { [IO.File]::Move($lmTx.Temp,$full) }
    else { [IO.File]::Replace($lmTx.Temp,$full,$slot) }
}
function Read-LmHeader([string]$Line) {
    $parts = $Line.Split('|')
    if ($parts.Length -ne 4 -or $parts[1] -cne 'v1' -or $parts[2] -cne $lmTx.Key -or
        $parts[3] -cnotmatch '^[a-f0-9]{32}$' -or $parts[0] -cne (Get-LmDigest $Line.Substring(65))) {
        throw 'Kurtarma kaydı geçersiz veya başka oyuna ait.'
    }
    $lmTx.Id = $parts[3]
}
function Get-LmStageEntries {
    Assert-LmPath $lmTx.Stage $lmTx.Root
    if (![IO.Directory]::Exists($lmTx.Stage)) { return }
    foreach ($entry in [IO.Directory]::GetFileSystemEntries($lmTx.Stage)) {
        $leaf = [IO.Path]::GetFileName($entry)
        if ($leaf -cne "$($lmTx.Id).tmp" -and !$lmTx.Slots.ContainsKey($entry)) {
            throw "Bilinmeyen dosya: $entry"
        }
        Assert-LmPath $entry $lmTx.Root
        if (![IO.File]::Exists($entry)) { throw "Beklenmeyen klasör: $entry" }
        if ($lmTx.Slots.ContainsKey($entry) -and (Get-LmHash $entry) -ne $lmTx.Slots[$entry]) {
            throw "Geçici yedek değişti: $entry"
        }
        $entry
    }
}
function Clear-LmStage {
    # Never recursively delete a folder supplied by the game. Unknown files
    # are left in place and prevent the transaction marker from disappearing.
    $approved = @(Get-LmStageEntries)
    if ([IO.Directory]::Exists($lmTx.Stage)) {
        foreach ($entry in $approved) {
            Assert-LmPath $entry $lmTx.Root
            [IO.File]::Delete($entry)
        }
        [IO.Directory]::Delete($lmTx.Stage,$false)
    }
    [IO.File]::Delete($lmTx.Done)
    $lmTx.Index = 0
    $lmTx.Chain = ''
    $lmTx.Last.Clear()
    $lmTx.Slots.Clear()
}
function Complete-LmChanges {
    if (!$lmTx.Stream) { return }
    $lmTx.Stream.Dispose()
    $lmTx.Stream = $null
    [IO.File]::Move($lmTx.Log,$lmTx.Done)
    Clear-LmStage
}
function Restore-LmChanges([switch]$Committed) {
    Assert-LmPath $lmTx.Stage $lmTx.Root
    $journal = if ($Committed) { $lmTx.Done } else { $lmTx.Log }
    $lines = [IO.File]::ReadAllLines($journal, [Text.UTF8Encoding]::new($false,$true))
    if (!$lines.Length) {
        if ($Committed) { throw 'Tamamlama kaydı boş.' }
        # No stage and no header means the first durable intent never started.
        if ([IO.Directory]::Exists($lmTx.Stage)) { throw 'Kurtarma kaydı boş.' }
        [IO.File]::Delete($lmTx.Log)
        return
    }
    $chain = ''
    $lmTx.Slots.Clear()
    $plan = @{}
    $order = [Collections.Stack]::new()
    for ($i=0; $i -lt $lines.Length; ++$i) {
        $line = $lines[$i]
        if ($line.Length -lt 66 -or $line[64] -ne '|') { throw 'Kurtarma kaydı eksik.' }
        $data = $line.Substring(65)
        $chain = Get-LmDigest ($chain + $data)
        if ($line.Substring(0,64) -cne $chain) { throw 'Kurtarma kaydı bozuk.' }
        if (!$i) {
            Read-LmHeader $line
            continue
        }
        if ($data -cnotmatch '^(-|[A-F0-9]{64})\|(-|[A-F0-9]{64})\|([^|]+)$') { throw 'Kurtarma kaydı geçersiz.' }
        $before = $Matches[1]; $after = $Matches[2]; $rel = $Matches[3]
        $path = Get-LmTarget $rel
        $slot = [IO.Path]::Combine($lmTx.Stage,"$($lmTx.Id).$($i-1).old")
        if ($before -ne '-') { $lmTx.Slots[$slot] = $before }
        if (!$plan.ContainsKey($path)) {
            $plan[$path] = @{ Original=$before; After=$before; Slot=$slot }
            $order.Push($path)
        }
        $row = $plan[$path]
        if ($row.After -ne $before) { throw "Tutarsız kurtarma kaydı: $path" }
        $row.Before = $before
        $row.After = $after
    }
    $lmTx.Index = $lines.Length - 1
    # A committed journal is a cleanup request only after every record and
    # surviving backup has been checked against the recorded hash chain.
    if ($Committed) { Clear-LmStage; return }
    [void](Get-LmStageEntries)
    # Preflight the complete plan before undoing any write. For repeated INI
    # writes the first backup is authoritative. A previous interrupted rollback
    # may already have restored any subset of the original files.
    foreach ($path in $order) {
        $row = $plan[$path]
        $now = if ([IO.File]::Exists($path)) { Get-LmHash $path } else { '-' }
        $row.Now = $now
        if ($now -eq $row.Original) { continue }
        if ($now -ne $row.After -and $now -ne $row.Before) { throw "Değişen dosya korundu. Kurtarma durdu: $path" }
        if ($row.Original -ne '-') {
            Assert-LmPath $row.Slot $lmTx.Root
            if ((Get-LmHash $row.Slot) -ne $row.Original) { throw "Yedek doğrulanamadı: $path" }
        }
    }
    foreach ($path in $order) {
        $row = $plan[$path]
        if ($row.Now -eq $row.Original) { continue }
        Assert-LmPath $path $lmTx.Root
        if ($row.Now -ne '-' -and (Get-LmHash $path) -ne $row.Now) { throw "Dosya değişti: $path" }
        if ($row.Original -ne '-') {
            Assert-LmPath $row.Slot $lmTx.Root
            if ((Get-LmHash $row.Slot) -ne $row.Original) { throw "Yedek değişti: $path" }
        }
        if ($row.Original -eq '-') { [IO.File]::Delete($path) }
        elseif ($row.Now -eq '-') {
            [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($path))
            [IO.File]::Move($row.Slot,$path)
        } else {
            [IO.File]::Replace($row.Slot,$path,[System.Management.Automation.Language.NullString]::Value)
        }
    }
    [IO.File]::Move($lmTx.Log,$lmTx.Done)
    Clear-LmStage
    Write-Host 'Yarım kalan işlem geri alındı.' -ForegroundColor Yellow
}
function Undo-LmChanges {
    if (!$lmTx -or !$lmTx.Stream) { return }
    $lmTx.Stream.Dispose()
    $lmTx.Stream = $null
    try { Restore-LmChanges }
    catch { Write-Host "Kurtarma kaydı saklandı. $($_.Exception.Message)" -ForegroundColor Yellow }
}
function Close-LmRecovery {
    if ($lmTx -and $lmTx.Lock) { $lmTx.Lock.Dispose(); $lmTx.Lock = $null }
}
function Open-LmRecovery([string]$Game) {
    $rootDir = [IO.Path]::GetFullPath($Game).TrimEnd('\','/')
    if (!$rootDir -or ![IO.Directory]::Exists($rootDir) -or ![IO.Path]::GetDirectoryName($rootDir)) {
        throw 'Oyun için geçerli bir alt klasör seçin.'
    }
    # Reject aliases through a parent junction. They would bypass the per-path mutex.
    $parent = $rootDir
    while ($parent) {
        if ([IO.File]::GetAttributes($parent) -band [IO.FileAttributes]::ReparsePoint) {
            throw "Bağlantılı oyun klasörü: $parent"
        }
        $parent = [IO.Path]::GetDirectoryName($parent)
    }
    $key = Get-LmDigest $rootDir.ToUpperInvariant()
    $local = [Environment]::GetFolderPath('LocalApplicationData')
    if (!$local) { throw 'Yerel kurulum kaydı dizini kullanılamıyor.' }
    $directory = [IO.Path]::Combine($local,'Lemmylevni','Transactions')
    $new = $false
    $lock = [Threading.Mutex]::new($false, "Local\Lemmylevni-Recovery-$key", [ref]$new)
    if (!$new) { $lock.Dispose(); throw 'Başka bir kurulum sürüyor.' }
    $stage = [IO.Path]::Combine($rootDir,'.Lemmylevni-txn')
    $script:lmTx = @{
        Root=$rootDir; Key=$key; Lock=$lock; Stage=$stage; Temp=''; Id=''
        Log=[IO.Path]::Combine($directory,"$key.undo"); Done=[IO.Path]::Combine($directory,"$key.done")
        Chain=''; Stream=$null; Index=0; Last=@{}; Slots=@{}
    }
    try {
        Assert-LmPath $lmTx.Log $local
        Assert-LmPath $lmTx.Done $local
        Assert-LmPath $stage $rootDir
        if ([IO.Directory]::Exists($lmTx.Done) -or [IO.Directory]::Exists($lmTx.Log)) {
            throw 'Kurtarma kayıt yolunda klasör var.'
        }
        [void][IO.Directory]::CreateDirectory($directory)
        if ([IO.File]::Exists($lmTx.Done)) {
            if ([IO.File]::Exists($lmTx.Log)) { throw 'Birden fazla kurtarma kaydı var.' }
            Restore-LmChanges -Committed
        }
        if ([IO.File]::Exists($lmTx.Log)) { Restore-LmChanges }
        if ([IO.Directory]::Exists($stage) -or [IO.File]::Exists($stage)) {
            throw "Sahipsiz işlem klasörü korundu: $stage"
        }
    } catch { Close-LmRecovery; throw }
}
