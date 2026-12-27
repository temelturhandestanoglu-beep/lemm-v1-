# Run actual workers in disposable processes. Crash points are inserted in test copies only.
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$base = Join-Path ([IO.Path]::GetTempPath()) ('installer221-' + [guid]::NewGuid().ToString('N'))
$worker = Join-Path $base 'source/workers'
$game = Join-Path $base 'game [221]'
$source = Join-Path $base 'source'
$exe = (Get-Process -Id $PID).Path
function Put([string]$path, [string]$data) {
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($path))
    [IO.File]::WriteAllText($path,$data)
}
function Expect([string]$path, [string]$value) {
    if (![IO.File]::Exists($path) -or [IO.File]::ReadAllText($path) -cne $value) { throw "Wrong contents: $path" }
}
function Run([string]$name, [string[]]$argv, [switch]$Reject) {
    $ErrorActionPreference = 'Continue'
    $log = & $exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File (Join-Path $worker $name) @argv 2>&1
    if (($LASTEXITCODE -eq 0) -eq [bool]$Reject) { throw "$name exited $LASTEXITCODE $log" }
    if ($Reject -and "$log" -match 'ParameterBinding|ParserError|NamedParameterNotFound') { throw "$log" }
}
function Break-Worker([string]$file, [string]$after) {
    $path = Join-Path $worker $file
    $s = [IO.File]::ReadAllText($path)
    if (!$s.Contains($after)) { throw "Crash point missing: $after" }
    [IO.File]::WriteAllText($path,$s.Replace($after, $after + '; [Diagnostics.Process]::GetCurrentProcess().Kill()'),[Text.UTF8Encoding]::new($true))
}
try {
    [void][IO.Directory]::CreateDirectory($worker)
    [void][IO.Directory]::CreateDirectory($game)
    $install = 'install-amd-presr.ps1'
    $remove = 'uninstall-amd-presr.ps1'
    $common = @('-GameDir',$game,'-NonInteractive','-NoPause')
    $setup = $common + @('-Root',$source)
    foreach ($file in $install,$remove) { Copy-Item -LiteralPath (Join-Path $root "tools/$file") -Destination $worker }
    foreach ($file in 'Kaldir.ps1','Recovery.ps1') {
        $path = Join-Path $root "lemmylevni/$file"
        if ([IO.File]::Exists($path)) { Copy-Item -LiteralPath $path -Destination $worker }
    }
    Put (Join-Path $worker 'resume.ps1') @'
param($Game)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Recovery.ps1')
Open-LmRecovery $Game
Close-LmRecovery
'@
    Put (Join-Path $source 'OptiScaler.dll') 'proxy'
    Put (Join-Path $source 'OptiScaler.ini') "[DlssNr]`nNrBackend=mochizuki"
    Put (Join-Path $source 'dlssnr-amd/model.bin') 'data'
    $dll = Join-Path $game 'MochizukiNrRuntime.dll'
    Put (Join-Path $source 'MochizukiNrRuntime.dll') 'new'
    Put $dll 'original'
    Break-Worker $install 'Install-MochizukiFile $mzDll ''MochizukiNrRuntime.dll'''
    Run $install $setup -Reject
    Expect $dll 'new'
    Run $remove $common
    Expect $dll 'original'
    if ([IO.File]::Exists((Join-Path $game 'OptiScaler.ini'))) { throw 'New settings survived interrupted install' }
    Write-Host 'PASS interrupted install before the ownership manifest'

    # Simulate the journal volume running out of space mid-intent, after a prior INI change.
    $recovery = Join-Path $worker 'Recovery.ps1'
    $original = [IO.File]::ReadAllText($recovery)
    $write = '$lmTx.Stream.Write($bytes,0,$bytes.Length)'
    if (!$original.Contains($write)) { throw 'Journal write point missing' }
    $injected = @'
if ($Data -like '*|MochizukiNrRuntime.dll') {
    $lmTx.Stream.Write($bytes,0,9)
    throw [IO.IOException]::new('injected partial journal write')
}
'@
    [IO.File]::WriteAllText($recovery,$original.Replace($write,$injected + [Environment]::NewLine + $write),[Text.UTF8Encoding]::new($true))
    Copy-Item -LiteralPath (Join-Path $root "tools/$install") -Destination $worker -Force
    Run $install $setup -Reject
    Expect $dll 'original'
    if ([IO.File]::Exists((Join-Path $game 'OptiScaler.ini')) -or [IO.Directory]::Exists((Join-Path $game '.Lemmylevni-txn'))) {
        throw 'A partial journal write stranded an earlier change'
    }
    Copy-Item -LiteralPath (Join-Path $root 'lemmylevni/Recovery.ps1') -Destination $worker -Force
    Write-Host 'PASS injected partial journal write'

    # Replace the previously installed proxy, write the marker, then crash.
    Run $install $setup
    $mark = Join-Path $game 'amd-presr-install.txt'
    $proxy = Join-Path $game 'dxgi.dll'
    $stage = Join-Path $game '.Lemmylevni-txn'
    $oldMarker = [IO.File]::ReadAllText($mark)
    Put (Join-Path $source 'OptiScaler.dll') 'proxy2'
    Put (Join-Path $source 'MochizukiNrRuntime.dll') 'upgraded'
    Break-Worker $install 'Install-One (Join-Path $release ''OptiScaler.dll'') $Proxy $proxyPin'
    Run $install $setup -Reject
    Expect $proxy 'proxy2'
    Expect $dll 'upgraded'
    # A user change after the crash blocks the whole recovery before touching any other file.
    Put $dll 'external'
    Run 'resume.ps1' @($game) -Reject
    Expect $dll 'external'
    Expect $proxy 'proxy2'
    Put $dll 'upgraded'
    $bad = Join-Path $stage 'unrelated.old'
    Put $bad 'untouched'
    Run 'resume.ps1' @($game) -Reject
    Expect $bad 'untouched'
    [IO.File]::Delete($bad)
    $prev = @(Get-ChildItem -LiteralPath $stage -Filter '*.old' -File | Where-Object { [IO.File]::ReadAllText($_.FullName) -ceq 'new' })
    if ($prev.Count -ne 1) { throw 'Expected the old runtime in quarantine' }
    Put $prev[0].FullName 'damaged'
    Run 'resume.ps1' @($game) -Reject
    Expect $dll 'upgraded'
    Expect $proxy 'proxy2'
    Put $prev[0].FullName 'new'
    # Corrupted state must be rejected before the first write.
    . (Join-Path $worker 'Recovery.ps1')
    $key = Get-LmDigest $game.ToUpperInvariant()
    $journal = [IO.Path]::Combine([Environment]::GetFolderPath('LocalApplicationData'),'Lemmylevni','Transactions',"$key.undo")
    $saved = [IO.File]::ReadAllBytes($journal)
    try {
        [IO.File]::AppendAllText($journal,'truncated')
        Run 'resume.ps1' @($game) -Reject
        Expect $dll 'upgraded'
        Expect $proxy 'proxy2'
    } finally { [IO.File]::WriteAllBytes($journal,$saved) }
    # Interrupt the recovery itself after restoring exactly one replaced file.
    Break-Worker 'Recovery.ps1' '[IO.File]::Replace($row.Slot,$path,[System.Management.Automation.Language.NullString]::Value)'
    Run 'resume.ps1' @($game) -Reject
    Expect $mark $oldMarker
    Expect $dll 'upgraded'
    Copy-Item -LiteralPath (Join-Path $root 'lemmylevni/Recovery.ps1') -Destination $worker -Force
    Run 'resume.ps1' @($game)
    Run 'resume.ps1' @($game)
    Expect $dll 'new'
    Expect $proxy 'proxy'
    Expect $mark $oldMarker
    if ([IO.Directory]::Exists($stage)) { throw 'Recovery left temporary files' }
    Write-Host 'PASS update rollback, retained edits, unknown stage entry, damaged backup, idempotent restart'

    # Interrupt x64 removal on the first moved file.
    Break-Worker $remove 'Set-LmTarget $path -Remove -Expected $plannedHashes[$path]'
    Run $remove $common -Reject
    if ([IO.File]::Exists($proxy)) { throw 'Removal never started' }
    Run 'resume.ps1' @($game)
    Expect $proxy 'proxy'
    Expect $dll 'new'
    Expect $mark $oldMarker
    Copy-Item -LiteralPath (Join-Path $root "tools/$remove") -Destination $worker -Force
    # Now stop between the durable commit and its cleanup.
    Break-Worker 'Recovery.ps1' '[IO.File]::Move($lmTx.Log,$lmTx.Done)'
    Run $remove $common -Reject
    if ([IO.File]::Exists($mark) -or ![IO.Directory]::Exists($stage)) { throw 'Committed cleanup not interrupted' }
    Copy-Item -LiteralPath (Join-Path $root 'lemmylevni/Recovery.ps1') -Destination $worker -Force
    $done = [IO.Path]::ChangeExtension($journal,'done')
    $saved = [IO.File]::ReadAllBytes($done)
    $retained = @(Get-ChildItem -LiteralPath $stage -Force -File)
    if (!$retained.Count) { throw 'Expected pending cleanup' }
    try {
        [IO.File]::AppendAllText($done,'damaged')
        Run 'resume.ps1' @($game) -Reject
        if (![IO.File]::Exists($retained[0].FullName)) { throw 'Corrupt commit discarded retained files' }
    } finally { [IO.File]::WriteAllBytes($done,$saved) }
    $first = $retained[0].FullName
    $old = [IO.File]::ReadAllBytes($first)
    try {
        Put $first 'external edit'
        Run 'resume.ps1' @($game) -Reject
        Expect $first 'external edit'
    } finally { [IO.File]::WriteAllBytes($first,$old) }
    Run 'resume.ps1' @($game)
    if ([IO.File]::Exists($proxy) -or [IO.File]::Exists($mark) -or [IO.Directory]::Exists($stage)) {
        throw 'A completed uninstall must never be undone'
    }
    Write-Host 'PASS interrupted x64 removal before and after commit'

    $foreignBackup = Join-Path $game 'backup-amd-presr-personal/keep.txt'
    Put $foreignBackup 'other data'
    $unrelated = Join-Path $game 'winmm.dll'
    Put $unrelated 'game library'
    $foreignHash = (Get-FileHash -LiteralPath $unrelated).Hash
    Put $mark "project=OptiScaler AMD pre-SR`narchitecture=x64`nproxy=dxgi.dll`nproxy=winmm.dll`nproxy_sha256=$foreignHash"
    Run $remove ($common + @('-RemoveBackups'))
    Expect $unrelated 'game library'
    Expect $foreignBackup 'other data'
    Write-Host 'PASS ambiguous modern marker and unrelated backup prefix'

    # Tiny x86 package. Only the model pins and index in this test copy are replaced.
    $x86 = Join-Path $base 'x86-game'
    $marker = Join-Path $x86 'OptiScaler64/Lemmylevni-kurulum.txt'
    $bridge = Join-Path $x86 'd3d9.dll'
    $hostDll = Join-Path $x86 'OptiScaler64/OptiScaler.dll'
    $cfg = Join-Path $x86 'OptiScaler64/OptiScaler.ini'
    $cli = @('-OyunKlasoru',$x86,'-Exe','game.exe','-Api','d3d9','-Islem','Kur','-Sessiz')
    [void][IO.Directory]::CreateDirectory($x86)
    $pe = [byte[]]::new(192)
    $pe[60] = 128
    $pe[128] = 80
    $pe[129] = 69
    $pe[132] = 76
    $pe[133] = 1
    [IO.File]::WriteAllBytes((Join-Path $x86 'game.exe'),$pe)
    foreach ($rel in 'x86/d3d9.dll','x86/dxgi.dll','x86/opengl32.dll','x86/OptiScalerDx9Host.exe',
        'dlssnr-amd/shaders/frame-reuse/guides.spv','dlssnr-amd/dlssnr-small.bin','dlssnr-amd/dlssnr.bin','OptiScaler/libxess.dll') {
        Put (Join-Path $source $rel) 'tiny'
    }
    Put (Join-Path $worker 'NrCopies.ps1') 'param($PackageRoot)'
    $tiny = (Get-FileHash -LiteralPath (Join-Path $source 'dlssnr-amd/dlssnr.bin')).Hash
    $control = [IO.File]::ReadAllText((Join-Path $root 'lemmylevni/Kur.ps1'))
    $repair = [IO.File]::ReadAllText((Join-Path $root 'lemmylevni/ONAR.ps1'))
    foreach ($pin in '2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd','7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33') {
        if (!$control.Contains($pin)) { throw 'Unexpected model pin' }
        $control = $control.Replace($pin,$tiny)
        $repair = $repair.Replace($pin,$tiny)
    }
    $controller = Join-Path $worker 'Kur.ps1'
    [IO.File]::WriteAllText($controller,$control,[Text.UTF8Encoding]::new($true))
    Break-Worker 'Kur.ps1' 'Kopyala (Join-Path $paket "x86\$kopru") $kopru'
    Run 'Kur.ps1' $cli -Reject
    Expect $bridge 'tiny'
    Expect $hostDll 'proxy2'
    if ([IO.File]::Exists($marker)) { throw 'x86 crash point missed' }
    # Enter the real controller again with a missing EXE. Recovery must run before EXE validation.
    [IO.File]::WriteAllText($controller,$control,[Text.UTF8Encoding]::new($true))
    Run 'Kur.ps1' @('-OyunKlasoru',$x86,'-Exe','missing.exe','-Sessiz') -Reject
    foreach ($path in $bridge,$cfg,$marker,$hostDll) {
        if ([IO.File]::Exists($path)) { throw "x86 install recovery failed: $path" }
    }
    Run 'Kur.ps1' $cli
    Expect $bridge 'tiny'
    # An already selected backend is a no-op, including user comments and mixed line endings.
    $custom = "[DlssNr]`nNrBackend = mochizuki  # keep this`r`n[Custom]`nStrength=2.00"
    Put $cfg $custom
    $digest = (Get-FileHash -LiteralPath $cfg).Hash
    Run 'Kur.ps1' $cli
    Expect $cfg $custom
    if ((Get-FileHash -LiteralPath $cfg).Hash -ne $digest) { throw 'Profile encoding changed' }
    $record = [IO.File]::ReadAllText($marker)
    Put $cfg 'user settings'
    Put (Join-Path $source 'OptiScaler.dll') 'proxy3'
    Break-Worker 'Kur.ps1' 'DosyaYaz $kayit { param($yol) [IO.File]::WriteAllLines($yol, $icerik, [Text.UTF8Encoding]::new($false)) }'
    Run 'Kur.ps1' $cli -Reject
    Expect $hostDll 'proxy3'
    Run 'resume.ps1' @($x86)
    Expect $hostDll 'proxy2'
    Expect $marker $record
    Expect $cfg 'user settings'
    Break-Worker 'Kaldir.ps1' 'Set-LmTarget $kayit -Remove -Expected $kayitOzeti'
    Run 'Kaldir.ps1' @('-OyunKlasoru',$x86,'-Sessiz') -Reject
    if ([IO.File]::Exists($marker) -or [IO.File]::Exists($bridge)) { throw 'x86 uninstall crash point missed' }
    Run 'resume.ps1' @($x86)
    Expect $bridge 'tiny'
    Expect $hostDll 'proxy2'
    Expect $marker $record
    Expect $cfg 'user settings'
    Write-Host 'PASS x86 install and upgrade, multiple INI writes, interrupted uninstall, marker and custom settings'

    [IO.File]::WriteAllText($controller,$control,[Text.UTF8Encoding]::new($true))
    Copy-Item -LiteralPath (Join-Path $root 'lemmylevni/Kaldir.ps1') -Destination $worker -Force
    $repairPath = Join-Path $worker 'ONAR.ps1'
    Put $repairPath $repair
    $model = Join-Path $x86 'OptiScaler64/dlssnr-amd/dlssnr.bin'
    $cache = Join-Path $x86 'OptiScaler64/dlssnr-amd/aco-cache/r4-small.nrb'
    Put $model 'damaged'
    Put $cache 'damaged cache'
    Open-LmRecovery $x86
    try { Run 'ONAR.ps1' @('-GamePath',$x86) -Reject }
    finally { Close-LmRecovery }
    Expect $model 'damaged'
    Expect $cache 'damaged cache'
    Break-Worker 'ONAR.ps1' 'Write-Host "Kuruldu ve dogrulandi: $name"'
    Run 'ONAR.ps1' @('-GamePath',$x86) -Reject
    Expect $model 'tiny'
    Run 'resume.ps1' @($x86)
    Expect $model 'damaged'
    Put $repairPath $repair
    $held = [IO.File]::Open($cache,'Open','ReadWrite','None')
    try { Run 'ONAR.ps1' @('-GamePath',$x86) -Reject }
    finally { $held.Dispose() }
    Expect $model 'damaged'
    Expect $cache 'damaged cache'
    Break-Worker 'ONAR.ps1' 'Set-LmTarget $cached -Remove -Expected $digest'
    Run 'ONAR.ps1' @('-GamePath',$x86) -Reject
    if ([IO.File]::Exists($cache)) { throw 'Cache crash point missed' }
    Run 'resume.ps1' @($x86)
    Expect $model 'damaged'
    Expect $cache 'damaged cache'
    if (@(Get-ChildItem -LiteralPath $x86 -Recurse -Filter '*.invalid-*').Count) { throw 'Orphaned quarantine copy' }
    Put $repairPath $repair
    try {
        Put $marker 'ini=korundu'
        Run 'ONAR.ps1' @('-GamePath',$x86) -Reject
        Expect $model 'damaged'
    } finally { Put $marker $record }
    Run 'ONAR.ps1' @('-GamePath',$x86)
    Expect $model 'tiny'
    $savedModels = @(Get-ChildItem -LiteralPath $x86 -File -Filter 'Lemmylevni-dlssnr.bin.invalid-*')
    if ($savedModels.Count -ne 1) { throw 'Expected one retained model' }
    Expect $savedModels[0].FullName 'damaged'
    if ([IO.File]::Exists($cache)) { throw 'Broken cache not quarantined' }
    Write-Host 'PASS repair lock, killed model repair, rollback on locked cache, retry'

    Put $hostDll 'game replacement'
    Run 'Kur.ps1' $cli
    Expect $hostDll 'proxy3'
    $removalArgs = @('-OyunKlasoru',$x86,'-Sessiz')
    $backup = @(Get-ChildItem -LiteralPath $x86 -Directory -Filter 'Lemmylevni-yedek-*' |
        ForEach-Object { Join-Path $_.FullName 'OptiScaler64/OptiScaler.dll' } |
        Where-Object { [IO.File]::Exists($_) -and [IO.File]::ReadAllText($_) -ceq 'game replacement' })
    if ($backup.Count -ne 1) { throw 'User backup missing' }
    Put $backup[0] 'changed after upgrade'
    Run 'Kaldir.ps1' $removalArgs -Reject
    Expect $hostDll 'proxy3'
    Expect $bridge 'tiny'
    Put $backup[0] 'game replacement'
    Run 'Kaldir.ps1' $removalArgs
    Expect $hostDll 'game replacement'
    Write-Host 'PASS x86 upgrade and removal restore a changed game file'

} finally {
    if ([IO.Directory]::Exists($base)) { Remove-Item -LiteralPath $base -Recurse -Force }
}
