param([string]$Source,[string]$Package,[ValidateSet('pass','fail')][string]$Expected)
$ErrorActionPreference='Stop'
. (Join-Path $Source 'packaging/h024/overlay/installer/h024/transaction.ps1')
$accepted=$false;$failure=''
try{Assert-H024Transport $Package (New-H024Layout 32 dx9);$accepted=$true}
catch{$failure=[string]$_.Exception.Message}
if($accepted -ne ($Expected -eq 'pass')){throw ("Unexpected helper decision: expected="+$Expected+" accepted="+$accepted+" reason="+$failure)}
Write-Output ('PASS helper decision '+$Expected+' '+$failure)
