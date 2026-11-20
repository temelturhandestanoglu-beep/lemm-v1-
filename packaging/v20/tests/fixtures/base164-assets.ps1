# Yerel model doğrulaması. Sağlayıcı kurulumu, yüklemesi veya ağ çağrısı yoktur.
function Assert-H024ModelSource($Path,$StageRoot){
 $record=H024-Plain $Path
 if(-not(Test-Path -LiteralPath $record -PathType Leaf) -or (Get-Item -LiteralPath $record).Length -le 0 -or (Get-Item -LiteralPath $record).Length -gt 65536){H024-Fail 'H024.ModelSourceRecordSize' (L11-T 'ui.fb4fb5b022c84518')}
 try{$b=H024-Read $record}catch{H024-Fail 'H024.ModelSourceRecordJson' (L11-T 'ui.6b1b9cf587bdb715')}
 if($b -isnot [pscustomobject]){H024-Fail 'H024.ModelSourceRecordInvalid' (L11-T 'ui.13030b2dea06b8b9')}
 foreach($key in @('schema','model_bytes','has_classic','has_small','model_sha256','model_file')){
  if(-not $b.PSObject.Properties[$key]){H024-Fail 'H024.ModelSourceRecordInvalid' (L11-T 'ui.b47c8583b9b149d9' @($key))}
 }
 if(($b.schema -isnot [int] -and $b.schema -isnot [long]) -or $b.schema -ne 1 -or
    ($b.model_bytes -isnot [int] -and $b.model_bytes -isnot [long]) -or $b.model_bytes -le 0 -or
    $b.has_classic -isnot [bool] -or $b.has_small -isnot [bool] -or -not($b.has_classic -or $b.has_small) -or
    $b.model_sha256 -isnot [string] -or $b.model_sha256 -notmatch '^[0-9a-fA-F]{64}$'){
  H024-Fail 'H024.ModelSourceRecordInvalid' (L11-T 'ui.aefa4dbc9537b382')
 }
 $p=$b.model_file
 if($p -isnot [string] -or -not $p -or $p.Length -gt 32767 -or $p.Contains([string][char]0)){
  H024-Fail 'H024.ModelSourceRecordPath' (L11-T 'ui.363c1e2d776cdf59')
 }
 $absolute=if([Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT){$p -match '^(?:[A-Za-z]:[\\/]|[\\/]{2}[^\\/]+[\\/][^\\/]+)'}else{$p.StartsWith('/')}
 if(-not $absolute){H024-Fail 'H024.ModelSourceRecordPath' (L11-T 'ui.f21874c3e0d0d5ed')}
 $physical=H024-Plain $p
 if(-not(Test-Path -LiteralPath $physical -PathType Leaf) -or (Test-PathInside $physical $StageRoot)){
  H024-Fail 'H024.ModelSourceLocation' (L11-T 'ui.ebccc7c60094a96e')
 }
 if((Get-Item -LiteralPath $physical).Length -ne $b.model_bytes -or (H024-Hash $physical) -ne $b.model_sha256){
  H024-Fail 'H024.ModelSourceChanged' (L11-T 'ui.99c3c1b3c00548fc')
 }
 return @{schema=1;model_file=$physical;model_sha256=$b.model_sha256;model_bytes=$b.model_bytes;has_classic=$b.has_classic;has_small=$b.has_small}
}
function Get-H024MochiRequirements($Stage){
 $ini=Join-Path $Stage 'OptiScaler.ini'
 $int4=(H024-IniValue $ini DlssNr MochizukiInt4 false) -match '^(true|1|yes|on)$'
 $aco=(H024-IniValue $ini DlssNr MochizukiAco true) -match '^(true|1|yes|on)$'
 $original=(H024-IniValue $ini DlssNr MochizukiOriginalModel false) -match '^(true|1|yes|on)$'
 if($int4 -and $aco){return @('dlssnr.bin','dlssnr-int4.bin')}
 if($original){return @('dlssnr.bin')}
 return @('dlssnr-small.bin')
}
function Expand-H024Models($Package,$StageRoot,$ModelSource,$ModelsFound,$Pins,[switch]$RecoverClassic,[switch]$Automatic){
 if($RecoverClassic){Write-Host (L11-T 'ui.01df69e4961db4b6')}else{Write-Host (L11-T 'ui.bb3782b0a97f5b13')}
 $extract=H024-Path $Package 'compat-model-tools/dlssnr_extract_model.exe'
 if(-not(Test-Path -LiteralPath $extract)){$extract=H024-Path $Package 'normal/model-tools/dlssnr_extract_model.exe'}
 if((H024-Hash $extract) -notin @('a710f1e405ccb9de8331cb4ec0e8f037dff316d707b5102fc1667dd02c4cba79','266f5767fcfdb7d6d1e71ec4b54a71f45900c22648ba0102eeee43f0dbeead5e')){H024-Fail 'H024.ExtractorIdentity' (L11-T 'ui.00cdb91212332fc3')}
 # Do not let the fallback see partial files from a previous extraction.
 $outputName=if($Automatic){'extracted-models-auto'}else{'extracted-models'}
 $output=Join-Path (Split-Path -Parent $StageRoot) $outputName;[IO.Directory]::CreateDirectory($output)|Out-Null
 try{$sourceBefore=H024-Hash $ModelSource}
 catch{if(-not $Automatic){throw};H024-Fail 'H024.AutomaticModelUnreadable' (L11-T 'model.auto_unreadable') -ModelPickerFallback}
 # Windows PowerShell 5.1 turns a native tool's stderr lines into errors under
 # ErrorActionPreference=Stop; the exit code decides here, not stderr.
 $eap=$ErrorActionPreference;$ErrorActionPreference='Continue'
 try{$toolOutput=@(& $extract $ModelSource $output 2>&1);$toolExit=$LASTEXITCODE}finally{$ErrorActionPreference=$eap}
 if((H024-Hash $ModelSource) -ne $sourceBefore){H024-Fail 'H024.ModelSourceChanged' (L11-T 'ui.2ff83372674786d8')}
 if($toolExit -ne 0){H024-Fail 'H024.ModelExtractionFailed' (L11-T 'ui.8153111db36aae0e') -ModelPickerFallback:$Automatic}
 foreach($name in $Pins.Keys){$p=Join-Path $output $name;if(Test-Path -LiteralPath $p){if((H024-Hash $p) -ne $Pins[$name]){H024-Fail 'H024.ExtractedModelIdentity' (L11-T 'ui.ccd641592b561074' @($name)) -ModelPickerFallback:$Automatic};$ModelsFound[$name]=$p}}
 if($RecoverClassic -and -not $ModelsFound.ContainsKey('dlssnr.bin')){H024-Fail 'H024.ClassicRecoveryMissing' (L11-T 'ui.eec235dc4969964e')}
}
function Prepare-H024Assets($Package,$Stage,$Game,$Engine,$Models,$ModelDll,$Binding,[string]$RuntimeGame='',[string]$StageRoot=''){
 if(-not $RuntimeGame){$RuntimeGame=$Game};if(-not $StageRoot){$StageRoot=$Stage}
 $RuntimeGame=H024-Plain $RuntimeGame;$StageRoot=H024-Plain $StageRoot
 if(($RuntimeGame -ne $Game -and -not(Test-PathInside $RuntimeGame $Game)) -or ($Stage -ne $StageRoot -and -not(Test-PathInside $Stage $StageRoot))){H024-Fail 'H024.ModelSourceLocation' (L11-T 'ui.f49f1f65727ea2b4')}
 $ready=@{mochizuki=$false;files=@();model_source=$null}
 # NR and FG have independent file requirements. A frame-generation-only
 # installation never depends on a model or a retired provider.
 $needMochi=(H024-IniValue (Join-Path $Stage 'OptiScaler.ini') DlssNr Enabled true) -match '^(true|1|yes|on)$'
 $modelSource='';$sameBoundSource=$false;$classicSourceEligible=$false;$explicitRecord=[bool]$Binding
 if($needMochi){
  $existing=Join-Path $RuntimeGame 'OptiScaler/model-source.json'
  $legacy=Join-Path $RuntimeGame 'OptiScaler/Daniel09/runtime-binding.json'
  if(-not $Binding -and (Test-Path -LiteralPath $existing -PathType Leaf)){$Binding=$existing}
  if(-not $Binding -and (Test-Path -LiteralPath $legacy -PathType Leaf)){$Binding=$legacy}
  if($Binding){
   try{$ready.model_source=Assert-H024ModelSource $Binding $StageRoot}
   catch{if($explicitRecord){throw};$ready.source_unavailable=$_.Exception.Message}
  }
  $modelSource=$ModelDll
  if(-not $modelSource -and $ready.model_source){$modelSource=$ready.model_source.model_file}
  if($modelSource){
   $modelSource=H024-Plain $modelSource
   if(-not(Test-Path -LiteralPath $modelSource -PathType Leaf) -or (Test-PathInside $modelSource $StageRoot)){H024-Fail 'H024.ModelSourceMissing' (L11-T 'ui.471399509b065325')}
  }
  # A saved capability describes only the same hash-verified source.
  if($modelSource -and $ready.model_source){
   $sameBoundSource=[StringComparer]::OrdinalIgnoreCase.Equals($modelSource,$ready.model_source.model_file)
   $classicSourceEligible=$sameBoundSource -and $ready.model_source.has_classic
  }
  if($ready.model_source){H024-WriteJson (Join-Path $Stage 'OptiScaler/model-source.json') $ready.model_source}
 }
 $modelsFound=@{};$required=@(Get-H024MochiRequirements $Stage)
 $pins=@{'dlssnr-small.bin'='7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33';'dlssnr.bin'='2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd';'dlssnr-int4.bin'='22a0e2d3db1c2101a67e0d9aad066e0916afbc32cba47820f5ad24d46602319c'}
 # NR-off installs only account for weights already present in the stage.
 $dirs=@((Join-Path $Stage 'dlssnr-amd'))
 if($needMochi){
  Write-Host (L11-T 'ui.3b88eb33d56ba891')
  $dirs=@($Models,(Join-Path $Game 'dlssnr-amd'),(Join-Path $RuntimeGame 'dlssnr-amd'),(Join-Path $Game 'OptiScaler64/dlssnr-amd'),(Join-Path $Package 'models'),(Join-Path $Package 'normal/dlssnr-amd'))
  if($env:LOCALAPPDATA){$dirs+=Join-Path $env:LOCALAPPDATA 'DLSSNR-AMD'}
 }
 # Keep the last occurrence because later model roots have always won.
 $comparer=if([Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT){[StringComparer]::OrdinalIgnoreCase}else{[StringComparer]::Ordinal}
 $seen=New-Object 'System.Collections.Generic.HashSet[string]' -ArgumentList $comparer
 $uniqueDirs=@()
 for($i=$dirs.Count-1;$i -ge 0;$i--){
  $dir=$dirs[$i]
  if(-not $dir -or -not(Test-Path -LiteralPath $dir -PathType Container)){continue}
  $full=[IO.Path]::GetFullPath($dir)
  if($full.Length -gt [IO.Path]::GetPathRoot($full).Length){$full=$full.TrimEnd([IO.Path]::DirectorySeparatorChar,[IO.Path]::AltDirectorySeparatorChar)}
  if($seen.Add($full)){$uniqueDirs=@($full)+$uniqueDirs}
 }
 foreach($dir in $uniqueDirs){foreach($name in $pins.Keys){$p=H024-Path $dir $name;if((Test-Path -LiteralPath $p -PathType Leaf) -and (H024-Hash $p) -eq $pins[$name]){$modelsFound[$name]=$p}}}
 # A usable selected FP8 network is independent of the optional classic/INT4
 # choices. Recover classic when the validated imported source promises it.
 $recoverClassic=$needMochi -and -not $modelsFound.ContainsKey('dlssnr.bin') -and $classicSourceEligible
 $missingRequired=@($required|Where-Object {-not $modelsFound.ContainsKey($_)})
 if($needMochi -and ($missingRequired.Count -or $recoverClassic) -and $modelSource){
  Expand-H024Models $Package $StageRoot $modelSource $modelsFound $pins -RecoverClassic:$recoverClassic
  $missingRequired=@($required|Where-Object {-not $modelsFound.ContainsKey($_)})
 }
 # The verified classic model can satisfy an INT4-only gap locally. An
 # implicit binding that completed but lacked the selected model can fall back.
 $deriveRequiredInt4=$missingRequired.Count -eq 1 -and $missingRequired[0] -eq 'dlssnr-int4.bin' -and $modelsFound.ContainsKey('dlssnr.bin')
 if($needMochi -and $missingRequired.Count -and -not $deriveRequiredInt4 -and -not $ModelDll -and -not $explicitRecord){
  $candidate=Join-Path $Package 'nvngx_dlssnr.dll'
  if(-not $comparer.Equals($candidate,$modelSource)){
   $item=$null
   try{$item=Get-Item -LiteralPath $candidate -Force -ErrorAction Stop}
   catch [System.Management.Automation.ItemNotFoundException]{}
   catch{H024-Fail 'H024.AutomaticModelUnreadable' (L11-T 'model.auto_unreadable') -ModelPickerFallback}
   if($item){
    try{$modelSource=H024-Plain $candidate}
    catch{H024-Fail 'H024.AutomaticModelUnreadable' (L11-T 'model.auto_unreadable') -ModelPickerFallback}
    if($item.PSIsContainer){H024-Fail 'H024.AutomaticModelUnreadable' (L11-T 'model.auto_unreadable') -ModelPickerFallback}
    $sameBoundSource=$false;$classicSourceEligible=$false
    Write-Host (L11-T 'model.auto_try')
    Expand-H024Models $Package $StageRoot $modelSource $modelsFound $pins -Automatic
   }
  }
 }
 foreach($name in $modelsFound.Keys){
  $relative='dlssnr-amd/'+$name;$dst=Join-Path $Stage $relative
  if($needMochi){
   Modern-Copy $modelsFound[$name] $dst
   if((H024-Hash $dst) -ne $pins[$name]){H024-Fail 'H024.ModelChanged' (L11-T 'ui.919ab73f1e5f6c12')}
  }
  $ready.files+=@{path=$relative;sha256=$pins[$name];bytes=(Get-Item -LiteralPath $dst).Length}
 }
 # The menu cannot select INT4 until its weights exist. Prepare the optional
 # choice whenever verified classic weights are available, including an FP8
 # install, without changing the saved model or requiring classic for FP8.
 if($needMochi -and -not $modelsFound.ContainsKey('dlssnr-int4.bin') -and $modelsFound.ContainsKey('dlssnr.bin')){
  Write-Host (L11-T 'ui.978a7914a2733e31')
  $tool=Join-Path $Package 'compat-model-tools/dlssnr-int4-weights.exe'
  if((H024-Hash $tool) -ne '4bb465b5c4faee4063ddaae69b9006eb6c6609c6f3c2cc865668f85e9ee71580'){H024-Fail 'H024.Int4ToolIdentity' (L11-T 'ui.6cb10887045952aa')}
  $derived=Join-Path $Stage 'dlssnr-amd/dlssnr-int4.bin'
  # INT4 is optional: a failure here leaves INT4 unselectable and the install goes on.
  # The tool's output goes to int4-hazirlama.log beside KUR.bat for diagnosis.
  $eap=$ErrorActionPreference;$ErrorActionPreference='Continue'
  try{$toolOutput=@(& $tool $modelsFound['dlssnr.bin'] (Join-Path $Package 'compat-model-tools/int4') $derived 2>&1);$toolExit=$LASTEXITCODE}
  catch{$toolOutput=@([string]$_.Exception.Message);$toolExit=-1}finally{$ErrorActionPreference=$eap}
  $int4Log=Join-Path $Package 'int4-hazirlama.log'
  try{[IO.File]::WriteAllLines($int4Log,[string[]]@(@("exit $toolExit")+@($toolOutput|ForEach-Object{[string]$_})),(New-Object Text.UTF8Encoding $true))}catch{}
  $int4Ok=$false
  try{$int4Ok=($toolExit -eq 0) -and (Test-Path -LiteralPath $derived -PathType Leaf) -and ((H024-Hash $derived) -eq $pins['dlssnr-int4.bin'])}catch{$int4Ok=$false}
  if($int4Ok){
   $modelsFound['dlssnr-int4.bin']=$derived;$ready.files+=@{path='dlssnr-amd/dlssnr-int4.bin';sha256=$pins['dlssnr-int4.bin'];bytes=(Get-Item -LiteralPath $derived).Length}
  }else{
   try{if(Test-Path -LiteralPath $derived){Remove-Item -LiteralPath $derived -Force}}catch{}
   Write-Host ((L11-T 'ui.ede951dea288c599' @($toolExit,$int4Log))) -ForegroundColor Yellow
  }
 }
 $missing=@($required|Where-Object {-not $modelsFound.ContainsKey($_)})
 $ready.mochizuki=$missing.Count -eq 0
 if($needMochi -and -not $ready.mochizuki){H024-Fail 'H024.MochiUnavailable' ((L11-T 'ui.065a7ed73390129b')+($missing -join (L11-T 'ui.0a07f659461970d8'))+(L11-T 'ui.0408f4737f82cee9'))}
 # Report actual file readiness separately from selected-engine availability.
 # This is not a hardware, ACO, Vulkan, or inference success claim.
 $classicVerified=$modelsFound.ContainsKey('dlssnr.bin');$int4Verified=$modelsFound.ContainsKey('dlssnr-int4.bin')
 $int4Missing=@()
 if(-not $classicVerified){$int4Missing+='dlssnr-amd/dlssnr.bin'}
 if(-not $int4Verified){$int4Missing+='dlssnr-amd/dlssnr-int4.bin'}
 if(-not(Test-Path -LiteralPath (Join-Path $Stage 'dlssnr-amd/int4/settings.txt') -PathType Leaf)){$int4Missing+='dlssnr-amd/int4/settings.txt'}
 foreach($relative in @('dlssnr-amd/int4/shaders/temporal','dlssnr-amd/int4/vit','dlssnr-amd/aco/int4/records')){
  if(-not(Test-Path -LiteralPath (Join-Path $Stage $relative) -PathType Container)){$int4Missing+=$relative}
 }
 $int4Ready=$needMochi -and $int4Missing.Count -eq 0
 if($int4Ready){$int4Reason='files_ready';$int4Message=(L11-T 'ui.9e0ae81fd569bfcb')}
 elseif(-not $needMochi){$int4Reason='mochi_not_requested';$int4Message=(L11-T 'ui.4056282c24a452bf')}
 elseif(-not $classicVerified){
  if($sameBoundSource -and -not $classicSourceEligible){$int4Reason='source_has_no_classic';$int4Message=(L11-T 'ui.c8a440fe2f093957')}
  elseif($modelSource){$int4Reason='classic_source_not_verified';$int4Message=(L11-T 'ui.36d13e539e7fd802')}
  else{$int4Reason='classic_source_missing';$int4Message=(L11-T 'ui.5077973fd5ff58ad')}
 }else{$int4Reason='required_files_missing';$int4Message=(L11-T 'ui.4faca31d9bdf9232')}
 $ready.int4=@{files_ready=[bool]$int4Ready;reason=$int4Reason;message=$int4Message;classic_model_verified=[bool]$classicVerified;int4_model_verified=[bool]$int4Verified;classic_source_eligible=[bool]$classicSourceEligible;classic_recovery_requested=[bool]$recoverClassic;missing_files=@($int4Missing);hardware_verified=$false}
 return $ready
}
