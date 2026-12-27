# Exercise both public launchers on real payloads, with no executable started from the game directory.
param([Parameter(Mandatory=$true)][string]$PreviousZip, [Parameter(Mandatory=$true)][string]$Package)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
function Digest([string]$path) { (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash }
if ((Digest $PreviousZip) -ne '1ca186d8aa2aed118312197b65b6da8bc6e0b7cde96f9a0e506f4729ddf3f90c') {
    throw 'Expected the published 2.1.20 full installer'
}
$base = Join-Path ([IO.Path]::GetTempPath()) ('l221-' + [guid]::NewGuid().ToString('N'))
$previous = Join-Path $base 'old'
$Package = (Resolve-Path -LiteralPath $Package).ProviderPath
Add-Type -AssemblyName System.IO.Compression.FileSystem
try {
    [IO.Compression.ZipFile]::ExtractToDirectory($PreviousZip,$previous)
    $v20 = Digest (Join-Path $previous 'OptiScaler.dll')
    $v21 = Digest (Join-Path $Package 'OptiScaler.dll')
    if ($v20 -eq $v21 -or [IO.File]::ReadAllLines((Join-Path $Package 'OKU.md'))[0] -ne '# Lemmylevni 2.1.21') {
        throw 'Expected the new candidate'
    }
    foreach ($arch in 'x86','x64') {
        $game = Join-Path $base "Game $arch"
        [void][IO.Directory]::CreateDirectory($game)
        $opts = @('-Islem','Kur','-OyunKlasoru',$game,'-Exe','TestGame.exe','-Motor','mochizuki','-Sessiz')
        if ($arch -eq 'x86') {
            $opts += @('-Api','d3d9')
            $stub = 'x86/d3d9.dll'
            $live = Join-Path $game 'OptiScaler64'
            $core = Join-Path $live 'OptiScaler.dll'
            $proxy = Join-Path $game 'd3d9.dll'
        } else {
            $opts += @('-Proxy','dxgi.dll')
            $stub = 'x86/OptiScalerDx9Host.exe'
            $live = $game
            $core = $proxy = Join-Path $game 'dxgi.dll'
        }
        $testExe = Join-Path $game 'TestGame.exe'
        Copy-Item -LiteralPath (Join-Path $previous $stub) -Destination $testExe
        $exeHash = Digest $testExe
        $userFiles = @('ReShade.ini','reframework.ini','Player.sav')
        foreach ($name in $userFiles) { [IO.File]::WriteAllText((Join-Path $game $name),'keep') }
        & (Join-Path $previous 'KUR.bat') @opts | Out-Host
        if ($LASTEXITCODE -ne 0 -or (Digest $core) -ne $v20) { throw "$arch 2.1.20 install" }
        $ini = Join-Path $live 'OptiScaler.ini'
        [IO.File]::AppendAllLines($ini, [string[]]@('', '[Player]', 'KeepProfile=221'))
        $iniHash = Digest $ini
        & (Join-Path $Package 'KUR.bat') @opts | Out-Host
        if ($LASTEXITCODE -ne 0 -or (Digest $core) -ne $v21 -or (Digest $ini) -ne $iniHash) {
            throw "$arch 2.1.21 upgrade"
        }
        foreach ($name in 'MochizukiNrRuntime.dll','dlssnr-amd/dlssnr.bin','dlssnr-amd/dlssnr-small.bin') {
            if ((Digest (Join-Path $live $name)) -ne (Digest (Join-Path $Package $name))) { throw "$arch $name" }
        }
        & (Join-Path $Package 'KUR.bat') -Islem Kaldir -OyunKlasoru $game -Sessiz | Out-Host
        if ($LASTEXITCODE -ne 0 -or [IO.File]::Exists($core) -or [IO.File]::Exists($proxy) -or
            (Digest $ini) -ne $iniHash -or (Digest $testExe) -ne $exeHash -or
            [IO.Directory]::Exists((Join-Path $game '.Lemmylevni-txn'))) { throw "$arch removal" }
        foreach ($name in $userFiles) {
            if ([IO.File]::ReadAllText((Join-Path $game $name)) -cne 'keep') { throw "$arch changed $name" }
        }
        Write-Host "PASS $arch 2.1.20 to 2.1.21, uninstall, settings, saves and other mods"
    }
} finally {
    if (Test-Path -LiteralPath $base) { Remove-Item -LiteralPath $base -Recurse -Force }
}
