# Run the actual .bat entry points from the extracted release ZIP on Windows.
param([string]$Work=$env:RUNNER_TEMP,[switch]$Edge)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$pkg=Join-Path $Work 'test package'
$payload=Join-Path $pkg 'Paket'
$old=Join-Path $Work 'old'
$newSha='b53b7a662b23e8bf3f4f4ad698d8664f80003119533ff90c0ab1537dfcbc2101'
$todaySha=$newSha
if ($Edge) {
    $newSha=(Get-FileHash -LiteralPath "$Work\build\x64\Release\a\OptiScaler.dll" -Algorithm SHA256).Hash
    if ($newSha -eq $todaySha) { throw 'missing new core' }
}
$oldSha='ed5de6b47f59eb39c91419a659904152180b8e92cc2fa057cc2ed6e0cbbc804d'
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
    return (([IO.File]::ReadAllLines($file) | Where-Object { $_ -notmatch '^(LemmyPassiveSdr|LogToFile|LogLevel)=' }) -join '|')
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
    $lines = [IO.File]::ReadAllLines("$dir\OptiScaler.ini")
    foreach ($key in @('Dither','GuardTemporal','GuardShadow','GuardHalo','GuardFine')) {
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

    if ($Edge) {
        $game=Join-Path $Work "SDR game $bits"
        $file=Clean-Exe $game $x86
        $clean=Snapshot $game
        $dir=if ($x86) { "$game\OptiScaler64" } else { $game }
        $core=if ($x86) { "$dir\OptiScaler.dll" } else { "$game\$proxy" }
        & "$Work\today\KUR.bat" -Exe $file -Sessiz -Olcum kapat
        Require ($LASTEXITCODE -eq 0 -and (Digest $core) -eq $todaySha) 'SDR baseline install'
        $ini="$dir\OptiScaler.ini"
        $custom=[IO.File]::ReadAllText($ini).Replace('ForceVsync=auto','ForceVsync=true').Replace('LowLatencyInput=auto','LowLatencyInput=false').Replace('InterpolationCount=auto','InterpolationCount=2')
        [IO.File]::WriteAllText($ini,$custom+[Environment]::NewLine+"[UserSettings]"+[Environment]::NewLine+"Queue=3")
        $snapshot=Snapshot $game
        $settings=Settings $ini
        Run-Batch KUR.bat $file 'ac'
        Installed $dir $core 'true' 0
        Require ((Settings $ini) -ceq $settings) 'SDR settings changed'
        Run-Batch GERI-AL.bat $file
        Require ((Snapshot $game) -ceq $snapshot) 'SDR rollback differs'
        Run-Batch KUR.bat $file 'ac'
        Run-Batch KALDIR.bat $file
        Require ((Snapshot $game) -ceq $clean) 'SDR uninstall differs'
        Write-Host "PASS $bits today SDR -> edge, exact settings, byte rollback and full removal"
    }

    $game=Join-Path $Work "Existing game $bits"
    $file=Clean-Exe $game $x86
    $dir=if ($x86) { "$game\OptiScaler64" } else { $game }
    $core=if ($x86) { "$dir\OptiScaler.dll" } else { "$game\$proxy" }
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$old\Kur.ps1" -OyunKlasoru $game -Exe $file -Motor mochizuki -Api d3d9 -Sessiz
    Require ($LASTEXITCODE -eq 0) 'original 93a4820 installation'
    Require ((Digest $core) -eq $oldSha) "prior core $core"
    $ini="$dir\OptiScaler.ini"
    $original=[IO.File]::ReadAllText($ini).Replace('LegacyFlowEngine=0','LegacyFlowEngine=1').Replace('ForceVsync=auto','ForceVsync=false').Replace('LowLatencyInput=auto','LowLatencyInput=true').Replace('Multiplier=auto','Multiplier=3').Replace('LogLevel=2','LogLevel=4').Replace('LogToFile=true','LogToFile=false')
    [IO.File]::WriteAllText($ini,$original+[Environment]::NewLine+"[UserSettings]"+[Environment]::NewLine+"KeepMe=custom")
    [IO.File]::WriteAllText("$game\personal.dat",'personal')
    $settings=Settings $ini
    $before=Snapshot $game
    Run-Batch KUR.bat $file 'ac'
    Installed $dir $core 'true' 1
    Require ((Settings $ini) -ceq $settings) 'unrelated INI changes'
    $first=Digest $ini
    if ($x86) {
        Run-Batch KUR.bat $file 'kapat'
        Installed $dir $core 'false' 1
        Run-Batch GERI-AL.bat $file
        Require ((Digest $ini) -eq $first) 'second rollback'
    }
    Run-Batch GERI-AL.bat $file
    Require ((Snapshot $game) -ceq $before) 'rollback differs from original install'
    Write-Host "PASS $bits upgrade 93a4820 -> test core, logging on, F5 preserved, settings preserved, exact rollback"
    Run-Batch KUR.bat $file 'ac'
    Run-Batch KALDIR.bat $file
    Require (-not (Test-Path "$game\$proxy") -and -not (Test-Path $core)) 'older core still active'
    Require ([IO.File]::ReadAllText("$game\personal.dat") -ceq 'personal') 'foreign file'
    Write-Host "PASS $bits uninstall after upgrade, personal file preserved"
}
$game=Join-Path $Work 'Negative cases'
$file=Clean-Exe $game $true
[IO.File]::WriteAllText("$game\d3d9.dll",'foreign')
$before=Snapshot $game
Run-Batch KUR.bat $file '' $true
Require ((Snapshot $game) -ceq $before) 'foreign proxy overwritten'
[IO.File]::Delete("$game\d3d9.dll")
$before=Snapshot $game
[IO.File]::AppendAllText("$payload\dlssnr-amd\dlssnr-small.bin",'corruption')
Run-Batch KUR.bat $file '' $true
Require ((Snapshot $game) -ceq $before) 'corrupt model accepted'
Write-Host 'PASS foreign proxy and corrupt model rejected before writing'

# End with a real successful BAT call, so Actions cannot inherit the expected
# nonzero native exit status from the deliberate corruption case.
[IO.File]::Copy("$old\dlssnr-amd\dlssnr-small.bin","$payload\dlssnr-amd\dlssnr-small.bin",$true)
Require ((Digest "$payload\dlssnr-amd\dlssnr-small.bin") -eq $small) 'restore test copy'
Run-Batch KUR.bat $file 'ac'
Installed "$game\OptiScaler64" "$game\OptiScaler64\OptiScaler.dll" 'true' 0
Run-Batch GERI-AL.bat $file
Require ((Snapshot $game) -ceq $before) 'fresh rollback after repair'
Write-Host 'PASS recovered package, clean World at War layout, SDR enabled, FidelityFX and exact rollback'
exit 0
