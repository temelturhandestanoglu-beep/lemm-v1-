# Run the actual .bat entry points from the extracted release ZIP on Windows.
param([string]$Work=$env:RUNNER_TEMP)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$pkg=Join-Path $Work 'test package'
$payload=Join-Path $pkg 'Paket'
$old=Join-Path $Work 'today\Paket'

if ($PSVersionTable.PSVersion.Major -ne 5 -or $PSVersionTable.PSVersion.Minor -ne 1) { throw 'Requires Windows PowerShell 5.1' }
$newSha=(Get-FileHash -LiteralPath "$Work\core\OptiScaler.dll" -Algorithm SHA256).Hash
$todaySha=(Get-FileHash -LiteralPath "$old\OptiScaler.dll" -Algorithm SHA256).Hash
$big='2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd'
$small='7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33'
function Require([bool]$ok,[string]$why) { if (-not $ok) { throw $why } }
function Digest([string]$name) { return (Get-FileHash -LiteralPath $name -Algorithm SHA256).Hash }
function Clean-Exe([string]$dir,[bool]$x86) {
    Require (-not (Test-Path -LiteralPath $dir)) 'Dirty game directory'
    [void][IO.Directory]::CreateDirectory($dir)
    $leaf = if ($x86) { 'CoDWaW.exe' } else { 'Game64.exe' }
    $pe = if ($x86) { 'x86\dxgi.dll' } else { 'x86\OptiScalerDx9Host.exe' }
    $file = Join-Path $dir $leaf
    [IO.File]::Copy((Join-Path $payload $pe),$file)
    return $file
}
function Run-Batch([string]$name,[string]$file,[string]$mode='',[bool]$reject=$false) {
    $bat = Join-Path $pkg $name
    if ($mode) { & $bat -Exe $file -Sessiz -Olcum $mode }
    else { & $bat -Exe $file -Sessiz }
    if (($LASTEXITCODE -ne 0) -ne $reject) { throw "$name unexpected exit $LASTEXITCODE for $file" }
}
function Settings([string]$file) {
    return (([IO.File]::ReadAllLines($file) | Where-Object { $_ -notmatch '^(LemmyPassiveSdr|LemmyGameTest|LogToFile|LogLevel|LogFileName|SingleFile|LogAsync)=' }) -join '|')
}
function Installed([string]$dir,[string]$core,[string]$passive,[int]$engine) {
    Require ((Digest $core) -eq $newSha) "wrong core $core"
    Require ((Digest "$dir\dlssnr-amd\dlssnr.bin") -eq $big) 'large model'
    Require ((Digest "$dir\dlssnr-amd\dlssnr-small.bin") -eq $small) 'small model'
    $ini=[IO.File]::ReadAllLines("$dir\OptiScaler.ini")
    foreach ($row in @("LegacyFlowEngine=$engine","LemmyPassiveSdr=$passive",'NrBackend=mochizuki','PresentWithoutUpscaler=true')) {
        Require ($ini -contains $row) "missing $row"
    }
    if ($passive -eq 'true') {
        Require ($ini -contains 'LogToFile=true' -and $ini -contains 'LogLevel=2') 'logging'
    }
    Require ((Get-ChildItem "$dir\dlssnr-amd\shaders\frame-reuse" -Filter '*.spv').Count -eq 32) 'frame reuse'
    Require (Test-Path "$dir\OptiScaler\libxess_fg.dll") 'XeFG'
    Require (Test-Path "$dir\MochizukiNrRuntime.dll") 'Mochizuki'
}
function Snapshot([string]$dir) {
    $result = foreach ($item in (Get-ChildItem -LiteralPath $dir -Recurse -File | Sort-Object FullName)) {
        if ($item.FullName -notlike '*\Lemmylevni-Test-Yedek\*') { $item.FullName+' '+(Digest $item.FullName) }
    }
    return ($result -join '|')
}
foreach ($bits in @(32,64)) {
    $x86 = $bits -eq 32
    $proxy = if ($x86) { 'd3d9.dll' } else { 'dxgi.dll' }
    $game=Join-Path $Work "Clean game $bits"
    $file=Clean-Exe $game $x86
    $before=Snapshot $game
    $dir=if ($x86) { "$game\OptiScaler64" } else { $game }
    $core=if ($x86) { "$dir\OptiScaler.dll" } else { "$game\$proxy" }
    Run-Batch KUR.bat $file
    Installed $dir $core 'false' 0
    Require (([IO.File]::ReadAllLines("$dir\OptiScaler.ini")) -contains 'LemmyGameTest=false') 'default trial must be off'
    $lines = [IO.File]::ReadAllLines("$dir\OptiScaler.ini")
    foreach ($key in @('Dither','GuardTemporal','GuardShadow','GuardHalo','GuardFine','AdaptiveBlack','LightColour')) {
        Require ($lines -contains "Lemmy$key=false") $key
    }
    foreach ($key in @('ToneFidelity','ColourFidelity','HudGuard')) {
        Require ($lines -contains "Lemmy$key=0.0") $key
    }
    foreach ($setting in ([IO.File]::ReadAllLines("$old\OptiScaler.ini") -match '^[a-z]*(vsync|latency|queue|multiplier)[a-z]*=')) {
        Require ($lines -contains $setting) "new default $setting"
    }
    if ($x86) {
        Require ((Digest "$game\d3d9.dll") -eq (Digest "$payload\x86\d3d9.dll")) 'wrong DX9 bridge'
        Require (Test-Path "$dir\OptiScalerDx9Host.exe") 'host'
        Require ($lines -contains 'FGOutput=xefg') 'frame generation'
    }
    Run-Batch KALDIR.bat $file
    Require ((Snapshot $game) -ceq $before) 'fresh uninstall'
    Write-Host "PASS $bits fresh from ZIP, FidelityFX, opt-in off, settings, two models, uninstall"

    & "$Work\today\KUR.bat" -Exe $file -Sessiz -Olcum kapat
    Require ($LASTEXITCODE -eq 0 -and (Digest $core) -eq $todaySha) 'SDR baseline install'
    $ini="$dir\OptiScaler.ini"
    $custom=[IO.File]::ReadAllText($ini).Replace('ForceVsync=auto','ForceVsync=true').Replace('LowLatencyInput=auto','LowLatencyInput=false').Replace('InterpolationCount=auto','InterpolationCount=2')
    [IO.File]::WriteAllText($ini,$custom+[Environment]::NewLine+"[UserSettings]"+[Environment]::NewLine+"Queue=3")
    $snapshot=Snapshot $game
    $settings=Settings $ini
    & "$pkg\KUR.bat" -Exe $file -Sessiz -TestModu ac -Olcum kapat
    Require ($LASTEXITCODE -eq 0) 'upgrade'
    $check=[IO.File]::ReadAllLines($ini)
    foreach ($row in @('LemmyGameTest=true','LogFileName=OptiScaler.log','SingleFile=true','LogAsync=false')) {
        Require ($check -contains $row) "test setup $row"
    }
    Installed $dir $core 'true' 0
    Require ((Settings $ini) -ceq $settings) 'SDR settings changed'
    Run-Batch GERI-AL.bat $file
    Require ((Snapshot $game) -ceq $snapshot) 'SDR rollback differs'
    Run-Batch KUR.bat $file 'ac'
    Run-Batch KALDIR.bat $file
    Require ((Snapshot $game) -ceq $before) 'SDR uninstall differs'
    Write-Host "PASS $bits SDR + edge -> blind trial, exact settings, byte rollback and full removal"

    & "$Work\previous\KUR.bat" -Exe $file -Sessiz -TestModu ac
    Require ($LASTEXITCODE -eq 0 -and (Digest $core) -eq 'ccbd5bb88e9462d5b124d5d1850d6f17e7a3c3397216e42dc518c08f80cb9929') 'previous trial core'
    # Exercise the key spacing written on game exit and the automatic XeFG multiplier.
    $custom=[IO.File]::ReadAllText($ini).Replace('InterpolationCount=auto','InterpolationCount = auto').Replace('LemmyGameTest=true','LemmyGameTest = false').Replace('LemmyPassiveSdr=true','LemmyPassiveSdr = false')
    Require ($custom.Contains('InterpolationCount = auto')) 'missing automatic interpolation key'
    [IO.File]::WriteAllText($ini,$custom)
    $snapshot=Snapshot $game
    & "$pkg\KUR.bat" -Exe $file -Sessiz -TestModu ac
    Require ($LASTEXITCODE -eq 0) 'same version upgrade'
    Installed $dir $core 'true' 0
    $check=[IO.File]::ReadAllLines($ini)
    Require ($check -contains 'InterpolationCount = auto' -and $check -contains 'LemmyGameTest=true') 'trial or auto changed'
    Require (@($check -match '^LemmyGameTest\s*=').Count -eq 1 -and @($check -match '^LemmyPassiveSdr\s*=').Count -eq 1) 'duplicate test switches'
    Run-Batch GERI-AL.bat $file
    Require ((Snapshot $game) -ceq $snapshot) 'previous trial rollback differs'
    Run-Batch KALDIR.bat $file
    Require ((Snapshot $game) -ceq $before) 'previous trial uninstall differs'
    Write-Host "PASS $bits previous 2.1.3 -> corrected trial, auto count, spaced keys, rollback and removal"

    & "$Work\recent\KUR.bat" -Exe $file -Sessiz -TestModu ac
    Require ($LASTEXITCODE -eq 0 -and (Digest $core) -eq '3f1892da74c56686c1b0036bbbe821d6dd8a767d93feb5836ea4f0713293d77b') 'recent core'
    $snapshot=Snapshot $game
    $settings=Settings $ini
    Run-Batch KUR.bat $file 'kapat'
    Installed $dir $core 'false' 0
    Require ((Settings $ini) -ceq $settings) 'settings changed on upgrade from recent core'
    Require (([IO.File]::ReadAllLines($ini)) -contains 'LemmyGameTest=false') 'old trial survived normal install'
    Run-Batch GERI-AL.bat $file
    Require ((Snapshot $game) -ceq $snapshot) 'recent version rollback differs'
    Run-Batch KALDIR.bat $file
    Require ((Snapshot $game) -ceq $before) 'recent uninstall differs'
    Write-Host "PASS $bits recent 2.1.3 -> normal use, disabled test, settings, byte rollback and removal"

    $source=Join-Path $payload 'OptiScaler.ini'
    $saved=[IO.File]::ReadAllBytes($source)
    try {
        [IO.File]::AppendAllText($source,"; integrity sentinel")
        Run-Batch KUR.bat $file '' $true
        Require ((Snapshot $game) -ceq $before) 'damaged package wrote game files'
    } finally { [IO.File]::WriteAllBytes($source,$saved) }
    Write-Host "PASS $bits damaged package rejected, game untouched"

}
Add-Type -AssemblyName System.IO.Compression.FileSystem
function Collect([string]$answer,[string]$name) {
    $desktop=Join-Path $Work "Desktop $name"
    $result=Join-Path $Work "Result $name"
    & "$pkg\Test-Sonucunu-Topla.bat" -Masaustu $desktop -Kapat $answer
    Require ($LASTEXITCODE -eq 0) 'collector'
    $z=@(Get-ChildItem -LiteralPath $desktop -Filter 'Lemmylevni-Test-Sonucu-*.zip')
    Require ($z.Count -eq 1) 'no result ZIP'
    [IO.Compression.ZipFile]::ExtractToDirectory($z[0].FullName,$result)
    Require (Test-Path "$result\Toplama.txt") 'missing collection record'
}
$game=Join-Path $Work 'Users\TrialUser\WaW game'
$file=Clean-Exe $game $true
$dir=Join-Path $game 'OptiScaler64'
$ini=Join-Path $dir 'OptiScaler.ini'
& "$pkg\KUR.bat" -Exe $file -Sessiz -TestModu ac
Require ($LASTEXITCODE -eq 0) 'test reinstallation'
$before=Digest $ini
Collect H 'empty'
Require ((Digest $ini) -ceq $before) 'negative answer'
$log="$dir\OptiScaler.log"
$dump="$game\CoDWaW-2.dmp"
[IO.File]::WriteAllLines($log,@('LemmyTest begin sid=12 part=1 mode=A C:\Users\TrialUser\folder','LemmyTest begin sid=14 part=1 mode=D C:/Users/TrialUser/path'))
[IO.File]::WriteAllText("$game\OptiScaler_1.log",'C:\\Users\\TrialUser\\logs')
[IO.File]::WriteAllText("$game\private.log",'excluded')
[byte[]]$bytes=[Text.Encoding]::ASCII.GetBytes('MDMP C:\Users\TrialUser\file'+[char]0)+[Text.Encoding]::Unicode.GetBytes('C:\Users\TrialUser\file')
[IO.File]::WriteAllBytes($dump,$bytes)
Collect E 'full'
$res=Join-Path $Work 'Result full'
foreach ($name in @('OptiScaler.log','OptiScaler.ini','Kurulum.tsv','Kurulum.json','Cokme-1.dmp')) {
    Require (Test-Path "$res\$name") "missing $name"
}
Require (([IO.File]::ReadAllText("$res\Kurulum.json")|ConvertFrom-Json).version -eq '2.1.3') 'broken JSON'
Require (([IO.File]::ReadAllText("$res\OptiScaler.log") -split 'LemmyTest').Length -eq 3) 'multiple sessions'
Require ((Get-Item -LiteralPath "$res\Cokme-1.dmp").Length -eq $bytes.Length) 'dump size'
Require (@(Get-ChildItem -LiteralPath $res -Recurse -Filter '*.log').Count -eq 2) 'log scope'
foreach ($item in (Get-ChildItem -LiteralPath $res -File -Recurse)) {
    $raw=[Text.Encoding]::ASCII.GetString([IO.File]::ReadAllBytes($item.FullName)).Replace([string][char]0,'')
    Require ($raw -notmatch 'TrialUser') "unmasked $($item.Name)"
}
foreach ($key in @('LemmyGameTest','LemmyPassiveSdr')) {
    Require (([IO.File]::ReadAllLines("$res\OptiScaler.ini")) -contains "$key=true") 'snapshot before disable'
    Require (([IO.File]::ReadAllLines($ini)) -contains "$key=false") 'turn off'
}
[IO.File]::Move($ini,$ini+'.hold')
Collect E 'no-ini'
[IO.File]::Move($ini+'.hold',$ini)
[IO.File]::Move("$payload\Kurulum.json","$payload\Kurulum.saved")
Collect E 'no-record'
Run-Batch GERI-AL.bat $file
Require (-not (Test-Path $ini)) 'undo after collector'
Write-Host 'PASS PowerShell 5.1 collector, repeated sessions, text and binary profile redaction, missing log/INI/record, E/H'
