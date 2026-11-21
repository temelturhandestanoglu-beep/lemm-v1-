# Modern x64 deployment: build with the upstream installer in isolation, then commit.
Set-StrictMode -Version 2
function Assert-ModernRelative([string]$Path) {
    if (-not $Path -or [IO.Path]::IsPathRooted($Path) -or $Path -match '[:]' -or @($Path -split '[\\/]' | Where-Object { $_ -eq '.' -or $_ -eq '..' -or $_ -eq '' }).Count) { throw (L11-T 'ui.4269f547b6dbf31c' @($Path)) }
}
function Modern-Path([string]$Base,[string]$Relative) {
    Assert-ModernRelative $Relative
    $p=$Base
    foreach($part in ($Relative -split '[\\/]')) {
        $p=Join-Path $p $part
        if(Test-Path -LiteralPath $p) { if((Get-Item -LiteralPath $p -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw (L11-T 'ui.2671f8d977276173' @($p)) } }
    }
    return $p
}
function Modern-Hash([string]$Path) { (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash }
function Modern-Copy([string]$Source,[string]$Destination) {
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Destination) | Out-Null
    Copy-Item -LiteralPath $Source -Destination $Destination -Recurse -Force
}
function Modern-Inventory([string]$Base,[string[]]$Roots) {
    $items=@()
    foreach($r in $Roots) {
        $p=Modern-Path $Base $r
        $kind=if(-not(Test-Path -LiteralPath $p)) {'absent'} elseif(Test-Path -LiteralPath $p -PathType Container){'directory'}else{'file'}
        $items+= [ordered]@{path=$r;kind=$kind;sha=$(if($kind -eq 'file'){Modern-Hash $p}else{''})}
        if($kind -eq 'directory') {
            foreach($f in Get-ChildItem -LiteralPath $p -Recurse -Force | Sort-Object FullName) {
                $rel=$r+'/'+$f.FullName.Substring($p.Length+1).Replace('\','/')
                Modern-Path $Base $rel | Out-Null
                $items+= [ordered]@{path=$rel;kind=$(if($f.PSIsContainer){'directory'}else{'file'});sha=$(if(-not $f.PSIsContainer){Modern-Hash $f.FullName}else{''})}
            }
        }
    }
    return $items
}
function Modern-AssertOriginal([string]$Backup,$Journal) {
    if($Journal.version -ne 2) { throw (L11-T 'ui.08a6fb8da3a8c196') }
    $roots=@($Journal.roots)
    if(-not $roots.Count -or @($roots | Select-Object -Unique).Count -ne $roots.Count) { throw (L11-T 'ui.c192a9766eb1f20b') }
    foreach($r in $roots) { Assert-ModernRelative $r; if($r -match '[\\/]') { throw (L11-T 'ui.342fefc468e613fa') } }
    $inv=Modern-Path $Backup 'original-inventory.json'
    if(-not(Test-Path -LiteralPath $inv -PathType Leaf) -or (Modern-Hash $inv) -ne $Journal.originalInventorySha256) { throw (L11-T 'ui.2e3e12cfb8ff3fc2') }
    Modern-Path $Backup 'original' | Out-Null
    # Windows PowerShell 5.1 emits a JSON array as one pipeline object.
    # Assign first so @() enumerates its elements instead of wrapping that array.
    $decodedInventory=Get-Content -LiteralPath $inv -Raw | ConvertFrom-Json
    $expected=@($decodedInventory)
    foreach($e in $expected) {
        Assert-ModernRelative $e.path
        if(($e.path -split '[\\/]')[0] -notin $roots -or $e.kind -notin @('absent','file','directory')) { throw (L11-T 'ui.0b27668afb80901c') }
        Modern-Path (Join-Path $Backup 'original') $e.path | Out-Null
    }
    if(-not(Test-Path -LiteralPath (Join-Path $Backup 'original') -PathType Container)) { throw (L11-T 'ui.6c60aa8e79d6e3a0') }
    $actual=Modern-Inventory (Join-Path $Backup 'original') $roots
    if(($actual | ConvertTo-Json -Depth 8 -Compress) -cne ($expected | ConvertTo-Json -Depth 8 -Compress)) { throw (L11-T 'ui.64929267ce1042c7') }
}
function Modern-Restore([string]$Source,[string]$Game,[string[]]$Roots) {
    foreach($r in $Roots) {
        $dst=Modern-Path $Game $r; $src=Modern-Path $Source $r
        if(Test-Path -LiteralPath $dst) { Remove-Item -LiteralPath $dst -Force -Recurse }
        if(Test-Path -LiteralPath $src) { Modern-Copy $src $dst }
    }
}
function Modern-Ini([string]$Path) {
    $result=[ordered]@{}; $section=''
    if(Test-Path -LiteralPath $Path) { foreach($line in [IO.File]::ReadAllLines($Path)) {
        if($line -match '^\s*\[([^]]+)\]') { $section=$Matches[1].Trim(); if(-not $result.Contains($section)){$result[$section]=[ordered]@{}} }
        elseif($section -and $line -match '^\s*([^;#=][^=]*?)\s*=\s*(.*?)\s*$') { $result[$section][$Matches[1].Trim()]=$Matches[2] }
    }}
    return ,$result
}
function Modern-Set($Ini,[string]$Section,[string]$Key,[string]$Value) { if(-not $Ini.Contains($Section)){$Ini[$Section]=[ordered]@{}}; $Ini[$Section][$Key]=$Value }
function Modern-WriteIni([string]$Path,$Ini) {
    $lines=@(); foreach($s in $Ini.Keys){$lines+="[$s]"; foreach($k in $Ini[$s].Keys){$lines+="$k = $($Ini[$s][$k])"};$lines+=''}
    [IO.File]::WriteAllLines($Path,[string[]]$lines,(New-Object Text.UTF8Encoding($false)))
}
function Modern-Replay([string]$Base,[string]$Manifest,[string]$Backup) {
    $mp=Modern-Path $Base $Manifest
    if(-not(Test-Path -LiteralPath $mp)){return}
    $lines=@(Get-Content -LiteralPath $mp); [array]::Reverse($lines)
    foreach($line in $lines) {
        $line=$line.TrimStart([char]0xFEFF); if($line.Length -lt 3){continue}
        $kind=$line.Substring(0,1);$rel=$line.Substring(2);$p=Modern-Path $Base $rel
        if($kind -in @('F','D','N','L')) {if(Test-Path -LiteralPath $p){Remove-Item -LiteralPath $p -Recurse -Force}}
        elseif($kind -eq 'B') {$src=Modern-Path (Join-Path $Base $Backup) $rel;if(-not(Test-Path -LiteralPath $src)){throw (L11-T 'ui.4d51d88ab411cebf' @($rel))};if(Test-Path -LiteralPath $p){Remove-Item -LiteralPath $p -Recurse -Force};Modern-Copy $src $p}
        else {throw (L11-T 'ui.4e5804243fa8a351' @($line))}
    }
    if(Test-Path -LiteralPath $mp){Remove-Item -LiteralPath $mp -Force}
    $bp=Modern-Path $Base $Backup;if(Test-Path -LiteralPath $bp){Remove-Item -LiteralPath $bp -Recurse -Force}
}
function Modern-ReplayMfg([string]$Base) {
    $journal=Join-Path $Base 'lemmylevni-mfg.txt';if(-not(Test-Path -LiteralPath $journal)){return}
    $dirs=[ordered]@{};$dir=$null
    foreach($line in Get-Content -LiteralPath $journal){$line=$line.TrimStart([char]0xFEFF);if($line.Length -lt 3){continue};$v=$line.Substring(2)
        if($line[0] -eq 'D'){$dir=$v;if($dir -ne '.'){Modern-Path $Base $dir|Out-Null};$dirs[$dir]=@()}
        elseif($line[0] -eq 'K' -and $dir){Assert-ModernRelative $v;if($v -match '[\\/]'){throw (L11-T 'ui.03a7bb015e3e678c')};$dirs[$dir]+=$v}
        else{throw (L11-T 'ui.59e6608d4a31c786')}
    }
    foreach($d in $dirs.Keys){$p=if($d -eq '.'){$Base}else{Modern-Path $Base $d}
        if($dirs[$d] -contains 'RTXMFG-Universal.json'){
            $haveOriginal=$false;foreach($bn in @('lemmylevni-RTXMFG-Universal.json.backup','lemmylevni-RTXMFG-Universal.json.yedek')){if(Test-Path -LiteralPath (Join-Path $p $bn) -PathType Leaf){$haveOriginal=$true}}
            if(-not $haveOriginal){throw (L11-T 'ui.d8d847ac2902bd3c')}
        }
        if(-not(Test-Path -LiteralPath $p)){continue}
        foreach($f in Get-ChildItem -LiteralPath $p -Filter 'RTXMFG-*' -File){if($f.Name -notin $dirs[$d]){Remove-Item -LiteralPath $f.FullName -Force}}
        foreach($bn in @('lemmylevni-RTXMFG-Universal.json.backup','lemmylevni-RTXMFG-Universal.json.yedek')){$bp=Join-Path $p $bn;if(Test-Path -LiteralPath $bp){Move-Item -LiteralPath $bp -Destination (Join-Path $p 'RTXMFG-Universal.json') -Force;break}}
    }
    Remove-Item -LiteralPath $journal -Force
}
