param([string]$Source,[string]$Output)
$ErrorActionPreference='Stop'
. (Join-Path $Source 'packaging/h024/overlay/installer/modern.ps1')
. (Join-Path $Source 'packaging/h024/overlay/installer/h024/transaction.ps1')
[IO.Directory]::CreateDirectory($Output)|Out-Null
function Assert($ok,$message){if(-not $ok){throw "FAIL: $message"}}
function New-Ini($name,$text){$p=Join-Path $Output ($name+'.ini');[IO.File]::WriteAllText($p,$text,(New-Object Text.UTF8Encoding($false)));return $p}
$seed="; kullanıcı çığ [özel]`r`n[DlssNr]`r`nNrBackend=mochizuki`r`nEnabled=true`r`nApplyAfterRR=false`r`nPresentWithoutUpscaler=true`r`nMochizukiInt4=false`r`nFastStrength=2`r`n[FrameGen]`r`nEnabled=false`r`nFGInput=Upscaler`r`nFGOutput=XeFG`r`n[XeFG]`r`nNumFramesToGenerate=5`r`n[Menu]`r`nLanguage=en`r`n[User]`r`nNotOurSetting=çığ`r`n"
$p=New-Ini 'auto' $seed
H024-Profile $p mochizuki tr auto $true
Assert ((H024-IniValue $p FrameGen Enabled '') -eq 'false') 'auto preserves explicit disabled FG'
Assert ((H024-IniValue $p FrameGen FGInput '') -eq 'Upscaler') 'auto preserves input provider'
Assert ((H024-IniValue $p Menu Language '') -eq 'tr') 'Turkish is mandatory'
Assert ((H024-IniValue $p XeFG NumFramesToGenerate '') -eq '5') 'MFG multiplier remains unchanged'
Assert ([IO.File]::ReadAllText($p).Contains('; kullanıcı çığ [özel]')) 'untouched Unicode comments remain byte-compatible'
'PASS auto profile and Turkish migration'

foreach($mode in @('nr','mfg','both')){
 $p=New-Ini $mode $seed
 H024-Profile $p mochizuki tr $mode $true
 Assert ((H024-IniValue $p DlssNr Enabled '') -eq $(if($mode -eq 'mfg'){'false'}else{'true'})) "$mode NR switch"
 Assert ((H024-IniValue $p FrameGen Enabled '') -eq $(if($mode -eq 'nr'){'false'}else{'true'})) "$mode FG switch"
 Assert ((H024-IniValue $p DlssNr PresentWithoutUpscaler '') -eq 'true') "$mode retains final-image front end"
 Assert ((H024-IniValue $p User NotOurSetting '') -eq 'çığ') "$mode user setting retained"
 Assert ((H024-IniValue $p DlssNr FastStrength '') -eq '2') "$mode Fast setting retained"
 Assert ((H024-IniValue $p XeFG NumFramesToGenerate '') -eq '5') "$mode MFG count retained"
 "PASS independent mode $mode"
}
$p=New-Ini 'old-engine' ($seed.Replace('NrBackend=mochizuki','NrBackend=daniel09').Replace('[FrameGen]',"Daniel09FGRoute=present`r`nNeuralHub09Model=HT`r`nDanielEnabled=true`r`n[FrameGen]"))
H024-Profile $p mochizuki tr auto $true
Assert ((H024-IniValue $p DlssNr NrBackend '') -eq 'mochizuki') 'old engine migrates to Mochi'
Assert ([IO.File]::ReadAllText($p) -notmatch '(?im)^\s*(Daniel|NeuralHub)') 'retired engine keys are removed from active INI'
Assert ((H024-IniValue $p Inputs ExternalNrInputs '') -eq '') 'retired external input route key is absent'
'PASS retired engine migration'

foreach($bad in @('H024ProfileVersion=2','H024ProfileVersion=banana','MochiEnabled=maybe')){
 $p=New-Ini ('invalid-'+[guid]::NewGuid().ToString('N')) ($seed.Replace('[FrameGen]',"$bad`r`n[FrameGen]"))
 $before=[Convert]::ToBase64String([IO.File]::ReadAllBytes($p));$threw=$false
 try{H024-Profile $p mochizuki tr auto $true}catch{$threw=$true}
 Assert $threw 'invalid saved profile is rejected'
 Assert ([Convert]::ToBase64String([IO.File]::ReadAllBytes($p)) -ceq $before) 'invalid profile is not partially rewritten'
}
'PASS invalid profiles have zero writes'

# Lemmylevni 1.4.8: start without upscaler is off by default on 64-bit installs, kept on for 32-bit (bridge-only NR)
foreach($mode in @('auto','nr','mfg','both')){
 $p=New-Ini ('fresh64-'+$mode) ''
 H024-Profile $p mochizuki tr $mode $false
 Assert ((H024-IniValue $p DlssNr PresentWithoutUpscaler '') -eq 'false') "fresh 64-bit $mode starts with the upscaler path"
 Assert ((H024-IniValue $p DlssNr MochiPresentWithoutUpscaler '') -eq 'false') "fresh 64-bit $mode saved choice"
 "PASS fresh 64-bit ${mode}: PresentWithoutUpscaler=false"
}
$p=New-Ini 'fresh-x86' ''
H024-X86Profile $p mochizuki tr $false auto
Assert ((H024-IniValue $p DlssNr PresentWithoutUpscaler '') -eq 'true') '32-bit keeps the bridge NR route'
'PASS fresh 32-bit: PresentWithoutUpscaler=true'
$p=New-Ini 'upgrade-keeps' ($seed.Replace('[FrameGen]',"H024ProfileVersion=1`r`nMochiEnabled=true`r`nMochiApplyAfterRR=false`r`nMochiPresentWithoutUpscaler=true`r`n[FrameGen]"))
H024-Profile $p mochizuki tr both $true
Assert ((H024-IniValue $p DlssNr PresentWithoutUpscaler '') -eq 'true') 'upgrade keeps the user choice'
'PASS upgrade keeps a saved PresentWithoutUpscaler=true'
