param([string]$Source,[string]$Output)
$ErrorActionPreference='Stop'
. (Join-Path $Source 'packaging/h024/overlay/installer/modern.ps1')
. (Join-Path $Source 'packaging/h024/overlay/installer/h024/transaction.ps1')
$policy=H024-Read (Join-Path $Source 'packaging/h024/overlay/installer/retired-config.json')
[IO.Directory]::CreateDirectory($Output)|Out-Null
$path=Join-Path $Output 'Özel [çığ].ini'
$text="; Kullanıcının çığ, İŞĞÜÖÇ ve noktalama [özel] notu`r`n"
foreach($section in $policy.sections.PSObject.Properties){
 $text+='['+$section.Name+"]`r`n"
 foreach($key in $section.Value){$text+=$key+"=7`r`n"}
 if($section.Name -eq 'DlssNr'){$text+="DanielEnabled=true`r`nNeuralHub09Model=HT`r`nAmdModelScale=0.75`r`nAmdGraphicsWait=2`r`nAmdStallStandDownMs=2500`r`nMochizukiInt4=true`r`nMochizukiRenoPasses=3`r`nRenoComposition=true`r`nNrPersonStrength=0.8`r`n"}
}
foreach($section in $policy.removed_sections){$text+='['+$section+"]`r`nEnabled=true`r`nQuality=2`r`n"}
$text+="[User]`r`nUnknownPreference=çığ`r`n"
[IO.File]::WriteAllText($path,$text,(New-Object Text.UTF8Encoding($true)))
H024-IniRemoveRetiredKeys $path
$ini=Modern-Ini $path
foreach($section in $policy.sections.PSObject.Properties){foreach($key in $section.Value){if($ini.Contains($section.Name) -and $ini[$section.Name].Contains($key)){throw ('Retired INI key survived: '+$section.Name+'/'+$key)}}}
foreach($section in $policy.removed_sections){if($ini.Contains($section)){throw ('Retired INI section survived: '+$section)}}
foreach($pair in @(@('AmdModelScale','0.75'),@('AmdGraphicsWait','2'),@('AmdStallStandDownMs','2500'),@('MochizukiInt4','true'),@('MochizukiRenoPasses','3'),@('RenoComposition','true'),@('NrPersonStrength','0.8'))){if((H024-IniValue $path DlssNr $pair[0] '') -cne $pair[1]){throw ('Shared setting changed: '+$pair[0])}}
if(-not [IO.File]::ReadAllText($path).Contains('; Kullanıcının çığ, İŞĞÜÖÇ ve noktalama [özel] notu') -or (H024-IniValue $path User UnknownPreference '') -cne 'çığ'){throw 'User Unicode bytes or unrelated settings changed.'}
'PASS all retired exact keys/sections removed; shared model, wait, Reno, person, INT4 and Unicode preserved'
