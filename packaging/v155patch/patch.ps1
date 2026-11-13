# This validator is deliberately specific to one release. Generic component update policy is unchanged.
function H155P-Plan($Package,$Game,$Layout,$State,$Manifest){
 $registry=L11-LoadRegistry $Game $Layout $State
 $assets=Join-Path (H024-RuntimeRoot $Game $Layout) 'OptiScaler/h024-assets.json'
 if(-not $State.PSObject.Properties['assetsHash'] -or -not(Test-Path -LiteralPath $assets -PathType Leaf) -or (H024-Hash $assets) -cne $State.assetsHash){throw 'Kurulu varlık kaydı değişmiş; yama uygulanmadı.'}
 $pins=@{core='7bc8ab5367b3eacb37f601bf8eea2348c7492f6be8e05a3ca68fbbffc371ae45';runtime='27940050990fdfa25743723986bb30f54fc53505df4f833f6a3ecf9457162798';host='a5a9731b2355e6bff629096973ff1167c86734438e000d2ee9b650a2cc1901b7';sr=''}
 $paths=@{core='@host';runtime='MochizukiNrRuntime.dll';host='OptiScalerDx9Host.exe';sr='OptiScaler/streamline/nvngx_dlss.dll'}
 $sources=@{core='opennr/OptiScaler.dll';runtime='opennr/MochizukiNrRuntime.dll';host='opennr/x86/OptiScalerDx9Host.exe';sr='bundled/OptiScaler/streamline/nvngx_dlss.dll'}
 $owners=@{core='core';runtime='mochi';host='bridges';sr='streamline'}
 if($Manifest.schema -ne 1 -or $Manifest.product -cne 'Lemmylevni' -or $Manifest.version -cne '1.5.5-duzeltme1' -or $Manifest.source_revision -notmatch '^[0-9a-f]{40}$' -or @($Manifest.files).Count -ne 4){throw 'Geçersiz düzeltme bildirimi.'}
 $components=@{};$owned=@{}
 foreach($component in @($registry.components)){
  if($components.ContainsKey($component.id)){throw 'Tekrarlanan bileşen kaydı.'};$components[$component.id]=$component
  foreach($file in @($component.files)){
   if($owned.ContainsKey($file.path)){throw 'Çakışan dosya sahipliği.'};$owned[$file.path]=@{component=$component.id;file=$file}
   L11-CheckFile $Game $file -UserConfiguration:($component.id -ceq 'anr')
  }
 }
 foreach($id in @('core','mochi','bridges','streamline')){if(-not $components.ContainsKey($id)){throw 'Gerekli 1.5.5 bileşeni yok.'}}
 $patched=$components.core.version -ceq '1.5.5-duzeltme1'
 if(-not $patched -and $components.core.version -cne '1.5.5'){throw 'Bu yama yalnızca belirtilen 1.5.5 kurulumu içindir.'}
 $expectedRevision=if($patched){$Manifest.source_revision}else{'47c5fa5c2c49b669b8dafd3d29d364e1dbabcd32'}
 if($registry.source_revision -cne $expectedRevision){throw 'Kurulu kaynak sürümü yamanın beklediği sürüm değil.'}
 $seen=@{};$plan=@();$changed=@{};$absent=@()
 foreach($row in @($Manifest.files)){
  L11-Required $row @('id','path','source','sha256','bytes','architecture','exports_sha256','expected_sha256')
  if(-not $pins.ContainsKey($row.id) -or $seen.ContainsKey($row.id) -or $row.path -cne $paths[$row.id] -or $row.expected_sha256 -cne $pins[$row.id] -or $row.architecture -cne 'x64' -or $row.source -cne $sources[$row.id]){throw 'Yama kapsamı geçersiz; dosya değiştirilmedi.'}
  $seen[$row.id]=$true
  $source=L11-CopyObject $row;$source.path=$row.source;L11-CheckFile $Package $source
  if($row.id -eq 'host' -and $Layout.architecture -ne 'x86'){continue}
  $relative=L11-GameRelative $Layout runtime $row.path;L11-AssertUpdatePath $Game $relative|Out-Null
  $live=H024-Path $Game $relative;$owner=$owners[$row.id];$old=$owned[$relative]
  if($row.id -eq 'sr' -and -not $patched){
   if($old -or (Test-Path -LiteralPath $live)){throw 'Yeni SR yolunda mevcut veya sahipliği bilinmeyen dosya var.'}
   $absent+=$relative
  }else{
   $expected=if($patched){$row.sha256}else{$row.expected_sha256}
   if(-not $old -or $old.component -cne $owner -or $old.file.sha256 -cne $expected -or (H024-Hash $live) -cne $expected){throw 'Kurulu dosyalar beklenen tam sürümle eşleşmiyor; kısmi yama reddedildi.'}
   if($patched -and ($old.file.bytes -ne $row.bytes -or $old.file.architecture -cne $row.architecture -or $old.file.exports_sha256 -cne $row.exports_sha256)){throw 'Yamalı dosya kaydı geçersiz.'}
  }
  if($patched){continue}
  $record=[pscustomobject][ordered]@{path=$relative;sha256=$row.sha256;bytes=$row.bytes;architecture=$row.architecture;exports_sha256=$row.exports_sha256}
  $component=$components[$owner]
  $component.files=@($component.files|Where-Object {$_.path -cne $relative})+@($record)
  $component.identity_sha256=L11-Identity $component.files;$component.installed=$true
  if($row.id -eq 'host'){
   $build=$Manifest.helper_host_build
   if($build.source_revision -cne $Manifest.source_revision -or $build.sha256 -cne $row.sha256 -or $build.passed -ne $true){throw 'Yardımcı derleme kanıtı eşleşmiyor.'}
   $helper=[pscustomobject][ordered]@{path='OptiScalerDx9Host.exe';source=$row.source;architecture=$row.architecture;sha256=$row.sha256;bytes=$row.bytes;exports_sha256=$row.exports_sha256;source_revision=$Manifest.source_revision;inherited_pinned_binary=$false;rebuilt=$true;build=$build}
   $component|Add-Member -NotePropertyName helper_host -NotePropertyValue $helper -Force
  }
  $changed[$owner]=$true
  $item=@{path=$relative;source=(H024-Path $Package $row.source);sha256=$row.sha256}
  if($row.expected_sha256){$item.expected_sha256=$row.expected_sha256}
  $plan+=$item
 }
 if($patched){return @{already=$true}}
 $components.core.version='1.5.5-duzeltme1';$registry.source_revision=$Manifest.source_revision
 # Runtime and bridge/provider versions retain their existing ABI/provider labels.
 return @{already=$false;registry=$registry;plan=$plan;components=@($changed.Keys)+@('patch-1.5.5-duzeltme1');absent=$absent}
}
function H155P-DescribeAssets($Stage,$Layout,$Registry){
 $path=Join-Path (H024-RuntimeRoot $Stage $Layout) 'OptiScaler/h024-assets.json'
 $receipt=H024-Read $path;$owned=@{}
 foreach($component in @($Registry.components)){
  foreach($file in @($component.files)){$owned[$file.path]=$file}
 }
 foreach($row in @($receipt.runtime_files)){
  $relative=L11-GameRelative $Layout runtime $row.path;$file=$owned[$relative]
  if(-not $file -or $file.sha256 -cne $row.sha256 -or $file.bytes -ne $row.bytes){throw 'Varlık kaydı doğrulanmış bileşenle eşleşmiyor.'}
  $row|Add-Member -NotePropertyName architecture -NotePropertyValue $file.architecture -Force
  $row|Add-Member -NotePropertyName exports_sha256 -NotePropertyValue $file.exports_sha256 -Force
 }
 $receipt|Add-Member -NotePropertyName product_version -NotePropertyValue '1.5.5-duzeltme1' -Force
 $receipt|Add-Member -NotePropertyName source_revision -NotePropertyValue $Registry.source_revision -Force
 H024-WriteJson $path $receipt
}
function Invoke-H155Patch($Package,$Target,$Action){
 $engine=$Package
 . (Join-Path $engine 'installer/h024/transaction.ps1')
 . (Join-Path $engine 'installer/h024/assets.ps1')
 . (Join-Path $engine 'installer/modern.ps1')
 . (Join-Path $engine 'installer/common.ps1')
 $Package=H024-Plain $Package;$Target=H024-Plain $Target;$Game=Split-Path -Parent $Target;$exeName=Split-Path -Leaf $Target
 if(-not(Test-Path -LiteralPath $Target -PathType Leaf) -or [IO.Path]::GetExtension($Target) -ine '.exe'){throw 'Oyunun EXE dosyasını seçin.'}
 if((Test-PathInside $Game $Package) -or (Test-PathInside $Package $Game)){throw 'Yama klasörü oyun klasörünün dışında olmalı.'}
 $pe=Get-H024TargetPe $Target;Assert-H024EntryArguments $pe.bit auto auto
 $sha=[Security.Cryptography.SHA256]::Create();try{$lockId=[BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($Game.ToUpperInvariant()))).Replace('-','')}finally{$sha.Dispose()}
 $mutex=New-Object Threading.Mutex($false,('Local\LemmylevniH024-'+$lockId));$locked=$false
 try{
  try{$locked=$mutex.WaitOne(0)}catch [Threading.AbandonedMutexException]{$locked=$true}
  if(-not $locked){throw 'Başka bir kurulum işlemi sürüyor.'}
  Assert-H024InstallationClosed $Target $pe.bit
  $exeHash=H024-Hash $Target;$history=H024-Path $Game 'lemmylevni-h024-history'
  H024-Recover $history $Game $exeName $exeHash $pe.bit
  if($Action -eq 'recover'){Write-Host 'Kesintiye uğrayan işlem kurtarıldı.';return}
  $state=H024-LoadState $history $exeName $exeHash
  if(-not $state -or $state.status -ne 'installed'){throw 'Geçerli 1.5.5 kurulumu bulunamadı.'}
  if($state.PSObject.Properties['layout']){$layout=Assert-H024Layout $state.layout $pe.bit}
  elseif($pe.bit -eq 64){$layout=New-H024Layout 64}else{throw 'Kurulum yerleşimi eksik.'}
  if($Action -eq 'rollback'){
   if(-not $state.PSObject.Properties['lastTransaction']){throw 'Geri alınacak düzeltme yok.'}
   $operation=H024-Path $history ($state.lastTransaction+'/operation.json')
   if((H024-Hash $operation) -cne $state.lastOperationHash){throw 'Geri alma kaydı değişmiş.'}
   $record=H024-Read $operation
   if($record.kind -cne 'update' -or 'patch-1.5.5-duzeltme1' -cnotin @($record.components)){throw 'Son işlem bu düzeltme değil; geri alma durduruldu.'}
   if(-not(L11-Rollback $Game $Target $history $layout $state)){throw 'Düzeltme geri alınamadı.'}
   return
  }
  $update=H155P-Plan $Package $Game $layout $state (H024-Read (Join-Path $Package 'patch.json'))
  if($update.already){Write-Host '1.5.5-duzeltme1 zaten eksiksiz kurulu; değişiklik yapılmadı.';return}
  # CommitPlan checks existing-file pins and before/after inventories. New SR
  # absence is checked after the hook and again before commit, so insertion
  # during validation/staging cannot become an overwritten unowned file.
  function H024-Observe($Name){
   if(Get-Command H024-Checkpoint -ErrorAction SilentlyContinue){H024-Checkpoint $Name}
   if($Name -in @('update-before-stage','prepared')){
    foreach($path in $update.absent){if(Test-Path -LiteralPath (H024-Path $Game $path)){throw 'Yeni SR yolu hazırlık sırasında değişti; yama durduruldu.'}}
   }
  }
  $originalAssetRefresh=(Get-Command L11-RefreshAssets).ScriptBlock
  function L11-RefreshAssets($Game,$Stage,$Layout,$Registry,$Roots){
   & $originalAssetRefresh $Game $Stage $Layout $Registry $Roots
   H155P-DescribeAssets $Stage $Layout $Registry
  }
  L11-CommitPlan $Game $Target $history $layout $state $update.plan $update.registry update $update.components
  Write-Host '1.5.5-duzeltme1 uygulandı. INI dosyaları korundu.'
 }finally{if($locked){$mutex.ReleaseMutex()};$mutex.Dispose()}
}
