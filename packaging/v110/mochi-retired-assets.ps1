# Called only on H024's private staged runtime, after any useful old base weight
# has been copied to its canonical official name and before receipt generation.
# The caller's existing transaction owns rollback, history and live-root writes.
function ConvertTo-Mochi110RetiredRelative([string]$Name){
 if([string]::IsNullOrEmpty($Name)){throw 'Mochi110.RetiredPath: Empty relative path.'}
 $value=$Name.Replace('\','/')
 if($value.StartsWith('/') -or $value.Contains(':')){throw ('Mochi110.RetiredPath: Absolute path: '+$Name)}
 foreach($part in $value.Split('/')){
  if(-not $part -or $part -in @('.','..') -or $part -match '[\x00-\x1f<>"|?*]' -or
     $part.EndsWith('.') -or $part.EndsWith(' ') -or $part -match '^(?i:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\.|$)'){
   throw ('Mochi110.RetiredPath: Unsafe path: '+$Name)
  }
 }
 return $value
}
function Get-Mochi110RetiredFileState([string]$Runtime,[string]$Relative){
 $path=$Runtime
 # Do not follow a directory junction or a file symlink even if its target has
 # the old SHA. Unknown linked objects belong to the caller's existing policy.
 foreach($part in @('')+$Relative.Split('/')){
  if($part){$path=Join-Path $path $part}
  if(-not([IO.File]::Exists($path) -or [IO.Directory]::Exists($path))){return @{kind='absent';path=$path}}
  $attributes=[IO.File]::GetAttributes($path)
  if($attributes -band [IO.FileAttributes]::ReparsePoint){return @{kind='linked';path=$path}}
 }
 if($attributes -band [IO.FileAttributes]::Directory){return @{kind='not_file';path=$path}}
 return @{kind='file';path=$path}
}
function Remove-Mochi110RetiredAssets {
 param(
  [Parameter(Mandatory=$true)][string]$Runtime,
  [Parameter(Mandatory=$true)][string]$ManifestPath,
  [Parameter(Mandatory=$true)][AllowEmptyCollection()][object[]]$RuntimeMap
 )
 $Runtime=[IO.Path]::GetFullPath($Runtime)
 if(-not [IO.Directory]::Exists($Runtime)){throw 'Mochi110.RetiredRuntime: Staged runtime directory is missing.'}
 if(-not $RuntimeMap.Count){throw 'Mochi110.RetiredProtection: Current runtime map is required.'}
 $manifest=[IO.File]::ReadAllText($ManifestPath)|ConvertFrom-Json
 if($null -eq $manifest.files -or $null -eq $manifest.retired_legacy_models.files){throw 'Mochi110.RetiredManifest: Asset inventories are missing.'}
 $protected=New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
 foreach($property in $manifest.files.PSObject.Properties){
  [void]$protected.Add((ConvertTo-Mochi110RetiredRelative $property.Name))
 }
 foreach($row in $RuntimeMap){
  if($row -isnot [Array] -or $row.Count -ne 3 -or [string]$row[1] -notmatch '^[a-fA-F0-9]{64}$'){
   throw 'Mochi110.RetiredProtection: Current runtime map row is invalid.'
  }
  [void]$protected.Add((ConvertTo-Mochi110RetiredRelative ([string]$row[0])))
 }
 $candidates=New-Object 'System.Collections.Generic.Dictionary[string,string]' ([StringComparer]::OrdinalIgnoreCase)
 $prefixes=@('aco/experimental/','experimental/','aco/int4/','int4/')
 foreach($property in $manifest.retired_legacy_models.files.PSObject.Properties){
  $relative=ConvertTo-Mochi110RetiredRelative $property.Name
  $allowed=$false;foreach($prefix in $prefixes){if($relative.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase)){$allowed=$true;break}}
  if(-not $allowed){throw ('Mochi110.RetiredScope: File is outside the retired model graphs: '+$relative)}
  $digest=[string]$property.Value.sha256
  if($digest -notmatch '^[a-fA-F0-9]{64}$'){throw ('Mochi110.RetiredHash: Invalid old identity: '+$relative)}
  foreach($root in @('dlssnr-amd/','dlssnr-amd/legacy104/')){
   $name=$root+$relative
   if($candidates.ContainsKey($name) -and $candidates[$name] -cne $digest.ToLowerInvariant()){
    throw ('Mochi110.RetiredCollision: Conflicting old identities: '+$name)
   }
   $candidates[$name]=$digest.ToLowerInvariant()
  }
 }
 # Only the two retired choices are removed. Standard dlssnr.bin and
 # dlssnr-small.bin aliases may still serve another provider; preserve them.
 # Both old storage layouts used the same verified bytes. CC_* is untouched.
 $weights=@{
  'dlssnr-int4.bin'='22a0e2d3db1c2101a67e0d9aad066e0916afbc32cba47820f5ad24d46602319c'
  'dlssnr-small-experimental.bin'='8bf68796d0994b543e539ce239b2914459c0d4a53fb48dbc1bfc392b08050755'
 }
 foreach($name in $weights.Keys){foreach($root in @('dlssnr-amd/','dlssnr-amd/legacy104/')){$candidates[$root+$name]=$weights[$name]}}
 # Validate the complete manifest and protection set before the first deletion.
 # No recursive deletion: unknown files, profiles, directories and custom
 # shaders remain byte-identical, including files beside an old known asset.
 $removed=New-Object System.Collections.Generic.List[string]
 $changed=New-Object System.Collections.Generic.List[string]
 $kept=New-Object System.Collections.Generic.List[string]
 $nonFiles=New-Object System.Collections.Generic.List[object]
 $absent=0;$removedBytes=[int64]0
 foreach($relative in @($candidates.Keys|Sort-Object)){
  if($protected.Contains($relative)){$kept.Add($relative);continue}
  $entry=Get-Mochi110RetiredFileState $Runtime $relative
  if($entry.kind -eq 'absent'){$absent++;continue}
  if($entry.kind -ne 'file'){$nonFiles.Add(@{path=$relative;reason=$entry.kind});continue}
  $digest=(Get-FileHash -LiteralPath $entry.path -Algorithm SHA256 -ErrorAction Stop).Hash.ToLowerInvariant()
  if($digest -cne $candidates[$relative]){$changed.Add($relative);continue}
  $bytes=(Get-Item -LiteralPath $entry.path -ErrorAction Stop).Length
  [IO.File]::Delete($entry.path)
  $removed.Add($relative);$removedBytes+=$bytes
 }
 return @{schema=1;removed=$removed.ToArray();removed_bytes=$removedBytes;
  preserved_changed=$changed.ToArray();protected=$kept.ToArray();preserved_nonfiles=$nonFiles.ToArray();
  absent=$absent;candidate_count=$candidates.Count}
}
function Update-Mochi110RetiredReceipt($Assets,$Cleanup){
 if($null -eq $Assets -or $null -eq $Cleanup -or $null -eq $Cleanup.removed){
  throw 'Mochi110.RetiredReceipt: Assets and cleanup result are required.'
 }
 $removed=New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
 foreach($relative in $Cleanup.removed){[void]$removed.Add((ConvertTo-Mochi110RetiredRelative ([string]$relative)))}
 $remaining=New-Object System.Collections.Generic.List[object]
 foreach($row in @($Assets.files)){
  $relative=ConvertTo-Mochi110RetiredRelative ([string]$row.path)
  if(-not $removed.Contains($relative)){$remaining.Add($row)}
 }
 $set={param($Object,$Name,$Value)
  if($Object -is [System.Collections.IDictionary]){$Object[$Name]=$Value}
  elseif($Object.PSObject.Properties[$Name]){$Object.PSObject.Properties[$Name].Value=$Value}
  else{$Object|Add-Member -NotePropertyName $Name -NotePropertyValue $Value}
 }
 & $set $Assets 'files' $remaining.ToArray()
 $legacy=$Assets.int4
 if($null -eq $legacy){$legacy=@{};& $set $Assets 'int4' $legacy}
 & $set $legacy 'files_ready' $false
 & $set $legacy 'reason' 'retired'
 & $set $legacy 'message' 'Legacy INT4 Mixed is retired; official optimized models remain available.'
 & $set $legacy 'int4_model_verified' $false
 & $set $legacy 'classic_recovery_requested' $false
 & $set $legacy 'missing_files' @()
 & $set $legacy 'hardware_verified' $false
 return $Assets
}
