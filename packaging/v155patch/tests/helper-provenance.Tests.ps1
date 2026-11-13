param([Parameter(Mandatory=$true)][string]$Patch,[Parameter(Mandatory=$true)][string]$Base)
$ErrorActionPreference='Stop'
. (Join-Path $Patch 'installer/h024/transaction.ps1')
. (Join-Path $Patch 'installer/h024/assets.ps1')
. (Join-Path $Patch 'installer/modern.ps1')
. (Join-Path $PSScriptRoot '../patch.ps1')
$game=Join-Path ([IO.Path]::GetTempPath()) ('patch-helper-'+[guid]::NewGuid().ToString('N'))
try{
 $layout=New-H024Layout 32 dx9
 $catalog=H024-Read (Join-Path $Base 'installer/components.json')
 $catalog.components=@($catalog.components|Where-Object {$_.id -in @('core','mochi','bridges','streamline')})
 foreach($component in $catalog.components){
  $records=@()
  foreach($file in $component.files){
   if($file.source -notin @('opennr/OptiScaler.dll','opennr/MochizukiNrRuntime.dll','opennr/x86/OptiScalerDx9Host.exe')){continue}
   $relative=L11-GameRelative $layout runtime $file.path
   Modern-Copy (Join-Path $Base $file.source) (H024-Path $game $relative)
   $records+=[pscustomobject]@{path=$relative;sha256=$file.sha256;bytes=$file.bytes;architecture=$file.architecture;exports_sha256=$file.exports_sha256}
  }
  $component.files=$records;$component|Add-Member identity_sha256 (L11-Identity $records) -Force;$component|Add-Member installed ([bool]$records.Count) -Force
 }
 $catalog|Add-Member layout $layout -Force
 $registry=L11-RegistryPath $game $layout;H024-WriteJson $registry $catalog
 $assets=Join-Path (H024-RuntimeRoot $game $layout) 'OptiScaler/h024-assets.json';H024-WriteJson $assets @{schema=1;release='H024'}
 $state=[pscustomobject]@{componentsHash=(H024-Hash $registry);assetsHash=(H024-Hash $assets)}
 $manifest=H024-Read (Join-Path $Patch 'patch.json')
 $update=H155P-Plan $Patch $game $layout $state $manifest
 $bridge=@($update.registry.components|Where-Object {$_.id -eq 'bridges'})[0]
 $hostRow=@($manifest.files|Where-Object {$_.id -eq 'host'})[0]
 if($bridge.helper_host.sha256 -cne $hostRow.sha256 -or $bridge.helper_host.source_revision -cne $manifest.source_revision -or $bridge.helper_host.build.source_revision -cne $manifest.source_revision){throw 'Updated helper provenance still claims the inherited binary/source.'}
 [IO.File]::AppendAllText($assets, ' ')
 $rejected=$false;try{H155P-Plan $Patch $game $layout $state $manifest|Out-Null}catch{$rejected=$true}
 if(-not $rejected){throw 'Changed asset receipt was accepted as the expected baseline.'}
 Write-Host 'Helper registry records the actual replacement build; changed assets are rejected.'
}finally{if(Test-Path -LiteralPath $game){Remove-Item -LiteralPath $game -Recurse -Force}}
