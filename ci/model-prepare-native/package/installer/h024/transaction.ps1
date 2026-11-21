# H024 durable filesystem transactions. Windows PowerShell 5.1 compatible.
Set-StrictMode -Version 2
. (Join-Path (Split-Path -Parent $PSScriptRoot) 'tr.ps1')
# Stable error identity is separate from localized text used by the public UI.
function H024-Fail([string]$Code,[string]$Message,[switch]$ModelPickerFallback){
 $failure=New-Object System.InvalidOperationException -ArgumentList $Message
 $failure.Data['H024Code']=$Code
 if($ModelPickerFallback){$failure.Data['H024ModelPickerFallback']=$true}
 throw $failure
}
. (Join-Path $PSScriptRoot 'layout.ps1')
. (Join-Path $PSScriptRoot 'components.ps1')
. (Join-Path $PSScriptRoot 'prerequisites.ps1')
. (Join-Path $PSScriptRoot 'v156-metadata.ps1')
function H024-Json($Value){ConvertTo-Json -InputObject $Value -Depth 40 -Compress -WarningAction Stop}
function H024-Hash([string]$Path){(Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()}
function H024-WriteJson($Path,$Value){
 $parent=Split-Path -Parent $Path;[IO.Directory]::CreateDirectory($parent)|Out-Null
 $tmp=Join-Path $parent ([guid]::NewGuid().ToString('N')+'.tmp')
 $bytes=[Text.Encoding]::UTF8.GetBytes((H024-Json $Value));$f=[IO.File]::Open($tmp,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
 try{$f.Write($bytes,0,$bytes.Length);$f.Flush($true)}finally{$f.Dispose()}
 if(Test-Path -LiteralPath $Path){[IO.File]::Replace($tmp,$Path,[NullString]::Value)}else{[IO.File]::Move($tmp,$Path)}
}
function H024-Read($Path){Get-Content -LiteralPath $Path -Raw -Encoding UTF8|ConvertFrom-Json}
function H024-PreserveEquivalentAssets($RuntimeGame,$Runtime){
 # Hashtable property and model inventory order vary between PowerShell
 # processes. Preserve bytes only for these three generated metadata files
 # when every value agrees; genuine version, source and file changes remain.
 function Comparable-AssetValue($Value,[string]$FieldName=''){
  if($null -eq $Value){return $null}
  if($Value -is [pscustomobject]){
   $ordered=[ordered]@{}
   foreach($property in @($Value.PSObject.Properties|Sort-Object Name)){
    $ordered[$property.Name]=Comparable-AssetValue $property.Value $property.Name
   }
   return $ordered
  }
  if($Value -is [Array]){
   # These file inventories are keyed by path; their enumeration order is not
   # part of their meaning. All other arrays retain their original ordering.
   if($FieldName -in @('files','model_files','runtime_files') -and $Value.Count -and
      -not @($Value|Where-Object {$_ -isnot [pscustomobject] -or -not $_.PSObject.Properties['path'] -or $_.path -isnot [string]}).Count){
    $Value=@($Value|Sort-Object path)
   }
   $items=New-Object 'System.Collections.Generic.List[object]'
   foreach($item in $Value){$items.Add((Comparable-AssetValue $item))}
   return ,$items.ToArray()
  }
  return $Value
 }
 foreach($name in @('model-source.json','components.json','h024-assets.json')){
  $previous=Join-Path $RuntimeGame ('OptiScaler/'+$name)
  $prepared=Join-Path $Runtime ('OptiScaler/'+$name)
  if($name -eq 'h024-assets.json'){
   # The release metadata adapter binds this receipt to the final registry
   # bytes. Rebind after an equivalent registry has retained its old bytes.
   $receipt=H024-Read $prepared
   if($receipt.PSObject.Properties['components_sha256']){
    $hash=H024-Hash (Join-Path $Runtime 'OptiScaler/components.json')
    if($receipt.components_sha256 -cne $hash){$receipt.components_sha256=$hash;H024-WriteJson $prepared $receipt}
   }
  }
  if(-not(Test-Path -LiteralPath $previous -PathType Leaf) -or -not(Test-Path -LiteralPath $prepared -PathType Leaf)){continue}
  try{
   $old=Comparable-AssetValue (H024-Read $previous)
   $new=Comparable-AssetValue (H024-Read $prepared)
   $equivalent=(H024-Json $old) -ceq (H024-Json $new)
  }catch{continue} # Invalid old metadata is replaced by the validated new file.
  if($equivalent){[IO.File]::Copy($previous,$prepared,$true)}
 }
}
function H024-Plain([string]$Path){
 $full=[IO.Path]::GetFullPath($Path);$p=$full
 while($p){if([IO.File]::Exists($p) -or [IO.Directory]::Exists($p)){if([IO.File]::GetAttributes($p) -band [IO.FileAttributes]::ReparsePoint){H024-Fail 'H024.PathLinked' (L11-T 'ui.a0dc6a24624f1872' @($p))}};$next=Split-Path -Parent $p;if($p -eq $next){break};$p=$next}
 return $full
}
function H024-Path($Base,[string]$Relative){
 if(-not $Relative -or $Relative -match '[:\x00-\x1f]' -or [IO.Path]::IsPathRooted($Relative)){H024-Fail 'H024.PathUnsafe' (L11-T 'ui.890df61d28dab967' @($Relative))}
 $parts=$Relative -split '[\\/]';foreach($part in $parts){if($part -in @('','.','..') -or $part -match '[. ]$' -or $part -match '^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\.|$)'){H024-Fail 'H024.PathUnsafe' (L11-T 'ui.890df61d28dab967' @($Relative))}}
 $p=$Base;foreach($part in $parts){$p=[IO.Path]::Combine($p,$part)}
 H024-Plain $p
}
function H024-Inventory($Base,[string[]]$Roots){
 $items=New-Object 'System.Collections.Generic.List[object]';$seen=@{}
 foreach($r in ($Roots|Sort-Object)){
  $p=H024-Path $Base $r;$kind=if(-not(Test-Path -LiteralPath $p)){'absent'}elseif(Test-Path -LiteralPath $p -PathType Container){'directory'}else{'file'}
  if($seen.ContainsKey($r)){H024-Fail 'H024.PathCaseCollision' (L11-T 'ui.a372f59ecd8e99e1' @($r))};$seen[$r]=$true
  $items.Add([ordered]@{path=$r;kind=$kind;sha=$(if($kind -eq 'file'){H024-Hash $p}else{''})})
  if($kind -eq 'directory'){
   $queue=New-Object 'System.Collections.Generic.Queue[string]';$queue.Enqueue($p)
   while($queue.Count){$dir=$queue.Dequeue();foreach($f in Get-ChildItem -LiteralPath $dir -Force){
    $rel=$r+'/'+$f.FullName.Substring($p.Length+1).Replace('\','/');H024-Plain $f.FullName|Out-Null
    if($seen.ContainsKey($rel)){H024-Fail 'H024.PathCaseCollision' (L11-T 'ui.a372f59ecd8e99e1' @($rel))};$seen[$rel]=$true
    if($f.PSIsContainer){$queue.Enqueue($f.FullName)}
    $items.Add([ordered]@{path=$rel;kind=$(if($f.PSIsContainer){'directory'}else{'file'});sha=$(if($f.PSIsContainer){''}else{H024-Hash $f.FullName})})
   }}
  }
 }
 @($items|Sort-Object path)
}
function H024-CopyRoots($From,$To,[string[]]$Roots){
 [IO.Directory]::CreateDirectory($To)|Out-Null
 foreach($r in $Roots){$src=H024-Path $From $r;$dst=H024-Path $To $r;if(Test-Path -LiteralPath $src){Modern-Copy $src $dst}}
}
function H024-ReplaceRoots($From,$To,[string[]]$Roots,[switch]$Checkpoints){
 $n=0;foreach($r in $Roots){$src=H024-Path $From $r;$dst=H024-Path $To $r;if(Test-Path -LiteralPath $dst){Remove-Item -LiteralPath $dst -Recurse -Force};if(Test-Path -LiteralPath $src){Modern-Copy $src $dst};$n++;if($Checkpoints){H024-Observe ('write-'+$n)}}
}
function H024-Observe($Name){if(Get-Command H024-Checkpoint -ErrorAction SilentlyContinue){H024-Checkpoint $Name}}
function H024-AssertInventory($Base,$Roots,$Expected){if((H024-Json @(H024-Inventory $Base $Roots)) -cne (H024-Json @($Expected))){H024-Fail 'H024.InventoryChanged' (L11-T 'ui.ce3d5c76bc9648ed')}}
function H024-AssertRoots($Roots,$ExeName){
 $seen=@{};foreach($r in $Roots){H024-Path ([IO.Path]::GetTempPath()) $r|Out-Null;if($r -match '[\\/]' -or $r -ieq $ExeName -or $r -ieq 'lemmylevni-h024-history' -or $seen.ContainsKey($r)){H024-Fail 'H024.ManagedRootUnsafe' (L11-T 'ui.e0265f05fd1344b8' @($r))};$seen[$r]=$true}
 if(-not $seen.Count){H024-Fail 'H024.ManagedRootsEmpty' (L11-T 'ui.0da02c90dafde7c1')}
}
function H024-VerifyPackage($Package){
 $manifest=H024-Path $Package 'installer/critical-files.txt';$seen=@{}
 foreach($line in [IO.File]::ReadAllLines($manifest)){
  if(-not $line -or $line.StartsWith('#')){continue};$row=$line -split "`t"
  if($row.Count -ne 2 -or $row[0] -notmatch '^[a-fA-F0-9]{64}$' -or $seen.ContainsKey($row[1])){H024-Fail 'H024.PackageManifestInvalid' (L11-T 'ui.1609f8b8dc920a33')};$seen[$row[1]]=$true
  $p=H024-Path $Package $row[1];if(-not(Test-Path -LiteralPath $p -PathType Leaf) -or (H024-Hash $p) -ne $row[0]){H024-Fail 'H024.PackagePayloadChanged' (L11-T 'ui.a8cc6da1c200b23a' @($($row[1])))}
 }
 foreach($r in @('installer/runtime-files.txt','installer/components.json','opennr/OptiScaler.dll','installer/common.ps1','installer/tr.ps1','installer/tr-TR.json','installer/retired-config.json','installer/h024/transaction.ps1','installer/h024/components.ps1','installer/h024/assets.ps1','installer/h024/layout.ps1')){if(-not $seen.ContainsKey($r)){H024-Fail 'H024.PackageCriticalMissing' (L11-T 'ui.0fb6040e68e45dbb' @($r))}}
 if((Get-H024Pe (Join-Path $Package 'opennr/OptiScaler.dll')).bit -ne 64){H024-Fail 'H024.HostArchitecture' (L11-T 'ui.100cdaf896077ef2')}
 return H024-Hash $manifest
}
function H155-PreserveRuntimeConfig([string]$Relative){
 # The addon's shipped defaults are package-verified, but an existing local
 # configuration belongs to the user. Keep its exact bytes on reinstall.
 return $Relative -match '(?i)^(OptiScaler64/)?OptiScaler/custom/Apex Neural Rendering FG/dlssg/nr_fg\.ini$'
}
function H024-RuntimeMap($Package){
 $seen=@{};$rows=@();foreach($line in [IO.File]::ReadAllLines((Join-Path $Package 'installer/runtime-files.txt'))){
  if(-not $line -or $line.StartsWith('#')){continue};$r=$line -split "`t";if($r.Count -ne 3 -or $r[1] -notmatch '^[a-fA-F0-9]{64}$' -or $seen.ContainsKey($r[0])){H024-Fail 'H024.RuntimeMapInvalid' (L11-T 'ui.d62911d3ce4f479f')};$seen[$r[0]]=$true
  H024-Path ([IO.Path]::GetTempPath()) $r[0]|Out-Null;$source=H024-Path $Package $r[2]
  if((H024-Hash $source) -ne $r[1]){H024-Fail 'H024.RuntimeChanged' (L11-T 'ui.8ce05684d5017997' @($($r[2])))}
  if([IO.Path]::GetExtension($source) -in @('.dll','.exe','.asi') -and (Get-H024Pe $source).bit -ne 64){H024-Fail 'H024.RuntimeArchitecture' (L11-T 'ui.649d14ce58366c42' @($($r[2])))}
  $rows+=,@($r[0],$r[1],$r[2])
 }
 # The function returns its rows array whole (unary comma); @() around the call would wrap it once more and
 # hand an empty package one null row.
 $extraRows=H024-ExtraRuntime $Package
 foreach($extra in $extraRows){
  if($seen.ContainsKey($extra[0])){H024-Fail 'H024.RuntimeMapInvalid' (L11-T 'ui.d62911d3ce4f479f')};$seen[$extra[0]]=$true
  H024-Path ([IO.Path]::GetTempPath()) $extra[0]|Out-Null;$source=H024-Path $Package $extra[2]
  if([IO.Path]::GetExtension($source) -in @('.dll','.exe','.asi') -and (Get-H024Pe $source).bit -ne 64){H024-Fail 'H024.RuntimeArchitecture' (L11-T 'ui.649d14ce58366c42' @($($extra[2])))}
  $rows+=,$extra
 }
 return ,$rows
}
# Lemmylevni 1.4.7.4: third party files the player put in the package's EK-DOSYALAR folder. They are not part
# of Lemmylevni and never shipped with it; the installer copies them with the rest, under the same transaction,
# so "undo" and "rollback" take them back out.
#  EK-DOSYALAR\ANR\...\<name>\dlssg\*.dll  ->  OptiScaler\custom\<name>\...   (Apex Neural Rendering FG addon)
#  EK-DOSYALAR\streamline\...\sl.*.dll    ->  OptiScaler\streamline\sl.*.dll    (NVIDIA Streamline, 2.8 or later)
function H024-ExtraRuntime($Package){
 $rows=@();$extras=Join-Path $Package 'EK-DOSYALAR';if(-not(Test-Path -LiteralPath $extras -PathType Container)){return ,$rows}
 $relative={param($full)$full.Substring($Package.TrimEnd('\','/').Length+1).Replace('\','/')}
 $anr=Join-Path $extras 'ANR'
 if(Test-Path -LiteralPath $anr -PathType Container){
  $dlssg=@(Get-ChildItem -LiteralPath $anr -Directory -Recurse -Filter 'dlssg'|Where-Object{@(Get-ChildItem -LiteralPath $_.FullName -File -Filter '*.dll').Count -gt 0}|Sort-Object{$_.FullName.Length})
  if($dlssg.Count){
   $folder=$dlssg[0].Parent;$name=if($folder.FullName.TrimEnd('\','/') -ieq $anr.TrimEnd('\','/')){'Apex Neural Rendering FG'}else{$folder.Name}
   foreach($file in @(Get-ChildItem -LiteralPath $folder.FullName -File -Recurse)){
    $inner=$file.FullName.Substring($folder.FullName.TrimEnd('\','/').Length+1).Replace('\','/')
    $rows+=,@(('OptiScaler/custom/'+$name+'/'+$inner),(H024-Hash $file.FullName),(& $relative $file.FullName))
   }
  }
 }
 $sl=Join-Path $extras 'streamline'
 if(Test-Path -LiteralPath $sl -PathType Container){
  $taken=@{}
  foreach($file in @(Get-ChildItem -LiteralPath $sl -File -Recurse -Filter 'sl.*.dll'|Sort-Object{$_.FullName.Length})){
   if($taken.ContainsKey($file.Name.ToLowerInvariant())){continue};$taken[$file.Name.ToLowerInvariant()]=$true
   $rows+=,@(('OptiScaler/streamline/'+$file.Name),(H024-Hash $file.FullName),(& $relative $file.FullName))
  }
 }
 return ,$rows
}
# Latin-1 is a reversible byte view: untouched UTF8/BOM/newline/comment bytes survive.
function H024-IniSet($Path,$Section,$Key,$Value){
 $encoding=[Text.Encoding]::GetEncoding(28591);$text=if(Test-Path -LiteralPath $Path){$encoding.GetString([IO.File]::ReadAllBytes($Path))}else{''}
 if($text.StartsWith([string][char]255+[char]254) -or $text.StartsWith([string][char]254+[char]255)){H024-Fail 'H024.IniEncoding' (L11-T 'ui.4be4ad14879c29a9')}
 $nl=if($text.Contains("`r`n")){"`r`n"}else{"`n"};$lines=[regex]::Split($text,'(?<=\n)');$inside=$false;$found=$false;$sectionFound=$false;$result=''
 foreach($line in $lines){
  if($line -match '^(?:\xEF\xBB\xBF)?\s*\[([^]]+)\]'){
   if($inside -and -not $found){if($result -and -not $result.EndsWith("`n")){$result+=$nl};$result+="$Key=$Value$nl";$found=$true}
   $inside=($Matches[1] -ieq $Section);if($inside){$sectionFound=$true}
  }
  $body=$line.TrimEnd([char]10,[char]13);$ending=$line.Substring($body.Length)
  if($inside -and $body -match ('^([ \t]*'+[regex]::Escape($Key)+'[ \t]*=[ \t]*)(.*?)([ \t]*(?:[;#].*)?)$')){
   if($found){H024-Fail 'H024.IniDuplicate' (L11-T 'ui.ee212b085e4eb44d' @($Section,$Key))};$line=$Matches[1]+$Value+$Matches[3]+$ending;$found=$true
  }
  $result+=$line
 }
 if(-not $found){if($result -and -not $result.EndsWith("`n")){$result+=$nl};if(-not $sectionFound){$result+="[$Section]$nl"};$result+="$Key=$Value$nl"}
 [IO.File]::WriteAllBytes($Path,$encoding.GetBytes($result))
}
function H024-IniValue($Path,$Section,$Key,$Default){$ini=Modern-Ini $Path;if($ini.Contains($Section) -and $ini[$Section].Contains($Key)){return ($ini[$Section][$Key] -replace '[ \t]*[;#].*$','').Trim()};return $Default}
function H024-IniRemoveRetiredKeys($Path){
 $policy=H024-Read (Join-Path (Split-Path -Parent $PSScriptRoot) 'retired-config.json')
 if($policy.schema -ne 1){H024-Fail 'H024.RetiredConfigSchema' (L11-T 'ui.9ae0d36a076d8a37')}
 $encoding=[Text.Encoding]::GetEncoding(28591);$text=$encoding.GetString([IO.File]::ReadAllBytes($Path))
 $section='';$result=''
 foreach($line in [regex]::Split($text,'(?<=\n)')){
  if($line -match '^(?:\xEF\xBB\xBF)?\s*\[([^]]+)\]'){$section=$Matches[1]}
  if($section -in @($policy.removed_sections)){continue}
  if($line -match '^\s*([^=;#]+?)\s*='){
   $key=$Matches[1].Trim();$keys=$policy.sections.PSObject.Properties[$section];$prefixes=$policy.key_prefixes.PSObject.Properties[$section]
   if($keys -and $key -in @($keys.Value)){continue}
   $retired=$false;if($prefixes){foreach($prefix in @($prefixes.Value)){if($key.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase)){$retired=$true;break}}};if($retired){continue}
  }
  $result+=$line
 }
 [IO.File]::WriteAllBytes($Path,$encoding.GetBytes($result))
}
function H024-Profile($Path,$Engine,$Language,[string]$Mode='auto',[bool]$Existing=$true){
 if($Engine -ine 'mochizuki'){H024-Fail 'H024.EngineInvalid' (L11-T 'ui.446e14a2d2de3214')}
 if($Mode -notin @('auto','nr','mfg','both')){H024-Fail 'H024.ModeInvalid' (L11-T 'ui.50b948b75e9bd757')}
 $ini=Modern-Ini $Path;$version='0'
 if($ini.Contains('DlssNr') -and $ini.DlssNr.Contains('H024ProfileVersion')){$version=$ini.DlssNr.H024ProfileVersion}
 if($version -cnotin @('0','1')){H024-Fail 'H024.ProfileSchema' (L11-T 'ui.514b10fe2ce7ff62')}
 $old=H024-IniValue $Path DlssNr NrBackend ''
 $keys=@('Enabled','ApplyAfterRR','PresentWithoutUpscaler');$values=@{};$complete=$true
 foreach($key in $keys){
  # Lemmylevni 1.4.8: start without upscaler is off by default on 64-bit games (H024-X86Profile keeps it on: the
  # 32-bit bridge has no other NR route). A saved choice (Mochi* keys) is kept on upgrade.
  $value=if($key -in @('ApplyAfterRR','PresentWithoutUpscaler')){'false'}else{'true'}
  $present=$ini.Contains('DlssNr') -and $ini.DlssNr.Contains('Mochi'+$key)
  if($present){$value=H024-IniValue $Path DlssNr ('Mochi'+$key) '';if($value -notin @('true','false')){H024-Fail 'H024.ProfileSavedInvalid' (L11-T 'ui.e804fa246f16e8dd')}}
  else{$complete=$false}
  $values[$key]=$value.ToLowerInvariant()
 }
 if($Existing -and $old -eq 'mochizuki' -and ($version -ne '1' -or -not $complete)){
  foreach($key in $keys){if($ini.Contains('DlssNr') -and $ini.DlssNr.Contains($key)){
   $value=H024-IniValue $Path DlssNr $key ''
   if($value -eq 'auto'){$value='false'}
   if($value -notin @('true','false')){H024-Fail 'H024.ProfileLegacyInvalid' (L11-T 'ui.34a2e8426ca97967')}
   $values[$key]=$value.ToLowerInvariant()
  }}
 }
 # Compute and validate first. Explicit modes change activation, never quality,
 # selected model, pass count, MFG multiplier or vendor provider preferences.
 if($Mode -ne 'auto'){$values.Enabled=if($Mode -eq 'mfg'){'false'}else{'true'}}
 foreach($key in $keys){H024-IniSet $Path DlssNr ('Mochi'+$key) $values[$key];H024-IniSet $Path DlssNr $key $values[$key]}
 H024-IniRemoveRetiredKeys $Path
 H024-IniSet $Path DlssNr NrBackend mochizuki;H024-IniSet $Path DlssNr H024ProfileVersion 1
 H024-IniSet $Path Plugins LoadAsiPlugins true;H024-IniSet $Path Plugins Path OptiScaler/plugins
 if($Mode -ne 'auto' -or -not $Existing){
  $fg=$Mode -in @('mfg','both')
  H024-IniSet $Path FrameGen Enabled $(if($fg){'true'}else{'false'})
  if($fg){
   if((H024-IniValue $Path FrameGen FGInput '') -in @('','auto','NoFG')){H024-IniSet $Path FrameGen FGInput Upscaler}
   H024-IniSet $Path FrameGen FGOutput XeFG
   H024-IniSet $Path FrameGen External false
   H024-IniSet $Path FrameGen FGNvngxReplacement None
  }
 }
 if($old -in @('daniel','daniel09')){H024-IniSet $Path FrameGen External false;H024-IniSet $Path FrameGen FGNvngxReplacement None}
 # Lemmylevni 1.4.8: off unless the user turned MFG Unlocker 1.7.1's AMD pacer on in the menu (on is kept)
 if((H024-IniValue $Path XeFG XeFGFlipQueue '') -notin @('on','true','1')){H024-IniSet $Path XeFG XeFGFlipQueue off}
 H024-IniSet $Path Menu Language tr
}
function H024-X86Profile($Path,$Engine,$Language,[bool]$Existing,[string]$Mode='auto'){
 H024-Profile $Path $Engine $Language $Mode $Existing
 foreach($key in @('MochiPresentWithoutUpscaler','PresentWithoutUpscaler')){H024-IniSet $Path DlssNr $key true}
 if(-not $Existing){H024-IniSet $Path DlssNr Passes 1;H024-IniSet $Path DlssNr RunBeforeSR true}
}
function H024-RetireEngineFiles($Runtime){
 # Only retired integration roots are removed from the prepared copy. The
 # immutable before and per-operation snapshots preserve every original byte.
 foreach($relative in @('OptiScaler/Daniel09','OptiScaler/NeuralHub09Present')){
  $path=H024-Path $Runtime $relative
  if(Test-Path -LiteralPath $path){Remove-Item -LiteralPath $path -Recurse -Force}
 }
}
function H024-QuarantineLegacyNrPlugin($Stage){
 # The old standalone NR hooks conflict with either integrated NR engine.
 # Touch only the staged, exact known payload; the first snapshot keeps its
 # original active name for Undo. Unrelated ASI files remain unchanged.
 $relative='OptiScaler/plugins/dlssnr-amd.asi'
 $path=H024-Path $Stage $relative
 if(-not(Test-Path -LiteralPath $path)){return}
 $known='a61d4321bbc95abde083c2990eeec6cc088a37d649951674cf659c0ba5140e37'
 if(-not(Test-Path -LiteralPath $path -PathType Leaf) -or (H024-Hash $path) -ne $known){
  H024-Fail 'H024.LegacyNrUnknown' (L11-T 'ui.f60cfd25285dc19e' @($relative))
 }
 $disabled=H024-Path $Stage ($relative+'.h025-disabled')
 if(Test-Path -LiteralPath $disabled){
  if(-not(Test-Path -LiteralPath $disabled -PathType Leaf) -or (H024-Hash $disabled) -ne $known){
   H024-Fail 'H024.LegacyNrCollision' (L11-T 'ui.83ee5bd5fbe20646' @($relative))
  }
  # Equal bytes already exist under the disabled name. Avoid a second copy;
  # both pre-install filenames still survive in the immutable before snapshot.
  Remove-Item -LiteralPath $path -Force
 }else{Move-Item -LiteralPath $path -Destination $disabled}
 Write-Host (L11-T 'ui.f128d45ed8cf48fe' @($relative))
}
function H024-MfgProfile($Stage){
 $path=Join-Path $Stage 'RTXMFG-Universal.json'
 if(Test-Path -LiteralPath $path){
  try{
   $raw=[IO.File]::ReadAllText($path)
   if(-not $raw.TrimStart().StartsWith('{')){throw (L11-T 'ui.20eba8552d2447de')}
   $settings=$raw|ConvertFrom-Json
   if($settings -isnot [pscustomobject]){throw (L11-T 'ui.20eba8552d2447de')}
  }catch{H024-Fail 'H024.MfgConfigInvalid' (L11-T 'ui.b356115e6736f518')}
 }else{$settings=[pscustomobject]@{followGame=$true;mode='follow';multiplier=2}}
 $settings|Add-Member -NotePropertyName optiScalerUi -NotePropertyValue optiscaler -Force
 try{H024-WriteJson $path $settings}catch{H024-Fail 'H024.MfgConfigWrite' (L11-T 'ui.50ea0df9215cf4fd')}
}
# Lemmylevni 1.3: dlssnr-amd.ini [Network] Optimized is 1 by default. A file from an earlier package is moved over
# once; the marker line written with it keeps a later choice of 0 through reinstalls. A file that is not valid UTF-8
# or cannot be read is left as it is.
function H024-OptimizedDefault($Runtime){
 $path=Join-Path $Runtime 'dlssnr-amd.ini';$marker='; Optimized varsayilani: 1 (Lemmylevni 1.3)'
 if(-not(Test-Path -LiteralPath $path -PathType Leaf)){return}
 try{
  $raw=[IO.File]::ReadAllBytes($path);$skip=0
  if($raw.Length -ge 3 -and $raw[0] -eq 0xEF -and $raw[1] -eq 0xBB -and $raw[2] -eq 0xBF){$skip=3}
  $text=(New-Object Text.UTF8Encoding($false,$true)).GetString($raw,$skip,$raw.Length-$skip)
  if($text.Contains($marker)){return}
  $nl="`n";if($text.Contains("`r`n")){$nl="`r`n"}
  $lines=New-Object 'System.Collections.Generic.List[string]'
  foreach($l in [regex]::Split($text,"`r?`n")){$lines.Add($l)}
  $section='';$found=$false;$end=-1;$set=-1
  for($i=0;$i -lt $lines.Count;$i++){
   if($lines[$i] -match '^\s*\[([^\]]+)\]'){
    if($section -eq 'network' -and $end -lt 0){$end=$i}
    $section=$Matches[1].Trim().ToLowerInvariant();if($section -eq 'network'){$found=$true}
   }elseif($section -eq 'network' -and $lines[$i] -match '^\s*optimized\s*='){$lines[$i]='Optimized = 1';if($set -lt 0){$set=$i}}
  }
  if($set -ge 0){$lines.Insert($set,$marker)}
  elseif($found){
   if($end -lt 0){$end=$lines.Count}
   while($end -gt 0 -and -not $lines[$end-1].Trim()){$end--}
   $lines.Insert($end,'Optimized = 1');$lines.Insert($end,$marker)
  }else{
   if($lines.Count -gt 0 -and $lines[$lines.Count-1] -eq ''){$lines.RemoveAt($lines.Count-1)}
   $lines.Add('');$lines.Add('[Network]');$lines.Add($marker);$lines.Add('Optimized = 1');$lines.Add('')
  }
  [IO.File]::WriteAllText($path,[string]::Join($nl,$lines.ToArray()),(New-Object Text.UTF8Encoding($skip -eq 3)))
 }catch{}
}
function H024-LegacyRoots($Game,$ExeName){
 $roots=@('lemmylevni-install.txt','lemmylevni-opennr-kurulum.txt','dlssnr-amd-install.txt','lemmylevni-mfg.txt','lemmylevni-modern.json','lemmylevni-daniel09.json','RTXMFG-Universal.json')
 $classic=@('lemmylevni-install.txt','lemmylevni-opennr-kurulum.txt','dlssnr-amd-install.txt');$count=0
 foreach($mf in $classic){$p=H024-Path $Game $mf;if(Test-Path -LiteralPath $p){$count++;foreach($line in Get-Content -LiteralPath $p){$line=$line.TrimStart([char]0xFEFF);if(-not $line){continue};if($line -notmatch '^[FBDNL] .+'){H024-Fail 'H024.LegacyJournalInvalid' (L11-T 'ui.a6aa9a04bf0f7c2c')};$rel=$line.Substring(2);H024-Path $Game $rel|Out-Null;$roots+=($rel -split '[\\/]')[0]}}}
 if($count -gt 1){H024-Fail 'H024.LegacyJournalAmbiguous' (L11-T 'ui.89a14c092d22cbd6')}
 foreach($mf in @('lemmylevni-modern.json','lemmylevni-daniel09.json')){$p=Join-Path $Game $mf;if(Test-Path -LiteralPath $p){$j=H024-Read $p;$roots+=@($j.roots)}}
 # Historical backup roots remain in place; shadow-only replay may consume its private copies.
 $roots=@($roots|Where-Object {$_ -notmatch '(backup|yedek)$'}|Sort-Object -Unique);H024-AssertRoots $roots $ExeName;return $roots
}
function H024-Reconstruct($Game,$Shadow,$Roots,$ExeName,$ExeHash,[bool]$KnownRemoved=$false){
 H024-CopyRoots $Game $Shadow $Roots
 foreach($name in @('lemmylevni-backup','lemmylevni-opennr-yedek','dlssnr-amd-backup','lemmylevni-modern-backup','lemmylevni-daniel09-backup','lemmylevni-h023-backup','lemmylevni-RTXMFG-Universal.json.backup','lemmylevni-RTXMFG-Universal.json.yedek')){
  $p=H024-Path $Game $name;if(Test-Path -LiteralPath $p){H024-Inventory $Game @($name)|Out-Null;Modern-Copy $p (Join-Path $Shadow $name)}
 }
 $h23=Join-Path $Shadow 'lemmylevni-h023-backup/receipt.json'
 if((Test-Path -LiteralPath $h23) -and -not($KnownRemoved -and -not(Test-Path -LiteralPath (Join-Path $Shadow 'lemmylevni-daniel09.json')))){
  $receipt=H024-Read $h23;$jp=Join-Path $Shadow 'lemmylevni-daniel09.json'
  if($receipt.schema -ne 2 -or $receipt.version -cne 'H023' -or $receipt.exeName -ine $ExeName -or $receipt.exe_sha256 -ne $ExeHash -or (H024-Hash $jp) -ne $receipt.journal_sha256 -or @($receipt.files).Count -ne 6){H024-Fail 'H024.H023HistoryInvalid' (L11-T 'ui.05c6b76fe189752e')}
  $names=@('dxgi.dll','OptiScaler/libxess_fg.dll','OptiScaler/libxell.dll','OptiScaler/plugins/MFGUnlocker.asi','OptiScaler.ini','RTXMFG-Universal.json');$i=0
  foreach($f in $receipt.files){if($f.path -cne $names[$i] -or $f.before_file -cne ('before/'+$i+'.bin') -or $f.after_file -cne ('after/'+$i+'.bin') -or $f.after -notmatch '^[0-9a-fA-F]{64}$' -or ($f.before -ne 'absent' -and $f.before -notmatch '^[0-9a-fA-F]{64}$')){H024-Fail 'H024.H023RecordsInvalid' (L11-T 'ui.db6f34620af5091d')}
   $backup=Join-Path $Shadow 'lemmylevni-h023-backup';$after=H024-Path $backup $f.after_file;if((H024-Hash $after) -ne $f.after){H024-Fail 'H024.H023AfterChanged' (L11-T 'ui.059675267c608971')}
   $dst=H024-Path $Shadow $f.path
   if($i -lt 4 -and (H024-Hash $dst) -ne $f.after){H024-Fail 'H024.H023RuntimeChanged' (L11-T 'ui.f4546acfc0aecd0f')}
   if($f.before -ne 'absent'){$before=H024-Path $backup $f.before_file;if((H024-Hash $before) -ne $f.before){H024-Fail 'H024.H023OriginalChanged' (L11-T 'ui.998f188981c7f002')};Copy-Item -LiteralPath $before -Destination $dst -Force}else{if(Test-Path -LiteralPath $dst){Remove-Item -LiteralPath $dst -Force}}
   $i++
  }
 }
 foreach($name in @('daniel09','modern')){
  $jp=Join-Path $Shadow ('lemmylevni-'+$name+'.json');$backup=Join-Path $Shadow ('lemmylevni-'+$name+'-backup')
  if(Test-Path -LiteralPath $jp){$j=H024-Read $jp;H024-AssertRoots @($j.roots) $ExeName
   if($name -eq 'daniel09'){H024-AssertLegacyEngineJournal $j $backup $ExeName}else{Modern-AssertOriginal $backup $j}
   Modern-Restore (Join-Path $backup 'original') $Shadow @($j.roots);Remove-Item -LiteralPath $jp -Force
  }elseif((Test-Path -LiteralPath $backup) -and -not $KnownRemoved){H024-Fail 'H024.LegacyBackupUnjournaled' (L11-T 'ui.e2622191163ba737')}
 }
 Modern-ReplayMfg $Shadow
 foreach($pair in @(@('lemmylevni-install.txt','lemmylevni-backup'),@('lemmylevni-opennr-kurulum.txt','lemmylevni-opennr-yedek'),@('dlssnr-amd-install.txt','dlssnr-amd-backup'))){
  $mp=Join-Path $Shadow $pair[0];if(Test-Path -LiteralPath $mp){foreach($line in Get-Content -LiteralPath $mp){$line=$line.TrimStart([char]0xFEFF);if(-not $line){continue};if($line -notmatch '^[FBDNL] .+'){H024-Fail 'H024.ClassicHistoryInvalid' (L11-T 'ui.6dc2c3c3240cef2f')};$rel=$line.Substring(2);H024-Path $Shadow $rel|Out-Null;if($line.StartsWith('B ')){$bp=H024-Path (Join-Path $Shadow $pair[1]) $rel;if(-not(Test-Path -LiteralPath $bp)){H024-Fail 'H024.ClassicOriginalMissing' (L11-T 'ui.9349aa775f92b1ad')}}};Modern-Replay $Shadow $pair[0] $pair[1]}
 }
}
function H024-LoadState($History,$ExeName,$ExeHash){
 $p=Join-Path $History 'state.json';if(-not(Test-Path -LiteralPath $p)){return $null};$j=H024-Read $p
 if($j.schema -ne 1 -or $j.exeName -ine $ExeName -or $j.exeHash -ne $ExeHash -or $j.status -notin @('installed','undone','uninstalled')){H024-Fail 'H024.StateInvalid' (L11-T 'ui.5f888ec829cbfd23')}
 H024-AssertRoots @($j.roots) $ExeName
 foreach($name in @('before','original')){$ip=H024-Path $History ($j.generation+'/'+$name+'-inventory.json');if((H024-Hash $ip) -ne $j.($name+'Hash')){H024-Fail 'H024.BaselineChanged' (L11-T 'ui.1298d60549030d50')};H024-AssertInventory (H024-Path $History ($j.generation+'/'+$name)) @($j.roots) (H024-Read $ip)}
 return $j
}
function H024-Recover($History,$Game,$ExeName,$ExeHash,[int]$Bit=64){
 $p=Join-Path $History 'pending.json';if(-not(Test-Path -LiteralPath $p)){return}
 Write-Host (L11-T 'ui.fbb2cc3169ab94a1')
 $t=H024-Read $p;if($t.schema -ne 1 -or $t.exeName -ine $ExeName -or $t.exeHash -ne $ExeHash -or $t.phase -ne 'committing'){H024-Fail 'H024.PendingInvalid' (L11-T 'ui.daba1cb9a0d54bd2')}
 if($t.PSObject.Properties['layout']){Assert-H024Layout $t.layout $Bit|Out-Null}elseif($Bit -ne 64){H024-Fail 'H024.LayoutInvalid' (L11-T 'ui.b312fda10a6834bc')}
 Assert-H024InstallationClosed (Join-Path $Game $ExeName) $Bit
 H024-AssertRoots @($t.roots) $ExeName;$dir=H024-Path $History $t.transaction
 $inv=Join-Path $dir 'rollback-inventory.json';if((H024-Hash $inv) -ne $t.rollbackHash){H024-Fail 'H024.RecoveryInventoryChanged' (L11-T 'ui.84e357fc09852344')};H024-AssertInventory (Join-Path $dir 'rollback') @($t.roots) (H024-Read $inv)
 $state=Join-Path $History 'state.json';$previous=Join-Path $dir 'state-before.json'
 if($t.stateBeforeHash -and (H024-Hash $previous) -ne $t.stateBeforeHash){H024-Fail 'H024.RecoveryStateChanged' (L11-T 'ui.54f638e3cf2a0a7c')}
 # Capture even unknown/partially written files before recovery removes any root.
 $archive=Join-Path $History ('recovered-'+[guid]::NewGuid().ToString('N'));H024-CopyRoots $Game $archive @($t.roots)
 H024-ReplaceRoots (Join-Path $dir 'rollback') $Game @($t.roots)

 if(Test-Path -LiteralPath $previous){H024-WriteJson $state (H024-Read $previous)}elseif(Test-Path -LiteralPath $state){Remove-Item -LiteralPath $state -Force}
 Remove-Item -LiteralPath $p -Force
}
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

function Invoke-H024 {
 [CmdletBinding()]param([Parameter(Mandatory=$true)][string]$Package,[Parameter(Mandatory=$true)][string]$Target,[ValidateSet('install','undo','uninstall','recover','status','update','rollback')][string]$Action='install',[string]$Engine='mochizuki',[string]$Language='tr',[string]$Models='',[string]$ModelDll='',[string]$Binding='',[string]$Mode='auto',[ValidateSet('auto','dx9','dxgi','opengl')][string]$X86Api='auto',[string]$UpdatePath='',[string]$UpdateUri='',[string]$UpdateSha256='',[string]$Entry='auto')
 $ErrorActionPreference='Stop'
 . (Join-Path $Package 'installer/modern.ps1');. (Join-Path $Package 'installer/common.ps1')
 $Package=H024-Plain $Package;$Target=H024-Plain $Target;$Game=Split-Path -Parent $Target;$exeName=Split-Path -Leaf $Target
 if(-not(Test-Path -LiteralPath $Target -PathType Leaf) -or [IO.Path]::GetExtension($Target) -ine '.exe'){H024-Fail 'H024.TargetInvalid' (L11-T 'ui.d4165130c21d3633')}
 if((Test-PathInside $Game $Package) -or (Test-PathInside $Package $Game)){H024-Fail 'H024.TargetOverlapsPackage' (L11-T 'ui.c34fde8bf8c48846')}
 $pe=if($Action -in @('install','update')){Get-H024TargetPe $Target}else{Get-H024Pe $Target};$X86Api=$X86Api.ToLowerInvariant();$Entry=$Entry.ToLowerInvariant()
 Assert-H024EntryArguments $pe.bit $X86Api $Entry
 $sha=[Security.Cryptography.SHA256]::Create();try{$lockId=[BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($Game.ToUpperInvariant()))).Replace('-','')}finally{$sha.Dispose()}
 $mutex=New-Object Threading.Mutex($false,('Local\LemmylevniH024-'+$lockId));$owned=$false
 try{
  try{$owned=$mutex.WaitOne(0)}catch [Threading.AbandonedMutexException]{$owned=$true};if(-not $owned){H024-Fail 'H024.OperationBusy' (L11-T 'ui.98c98d5e064fee41')}
  Assert-H024InstallationClosed $Target $pe.bit;$exeHash=H024-Hash $Target;$History=H024-Path $Game 'lemmylevni-h024-history'
  H024-Recover $History $Game $exeName $exeHash $pe.bit
  if($Action -eq 'recover'){return}
  $state=H024-LoadState $History $exeName $exeHash
  if($Action -ne 'install' -and (-not $state -or $state.status -ne 'installed')){H024-Fail 'H024.NotInstalled' (L11-T 'ui.65da04a8c6c68812')}
  if($state -and $state.status -eq 'installed'){
   if($state.PSObject.Properties['layout']){$layout=Assert-H024Layout $state.layout $pe.bit}
   elseif($pe.bit -eq 64){$layout=New-H024Layout 64}
   else{H024-Fail 'H024.LayoutInvalid' (L11-T 'ui.e3311fe20faa29f1')}
   if($Action -eq 'install' -and $X86Api -ne 'auto' -and $X86Api -cne $layout.x86Api){H024-Fail 'H024.FootprintChanged' (L11-T 'ui.a48c97dc640ab1fa')}
   if($Action -eq 'install' -and $Entry -ne 'auto' -and $Entry -cne (Get-H024LayoutEntry $layout)){H024-Fail 'H024.FootprintChanged' (L11-T 'ui.a48c97dc640ab1fa')}
  }else{$layout=Resolve-H024Layout $Target $pe.bit $X86Api $Entry}
  if($Action -eq 'status'){L11-ShowComponents $Game $layout $state;return}
  if($Action -eq 'update'){
   H024-VerifyPackage $Package|Out-Null;$updateSource=L11-OpenUpdateSource $UpdatePath $UpdateUri $UpdateSha256
   try{L11-Update $Game $Target $History $layout $state $updateSource.directory}finally{if($updateSource.temporary -and (Test-Path -LiteralPath $updateSource.temporary)){Remove-Item -LiteralPath $updateSource.temporary -Recurse -Force}}
   return
  }
  if($Action -eq 'rollback'){if(L11-Rollback $Game $Target $History $layout $state){return};$Action='undo'}
  if($Action -eq 'install'){Assert-H024InstallApi $Target $layout ([bool]($state -and $state.status -eq 'installed'))}
  Write-Host (L11-T 'ui.4379c8407fc2e066')
  $packageHash=H024-VerifyPackage $Package;$map=H024-RuntimeMap $Package
  if($Action -eq 'install'){Assert-H024Transport $Package $layout;H155-EnsurePrerequisites $Package}
  $legacyRoots=@(H024-LegacyRoots $Game $exeName)
  if($Action -eq 'install'){Assert-H024LegacyTransport $Game $layout}
  if($state -and $state.status -eq 'installed'){
   # Install retires live legacy journals. LoadState already verified this
   # immutable baseline, which retains their original owned-root declarations.
   $legacyRoots+=@(H024-LegacyRoots (H024-Path $History ($state.generation+'/before')) $exeName)
  }
  $managed=@(H024-ManagedRoots $map $layout)
  $roots=@($managed+$legacyRoots|Sort-Object -Unique)
  if($state -and $state.status -eq 'installed'){if((H024-Json $roots) -cne (H024-Json @($state.roots))){H024-Fail 'H024.FootprintChanged' (L11-T 'ui.7902e7d156443e4f')}}
  H024-AssertRoots $roots $exeName
  $watched=@('lemmylevni-backup','lemmylevni-opennr-yedek','dlssnr-amd-backup','lemmylevni-modern-backup','lemmylevni-daniel09-backup','lemmylevni-h023-backup');$historyBefore=@(H024-Inventory $Game $watched)
  $before=@(H024-Inventory $Game $roots);$tmp=Join-Path ([IO.Path]::GetTempPath()) ('h024-'+[guid]::NewGuid().ToString('N'));[IO.Directory]::CreateDirectory($tmp)|Out-Null
  try{
   H024-CopyRoots $Game (Join-Path $tmp 'rollback') $roots;H024-AssertInventory (Join-Path $tmp 'rollback') $roots $before
   $stage=Join-Path $tmp 'stage'
   if($Action -eq 'install'){
    Write-Host (L11-T 'ui.2ac5175b7e297262')
    H024-CopyRoots (Join-Path $tmp 'rollback') $stage $roots
    $runtime=H024-RuntimeRoot $stage $layout;$runtimeGame=H024-RuntimeRoot $Game $layout
    $existingIni=Test-Path -LiteralPath (Join-Path $runtime 'OptiScaler.ini')
    foreach($row in $map){$dst=H024-Path $runtime $row[0]
     if((H155-PreserveRuntimeConfig $row[0]) -and (Test-Path -LiteralPath $dst -PathType Leaf)){continue}
     Modern-Copy (H024-Path $Package $row[2]) $dst;if((H024-Hash $dst) -ne $row[1]){H024-Fail 'H024.RuntimeSourceChanged' (L11-T 'ui.41e070760a68cdd6')}
    }
    H024-QuarantineLegacyNrPlugin $runtime
    $hostName=H024-HostName $layout
    Modern-Copy (Join-Path $Package 'opennr/OptiScaler.dll') (Join-Path $runtime $hostName)
    if($pe.bit -eq 32){
     Modern-Copy (H024-Path $Package ('opennr/x86/'+$layout.proxy)) (Join-Path $stage $layout.proxy)
     Modern-Copy (H024-Path $Package 'opennr/x86/OptiScalerDx9Host.exe') (Join-Path $runtime 'OptiScalerDx9Host.exe')
    }
    foreach($name in @('OptiScaler.ini','dlssnr-amd.ini')){if(-not(Test-Path -LiteralPath (Join-Path $runtime $name))){Modern-Copy (Join-Path $Package ('opennr/'+$name)) (Join-Path $runtime $name)}}
    H024-OptimizedDefault $runtime
    if($pe.bit -eq 32){H024-X86Profile (Join-Path $runtime 'OptiScaler.ini') $Engine $Language $existingIni $Mode}else{H024-Profile (Join-Path $runtime 'OptiScaler.ini') $Engine $Language $Mode $existingIni}
    $assets=Prepare-H024Assets $Package $runtime $Game $Engine $Models $ModelDll $Binding -RuntimeGame $runtimeGame -StageRoot $stage
    H024-RetireEngineFiles $runtime
    H024-MfgProfile $runtime
    $runtimeRecords=@();foreach($row in $map){$file=Join-Path $runtime $row[0];$runtimeRecords+=@{path=$row[0];sha256=$(if(H155-PreserveRuntimeConfig $row[0]){H024-Hash $file}else{$row[1].ToLowerInvariant()});bytes=(Get-Item -LiteralPath $file).Length}}
    $runtimeRecords+=@{path=$hostName;sha256=(H024-Hash (Join-Path $runtime $hostName));bytes=(Get-Item -LiteralPath (Join-Path $runtime $hostName)).Length}
    if($pe.bit -eq 32){$runtimeRecords+=@{path='OptiScalerDx9Host.exe';sha256=(H024-Hash (Join-Path $runtime 'OptiScalerDx9Host.exe'));bytes=(Get-Item -LiteralPath (Join-Path $runtime 'OptiScalerDx9Host.exe')).Length}}
    # H024 is the durable asset schema consumed by the C++ engine picker;
    # product versions must never replace this technical contract identifier.
    H024-WriteJson (Join-Path $runtime 'OptiScaler/h024-assets.json') @{schema=1;release='H024';product_version='2.0.0';package_sha256=$packageHash;layout=$layout;runtime_files=$runtimeRecords;model_files=@($assets.files);available=@{mochizuki=[bool]$assets.mochizuki};model_source=$assets.model_source;int4=$assets['int4']}
    L11-RecordComponents $Package $stage $layout $assets
    H156-DescribeAssets $stage $layout
    H024-PreserveEquivalentAssets $runtimeGame $runtime
    # Old active journals must not uninstall the new footprint. They remain in the immutable before snapshot.
    foreach($mf in @('lemmylevni-install.txt','lemmylevni-opennr-kurulum.txt','dlssnr-amd-install.txt','lemmylevni-modern.json','lemmylevni-daniel09.json','lemmylevni-mfg.txt')){if(Test-Path -LiteralPath (Join-Path $stage $mf)){Remove-Item -LiteralPath (Join-Path $stage $mf) -Force}}
    if(-not $state -or $state.status -ne 'installed'){
     $knownRemoved=$state -and $state.status -eq 'uninstalled'
     $original=Join-Path $tmp 'original';H024-Reconstruct $Game $original $roots $exeName $exeHash $knownRemoved
     $gen='generation-'+[guid]::NewGuid().ToString('N');$state=[pscustomobject]@{schema=1;generation=$gen;exeName=$exeName;exeHash=$exeHash;roots=$roots;beforeHash='';originalHash='';status='installed';engine=$Engine;packageHash=$packageHash}
     foreach($name in @('before','original')){$source=if($name -eq 'before'){Join-Path $tmp 'rollback'}else{$original};H024-CopyRoots $source (Join-Path $tmp ('generation/'+$name)) $roots;H024-WriteJson (Join-Path $tmp ('generation/'+$name+'-inventory.json')) @(H024-Inventory $source $roots);$state.($name+'Hash')=H024-Hash (Join-Path $tmp ('generation/'+$name+'-inventory.json'))}
    }
    $state.status='installed';$state.engine=$Engine;$state.packageHash=$packageHash
    $state|Add-Member -NotePropertyName layout -NotePropertyValue $layout -Force
    $state|Add-Member -NotePropertyName componentsHash -NotePropertyValue (H024-Hash (L11-RegistryPath $stage $layout)) -Force
    $state|Add-Member -NotePropertyName assetsHash -NotePropertyValue (H024-Hash (Join-Path $runtime 'OptiScaler/h024-assets.json')) -Force
   }else{
    $source=H024-Path $History ($state.generation+'/'+$(if($Action -eq 'undo'){'before'}else{'original'}));H024-CopyRoots $source $stage $roots
    H200-PreserveUserFiles (Join-Path $tmp 'rollback') $stage $layout $Game $map $roots
    $state.status=if($Action -eq 'undo'){'undone'}else{'uninstalled'}
   }
   Write-Host (L11-T 'ui.17dbbb5cc83096fd')
   H024-Observe prepared
   Assert-H024InstallationClosed $Target $pe.bit;if((H024-Hash $Target) -ne $exeHash){H024-Fail 'H024.TargetChanged' (L11-T 'ui.5501833302e3dd97')};H024-AssertInventory $Game $roots $before;H024-AssertInventory $Game $watched $historyBefore
   $transaction='transaction-'+[guid]::NewGuid().ToString('N');$tx=Join-Path $History $transaction
   H024-CopyRoots (Join-Path $tmp 'rollback') (Join-Path $tx 'rollback') $roots;H024-WriteJson (Join-Path $tx 'rollback-inventory.json') $before
   if(Test-Path -LiteralPath (Join-Path $History 'state.json')){Copy-Item -LiteralPath (Join-Path $History 'state.json') -Destination (Join-Path $tx 'state-before.json')}
   if(Test-Path -LiteralPath (Join-Path $tmp 'generation')){Modern-Copy (Join-Path $tmp 'generation') (Join-Path $History $state.generation)}
   H024-AssertInventory (Join-Path $tx 'rollback') $roots $before
   if($Action -eq 'install'){
    $after=@(H024-Inventory $stage $roots)
    L11-SaveOperation $tx $roots $before $after install @()
    # An identical reinstall must not hide the preceding real upgrade behind
    # an empty rollback plan. Its recovery snapshot is still committed below.
    if((H024-Json $before) -cne (H024-Json $after)){
     $state|Add-Member -NotePropertyName lastTransaction -NotePropertyValue $transaction -Force
     $state|Add-Member -NotePropertyName lastOperationHash -NotePropertyValue (H024-Hash (Join-Path $tx 'operation.json')) -Force
    }
   }
   $pending=@{schema=1;transaction=$transaction;phase='committing';exeName=$exeName;exeHash=$exeHash;layout=$layout;roots=$roots;rollbackHash=(H024-Hash (Join-Path $tx 'rollback-inventory.json'));stateBeforeHash=$(if(Test-Path -LiteralPath (Join-Path $tx 'state-before.json')){H024-Hash (Join-Path $tx 'state-before.json')}else{''})}
   H024-WriteJson (Join-Path $History 'pending.json') $pending
   try{
    H024-Observe pending
    # The rollback snapshot doubles as a durable archive of changed/new user files.
    H024-ReplaceRoots $stage $Game $roots -Checkpoints
    H024-Observe written;H024-AssertInventory $Game $roots @(H024-Inventory $stage $roots)
    H024-WriteJson (Join-Path $History 'state.json') $state;H024-Observe receipt
    Remove-Item -LiteralPath (Join-Path $History 'pending.json') -Force
   }catch{$failure=$_;H024-Recover $History $Game $exeName $exeHash $pe.bit;throw $failure}
  }finally{if(Test-Path -LiteralPath $tmp){Remove-Item -LiteralPath $tmp -Recurse -Force}}
  if($Action -eq 'install'){
   Write-Host (L11-T 'ui.2ad3679163b4a729')
   if($assets['int4']){Write-Host $assets[(L11-T 'ui.19f12f3f0c0be925')].message -ForegroundColor $(if($assets['int4'].files_ready){'Green'}else{'Yellow'})}
   Write-Host (L11-T 'ui.c515ae1efd617819')
  }elseif($Action -eq 'undo'){Write-Host (L11-T 'ui.a76703841597ae50')}
  else{Write-Host (L11-T 'ui.7d532738215de643')}
 }finally{if($owned){$mutex.ReleaseMutex()};$mutex.Dispose()}
}
