param([Parameter(Mandatory=$true)][string]$Package,[Parameter(Mandatory=$true)][string]$Out,[string]$PreparedStage='',[switch]$OnlySelection)
$ErrorActionPreference='Stop'
function Assert($Condition,[string]$Message){if(-not $Condition){throw $Message}}
function H024-Hash($Path){(Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()}
function H024-Plain($Path){[IO.Path]::GetFullPath($Path)}
function H024-Path($Root,$Relative){Join-Path $Root $Relative}
function Test-PathInside($Child,$Parent){$c=[IO.Path]::GetFullPath($Child);$p=[IO.Path]::GetFullPath($Parent).TrimEnd([IO.Path]::DirectorySeparatorChar)+[IO.Path]::DirectorySeparatorChar;$c.StartsWith($p,[StringComparison]::OrdinalIgnoreCase)}
function H024-Fail($Code,$Message){throw ($Code+': '+$Message)}
function H024-Read($Path){Get-Content -LiteralPath $Path -Raw|ConvertFrom-Json}
function H024-WriteJson($Path,$Value){[IO.Directory]::CreateDirectory((Split-Path -Parent $Path))|Out-Null;[IO.File]::WriteAllText($Path,($Value|ConvertTo-Json -Depth 40),(New-Object Text.UTF8Encoding $false))}
function Modern-Copy($Source,$Destination){[IO.Directory]::CreateDirectory((Split-Path -Parent $Destination))|Out-Null;Copy-Item -LiteralPath $Source -Destination $Destination -Force}
# Compile the unchanged installer's two reader functions from its actual AST.
# No top-level installer actions are executed by this fixture.
foreach($definition in @(@('installer/modern.ps1','Modern-Ini'),@('installer/h024/transaction.ps1','H024-IniValue'))){
 $tokens=$null;$errors=$null
 $ast=[Management.Automation.Language.Parser]::ParseFile((Join-Path $Package $definition[0]),[ref]$tokens,[ref]$errors)
 Assert (-not $errors.Count) 'Baseline installer reader could not be parsed'
 $function=@($ast.FindAll({param($node) $node -is [Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq $definition[1]},$true))
 Assert ($function.Count -eq 1) 'Baseline installer reader is ambiguous'
 . ([ScriptBlock]::Create($function[0].Extent.Text))
}
. (Join-Path $Package 'installer/h024/assets.ps1')
$script:legacyCalls=0
function Prepare-H024Assets($Package,$Stage,$Game,$Engine,$Models,$ModelDll,$Binding,[string]$RuntimeGame='',[string]$StageRoot=''){$script:legacyCalls++;return @{mochizuki=$false;files=@();model_source=$null;delegated=$Engine}}
$helper=Join-Path $PSScriptRoot 'mochi-assets.ps1'
Assert (Test-Path -LiteralPath $helper) 'Production Mochi 1.1 model preparation is missing'
. $helper
if($PreparedStage){
 # Reuse-only verification cannot execute a PE or any substitute tool.
 function Invoke-Mochi110Tool($Tool,$Arguments,$Log){throw 'Reuse-only test prohibits external tool execution'}
}
Assert (-not(Test-Path -LiteralPath $Out)) 'Use a fresh test output folder'
[IO.Directory]::CreateDirectory($Out)|Out-Null
function New-Stage($Name,$Network,[string]$Adapter='native'){
 $stage=Join-Path $Out $Name;[IO.Directory]::CreateDirectory($stage)|Out-Null
 [IO.File]::WriteAllText((Join-Path $stage 'OptiScaler.ini'),"[DlssNr]`nEnabled=true`nNrBackend=mochizuki`nMochizukiInt4=false`nMochizukiOriginalModel=false`n")
 [IO.File]::WriteAllText((Join-Path $stage 'dlssnr-amd.ini'),"; saved comment`n[Lemmylevni]`nSettingsSchema=110`nAdapter=$Adapter`n[Network]`nModel=$Network`n[CC_SILVER_AARDWOLD_OPTIMIZED]`nLayers=0`n[Unknown]`nKeep=yes`n")
 return $stage
}
if($OnlySelection){
 $case=New-Stage 'selection' 'CC_SILVER_AARDWOLD_OPTIMIZED'
 $hostIni=Join-Path $case 'OptiScaler.ini';$networkIni=Join-Path $case 'dlssnr-amd.ini'
 $initial=[IO.File]::ReadAllText($networkIni)
 $cases=@(
  @{name='explicit layer ignores unused global';tail="[Layer1]`nNetwork=CC_SMALL_FP8`n";want=@('dlssnr-amd/CC_SMALL_FP8.bin')},
  @{name='inherit uses global Quality';tail="[Layer1]`nNetwork=`n";want=@('dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED.bin','dlssnr-amd/CC_SILVER_AARDWOLD.bin')},
  @{name='disabled stays disabled after invalid boolean';tail="[Layer1]`nEnabled=0`nEnabled=invalid`nNetwork=CC_SMALL_FP8`n";want=@()},
  @{name='toggle can enable without file publication';tail="[Layer1]`nEnabled=0`nToggleKey=F8`nNetwork=CC_SMALL_FP8`n";want=@('dlssnr-amd/CC_SMALL_FP8.bin')},
  @{name='first numeric layer only';tail="[NRControl]`nLayers=0`n[Layer7]`nNetwork=CC_SILVER_AARDWOLD`n[Layer2]`nNetwork=CC_SMALL_FP8`n";want=@('dlssnr-amd/CC_SMALL_FP8.bin')},
  @{name='duplicate section replaces whole layer';tail="[Layer1]`nNetwork=CC_SMALL_FP8`n[Layer1]`nEnabled=0`n";want=@()},
  @{name='multiple enabled models';tail="[NRControl]`nLayers=1`n[Layer1]`nNetwork=CC_SMALL_FP8`n[Layer2]`nNetwork=CC_SILVER_AARDWOLD`n";want=@('dlssnr-amd/CC_SILVER_AARDWOLD.bin','dlssnr-amd/CC_SMALL_FP8.bin')}
 )
 foreach($row in $cases){
  [IO.File]::WriteAllText($networkIni,$initial+$row.tail)
  $selection=Get-Mochi110Selection $case
  Assert (($selection.required -join '|') -ceq ($row.want -join '|')) ('Wrong model requirements: '+$row.name)
  $verified=@{};foreach($path in $selection.required){$verified[$path]='already hash-verified boundary'}
  $projection=Get-Mochi110Readiness $selection $verified
  Assert ($projection.schema -eq 110 -and $projection.adapter -eq 'native' -and $projection.missing_selected.Count -eq 0 -and -not $projection.hardware_verified) ('Wrong readiness: '+$row.name)
  Assert (($projection.required_model_files -join '|') -ceq ($selection.required -join '|')) 'Readiness changed model requirement paths'
  foreach($field in @('selected','required_model_files','missing_selected','available','levels','legacy_experimental','legacy_int4','failures','hardware_verified')){Assert $projection.ContainsKey($field) ('Missing readiness field: '+$field)}
 }
 $autoCases=@("[RenoDX]`nNRFrameReuse=1`n", "[RenoDX]`nEnabled=0`n", "[Inspect]`nScale=1`n", "[HUDfix]`nMode=auto`n", "[RenoDX]`nNRFastMethod=2`n", "[Network]`nMemoryGuard=0`n", "[wilsjo2]`nIntensity=1`n", "[RenoDX]`nNRFrameReuse=1`nNRFrameReuse=0`n")
 [IO.File]::WriteAllText($hostIni,"[DlssNr]`nEnabled=true`nMochizukiOriginalModel=true`nMochizukiInt4=true`n")
 foreach($tail in $autoCases){
  [IO.File]::WriteAllText($networkIni,"[Lemmylevni]`nSettingsSchema=110`nAdapter=auto`n[Network]`nModel=CC_SMALL_FP8`n"+$tail)
  $selection=Get-Mochi110Selection $case
  Assert ($selection.adapter -eq 'native' -and ($selection.required -join '|') -eq 'dlssnr-amd/CC_SMALL_FP8.bin') 'Automatic official feature route used dormant compatibility model flags'
 }
 [IO.File]::WriteAllText($hostIni,"[DlssNr]`nEnabled=true`n")
 [IO.File]::WriteAllText($networkIni,"[Lemmylevni]`nSettingsSchema=110`nAdapter=auto`n[Network]`nModel=CC_SMALL_FP8`n[RenoDX]`nNRIntensity=1`nNRFastMethod=1`n")
 Assert ((Get-Mochi110Selection $case).adapter -eq 'compatibility') 'An already implemented compatibility control forced native processing'
 $selected=@{adapter='native';requests=@(@{model='CC_SMALL_FP8_OPTIMIZED';layers=3});required=@('dlssnr-amd/CC_SMALL_FP8.bin','dlssnr-amd/CC_SMALL_FP8_OPTIMIZED.bin','dlssnr-amd/CC_SMALL_FP8_OPTIMIZED_INT4.bin','dlssnr-amd/CC_SMALL_FP8_OPTIMIZED_INT4_SINK.bin')}
 $pins=@{'dlssnr-amd/CC_SMALL_FP8.bin'=1;'dlssnr-amd/CC_SMALL_FP8_OPTIMIZED.bin'=1;'dlssnr-amd/CC_SMALL_FP8_OPTIMIZED_INT4.bin'=1}
 $projected=Get-Mochi110Readiness $selected $pins
 Assert ($projected.missing_selected.Count -eq 1 -and -not $projected.levels.CC_SMALL_FP8_OPTIMIZED[3]) 'Incomplete Small Ultra reported ready'
 $pins['dlssnr-amd/CC_SMALL_FP8_OPTIMIZED_INT4_SINK.bin']=1
 Assert ((Get-Mochi110Readiness $selected $pins).levels.CC_SMALL_FP8_OPTIMIZED[3]) 'Complete Small Ultra reported unavailable'
 foreach($enabled in @('false','invalid')){
  [IO.File]::WriteAllText($hostIni,"[DlssNr]`nEnabled=$enabled`nNrBackend=auto`nignored invalid line`n")
  $delegated=Prepare-Mochi110Assets $Package $case $Out 'mochizuki' '' '' '' -RuntimeGame $case -StageRoot $case
  Assert (-not $delegated.mochizuki) 'Non-Mochi enabled semantics changed'
 }
 [IO.File]::WriteAllText($hostIni,"[DlssNr]`nEnabled=true`nNrBackend=daniel`nignored invalid line`n")
 $delegated=Prepare-Mochi110Assets $Package $case $Out 'daniel' '' '' '' -RuntimeGame $case -StageRoot $case
 Assert ($script:legacyCalls -eq 3 -and $delegated.delegated -eq 'daniel') 'Other engine no longer delegates unchanged'
 $reused=$null
 if($PreparedStage){
  $unchanged=H024-Hash (Join-Path $PreparedStage 'dlssnr-amd.ini')
  $reused=Prepare-Mochi110Assets $Package $PreparedStage (Split-Path -Parent $PreparedStage) 'mochizuki' (Join-Path $PreparedStage 'dlssnr-amd') '' '' -RuntimeGame $PreparedStage -StageRoot $PreparedStage
  Assert ($reused.mochizuki -and $reused.files.Count -eq 11 -and $reused.mochi110.missing_selected.Count -eq 0) 'Production preparation did not use shared readiness with the11 actual verified files'
  Assert ((H024-Hash (Join-Path $PreparedStage 'dlssnr-amd.ini')) -eq $unchanged) 'Receipt refactor changed saved preferences'
 }
 H024-WriteJson (Join-Path $Out 'results.json') @{passed=$true;selection_cases=$cases.name;automatic_route_cases=$autoCases.Count;readiness_projection=$true;actual_reused_receipt=$reused;model_generation_executed=$false;gpu_executed=$false;scope='Actual PowerShell selection/readiness and unchanged legacy admission reader; optional reuse of11 actual hashed models; no model tools, no large file copies.'}
 Write-Output 'Mochi 1.1 selected layers, shared readiness and unchanged other-engine delegation passed'
 return
}
$full=if($PreparedStage){[IO.Path]::GetFullPath($PreparedStage)}else{New-Stage 'full' 'CC_SILVER_AARDWOLD_OPTIMIZED' 'compatibility'}
$modelsInput=if($PreparedStage){Join-Path $full 'dlssnr-amd'}else{''}
$before=H024-Hash (Join-Path $full 'dlssnr-amd.ini')
$ready=Prepare-Mochi110Assets $Package $full (Split-Path -Parent $full) 'mochizuki' $modelsInput '' '' -RuntimeGame $full -StageRoot $full
Assert $ready.mochizuki 'Full bundled source preparation failed'
$expected=@{
 'dlssnr-amd/CC_SILVER_AARDWOLD.bin'='2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd'
 'dlssnr-amd/CC_SMALL_FP8.bin'='7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33'
 'dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED.bin'='6503c904f37f3081186078df68ccca766b5dc73fbab47771414af7f4ce6fba6e'
 'dlssnr-amd/CC_SMALL_FP8_OPTIMIZED.bin'='af5190597f1b5765d19b5d5881e23d3727ba0e0e2a0217d84778d90b932ac4f4'
 'dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED_INT4.bin'='af75dec162690b4b173317e56a28e35771c1c7247a06722dfbc0f39df424273f'
 'dlssnr-amd/CC_SMALL_FP8_OPTIMIZED_INT4.bin'='6b682c293adf820530b01def10b17fecc744698e6105f7b0dce8483308fd4bdc'
 'dlssnr-amd/CC_SMALL_FP8_OPTIMIZED_INT4_SINK.bin'='2467c90cf3ba494783ca567ad3ed4916c6f669ebd8062105f402dfee42ee3dd2'
 'dlssnr-amd/legacy104/dlssnr-small-experimental.bin'='8bf68796d0994b543e539ce239b2914459c0d4a53fb48dbc1bfc392b08050755'
 'dlssnr-amd/legacy104/dlssnr-int4.bin'='22a0e2d3db1c2101a67e0d9aad066e0916afbc32cba47820f5ad24d46602319c'
}
foreach($path in $expected.Keys){Assert ((H024-Hash (Join-Path $full $path)) -eq $expected[$path]) ('Actual generated model differs: '+$path)}
Assert ((H024-Hash (Join-Path $full 'dlssnr-amd.ini')) -eq $before) 'Saved preferences/comments changed'
Assert ($ready.files.Count -eq 11) 'Receipt omitted verified official or legacy model files'
Assert ($ready.mochi110.missing_selected.Count -eq 0) 'Selected quality must be satisfied'
$again=Prepare-Mochi110Assets $Package $full (Split-Path -Parent $full) 'mochizuki' $modelsInput '' '' -RuntimeGame $full -StageRoot $full
Assert (($again.files|ConvertTo-Json -Depth 10) -eq ($ready.files|ConvertTo-Json -Depth 10)) 'Preparation is not deterministic/idempotent'

# Only real Small weights are supplied. No Silver model or automatic source is available in this package copy.
$smallPackage=Join-Path $Out 'small-package';[IO.Directory]::CreateDirectory($smallPackage)|Out-Null
if(-not $PreparedStage){
 foreach($relative in @('mochi110/model-tools','mochi110/CC_SMALL_FP8_OPTIMIZED','mochi110/dlssnr-amd/CC_SMALL_FP8_OPTIMIZED-ultra','compat-model-tools','compat-assets/dlssnr-amd/experimental','normal/dlssnr-amd/int4')){
  $target=Join-Path $smallPackage $relative;[IO.Directory]::CreateDirectory((Split-Path -Parent $target))|Out-Null
  Copy-Item -LiteralPath (Join-Path $Package $relative) -Destination $target -Recurse
 }
}
$smallModels=Join-Path $Out 'small-models';[IO.Directory]::CreateDirectory($smallModels)|Out-Null
Copy-Item -LiteralPath (Join-Path $full 'dlssnr-amd/CC_SMALL_FP8.bin') -Destination $smallModels
if($PreparedStage){
 foreach($name in @('CC_SMALL_FP8_OPTIMIZED.bin','CC_SMALL_FP8_OPTIMIZED_INT4.bin','CC_SMALL_FP8_OPTIMIZED_INT4_SINK.bin')){
  Copy-Item -LiteralPath (Join-Path $full ('dlssnr-amd/'+$name)) -Destination $smallModels
 }
 [IO.Directory]::CreateDirectory((Join-Path $smallModels 'legacy104'))|Out-Null
 Copy-Item -LiteralPath (Join-Path $full 'dlssnr-amd/legacy104/dlssnr-small-experimental.bin') -Destination (Join-Path $smallModels 'legacy104')
}
$small=New-Stage 'small' 'CC_SMALL_FP8'
$smallReady=Prepare-Mochi110Assets $smallPackage $small $Out 'mochizuki' $smallModels '' '' -RuntimeGame $small -StageRoot $small
Assert $smallReady.mochizuki 'Native Small-only install incorrectly requires Silver'
Assert (-not(Test-Path -LiteralPath (Join-Path $small 'dlssnr-amd/CC_SILVER_AARDWOLD.bin'))) 'Small-only fixture unexpectedly obtained Silver'
Assert ($smallReady.mochi110.available.CC_SMALL_FP8) 'Small availability missing'
Assert (-not $smallReady.mochi110.available.CC_SILVER_AARDWOLD) 'Unavailable Silver reported ready'
# Existing valid native Small assets also work in automatic/reuse mode, even when
# the full package contains an extractor and a bundled Silver source.
$autoSmall=Prepare-Mochi110Assets $Package $small $Out 'mochizuki' '' '' '' -RuntimeGame $small -StageRoot $small
Assert ($autoSmall.mochizuki -and -not $autoSmall.mochi110.available.CC_SILVER_AARDWOLD) 'Automatic reuse of selected native Small forced unrelated Silver extraction'
Assert ((Get-Mochi110Requirements (Join-Path $small 'OptiScaler.ini') (Join-Path $small 'dlssnr-amd.ini')) -eq 'dlssnr-amd/CC_SMALL_FP8.bin') 'Component requirements must use the actual selected full relative path'
foreach($suffix in @('','_INT4','_INT4_SINK')){Assert ((H024-Hash (Join-Path $small ('dlssnr-amd/CC_SMALL_FP8_OPTIMIZED'+$suffix+'.bin'))) -eq $expected[('dlssnr-amd/CC_SMALL_FP8_OPTIMIZED'+$suffix+'.bin')]) 'Small optimized variant was not prepared'}
$missing=New-Stage 'missing' 'CC_SILVER_AARDWOLD_OPTIMIZED'
$missingBefore=H024-Hash (Join-Path $missing 'dlssnr-amd.ini');$failed=$false
try{Prepare-Mochi110Assets $smallPackage $missing $Out 'mochizuki' $smallModels '' '' -RuntimeGame $missing -StageRoot $missing|Out-Null}catch{$failed=$_.Exception.Message -match 'CC_SILVER_AARDWOLD_OPTIMIZED'}
Assert $failed 'Missing selected model must fail with its name, never silently choose Small'
Assert ((H024-Hash (Join-Path $missing 'dlssnr-amd.ini')) -eq $missingBefore) 'Missing model changed saved selection'
$other=New-Stage 'other' 'CC_SMALL_FP8'
[IO.File]::WriteAllText((Join-Path $other 'OptiScaler.ini'),"[DlssNr]`nEnabled=true`nNrBackend=daniel`n")
$otherReady=Prepare-Mochi110Assets $Package $other $Out 'daniel' '' '' '' -RuntimeGame $other -StageRoot $other
Assert ($script:legacyCalls -eq 1 -and $otherReady.delegated -eq 'daniel') 'Non-Mochi behavior must delegate unchanged'
Assert (-not(Test-Path -LiteralPath (Join-Path $other 'dlssnr-amd'))) 'Non-Mochi install unexpectedly prepared models'
H024-WriteJson (Join-Path $Out 'results.json') @{passed=$true;actual_model_source=(Join-Path $Package 'Ekler/NeuralHub-NR/nvngx_dlssnr.dll');source_sha256='2bc19bc09a7b89dd44f73e2ac0108fcc586e2154bdd0830f242f4f040e28789f';full=$ready;small=$smallReady;model_generation_executed=(-not [bool]$PreparedStage);prepared_stage=$PreparedStage;windows_executed=([Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT);gpu_executed=$false;scope=$(if($PreparedStage){'Reuse-only local model preparation: all11 previously generated actual weight hashes, Small independence, no fallback, unchanged INI, idempotence and non-Mochi delegation. External tool execution prohibited.'}else{'Actual pinned official extraction, XOR delta and INT4 tools; all output weight hashes; selected Small independence, no silent model fallback, unchanged preferences, idempotence and non-Mochi delegation.'})}
Write-Output 'Mochi 1.1 actual model preparation and selection contract passed'
