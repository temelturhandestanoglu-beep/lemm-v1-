param([string]$Source=(Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))))
$ErrorActionPreference='Stop'
. (Join-Path $Source 'packaging/h024/overlay/installer/common.ps1')
. (Join-Path $Source 'packaging/h024/overlay/installer/modern.ps1')
. (Join-Path $Source 'packaging/h024/overlay/installer/h024/transaction.ps1')
$temporary=Join-Path ([IO.Path]::GetTempPath()) ('anr-rollback155-'+[guid]::NewGuid().ToString('N'))
try{
 foreach($bits in @(64,32)){
  foreach($edited in @($false,$true)){
   $game=Join-Path $temporary ($bits.ToString()+'-'+$edited.ToString())
   [IO.Directory]::CreateDirectory($game)|Out-Null
   $target=Join-Path $game 'Game.exe';[IO.File]::WriteAllText($target,'nonexecuted rollback target identity')
   $layout=if($bits -eq 64){New-H024Layout 64}else{New-H024Layout 32 dx9}
   $relative=L11-GameRelative $layout runtime 'OptiScaler/custom/Apex Neural Rendering FG/dlssg/nr_fg.ini'
   $coreRelative=L11-GameRelative $layout runtime 'OptiScaler/core.bin'
   $root=($relative -split '/')[0];$roots=@($root)
   $history=Join-Path $game 'lemmylevni-h024-history';$tx=Join-Path $history 'upgrade'
   $before=Join-Path $tx 'rollback'
   $oldCore=H024-Path $before $coreRelative;[IO.Directory]::CreateDirectory((Split-Path -Parent $oldCore))|Out-Null
   [IO.File]::WriteAllText($oldCore,'baseline core')
   H024-WriteJson (L11-RegistryPath $before $layout) @{schema=1;components=@()}
   H024-CopyRoots $before $game $roots
   $beforeInventory=@(H024-Inventory $before $roots)
   $core=H024-Path $game $coreRelative;[IO.File]::WriteAllText($core,'upgraded core')
   $config=H024-Path $game $relative;[IO.Directory]::CreateDirectory((Split-Path -Parent $config))|Out-Null
   [IO.File]::WriteAllText($config,'shipped ANR defaults')
   H024-WriteJson (Join-Path $tx 'rollback-inventory.json') $beforeInventory
   $oldState=@{schema=1;status='installed';roots=$roots;componentsHash=(H024-Hash (L11-RegistryPath $before $layout))}
   H024-WriteJson (Join-Path $tx 'state-before.json') $oldState
   L11-SaveOperation $tx $roots $beforeInventory @(H024-Inventory $game $roots) install @()
   $state=[pscustomobject]@{schema=1;status='installed';roots=$roots;lastTransaction='upgrade';lastOperationHash=(H024-Hash (Join-Path $tx 'operation.json'))}
   H024-WriteJson (Join-Path $history 'state.json') $state
   if($edited){[IO.File]::WriteAllText($config,'user ANR settings after upgrade')}
   if(-not(L11-Rollback $game $target $history $layout $state)){throw 'Rollback was not applied'}
   if([IO.File]::ReadAllText($core) -cne 'baseline core'){throw 'Core was not rolled back'}
   if($edited){
    if(-not(Test-Path -LiteralPath $config) -or [IO.File]::ReadAllText($config) -cne 'user ANR settings after upgrade'){throw 'Edited ANR config was lost'}
    $archive=@(Get-ChildItem -LiteralPath $history -Filter 'transaction-*' -Directory|Where-Object{Test-Path -LiteralPath (H024-Path (Join-Path $_.FullName 'rollback') $relative)})
    if($archive.Count -ne 1){throw 'Edited ANR config lacks durable rollback archive'}
   }elseif(Test-Path -LiteralPath $config){throw 'Unchanged newly introduced ANR defaults were not removed'}
  }
 }
 'PASS x64/x86 upgrade-edit-rollback: edited config retained and archived; unchanged new defaults removed'
}finally{if(Test-Path -LiteralPath $temporary){Remove-Item -LiteralPath $temporary -Recurse -Force}}
