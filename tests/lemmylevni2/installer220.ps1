# Source-only maintenance tests. No game, distribution, model download or administrator rights.
param([ValidateRange(1,100)][int]$Iterations = 20)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$root=(Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$exe=(Get-Process -Id $PID).Path
$base=Join-Path ([IO.Path]::GetTempPath()) ('installer220-'+[guid]::NewGuid().ToString('N'))
$worker=Join-Path $root 'tools/install-amd-presr.ps1'
$remove=Join-Path $root 'tools/uninstall-amd-presr.ps1'
$repair=Join-Path $root 'lemmylevni/ONAR.ps1'
$control=Join-Path $root 'lemmylevni/Kur.ps1'
$payload=Join-Path $base 'sources'
$links = [Collections.Generic.List[string]]::new()
function LinkFolder([string]$path, [string]$target) {
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($path))
    [void][IO.Directory]::CreateDirectory($target)
    $kind = if ($env:OS -eq 'Windows_NT') { 'Junction' } else { 'SymbolicLink' }
    [void](New-Item -ItemType $kind -Path $path -Target $target)
    $links.Add($path)
}
function Put([string]$file, [string]$data) {
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($file))
    [IO.File]::WriteAllText($file,$data)
}
function Assert-Contents([string]$file, [string]$data) {
    if (![IO.File]::Exists($file) -or [IO.File]::ReadAllText($file) -cne $data) { throw "Missing or changed: $file" }
}
function Absent([string]$file) { if(Test-Path -LiteralPath $file){ throw "Unexpected: $file" } }
function Run([string]$script, [string[]]$argv, [switch]$Reject) {
    # PS 5.1 wraps native stderr as an ErrorRecord, including intentional failures.
    $ErrorActionPreference='Continue'
    $log=& $exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $script @argv 2>&1
    if (($LASTEXITCODE -eq 0) -eq [bool]$Reject) { throw "$script $argv exited $LASTEXITCODE $log" }
    if ($Reject -and "$log" -match 'ParameterBinding|ParserError|NamedParameterNotFound') { throw "$log" }
}
function Install([string]$game, [string[]]$extra=@(), [switch]$Reject) {
    Run $worker (@('-GameDir',$game,'-Root',$payload,'-NonInteractive','-NoPause') + $extra) -Reject:$Reject
}
function Uninstall([string]$game) {
    Run $remove @('-GameDir',$game,'-NonInteractive','-NoPause')
}
try {
    Put (Join-Path $payload 'OptiScaler.ini') "[DlssNr]`nNrBackend=mochizuki"
    Put (Join-Path $payload 'MochizukiNrRuntime.dll') 'runtime'
    Put (Join-Path $payload 'dlssnr-amd/dlssnr.bin') 'model'
    Put (Join-Path $payload 'OpenSrRuntime.dll') 'srruntime'
    Put (Join-Path $payload 'opensr/runtime.spv') 'shader'
    $proxy=Join-Path $payload 'OptiScaler.dll'
    Add-Type -TypeDefinition 'using System.Reflection; [assembly: AssemblyProduct("OptiScaler")] public class Proxy220 { }' -OutputAssembly $proxy -OutputType Library
    $linkedGame=Join-Path $base 'linked'
    $linked=Join-Path $linkedGame 'dlssnr-amd'
    $external=Join-Path $base 'outside'
    LinkFolder $linked $external
    Install $linkedGame -Reject
    Absent (Join-Path $external 'dlssnr.bin')
    Absent (Join-Path $linkedGame 'dxgi.dll')
    Absent (Join-Path $linkedGame 'MochizukiNrRuntime.dll')
    $foreignEmpty=Join-Path $external 'empty'
    [void][IO.Directory]::CreateDirectory($foreignEmpty)
    $root32=Join-Path $base 'clean32'
    $host32=Join-Path $root32 'OptiScaler64'
    LinkFolder (Join-Path $host32 'unrelated') $external
    Put (Join-Path $host32 'Lemmylevni-kurulum.txt') 'ini=korundu'
    Run (Join-Path $root 'lemmylevni/Kaldir.ps1') @('-OyunKlasoru',$root32,'-Sessiz')
    if (![IO.Directory]::Exists($foreignEmpty)) { throw 'Cleanup followed a linked directory' }
    Write-Host 'PASS linked destination refused and unrelated directories preserved'

    $game=Join-Path $base 'edited'
    [void][IO.Directory]::CreateDirectory($game)
    Install $game
    $ini=Join-Path $game 'OptiScaler.ini'
    $marker=Join-Path $game 'amd-presr-install.txt'
    $other=Join-Path $game 'winmm.dll'
    $owned=Join-Path $game 'dxgi.dll'
    $log=Join-Path $game 'OptiScaler.log.3'
    $stored=Join-Path $game '_storage_/amd-presr-install.txt'
    Put $ini "[DlssNr]`nNrBackend=mochizuki`n[User]`nValue=1"
    Put $log 'keep'
    Put $stored 'independent'
    [IO.File]::Copy($proxy,$other)
    [IO.File]::AppendAllText($owned,'user version')
    $changed=(Get-FileHash -LiteralPath $owned).Hash
    Uninstall $game
    Assert-Contents $ini "[DlssNr]`nNrBackend=mochizuki`n[User]`nValue=1"
    Assert-Contents $log 'keep'
    Assert-Contents $stored 'independent'
    if (!(Test-Path -LiteralPath $other) -or (Get-FileHash -LiteralPath $owned).Hash -ne $changed) { throw 'Foreign OptiScaler removed' }
    Absent $marker
    Write-Host 'PASS edited INI, same-product DLLs, independent storage, logs'

    Put $marker "project=OptiScaler AMD pre-SR`nproxy=dxgi.dll`nini=created"
    Uninstall $game
    Absent $owned
    Absent $marker
    Assert-Contents $ini "[DlssNr]`nNrBackend=mochizuki`n[User]`nValue=1"
    if ((Get-FileHash -LiteralPath $other).Hash -ne (Get-FileHash -LiteralPath $proxy).Hash) { throw 'Unlisted proxy changed' }
    Write-Host 'PASS legacy x64 removes only the named OptiScaler proxy and preserves user INI'

    $game64=Join-Path $base 'legacy64'
    $mark64=Join-Path $game64 'amd-presr-install.txt'
    $dll64=Join-Path $game64 'winmm.dll'
    $old64="project=OptiScaler AMD pre-SR`nproxy=winmm.dll`nini=created"
    Put $mark64 $old64
    Put $dll64 'game replacement'
    Uninstall $game64
    Assert-Contents $dll64 'game replacement'
    [IO.File]::Copy($proxy,$dll64,$true)
    foreach ($suffix in 'architecture=x64','architecture=x86','proxy_sha256=','proxy_sha256=invalid','proxy=dxgi.dll') {
        Put $mark64 "$old64`n$suffix"
        Uninstall $game64
        if ((Get-FileHash -LiteralPath $dll64).Hash -ne (Get-FileHash -LiteralPath $proxy).Hash) { throw "Unverified proxy removed: $suffix" }
    }
    Put $mark64 $old64
    Uninstall $game64
    Absent $dll64
    Absent $mark64
    Install $game64 @('-Proxy','winmm.dll')
    if ((Get-FileHash -LiteralPath $dll64).Hash -ne (Get-FileHash -LiteralPath $proxy).Hash) { throw 'Reinstall did not restore proxy' }
    Uninstall $game64
    Absent $dll64
    Write-Host 'PASS legacy x64 replacement, incomplete modern markers, ambiguous records, uninstall and reinstall'

    $legacy=Join-Path $base 'legacy32'
    $legacyRec=Join-Path $legacy 'OptiScaler64/Lemmylevni-kurulum.txt'
    Put $legacyRec "ini=yeni`ndosya=OptiScaler64\OptiScaler.ini`ndosya=d3d9.dll"
    Put (Join-Path $legacy 'OptiScaler64/OptiScaler.ini') 'settings'
    Put (Join-Path $legacy 'd3d9.dll') 'replacement'
    Run (Join-Path $root 'lemmylevni/Kaldir.ps1') @('-OyunKlasoru',$legacy,'-Sessiz')
    Assert-Contents (Join-Path $legacy 'OptiScaler64/OptiScaler.ini') 'settings'
    Assert-Contents (Join-Path $legacy 'd3d9.dll') 'replacement'
    Write-Host 'PASS unproven legacy x86 record'

    $sub=Join-Path $base 'rerun'
    [void][IO.Directory]::CreateDirectory($sub)
    Install $sub
    $cfg=Join-Path $sub 'OptiScaler.ini'
    $saved="[DlssNr]"+[Environment]::NewLine+"NrBackend=off"+[Environment]::NewLine+"[User]"+[Environment]::NewLine+"Value=44"
    Put $cfg $saved
    Install $sub @('-Proxy','winmm.dll')
    Assert-Contents $cfg $saved
    Absent (Join-Path $sub 'dxgi.dll')
    Install $sub @('-Proxy','winmm.dll')
    Uninstall $sub
    Absent (Join-Path $sub 'winmm.dll')
    Assert-Contents $cfg $saved
    Write-Host 'PASS proxy rename, repeat update, byte-for-byte user INI'

    $dual=Join-Path $base 'dual'
    Put (Join-Path $dual 'OptiScaler64/Lemmylevni-kurulum.txt') 'ini=yeni'
    Install $dual -Reject
    Absent (Join-Path $dual 'dxgi.dll')
    Put (Join-Path $dual 'amd-presr-install.txt') "project=OptiScaler AMD pre-SR`nproxy=dxgi.dll"
    foreach ($op in 'Onar','Kaldir') {
        Run $control @('-OyunKlasoru',$dual,'-Islem',$op,'-Sessiz') -Reject
    }
    Assert-Contents (Join-Path $dual 'OptiScaler64/Lemmylevni-kurulum.txt') 'ini=yeni'
    Write-Host 'PASS dual-architecture refusal'

    $partial=Join-Path $base 'partial'
    $fg=Join-Path $base 'nvngx_dlssg.dll'
    $sr=Join-Path $base 'nvngx_dlss.dll'
    Put $fg 'nvfg'
    Put $sr 'nvsr'
    $optional=@('-NvngxDlssg',$fg,'-NvngxDlss',$sr,'-Backend','mochizuki')
    Put (Join-Path $partial 'OptiScaler.ini') "[DlssNr]`nNrBackend=off"
    Put (Join-Path $partial 'MochizukiNrRuntime.dll') 'old'
    # Fail the list write after both optional copies. The old runtime and INI must survive.
    $manifest=Join-Path $partial 'Lemmylevni-nvngx.sha256'
    [void][IO.Directory]::CreateDirectory($manifest)
    Install $partial $optional -Reject
    foreach ($name in 'nvngx_dlssg.dll','opensr/nvngx_dlss.dll','dxgi.dll','Mochizuki-install.sha256','amd-presr-install.txt') {
        Absent (Join-Path $partial $name)
    }
    Assert-Contents (Join-Path $partial 'OptiScaler.ini') "[DlssNr]`nNrBackend=off"
    Assert-Contents (Join-Path $partial 'MochizukiNrRuntime.dll') 'old'
    [IO.Directory]::Delete($manifest)
    Install $partial $optional
    Assert-Contents (Join-Path $partial 'nvngx_dlssg.dll') 'nvfg'
    Assert-Contents (Join-Path $partial 'opensr/nvngx_dlss.dll') 'nvsr'
    Put (Join-Path $partial 'nvngx_dlssg.dll') 'changed'
    Uninstall $partial
    Assert-Contents (Join-Path $partial 'nvngx_dlssg.dll') 'changed'
    Absent (Join-Path $partial 'opensr/nvngx_dlss.dll')
    Write-Host 'PASS rollback on late manifest failure, retry, optional copy ownership'

    # Only the two source-model pins are replaced in this disposable script copy.
    $scriptText=[IO.File]::ReadAllText($repair)
    $tiny=(Get-FileHash -LiteralPath (Join-Path $payload 'dlssnr-amd/dlssnr.bin')).Hash
    foreach ($pin in '2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd','7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33') {
        if (!$scriptText.Contains($pin)) { throw 'Unexpected standard model pin' }
        $scriptText=$scriptText.Replace($pin,$tiny)
    }
    $repairFixture=Join-Path $base 'tools/ONAR.ps1'
    Put $repairFixture $scriptText
    Copy-Item -LiteralPath (Join-Path $root 'lemmylevni/Recovery.ps1') -Destination (Split-Path -Parent $repairFixture)
    foreach ($arch in 'x86','x64') {
        $dir=Join-Path $base "repair-$arch"
        if ($arch -eq 'x86') { $hostDir=Join-Path $dir 'OptiScaler64'; Put (Join-Path $hostDir 'Lemmylevni-kurulum.txt') 'ini=yeni' }
        else { $hostDir=$dir; Put (Join-Path $dir 'amd-presr-install.txt') 'project=OptiScaler AMD pre-SR' }
        Put (Join-Path $hostDir 'MochizukiNrRuntime.dll') 'runtime'
        Put (Join-Path $hostDir 'dlssnr-amd/dlssnr.bin') 'model'
        Put (Join-Path $hostDir 'dlssnr-amd/dlssnr-small.bin') 'model'
        $cache=Join-Path $hostDir 'dlssnr-amd/aco-cache'
        foreach ($item in 'r4-small.nrb','r4-silver.nrb','foreign.nrb') { Put (Join-Path $cache $item) 'broken' }
        Run $repairFixture @('-GamePath',$dir)
        Run $repairFixture @('-GamePath',$dir)
        foreach ($item in 'r4-small.nrb','r4-silver.nrb') {
            Absent (Join-Path $cache $item)
            $kept=@(Get-ChildItem -LiteralPath $cache -Filter "$item.invalid-*")
            if ($kept.Count -ne 1) { throw "Bad quarantine count $item" }
            Assert-Contents $kept[0].FullName 'broken'
        }
        Assert-Contents (Join-Path $cache 'foreign.nrb') 'broken'
    }
    Write-Host 'PASS both architectures, isolated damaged optimized caches, repair twice'

    # The golden path is a readable matching cache. An access failure must
    # stop before it is mistaken for corruption.
    $small=Join-Path $cache 'r4-small.nrb'
    Put $small 'model'
    $copy=$scriptText.Replace('d0e0a91cb3b399dbc006805b4a17ec63141d27f71922a031383c9909216d2829',$tiny)
    Put $repairFixture $copy
    Run $repairFixture @('-GamePath',$dir)
    Assert-Contents $small 'model'
    $handle=[IO.File]::Open($small,'Open','ReadWrite','None')
    try { Run $repairFixture @('-GamePath',$dir) -Reject }
    finally { $handle.Dispose() }
    Assert-Contents $small 'model'
    Write-Host 'PASS matching cache, locked cache preserved'

    $repeat=Join-Path $base 'repeat'
    $user=Join-Path $repeat 'User-mod.dll'
    Put $user 'retain'
    for ($i=1; $i -le $Iterations; ++$i) {
        Install $repeat
        Uninstall $repeat
        foreach ($file in 'OptiScaler.ini','dxgi.dll','amd-presr-install.txt','MochizukiNrRuntime.dll','dlssnr-amd/dlssnr.bin','Mochizuki-install.sha256') {
            Absent (Join-Path $repeat $file)
        }
        Assert-Contents $user 'retain'
    }
    Write-Host "PASS $Iterations clean install/remove cycles"
} finally {
    foreach ($link in $links) {
        if (Test-Path -LiteralPath $link) { [IO.Directory]::Delete($link, $false) }
    }
    if ([IO.Directory]::Exists($base)) { Remove-Item -LiteralPath $base -Recurse -Force }
}
