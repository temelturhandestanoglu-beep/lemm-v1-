# Bileşen güncellemeleri H024 ile aynı kilit ve kesinti günlüğünü kullanır.
# DLL'ler inceleme sırasında yüklenmez. ABI bildirimi ve dışa aktarma sözleşmesi
# gerçek Windows/oyun uyumluluk ölçümünün yerine geçmez.
function L11-ShaText([string]$Text){
 $sha=[Security.Cryptography.SHA256]::Create()
 try{return [BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($Text))).Replace('-','').ToLowerInvariant()}finally{$sha.Dispose()}
}
function L11-Identity($Files){
 $lines=[string[]]@($Files|ForEach-Object {($_.path.Replace('\','/'))+"`t"+$_.sha256.ToLowerInvariant()+"`n"})
 [Array]::Sort($lines,[StringComparer]::Ordinal)
 L11-ShaText ($lines -join '')
}
function L11-CopyObject($Value){H024-Json $Value|ConvertFrom-Json}
function L11-Required($Object,[string[]]$Keys){
 if($Object -isnot [pscustomobject]){H024-Fail 'L11.ManifestInvalid' (L11-T 'ui.36916af792206741')}
 foreach($key in $Keys){if(-not $Object.PSObject.Properties[$key]){H024-Fail 'L11.ManifestInvalid' (L11-T 'ui.a007b4f1ec365f97' @($key))}}
}
function L11-AssertUpdatePath($Base,[string]$Relative){
 $path=H024-Path $Base $Relative
 # Settings, receipts, journals and unrelated files are never update payloads.
 if((H155-PreserveRuntimeConfig $Relative) -or $Relative -match '(?i)(^|/)(OptiScaler\.ini|dlssnr-amd\.ini|RTXMFG-Universal\.json|components\.json|h024-assets\.json|model-source\.json)$' -or $Relative -match '(?i)^lemmylevni-' -or $Relative.Contains('\')){
  H024-Fail 'L11.SettingsProtected' (L11-T 'ui.3eebae069ea73bd2')
 }
 return $path
}
function L11-RegistryPath($Root,$Layout){Join-Path (H024-RuntimeRoot $Root $Layout) 'OptiScaler/components.json'}
function L11-GameRelative($Layout,[string]$Scope,[string]$Path){
 if($Path -eq '@host'){$Path=H024-HostName $Layout}
 if($Scope -notin @('game','runtime')){H024-Fail 'L11.ManifestInvalid' (L11-T 'ui.d400e86c5d120f94')}
 if($Scope -eq 'runtime' -and $Layout.runtimeRoot){return $Layout.runtimeRoot+'/'+$Path}
 return $Path
}
function L11-CheckFile($Base,$Record,[switch]$UserConfiguration){
 L11-Required $Record @('path','sha256','bytes','architecture','exports_sha256')
 if($Record.path -isnot [string] -or $Record.sha256 -isnot [string] -or $Record.sha256 -notmatch '^[0-9a-f]{64}$' -or
    ($Record.bytes -isnot [int] -and $Record.bytes -isnot [long]) -or $Record.bytes -le 0 -or $Record.architecture -notin @('data','x64','x86')){H024-Fail 'L11.ManifestInvalid' (L11-T 'ui.9201a4c3bb4fd09d')}
 $path=H024-Path $Base $Record.path
 # Only the installed-component UI opts into this exact user-owned INI. The
 # original receipt and every strict package/update/staging check stay intact.
 # Required nonempty presence and safe paths remain enforced for mutable settings.
 $mutable=$UserConfiguration -and $Record.architecture -ceq 'data' -and $Record.exports_sha256 -ceq '' -and (H155-PreserveRuntimeConfig $Record.path)
 if(-not(Test-Path -LiteralPath $path -PathType Leaf) -or ($mutable -and (Get-Item -LiteralPath $path).Length -le 0) -or (-not $mutable -and ((Get-Item -LiteralPath $path).Length -ne $Record.bytes -or (H024-Hash $path) -cne $Record.sha256))){H024-Fail 'L11.FileIdentity' (L11-T 'ui.49b972114dd19d6a' @($($Record.path)))}
 if($Record.architecture -ne 'data'){
  if($Record.exports_sha256 -notmatch '^[0-9a-f]{64}$'){H024-Fail 'L11.ExportInvalid' (L11-T 'ui.3f33e023c4f538c9')}
  $pe=Get-H024Pe $path -Exports;$expected=if($Record.architecture -eq 'x86'){32}else{64}
  $dll=[IO.Path]::GetExtension($path) -in @('.dll','.asi')
  if($pe.is_dll -ne $dll){H024-Fail 'L11.FileRole' (L11-T 'ui.687572816ceb755d')}
  if($pe.bit -ne $expected){H024-Fail 'L11.FileArchitecture' (L11-T 'ui.a02243adc75fb4d6' @($($Record.path)))}
  if($pe.exports_sha256 -cne $Record.exports_sha256){H024-Fail 'L11.ExportMismatch' (L11-T 'ui.1e59e3db6a7b9e48' @($($Record.path)))}
 }elseif([IO.Path]::GetExtension($path) -in @('.dll','.exe','.asi')){H024-Fail 'L11.FileArchitecture' (L11-T 'ui.b50d4752058659cb')}
}
function L11-RecordComponents($Package,$Stage,$Layout,$Assets){
 $catalog=H024-Read (Join-Path $Package 'installer/components.json')
 L11-Required $catalog @('schema','product','series','components')
 if($catalog.schema -ne 1 -or $catalog.product -cne 'Lemmylevni' -or $catalog.series -cne '1.1'){H024-Fail 'L11.ManifestInvalid' (L11-T 'ui.683685f5e19ca889')}
 $seen=@{};$ids=@{}
 foreach($component in @($catalog.components)){
  L11-Required $component @('id','name','version','abi','requires','files','supported')
  if($ids.ContainsKey($component.id)){H024-Fail 'L11.ManifestInvalid' (L11-T 'ui.7e5bbbfbb347878f')};$ids[$component.id]=$true
  $files=@()
  foreach($file in @($component.files)){
   if($file.selector -and ($Layout.architecture -ne 'x86' -or ($file.selector -ne 'x86' -and $file.selector -cne $Layout.proxy))){continue}
   $path=L11-GameRelative $Layout $file.scope $file.path
   if($seen.ContainsKey($path)){H024-Fail 'L11.ManifestInvalid' (L11-T 'ui.3babf446b8979713')};$seen[$path]=$true
   $record=[pscustomobject][ordered]@{path=$path;sha256=$file.sha256;bytes=$file.bytes;architecture=$file.architecture;exports_sha256=$file.exports_sha256}
   if(H155-PreserveRuntimeConfig $file.path){$config=H024-Path $Stage $path;$record.sha256=H024-Hash $config;$record.bytes=(Get-Item -LiteralPath $config).Length}
   L11-CheckFile $Stage $record;$files+=$record
  }
  if($component.id -eq 'models'){
   foreach($model in @($Assets.files)){
    $record=[pscustomobject][ordered]@{path=(L11-GameRelative $Layout runtime $model.path);sha256=$model.sha256;bytes=$model.bytes;architecture='data';exports_sha256=''}
    L11-CheckFile $Stage $record;$files+=$record
   }
  }
  $component.files=$files
  $component|Add-Member -NotePropertyName identity_sha256 -NotePropertyValue (L11-Identity $files) -Force
  $component|Add-Member -NotePropertyName installed -NotePropertyValue ([bool]$files.Count) -Force
 }
 $catalog|Add-Member -NotePropertyName layout -NotePropertyValue $Layout -Force
 H024-WriteJson (L11-RegistryPath $Stage $Layout) $catalog
}
function L11-LoadRegistry($Game,$Layout,$State){
 $path=L11-RegistryPath $Game $Layout
 if(-not $State.PSObject.Properties['componentsHash'] -or -not(Test-Path -LiteralPath $path -PathType Leaf)){H024-Fail 'L11.RegistryMissing' (L11-T 'ui.30864180f66db935')}
 if((H024-Hash $path) -cne $State.componentsHash){H024-Fail 'L11.RegistryChanged' (L11-T 'ui.dc266cfae4c778b5')}
 $registry=H024-Read $path
 L11-Required $registry @('schema','product','series','components','layout')
 if($registry.schema -ne 1 -or $registry.product -cne 'Lemmylevni' -or $registry.series -cne '1.1'){H024-Fail 'L11.ManifestInvalid' (L11-T 'ui.90e4b11d201e4c40')}
 $registeredLayout=Assert-H024Layout $registry.layout $(if($Layout.architecture -eq 'x86'){32}else{64})
 if((H024-Json $registeredLayout) -cne (H024-Json $Layout)){H024-Fail 'L11.RegistryLayout' (L11-T 'entry.registry_mismatch')}
 return $registry
}
function L11-ShowComponents($Game,$Layout,$State){
 $registry=L11-LoadRegistry $Game $Layout $State
 Write-Host (L11-T 'ui.1552f63c9fa2d6f4')
 foreach($component in @($registry.components)){
  $status=if(-not $component.supported){(L11-T 'ui.5dc8f1f6e57d16dc')}elseif(-not $component.installed){(L11-T 'ui.3077d4f9f1a1fa34')}else{(L11-T 'ui.1153922398106012')}
  $issues=@()
  foreach($file in @($component.files)){try{L11-CheckFile $Game $file -UserConfiguration:($component.id -ceq 'anr')}catch{$status=(L11-T 'ui.a2aed66a6d0a4848');$issues+=$(if($_.Exception.Data[(L11-T 'ui.9ee4b63e9233a42c')]){$_.Exception.Message}else{(L11-T 'ui.3dffbf1d2934cfd1')})}}
  Write-Host ((L11-T 'ui.d00d531c1aa8daa8') -f $component.name,$component.version,$status)
  if($component.installed){Write-Host ((L11-T 'ui.f5376fac3df78726')+$component.identity_sha256)}
  foreach($issue in $issues){Write-Host $issue -ForegroundColor Yellow}
  if($component.installed -and $issues.Count){
   $actual=@();$missing=$false
   foreach($file in @($component.files)){$path=H024-Path $Game $file.path;if(Test-Path -LiteralPath $path -PathType Leaf){$actual+=@{path=$file.path;sha256=(H024-Hash $path)}}else{$missing=$true}}
   if($missing){Write-Host (L11-T 'ui.971992e5af0f7b91')}else{Write-Host ((L11-T 'ui.fcf4f07a260eabb6')+(L11-Identity $actual))}
  }
 }
 Write-Host (L11-T 'ui.70cb8ed9673ec3a4')
}
function L11-ValidateUpdate($Game,$Layout,$State,$Directory){
 $registry=L11-LoadRegistry $Game $Layout $State;$directory=H024-Plain $Directory
 if(-not(Test-Path -LiteralPath $directory -PathType Container) -or (Test-PathInside $directory $Game) -or (Test-PathInside $Game $directory)){H024-Fail 'L11.UpdateLocation' (L11-T 'ui.4e35d89a7b3a7846')}
 $manifest=H024-Path $directory 'component-update.json'
 if(-not(Test-Path -LiteralPath $manifest -PathType Leaf) -or (Get-Item -LiteralPath $manifest).Length -gt 4194304){H024-Fail 'L11.UpdateManifestMissing' (L11-T 'ui.70c27069eb351404')}
 $update=H024-Read $manifest;L11-Required $update @('schema','product','series','components')
 if($update.schema -ne 1 -or $update.product -cne 'Lemmylevni' -or $update.series -cne '1.1'){H024-Fail 'L11.UpdateSeries' (L11-T 'ui.e8efbc8a4087dcae')}
 $components=@{};foreach($component in @($registry.components)){$components[$component.id]=$component}
 $ids=@{};$paths=@{};$plan=@();$candidates=@();$pins=@{'dlssnr.bin'='2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd';'dlssnr-small.bin'='7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33';'dlssnr-int4.bin'='22a0e2d3db1c2101a67e0d9aad066e0916afbc32cba47820f5ad24d46602319c'}
 foreach($updateComponent in @($update.components)){
  L11-Required $updateComponent @('id','version','abi','requires','files')
  $id=$updateComponent.id
  if($id -isnot [string] -or -not $components.ContainsKey($id) -or $ids.ContainsKey($id) -or -not $components[$id].supported){H024-Fail 'L11.ComponentUnsupported' (L11-T 'ui.14b1860232c018b7')};$ids[$id]=$true
  $current=$components[$id];$candidate=L11-CopyObject $current
  if($updateComponent.PSObject.Properties['expected_version'] -and
     ($updateComponent.expected_version -isnot [string] -or $updateComponent.expected_version -cne $current.version)){
   H024-Fail 'L11.UpdateBaseChanged' 'Yamanın beklediği kurulu sürüm değişmiş; dosya değiştirilmedi.'
  }
  if($updateComponent.version -isnot [string] -or $updateComponent.version -notmatch '^[0-9][0-9A-Za-z.+-]{0,63}$' -or $updateComponent.abi -cne $current.abi){H024-Fail 'L11.ComponentAbi' (L11-T 'ui.b6984bcdbaf7d46d')}
  if((H024-Json $updateComponent.requires) -cne (H024-Json $current.requires)){H024-Fail 'L11.ComponentDependencies' (L11-T 'ui.685ca4ff13f3aaf8')}
  if($id -in @('mfg','xefg','xell','bridges') -and $updateComponent.version -cne $current.version){H024-Fail 'L11.ProviderPinned' (L11-T 'ui.255b35c9e44ce2b5')}
  $owned=@{};foreach($file in @($candidate.files)){$owned[$file.path]=$file}
  if(-not @($updateComponent.files).Count){H024-Fail 'L11.UpdateEmpty' (L11-T 'ui.bf445dcc477ce753')}
  foreach($file in @($updateComponent.files)){
   L11-Required $file @('path','source','sha256','bytes','architecture','exports_sha256')
   if($file.path -isnot [string] -or $file.source -isnot [string]){H024-Fail 'L11.ManifestInvalid' (L11-T 'ui.acaa40acb7da50fe')}
   L11-AssertUpdatePath $Game $file.path|Out-Null
   if($paths.ContainsKey($file.path)){H024-Fail 'L11.UpdateCollision' (L11-T 'ui.eacf80e66b4dbf85')};$paths[$file.path]=$true
   $old=$owned[$file.path]
   if($file.PSObject.Properties['expected_sha256']){
    if($file.expected_sha256 -isnot [string] -or $file.expected_sha256 -notmatch '^[0-9a-f]{64}$' -or
       -not $old -or $old.sha256 -cne $file.expected_sha256 -or
       (H024-Hash (H024-Path $Game $file.path)) -cne $file.expected_sha256){
     H024-Fail 'L11.UpdateBaseChanged' 'Yamanın beklediği ana DLL değişmiş; dosya değiştirilmedi.'
    }
   }
   if(-not $old){
    $name=[IO.Path]::GetFileName($file.path);$expected=L11-GameRelative $Layout runtime ('dlssnr-amd/'+$name)
    if($id -ne 'models' -or -not $pins.ContainsKey($name) -or $file.path -cne $expected){H024-Fail 'L11.FileNotOwned' (L11-T 'ui.6cb45abd59ecc8ff')}
   }
   if($id -eq 'models'){
    $name=[IO.Path]::GetFileName($file.path)
    if(-not $pins.ContainsKey($name) -or $file.sha256 -cne $pins[$name] -or $file.architecture -cne 'data'){H024-Fail 'L11.ModelIdentity' (L11-T 'ui.8d4b8bf0480e57ea')}
   }elseif($old){
    if($file.architecture -cne $old.architecture -or $file.exports_sha256 -cne $old.exports_sha256){H024-Fail 'L11.ComponentAbi' (L11-T 'ui.69a54793a14dec13')}
    if($id -in @('mfg','xefg','xell','bridges') -and $file.sha256 -cne $old.sha256){H024-Fail 'L11.ProviderPinned' (L11-T 'ui.d4f2977ec4b9e0b8')}
   }
   $sourceRecord=L11-CopyObject $file;$sourceRecord.path=$file.source;L11-CheckFile $directory $sourceRecord
   $record=[pscustomobject][ordered]@{path=$file.path;sha256=$file.sha256;bytes=$file.bytes;architecture=$file.architecture;exports_sha256=$file.exports_sha256}
   $planned=@{path=$file.path;source=(H024-Path $directory $file.source);sha256=$file.sha256}
   if($file.PSObject.Properties['expected_sha256']){$planned.expected_sha256=$file.expected_sha256}
   $owned[$file.path]=$record;$plan+=$planned
  }
  $candidate.files=@($owned.Values|Sort-Object path);$candidate.version=$updateComponent.version;$candidate.identity_sha256=L11-Identity $candidate.files;$candidate.installed=$true
  $components[$id]=$candidate;$candidates+=$id
 }
 if(-not $plan.Count){H024-Fail 'L11.UpdateEmpty' (L11-T 'ui.6380f11a06c333e0')}
 foreach($component in $components.Values){if(-not $component.supported){continue};foreach($dependency in $component.requires.PSObject.Properties){if(-not $components.ContainsKey($dependency.Name) -or $components[$dependency.Name].abi -cne $dependency.Value){H024-Fail 'L11.ComponentDependencies' (L11-T 'ui.11707e644e839473')}}}
 $registry.components=@($registry.components|ForEach-Object {$components[$_.id]})
 return @{registry=$registry;plan=$plan;components=$candidates}
}
function L11-SaveOperation($Tx,$Roots,$Before,$After,$Kind,$Components){
 $prior=@{};foreach($item in $Before){$prior[$item.path]=$item};$next=@{};foreach($item in $After){$next[$item.path]=$item}
 $files=@();$created=@()
 foreach($path in @(@($prior.Keys)+@($next.Keys)|Sort-Object -Unique)){
  $a=$prior[$path];$b=$next[$path]
  if($b -and $b.kind -eq 'directory' -and (-not $a -or $a.kind -eq 'absent')){$created+=$path}
  $oldHash=if($a -and $a.kind -eq 'file'){$a.sha}else{''};$newHash=if($b -and $b.kind -eq 'file'){$b.sha}else{''}
  if($oldHash -cne $newHash){$files+=@{path=$path;before=$oldHash;after=$newHash}}
 }
 H024-WriteJson (Join-Path $Tx 'operation.json') @{schema=1;kind=$Kind;components=@($Components);roots=@($Roots);files=@($files);createdDirectories=@($created);rollbackHash=(H024-Hash (Join-Path $Tx 'rollback-inventory.json'));stateBeforeHash=$(if(Test-Path -LiteralPath (Join-Path $Tx 'state-before.json')){H024-Hash (Join-Path $Tx 'state-before.json')}else{''})}
}
function L11-RefreshAssets($Game,$Stage,$Layout,$Registry,$Roots){
 $runtime=H024-RuntimeRoot $Game $Layout;$path=Join-Path $runtime 'OptiScaler/h024-assets.json'
 if(-not(Test-Path -LiteralPath $path -PathType Leaf) -or (Get-Item -LiteralPath $path).Length -gt 2097152){H024-Fail 'L11.AssetsReceipt' (L11-T 'ui.2b057e8c99664813')}
 $receipt=H024-Read $path;L11-Required $receipt @('schema','release','runtime_files','model_files','available','int4')
 if($receipt.schema -ne 1 -or $receipt.release -cne 'H024'){H024-Fail 'L11.AssetsReceipt' (L11-T 'ui.2058cb5ef014d836')}
 $runtimes=@();$models=@();$verifiedModels=@{};$mochiReady=$true
 foreach($component in @($Registry.components)){
  foreach($file in @($component.files)){
   $relative=$file.path
   if($Layout.runtimeRoot){if(-not $relative.StartsWith($Layout.runtimeRoot+'/',[StringComparison]::Ordinal)){continue};$relative=$relative.Substring($Layout.runtimeRoot.Length+1)}
   $row=@{path=$relative;sha256=$file.sha256;bytes=$file.bytes}
   if($component.id -eq 'models'){$models+=$row}else{$runtimes+=$row}
   if($component.id -in @('models','mochi')){
    $base=if(($file.path -split '/')[0] -in $Roots){$Stage}else{$Game};$valid=$true
    try{L11-CheckFile $base $file}catch{$valid=$false}
    if($component.id -eq 'models'){$verifiedModels[$relative]=$valid}elseif(-not $valid){$mochiReady=$false}
   }
  }
 }
 $receipt.runtime_files=@($runtimes|Sort-Object path);$receipt.model_files=@($models|Sort-Object path)
 $iniRelative=L11-GameRelative $Layout runtime 'OptiScaler.ini';$iniBase=if(($iniRelative -split '/')[0] -in $Roots){$Stage}else{$Game};$ini=H024-Path $iniBase $iniRelative
 $int4=(H024-IniValue $ini DlssNr MochizukiInt4 false) -match '^(true|1|yes|on)$'
 $aco=(H024-IniValue $ini DlssNr MochizukiAco true) -match '^(true|1|yes|on)$'
 $original=(H024-IniValue $ini DlssNr MochizukiOriginalModel false) -match '^(true|1|yes|on)$'
 $required=if($int4 -and $aco){@('dlssnr-amd/dlssnr.bin','dlssnr-amd/dlssnr-int4.bin')}elseif($original){@('dlssnr-amd/dlssnr.bin')}else{@('dlssnr-amd/dlssnr-small.bin')}
 foreach($name in $required){if(-not $verifiedModels.ContainsKey($name) -or -not $verifiedModels[$name]){$mochiReady=$false}}
 $receipt.available.mochizuki=$mochiReady
 $classic=$verifiedModels.ContainsKey('dlssnr-amd/dlssnr.bin') -and $verifiedModels['dlssnr-amd/dlssnr.bin'];$weights=$verifiedModels.ContainsKey('dlssnr-amd/dlssnr-int4.bin') -and $verifiedModels['dlssnr-amd/dlssnr-int4.bin']
 $missing=@();if(-not $classic){$missing+='dlssnr-amd/dlssnr.bin'};if(-not $weights){$missing+='dlssnr-amd/dlssnr-int4.bin'}
 foreach($name in @('dlssnr-amd/int4/settings.txt','dlssnr-amd/int4/shaders/temporal','dlssnr-amd/int4/vit','dlssnr-amd/aco/int4/records')){
  $relative=L11-GameRelative $Layout runtime $name;$base=if(($relative -split '/')[0] -in $Roots){$Stage}else{$Game}
  if(-not(Test-Path -LiteralPath (H024-Path $base $relative))){$missing+=$name}
 }
 $ready=$missing.Count -eq 0
 $receipt.int4|Add-Member -NotePropertyName files_ready -NotePropertyValue $ready -Force
 $receipt.int4|Add-Member -NotePropertyName classic_model_verified -NotePropertyValue $classic -Force
 $receipt.int4|Add-Member -NotePropertyName int4_model_verified -NotePropertyValue $weights -Force
 $receipt.int4|Add-Member -NotePropertyName missing_files -NotePropertyValue @($missing) -Force
 $receipt.int4|Add-Member -NotePropertyName hardware_verified -NotePropertyValue $false -Force
 $receipt.int4|Add-Member -NotePropertyName reason -NotePropertyValue $(if($ready){'files_ready'}else{'required_files_missing'}) -Force
 $receipt.int4|Add-Member -NotePropertyName message -NotePropertyValue $(if($ready){L11-T 'ui.9e0ae81fd569bfcb'}else{L11-T 'ui.4faca31d9bdf9232'}) -Force
 $receipt|Add-Member -NotePropertyName product_version -NotePropertyValue '1.6.4' -Force
 $receipt|Add-Member -NotePropertyName components_sha256 -NotePropertyValue (H024-Hash (L11-RegistryPath $Stage $Layout)) -Force
 H024-WriteJson (Join-Path (H024-RuntimeRoot $Stage $Layout) 'OptiScaler/h024-assets.json') $receipt
 H156-DescribeAssets $Stage $Layout
}
function L11-CommitPlan($Game,$Target,$History,$Layout,$State,$Plan,$Registry,$Kind,$Components,$RestoreState=$null,$RemoveDirs=@()){
 $exeName=Split-Path -Leaf $Target;$exeHash=H024-Hash $Target;$bit=if($Layout.architecture -eq 'x86'){32}else{64}
 $registryRelative=L11-GameRelative $Layout runtime 'OptiScaler/components.json'
 $paths=@($Plan|ForEach-Object {$_.path});if($Registry){$paths+=$registryRelative}
 $roots=@($paths|ForEach-Object {($_ -split '/')[0]}|Sort-Object -Unique);H024-AssertRoots $roots $exeName
 foreach($root in $roots){if($root -notin @($State.roots)){H024-Fail 'L11.UpdateFootprint' (L11-T 'ui.5d95bf4503f37abe')}}
 H024-Observe 'update-before-stage'
 $before=@(H024-Inventory $Game $roots);$tmp=Join-Path ([IO.Path]::GetTempPath()) ('l11-'+[guid]::NewGuid().ToString('N'));$stage=Join-Path $tmp 'stage'
 try{
  H024-CopyRoots $Game (Join-Path $tmp 'rollback') $roots;H024-AssertInventory (Join-Path $tmp 'rollback') $roots $before;H024-CopyRoots (Join-Path $tmp 'rollback') $stage $roots
  foreach($file in $Plan){$dst=H024-Path $stage $file.path
   if($file.ContainsKey('expected_sha256') -and (H024-Hash $dst) -cne $file.expected_sha256){
    H024-Fail 'L11.UpdateBaseChanged' 'Kurulu ana DLL hazırlık sırasında değişmiş; yama uygulanmadı.'
   }
   if($file.source){Modern-Copy $file.source $dst;if((H024-Hash $dst) -cne $file.sha256){H024-Fail 'L11.SourceChanged' (L11-T 'ui.9eea93a589723eb4')}}elseif(Test-Path -LiteralPath $dst){Remove-Item -LiteralPath $dst -Force}}
  foreach($dir in @($RemoveDirs|Sort-Object Length -Descending)){$path=H024-Path $stage $dir;if((Test-Path -LiteralPath $path -PathType Container) -and -not @(Get-ChildItem -LiteralPath $path -Force).Count){Remove-Item -LiteralPath $path -Force}}
  if($Registry){H024-WriteJson (L11-RegistryPath $stage $Layout) $Registry;L11-RefreshAssets $Game $stage $Layout $Registry $roots}
  $after=@(H024-Inventory $stage $roots);H024-Observe prepared
  Assert-H024InstallationClosed $Target $bit;if((H024-Hash $Target) -cne $exeHash){H024-Fail 'H024.TargetChanged' (L11-T 'ui.5501833302e3dd97')};H024-AssertInventory $Game $roots $before
  $transaction='transaction-'+[guid]::NewGuid().ToString('N');$tx=H024-Path $History $transaction
  H024-CopyRoots (Join-Path $tmp 'rollback') (Join-Path $tx 'rollback') $roots;H024-WriteJson (Join-Path $tx 'rollback-inventory.json') $before;H024-AssertInventory (Join-Path $tx 'rollback') $roots $before
  Copy-Item -LiteralPath (Join-Path $History 'state.json') -Destination (Join-Path $tx 'state-before.json')
  L11-SaveOperation $tx $roots $before $after $Kind $Components
  $next=if($RestoreState){L11-CopyObject $RestoreState}else{L11-CopyObject $State}
  if(-not $RestoreState){$next|Add-Member -NotePropertyName lastTransaction -NotePropertyValue $transaction -Force;$next|Add-Member -NotePropertyName lastOperationHash -NotePropertyValue (H024-Hash (Join-Path $tx 'operation.json')) -Force}
  $registryPath=L11-RegistryPath $stage $Layout
  if(Test-Path -LiteralPath $registryPath -PathType Leaf){$next|Add-Member -NotePropertyName componentsHash -NotePropertyValue (H024-Hash $registryPath) -Force}
  elseif($RestoreState -and -not $RestoreState.PSObject.Properties['componentsHash']){$next.PSObject.Properties.Remove('componentsHash')}
  else{H024-Fail 'L11.RegistryMissing' (L11-T 'ui.30864180f66db935')}
  if(-not $RestoreState){$next|Add-Member -NotePropertyName assetsHash -NotePropertyValue (H024-Hash (Join-Path (H024-RuntimeRoot $stage $Layout) 'OptiScaler/h024-assets.json')) -Force}
  $pending=@{schema=1;transaction=$transaction;phase='committing';exeName=$exeName;exeHash=$exeHash;layout=$Layout;roots=$roots;rollbackHash=(H024-Hash (Join-Path $tx 'rollback-inventory.json'));stateBeforeHash=(H024-Hash (Join-Path $tx 'state-before.json'))}
  H024-WriteJson (Join-Path $History 'pending.json') $pending
  try{
   H024-Observe pending;H024-ReplaceRoots $stage $Game $roots -Checkpoints;H024-Observe written;H024-AssertInventory $Game $roots $after
   H024-WriteJson (Join-Path $History 'state.json') $next;H024-Observe receipt;Remove-Item -LiteralPath (Join-Path $History 'pending.json') -Force
  }catch{$failure=$_;H024-Recover $History $Game $exeName $exeHash $bit;throw $failure}
 }finally{if(Test-Path -LiteralPath $tmp){Remove-Item -LiteralPath $tmp -Recurse -Force}}
}
function L11-Update($Game,$Target,$History,$Layout,$State,$Directory){
 Write-Host (L11-T 'ui.41b7788f620631cb')
 $update=L11-ValidateUpdate $Game $Layout $State $Directory
 L11-CommitPlan $Game $Target $History $Layout $State $update.plan $update.registry update $update.components
 Write-Host (L11-T 'ui.b15d65fe4aa05f6e')
}
function L11-OpenUpdateSource([string]$Path,[string]$Uri,[string]$Sha256){
 if($Uri -and $Path){H024-Fail 'L11.UpdateSourceAmbiguous' (L11-T 'ui.2f7d03992920c865')}
 if(-not $Uri -and $Path -and (Test-Path -LiteralPath (H024-Plain $Path) -PathType Container)){return @{directory=(H024-Plain $Path);temporary=''}}
 if($Sha256 -notmatch '^[0-9a-fA-F]{64}$'){H024-Fail 'L11.DownloadHashRequired' (L11-T 'ui.a3c172ce3b702914')}
 $tmp=Join-Path ([IO.Path]::GetTempPath()) ('l11-download-'+[guid]::NewGuid().ToString('N'));[IO.Directory]::CreateDirectory($tmp)|Out-Null
 try{
  $archive=Join-Path $tmp 'update.zip';$partial=Join-Path $tmp 'update.partial'
  if($Uri){
   $address=$null
   if(-not [Uri]::TryCreate($Uri,[UriKind]::Absolute,[ref]$address) -or $address.Scheme -cne 'https' -or $address.UserInfo){H024-Fail 'L11.DownloadUri' (L11-T 'ui.f25aa2eec8f1aec6')}
   Write-Host (L11-T 'ui.7d8fd47352190578')
   Add-Type -AssemblyName System.Net.Http
   $handler=New-Object Net.Http.HttpClientHandler;$handler.AllowAutoRedirect=$false;$client=New-Object Net.Http.HttpClient($handler);$client.Timeout=[TimeSpan]::FromMinutes(10);$cancellation=New-Object Threading.CancellationTokenSource;$cancellation.CancelAfter([TimeSpan]::FromMinutes(10))
   $response=$null;$inputStream=$null;$outputStream=$null
   try{
    $response=$client.GetAsync($address,[Net.Http.HttpCompletionOption]::ResponseHeadersRead,$cancellation.Token).GetAwaiter().GetResult()
    if(-not $response.IsSuccessStatusCode){H024-Fail 'L11.DownloadFailed' (L11-T 'ui.c74341dd14c13351')}
    if($response.Content.Headers.ContentLength -gt 2147483648){H024-Fail 'L11.DownloadSize' (L11-T 'ui.0c0ffb1ba76891bc')}
    $inputStream=$response.Content.ReadAsStreamAsync().GetAwaiter().GetResult();$outputStream=[IO.File]::Open($partial,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
    $buffer=New-Object byte[] 1048576;$total=0L
    while(($read=$inputStream.ReadAsync($buffer,0,$buffer.Length,$cancellation.Token).GetAwaiter().GetResult()) -gt 0){$total+=$read;if($total -gt 2147483648){H024-Fail 'L11.DownloadSize' (L11-T 'ui.0c0ffb1ba76891bc')};$outputStream.Write($buffer,0,$read)};$outputStream.Flush($true)
   }finally{if($outputStream){$outputStream.Dispose()};if($inputStream){$inputStream.Dispose()};if($response){$response.Dispose()};$client.Dispose();$handler.Dispose();$cancellation.Dispose()}
  }else{
   $source=H024-Plain $Path
   if(-not(Test-Path -LiteralPath $source -PathType Leaf) -or (Get-Item -LiteralPath $source).Length -gt 2147483648){H024-Fail 'L11.DownloadSize' (L11-T 'ui.1ab4abcc631cf63d')}
   [IO.File]::Copy($source,$partial,$false)
  }
  if((H024-Hash $partial) -ine $Sha256){H024-Fail 'L11.DownloadHash' (L11-T 'ui.9bb027dfa8715d32')}
  [IO.File]::Move($partial,$archive)
  Add-Type -AssemblyName System.IO.Compression
  $stream=[IO.File]::OpenRead($archive);$zip=New-Object IO.Compression.ZipArchive($stream,[IO.Compression.ZipArchiveMode]::Read,$false);$destination=Join-Path $tmp 'expanded';[IO.Directory]::CreateDirectory($destination)|Out-Null
  try{
   if($zip.Entries.Count -gt 10000){H024-Fail 'L11.ArchiveSize' (L11-T 'ui.c143208e431592e2')}
   $seen=@{};$total=0L
   foreach($entry in $zip.Entries){
    $name=$entry.FullName;$directory=$name.EndsWith('/');$relative=$name.TrimEnd('/')
    if(-not $relative -or $name.Contains('\') -or $seen.ContainsKey($relative) -or (([long]$entry.ExternalAttributes -shr 16) -band 61440) -eq 40960){H024-Fail 'L11.ArchivePath' (L11-T 'ui.ab9b077728bd77df')};$seen[$relative]=$true
    $dst=H024-Path $destination $relative;$total+=$entry.Length
    if($entry.Length -lt 0 -or $total -gt 4294967296){H024-Fail 'L11.ArchiveSize' (L11-T 'ui.6afdbedb5158bfde')}
    if($directory){[IO.Directory]::CreateDirectory($dst)|Out-Null;continue}
    [IO.Directory]::CreateDirectory((Split-Path -Parent $dst))|Out-Null;$inputStream=$entry.Open();$outputStream=[IO.File]::Open($dst,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
    try{
     $buffer=New-Object byte[] 1048576;$written=0L
     while(($read=$inputStream.Read($buffer,0,$buffer.Length)) -gt 0){$written+=$read;if($written -gt $entry.Length){H024-Fail 'L11.ArchiveIncomplete' (L11-T 'ui.6e4ad35956fddba1')};$outputStream.Write($buffer,0,$read)};$outputStream.Flush($true)
    }finally{$outputStream.Dispose();$inputStream.Dispose()}
    if((Get-Item -LiteralPath $dst).Length -ne $entry.Length){H024-Fail 'L11.ArchiveIncomplete' (L11-T 'ui.6e4ad35956fddba1')}
   }
  }finally{$zip.Dispose();$stream.Dispose()}
  return @{directory=$destination;temporary=$tmp}
 }catch{if(Test-Path -LiteralPath $tmp){Remove-Item -LiteralPath $tmp -Recurse -Force};throw}
}
function L11-Rollback($Game,$Target,$History,$Layout,$State){
 if(-not $State.PSObject.Properties['lastTransaction']){return $false}
 $tx=H024-Path $History $State.lastTransaction;$operation=Join-Path $tx 'operation.json';$previous=Join-Path $tx 'state-before.json'
 if((H024-Hash $operation) -cne $State.lastOperationHash){H024-Fail 'L11.RollbackRecord' (L11-T 'ui.cdc1f91d8c328c03')}
 $record=H024-Read $operation
 if($record.schema -ne 1 -or $record.kind -notin @('install','update')){H024-Fail 'L11.RollbackRecord' (L11-T 'ui.1652040fabf04e4d')}
 if(-not $record.stateBeforeHash){return $false}
 if((H024-Hash $previous) -cne $record.stateBeforeHash){H024-Fail 'L11.RollbackRecord' (L11-T 'ui.805b723355e6c5a2')}
 $oldState=H024-Read $previous;if($oldState.status -ne 'installed'){return $false}
 if((H024-Hash (Join-Path $tx 'rollback-inventory.json')) -cne $record.rollbackHash){H024-Fail 'L11.RollbackRecord' (L11-T 'ui.ee5dd4cb835f19df')}
 H024-AssertRoots @($record.roots) (Split-Path -Leaf $Target);H024-AssertInventory (Join-Path $tx 'rollback') @($record.roots) (H024-Read (Join-Path $tx 'rollback-inventory.json'))
 $plan=@();$anrSettingsRetained=$false
 foreach($file in @($record.files)){
  # Installation may migrate settings. Version rollback keeps current user choices.
  if($record.kind -eq 'install' -and $file.path -match '(?i)(^|/)(OptiScaler\.ini|dlssnr-amd\.ini|RTXMFG-Universal\.json|model-source\.json)$'){continue}
  $live=H024-Path $Game $file.path;$current=if(Test-Path -LiteralPath $live -PathType Leaf){H024-Hash $live}else{''}
  # Match the existing install-rollback policy for user settings, narrowly for
  # ANR. Keep post-upgrade edits (or an intentional deletion). Unchanged newly
  # introduced defaults still follow normal removal. CommitPlan archives the
  # current managed roots before restoring binaries, including this live INI.
  if($record.kind -eq 'install' -and (H155-PreserveRuntimeConfig $file.path) -and $current -cne $file.after){$anrSettingsRetained=$true;continue}
  if($current -cne $file.after){H024-Fail 'L11.RollbackConflict' (L11-T 'ui.4950978e2bd44efb' @($($file.path)))}
  $source=if($file.before){H024-Path (Join-Path $tx 'rollback') $file.path}else{''};$plan+=@{path=$file.path;source=$source;sha256=$file.before}
 }
 L11-CommitPlan $Game $Target $History $Layout $State $plan $null rollback @() $oldState @($record.createdDirectories)
 if($anrSettingsRetained){Write-Host (L11-T 'settings.anr_rollback_kept')}
 Write-Host (L11-T 'ui.06cccfbb5bc7f6d8')
 return $true
}
