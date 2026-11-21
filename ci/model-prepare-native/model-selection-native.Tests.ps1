param([string]$Package,[string]$CaseRoot)
$ErrorActionPreference='Stop'
# Harness-only console transport choice. Production files retain their exact bytes.
[Console]::OutputEncoding=New-Object Text.UTF8Encoding $false
$OutputEncoding=[Console]::OutputEncoding
if([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT -or
   $PSVersionTable.PSVersion.Major -ne 5 -or $PSVersionTable.PSVersion.Minor -ne 1 -or
   $PSVersionTable.PSEdition -ne 'Desktop' -or
   [Threading.Thread]::CurrentThread.GetApartmentState().ToString() -ne 'STA'){
 throw 'Native Windows PowerShell 5.1 Desktop STA is required.'
}
if($env:LOCALAPPDATA){throw 'Fixture process must not consult user LOCALAPPDATA.'}
$hashCommand=Get-Command Get-FileHash -ErrorAction Stop
$hashModulePath=$hashCommand.Module.Path
if(-not $hashModulePath.StartsWith((Join-Path $PSHOME 'Modules')+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)){
 throw 'Get-FileHash must resolve from the Windows PowerShell system modules.'
}
$installer=Join-Path $Package 'installer'
. (Join-Path $installer 'modern.ps1')
. (Join-Path $installer 'common.ps1')
. (Join-Path $installer 'h024/transaction.ps1')
. (Join-Path $installer 'h024/assets.ps1')

$case=H024-Read (Join-Path $CaseRoot 'case.json')
$spec=$case.spec
$fixturePins=@{}
$allowedModelPins=@('7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33',
 '2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd',
 '22a0e2d3db1c2101a67e0d9aad066e0916afbc32cba47820f5ad24d46602319c')
foreach($entry in $case.pins.PSObject.Properties){
 if($entry.Name -cnotmatch '^[a-f0-9]{64}$' -or $entry.Value -cnotin $allowedModelPins){throw 'Undeclared fixture model hash binding.'}
 $fixturePins[$entry.Name]=$entry.Value
}
$toolRoles=@{
 extractor=@{name='dlssnr_extract_model.exe';pin='a710f1e405ccb9de8331cb4ec0e8f037dff316d707b5102fc1667dd02c4cba79'}
 converter=@{name='dlssnr-int4-weights.exe';pin='4bb465b5c4faee4063ddaae69b9006eb6c6609c6f3c2cc865668f85e9ee71580'}
}
$seenTools=@{}
foreach($binding in @($case.tool_bindings)){
 if(-not $toolRoles.ContainsKey($binding.role)){throw 'Unknown fixture tool role.'}
 $role=$toolRoles[$binding.role]
 $expected=Join-Path (Join-Path $CaseRoot 'package/compat-model-tools') $role.name
 $actual=H024-Plain $binding.path
 if(-not [StringComparer]::OrdinalIgnoreCase.Equals($expected,$actual) -or
    $binding.vendor_pin -cne $role.pin -or $binding.actual_sha256 -cnotmatch '^[a-f0-9]{64}$' -or
    $seenTools.ContainsKey($actual)){throw 'Fixture tool path, digest, role or uniqueness differs.'}
 $seenTools[$actual]=$true
}
function H024-Hash([string]$Path){
 $path=H024-Plain $Path
 $hash=(Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
 if(Test-PathInside $path $CaseRoot){
  foreach($binding in @($case.tool_bindings)){
   if([StringComparer]::OrdinalIgnoreCase.Equals($path,$binding.path) -and $hash -ceq $binding.actual_sha256){
    return $toolRoles[$binding.role].pin
   }
  }
  if($fixturePins.ContainsKey($hash)){return $fixturePins[$hash]}
 }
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
$result=@{ready=$false;error_code=$null;error='';shipped_profile=$shipped;staged_models=@();model_receipts=@()}
try{
 if($spec.mode -eq 'prepare'){
  $source=Join-Path $CaseRoot 'source.dll'
  if(-not (Test-Path -LiteralPath $source) -or ($spec.PSObject.Properties['extract'] -and $spec.extract -eq 'bound')){$source=''}
  $ready=Prepare-H024Assets (Join-Path $CaseRoot package) $runtime $game mochizuki (Join-Path $CaseRoot models) $source '' -RuntimeGame $live -StageRoot $stage
  $result.ready=$ready.mochizuki
  $result.staged_models=@($ready.files|ForEach-Object {[IO.Path]::GetFileName($_.path)})
  $result.model_receipts=@($ready.files)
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
$result.powershell_pid=$PID
$self=Get-Process -Id $PID
try{$executable=$self.MainModule.FileName}finally{$self.Dispose()}
$result.powershell=@{
 major=$PSVersionTable.PSVersion.Major;minor=$PSVersionTable.PSVersion.Minor;version=$PSVersionTable.PSVersion.ToString()
 edition=$PSVersionTable.PSEdition;clr=$PSVersionTable.CLRVersion.ToString();executable=$executable
 apartment=[Threading.Thread]::CurrentThread.GetApartmentState().ToString()
 windows=([Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT);localappdata_absent=(-not $env:LOCALAPPDATA)
 console_encoding=[Console]::OutputEncoding.WebName
 module_path=$env:PSModulePath;get_file_hash_module=$hashModulePath
}
H024-WriteJson (Join-Path $CaseRoot 'actual.json') $result
