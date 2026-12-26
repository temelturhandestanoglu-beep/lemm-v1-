# Windows PowerShell 5.1, two extracted full installers. Never fabricate or edit the install record.
param(
    [Parameter(Mandatory=$true)][string]$OldRoot,
    [Parameter(Mandatory=$true)][string]$NewRoot
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

function Digest([string]$path) {
    return (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash
}
function Get-CoreDigest([string]$dir, [string]$version) {
    $launcher = Join-Path $dir 'KUR.bat'
    if ([IO.File]::ReadAllLines($launcher) -notcontains "title Lemmylevni $version") {
        throw "Expected launcher for $version in $dir"
    }
    return Digest (Join-Path $dir 'OptiScaler.dll')
}
function Install-Game([string]$dir, [string]$expected) {
    & (Join-Path $dir 'KUR.bat') -OyunKlasoru $game -Exe Game.exe -Motor mochizuki -Proxy dxgi.dll -Sessiz | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "Install failed in $dir with $LASTEXITCODE" }
    if ((Digest $proxy) -ne $expected) { throw 'Proxy does not match the requested release' }
    foreach ($file in @('MochizukiNrRuntime.dll', 'dlssnr-amd\dlssnr-small.bin')) {
        if ((Digest (Join-Path $game $file)) -ne (Digest (Join-Path $dir $file))) {
            throw "Wrong installed file: $file"
        }
    }
    $lines = [IO.File]::ReadAllLines($record)
    if ($lines -notcontains 'project=OptiScaler AMD pre-SR' -or $lines -notcontains 'proxy=dxgi.dll') {
        throw 'Missing installer identity or proxy entry'
    }
}
function Remove-GameMod {
    $iniHash = Digest $ini
    # KUR.bat is the public x64 maintenance entry point in both versions.
    & (Join-Path $NewRoot 'KUR.bat') -Islem Kaldir -OyunKlasoru $game -Sessiz | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "2.1.20 uninstall failed with $LASTEXITCODE" }
    foreach ($file in @($proxy, $record, (Join-Path $game 'Mochizuki-install.sha256'), (Join-Path $game 'MochizukiNrRuntime.dll'))) {
        if (Test-Path -LiteralPath $file) { throw "Uninstall left $file" }
    }
    if ((Digest $ini) -ne $iniHash -or [IO.File]::ReadAllLines($ini) -notcontains $marker) {
        throw 'User settings lost or altered'
    }
    if ((Digest $save) -ne $saveHash -or (Digest $exe) -ne $gameHash) { throw 'Unrelated game data changed' }
}

$OldRoot = (Resolve-Path -LiteralPath $OldRoot).ProviderPath
$NewRoot = (Resolve-Path -LiteralPath $NewRoot).ProviderPath
$oldHash = Get-CoreDigest $OldRoot '2.1.19'
$newHash = Get-CoreDigest $NewRoot '2.1.20'
if ($oldHash -eq $newHash) { throw 'Expected distinct OptiScaler binaries' }
$game = Join-Path ([IO.Path]::GetTempPath()) ('l220-' + [guid]::NewGuid().ToString('N'))
$record = Join-Path $game 'amd-presr-install.txt'
$proxy = Join-Path $game 'dxgi.dll'
$exe = Join-Path $game 'Game.exe'
$save = Join-Path $game 'player.sav'
$ini = Join-Path $game 'OptiScaler.ini'
$marker = 'KeepUserSettings=220'
New-Item -ItemType Directory -Path $game | Out-Null
try {
    # The published bridge host is a real x64 PE. Only its file header is needed.
    Copy-Item -LiteralPath (Join-Path $OldRoot 'x86\OptiScalerDx9Host.exe') -Destination $exe
    $gameHash = Digest $exe
    [IO.File]::WriteAllBytes($save, [byte[]](1..64))
    $saveHash = Digest $save
    Install-Game $OldRoot $oldHash
    $legacy = [IO.File]::ReadAllLines($record)
    if ($legacy -match '^(architecture|proxy_sha256)=') { throw 'Legacy test requires an unpinned record' }
    $vi = [Diagnostics.FileVersionInfo]::GetVersionInfo($proxy)
    if ($vi.ProductName -ne 'OptiScaler' -and $vi.FileDescription -ne 'OptiScaler') {
        throw 'Legacy proxy is missing OptiScaler version information'
    }
    [IO.File]::AppendAllLines($ini, [string[]]@('', '[Player]', $marker))
    Write-Host 'PASS full 2.1.19 x64 install, recorded proxy without architecture or digest'
    Remove-GameMod
    Write-Host 'PASS 2.1.20 removed the legacy proxy and kept the edited profile and player data'

    Install-Game $NewRoot $newHash
    $current = [IO.File]::ReadAllLines($record)
    if ($current -notcontains 'architecture=x64' -or $current -notcontains "proxy_sha256=$newHash") {
        throw '2.1.20 did not record the reinstalled proxy'
    }
    Remove-GameMod
    Write-Host 'PASS 2.1.20 reinstalled, verified the new proxy digest and removed it cleanly'
} finally {
    Remove-Item -LiteralPath $game -Recurse -Force
}
