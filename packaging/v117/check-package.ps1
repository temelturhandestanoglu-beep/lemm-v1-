param([Parameter(Mandatory)][string]$Package)
# Runs the shipped installer's own package checks against an unpacked package (no game, no install).
$ErrorActionPreference='Stop'
. (Join-Path $Package 'installer/h024/transaction.ps1')
$results=[ordered]@{}
$critical=H024-VerifyPackage $Package
$results['H024-VerifyPackage']="ok critical=$critical"
Assert-H024HelperIdentity $Package
$results['Assert-H024HelperIdentity']='ok'
foreach($api in @('dxgi.dll','d3d9.dll','opengl32.dll')){
 Assert-H024Transport $Package ([pscustomobject]@{architecture='x86';proxy=$api})
}
$results['Assert-H024Transport x86']='ok'
# Every catalog file row against the package bytes (sha256, bytes, architecture, export table).
$catalog=H024-Read (Join-Path $Package 'installer/components.json')
$n=0
foreach($component in @($catalog.components)){
 foreach($file in @($component.files)){
  $record=[pscustomobject][ordered]@{path=$file.source;sha256=$file.sha256;bytes=$file.bytes;architecture=$file.architecture;exports_sha256=$file.exports_sha256}
  L11-CheckFile $Package $record;$n++
 }
}
$results['components.json rows']="ok $n"
$map=@(H024-RuntimeMap $Package)
$results['H024-RuntimeMap']="ok $($map.Count)"
$results['product_version (transaction.ps1)']=([regex]::Match((Get-Content -Raw (Join-Path $Package 'installer/h024/transaction.ps1')),"product_version='([0-9.]+)'")).Groups[1].Value
$results['ui.b8b619770630b731']=(L11-T 'ui.b8b619770630b731')
$results|ConvertTo-Json

if($results['product_version (transaction.ps1)'] -cne '1.1.9.1'){
 throw 'Kurucunun ürün sürümü 1.1.9.1 olmalı.'
}
. (Join-Path $Package 'installer/modern.ps1')
. (Join-Path $Package 'installer/common.ps1')
$probe=[IO.Path]::GetTempFileName()
try{
 Set-Content -LiteralPath $probe -Value "[DxgiX86]`nSharedFence=true"
 H113-ProfileDefaults $probe
 if((H024-IniValue $probe DxgiX86 SharedFence '') -cne 'true'){
  throw 'Mevcut SharedFence değeri değişti.'
 }
 Set-Content -LiteralPath $probe -Value '[DxgiX86]'
 H113-ProfileDefaults $probe
 if((H024-IniValue $probe DxgiX86 SharedFence '') -cne 'false'){
  throw 'Varsayılan SharedFence değeri eksik.'
 }
 'SharedFence INI doğrulaması geçti.'
}finally{
 Remove-Item -LiteralPath $probe
}
