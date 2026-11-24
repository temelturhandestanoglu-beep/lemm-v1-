"""Add integrated Daniel installation to the terminal private-edition transaction."""
from pathlib import Path


TRANSACTION = 'installer/h024/transaction.ps1'
SCRIPTS = ('neuralhub_prereq.ps1', 'integrated-daniel.ps1')


def render(data, scripts):
    def replace(before, after):
        nonlocal data
        old = before.encode('utf-8')
        if data.count(old) != 1:
            raise ValueError('Missing or ambiguous Daniel installer hook: ' + before)
        data = data.replace(old, after.encode('utf-8'), 1)

    anchor = 'function Invoke-H024 {'
    replace(anchor, '\n'.join(scripts) + '\n\n' + anchor)
    anchor = '  $roots=@($managed+$legacyRoots|Sort-Object -Unique)'
    replace(anchor, anchor + """
  $stub=H238-StubPlan $Game $layout $state $Action
  $expandStub=$false
  if($stub.enroll -and 'winmm.dll' -notin $roots){
   if($state -and $state.status -eq 'installed' -and 'winmm.dll' -notin @($state.roots)){
    if(-not $stub.retire -or (H024-Json $roots) -cne (H024-Json @($state.roots))){H024-Fail 'H024.FootprintChanged' (L11-T 'ui.7902e7d156443e4f')}
    $expandStub=$true
   }
   $roots=@($roots+'winmm.dll'|Sort-Object -Unique)
  }""")
    anchor = "if((H024-Json $roots) -cne (H024-Json @($state.roots)))"
    replace(anchor, "if(-not $expandStub -and (H024-Json $roots) -cne (H024-Json @($state.roots)))")
    anchor = '    $existingIni=Test-Path'
    replace(anchor, """    if($stub.retire){
     $oldStub=H024-Path $stage 'winmm.dll'
     if(-not(H238-IsStub $oldStub)){H024-Fail 'H238.StubConflict' 'Yükleyici hazırlık sırasında değişti.'}
     Remove-Item -LiteralPath $oldStub
    }
    $danielIni=Modern-Ini (Join-Path $runtime 'OptiScaler.ini')
    $explicitHost=H238-IniValue $danielIni 'DanielMFG' 'RuntimePath'
    $verifiedHost=H238-EnsureNeuralHub $Package $runtimeGame $explicitHost (H238-IniValue $danielIni 'Libraries' 'OptiDllPath')
    $fgOnlyHost=$explicitHost -and (H024-Hash (Join-Path $verifiedHost 'neuralhub_host.dll')) -ceq '5f807877e0a148a293fa6327c308de2ce198266004fe7bd6d5ed401ac37d3b2b'
    $hostHintHash=H238-StageRuntimeHint $runtime $verifiedHost $state -ExplicitFgOnly:$fgOnlyHost
""" + anchor)
    anchor = '    $assets=Prepare-H024Assets'
    replace(anchor, """    $storePath=''
    if(-not (H238-IniValue $danielIni 'DanielMFG' 'DataPath')){$storePath=(H238-NeuralHubRegistration).StorePath}
    $danielData=@(H238-StageData $Package $runtimeGame $runtime $state $storePath)
""" + anchor)
    anchor = "    $state.status='installed';$state.engine=$Engine;"
    replace(anchor, """    if($expandStub){H238-ExpandGeneration $state $History $tmp $roots}
    $state|Add-Member -NotePropertyName danielInstallationHash -NotePropertyValue $hostHintHash -Force
    if($stub.enroll){$state|Add-Member -NotePropertyName danielStub -NotePropertyValue $true -Force}
    $state|Add-Member -NotePropertyName danielData -NotePropertyValue $danielData -Force
""" + anchor)
    replace('function H200-PreserveUserFiles($Snapshot,$Stage,$Layout,$Game,$Map,[string[]]$Roots)',
            'function H200-PreserveUserFiles($Snapshot,$Stage,$Layout,$Game,$Map,[string[]]$Roots,$InstalledState=$null)')
    anchor = '    H200-PreserveUserFiles (Join-Path $tmp \'rollback\') $stage $layout $Game $map $roots'
    replace(anchor, anchor+' $state')
    anchor = ' $owned[$Layout.proxy]=$true'
    replace(anchor, anchor + """
 if($InstalledState -and $InstalledState.PSObject.Properties['danielInstallationHash']){
  $hint=$prefix+'OptiScaler/DanielMFG/installation.ini';$file=H024-Path $Snapshot $hint
  if((Test-Path -LiteralPath $file -PathType Leaf) -and (H024-Hash $file) -ceq $InstalledState.danielInstallationHash){$owned[$hint]=$true}
 }
 foreach($record in @(H238-DataRecords $InstalledState)){
  $rel=$prefix+'OptiScaler/DanielMFG/lemmylevni-data/'+$record.path
  $prepared=H024-Path $Snapshot $rel
  if((Test-Path -LiteralPath $prepared -PathType Leaf) -and (H024-Hash $prepared) -ceq $record.sha256){$owned[$rel]=$true}
 }""")
    replace("@('DanielMFG','dlssnr-amd/user-assets')",
            "@('DanielMFG','OptiScaler/DanielMFG','dlssnr-amd/user-assets')")
    anchor = "   Write-Host (L11-T 'ui.2ad3679163b4a729')"
    replace(anchor, anchor + """
   if(H238-IniValue $danielIni 'DanielMFG' 'DataPath'){
    Write-Host 'Daniel çalışma zamanı doğrulandı. Model seçiminde kayıtlı DataPath kullanılacak.'
   }else{
    Write-Host 'Daniel çalışma zamanı ve özel NR/FG model dosyaları hazır. Motoru oyun içi menüden seçebilirsiniz.'
   }
   if($fgOnlyHost){Write-Host 'Seçili NeuralHub 0.9.0-pre3 hostu Daniel FG destekler. Daniel NR için 0.10.0-pre.1 gerekir.'}""")
    return data


def bind(release):
    inherited = release.installer_profile
    directory = Path(__file__).resolve().parent

    def installer_profile(standard):
        generated, derivation = inherited(standard)
        inputs = {name: (directory / name).read_bytes() for name in SCRIPTS}
        original = generated[TRANSACTION]
        generated[TRANSACTION] = render(original, [data.decode('utf-8-sig') for data in inputs.values()])
        derivation[TRANSACTION].update(integrated_inputs={
            'packaging/v238/' + name: release.digest(data) for name, data in inputs.items()},
            nr_profile_sha256=release.digest(original), after_sha256=release.digest(generated[TRANSACTION]))
        return generated, derivation

    release.installer_profile = installer_profile
