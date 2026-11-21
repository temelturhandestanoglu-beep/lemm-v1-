param([string]$Scripts,[string]$CaseRoot)
$ErrorActionPreference='Stop'
$overlay=Join-Path $PSScriptRoot '../../h024/overlay/installer'
. (Join-Path $overlay 'modern.ps1')
. (Join-Path $overlay 'common.ps1')
. (Join-Path $overlay 'h024/transaction.ps1')
. (Join-Path $PSScriptRoot '../../v156/metadata.ps1')
. (Join-Path $Scripts 'components.ps1')
. (Join-Path $Scripts 'assets.ps1')

$case=H024-Read (Join-Path $CaseRoot 'case.json')
$spec=$case.spec
$fixturePins=@{}
foreach($entry in $case.pins.PSObject.Properties){$fixturePins[$entry.Name]=$entry.Value}
# Only digests explicitly bound for this temporary case can stand in for
# closed model/tool pins. Real paths, file sizes and copy identities are used.
function H024-Hash([string]$Path){
 $path=H024-Plain $Path
 $hash=(Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
 if((Test-PathInside $path $CaseRoot) -and $fixturePins.ContainsKey($hash)){return $fixturePins[$hash]}
 return $hash
}
function TestSnapshot($Directory,[string]$Filter){
 $items=@(Get-ChildItem -LiteralPath $Directory -File -Recurse -Filter $Filter|Sort-Object FullName|ForEach-Object {
  $_.FullName+' '+(Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash
 })
 return ($items -join "`n")
}
$game=Join-Path $CaseRoot game
$stage=Join-Path $CaseRoot stage
$layout=@{runtimeRoot=$case.runtime;architecture=$(if($case.runtime){'x86'}else{'x64'})}
$runtime=H024-RuntimeRoot $stage $layout
$live=H024-RuntimeRoot $game $layout
$shipped=$false
if($spec.network -eq 'shipped'){
 $network=Join-Path $runtime 'dlssnr-amd.ini'
 $networkHash=(Get-FileHash -LiteralPath $network).Hash
 H024-OptimizedDefault $runtime
 $opti=Join-Path $runtime 'OptiScaler.ini'
 H024-Profile $opti mochizuki tr nr $false
 $shipped=(H024-IniValue $opti DlssNr Enabled '') -eq 'true' -and
          (H024-IniValue $opti DlssNr MochizukiOriginalModel '') -eq 'false' -and
          (H024-IniValue $opti DlssNr MochizukiInt4 '') -eq 'false' -and
          (H024-IniValue $opti DlssNr MochizukiAco '') -eq 'true' -and
          (Get-FileHash -LiteralPath $network).Hash -ceq $networkHash
}
if($spec.mode -eq 'refresh'){
 $receipt=@{schema=1;release='H024';model_files=@();runtime_files=@();available=@{mochizuki=(-not $spec.ready)};int4=@{}}
 H024-WriteJson (Join-Path $live 'OptiScaler/h024-assets.json') $receipt
 $registry=@{schema=1;product='Lemmylevni';source_revision=('b'*40);components=@(@{id='models';files=@($case.model_rows)})}
 H024-WriteJson (L11-RegistryPath $stage $layout) $registry
}
$iniBefore=TestSnapshot $CaseRoot '*.ini'
$gameBefore=TestSnapshot $game '*'
$result=@{ready=$false;error_code=$null;error='';shipped_profile=$shipped;staged_models=@()}
try{
 if($spec.mode -eq 'prepare'){
  $source=Join-Path $CaseRoot 'source.dll'
  if(-not (Test-Path -LiteralPath $source) -or ($spec.PSObject.Properties['extract'] -and $spec.extract -eq 'bound')){$source=''}
  $ready=Prepare-H024Assets (Join-Path $CaseRoot package) $runtime $game mochizuki (Join-Path $CaseRoot models) $source '' -RuntimeGame $live -StageRoot $stage
  $result.ready=$ready.mochizuki
  $result.staged_models=@($ready.files|ForEach-Object {[IO.Path]::GetFileName($_.path)})
 }else{
  L11-RefreshAssets $game $stage $layout (H024-Read (L11-RegistryPath $stage $layout)) $case.roots
  $updated=H024-Read (Join-Path $runtime 'OptiScaler/h024-assets.json')
  $result.ready=$updated.available.mochizuki
 }
}catch{
 $result.error=$_.Exception.Message
 $result.error_code=if($_.Exception.Data.Contains('H024Code')){$_.Exception.Data['H024Code']}else{'UNEXPECTED'}
}
$result.ini_unchanged=$iniBefore -ceq (TestSnapshot $CaseRoot '*.ini')
$result.game_unchanged=$gameBefore -ceq (TestSnapshot $game '*')
H024-WriteJson (Join-Path $CaseRoot 'actual.json') $result
