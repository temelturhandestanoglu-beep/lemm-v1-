# Run on the real, hash-verified official loader supplied as -Stub.
param([Parameter(Mandatory=$true)][string]$Package,[Parameter(Mandatory=$true)][string]$Stub)
$ErrorActionPreference='Stop'
. (Join-Path $Package 'installer/h024/transaction.ps1')
. (Join-Path $Package 'installer/modern.ps1')
. (Join-Path $PSScriptRoot 'integrated-daniel.ps1')
$script:checks=0
function Check($Value,$Message){if(-not $Value){throw $Message};$script:checks++}
function MustFail($Action,$Code){
 try{& $Action}catch{if($_.Exception.Data['H024Code'] -ceq $Code){$script:checks++;return};throw}
 throw "Missing expected failure $Code"
}
$root=Join-Path ([IO.Path]::GetTempPath()) ('daniel integrated '+[guid]::NewGuid().ToString('N'))
try {
 $game=Join-Path $root 'game with spaces';[IO.Directory]::CreateDirectory($game)|Out-Null
 $x64=[pscustomobject]@{architecture='x64';proxy='dxgi.dll';runtimeRoot=''}
 $dll=Join-Path $game 'winmm.dll'
 Check (-not (H238-StubPlan $game $x64 $null 'install').retire) 'Clean root'
 Copy-Item -LiteralPath $Stub -Destination $dll
 $plan=H238-StubPlan $game $x64 $null 'install'
 Check ($plan.retire -and $plan.enroll) 'Exact acknowledged loader'
 $x86=[pscustomobject]@{architecture='x86';proxy='d3d9.dll';runtimeRoot='OptiScaler64'}
 Check ((H238-StubPlan $game $x86 $null 'install').retire) 'Exact x64 standalone loader is also removed beside the x86 game executable'
 $history=Join-Path $root 'history';$old='generation-previous';$tmp=Join-Path $root 'tmp'
 $before=Join-Path $history "$old/before";$original=Join-Path $history "$old/original"
 foreach($path in @($before,$original)){[IO.Directory]::CreateDirectory($path)|Out-Null;[IO.File]::WriteAllText((Join-Path $path 'dxgi.dll'),$path)}
 $older=@('dxgi.dll');$expanded=@('dxgi.dll','winmm.dll')
 $state=[pscustomobject]@{generation=$old;roots=$older;beforeHash='';originalHash='';status='installed'}
 foreach($name in @('before','original')){
  $path=Join-Path $history "$old/$name-inventory.json";H024-WriteJson $path @(H024-Inventory (Join-Path $history "$old/$name") $older)
  $state.($name+'Hash')=H024-Hash $path
 }
 H024-CopyRoots $game (Join-Path $tmp 'rollback') @('winmm.dll')
 H238-ExpandGeneration $state $history $tmp $expanded
 Check ($state.generation -cne $old -and $state.roots.Count -eq 2) 'Separate expanded generation'
 foreach($name in @('before','original')){
  Check ((H024-Hash (Join-Path $tmp "generation/$name/winmm.dll")) -ceq (H024-Hash $Stub)) 'Recovered stub digest'
  Check (-not(Test-Path -LiteralPath (Join-Path $history "$old/$name/winmm.dll"))) 'Historical generation stayed immutable'
 }
 Remove-Item -LiteralPath $dll
 $repeat=H238-StubPlan $game $x64 $state 'install'
 Check ($repeat.enroll -and -not $repeat.retire) 'Recovered roots survive reinstall'
 [IO.File]::WriteAllBytes($dll,(New-Object byte[] 96768))
 MustFail {H238-StubPlan $game $x64 $state 'uninstall'} 'H238.StubConflict'
 Check ((Get-Item -LiteralPath $dll).Length -eq 96768) 'Foreign replacement preserved'
 $foreign=H238-StubPlan $game $x64 $null 'install'
 Check (-not $foreign.enroll -and -not $foreign.retire) 'Unrelated root outside footprint'
 $vulkan=[pscustomobject]@{architecture='x64';proxy='winmm.dll';runtimeRoot=''}
 MustFail {H238-StubPlan $game $vulkan $null 'install'} 'H238.StubConflict'
 Copy-Item -LiteralPath $Stub -Destination $dll -Force
 Check ((H238-StubPlan $game $vulkan $null 'install').retire) 'Bootstrap replacement staged before real Vulkan transport'
 $runtime=Join-Path $root 'runtime stage';$legacy=Join-Path $game 'OptiScaler/DanielMFG/data'
 $first=Join-Path $game 'DanielMFG/data'
 foreach($dir in @($runtime,$legacy,$first)){[IO.Directory]::CreateDirectory($dir)|Out-Null}
 foreach($slot in @('nr','fg')){
  $source=if($slot -eq 'nr'){$first}else{$legacy}
  $model=Join-Path $source 'existing.dll';[IO.File]::WriteAllText($model,$slot)
  [IO.File]::WriteAllLines((Join-Path $source 'index.ini'),@("[$slot]",'File=existing.dll',('Sha256='+(H024-Hash $model)),'FileVersion=12.3','Models=HT, CC','Imported=existing metadata'))
 }
 $record=@(H238-StageData $Package $game $runtime $null)
 $data=Join-Path $runtime 'OptiScaler/DanielMFG/lemmylevni-data'
 Check ($record.Count -eq 3) 'Index and two owned copies'
 Check ((H024-Hash (Join-Path $data 'nvngx_dlssnr.dll')) -ceq (H024-Hash (Join-Path $first 'existing.dll'))) 'Local NR reused'
 Check ((H024-Hash (Join-Path $data 'nvngx_dlssg.dll')) -ceq (H024-Hash (Join-Path $legacy 'existing.dll'))) 'Independent FG reused'
 $combined=Modern-Ini (Join-Path $data 'index.ini')
 Check ($combined['fg']['Models'] -ceq 'HT, CC' -and $combined['nr']['Imported'] -ceq 'existing metadata') 'User slot metadata retained'
 $managedState=[pscustomobject]@{status='installed';danielData=$record}
 $repeatData=@(H238-StageData $Package $game $runtime $managedState)
 Check ((H024-Json $record) -ceq (H024-Json $repeatData)) 'Stable reinstall'
 [IO.File]::AppendAllText((Join-Path $data 'index.ini'),';user',[Text.Encoding]::Unicode)
 MustFail {H238-StageData $Package $game $runtime $managedState} 'H238.DataConflict'
 [IO.File]::WriteAllLines((Join-Path $runtime 'OptiScaler.ini'),@('[DanielMFG]',('DataPath='+$first)))
 Check (@(H238-StageData $Package $game $runtime $managedState).Count -eq 3) 'Explicit configuration retains prior ownership'
 Check ([IO.File]::ReadAllText((Join-Path $data 'index.ini')).EndsWith(';user')) 'Explicit path never overwritten'
 $runtimeHint=Join-Path $root 'verified host'
 $hint=H238-StageRuntimeHint $runtime $runtimeHint $null
 $hintPath=Join-Path $runtime 'OptiScaler/DanielMFG/installation.ini'
 Check ((H238-IniValue (Modern-Ini $hintPath) 'NeuralHub' 'RuntimePath') -ceq $runtimeHint) 'Exact host hint'
 Check ((H024-Hash $hintPath) -ceq $hint) 'Hint ownership'
 $managedState|Add-Member -NotePropertyName danielInstallationHash -NotePropertyValue $hint
 Check ((H238-StageRuntimeHint $runtime $runtimeHint $managedState) -ceq $hint) 'Stable hint'
 Check (-not(H238-StageRuntimeHint $runtime $runtimeHint $managedState -ExplicitFgOnly)) 'Explicit old host has no automatic hint'
 Check (-not(Test-Path -LiteralPath $hintPath)) 'A prior verified auto hint is retired for explicit FG-only use'
 Check ((H238-StageRuntimeHint $runtime $runtimeHint $managedState) -ceq $hint) 'Automatic host hint restored'
 [IO.File]::AppendAllText($hintPath,';user',[Text.Encoding]::Unicode)
 MustFail {H238-StageRuntimeHint $runtime $runtimeHint $managedState} 'H238.DataConflict'
 $clean=Join-Path $root 'clean';$stageClean=Join-Path $root 'clean stage';[IO.Directory]::CreateDirectory($clean)|Out-Null
 $store=Join-Path $root 'external store';[IO.Directory]::CreateDirectory((Join-Path $store 'data'))|Out-Null
 Copy-Item -LiteralPath (Join-Path $legacy 'index.ini'),(Join-Path $legacy 'existing.dll') -Destination (Join-Path $store 'data')
 $registryRecords=@(H238-StageData $Package $clean $stageClean $null $store)
 $cleanData=Join-Path $stageClean 'OptiScaler/DanielMFG/lemmylevni-data'
 $cleanIndex=Modern-Ini (Join-Path $cleanData 'index.ini')
 Check ($registryRecords.Count -eq 3 -and $cleanIndex['fg']['Sha256'] -ceq (H024-Hash (Join-Path $legacy 'existing.dll'))) 'Imported global FG and packaged NR share one private index'
 Check ($cleanIndex['nr']['Sha256'] -ceq '2bc19bc09a7b89dd44f73e2ac0108fcc586e2154bdd0830f242f4f040e28789f' -and $cleanIndex['nr']['FileVersion'] -ceq '310.9.16.0') 'Real package fallback model'
 Check ((H024-Hash (Join-Path $cleanData 'nvngx_dlssnr.dll')) -ceq $cleanIndex['nr']['Sha256']) 'Exact staged fallback bytes'
 [IO.File]::WriteAllLines((Join-Path $store 'data/index.ini'),@('[fg]','File=../outside.dll',('Sha256='+$cleanIndex['fg']['Sha256'])))
 Check (-not(H238-ReadSlot (Join-Path $store 'data') 'fg')) 'Confined import paths'
 $bareStage=Join-Path $root 'no old models'
 $bareRecords=@(H238-StageData $Package $clean $bareStage $null)
 $bare=Join-Path $bareStage 'OptiScaler/DanielMFG/lemmylevni-data'
 $index=Modern-Ini (Join-Path $bare 'index.ini')
 Check ($bareRecords.Count -eq 3 -and $index.Contains('fg')) 'Clean install provisions an indexed FG model'
 Check ($index['fg']['FileVersion'] -ceq '310.9.16.0' -and -not $index['fg'].Contains('Models')) 'FG schema omits NR model choices'
 Check ((H024-Hash (Join-Path $bare 'nvngx_dlssg.dll')) -ceq '8d59d49b36410dd6b62fef2503a5871d347415bd85d943fa0848563a95dd50c7') 'Exact official clean FG model'
 Write-Host "Integrated Daniel transaction boundary tests passed: $script:checks assertions."
} finally {if(Test-Path -LiteralPath $root){Remove-Item -LiteralPath $root -Recurse -Force}}
