param([Parameter(Mandatory=$true)][string]$Patch)
$ErrorActionPreference='Stop'
. (Join-Path $Patch 'installer/h024/transaction.ps1')
. (Join-Path $PSScriptRoot '../patch.ps1')
if(-not(Get-Command H155P-DescribeAssets -ErrorAction SilentlyContinue)){throw 'Patch assets lose version and PE identity metadata.'}
$stage=Join-Path ([IO.Path]::GetTempPath()) ('patch-assets-'+[guid]::NewGuid().ToString('N'))
try{
 foreach($bits in @(64,32)){
  $layout=New-H024Layout $bits $(if($bits -eq 32){'dx9'}else{'none'})
  $relative=H024-HostName $layout;$path=L11-GameRelative $layout runtime $relative
  $file=[pscustomobject]@{path=$path;sha256=('a'*64);bytes=1234;architecture='x64';exports_sha256=('b'*64)}
  $registry=[pscustomobject]@{source_revision=('c'*40);components=@([pscustomobject]@{id='core';files=@($file)})}
  $receiptPath=Join-Path (H024-RuntimeRoot $stage $layout) 'OptiScaler/h024-assets.json'
  H024-WriteJson $receiptPath @{product_version='1.1';runtime_files=@(@{path=$relative;sha256=('a'*64);bytes=1234})}
  H155P-DescribeAssets $stage $layout $registry
  $receipt=H024-Read $receiptPath
  if($receipt.product_version -cne '1.5.5-duzeltme1' -or $receipt.source_revision -cne ('c'*40) -or $receipt.runtime_files[0].architecture -cne 'x64' -or $receipt.runtime_files[0].exports_sha256 -cne ('b'*64)){throw 'Patch receipt lost the actual version, source or PE identity.'}
 }
 Write-Host 'Patch assets retain exact version/source and PE identities for both layouts.'
}finally{if(Test-Path -LiteralPath $stage){Remove-Item -LiteralPath $stage -Recurse -Force}}
