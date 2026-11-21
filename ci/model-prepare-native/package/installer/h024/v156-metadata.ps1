# Staged metadata only. The inherited H024 commit/recovery/update policy is unchanged.
function H156-DescribeAssets($Stage,$Layout){
 $registry=H156-ReadRegistry $Stage $Layout
 $path=Join-Path (H024-RuntimeRoot $Stage $Layout) 'OptiScaler/h024-assets.json'
 $receipt=H024-Read $path;$owned=@{}
 foreach($component in @($registry.components)){foreach($file in @($component.files)){$owned[$file.path]=$file}}
 foreach($row in @($receipt.runtime_files)){
  $relative=L11-GameRelative $Layout runtime $row.path;$file=$owned[$relative]
  if(-not $file){
   # Historical runtime shader/support files are in the verified runtime map
   # but not the component catalog. Describe their actual staged bytes without
   # changing ownership, update permissions, or transaction roots.
   $actual=H024-Path $Stage $relative
   if(-not(Test-Path -LiteralPath $actual -PathType Leaf) -or (Get-Item -LiteralPath $actual).Length -ne $row.bytes -or (H024-Hash $actual) -cne $row.sha256){throw 'Hazırlanan çalışma zamanı dosyası değişmiş.'}
   $architecture='data';$exports=''
   if([IO.Path]::GetExtension($actual) -in @('.dll','.exe','.asi')){
    $pe=Get-H024Pe $actual -Exports;$architecture=if($pe.bit -eq 64){'x64'}else{'x86'};$exports=$pe.exports_sha256
   }
   $file=[pscustomobject]@{sha256=$row.sha256;bytes=$row.bytes;architecture=$architecture;exports_sha256=$exports}
  }
  if($file.sha256 -cne $row.sha256 -or $file.bytes -ne $row.bytes){throw 'Varlık kaydı doğrulanmış bileşenle eşleşmiyor.'}
  $row|Add-Member -NotePropertyName architecture -NotePropertyValue $file.architecture -Force
  $row|Add-Member -NotePropertyName exports_sha256 -NotePropertyValue $file.exports_sha256 -Force
 }
 $receipt|Add-Member -NotePropertyName product_version -NotePropertyValue '2.0.0' -Force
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
