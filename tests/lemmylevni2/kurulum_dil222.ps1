# Run exclusively on a disposable Windows runner. Invoke in a new 5.1 process after Set-Culture.
param([string]$Culture,[string]$Version,[string]$Package,[string]$Previous)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
if ($PSVersionTable.PSVersion.ToString(2) -ne '5.1' -or (Get-Culture).Name -ne $Culture) { throw 'Wrong Windows culture or PowerShell' }
function Digest([string]$path) { (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash }
function Entry([string]$path, [string[]]$opts) {
    & (Join-Path $path 'KUR.bat') @opts | Select-Object -Last 4 | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "KUR.bat $arch $Culture $Version failed: $LASTEXITCODE" }
}
function Check-User([string]$step) {
    foreach ($file in $user.Keys) {
        $now=Digest (Join-Path $game $file)
        if ($now -ne $user[$file]) { throw "Modified file: $file" }
    }
    $hash=Digest $ini
    if ($hash -ne $iniHash) { throw 'Changed INI' }
    Write-Host "OK $step $arch hash=$hash save=$($user['player.sav']) profile=$($user['profile.ini']) mod=$($user['ReShade.ini'])"
}
if ($Version -eq '2.1.22') {
    & "$PSScriptRoot\upgrade222.ps1" -NewRoot $Package -ReinstallOnly
    Write-Host "PASS interruption and recovery $Culture"
    exit 0
}
foreach ($arch in 'x86','x64') {
    $game = Join-Path $env:RUNNER_TEMP ("Dogrulama " + [char]0x0130 + [char]0x0131 + " $arch " + [guid]::NewGuid().ToString('N'))
    [void][IO.Directory]::CreateDirectory($game)
    $opts = @('-Islem','Kur','-OyunKlasoru',$game,'-Exe','Game.exe','-Motor','mochizuki','-Sessiz')
    if ($arch -eq 'x86') {
        $opts += @('-Api','d3d9')
        $stub='x86/d3d9.dll'
        $live=Join-Path $game 'OptiScaler64'
        $core=Join-Path $live 'OptiScaler.dll'
    } else {
        $opts += @('-Proxy','dxgi.dll')
        $stub='x86/OptiScalerDx9Host.exe'
        $live=$game
        $core=Join-Path $game 'dxgi.dll'
    }
    Copy-Item -LiteralPath (Join-Path $Previous $stub) -Destination (Join-Path $game 'Game.exe')
    $user=@{}
    foreach ($file in 'player.sav','profile.ini','ReShade.ini') {
        $p=Join-Path $game $file
        [IO.File]::WriteAllText($p,"$file $Version $arch $Culture")
        $user[$file]=Digest $p
    }
    $user['Game.exe']=Digest (Join-Path $game 'Game.exe')
    if ($Version -eq '2.1.21' -and $Culture -eq 'tr-TR') {
        # 2.1.21 cannot parse its own shipped manifest with the Turkish casing rules.
        # Install it unchanged under en-US, then restore tr-TR BEFORE running the target.
        if ($env:RUNNER_ENVIRONMENT -ne 'github-hosted') { throw 'Requires disposable hosted VM' }
        try {
            Set-Culture -CultureInfo 'en-US'
            if ((& powershell.exe -NoProfile -Command '(Get-Culture).Name') -ne 'en-US') { throw 'Source culture' }
            Write-Host "Source 2.1.21 $arch en-US"
            Entry $Previous $opts
        } finally { Set-Culture -CultureInfo 'tr-TR' }
    } else { Entry $Previous $opts }
    if ((& powershell.exe -NoProfile -Command '(Get-Culture).Name') -ne $Culture) { throw 'Target culture' }
    Write-Host "Target 2.1.22 $arch $Culture"
    if ((Digest $core) -ne (Digest (Join-Path $Previous 'OptiScaler.dll'))) { throw 'Previous package' }
    $ini = Join-Path $live 'OptiScaler.ini'
    [IO.File]::AppendAllLines($ini,[string[]]@('', '[Player]', 'Keep=2.1.22'))
    $iniHash=Digest $ini
    Check-User 'before'
    foreach ($operation in 'upgrade','reinstall') {
        Entry $Package $opts
        if ((Digest $core) -ne (Digest (Join-Path $Package 'OptiScaler.dll'))) { throw 'Wrong core' }
        Check-User $operation
        Entry $Package @('-Islem','Kaldir','-OyunKlasoru',$game,'-Sessiz')
        if (Test-Path -LiteralPath $core) { throw 'Core left installed' }
        Check-User 'removal'
    }
    Write-Host "PASS $Culture $Version $arch"
}
