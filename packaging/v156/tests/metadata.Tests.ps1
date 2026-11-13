param([Parameter(Mandatory=$true)][string]$Baseline)
$ErrorActionPreference='Stop'
. (Join-Path $Baseline 'installer/h024/transaction.ps1')
. (Join-Path $PSScriptRoot '../metadata.ps1')
$stage=Join-Path ([IO.Path]::GetTempPath()) ('l156-meta-'+[guid]::NewGuid().ToString('N'))
try{
 $layout=New-H024Layout 64
 $relative='dlssnr-amd/shaders/runtime/st_detail.spv'
 $file=H024-Path $stage $relative;[IO.Directory]::CreateDirectory((Split-Path -Parent $file))|Out-Null
 [IO.File]::WriteAllBytes($file,[byte[]]@(3,2,35,7))
 $registry=[pscustomobject]@{schema=1;product='Lemmylevni';source_revision=('a'*40);components=@()}
 H024-WriteJson (L11-RegistryPath $stage $layout) $registry
 $receipt=Join-Path $stage 'OptiScaler/h024-assets.json'
 H024-WriteJson $receipt @{runtime_files=@(@{path=$relative;sha256=(H024-Hash $file);bytes=4})}
 H156-DescribeAssets $stage $layout
 $result=H024-Read $receipt
 if($result.product_version -cne '1.5.6' -or $result.runtime_files[0].architecture -cne 'data' -or $result.runtime_files[0].exports_sha256 -cne ''){throw 'Inherited noncomponent runtime metadata was lost.'}
 [IO.File]::AppendAllText($file,'tamper');$rejected=$false
 try{H156-DescribeAssets $stage $layout}catch{$rejected=$true}
 if(-not $rejected){throw 'Tampered staged runtime metadata was accepted.'}
 Write-Host 'Full-package noncomponent runtime metadata is verified and preserved.'
}finally{if(Test-Path -LiteralPath $stage){Remove-Item -LiteralPath $stage -Recurse -Force}}
