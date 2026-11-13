# Staged metadata only. The inherited H024 commit/recovery/update policy is unchanged.
function H156-DescribeAssets($Stage,$Layout){
 $registry=H156-ReadRegistry $Stage $Layout
 $path=Join-Path (H024-RuntimeRoot $Stage $Layout) 'OptiScaler/h024-assets.json'
 $receipt=H024-Read $path;$owned=@{}
 foreach($component in @($registry.components)){foreach($file in @($component.files)){$owned[$file.path]=$file}}
 foreach($row in @($receipt.runtime_files)){
  $file=$owned[(L11-GameRelative $Layout runtime $row.path)]
  if(-not $file -or $file.sha256 -cne $row.sha256 -or $file.bytes -ne $row.bytes){throw 'Varlık kaydı doğrulanmış bileşenle eşleşmiyor.'}
  $row|Add-Member -NotePropertyName architecture -NotePropertyValue $file.architecture -Force
  $row|Add-Member -NotePropertyName exports_sha256 -NotePropertyValue $file.exports_sha256 -Force
 }
 $receipt|Add-Member -NotePropertyName product_version -NotePropertyValue '1.5.6' -Force
 $receipt|Add-Member -NotePropertyName source_revision -NotePropertyValue $registry.source_revision -Force
 $receipt|Add-Member -NotePropertyName components_sha256 -NotePropertyValue (H024-Hash (L11-RegistryPath $Stage $Layout)) -Force
 H024-WriteJson $path $receipt
}
function H156-ReadRegistry($Stage,$Layout){
 # This is the already verified staged registry, before state.json is committed.
 $registry=H024-Read (L11-RegistryPath $Stage $Layout)
 if($registry.schema -ne 1 -or $registry.product -cne 'Lemmylevni' -or $registry.source_revision -notmatch '^[0-9a-f]{40}$'){throw 'Hazırlanan bileşen kaydı geçersiz.'}
 return $registry
}
