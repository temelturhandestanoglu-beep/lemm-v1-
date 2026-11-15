param([string]$Source,[string]$Work,[string]$Dll)
$ErrorActionPreference='Stop'
. (Join-Path $Source 'packaging/h024/overlay/installer/h024/transaction.ps1')
foreach($bits in @(64,32)){
 $game=Join-Path $Work ('game-'+$bits)
 $layout=if($bits -eq 64){New-H024Layout 64}else{New-H024Layout 32 dx9}
 $prefix='OptiScaler/custom/Apex Neural Rendering FG/dlssg/'
 $configRelative=L11-GameRelative $layout runtime ($prefix+'nr_fg.ini')
 $dllRelative=L11-GameRelative $layout runtime ($prefix+'nvngx_dlssg.dll')
 $programRelative=L11-GameRelative $layout runtime ($prefix+'programs/test/pack.nrx')
 $otherRelative=L11-GameRelative $layout runtime ($prefix+'other.ini')
 $config=H024-Path $game $configRelative;$provider=H024-Path $game $dllRelative
 $program=H024-Path $game $programRelative;$other=H024-Path $game $otherRelative
 [IO.Directory]::CreateDirectory((Split-Path -Parent $program))|Out-Null
 [IO.File]::WriteAllText($config,"[FG]`nquality=default`n")
 [IO.File]::WriteAllText($other,'unrelated immutable INI')
 [IO.File]::Copy($Dll,$provider)
 [IO.File]::WriteAllText($program,'immutable ANR program')
 $records=@()
 foreach($path in @($configRelative,$dllRelative,$programRelative,$otherRelative)){
  $file=H024-Path $game $path;$isDll=$path -ceq $dllRelative
  $records+=,[pscustomobject]@{path=$path;sha256=(H024-Hash $file);bytes=(Get-Item -LiteralPath $file).Length;architecture=$(if($isDll){'x64'}else{'data'});exports_sha256=$(if($isDll){(Get-H024Pe $file -Exports).exports_sha256}else{''})}
 }
 $registryPath=L11-RegistryPath $game $layout
 H024-WriteJson $registryPath @{schema=1;product='Lemmylevni';series='1.1';layout=$layout;components=@(@{id='anr';name='ANR';version='V.B15';supported=$true;installed=$true;files=$records;identity_sha256=(L11-Identity $records)})}
 $initialReceipt=H024-Hash $registryPath
 $state=[pscustomobject]@{componentsHash=$initialReceipt}
 function Check-Ui([bool]$Healthy,[string]$Case){
  $text=(L11-ShowComponents $game $layout $state 6>&1|Out-String)
  $bad=L11-T 'ui.a2aed66a6d0a4848';$good=L11-T 'ui.1153922398106012'
  if($Healthy -and ($text.Contains($bad) -or -not $text.Contains($good))){throw "Expected healthy $bits $Case; $text"}
  if(-not $Healthy -and -not $text.Contains($bad)){throw "Expected failed $bits $Case; $text"}
  if((H024-Hash $registryPath) -cne $initialReceipt){throw 'Integrity UI rewrote the original file identity receipt'}
 }
 Check-Ui $true initial
 [IO.File]::WriteAllText($config,"[FG]`nquality=user-choice`n; edited after install`n")
 Check-Ui $true edited-user-ini
 $strict='';try{L11-CheckFile $game $records[0]}catch{$strict=$_.Exception.Data['H024Code']}
 if($strict -cne 'L11.FileIdentity'){throw 'Strict non-UI config hash verification was weakened'}
 [IO.File]::WriteAllText($config,'')
 Check-Ui $false empty-required-ini
 [IO.File]::WriteAllText($config,"[FG]`nquality=user-choice`n")
 $registry=H024-Read $registryPath;$registry.components[0].id='core'
 H024-WriteJson $registryPath $registry;$initialReceipt=H024-Hash $registryPath;$state.componentsHash=$initialReceipt
 Check-Ui $false wrong-component-owner
 $registry.components[0].id='anr'
 H024-WriteJson $registryPath $registry;$initialReceipt=H024-Hash $registryPath;$state.componentsHash=$initialReceipt
 [IO.File]::AppendAllText($provider,'changed DLL overlay')
 Check-Ui $false changed-dll
 [IO.File]::Copy($Dll,$provider,$true)
 [IO.File]::WriteAllText($program,'changed ANR program')
 Check-Ui $false changed-program
 [IO.File]::WriteAllText($program,'immutable ANR program')
 [IO.File]::WriteAllText($other,'changed unrelated INI')
 Check-Ui $false changed-other-ini
 [IO.File]::WriteAllText($other,'unrelated immutable INI')
 [IO.File]::Delete($config)
 Check-Ui $false missing-required-ini
}
'PASS x64/x86 actual component UI: edited user INI healthy; DLL/program/other INI changes and missing required INI fail; original receipt unchanged'
