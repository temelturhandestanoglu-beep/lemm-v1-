param([Parameter(Mandatory=$true)][string]$Patch)
$ErrorActionPreference='Stop'
. (Join-Path $Patch 'installer/h024/transaction.ps1')
H024-VerifyPackage $Patch|Out-Null
Write-Host 'Patch critical inventory contains its actual payload.'
