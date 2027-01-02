# Windows PowerShell 5.1. Both inputs are assembled installers, only temporary game directories change.
# -From names the published installer underneath: 2.1.20 (permanent release) or 2.1.22 (preserved copy).
# ReinstallOnly cannot claim a previous-build test.
[CmdletBinding(DefaultParameterSetName='Upgrade')]
param(
    [Parameter(Mandatory=$true)][string]$NewRoot,
    [Parameter(Mandatory=$true,ParameterSetName='Upgrade')][string]$PreviousZip,
    [Parameter(ParameterSetName='Upgrade')][ValidateSet('2.1.20','2.1.22')][string]$From = '2.1.20',
    [Parameter(Mandatory=$true,ParameterSetName='Reinstall')][switch]$ReinstallOnly
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$NewRoot = (Resolve-Path -LiteralPath $NewRoot).ProviderPath
$base = Join-Path ([IO.Path]::GetTempPath()) ('lm222-' + [guid]::NewGuid().ToString('N'))

function Digest([string]$file) { (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash }
function Assert-Package([string]$root, [string]$version) {
    if ([IO.File]::ReadAllLines((Join-Path $root 'OKU.md'))[0] -cne "# Lemmylevni $version" -or
        [IO.File]::ReadAllLines((Join-Path $root 'KUR.bat')) -notcontains "title Lemmylevni $version") {
        throw "Wrong installer $root"
    }
}
function Assert-Installed([string]$root) {
    if ((Digest $core) -ne (Digest (Join-Path $root 'OptiScaler.dll'))) { throw "$arch mismatched core" }
    if ($arch -eq 'x86' -and ((Digest $proxy) -ne (Digest (Join-Path $root 'x86/d3d9.dll')) -or
        (Digest (Join-Path $live 'OptiScalerDx9Host.exe')) -ne (Digest (Join-Path $root 'x86/OptiScalerDx9Host.exe')))) {
        throw 'Mismatched D3D9 proxy/host'
    }
    foreach ($item in 'MochizukiNrRuntime.dll','OpenFgRuntime.dll','OpenSrRuntime.dll',
                      'dlssnr-amd/dlssnr.bin','dlssnr-amd/dlssnr-small.bin','dlssnr-amd/shaders/frame-reuse/guides.spv') {
        if ((Digest (Join-Path $live $item)) -ne (Digest (Join-Path $root $item))) { throw "$arch $item" }
    }
    if (![IO.File]::Exists($receipt) -or [IO.Directory]::Exists($stage)) { throw "$arch unfinished transaction" }
}
function Assert-Player {
    foreach ($path in $playerFiles.Keys) {
        if (![IO.File]::Exists($path) -or (Digest $path) -ne $playerFiles[$path]) {
            throw "$arch player custom file lost or overwritten: $path"
        }
    }
    if ((Digest $external) -ne $externalHash) { throw "$arch external person-model file changed" }
    if ((Digest $ini) -ne $profileHash -or (Digest $gameExe) -ne $exeHash -or (Digest $save) -ne $saveHash) {
        throw "$arch changed a player file"
    }
}
function Invoke-Entry([string]$root, [string[]]$opts) {
    & (Join-Path $root 'KUR.bat') @opts | Select-Object -Last 4 | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "$arch KUR.bat failed with $LASTEXITCODE" }
}
function Set-PlayerProfile([string]$file) {
    # Explicit opt-ins, explicit off, Sade 2.00, a Turkish comment, BOM and CRLF.
    $settings = @(
        ('; ' + [char]0x0130 + 'z ve ' + [char]0x0131 + 'sik'),
        '[DlssNr]', 'NrBackend=mochizuki', 'Enabled=true', 'PresentWithoutUpscaler=true', 'RunBeforeSR=true',
        'MochizukiOriginalModel=true', 'MochizukiAco=true', 'MochizukiInt4=true', 'LemmyLookProfile=0',
        'MochizukiRenoPassesMode=1', 'MochizukiRenoFastVariant=0', 'MochizukiRenoFastUseExtrapolation=false',
        'MochizukiRenoFastStrength=2.00', 'MochizukiBoilFilter=0.375', 'MochizukiGhost503=true',
        'MochizukiTemporal=true', 'MochizukiHistoryStrength=0.82', 'LegacyFlowEngine=1', 'Game32LateStart=true',
        '[FrameGen]', 'Enabled=true', 'FGInput=upscaler', 'FGOutput=xefg',
        'OpenFGUiRecompose=false', 'OpenFGFinalImage=false',
        '[XeFG]', 'InterpolationCount=1', 'SceneChangeThreshold=0.62',
        '[Dx9X86]', 'Pipelined=false', 'SharedMemory=true',
        '[Player]', 'KeepProfile=previous', ''
    )
    [IO.File]::WriteAllText($file, ($settings -join ([char]13 + [string][char]10)), [Text.UTF8Encoding]::new($true))
}

# Use the unmodified Recovery.ps1 from the new package in a disposable process.
# Exit after a durable change and before either the commit or the undo.
$interrupt = @'
param([string]$Root,[string]$Game,[string]$File)
$ErrorActionPreference = 'Stop'
. (Join-Path $Root 'kurulum/Recovery.ps1')
Open-LmRecovery $Game
Set-LmTarget $File -Remove -Expected (Get-LmHash $File)
exit 73
'@

try {
    Assert-Package $NewRoot '2.1.23'
    [void][IO.Directory]::CreateDirectory($base)
    if ($ReinstallOnly) {
        $old = $NewRoot
        $source = 'same candidate reinstall only'
    } else {
        $PreviousZip = (Resolve-Path -LiteralPath $PreviousZip).ProviderPath
        $published = @{
            '2.1.20' = '1ca186d8aa2aed118312197b65b6da8bc6e0b7cde96f9a0e506f4729ddf3f90c'
            '2.1.22' = '5896b270fc4c8571e93f5c98249c9cf6274447eb6840eb3e814bd8f26a790759'
        }
        if ((Digest $PreviousZip) -ne $published[$From]) { throw "Expected the published $From full ZIP" }
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $old = Join-Path $base 'previous'
        [IO.Compression.ZipFile]::ExtractToDirectory($PreviousZip, $old)
        Assert-Package $old $From
        if ((Digest (Join-Path $old 'OptiScaler.dll')) -eq (Digest (Join-Path $NewRoot 'OptiScaler.dll'))) {
            throw 'Two distinct builds required'
        }
        $source = "$From to 2.1.23"
    }
    $worker = Join-Path $base 'interrupt.ps1'
    [IO.File]::WriteAllText($worker, $interrupt)
    $shell = (Get-Process -Id $PID).Path
    foreach ($arch in 'x86','x64') {
        $game = Join-Path $base ("Game $arch " + [char]0x0130 + [char]0x0131)
        [void][IO.Directory]::CreateDirectory($game)
        $stage = Join-Path $game '.Lemmylevni-txn'
        $install = @('-OyunKlasoru',$game,'-Exe','Game.exe','-Motor','mochizuki','-Islem','Kur','-Sessiz')
        if ($arch -eq 'x86') {
            $install += @('-Api','d3d9')
            $stub = 'x86/d3d9.dll'
            $live = Join-Path $game 'OptiScaler64'
            $core = Join-Path $live 'OptiScaler.dll'
            $proxy = Join-Path $game 'd3d9.dll'
            $receipt = Join-Path $live 'Lemmylevni-kurulum.txt'
        } else {
            $install += @('-Proxy','dxgi.dll')
            $stub = 'x86/OptiScalerDx9Host.exe'
            $live = $game
            $core = $proxy = Join-Path $game 'dxgi.dll'
            $receipt = Join-Path $live 'Mochizuki-install.sha256'
        }
        $gameExe = Join-Path $game 'Game.exe'
        Copy-Item -LiteralPath (Join-Path $old $stub) -Destination $gameExe
        $exeHash = Digest $gameExe
        $save = Join-Path $game 'Player.sav'
        [IO.File]::WriteAllBytes($save, [byte[]](0..255))
        $saveHash = Digest $save
        $ini = Join-Path $live 'OptiScaler.ini'
        # Old and current installs must leave both native and bridge user folders intact.
        $playerFiles = @{}
        foreach ($folder in @(@($game,$live) | Select-Object -Unique)) {
            $user = Join-Path $folder 'OptiScaler\custom'
            [void][IO.Directory]::CreateDirectory((Join-Path $user 'profiles\night'))
            foreach ($rel in 'profile.ini','profiles\night\lut.dat','profiles\night\dxgi.dll') {
                $file = Join-Path $user $rel
                [IO.File]::WriteAllBytes($file, [byte[]](255..0))
                $playerFiles[$file] = Digest $file
            }
        }
        Invoke-Entry $old $install
        Assert-Installed $old
        # The optional model is owned by the player. This is inert test data, never opened by a runtime.
        $person = Join-Path $live 'person-model'
        [void][IO.Directory]::CreateDirectory($person)
        $external = Join-Path $person 'pphumanseg.onnx'
        if ([IO.File]::Exists($external)) { throw 'Unexpected bundled third-party model' }
        [IO.File]::WriteAllText($external, 'preserve my independent file')
        $externalHash = Digest $external
        Set-PlayerProfile $ini
        $profileHash = Digest $ini

        Invoke-Entry $NewRoot $install
        Assert-Installed $NewRoot
        Assert-Player
        $recordHash = Digest $receipt

        & $shell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $worker $NewRoot $game $proxy
        if ($LASTEXITCODE -ne 73 -or [IO.File]::Exists($proxy) -or ![IO.Directory]::Exists($stage)) {
            throw "$arch interrupted at the wrong point"
        }
        # Repair never installs a proxy. Only the recovery journal can restore it here.
        [IO.File]::Delete((Join-Path $live 'dlssnr-amd/dlssnr-small.bin'))
        Invoke-Entry $NewRoot @('-OyunKlasoru',$game,'-Islem','Onar','-Sessiz')
        Assert-Installed $NewRoot
        Assert-Player
        if ((Digest $receipt) -ne $recordHash) { throw "$arch repair changed ownership" }

        $changed = Join-Path $live 'dlssnr-amd/shaders/frame-reuse/guides.spv'
        [IO.File]::WriteAllText($changed, 'user change after install')
        $customHash = Digest $changed
        # Exercise an obsolete ownership entry with the *correct* checksum.
        # Such a record must never turn a player's preset into a package file.
        if ($arch -eq 'x86') {
            $rel = 'OptiScaler64\OptiScaler\CUSTOM\profile.ini'
            $sum = Digest (Join-Path $game $rel)
            $legacy = [string[]]@("dosya=$rel","ozet=$sum *$rel")
        } else {
            $rel = 'OptiScaler\CUSTOM\profile.ini'
            $sum = Digest (Join-Path $game $rel)
            $legacy = [string[]]@("$sum *$rel")
        }
        $stored = [IO.File]::ReadAllLines($receipt)
        [IO.File]::WriteAllLines($receipt,[string[]]($stored+$legacy),[Text.UTF8Encoding]::new($true))

        Invoke-Entry $NewRoot @('-OyunKlasoru',$game,'-Islem','Kaldir','-Sessiz')
        Assert-Player
        if ((Digest $changed) -ne $customHash -or [IO.File]::Exists($receipt) -or
            [IO.File]::Exists($core) -or [IO.File]::Exists($proxy) -or [IO.Directory]::Exists($stage)) {
            throw "$arch removal or preservation failed"
        }
        Write-Host "PASS custom folder $arch $source, preserved $($playerFiles.Count) files with stale receipt"
        Write-Host "PASS $arch $source, Sade + explicit settings, rollback, missing model repair, uninstall"
    }
} finally {
    if (Test-Path -LiteralPath $base) { Remove-Item -LiteralPath $base -Recurse -Force }
}
