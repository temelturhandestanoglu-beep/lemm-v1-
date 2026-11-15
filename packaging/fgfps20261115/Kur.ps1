param([string]$Oyun = $PSScriptRoot, [switch]$GeriAl)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

function Get-Sha([string]$Path) { return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() }
function Assert-Writable([string]$Path) {
    if (([IO.File]::GetAttributes($Path) -band [IO.FileAttributes]::ReadOnly) -ne 0) {
        throw "Dosya salt okunur; degistirilmedi: $Path"
    }
}
function Set-AtomicFile([string]$Source, [string]$Destination) {
    $temporary = "$Destination.fgfps-$([guid]::NewGuid().ToString('N')).tmp"
    try {
        [IO.File]::Copy($Source, $temporary, $false)
        [IO.File]::Replace($temporary, $Destination, [NullString]::Value)
    } finally {
        if ([IO.File]::Exists($temporary)) { [IO.File]::Delete($temporary) }
    }
}
function Get-TelemetryIni([byte[]]$Bytes) {
    # Decode only the INI syntax; Latin-1 round-trips all BOM-less bytes, including
    # UTF-8 and Windows ANSI text. Inserted content is ASCII in every such encoding.
    $offset = 0
    $encoding = [Text.Encoding]::GetEncoding(28591)
    if ($Bytes.Length -ge 4 -and $Bytes[0] -eq 255 -and $Bytes[1] -eq 254 -and $Bytes[2] -eq 0 -and $Bytes[3] -eq 0) {
        $encoding = [Text.UTF32Encoding]::new($false, $false, $true); $offset = 4
    } elseif ($Bytes.Length -ge 4 -and $Bytes[0] -eq 0 -and $Bytes[1] -eq 0 -and $Bytes[2] -eq 254 -and $Bytes[3] -eq 255) {
        $encoding = [Text.UTF32Encoding]::new($true, $false, $true); $offset = 4
    } elseif ($Bytes.Length -ge 2 -and $Bytes[0] -eq 255 -and $Bytes[1] -eq 254) {
        $encoding = [Text.UnicodeEncoding]::new($false, $false, $true); $offset = 2
    } elseif ($Bytes.Length -ge 2 -and $Bytes[0] -eq 254 -and $Bytes[1] -eq 255) {
        $encoding = [Text.UnicodeEncoding]::new($true, $false, $true); $offset = 2
    } elseif ($Bytes.Length -ge 3 -and $Bytes[0] -eq 239 -and $Bytes[1] -eq 187 -and $Bytes[2] -eq 191) {
        $offset = 3
    }
    $text = $encoding.GetString($Bytes, $offset, $Bytes.Length - $offset)
    if ($text.Contains([char]0)) { throw 'INI kodlamasi guvenle taninamadi; dosya degistirilmedi.' }
    $eol = "`r`n"
    $match = [regex]::Match($text, '\r\n|\n|\r')
    if ($match.Success) { $eol = $match.Value }
    $lines = [regex]::Split($text, '(\r\n|\n|\r)')
    $inMenu = $false; $menuIndex = -1; $found = $false
    for ($i = 0; $i -lt $lines.Length; $i += 2) {
        if ($lines[$i] -match '^\s*\[([^\]]+)\]\s*(?:[;#].*)?$') {
            $inMenu = $Matches[1].Trim() -ieq 'Menu'
            if ($inMenu -and $menuIndex -lt 0) { $menuIndex = $i }
        } elseif ($inMenu) {
            $key = [regex]::Match($lines[$i], '^(\s*MfgTelemetryEnabled\s*=\s*)([^;#]*?)(\s*(?:[;#].*)?)$', 'IgnoreCase')
            if ($key.Success) {
                $lines[$i] = $key.Groups[1].Value + 'true' + $key.Groups[3].Value
                $found = $true
            }
        }
    }
    if (!$found -and $menuIndex -ge 0) { $lines[$menuIndex] += $eol + 'MfgTelemetryEnabled=true' }
    $text = $lines -join ''
    if (!$found -and $menuIndex -lt 0) {
        if ($text.Length -gt 0 -and $text -notmatch '(\r\n|\n|\r)$') { $text += $eol }
        $text += '[Menu]' + $eol + 'MfgTelemetryEnabled=true' + $eol
    }
    $body = $encoding.GetBytes($text)
    $result = [byte[]]::new($offset + $body.Length)
    if ($offset -gt 0) { [Array]::Copy($Bytes, 0, $result, 0, $offset) }
    [Array]::Copy($body, 0, $result, $offset, $body.Length)
    return ,$result
}

try {
    $explicitPath = $PSBoundParameters.ContainsKey('Oyun')
    $dll = Join-Path $Oyun 'OptiScaler64/OptiScaler.dll'
    if (!$explicitPath -and !(Test-Path -LiteralPath $dll -PathType Leaf)) {
        $Oyun = (Read-Host 'Black Flag oyun klasorunun tam yolunu girin').Trim('"')
        $dll = Join-Path $Oyun 'OptiScaler64/OptiScaler.dll'
    }
    $ini = Join-Path $Oyun 'OptiScaler64/OptiScaler.ini'
    if (!(Test-Path -LiteralPath $dll -PathType Leaf)) { throw 'OptiScaler64/OptiScaler.dll bulunamadi. Kurulu oyunun ana klasorunu secin.' }
    if (!(Test-Path -LiteralPath $ini -PathType Leaf)) { throw 'OptiScaler64/OptiScaler.ini bulunamadi. Mevcut ayarlar olmadan kurulum yapilmaz.' }
    $dll = [IO.Path]::GetFullPath($dll); $ini = [IO.Path]::GetFullPath($ini)
    Assert-Writable $dll; Assert-Writable $ini
    $backup = Join-Path ([IO.Path]::GetDirectoryName($dll)) 'FG-FPS-20261115-Yedek'
    $statePath = Join-Path $backup 'durum.json'
    $state = $null
    if (Test-Path -LiteralPath $backup) {
        if (!(Test-Path -LiteralPath $statePath -PathType Leaf)) { throw "Yedek klasoru eksik veya baska isleme ait: $backup" }
        $state = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
        foreach ($name in @('dll', 'ini')) {
            $original = Join-Path $backup "$name.orijinal"
            if (!(Test-Path -LiteralPath $original -PathType Leaf) -or (Get-Sha $original) -ne $state.$name.original) {
                throw 'Orijinal yedek dogrulanamadi; hicbir dosya degistirilmedi.'
            }
        }
    }
    if ($GeriAl -and $null -eq $state) { throw 'Bu adaya ait geri alma kaydi bulunamadi.' }
    if (!$GeriAl) {
        $source = Join-Path $PSScriptRoot 'OptiScaler.dll'
        $info = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'BUILD-INFO.json') -Raw | ConvertFrom-Json
        if ($info.dll_sha256 -notmatch '^[0-9a-fA-F]{64}$' -or (Get-Sha $source) -ne $info.dll_sha256.ToLowerInvariant()) {
            throw 'Paket DLL SHA-256 dogrulamasi basarisiz; kurulum yapilmadi.'
        }
        if ($null -ne $state -and $state.dll.installed -ne $info.dll_sha256.ToLowerInvariant()) {
            throw 'Bu klasorde baska DLL surumune ait yedek var; once o paketin geri alma islemini kullanin.'
        }
    }
    if ($null -ne $state) {
        $currentDll = Get-Sha $dll; $currentIni = Get-Sha $ini
        $isOriginal = $currentDll -eq $state.dll.original -and $currentIni -eq $state.ini.original
        $isInstalled = $currentDll -eq $state.dll.installed -and $currentIni -eq $state.ini.installed
        if (!$isOriginal -and !$isInstalled) { throw 'Kurulumdan sonra DLL veya INI degistirilmis. Guncel dosyalar korundu; otomatik geri alma/kurulum reddedildi.' }
        if (($GeriAl -and $isOriginal) -or (!$GeriAl -and $isInstalled)) {
            Write-Host 'Istenen surum zaten etkin; orijinal yedek korundu.'
            exit 0
        }
    }
    # Prepare all bytes before changing either target. The one candidate-specific
    # backup remains bounded and is never replaced by a reinstall.
    $work = Join-Path ([IO.Path]::GetDirectoryName($dll)) "FG-FPS-islem-$([guid]::NewGuid().ToString('N'))"
    [void][IO.Directory]::CreateDirectory($work)
    $newBackup = $false; $dllChanged = $false; $iniChanged = $false
    try {
        [IO.File]::Copy($dll, (Join-Path $work 'dll.once'))
        [IO.File]::Copy($ini, (Join-Path $work 'ini.once'))
        if ($GeriAl) {
            $nextDll = Join-Path $backup 'dll.orijinal'; $nextIni = Join-Path $backup 'ini.orijinal'
        } else {
            $nextDll = Join-Path $work 'dll.yeni'; $nextIni = Join-Path $work 'ini.yeni'
            [IO.File]::Copy($source, $nextDll)
            [IO.File]::WriteAllBytes($nextIni, (Get-TelemetryIni ([IO.File]::ReadAllBytes($ini))))
            if ($null -eq $state) {
                [void][IO.Directory]::CreateDirectory($backup); $newBackup = $true
                [IO.File]::Copy((Join-Path $work 'dll.once'), (Join-Path $backup 'dll.orijinal'))
                [IO.File]::Copy((Join-Path $work 'ini.once'), (Join-Path $backup 'ini.orijinal'))
                $state = @{ dll = @{ original = Get-Sha $dll; installed = Get-Sha $nextDll };
                            ini = @{ original = Get-Sha $ini; installed = Get-Sha $nextIni } }
                [IO.File]::WriteAllText($statePath, ($state | ConvertTo-Json -Depth 3), [Text.UTF8Encoding]::new($false))
            }
        }
        Set-AtomicFile $nextDll $dll; $dllChanged = $true
        Set-AtomicFile $nextIni $ini; $iniChanged = $true
        $wantedDll = if ($GeriAl) { $state.dll.original } else { $state.dll.installed }
        $wantedIni = if ($GeriAl) { $state.ini.original } else { $state.ini.installed }
        if ((Get-Sha $dll) -ne $wantedDll -or (Get-Sha $ini) -ne $wantedIni) { throw 'Yazilan dosyalar dogrulanamadi.' }
    } catch {
        $failure = $_
        try {
            if ($iniChanged) { Set-AtomicFile (Join-Path $work 'ini.once') $ini }
            if ($dllChanged) { Set-AtomicFile (Join-Path $work 'dll.once') $dll }
            if ($newBackup) { Remove-Item -LiteralPath $backup -Recurse -Force }
        } catch {
            throw "Islem ve otomatik geri donus tamamlanamadi. Kurtarma kopyalari korundu: $work ; hata: $_"
        }
        if (Test-Path -LiteralPath $work) { Remove-Item -LiteralPath $work -Recurse -Force }
        throw $failure
    }
    Remove-Item -LiteralPath $work -Recurse -Force
    if ($GeriAl) { Write-Host 'Onceki DLL ve INI bayt bayt geri yuklendi. Orijinal yedek korundu.' }
    else { Write-Host "FG-FPS-20261115 adayi kuruldu. Yalniz Menu/MfgTelemetryEnabled=true ayarlandi. Yedek: $backup" }
} catch {
    Write-Host "Islem yapilamadi: $_"
    exit 1
}
