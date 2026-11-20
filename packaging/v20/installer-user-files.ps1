# 2.0: keep private models and current settings when undoing/removing the mod.
# The caller has verified this immutable rollback snapshot. Never copy all of
# OptiScaler64 or a managed plugin directory: those contain removable binaries.
function H200-PreserveUserFiles($Snapshot,$Stage,$Layout,$Game,$Map,[string[]]$Roots){
 if(-not $Game -or -not $Map -or -not $Roots){H024-Fail 'H024.RuntimeMapInvalid' (L11-T 'ui.d62911d3ce4f479f')}
 $source=H024-RuntimeRoot $Snapshot $Layout
 $prefix=if($Layout.runtimeRoot){$Layout.runtimeRoot+'/'}else{''}
 $snapshotPrefix=([IO.Path]::GetFullPath($Snapshot)).TrimEnd('/','\')+[IO.Path]::DirectorySeparatorChar
 $files=New-Object 'System.Collections.Generic.HashSet[string]' -ArgumentList ([StringComparer]::OrdinalIgnoreCase)
 # Explicit paths may cover a whole managed directory. Never preserve this
 # package's payload or generated receipts merely because they lie underneath.
 $owned=@{}
 foreach($row in $Map){$owned[$prefix+$row[0]]=$true}
 foreach($relative in @((H024-HostName $Layout),'OptiScalerDx9Host.exe','OptiScaler/components.json',
                        'OptiScaler/h024-assets.json','OptiScaler/model-source.json')){$owned[$prefix+$relative]=$true}
 $owned[$Layout.proxy]=$true
 function Add-H200PrivateTree([string]$Relative){
  $directory=H024-Path $Snapshot $Relative
  if(-not(Test-Path -LiteralPath $directory -PathType Container)){return}
  $queue=New-Object 'System.Collections.Generic.Queue[string]';$queue.Enqueue($directory)
  while($queue.Count){
   foreach($file in Get-ChildItem -LiteralPath $queue.Dequeue() -Force){
    H024-Plain $file.FullName|Out-Null
    $relativeFile=$file.FullName.Substring($snapshotPrefix.Length).Replace('\','/')
    H024-Path $Snapshot $relativeFile|Out-Null
    if($file.PSIsContainer){$queue.Enqueue($file.FullName)}
    elseif(-not $owned.ContainsKey($relativeFile)){$files.Add($relativeFile)|Out-Null}
   }
  }
 }
 foreach($relative in @('OptiScaler.ini','dlssnr-amd.ini','RTXMFG-Universal.json','OptiScaler/plugins/RTXMFG-Universal.json','OptiScaler/custom/Apex Neural Rendering FG/dlssg/nr_fg.ini')){
  $path=H024-Path $source $relative
  if(Test-Path -LiteralPath $path -PathType Leaf){$files.Add($prefix+$relative)|Out-Null}
 }
 foreach($relative in @('DanielMFG','dlssnr-amd/user-assets')){
  Add-H200PrivateTree ($prefix+$relative)
 }
 $models=H024-Path $source 'dlssnr-amd'
 if(Test-Path -LiteralPath $models -PathType Container){
  foreach($file in Get-ChildItem -LiteralPath $models -Force){
   H024-Plain $file.FullName|Out-Null
   $relativeFile=$prefix+'dlssnr-amd/'+$file.Name
   if(-not $file.PSIsContainer -and $file.Extension -ieq '.bin' -and -not $owned.ContainsKey($relativeFile)){$files.Add($relativeFile)|Out-Null}
  }
 }
 # Daniel's explicit RuntimePath/DataPath are absolute (relative overrides are
 # rejected by its C++ discovery). Map only paths under this game into the
 # already verified managed snapshot; never inspect or write external trees.
 $windows=[Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT
 $comparison=if($windows){[StringComparison]::OrdinalIgnoreCase}else{[StringComparison]::Ordinal}
 $gameRoot=([IO.Path]::GetFullPath($Game)).TrimEnd('/','\')
 $gamePrefix=$gameRoot+[IO.Path]::DirectorySeparatorChar
 $ini=Modern-Ini (Join-Path $source 'OptiScaler.ini')
 foreach($key in @('RuntimePath','DataPath')){
  # Config::readWString retains inline # and ; characters in filesystem paths.
  if(-not $ini.Contains('DanielMFG') -or -not $ini['DanielMFG'].Contains($key)){continue}
  $configured=([string]$ini['DanielMFG'][$key]).Trim()
  if(-not $configured){continue}
  $absolute=if($windows){$configured -match '^(?:[A-Za-z]:[\\/]|[\\/]{2}[^\\/]+[\\/][^\\/]+)'}else{$configured.StartsWith('/')}
  if(-not $absolute){continue}
  try{$full=([IO.Path]::GetFullPath($configured)).TrimEnd('/','\')}catch{continue}
  if($full.Equals($gameRoot,$comparison)){
   foreach($root in $Roots){Add-H200PrivateTree $root}
  }elseif($full.StartsWith($gamePrefix,$comparison)){
   $relative=$full.Substring($gamePrefix.Length).Replace('\','/')
   if(($relative -split '/')[0] -in $Roots){Add-H200PrivateTree $relative}
  }
 }
 foreach($relative in @($files|Sort-Object)){
  $from=H024-Path $Snapshot $relative;$to=H024-Path $Stage $relative
  Modern-Copy $from $to
  if((H024-Hash $from) -cne (H024-Hash $to)){H024-Fail 'H024.InventoryChanged' (L11-T 'ui.ce3d5c76bc9648ed')}
 }
}
