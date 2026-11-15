param([string]$Source=(Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))))
$ErrorActionPreference='Stop'
. (Join-Path $Source 'packaging/h024/overlay/installer/modern.ps1')
. (Join-Path $Source 'packaging/h024/overlay/installer/h024/transaction.ps1')
$temporary=Join-Path ([IO.Path]::GetTempPath()) ('anr-settings155-'+[guid]::NewGuid().ToString('N'))
try{
 [IO.Directory]::CreateDirectory($temporary)|Out-Null
 $ini=Join-Path $temporary 'OptiScaler.ini'
 [IO.File]::WriteAllText($ini,"[DlssNr]`nNrBackend=mochizuki`n[FrameGen]`nEnabled=true`nFGOutput=XeFG`nFGInput=Upscaler`n")
 H024-Profile $ini mochizuki tr mfg $false
 H024-IniSet $ini FrameGen FGOutput dlssg
 H024-IniSet $ini FrameGen FGNvngxReplacement custom
 H024-IniSet $ini User155 Keep unchanged
 $before=H024-Hash $ini
 H024-Profile $ini mochizuki tr auto $true
 if((H024-Hash $ini) -cne $before){throw 'Automatic profile changed saved ANR/user settings'}
 $path='OptiScaler/custom/Apex Neural Rendering FG/dlssg/nr_fg.ini'
 if(-not(H155-PreserveRuntimeConfig $path) -or (H155-PreserveRuntimeConfig 'OptiScaler/streamline/sl.common.dll')){throw 'Wrong mutable-config selection'}
 foreach($protected in @($path,('OptiScaler64/'+$path),$path.ToLowerInvariant())){
  $code='';try{L11-AssertUpdatePath $temporary $protected|Out-Null}catch{$code=$_.Exception.Data['H024Code']}
  if($code -cne 'L11.SettingsProtected'){throw 'Component update can overwrite ANR user config'}
 }
 $stage=Join-Path $temporary 'stage';$package=Join-Path $temporary 'package'
 $config=H024-Path $stage $path
 [IO.Directory]::CreateDirectory((Split-Path -Parent $config))|Out-Null
 [IO.File]::WriteAllText($config,"[User155]`nKeep=custom`n")
 $file=@{path=$path;source='bundled/'+$path;scope='runtime';selector='';sha256=('0'*64);bytes=1;architecture='data';exports_sha256=''}
 H024-WriteJson (Join-Path $package 'installer/components.json') @{schema=1;product='Lemmylevni';series='1.1';components=@(@{id='anr';name='ANR';version='V.B15';abi='ANR1';requires=@{};files=@($file);supported=$true})}
 L11-RecordComponents $package $stage (New-H024Layout 64) @{files=@()}
 $registry=H024-Read (Join-Path $stage 'OptiScaler/components.json')
 $actual=$registry.components[0].files[0]
 if($actual.sha256 -cne (H024-Hash $config) -or $actual.bytes -ne (Get-Item -LiteralPath $config).Length){throw 'Receipt does not identify the preserved ANR config'}
 'PASS saved DLSSG selection, user settings, exact ANR mutable scope and actual config receipt'
}finally{if(Test-Path -LiteralPath $temporary){Remove-Item -LiteralPath $temporary -Recurse -Force}}
