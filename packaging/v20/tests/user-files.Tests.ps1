param([string]$Source,[string]$Helper,[string]$Output)
$ErrorActionPreference='Stop'
. (Join-Path $Source 'packaging/h024/overlay/installer/modern.ps1')
. (Join-Path $Source 'packaging/h024/overlay/installer/common.ps1')
. (Join-Path $Source 'packaging/h024/overlay/installer/h024/transaction.ps1')
. $Helper
function Assert-UserFiles($Condition,[string]$Message){if(-not $Condition){throw $Message}}
function Write-PrivateFixture($Path,[string]$Text){
 [IO.Directory]::CreateDirectory((Split-Path -Parent $Path))|Out-Null
 [IO.File]::WriteAllText($Path,$Text)
}
$cases=@(
 @{name='custom-absolute-x86';bit=32;kind='custom'},
 @{name='custom-absolute-x64';bit=64;kind='custom'},
 @{name='custom-hash-path-x86';bit=32;kind='custom'},
 @{name='custom-semicolon-path-x86';bit=32;kind='custom'},
 @{name='broad-custom-excludes-managed';bit=32;kind='broad'},
 @{name='outside-game-untouched';bit=32;kind='outside'},
 @{name='outside-managed-roots-untouched';bit=32;kind='unmanaged'},
 @{name='relative-override-ignored';bit=32;kind='relative'},
 @{name='outside-game-escape-ignored';bit=32;kind='escape'},
 @{name='linked-custom-rejected';bit=32;kind='linked'},
 @{name='default-private-control';bit=32;kind='default'}
)
$results=New-Object 'System.Collections.Generic.List[object]'
foreach($case in $cases){
 $tmp=Join-Path $Output ('case-'+[guid]::NewGuid().ToString('N'))
 $record=@{name=$case.name;passed=$false;error=$null}
 try{
  $game=Join-Path $tmp game;$snapshot=Join-Path $tmp snapshot;$stage=Join-Path $tmp stage;$outside=Join-Path $tmp external
  foreach($path in @($game,$snapshot,$stage,$outside)){[IO.Directory]::CreateDirectory($path)|Out-Null}
  $layout=if($case.bit -eq 32){New-H024Layout 32 dx9}else{New-H024Layout 64 none version}
  $runtime=H024-RuntimeRoot $game $layout;$prefix=if($layout.runtimeRoot){$layout.runtimeRoot+'/'}else{''}
  $wanted=@{};$owned=@();$map=@()
  foreach($relative in @('MochizukiNrRuntime.dll','OptiScaler/managed.dll','OptiScaler/plugins/MFGUnlocker.asi',
                         'dlssnr-amd/runtime.dll','OptiScaler/custom/Apex Neural Rendering FG/dlssg/nvngx_dlssg.dll')){
   $path=H024-Path $runtime $relative;Write-PrivateFixture $path ('MANAGED '+$relative)
   $map+=,@($relative,(H024-Hash $path),'package/'+$relative);$owned+=($prefix+$relative)
  }
  foreach($relative in @((H024-HostName $layout),'OptiScaler/components.json','OptiScaler/h024-assets.json','OptiScaler/model-source.json')){
   Write-PrivateFixture (H024-Path $runtime $relative) ('MANAGED '+$relative);$owned+=($prefix+$relative)
  }
  if($case.bit -eq 32){
   Write-PrivateFixture (H024-Path $runtime 'OptiScalerDx9Host.exe') 'MANAGED HOST';$owned+=($prefix+'OptiScalerDx9Host.exe')
   Write-PrivateFixture (H024-Path $game $layout.proxy) 'MANAGED PROXY';$owned+=$layout.proxy
  }
  foreach($relative in @('DanielMFG/store/settings.ini','dlssnr-amd/user-assets/private.bin','dlssnr-amd/custom-cc.bin',
                         'dlssnr-amd.ini','RTXMFG-Universal.json','OptiScaler/plugins/RTXMFG-Universal.json',
                         'OptiScaler/custom/Apex Neural Rendering FG/dlssg/nr_fg.ini')){
   $path=H024-Path $runtime $relative;Write-PrivateFixture $path ('USER '+$relative);$wanted[$prefix+$relative]=H024-Hash $path
  }
  $custom=if($case.bit -eq 32){Join-Path $runtime NeuralHubPrivate}else{Join-Path $runtime OptiScaler/NeuralHubPrivate}
  if($case.name -eq 'custom-hash-path-x86'){$custom=Join-Path $runtime 'Custom#1'}
  if($case.name -eq 'custom-semicolon-path-x86'){$custom=Join-Path $runtime 'User;Backup'}
  $runtimePath=Join-Path $custom runtime;$dataPath=Join-Path $custom data
  if($case.kind -eq 'broad'){$runtimePath=$runtime;$dataPath=Join-Path $runtime OptiScaler}
  if($case.kind -in @('outside','escape')){$runtimePath=Join-Path $outside runtime;$dataPath=Join-Path $outside data}
  if($case.kind -eq 'unmanaged'){$runtimePath=Join-Path $game PrivateOutsideManaged/runtime;$dataPath=Join-Path $game PrivateOutsideManaged/data}
  $customPaths=@()
  if($case.kind -ne 'default'){
   $customPaths=@((Join-Path $runtimePath neuralhub_host.dll),(Join-Path $dataPath index.ini),(Join-Path $dataPath user-model.dll))
   Write-PrivateFixture $customPaths[0] 'PRIVATE HOST SENTINEL'
   Write-PrivateFixture $customPaths[2] 'PRIVATE MODEL SENTINEL'
   Write-PrivateFixture $customPaths[1] ("[fg]`nFile=user-model.dll`nSha256="+(H024-Hash $customPaths[2])+"`n")
   if($case.kind -in @('custom','broad','unmanaged')){
    foreach($path in $customPaths){$wanted[$path.Substring($game.Length+1).Replace('\','/')]=H024-Hash $path}
   }
  }
  $externalBefore=@{};foreach($file in Get-ChildItem -LiteralPath $outside -Recurse -File){$externalBefore[$file.FullName]=H024-Hash $file.FullName}
  if($case.kind -eq 'relative'){$runtimePath='NeuralHubPrivate/runtime';$dataPath='NeuralHubPrivate/data'}
  if($case.kind -eq 'escape'){$runtimePath=Join-Path $game '../external/runtime';$dataPath=Join-Path $game '../external/data'}
  $ini=if($case.kind -eq 'default'){'[DanielMFG]'}else{"[DanielMFG]`nRuntimePath=$runtimePath`nDataPath=$dataPath`n"}
  Write-PrivateFixture (Join-Path $runtime OptiScaler.ini) $ini;$wanted[$prefix+'OptiScaler.ini']=H024-Hash (Join-Path $runtime OptiScaler.ini)
  Write-PrivateFixture (Join-Path $game save.dat) 'UNRELATED USER SAVE';$save=H024-Hash (Join-Path $game save.dat)
  $roots=@((H024-ManagedRoots $map $layout)+@('RTXMFG-Universal.json')|Sort-Object -Unique)
  H024-AssertRoots $roots 'Game.exe'
  if($case.kind -eq 'linked'){
   $link=Join-Path $runtimePath linked
   New-Item -ItemType SymbolicLink -Path $link -Target $outside|Out-Null
   $blocked=$false;try{H024-Inventory $game $roots|Out-Null}catch{$blocked=$_.Exception.Data['H024Code'] -eq 'H024.PathLinked'}
   Assert-UserFiles $blocked 'A linked custom tree was not rejected before the snapshot copy'
   Remove-Item -LiteralPath $link -Force
   $record.passed=$true;$record.reparse_rejected_before_copy=$true
  }else{
   $before=@(H024-Inventory $game $roots)
   H024-CopyRoots $game $snapshot $roots;H024-AssertInventory $snapshot $roots $before
   H200-PreserveUserFiles $snapshot $stage $layout $game $map $roots
   H024-AssertInventory $game $roots $before
   $expectedStage=@($wanted.Keys|Where-Object {($_ -split '/')[0] -in $roots}|Sort-Object)
   $actualStage=@(Get-ChildItem -LiteralPath $stage -Recurse -File|ForEach-Object {$_.FullName.Substring($stage.Length+1).Replace('\','/')}|Sort-Object)
   Assert-UserFiles ((H024-Json $expectedStage) -ceq (H024-Json $actualStage)) ('Prepared private file set differs: '+(H024-Json $actualStage))
   H024-ReplaceRoots $stage $game $roots
   foreach($relative in $wanted.Keys){$path=H024-Path $game $relative;Assert-UserFiles ((Test-Path -LiteralPath $path -PathType Leaf) -and (H024-Hash $path) -ceq $wanted[$relative]) ('Latest private bytes missing: '+$relative)}
   foreach($relative in $owned){Assert-UserFiles (-not(Test-Path -LiteralPath (H024-Path $game $relative))) ('Managed payload kept through custom override: '+$relative)}
   foreach($path in $externalBefore.Keys){Assert-UserFiles ((H024-Hash $path) -ceq $externalBefore[$path]) 'External private file changed'}
   Assert-UserFiles ((H024-Hash (Join-Path $game save.dat)) -ceq $save) 'Unrelated save changed'
   $record.passed=$true;$record.preserved_files=$wanted;$record.managed_removed=$owned;$record.external_unchanged=$true
  }
 }catch{$record.error=[string]$_.Exception.Message}
 finally{if(Test-Path -LiteralPath $tmp){Remove-Item -LiteralPath $tmp -Recurse -Force}}
 $results.Add($record)
 Write-Host ($case.name+': '+$(if($record.passed){'PASS'}else{'FAIL '+$record.error}))
}
$passed=@($results|Where-Object {-not $_.passed}).Count -eq 0
$report=@{schema=1;passed=[bool]$passed;cases=$results.ToArray();count=$results.Count;expected_cases=@($cases|ForEach-Object {$_.name})}
[IO.File]::WriteAllText((Join-Path $Output 'results.json'),(ConvertTo-Json $report -Depth 30))
if(-not $passed){exit 1}
