param(
 [Parameter(Mandatory=$true)][string]$Out,
 [Parameter(Mandatory=$true)][string]$BaselinePackage,
 [Parameter(Mandatory=$true)][string]$ModelPool,
 [string]$ManifestPath=(Join-Path $PSScriptRoot '../../provenance/mochi110-assets.json'),
 [string]$HelperPath=(Join-Path $PSScriptRoot 'mochi-retired-assets.ps1')
)
$ErrorActionPreference='Stop'
if(Test-Path -LiteralPath $Out){throw 'Use a new evidence directory'}
[IO.Directory]::CreateDirectory($Out)|Out-Null
. $HelperPath
$manifest=[IO.File]::ReadAllText($ManifestPath)|ConvertFrom-Json
$results=New-Object System.Collections.Generic.List[object]
function Assert-RetiredTest($Condition,$Message){if(-not $Condition){throw $Message}}
function Check-RetiredTest($Name,$Action){
 try{& $Action;$results.Add(@{name=$Name;passed=$true})}
 catch{$results.Add(@{name=$Name;passed=$false;error=$_.Exception.Message})}
}
function Hash-RetiredTest($Path){(Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()}
function Link-RetiredTest($Source,$Destination){
 [IO.Directory]::CreateDirectory((Split-Path -Parent $Destination))|Out-Null
 # All fixture inputs and outputs may share a filesystem. Never mutate links:
 # cleanup unlinks its own stage name, leaving source and rollback bytes intact.
 try{New-Item -ItemType HardLink -Path $Destination -Target $Source -ErrorAction Stop|Out-Null}
 catch{[IO.File]::Copy($Source,$Destination,$false)}
}
function Text-RetiredTest($Path,$Text){
 [IO.Directory]::CreateDirectory((Split-Path -Parent $Path))|Out-Null
 [IO.File]::WriteAllText($Path,$Text)
}
function Snapshot-RetiredTest($Root){
 $values=[ordered]@{}
 foreach($file in @(Get-ChildItem -LiteralPath $Root -File -Recurse|Sort-Object FullName)){
  $values[$file.FullName.Substring($Root.Length+1).Replace('\','/')]=Hash-RetiredTest $file.FullName
 }
 return ($values|ConvertTo-Json -Compress)
}
function CopySnapshot-RetiredTest($From,$To){
 [IO.Directory]::CreateDirectory($To)|Out-Null
 foreach($file in Get-ChildItem -LiteralPath $From -File -Recurse){
  Link-RetiredTest $file.FullName (Join-Path $To $file.FullName.Substring($From.Length+1))
 }
}
$exp='aco/experimental/records/0401a3f73822ebd4.nrp'
$changed='aco/experimental/records/05a24ec73dacc552.nrp'
$same='aco/int4/records/0401a3f73822ebd4.nrp'
$different='aco/int4/shaders/g_attn.spv'
$weights=@{
 'dlssnr.bin'='2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd'
 'dlssnr-small.bin'='7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33'
 'dlssnr-int4.bin'='22a0e2d3db1c2101a67e0d9aad066e0916afbc32cba47820f5ad24d46602319c'
 'dlssnr-small-experimental.bin'='8bf68796d0994b543e539ce239b2914459c0d4a53fb48dbc1bfc392b08050755'
}
foreach($name in $weights.Keys){
 Assert-RetiredTest ((Hash-RetiredTest (Join-Path $ModelPool ('legacy104/'+$name))) -ceq $weights[$name]) ('Fixture weight identity differs: '+$name)
}
$layoutReports=@()
foreach($layout in @('x64','x86')){
 $case=Join-Path $Out $layout;$stage=Join-Path $case 'stage'
 $runtime=if($layout -eq 'x64'){$stage}else{Join-Path $stage 'OptiScaler64'}
 [IO.Directory]::CreateDirectory($runtime)|Out-Null
 $mustRemove=New-Object System.Collections.Generic.List[string]
 foreach($prefix in @('dlssnr-amd/','dlssnr-amd/legacy104/')){
  foreach($relative in @($exp,'int4/settings.txt')){
   $row=$manifest.retired_legacy_models.files.PSObject.Properties[$relative].Value
   $assetSource=Join-Path $BaselinePackage $row.source
   Assert-RetiredTest ((Hash-RetiredTest $assetSource) -ceq $row.sha256) ('Fixture asset identity differs: '+$relative)
   Link-RetiredTest $assetSource (Join-Path $runtime ($prefix+$relative))
   if(($prefix+$relative) -ne 'dlssnr-amd/legacy104/int4/settings.txt'){$mustRemove.Add($prefix+$relative)}
  }
  Text-RetiredTest (Join-Path $runtime ($prefix+$changed)) 'User changed this previously known file.'
  foreach($name in $weights.Keys){
   Link-RetiredTest (Join-Path $ModelPool ('legacy104/'+$name)) (Join-Path $runtime ($prefix+$name))
   if($name -in @('dlssnr-int4.bin','dlssnr-small-experimental.bin')){$mustRemove.Add($prefix+$name)}
  }
 }
 foreach($relative in @($same,$different)){
  $assetSource=Join-Path $BaselinePackage ('mochi110/dlssnr-amd/'+$relative)
  $expected=$manifest.files.PSObject.Properties[('dlssnr-amd/'+$relative)].Value.sha256
  Assert-RetiredTest ((Hash-RetiredTest $assetSource) -ceq $expected) ('Official fixture identity differs: '+$relative)
  Link-RetiredTest $assetSource (Join-Path $runtime ('dlssnr-amd/'+$relative))
 }
 $custom='dlssnr-amd/legacy104/shaders/runtime/runtime_dehalo.spv'
 Link-RetiredTest (Join-Path $BaselinePackage 'opennr/dlssnr-amd/shaders/runtime/runtime_dehalo.spv') (Join-Path $runtime $custom)
 Link-RetiredTest (Join-Path $ModelPool 'CC_SMALL_FP8_OPTIMIZED_INT4.bin') (Join-Path $runtime 'dlssnr-amd/CC_SMALL_FP8_OPTIMIZED_INT4.bin')
 Text-RetiredTest (Join-Path $runtime 'dlssnr-amd/legacy104/experimental/user-note.txt') 'Private file, not an installer asset.'
 Text-RetiredTest (Join-Path $runtime 'OptiScaler/profiles/user.ini') "[Profile]`nUser=preserve exact`n"
 Text-RetiredTest (Join-Path $runtime 'dlssnr-amd.ini') "; saved profile comment`n[Network]`nModel=experimental`n[Keys]`nMenu=F5`n"
 Text-RetiredTest (Join-Path $runtime 'compat-model-tools/dlssnr-int4-weights.exe') 'Unmanaged user file: not an installed tool.'
 $directoryCollision='dlssnr-amd/legacy104/'+$same+'/private.txt'
 Text-RetiredTest (Join-Path $runtime $directoryCollision) 'A user directory occupies an old file name.'
 $directoryHash=Hash-RetiredTest (Join-Path $runtime $directoryCollision)
 $preserve=@(('dlssnr-amd/'+$same),('dlssnr-amd/'+$different),
  ('dlssnr-amd/'+$changed),('dlssnr-amd/legacy104/'+$changed),
  'dlssnr-amd/legacy104/int4/settings.txt',$custom,
  'dlssnr-amd/CC_SMALL_FP8_OPTIMIZED_INT4.bin',
  'dlssnr-amd/dlssnr.bin','dlssnr-amd/dlssnr-small.bin',
  'dlssnr-amd/legacy104/dlssnr.bin','dlssnr-amd/legacy104/dlssnr-small.bin',
  'dlssnr-amd/legacy104/experimental/user-note.txt','OptiScaler/profiles/user.ini',
  'dlssnr-amd.ini','compat-model-tools/dlssnr-int4-weights.exe')
 $expectedPreserved=@{};foreach($relative in $preserve){$expectedPreserved[$relative]=Hash-RetiredTest (Join-Path $runtime $relative)}
 $before=Snapshot-RetiredTest $stage;$rollback=Join-Path $case 'rollback'
 CopySnapshot-RetiredTest $stage $rollback
 # This fixture uses the actual three-column runtime-map shape and deliberately
 # protects one old known pin, independently of the official manifest.
 # Official-overlap paths above are absent here to exercise inventory protection.
 $map=@(,@('dlssnr-amd/legacy104/int4/settings.txt','bf6262a000c5f00a04e3a42e0099595cbcf83df8b834cd06527a8619b17ae52a','current/settings.txt'))
 $cleanup=Remove-Mochi110RetiredAssets -Runtime $runtime -ManifestPath $ManifestPath -RuntimeMap $map
 Check-RetiredTest ($layout+' removes known old graph assets and both retired weights in both namespaces') {
  foreach($relative in $mustRemove){Assert-RetiredTest (-not(Test-Path -LiteralPath (Join-Path $runtime $relative))) ('Known retired file survived: '+$relative)}
  Assert-RetiredTest (@($cleanup.removed).Count -eq $mustRemove.Count) 'Removal receipt differs from actual deletions'
 }
 Check-RetiredTest ($layout+' preserves official overlaps, standard base aliases, user changes, profiles, custom shaders and unmanaged tools') {
  foreach($relative in $preserve){
   Assert-RetiredTest (Test-Path -LiteralPath (Join-Path $runtime $relative) -PathType Leaf) ('Preserved file was removed: '+$relative)
   Assert-RetiredTest ((Hash-RetiredTest (Join-Path $runtime $relative)) -ceq $expectedPreserved[$relative]) ('Preserved file changed: '+$relative)
  }
 }
 Check-RetiredTest ($layout+' preserves a directory occupying a retired file path') {
  Assert-RetiredTest ((Hash-RetiredTest (Join-Path $runtime $directoryCollision)) -ceq $directoryHash) 'Cleanup recursed into a user directory'
  Assert-RetiredTest (@($cleanup.preserved_nonfiles|Where-Object {$_.reason -eq 'not_file'}).Count -eq 1) 'Directory preservation was not reported'
 }
 Check-RetiredTest ($layout+' leaves rollback snapshot byte-identical') {
  Assert-RetiredTest ((Snapshot-RetiredTest $rollback) -ceq $before) 'Rollback bytes changed'
 }
 $after=Snapshot-RetiredTest $stage
 $again=Remove-Mochi110RetiredAssets -Runtime $runtime -ManifestPath $ManifestPath -RuntimeMap $map
 Check-RetiredTest ($layout+' repeated preparation is idempotent') {
  Assert-RetiredTest (@($again.removed).Count -eq 0) 'Second preparation removed more files'
  Assert-RetiredTest ((Snapshot-RetiredTest $stage) -ceq $after) 'Second preparation changed stage bytes'
 }
 $restored=Join-Path $case 'restored';CopySnapshot-RetiredTest $rollback $restored
 Check-RetiredTest ($layout+' original snapshot can restore every removed byte') {
  Assert-RetiredTest ((Snapshot-RetiredTest $restored) -ceq $before) 'Restored snapshot differs'
 }
 $layoutReports+=@{layout=$layout;first=$cleanup;second=$again;rollback_verified=($before -ceq (Snapshot-RetiredTest $rollback))}
}
$negative=Join-Path $Out 'negative';[IO.Directory]::CreateDirectory($negative)|Out-Null
$probe=Join-Path $negative 'dlssnr-amd/aco/experimental/records/probe.nrp';Text-RetiredTest $probe 'known pin'
$outside=Join-Path $Out 'outside.txt';Text-RetiredTest $outside 'outside remains exact'
$probeHash=Hash-RetiredTest $probe;$outsideHash=Hash-RetiredTest $outside
$bad=@{files=@{};retired_legacy_models=@{files=[ordered]@{'aco/experimental/records/probe.nrp'=@{sha256=$probeHash};'../outside.txt'=@{sha256=$outsideHash}}}}
$badPath=Join-Path $Out 'unsafe-manifest.json';[IO.File]::WriteAllText($badPath,($bad|ConvertTo-Json -Depth 8))
Check-RetiredTest 'unsafe manifest rejects before any deletion' {
 $rejected=$false;try{Remove-Mochi110RetiredAssets -Runtime $negative -ManifestPath $badPath -RuntimeMap $map|Out-Null}catch{$rejected=$true}
 Assert-RetiredTest $rejected 'Unsafe path was accepted'
 Assert-RetiredTest ((Hash-RetiredTest $probe) -ceq $probeHash) 'Earlier valid candidate deleted before complete validation'
 Assert-RetiredTest ((Hash-RetiredTest $outside) -ceq $outsideHash) 'Cleanup escaped staged runtime'
}
Check-RetiredTest 'empty protection map rejects before deletion' {
 $rejected=$false;try{Remove-Mochi110RetiredAssets -Runtime $negative -ManifestPath $ManifestPath -RuntimeMap @()|Out-Null}catch{$rejected=$true}
 Assert-RetiredTest $rejected 'Missing current runtime protection was accepted'
 Assert-RetiredTest ((Hash-RetiredTest $probe) -ceq $probeHash) 'Rejected invocation changed stage'
}
$receiptAssets=@{mochizuki=$false;model_source=@{model_file='external-source.dll';model_sha256=('a'*64)};
 files=@(@{path='dlssnr-amd/legacy104/dlssnr-int4.bin';sha256=$weights['dlssnr-int4.bin'];bytes=53211392},
         @{path=('dlssnr-amd/'+$changed);sha256=('b'*64);bytes=41},
         @{path='dlssnr-amd/legacy104/int4/settings.txt';sha256=('c'*64);bytes=210},
         @{path='dlssnr-amd/user-private.bin';sha256=('d'*64);bytes=17});
 int4=@{files_ready=$true;reason='files_ready';classic_model_verified=$true;int4_model_verified=$true;
        classic_source_eligible=$true;classic_recovery_requested=$true;missing_files=@('old-path');hardware_verified=$true;private_field='retain'};
 mochi110=@{available=@{CC_SMALL_FP8=$true};private_field='retain official state'};private_field='retain root'}
$keptRows=($receiptAssets.files|Select-Object -Skip 1|ConvertTo-Json -Depth 8 -Compress)
$sourceBefore=$receiptAssets.model_source|ConvertTo-Json -Compress
$officialBefore=$receiptAssets.mochi110|ConvertTo-Json -Depth 8 -Compress
$receiptAfter=Update-Mochi110RetiredReceipt -Assets $receiptAssets -Cleanup $layoutReports[0].first
Check-RetiredTest 'receipt removes only paths actually removed by cleanup' {
 Assert-RetiredTest (@($receiptAfter.files).Count -eq 3) 'Removed file remains in receipt or a retained row was dropped'
 Assert-RetiredTest (($receiptAfter.files|ConvertTo-Json -Depth 8 -Compress) -ceq $keptRows) 'Changed, protected or private receipt rows changed'
}
Check-RetiredTest 'receipt marks retired INT4 unavailable and preserves unrelated metadata' {
 Assert-RetiredTest ($receiptAfter.int4.files_ready -eq $false -and $receiptAfter.int4.reason -ceq 'retired' -and
  $receiptAfter.int4.int4_model_verified -eq $false -and $receiptAfter.int4.classic_recovery_requested -eq $false -and
  $receiptAfter.int4.hardware_verified -eq $false -and @($receiptAfter.int4.missing_files).Count -eq 0) 'Retired readiness is inconsistent'
 Assert-RetiredTest ($receiptAfter.int4.classic_model_verified -eq $true -and $receiptAfter.int4.classic_source_eligible -eq $true -and
  $receiptAfter.int4.private_field -ceq 'retain' -and $receiptAfter.private_field -ceq 'retain root' -and $receiptAfter.mochizuki -eq $false) 'Unrelated readiness state changed'
 Assert-RetiredTest (($receiptAfter.model_source|ConvertTo-Json -Compress) -ceq $sourceBefore) 'Model source record changed'
 Assert-RetiredTest (($receiptAfter.mochi110|ConvertTo-Json -Depth 8 -Compress) -ceq $officialBefore) 'Official model availability changed'
}
Check-RetiredTest 'receipt update is idempotent for parsed JSON and an empty removed list' {
 $parsed=($receiptAfter|ConvertTo-Json -Depth 10)|ConvertFrom-Json
 $expected=$parsed|ConvertTo-Json -Depth 10 -Compress
 $again=Update-Mochi110RetiredReceipt -Assets $parsed -Cleanup @{removed=@()}
 Assert-RetiredTest (($again|ConvertTo-Json -Depth 10 -Compress) -ceq $expected) 'Repeated receipt update changed data'
}
Check-RetiredTest 'receipt keeps an empty array for NR-off and entirely removed model records' {
 $empty=@{files=@();mochizuki=$false}
 $only=@{files=@(@{path='dlssnr-amd/legacy104/dlssnr-int4.bin';sha256=$weights['dlssnr-int4.bin'];bytes=53211392});mochizuki=$false}
 foreach($sample in @($empty,$only)){
  $updated=Update-Mochi110RetiredReceipt -Assets $sample -Cleanup $layoutReports[0].first
  Assert-RetiredTest ($updated.files -is [Array] -and $updated.files.Count -eq 0) 'Empty model receipt became null or retained a deleted row'
  Assert-RetiredTest ($updated.int4.reason -ceq 'retired' -and $updated.int4.files_ready -eq $false) 'Missing INT4 receipt was not initialized'
 }
}
$failed=@($results|Where-Object{-not $_.passed})
$report=@{schema=1;passed=($failed.Count -eq 0);cases=$results.ToArray();layouts=$layoutReports;
 powershell_executed=$true;windows_executed=([Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT);
 scope='Real cleanup helper, actual retired/official asset bytes and four actual old weight files; staged filesystem boundary only, not the full installer transaction.';
 helper_sha256=(Hash-RetiredTest $HelperPath);test_sha256=(Hash-RetiredTest $PSCommandPath);manifest_sha256=(Hash-RetiredTest $ManifestPath)}
[IO.File]::WriteAllText((Join-Path $Out 'results.json'),($report|ConvertTo-Json -Depth 16))
$results|ForEach-Object{Write-Output ($_.name+': '+$_.passed+' '+$_.error)}
if($failed.Count){exit 1}
