# Ortak yol, süreç ve tarihsel yedek doğrulaması. Sağlayıcı yüklemez.
function Test-PathInside([string]$Child,[string]$Parent) {
    $a = [IO.Path]::GetFullPath($Child).TrimEnd('\','/')
    $b = [IO.Path]::GetFullPath($Parent).TrimEnd('\','/')
    return [StringComparer]::OrdinalIgnoreCase.Equals($a,$b) -or $a.StartsWith($b + [IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)
}
# Resolve every existing path component so junctions/symlinks cannot hide a
# provider directory behind an apparently separate adapter path.
function Resolve-PhysicalPath([string]$Path,[int]$Depth = 0) {
    if ($Depth -gt 256) { throw (L11-T 'ui.04e6c73fefe3abe1') }
    $full = [IO.Path]::GetFullPath($Path)
    $item = Get-Item -LiteralPath $full -Force -ErrorAction SilentlyContinue
    if (-not $item) {
        $parent = Split-Path -Parent $full
        if (-not $parent -or $parent -eq $full) { throw (L11-T 'ui.319f2c5eb78c40a1' @($full)) }
        return Join-Path (Resolve-PhysicalPath $parent ($Depth+1)) (Split-Path -Leaf $full)
    }
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
        if ($item.PSObject.Methods.Name -contains 'ResolveLinkTarget') {
            $target = $item.ResolveLinkTarget($true)
            if (-not $target) { throw (L11-T 'ui.38fd35560209d6ee' @($full)) }
            return Resolve-PhysicalPath $target.FullName ($Depth+1)
        }
        $targets = @($item.Target)
        if ($targets.Count -ne 1 -or -not $targets[0]) { throw (L11-T 'ui.38fd35560209d6ee' @($full)) }
        $target = [string]$targets[0]
        if (-not [IO.Path]::IsPathRooted($target)) { $target = Join-Path (Split-Path -Parent $full) $target }
        return Resolve-PhysicalPath $target ($Depth+1)
    }
    $parent = if ($item.PSIsContainer) { $item.Parent } else { $item.Directory }
    if (-not $parent) { return $item.FullName }
    return Join-Path (Resolve-PhysicalPath $parent.FullName ($Depth+1)) $item.Name
}

function H024-AssertLegacyEngineJournal($Journal,[string]$Backup,[string]$ExeName) {
 if($Journal.engine -ne 'daniel09' -or $Journal.exeName -ine $ExeName){throw (L11-T 'ui.bc30b033456d99ee')}
 foreach($root in $Journal.roots){
  if($root -ieq $ExeName -or $root -in @('lemmylevni-daniel09.json','lemmylevni-daniel09-backup')){throw (L11-T 'ui.b2f1222eced29afd')}
 }
 Modern-AssertOriginal $Backup $Journal
}
function H024-Shell {
 foreach($name in @('powershell.exe','pwsh.exe','pwsh')){
  $path=Join-Path $PSHOME $name;if(Test-Path -LiteralPath $path -PathType Leaf){return $path}
 }
 throw (L11-T 'ui.f081e96d2d2408e9')
}
function Assert-H024GameClosed([string]$Exe) {
 $target=Resolve-PhysicalPath $Exe
 $name=[IO.Path]::GetFileNameWithoutExtension($Exe)
 $filename=[IO.Path]::GetFileName($Exe)
 $processes=@(Get-Process -ErrorAction Stop)
 try {
  foreach($process in $processes){
   if($process.ProcessName -notin @($name,$filename)){continue}
   try{$processPath=$process.MainModule.FileName}
   catch{
    if($process.HasExited){continue}
    throw (L11-T 'ui.ccb174d7805f75f7')
   }
   if(-not $processPath){
    if($process.HasExited){continue}
    throw (L11-T 'ui.7bcf2b70681a9b4a')
   }
   if([StringComparer]::OrdinalIgnoreCase.Equals((Resolve-PhysicalPath $processPath),$target)){
    throw (L11-T 'ui.aa5b8f599d2023c9')
   }
  }
 }finally{foreach($process in $processes){$process.Dispose()}}
}
