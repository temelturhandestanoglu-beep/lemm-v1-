param([Parameter(Mandatory)][string]$Package,[Parameter(Mandatory)][string]$Output)
# Exercises the shipped installer's undo preservation (H200-PreserveUserFiles)
# against generated-model ownership. Runs the packaged script, not a copy.
$ErrorActionPreference='Stop'
trap{Write-Host ('ERROR '+$_.Exception.Message+' '+$_.InvocationInfo.PositionMessage);exit 2}
. (Join-Path $Package 'installer/modern.ps1')
. (Join-Path $Package 'installer/common.ps1')
. (Join-Path $Package 'installer/h024/transaction.ps1')

function Assert-Case($Condition,[string]$Message){if(-not $Condition){throw $Message}}
function Write-Fixture([string]$Path,[string]$Text){
 [IO.Directory]::CreateDirectory((Split-Path -Parent $Path))|Out-Null
 [IO.File]::WriteAllText($Path,$Text)
}
function Text-Hash([string]$Text){
 $sha=[Security.Cryptography.SHA256]::Create()
 try{-join ($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($Text))|ForEach-Object {$_.ToString('x2')})}finally{$sha.Dispose()}
}
function Read-Fixture([string]$Path){if(Test-Path -LiteralPath $Path -PathType Leaf){[IO.File]::ReadAllText($Path)}else{$null}}

$cases=@(
 @{name='generated-unchanged-removed';receipt='valid'},
 @{name='generated-edited-kept';receipt='valid'},
 @{name='user-added-kept';receipt='valid'},
 @{name='preexisting-same-name-restored';receipt='valid'},
 @{name='preexisting-identical-restored';receipt='valid'},
 @{name='receipt-hash-mismatch-keeps-all';receipt='mismatch'},
 @{name='receipt-missing-keeps-all';receipt='missing'},
 @{name='receipt-unreadable-keeps-all';receipt='corrupt'},
 @{name='receipt-unsafe-path-ignored';receipt='unsafe'},
 @{name='no-installed-state-keeps-all';receipt='nostate'},
 @{name='private-files-still-kept';receipt='valid'}
)
$results=@()
foreach($bit in @(64,32)){
 foreach($case in $cases){
  $name=$case.name+$(if($bit -eq 32){'-x86'}else{'-x64'})
  $record=[ordered]@{name=$name;passed=$false;error=$null}
  $tmp=Join-Path $Output ('case-'+[guid]::NewGuid().ToString('N'))
  try{
   $game=Join-Path $tmp game;$snapshot=Join-Path $tmp snapshot;$stage=Join-Path $tmp stage
   foreach($path in @($game,$snapshot,$stage)){[IO.Directory]::CreateDirectory($path)|Out-Null}
   $layout=if($bit -eq 32){New-H024Layout 32 dx9}else{New-H024Layout 64 none version}
   $prefix=if($layout.runtimeRoot){$layout.runtimeRoot+'/'}else{''}
   $snapRuntime=if($prefix){Join-Path $snapshot $layout.runtimeRoot}else{$snapshot}
   $stageRuntime=if($prefix){Join-Path $stage $layout.runtimeRoot}else{$stage}
   # Managed payload row so the runtime map is not empty.
   $managed=Join-Path $snapRuntime 'OptiScaler/managed.dll';Write-Fixture $managed 'MANAGED'
   $map=@(,@('OptiScaler/managed.dll',(H024-Hash $managed),'package/OptiScaler/managed.dll'))
   Write-Fixture (Join-Path $snapRuntime 'OptiScaler.ini') "[DanielMFG]`n"
   $generated=[ordered]@{
    'dlssnr-amd/CC_SMALL_FP8.bin'='GENERATED SMALL';
    'dlssnr-amd/CC_SILVER_AARDWOLD.bin'='GENERATED SILVER';
    'dlssnr-amd/CC_SMALL_FP8_OPTIMIZED.bin'='GENERATED SMALL OPTIMIZED'
   }
   $models=@()
   foreach($relative in $generated.Keys){
    Write-Fixture (Join-Path $snapRuntime $relative) $generated[$relative]
    $models+=@{path=$relative;sha256=(Text-Hash $generated[$relative]);bytes=[Text.Encoding]::UTF8.GetByteCount($generated[$relative])}
   }
   $expectStage=@{}
   foreach($relative in $generated.Keys){$expectStage[$relative]=$null}
   switch -Wildcard ($case.name){
    'generated-edited-kept'{Write-Fixture (Join-Path $snapRuntime 'dlssnr-amd/CC_SMALL_FP8.bin') 'USER EDITED SMALL';$expectStage['dlssnr-amd/CC_SMALL_FP8.bin']='USER EDITED SMALL'}
    'user-added-kept'{Write-Fixture (Join-Path $snapRuntime 'dlssnr-amd/custom-cc.bin') 'USER CUSTOM';$expectStage['dlssnr-amd/custom-cc.bin']='USER CUSTOM'}
    'preexisting-same-name-restored'{Write-Fixture (Join-Path $stageRuntime 'dlssnr-amd/CC_SILVER_AARDWOLD.bin') 'USER ORIGINAL SILVER';$expectStage['dlssnr-amd/CC_SILVER_AARDWOLD.bin']='USER ORIGINAL SILVER'}
    'preexisting-identical-restored'{Write-Fixture (Join-Path $stageRuntime 'dlssnr-amd/CC_SMALL_FP8_OPTIMIZED.bin') 'GENERATED SMALL OPTIMIZED';$expectStage['dlssnr-amd/CC_SMALL_FP8_OPTIMIZED.bin']='GENERATED SMALL OPTIMIZED'}
    'receipt-*-keeps-all'{foreach($relative in $generated.Keys){$expectStage[$relative]=$generated[$relative]}}
    'no-installed-state-keeps-all'{foreach($relative in $generated.Keys){$expectStage[$relative]=$generated[$relative]}}
    'receipt-unsafe-path-ignored'{
     Write-Fixture (Join-Path $snapRuntime 'dlssnr-amd/sub.bin') 'USER SUB'
     $models+=@{path='dlssnr-amd/../OptiScaler.ini';sha256=(Text-Hash "[DanielMFG]`n");bytes=12}
     $models+=@{path='dlssnr-amd\sub.bin';sha256=(Text-Hash 'USER SUB');bytes=8}
     $models+=@{path='dlssnr-amd/sub.bin';sha256='NOT-A-HASH';bytes=8}
     $expectStage['dlssnr-amd/sub.bin']='USER SUB'
    }
    'private-files-still-kept'{
     foreach($relative in @('dlssnr-amd/user-assets/private.bin','DanielMFG/store/settings.ini','dlssnr-amd.ini')){
      Write-Fixture (Join-Path $snapRuntime $relative) ('USER '+$relative);$expectStage[$relative]='USER '+$relative
     }
    }
   }
   $receipt=Join-Path $snapRuntime 'OptiScaler/h024-assets.json'
   if($case.receipt -ne 'missing'){
    H024-WriteJson $receipt @{schema=1;release='H024';product_version='1.1.7';runtime_files=@();model_files=@($models)}
   }
   $state=[pscustomobject]@{schema=1;status='installed';assetsHash=''}
   if($case.receipt -ne 'missing'){$state.assetsHash=H024-Hash $receipt}
   if($case.receipt -eq 'mismatch'){$state.assetsHash=('0'*64)}
   if($case.receipt -eq 'corrupt'){[IO.File]::WriteAllText($receipt,'{not json');$state.assetsHash=H024-Hash $receipt}
   if($case.receipt -eq 'nostate'){$state=$null}
   $roots=@('OptiScaler','dlssnr-amd','DanielMFG','OptiScaler64')
   H200-PreserveUserFiles $snapshot $stage $layout $game $map $roots $state
   foreach($relative in $expectStage.Keys){
    $actual=Read-Fixture (Join-Path $stageRuntime $relative)
    Assert-Case ($actual -ceq $expectStage[$relative]) ("{0}: expected [{1}] got [{2}]" -f $relative,$expectStage[$relative],$actual)
   }
   Assert-Case (Read-Fixture (Join-Path $stageRuntime 'OptiScaler.ini')) 'OptiScaler.ini was not preserved'
   Assert-Case (-not (Test-Path -LiteralPath (Join-Path $stageRuntime 'OptiScaler/managed.dll'))) 'managed payload was preserved'
   Assert-Case (-not (Test-Path -LiteralPath (Join-Path $stageRuntime 'OptiScaler/h024-assets.json'))) 'receipt was preserved'
   $record.passed=$true
  }catch{$record.error=$_.Exception.Message}
  finally{if(Test-Path -LiteralPath $tmp){Remove-Item -LiteralPath $tmp -Recurse -Force}}
  $results+=[pscustomobject]@{name=[string]$record.name;passed=[bool]$record.passed;error=[string]$record.error}
  Write-Host ('{0} {1} {2}' -f $(if($record.passed){'PASS'}else{'FAIL'}),$record.name,$record.error)
 }
}
[IO.Directory]::CreateDirectory($Output)|Out-Null
$json=ConvertTo-Json -InputObject $results -Depth 4
[IO.File]::WriteAllText((Join-Path $Output 'model-ownership117.json'),$json)
$failedCount=0;foreach($row in $results){if(-not $row.passed){$failedCount++}}
Write-Host ('model ownership: '+($results.Count-$failedCount)+' passed, '+$failedCount+' failed')
if($failedCount){exit 1}
