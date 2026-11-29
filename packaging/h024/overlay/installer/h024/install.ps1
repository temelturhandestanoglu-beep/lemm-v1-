param([string]$Target='',[string]$Action='install',[string]$Engine='mochizuki',[string]$Language='tr',[string]$Models='',[string]$ModelDll='',[Alias('ModelSource')][string]$Binding='',[switch]$WaitOnExit,[string]$X86Api='auto',[string]$Mode='auto',[string]$UpdatePath='',[string]$UpdateUri='',[string]$UpdateSha256='',[string]$Entry='auto',[string]$XeMfgProfile='auto')
$ErrorActionPreference='Stop'
$interactive=-not $Target
try{
 . (Join-Path $PSScriptRoot 'transaction.ps1');. (Join-Path $PSScriptRoot 'assets.ps1')
 if($Action -notin @('install','undo','uninstall','recover','status','update','rollback')){H024-Fail 'H024.ActionInvalid' (L11-T 'ui.611c49523f42c0cb')}
 if($Engine -ine 'mochizuki'){H024-Fail 'H024.EngineInvalid' (L11-T 'ui.446e14a2d2de3214')}
 if($Language -ine 'tr'){H024-Fail 'H024.LanguageInvalid' (L11-T 'ui.cd0fe82d7807adb6')}
 if($Mode -notin @('auto','nr','mfg','both')){H024-Fail 'H024.ModeInvalid' (L11-T 'ui.50b948b75e9bd757')}
 if($XeMfgProfile -notin @('auto','legacy','modern')){H024-Fail 'H112.XeMfgProfileInvalid' (L11-T 'xemfg.profile.invalid')}
 if($X86Api -notin @('auto','dx9','dxgi','opengl')){H024-Fail 'H024.X86ApiInvalid' (L11-T 'ui.4ec6634dda7606dc')}
 if($Entry -notin @('auto','dx9','dxgi','opengl','version','winmm','winhttp')){H024-Fail 'H024.EntryInvalid' (L11-T 'entry.invalid')}
 $Action=$Action.ToLowerInvariant();$Engine='mochizuki';$Language='tr';$X86Api=$X86Api.ToLowerInvariant();$Entry=$Entry.ToLowerInvariant();$Mode=$Mode.ToLowerInvariant();$XeMfgProfile=$XeMfgProfile.ToLowerInvariant()
 if(-not $Target){
  Add-Type -AssemblyName System.Windows.Forms
  if(-not $PSBoundParameters.ContainsKey('Action')){
   Write-Host (L11-T 'ui.b8b619770630b731')
   Write-Host (L11-T 'ui.c98585c54ab92962')
   Write-Host (L11-T 'ui.e459bc8b07c00e63')
   do{$choice=(Read-Host (L11-T 'ui.bb70966124332f1a')).Trim();if(-not $choice){$choice='1'};if($choice -notin @('1','2','3','4','5','6','7')){Write-Host (L11-T 'ui.488556431ae4ca81') -ForegroundColor Yellow}}while($choice -notin @('1','2','3','4','5','6','7'))
   $Action=switch($choice){'1'{'install'};'2'{'status'};'3'{'update'};'4'{'rollback'};'5'{'undo'};'6'{'uninstall'};'7'{'recover'}}
  }
  $dlg=New-Object Windows.Forms.OpenFileDialog;$dlg.Title=(L11-T 'ui.e0ad16cb14657eb8');$dlg.Filter=(L11-T 'ui.5a5ee031637cba48')
  try{if($dlg.ShowDialog() -ne 'OK'){H024-Fail 'H024.SelectionCancelled' (L11-T 'ui.618246acdf55a49b')};$Target=$dlg.FileName}finally{$dlg.Dispose()}
 }
 if($interactive -and $Action -eq 'update' -and -not $UpdatePath -and -not $UpdateUri){
  $dlg=New-Object Windows.Forms.OpenFileDialog;$dlg.Title=(L11-T 'ui.65d15f53bfe96ffa');$dlg.Filter=(L11-T 'ui.b9618fd3fa68c27c')
  try{if($dlg.ShowDialog() -ne 'OK'){H024-Fail 'H024.SelectionCancelled' (L11-T 'ui.5e785da83348ea1f')};$UpdatePath=Split-Path -Parent $dlg.FileName}finally{$dlg.Dispose()}
 }
 if($Action -eq 'install'){
  $pe=Get-H024TargetPe (H024-Plain $Target)
  . (Join-Path $PSScriptRoot 'diagnostics.ps1')
  $diagnosis=Get-L135Diagnosis $Target
  Show-L135Diagnosis $diagnosis $Language
  if($interactive -and (($pe.bit -eq 32 -and $X86Api -eq 'auto') -or ($pe.bit -eq 64 -and $Entry -eq 'auto'))){
   $history=Join-Path (Split-Path -Parent $Target) 'lemmylevni-h024-history'
   $prior=H024-LoadState $history (Split-Path -Leaf $Target) (H024-Hash $Target)
   if($prior -and $prior.status -eq 'installed'){
    if($prior.PSObject.Properties['layout']){Assert-H024Layout $prior.layout $pe.bit|Out-Null}
    elseif($pe.bit -ne 64){H024-Fail 'H024.LayoutInvalid' (L11-T 'ui.e3311fe20faa29f1')}
   }else{
    try{Resolve-H024Layout $Target $pe.bit $X86Api $Entry|Out-Null}catch{
     if($pe.bit -eq 32 -and $_.Exception.Data['H024Code'] -eq 'H024.X86ApiRequired'){
      Write-Host (L11-T 'ui.525028a001d30a51')
      do{$choice=(Read-Host (L11-T 'ui.33ca0df4d6deb681')).Trim();if($choice -notin @('1','2','3')){Write-Host (L11-T 'ui.6092f982ccd65c72') -ForegroundColor Yellow}}while($choice -notin @('1','2','3'))
      $X86Api=switch($choice){'1'{'dx9'};'2'{'dxgi'};'3'{'opengl'}}
     }elseif($pe.bit -eq 64 -and $_.Exception.Data['H024Code'] -eq 'H024.EntryRequired'){
      $options=@(Get-H024EntryCandidates (Get-H024Pe $Target -Imports))
      if(-not $options.Count){throw}
      Write-Host (L11-T 'entry.menu')
      for($i=0;$i -lt $options.Count;$i++){Write-Host (L11-T 'entry.option_format' @(($i+1),(L11-T ('entry.option.'+$options[$i]))))}
      $selected=0
      do{
       $choice=(Read-Host (L11-T 'entry.choose')).Trim()
       $valid=[int]::TryParse($choice,[ref]$selected) -and $selected -ge 1 -and $selected -le $options.Count
       if(-not $valid){Write-Host (L11-T 'entry.choose_invalid') -ForegroundColor Yellow}
      }while(-not $valid)
      $Entry=$options[$selected-1]
     }else{throw}
    }
   }
  }
  Write-Host (L11-T 'ui.b0aded0ce4f5deae')
  if($interactive -and -not $PSBoundParameters.ContainsKey('Mode')){
   Write-Host (L11-T 'ui.e7d0e93292d57ae5')
   Write-Host (L11-T 'ui.ffba7f832317a61b')
   do{$choice=(Read-Host (L11-T 'ui.cfc1af94b09832bf')).Trim();if(-not $choice){$choice='0'};if($choice -notin @('0','1','2','3')){Write-Host (L11-T 'ui.5a6cff4504acf0b2') -ForegroundColor Yellow}}while($choice -notin @('0','1','2','3'))
   $Mode=switch($choice){'0'{'auto'};'1'{'nr'};'2'{'mfg'};'3'{'both'}}
  }
  if($interactive -and -not $PSBoundParameters.ContainsKey('XeMfgProfile')){
   Write-Host (L11-T 'xemfg.profile.menu')
   Write-Host (L11-T 'xemfg.profile.keep')
   Write-Host (L11-T 'xemfg.profile.legacy')
   Write-Host (L11-T 'xemfg.profile.modern')
   do{$choice=(Read-Host (L11-T 'xemfg.profile.choose')).Trim();if(-not $choice){$choice='0'};if($choice -notin @('0','1','2')){Write-Host (L11-T 'xemfg.profile.choose_invalid') -ForegroundColor Yellow}}while($choice -notin @('0','1','2'))
   $XeMfgProfile=switch($choice){'0'{'auto'};'1'{'legacy'};'2'{'modern'}}
  }
 }
 $package=Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
 $arguments=@{Package=$package;Target=$Target;Action=$Action;Engine=$Engine;Language=$Language;Models=$Models;ModelDll=$ModelDll;Binding=$Binding;X86Api=$X86Api;Entry=$Entry;Mode=$Mode;XeMfgProfile=$XeMfgProfile;UpdatePath=$UpdatePath;UpdateUri=$UpdateUri;UpdateSha256=$UpdateSha256}
 try{Invoke-H024 @arguments}catch{
  # Missing NR material is detected before the live-file transaction. Offer one
  # local source picker; never acquire or install a retired provider.
  $automaticRejected=$_.Exception.Data['H024ModelPickerFallback']
  if(-not $interactive -or $Action -ne 'install' -or $ModelDll -or (-not $automaticRejected -and $_.Exception.Data['H024Code'] -ne 'H024.MochiUnavailable')){throw}
  if($automaticRejected){Write-Host $_.Exception.Message -ForegroundColor Yellow}
  Write-Host (L11-T 'ui.0beafbac64907017') -ForegroundColor Yellow
  $dlg=New-Object Windows.Forms.OpenFileDialog;$dlg.Title=(L11-T 'ui.de7651da51d2ea2e');$dlg.Filter=(L11-T 'ui.ad56a917c9519b3e')
  try{if($dlg.ShowDialog() -ne 'OK'){H024-Fail 'H024.SelectionCancelled' (L11-T 'ui.02ce68dfea5c7b55')};$arguments.ModelDll=$dlg.FileName}finally{$dlg.Dispose()}
  Invoke-H024 @arguments
 }
 if($WaitOnExit){Read-Host (L11-T 'ui.a261489b7a34f86d')|Out-Null}
}catch{
 $code=$_.Exception.Data['H024Code']
 $failureMessage=$_.Exception.Message
 try{
  $message=if($code){$failureMessage}else{(L11-T 'ui.e94bf21f9c1c8390')}
  Write-Host ((L11-T 'ui.fec9359e841d1819')+$message) -ForegroundColor Red
  if($WaitOnExit){Read-Host (L11-T 'ui.a261489b7a34f86d')|Out-Null}
 }catch{
  # This one audited Turkish bootstrap message must work when the language
  # module itself is missing/corrupted, before a catalog can be consulted.
  Write-Host 'Türkçe kurulum arayüzü yüklenemedi. Paketi yeniden çıkarıp KUR.bat dosyasını çalıştırın.' -ForegroundColor Red
 }
 exit 1
}
