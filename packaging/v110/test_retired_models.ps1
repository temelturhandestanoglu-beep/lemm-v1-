param([Parameter(Mandatory=$true)][string]$Out)
$ErrorActionPreference='Stop'
function H024-Plain($Path){[IO.Path]::GetFullPath($Path)}
function H024-Fail($Code,$Message){throw ($Code+': '+$Message)}
. (Join-Path $PSScriptRoot 'mochi-assets.ps1')
if(Test-Path -LiteralPath $Out){throw 'Use a new evidence directory'}
[IO.Directory]::CreateDirectory($Out)|Out-Null
$results=New-Object System.Collections.Generic.List[object]
function Check($Name,$Action){
 try{& $Action;$results.Add(@{name=$Name;passed=$true})}
 catch{$results.Add(@{name=$Name;passed=$false;error=$_.Exception.Message})}
}
function Assert($Condition,$Message){if(-not $Condition){throw $Message}}
Check 'official seven weights only' {
 $pins=Get-Mochi110Pins
 Assert ($pins.Count -eq 7) 'Retired model preparation is still enabled'
 Assert (-not @($pins.Keys|Where-Object{$_ -match 'legacy104|experimental'}).Count) 'Retired model pin still present'
 Assert ($pins.Contains('dlssnr-amd/CC_SMALL_FP8_OPTIMIZED_INT4_SINK.bin')) 'Official optimized weights were removed'
}
$cases=@(
 @{name='old experimental';model='experimental';schema='';flags='';want='CC_SMALL_FP8'},
 @{name='schema110 experimental';model='CC_SMALL_FP8_EXPERIMENTAL';schema='110';flags='';want='CC_SMALL_FP8'},
 @{name='old int4 flag';model='CC_SMALL_FP8';schema='';flags="MochizukiInt4=true`n";want='CC_SILVER_AARDWOLD'},
 @{name='schema110 int4 marker';model='CC_SILVER_AARDWOLD';schema='110';flags='';marker='legacy_int4';want='CC_SILVER_AARDWOLD'},
 @{name='official small optimized';model='CC_SMALL_FP8_OPTIMIZED';schema='110';flags='';want='CC_SMALL_FP8_OPTIMIZED'},
 @{name='official silver optimized';model='CC_SILVER_AARDWOLD_OPTIMIZED';schema='110';flags='';want='CC_SILVER_AARDWOLD_OPTIMIZED'},
 @{name='schema110 experimental stale original';model='experimental';schema='110';flags="MochizukiOriginalModel=true`n";want='CC_SMALL_FP8'},
 @{name='schema110 experimental stale int4';model='experimental';schema='110';flags="MochizukiInt4=true`n";want='CC_SMALL_FP8'},
 @{name='old legacy int4 model';model='LEGACY_INT4';schema='';flags='';want='CC_SILVER_AARDWOLD'},
 @{name='old mixed int4 model';model='CC_SILVER_AARDWOLD_INT4_MIXED';schema='';flags='';want='CC_SILVER_AARDWOLD'},
 @{name='schema110 mixed int4 model';model='CC_SILVER_AARDWOLD_INT4_MIXED';schema='110';flags='';want='CC_SILVER_AARDWOLD'},
 @{name='schema110 native mixed int4 stale original';model='CC_SILVER_AARDWOLD_INT4_MIXED';schema='110';adapter='native';flags="MochizukiOriginalModel=true`n";optimized=1;want='CC_SILVER_AARDWOLD'},
 @{name='schema110 int4 stale original optimized';model='LEGACY_INT4';schema='110';flags="MochizukiOriginalModel=true`n";optimized=1;want='CC_SILVER_AARDWOLD'},
 @{name='schema110 native missing model old int4';omitModel=$true;schema='110';adapter='native';flags="MochizukiInt4=true`n";want='CC_SILVER_AARDWOLD'},
 @{name='schema110 compatibility missing model old original';omitModel=$true;schema='110';flags="MochizukiOriginalModel=true`n";want='CC_SILVER_AARDWOLD'}
)
foreach($adapter in @('native','compatibility')){
 foreach($model in @('CC_SMALL_FP8','CC_SILVER_AARDWOLD','CC_SMALL_FP8_OPTIMIZED','CC_SILVER_AARDWOLD_OPTIMIZED')){
  foreach($level in 0..3){
   foreach($flag in @('MochizukiInt4','MochizukiOriginalModel')){
    $cases+=@{name="official $adapter $model level $level stale $flag";model=$model;schema='110';adapter=$adapter;
     flags="$flag=true`n";want=$model;level=$level}
   }
  }
 }
}
# Missing Model retains the old compatibility Optimized preference. Native
# defaults to Small; retired INT4 migration creates explicit base Silver.
foreach($route in @('compatibility','native','auto-compatibility','auto-native')){
 foreach($flag in @('none','original','int4','both')){
  foreach($optimized in 0..1){
   $isNative=$route -in @('native','auto-native')
   $flags=if($flag -eq 'none'){''}elseif($flag -eq 'original'){"MochizukiOriginalModel=true`n"}elseif($flag -eq 'int4'){"MochizukiInt4=true`n"}else{"MochizukiOriginalModel=true`nMochizukiInt4=true`n"}
   $cases+=@{name="missing model $route $flag optimized $optimized";omitModel=$true;schema='110';flags=$flags;optimized=$optimized;level=3;
    adapter=$(if($route -like 'auto-*'){'auto'}else{$route});wantAdapter=$(if($isNative){'native'}else{'compatibility'});
    tail=$(if($route -eq 'auto-native'){"[RenoDX]`nNRFrameReuse=true`n"}else{''});
    want=$(if($flag -in @('int4','both')){'CC_SILVER_AARDWOLD'}elseif($isNative){'CC_SMALL_FP8'}elseif($optimized){'CC_SILVER_AARDWOLD_OPTIMIZED'}else{'CC_SILVER_AARDWOLD'})}
  }
 }
}
foreach($row in $cases){
 $stage=Join-Path $Out ($row.name -replace ' ','-');[IO.Directory]::CreateDirectory($stage)|Out-Null
 $hostIni="[DlssNr]`nEnabled=true`nNrBackend=mochizuki`n"+$row.flags
 $network="; user comment`n[Network]`n"
 if(-not $row.omitModel){$network+='Model='+$row.model+"`n"}
 if($row.ContainsKey('optimized')){$network+='Optimized='+$row.optimized+"`n"}
 $network+="[Unknown]`nKeep=exact`n"
 if($row.schema){$adapter=if($row.adapter){$row.adapter}else{'compatibility'};$network+="[Lemmylevni]`nSettingsSchema="+$row.schema+"`nAdapter=$adapter`n"}
 if($row.marker){$network+='CompatibilityModel='+$row.marker+"`n"}
 if($row.ContainsKey('level')){$network+="[CC_SMALL_FP8_OPTIMIZED]`nLayers="+$row.level+"`n[CC_SILVER_AARDWOLD_OPTIMIZED]`nLayers="+$row.level+"`n"}
 if($row.tail){$network+=$row.tail}
 [IO.File]::WriteAllText((Join-Path $stage 'OptiScaler.ini'),$hostIni)
 [IO.File]::WriteAllText((Join-Path $stage 'dlssnr-amd.ini'),$network)
 Check $row.name {
  $selection=Get-Mochi110Selection $stage
  Assert ($selection.requests.Count -eq 1 -and $selection.requests[0].model -ceq $row.want) 'Selection did not retire the old model in the same family'
  if($row.wantAdapter){Assert ($selection.adapter -eq $row.wantAdapter) 'Automatic source adapter differs from runtime'}
  Assert (-not @($selection.required|Where-Object{$_ -match 'legacy104|experimental'}).Count) 'Retired file remains required'
  if($row.ContainsKey('level') -and $row.want -like '*_OPTIMIZED'){Assert ($selection.requests[0].layers -eq $row.level) 'Official optimized level changed'}
  Assert (([IO.File]::ReadAllText((Join-Path $stage 'dlssnr-amd.ini'))) -ceq $network) 'Readiness reader changed user bytes'
 }
}
$failed=@($results|Where-Object{-not $_.passed})
$report=@{passed=($failed.Count -eq 0);cases=$results.ToArray();powershell_executed=$true;windows_executed=([Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT)}
[IO.File]::WriteAllText((Join-Path $Out 'results.json'),($report|ConvertTo-Json -Depth 12))
$results|ForEach-Object{Write-Output ($_.name+': '+$_.passed+' '+$_.error)}
if($failed.Count){exit 1}
