# KUR owns only this exact standalone NeuralHub loader. Never execute it.
function H238-IsStub($Path){
 if(-not(Test-Path -LiteralPath $Path -PathType Leaf)){return $false}
 $file=Get-Item -LiteralPath $Path -Force
 return ($file.Length -eq 96768 -and (H024-Hash $Path) -ceq '79deb87b84ed00fe34cc9d848aeeb9f9e7379c0f7dc9b1cf7cec250d3abf137d')
}
function H238-StubPlan($Game,$Layout,$State,$Action){
 $plan=@{retire=$false;enroll=$false}
 $installed=$State -and $State.status -eq 'installed'
 $enrolled=$installed -and $State.PSObject.Properties['danielStub'] -and $State.danielStub -eq $true
 $plan.enroll=[bool]$enrolled
 $selected=$Layout.proxy -ieq 'winmm.dll'
 $file=Get-Item -LiteralPath (Join-Path $Game 'winmm.dll') -Force -ErrorAction SilentlyContinue
 if(-not $file){return $plan}
 if($file.Attributes -band [IO.FileAttributes]::ReparsePoint -or $file.PSIsContainer){
  if($enrolled -or $selected){H024-Fail 'H238.StubConflict' 'winmm.dll bağlantı veya dizin; işlemin üzerine yazması engellendi.'}
  return $plan
 }
 $path=H024-Path $Game 'winmm.dll'
 if(H238-IsStub $path){
  if($Action -eq 'install'){$plan.retire=$true;$plan.enroll=$true}
  return $plan
 }
 if($selected -and $installed){
  $registry=L11-LoadRegistry $Game $Layout $State
  foreach($component in $registry.components){
   foreach($record in $component.files){
    if($record.path -ieq 'winmm.dll' -and $record.sha256 -ceq (H024-Hash $path)){return $plan}
   }
  }
 }
 if($selected -or $enrolled){H024-Fail 'H238.StubConflict' 'winmm.dll kimliği kurulum kaydıyla eşleşmiyor. Dosya korundu.'}
 return $plan
}
function H238-ExpandGeneration($State,$History,$Tmp,[string[]]$Roots){
 # Both previous snapshots were checked by LoadState. Keep them intact for
 # version rollback and bind the exact observed stub to a new pair of snapshots.
 $previous=@($State.roots)
 if('winmm.dll' -in $previous -or (H024-Json @($Roots|Where-Object {$_ -ine 'winmm.dll'})) -cne (H024-Json $previous)){
  H024-Fail 'H024.FootprintChanged' (L11-T 'ui.7902e7d156443e4f')
 }
 $stub=H024-Path $Tmp 'rollback/winmm.dll'
 if(-not(H238-IsStub $stub)){H024-Fail 'H238.StubConflict' 'Geçiş sırasında NeuralHub yükleyicisinin kimliği değişti.'}
 foreach($name in @('before','original')){
  $source=H024-Path $History ($State.generation+'/'+$name)
  $dest=H024-Path $Tmp ('generation/'+$name)
  H024-CopyRoots $source $dest $previous
  Modern-Copy $stub (Join-Path $dest 'winmm.dll')
  H024-AssertInventory $dest $previous (H024-Read (H024-Path $History ($State.generation+'/'+$name+'-inventory.json')))
  if(-not(H238-IsStub (Join-Path $dest 'winmm.dll'))){H024-Fail 'H238.StubConflict' 'Yükleyici yedeği doğrulanamadı.'}
  $inventory=H024-Path $Tmp ('generation/'+$name+'-inventory.json')
  H024-WriteJson $inventory @(H024-Inventory $dest $Roots)
  $State.($name+'Hash')=H024-Hash $inventory
 }
 $State.generation='generation-'+[guid]::NewGuid().ToString('N')
 $State.roots=$Roots
 $State|Add-Member -NotePropertyName danielStub -NotePropertyValue $true -Force
}
function H238-IniValue($Ini,[string]$Section,[string]$Key){
 if($Ini.Contains($Section) -and $Ini[$Section].Contains($Key)){
  $value=([string]$Ini[$Section][$Key]).Trim()
  if($value -and $value -ine 'auto'){return $value}
 }
 return ''
}
function H238-ReadSlot($Directory,[string]$Slot){
 if(-not $Directory -or -not [IO.Path]::IsPathRooted($Directory)){return}
 try{
  $index=H024-Path $Directory 'index.ini'
  if(-not(Test-Path -LiteralPath $index -PathType Leaf)){return}
  $ini=Modern-Ini $index
  $file=H238-IniValue $ini $Slot 'File';$sha=H238-IniValue $ini $Slot 'Sha256'
  if(-not $file -or $sha -notmatch '^[0-9a-fA-F]{64}$'){return}
  $source=H024-Path $Directory $file
  if(-not(Test-Path -LiteralPath $source -PathType Leaf) -or (Get-Item -LiteralPath $source).Length -le 0 -or (H024-Hash $source) -ine $sha){return}
  $extra=@()
  foreach($key in $ini[$Slot].Keys){
   if($key -notin @('File','Sha256','FileVersion') -and $key -match '^[A-Za-z][A-Za-z0-9_]*$'){$extra+=($key+'='+$ini[$Slot][$key])}
  }
  return @{path=$source;sha=$sha.ToLowerInvariant();version=(H238-IniValue $ini $Slot 'FileVersion');extra=$extra}
 }catch{
  if($_.Exception.Data['H024Code'] -in @('H024.PathLinked','H024.PathUnsafe')){return}
  throw
 }
}
function H238-DataRecords($State){
 if($State -and $State.status -eq 'installed' -and $State.PSObject.Properties['danielData']){
  foreach($row in @($State.danielData)){
   if($row.path -cnotin @('index.ini','nvngx_dlssnr.dll','nvngx_dlssg.dll') -or $row.sha256 -cnotmatch '^[0-9a-f]{64}$'){
    H024-Fail 'H238.DataReceipt' 'Daniel veri kaydında beklenmeyen dosya veya kimlik var.'
   }
   $row
  }
 }
}
function H238-StageData($Package,$RuntimeGame,$StageRuntime,$State,[string]$StorePath=''){
 $ini=Modern-Ini (Join-Path $StageRuntime 'OptiScaler.ini')
 $owned=@{};foreach($row in @(H238-DataRecords $State)){$owned[$row.path]=$row.sha256}
 if(H238-IniValue $ini 'DanielMFG' 'DataPath'){H238-DataRecords $State;return}
 $relative='OptiScaler/DanielMFG/lemmylevni-data'
 $data=H024-Path $StageRuntime $relative
 foreach($name in @('index.ini','nvngx_dlssnr.dll','nvngx_dlssg.dll')){
  $path=H024-Path $data $name
  $entry=Get-Item -LiteralPath $path -Force -ErrorAction SilentlyContinue
  if($entry -and ($entry.PSIsContainer -or ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) -or -not $owned.ContainsKey($name) -or $owned[$name] -cne (H024-Hash $path))){
   H024-Fail 'H238.DataConflict' ("Daniel için ayrılan konumda kullanıcı dosyası bulundu: "+$path)
  }
 }
 $library=H238-IniValue $ini 'Libraries' 'OptiDllPath'
 if(-not $library){$library='OptiScaler'}
 if(-not [IO.Path]::IsPathRooted($library)){$library=Join-Path $RuntimeGame $library}
 $roots=@((Join-Path $RuntimeGame 'DanielMFG/data'),(Join-Path $library 'DanielMFG/data'))
 if($StorePath -and [IO.Path]::IsPathRooted($StorePath)){$roots+=Join-Path $StorePath 'data'}
 if($owned.ContainsKey('index.ini')){$roots+=$data}
 [IO.Directory]::CreateDirectory($data)|Out-Null
 $lines=@()
 foreach($slot in @('nr','fg')){
  $model=$null
  foreach($root in $roots){$model=H238-ReadSlot $root $slot;if($model){break}}
  if(-not $model){
   if($slot -eq 'nr'){
    $source=H024-Path $Package 'Ekler/NeuralHub-NR/nvngx_dlssnr.dll'
    $size=266424944;$sha='2bc19bc09a7b89dd44f73e2ac0108fcc586e2154bdd0830f242f4f040e28789f';$fields=@('Models=HT, CC')
   }else{
    $source=H024-Path $Package 'bundled/OptiScaler/streamline/nvngx_dlssg.dll'
    $size=7506544;$sha='8d59d49b36410dd6b62fef2503a5871d347415bd85d943fa0848563a95dd50c7';$fields=@()
   }
   if(-not(Test-Path -LiteralPath $source -PathType Leaf) -or (Get-Item -LiteralPath $source).Length -ne $size -or (H024-Hash $source) -cne $sha){
    H024-Fail 'H238.ModelIdentity' ("Paketin Daniel modeli doğrulanamadı: "+$slot)
   }
   $model=@{path=$source;sha=$sha;version='310.9.16.0';extra=$fields}
  }
  $name=if($slot -eq 'nr'){'nvngx_dlssnr.dll'}else{'nvngx_dlssg.dll'}
  $dst=H024-Path $data $name
  if(-not(Test-Path -LiteralPath $dst -PathType Leaf) -or (H024-Hash $dst) -cne $model.sha){Modern-Copy $model.path $dst}
  if((H024-Hash $dst) -cne $model.sha){H024-Fail 'H238.ModelChanged' 'Daniel modeli geçici kurulum alanında doğrulanamadı.'}
  $lines+=@("[$slot]","File=$name",("Sha256="+$model.sha),("FileVersion="+$model.version))+@($model.extra)+@('')
  [pscustomobject][ordered]@{path=$name;sha256=$model.sha}
 }
 # UTF-16 LE BOM is the Unicode format for GetPrivateProfileStringW.
 $index=H024-Path $data 'index.ini'
 [IO.File]::WriteAllLines($index,[string[]]$lines,[Text.Encoding]::Unicode)
 [pscustomobject][ordered]@{path='index.ini';sha256=(H024-Hash $index)}
}
function H238-StageRuntimeHint($Runtime,$Verified,$State,[switch]$ExplicitFgOnly){
 if(-not $Verified -or -not [IO.Path]::IsPathRooted($Verified) -or $Verified -match '[\x00-\x1f]'){
  H024-Fail 'H238.RuntimeHint' 'Doğrulanan NeuralHub çalışma zamanı konumu geçersiz.'
 }
 $hint=H024-Path $Runtime 'OptiScaler/DanielMFG/installation.ini'
 $entry=Get-Item -LiteralPath $hint -Force -ErrorAction SilentlyContinue
 if($entry -and ($entry.PSIsContainer -or ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) -or -not $State -or
    $State.status -ne 'installed' -or -not $State.PSObject.Properties['danielInstallationHash'] -or (H024-Hash $hint) -cne $State.danielInstallationHash)){
  H024-Fail 'H238.DataConflict' 'Daniel kurulum kaydının yerinde kullanıcı dosyası bulundu.'
 }
 # The old FG-only host is authorized by an explicit RuntimePath. Keeping
 # it as an automatic hint would shadow a registered NR-capable runtime.
 if($ExplicitFgOnly){
  if($entry){Remove-Item -LiteralPath $hint -Force}
  return ''
 }
 [IO.Directory]::CreateDirectory((Split-Path -Parent $hint))|Out-Null
 [IO.File]::WriteAllLines($hint,[string[]]@('[NeuralHub]',("RuntimePath="+$Verified)),[Text.Encoding]::Unicode)
 return H024-Hash $hint
}
