param([Parameter(Mandatory=$true)][string]$Package,[Parameter(Mandatory=$true)][string]$Output)
$ErrorActionPreference='Stop'
. (Join-Path $Package 'installer/modern.ps1')
. (Join-Path $PSScriptRoot '../h024/overlay/installer/h024/transaction.ps1')
[IO.Directory]::CreateDirectory($Output)|Out-Null
$ini=Join-Path $Output 'legacy-profile.ini'
foreach($engine in @('daniel09','mochizuki')){
 [IO.File]::WriteAllText($ini,"[DlssNr]`nNrBackend=daniel09`nDaniel09FGRoute=present`nDaniel09PresentExperimental=false`nDaniel09SyntheticGuides=false`nMochizukiRenoPasses=4`nNeuralHub09Model=CC`n[XeFG]`nInterpolationCount=5`n")
 H024-Profile $ini $engine tr
 foreach($pair in @(@('DlssNr','Daniel09FGRoute','present'),@('DlssNr','Daniel09PresentExperimental','true'),@('DlssNr','Daniel09SyntheticGuides','true'),@('FrameGen','FGInput','Upscaler'),@('FrameGen','FGOutput','XeFG'),@('FrameGen','External','false'),@('FrameGen','FGNvngxReplacement','None'),@('Plugins','LoadAsiPlugins','true'),@('XeFG','XeFGFlipQueue','off'),@('XeFG','InterpolationCount','5'),@('DlssNr','MochizukiRenoPasses','4'),@('DlssNr','NeuralHub09Model','CC'))){
  $actual=H024-IniValue $ini $pair[0] $pair[1] ''
  if($actual -cne $pair[2]){throw "FAIL $engine $($pair[0]).$($pair[1]): expected $($pair[2]), actual $actual"}
 }
 "PASS explicit legacy XeFG profile survives installation and motor switch: $engine"
}
[IO.File]::WriteAllText($ini,"[DlssNr]`nNrBackend=daniel09`nDaniel09FGRoute=off`nDaniel09PresentExperimental=true`nDaniel09SyntheticGuides=true`n")
H024-Profile $ini daniel09 tr
foreach($pair in @(@('DlssNr','Daniel09FGRoute','off'),@('DlssNr','PresentWithoutUpscaler','true'),@('FrameGen','FGInput','NoFG'),@('FrameGen','FGOutput','NoFG'),@('FrameGen','Enabled','false'))){
 if((H024-IniValue $ini $pair[0] $pair[1] '') -cne $pair[2]){throw "FAIL NR-only reinstall $($pair[0]).$($pair[1])"}
}
'PASS explicit legacy NR-only profile survives reinstall without enabling FG'
[IO.File]::WriteAllText($ini,"[DlssNr]`nNrBackend=daniel09`nDaniel09FGRoute=native_ffx`n[FrameGen]`nFGOutput=DLSSG`n")
H024-Profile $ini daniel09 tr
if((H024-IniValue $ini DlssNr Daniel09FGRoute '') -ne 'dlssg' -or (H024-IniValue $ini FrameGen FGOutput '') -ne 'XeFG'){throw 'FAIL legacy native MFG route was not migrated'}
'PASS prior native FG route still migrates to requested Streamline/XeFG output'
