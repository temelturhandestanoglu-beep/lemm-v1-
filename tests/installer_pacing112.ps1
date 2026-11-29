param([string]$Installer,[string]$Output,[switch]$Packaged)
$ErrorActionPreference='Stop'
. (Join-Path $Installer 'h024/transaction.ps1')
. (Join-Path $Installer 'common.ps1')
. (Join-Path $Installer 'modern.ps1')
$script:cases=New-Object 'System.Collections.Generic.List[object]'
function Check($Condition,[string]$Message){if(-not $Condition){throw $Message}}
function Record([string]$Name,[scriptblock]$Body){
 try{& $Body;$script:cases.Add(@{name=$Name;passed=$true});Write-Host "PASS $Name"}
 catch{$script:cases.Add(@{name=$Name;passed=$false;error=$_.Exception.Message});Write-Host "FAIL $Name : $($_.Exception.Message)"}
}
function Put([string]$Path,[string]$Text){
 [IO.Directory]::CreateDirectory((Split-Path -Parent $Path))|Out-Null
 [IO.File]::WriteAllText($Path,$Text,(New-Object Text.UTF8Encoding($false)))
}
function New-Case([string]$Name,[int]$Bit){
 $game=Join-Path $Output $Name
 $layout=if($Bit -eq 32){New-H024Layout $Bit dx9}else{New-H024Layout $Bit}
 $runtime=H024-RuntimeRoot $game $layout
 [IO.Directory]::CreateDirectory($runtime)|Out-Null
 Put (Join-Path $runtime 'OptiScaler.ini') "[DlssNr]`nNrBackend=mochizuki`nEnabled=false`n[FrameGen]`nEnabled=false`nFGInput=Upscaler`nFGOutput=XeFG`n[XeFG]`nXeFGFlipQueue=off`n[User]`nKeep=unchanged`n"
 Put (Join-Path $runtime 'OptiScaler/plugins/RTXMFG-Universal.json') "{ `"latencyPacing`": 1, `"private`": `"sidecar`" }`r`n"
 if($Bit -eq 32){Put (Join-Path $game 'RTXMFG-Universal.json') "{ `"latencyPacing`": 1, `"private`": `"parent`" }`r`n"}
 return @{game=$game;runtime=$runtime;layout=$layout}
}
function Assert-PrivateFiles($Case,[int]$Bit){
 Check ([IO.File]::ReadAllText((Join-Path $Case.runtime 'OptiScaler/plugins/RTXMFG-Universal.json')) -ceq "{ `"latencyPacing`": 1, `"private`": `"sidecar`" }`r`n") 'Plug-in sidecar bytes changed'
 if($Bit -eq 32){Check ([IO.File]::ReadAllText((Join-Path $Case.game 'RTXMFG-Universal.json')) -ceq "{ `"latencyPacing`": 1, `"private`": `"parent`" }`r`n") 'x86 game-root settings changed instead of the helper runtime'}
}
foreach($bit in @(64,32)){
 foreach($mode in @('auto','nr','mfg','both')){
  foreach($profile in @('auto','legacy','modern')){
   $name="fresh-$bit-$mode-$profile"
   Record $name {
    $case=New-Case $name $bit;$ini=Join-Path $case.runtime 'OptiScaler.ini'
    if($bit -eq 32){H024-X86Profile $ini mochizuki tr $false $mode}else{H024-Profile $ini mochizuki tr $mode $false}
    H024-MfgProfile $case.runtime $profile
    $value=H024-Read (Join-Path $case.runtime 'RTXMFG-Universal.json')
    $expected=if($profile -eq 'modern'){2}else{0}
    Check ($value.PSObject.Properties['latencyPacing'] -and $value.latencyPacing -ceq $expected) "Expected numeric latencyPacing=$expected"
    Check ($value.followGame -eq $true -and $value.mode -ceq 'follow' -and $value.multiplier -eq 2 -and $value.optiScalerUi -ceq 'optiscaler') 'Fresh MFG defaults changed'
    $fg=if($mode -in @('mfg','both')){'true'}else{'false'}
    $nr=if($mode -eq 'mfg'){'false'}else{'true'}
    Check ((H024-IniValue $ini FrameGen Enabled '') -ceq $fg) 'Pacing profile changed frame-generation activation'
    Check ((H024-IniValue $ini DlssNr Enabled '') -ceq $nr) 'Pacing profile changed NR activation'
    Check ((H024-IniValue $ini XeFG XeFGFlipQueue '') -ceq 'off') 'Pacing profile enabled FlipQueue'
    Assert-PrivateFiles $case $bit
   }
  }
 }
 foreach($prior in @('absent','0','1','2','null','future')){
  foreach($profile in @('auto','legacy','modern')){
   $name="upgrade-$bit-$prior-$profile"
   Record $name {
    $case=New-Case $name $bit;$path=Join-Path $case.runtime 'RTXMFG-Universal.json';$ini=Join-Path $case.runtime 'OptiScaler.ini'
    $settings=[ordered]@{followGame=$false;mode='manual';multiplier=6;optiScalerUi='shared';custom=@{label='keep';list=@(3,4)}}
    if($prior -ne 'absent'){$settings.latencyPacing=switch($prior){'null'{$null};'future'{'future'};default{[int]$prior}}}
    H024-WriteJson $path $settings
    H024-MfgProfile $case.runtime $profile
    $value=H024-Read $path
    $expected=if($profile -eq 'modern'){2}elseif($profile -eq 'legacy' -or $prior -eq 'absent'){0}else{$settings.latencyPacing}
    Check ($value.PSObject.Properties['latencyPacing'] -and $value.latencyPacing -ceq $expected) 'Selected or preserved pacing value differs'
    Check ($value.followGame -eq $false -and $value.mode -ceq 'manual' -and $value.multiplier -eq 6) 'User follow/mode/multiplier changed'
    Check ($value.custom.label -ceq 'keep' -and (H024-Json $value.custom.list) -ceq '[3,4]') 'Unrelated nested JSON settings changed'
    Check ($value.optiScalerUi -ceq 'optiscaler') 'Existing OptiScaler UI ownership policy changed'
    Check ((H024-IniValue $ini FrameGen Enabled '') -ceq 'false' -and (H024-IniValue $ini XeFG XeFGFlipQueue '') -ceq 'off') 'JSON profile changed INI activation or FlipQueue'
    $hash=H024-Hash $path
    H024-MfgProfile $case.runtime auto
    Check ((H024-Hash $path) -ceq $hash) 'Preserve on reinstall changed the selected profile bytes'
    Assert-PrivateFiles $case $bit
   }
  }
 }
 foreach($invalid in @('[]','null','{"broken":')){
  $name="invalid-json-$bit-$($script:cases.Count)"
  Record $name {
   $case=New-Case $name $bit;$path=Join-Path $case.runtime 'RTXMFG-Universal.json';Put $path $invalid
   $hash=H024-Hash $path;$code=''
   try{H024-MfgProfile $case.runtime modern}catch{$code=$_.Exception.Data['H024Code']}
   Check ($code -ceq 'H024.MfgConfigInvalid') 'Invalid JSON was accepted'
   Check ((H024-Hash $path) -ceq $hash) 'Invalid JSON bytes changed'
  }
 }
 Record "invalid-profile-$bit" {
  $case=New-Case "invalid-profile-$bit" $bit;$path=Join-Path $case.runtime 'RTXMFG-Universal.json'
  Put $path '{"latencyPacing":2,"user":"keep"}';$hash=H024-Hash $path;$rejected=$false
  try{H024-MfgProfile $case.runtime wrong}catch{$rejected=$true}
  Check $rejected 'Invalid profile was accepted'
  Check ((H024-Hash $path) -ceq $hash) 'Invalid profile partially changed settings'
 }
 if($Packaged){
  Record "packaged-daniel-preserve-$bit" {
   $case=New-Case "packaged-daniel-preserve-$bit" $bit;$ini=Join-Path $case.runtime 'OptiScaler.ini'
   Put $ini "[DlssNr]`r`nNrBackend=daniel`r`nEnabled=false`r`nDanielEnabled=false`r`nDanielNrPasses=3`r`n[FrameGen]`r`nEnabled=false`r`nFGOutput=DanielMFG`r`n[XeFG]`r`nXeFGFlipQueue=off`r`n; User bytes`r`n"
   $hash=H024-Hash $ini
   if($bit -eq 32){H024-X86Profile $ini mochizuki tr $true auto}else{H024-Profile $ini mochizuki tr auto $true}
   H024-MfgProfile $case.runtime modern
   Check ((H024-Hash $ini) -ceq $hash) 'Packaged Daniel-preservation behavior changed'
   Check ((H024-Read (Join-Path $case.runtime 'RTXMFG-Universal.json')).latencyPacing -ceq 2) 'Modern profile missing alongside preserved Daniel settings'
  }
 }
}
Put (Join-Path $Output 'cases.json') (ConvertTo-Json -InputObject @($script:cases.ToArray()) -Depth 8)
if(@($script:cases|Where-Object {-not $_.passed}).Count){exit 1}
exit 0
