param([string]$Source,[string]$Output)
$ErrorActionPreference='Stop'
. (Join-Path $Source 'packaging/h024/overlay/installer/modern.ps1')
. (Join-Path $Source 'packaging/h024/overlay/installer/h024/transaction.ps1')
[IO.Directory]::CreateDirectory($Output)|Out-Null
function Assert($Value,$Message){if(-not $Value){throw $Message}}
$a=@([pscustomobject]@{path='OptiScaler/a.bin';sha256=('a'*64);bytes=17;architecture='data';exports_sha256=''},[pscustomobject]@{path='OptiScaler/b.bin';sha256=('b'*64);bytes=31;architecture='data';exports_sha256=''})
$identity=L11-Identity $a
Assert ($identity -match '^[a-f0-9]{64}$') 'Identity must be a full SHA256.'
Assert ((L11-Identity @($a[1],$a[0])) -ceq $identity) 'Identity must not depend on record order.'
$a[1].sha256='c'*64
Assert ((L11-Identity $a) -cne $identity) 'Different actual bytes must produce a different component identity.'
foreach($path in @('../evil.dll','C:/evil.dll','OptiScaler.ini','RTXMFG-Universal.json','OptiScaler/components.json')){
 $rejected=$false;try{L11-AssertUpdatePath $Output $path}catch{$rejected=$true};Assert $rejected ('Unsafe or user setting path accepted: '+$path)
}
Assert ((L11-AssertUpdatePath $Output 'OptiScaler/libxess_fg.dll') -eq (Join-Path $Output 'OptiScaler/libxess_fg.dll')) 'A component-owned runtime file should be addressable.'
'PASS identity, path and user-setting protection contracts'
