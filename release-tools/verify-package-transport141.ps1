param([Parameter(Mandatory=$true)][string]$Package,[Parameter(Mandatory=$true)][string]$Transaction)
$ErrorActionPreference='Stop'
. $Transaction
$results=@()
foreach($api in @('dx9','dxgi','opengl')){
 $passed=$false;$failure='';$code=''
 try{Assert-H024Transport $Package (New-H024Layout 32 $api);$passed=$true}
 catch{$failure=[string]$_.Exception.Message;$code=[string]$_.Exception.Data['H024Code']}
 $results+=@{api=$api;passed=$passed;code=$code;error=$failure}
}
ConvertTo-Json -InputObject $results -Depth 8 -Compress
if(@($results|Where-Object {-not $_.passed}).Count){exit 1}
