param([Parameter(Mandatory=$true)][string]$Source,[Parameter(Mandatory=$true)][string]$Fixtures)
$ErrorActionPreference='Stop'
. (Join-Path $Source 'packaging/h024/overlay/installer/h024/transaction.ps1')
function Assert($Condition,[string]$Message){if(-not $Condition){throw ('FAIL: '+$Message)}}
function Reject([scriptblock]$Body,[string]$Code){
 $caught='';try{& $Body|Out-Null}catch{$caught=$_.Exception.Data['H024Code'];if(-not $caught){throw}}
 Assert ($caught -ceq $Code) ('expected '+$Code+', got '+$caught)
}
$cases=Get-Content -LiteralPath (Join-Path $Fixtures 'cases.json') -Raw -Encoding UTF8|ConvertFrom-Json
foreach($case in $cases){
 $target=Join-Path $Fixtures ($case.name+'.exe')
 $operation={
  $layout=Resolve-H024Layout $target $case.bit $case.x86Api $case.entry
  Assert-H024InstallApi $target $layout
  $layout
 }
 if($case.error){Reject $operation $case.error}else{
  $layout=& $operation
  Assert ($layout.proxy -ceq $case.proxy) ($case.name+' selected wrong proxy')
  $canonical=Assert-H024Layout $layout $case.bit
  Assert ($canonical.proxy -ceq $case.proxy) ($case.name+' canonical layout changed')
  $expectedHost=if($case.bit -eq 32){'OptiScaler64/OptiScaler.dll'}else{$case.proxy}
  Assert ((L11-GameRelative $layout runtime '@host') -ceq $expectedHost) ($case.name+' component host is not the selected proxy')
  $observer=L11-GameRelative $layout runtime 'LemmylevniPresentationObserver.exe'
  $expectedObserver=if($case.bit -eq 32){'OptiScaler64/LemmylevniPresentationObserver.exe'}else{'LemmylevniPresentationObserver.exe'}
  Assert ($observer -ceq $expectedObserver) ($case.name+' optional observer is not beside the native core')
  $map=,@('OptiScaler/libxess_fg.dll','unused','unused')
  $roots=@(H024-ManagedRoots $map $layout)
  Assert ($roots -contains $case.proxy) ($case.name+' proxy is outside backup/recovery roots')
  Assert ($roots -contains $(if($case.bit -eq 32){'OptiScaler64'}else{'OptiScaler'})) ($case.name+' runtime roots were lost')
  if($case.proxy -cne 'dxgi.dll'){Assert ($roots -notcontains 'dxgi.dll') ($case.name+' unrelated DXGI file would be managed')}
 }
 Write-Output ('PASS entry '+$case.name)
}
$old=[pscustomobject]@{schema=1;architecture='x64';runtimeRoot='';proxy='dxgi.dll';x86Api='none'}
Reject {Resolve-H024Layout (Join-Path $Fixtures 'x64-dx9.exe') 17} 'H024.TargetArchitecture'
Assert ((H024-Json (Assert-H024Layout $old 64)) -ceq (H024-Json $old)) 'old schema-1 DXGI layout changed'
foreach($proxy in @('vulkan-1.dll','d3d12.dll','../d3d9.dll','D3D9.dll','unknown.dll')){
 $bad=[pscustomobject]@{schema=1;architecture='x64';runtimeRoot='';proxy=$proxy;x86Api='none'}
 Reject {Assert-H024Layout $bad 64} 'H024.LayoutInvalid'
}
$delayed=Get-H024Pe (Join-Path $Fixtures 'x64-vulkan-delay-bootstrap.exe') -Imports
Assert ($delayed.imports -contains 'version.dll') 'delay import disappeared from general imports'
Assert ($delayed.direct_imports -notcontains 'version.dll') 'delay import was promoted to startup proof'
Assert ($delayed.delay_imports -contains 'version.dll') 'delay import classification was lost'
$game=Join-Path $Fixtures 'registry-layout'
$registryPath=Join-Path $game 'OptiScaler/components.json'
H024-WriteJson $registryPath @{schema=1;product='Lemmylevni';series='1.1';components=@();layout=$old}
$state=[pscustomobject]@{componentsHash=(H024-Hash $registryPath)}
L11-LoadRegistry $game (Assert-H024Layout $old 64) $state|Out-Null
Reject {L11-LoadRegistry $game (New-H024Layout 64 none dx9) $state} 'L11.RegistryLayout'
$legacy=Join-Path $Fixtures 'classic-transport'
[IO.Directory]::CreateDirectory($legacy)|Out-Null
[IO.File]::WriteAllText((Join-Path $legacy 'version.dll'),'original fixture bytes')
[IO.File]::WriteAllText((Join-Path $legacy 'lemmylevni-install.txt'),'F version.dll')
Reject {Assert-H024LegacyTransport $legacy (New-H024Layout 64 none dx9)} 'H024.TransportConflict'
Assert-H024LegacyTransport $legacy (New-H024Layout 64 none version)
[IO.File]::Delete((Join-Path $legacy 'lemmylevni-install.txt'))
foreach($journal in @('lemmylevni-modern.json','lemmylevni-daniel09.json')){
 H024-WriteJson (Join-Path $legacy $journal) @{roots=@('version.dll','OptiScaler')}
 Reject {Assert-H024LegacyTransport $legacy (New-H024Layout 64 none opengl)} 'H024.TransportConflict'
 Assert-H024LegacyTransport $legacy (New-H024Layout 64 none version)
 [IO.File]::Delete((Join-Path $legacy $journal))
}
Write-Output 'PASS canonical layouts, update targets and direct/delay import separation'
