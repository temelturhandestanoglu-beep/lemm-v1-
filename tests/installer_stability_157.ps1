param([string]$Source,[string]$Output,[string]$Package,[string]$Game)
$ErrorActionPreference='Stop'
. (Join-Path $Source 'packaging/h024/overlay/installer/h024/transaction.ps1')
. (Join-Path $Source 'packaging/h024/overlay/installer/h024/assets.ps1')
. (Join-Path $Source 'packaging/h024/overlay/installer/common.ps1')
$script:cases=New-Object 'System.Collections.Generic.List[object]'
function Check($Condition,[string]$Message){if(-not $Condition){throw $Message}}
function Record([string]$Name,[scriptblock]$Body){
 try{& $Body;$script:cases.Add(@{name=$Name;passed=$true});Write-Host "PASS $Name"}
 catch{$script:cases.Add(@{name=$Name;passed=$false;error=$_.Exception.Message;code=$_.Exception.Data['H024Code']});Write-Host "FAIL $Name : $($_.Exception.Message)"}
}
foreach($case in @(Get-Content -LiteralPath (Join-Path $Output 'helper-cases.json') -Raw|ConvertFrom-Json)){
 Record ('helper-'+$case.name) {
  $accepted=$true;$code=''
  try{Assert-H024HelperIdentity $case.package}catch{$accepted=$false;$code=$_.Exception.Data['H024Code']}
  Check ($accepted -eq $case.expected) "Expected accepted=$($case.expected), actual=$accepted, code=$code"
 }
}
function Refresh-Critical($Root){
 $lines=@(Get-ChildItem -LiteralPath $Root -File -Recurse | Where-Object {$_.FullName -ne (Join-Path $Root 'installer/critical-files.txt')} | Sort-Object FullName | ForEach-Object {
  (H024-Hash $_.FullName)+"`t"+$_.FullName.Substring($Root.Length+1).Replace('\','/')
 })
 [IO.File]::WriteAllLines((Join-Path $Root 'installer/critical-files.txt'),[string[]]$lines,(New-Object Text.UTF8Encoding($false)))
}
Record 'upgrade-identical-reinstall-rollback-preserves-user-files' {
 $target=Join-Path $Game 'Game.exe';$history=Join-Path $Game 'lemmylevni-h024-history'
 $core=Join-Path $Game 'dxgi.dll';$ini=Join-Path $Game 'OptiScaler.ini'
 $beforeHash=H024-Hash (Join-Path $Game 'OptiScaler/user-before.bin')
 Invoke-H024 -Package $Package -Target $target -Action install -Mode mfg
 $baselineHash=H024-Hash $core
 # A real payload change, still a parser-only PE. No process loads this DLL.
 $payload=Join-Path $Package 'opennr/OptiScaler.dll'
 [IO.File]::AppendAllText($payload,'UPGRADE FIXTURE')
 $catalog=H024-Read (Join-Path $Package 'installer/components.json')
 $component=@($catalog.components|Where-Object {$_.id -eq 'core'})[0]
 $component.version='1.5.7';$component.files[0].sha256=H024-Hash $payload
 $component.files[0].bytes=(Get-Item -LiteralPath $payload).Length
 H024-WriteJson (Join-Path $Package 'installer/components.json') $catalog
 Refresh-Critical $Package
 Invoke-H024 -Package $Package -Target $target -Action install -Mode auto
 Check ((H024-Hash $core) -ne $baselineHash) 'Upgrade must change the actual installed core'
 $user=Join-Path $Game 'OptiScaler/user-after-upgrade.bin'
 [IO.File]::WriteAllText($user,'USER DATA AFTER UPGRADE')
 [IO.File]::AppendAllText($ini,"`n; USER SETTINGS AFTER UPGRADE`n")
 $iniHash=H024-Hash $ini
 Invoke-H024 -Package $Package -Target $target -Action install -Mode auto
 Invoke-H024 -Package $Package -Target $target -Action rollback
 Check ((H024-Hash $core) -ceq $baselineHash) 'Rollback after an identical reinstall must restore the preceding version'
 Check ((H024-Read (Join-Path $history 'state.json')).status -ceq 'installed') 'Version rollback must not become full undo'
 Check ((H024-Hash $ini) -ceq $iniHash) 'Rollback must preserve post-upgrade settings bytes'
 Check ([IO.File]::ReadAllText($user) -ceq 'USER DATA AFTER UPGRADE') 'Rollback must preserve new unrelated user files'
 Check ((H024-Hash (Join-Path $Game 'OptiScaler/user-before.bin')) -ceq $beforeHash) 'Pre-install user file must survive byte-for-byte'
}
Record 'separate-process-reinstall-keeps-real-upgrade-rollback' {
 $package=Join-Path $Output 'separate-process/transaction-package'
 $game=Join-Path $Output 'separate-process/transaction-game'
 $target=Join-Path $game 'Game.exe';$core=Join-Path $game 'dxgi.dll'
 function Run-InstallerChild([string]$Name,[string]$Action='install',[string]$Mode='auto'){
  $arguments=@('-NoLogo','-NoProfile','-NonInteractive','-File',(Join-Path $package 'installer/h024/install.ps1'),
               '-Target',$target,'-Action',$Action,'-Mode',$Mode)
  & (H024-Shell) @arguments 2>&1 | Out-File -LiteralPath (Join-Path $Output ($Name+'.log')) -Encoding utf8
  Check ($LASTEXITCODE -eq 0) "Installer child $Name failed with exit $LASTEXITCODE"
 }
 Run-InstallerChild 'separate-baseline' install mfg
 $baselineHash=H024-Hash $core
 $payload=Join-Path $package 'opennr/OptiScaler.dll'
 [IO.File]::AppendAllText($payload,'SEPARATE PROCESS UPGRADE')
 $catalog=H024-Read (Join-Path $package 'installer/components.json')
 $component=@($catalog.components|Where-Object {$_.id -eq 'core'})[0]
 $component.version='1.5.7';$component.files[0].sha256=H024-Hash $payload
 $component.files[0].bytes=(Get-Item -LiteralPath $payload).Length
 H024-WriteJson (Join-Path $package 'installer/components.json') $catalog
 Refresh-Critical $package
 Run-InstallerChild 'separate-upgrade'
 Check ((H024-Hash $core) -cne $baselineHash) 'Separate-process upgrade must change the installed core'
 $receiptPath=Join-Path $game 'OptiScaler/h024-assets.json'
 $receipt=H024-Read $receiptPath
 Check (@($receipt.runtime_files|Where-Object {$_.path -ceq 'dxgi.dll'})[0].sha256 -ceq (H024-Hash $core)) 'Changed payload must produce a new receipt'
 $receiptHash=H024-Hash $receiptPath
 $user=Join-Path $game 'OptiScaler/user-after-upgrade.bin';[IO.File]::WriteAllText($user,'PRESERVE ACROSS PROCESSES')
 $ini=Join-Path $game 'OptiScaler.ini';[IO.File]::AppendAllText($ini,"`n; USER SEPARATE PROCESS SETTINGS`n");$iniHash=H024-Hash $ini
 foreach($attempt in 1..3){Run-InstallerChild ('separate-repeat-'+$attempt)}
 $sameReceipt=(H024-Hash $receiptPath) -ceq $receiptHash
 Run-InstallerChild 'separate-rollback' rollback
 Check ((H024-Hash $core) -ceq $baselineHash) 'Separate-process reinstall hid the real upgrade; rollback left the upgraded core installed'
 Check $sameReceipt 'Semantically identical generated receipt must retain its prior bytes'
 Check ((H024-Hash $ini) -ceq $iniHash) 'Separate-process rollback lost user INI bytes'
 Check ([IO.File]::ReadAllText($user) -ceq 'PRESERVE ACROSS PROCESSES') 'Separate-process rollback lost an unrelated user file'
}
Record 'nr-separate-process-metadata-keeps-real-upgrade-rollback' {
 $root=Join-Path $Output 'nr-separate-process';$package=Join-Path $root 'transaction-package';$game=Join-Path $root 'transaction-game'
 $target=Join-Path $game 'Game.exe';$core=Join-Path $game 'dxgi.dll'
 $saved=@{};foreach($key in @('H025_TEST_ROOT','TMPDIR','TEMP','TMP')){$saved[$key]=[Environment]::GetEnvironmentVariable($key)}
 try{
  $env:H025_TEST_ROOT=$root;$env:TMPDIR=Join-Path $root 'temp';$env:TEMP=$env:TMPDIR;$env:TMP=$env:TMPDIR
  function Run-NrChild([string]$Name,[string]$Action='install',[string]$Mode='auto'){
   & (H024-Shell) -NoLogo -NoProfile -NonInteractive -File (Join-Path $package 'installer/h024/install.ps1') -Target $target -Action $Action -Mode $Mode 2>&1 | Out-File -LiteralPath (Join-Path $Output ($Name+'.log')) -Encoding utf8
   Check ($LASTEXITCODE -eq 0) "NR installer child $Name failed with exit $LASTEXITCODE"
  }
  Run-NrChild 'nr-baseline' install nr
  $baselineHash=H024-Hash $core
  $payload=Join-Path $package 'opennr/OptiScaler.dll';[IO.File]::AppendAllText($payload,'NR SEPARATE PROCESS UPGRADE')
  $catalog=H024-Read (Join-Path $package 'installer/components.json');$component=@($catalog.components|Where-Object {$_.id -eq 'core'})[0]
  $component.version='1.5.7';$component.files[0].sha256=H024-Hash $payload;$component.files[0].bytes=(Get-Item -LiteralPath $payload).Length
  H024-WriteJson (Join-Path $package 'installer/components.json') $catalog;Refresh-Critical $package
  Run-NrChild 'nr-upgrade'
  Check ((H024-Hash $core) -cne $baselineHash) 'NR fixture upgrade must change installed core'
  $registry=H024-Read (Join-Path $game 'OptiScaler/components.json')
  Check (@($registry.components|Where-Object {$_.id -eq 'core'})[0].version -ceq '1.5.7') 'Changed component version must produce new metadata'
  $metadata=@('model-source.json','components.json','h024-assets.json');$hashes=@{}
  foreach($name in $metadata){$path=Join-Path $game ('OptiScaler/'+$name);$hashes[$name]=H024-Hash $path;Copy-Item -LiteralPath $path -Destination (Join-Path $root ('upgrade-'+$name))}
  $models=@{};foreach($file in Get-ChildItem -LiteralPath (Join-Path $game 'dlssnr-amd') -Filter '*.bin'){$models[$file.Name]=H024-Hash $file.FullName}
  $ini=Join-Path $game 'OptiScaler.ini';[IO.File]::AppendAllText($ini,"`n; NR USER SETTINGS`n");$iniHash=H024-Hash $ini
  foreach($attempt in 1..3){Run-NrChild ('nr-repeat-'+$attempt);foreach($name in $metadata){Copy-Item -LiteralPath (Join-Path $game ('OptiScaler/'+$name)) -Destination (Join-Path $root ('repeat-'+$attempt+'-'+$name))}}
  $receipt=H024-Read (Join-Path $game 'OptiScaler/h024-assets.json')
  Check ($receipt.components_sha256 -ceq (H024-Hash (Join-Path $game 'OptiScaler/components.json'))) 'Receipt must bind to final preserved component bytes'
  $same=$true;foreach($name in $metadata){if((H024-Hash (Join-Path $game ('OptiScaler/'+$name))) -cne $hashes[$name]){$same=$false}}
  Run-NrChild 'nr-rollback' rollback
  Check ((H024-Hash $core) -ceq $baselineHash) 'NR metadata-only reinstall hid the real upgrade; rollback left upgraded core installed'
  Check $same 'Equivalent source/model component records must preserve existing bytes across processes'
  Check ((H024-Hash $ini) -ceq $iniHash) 'NR rollback lost user INI bytes'
  foreach($name in $models.Keys){Check ((H024-Hash (Join-Path $game ('dlssnr-amd/'+$name))) -ceq $models[$name]) 'NR rollback changed private model material bytes'}
 }finally{foreach($key in $saved.Keys){[Environment]::SetEnvironmentVariable($key,$saved[$key])}}
}
Record 'metadata-preservation-never-hides-changed-values' {
 $root=Join-Path $Output 'metadata-values';$old=Join-Path $root 'old';$new=Join-Path $root 'new'
 $examples=@{
  'model-source.json'=@{schema=1;model_file='/private/source';model_sha256=('a'*64);model_bytes=42;has_small=$true;has_classic=$false}
  'components.json'=@{schema=1;source_revision=('a'*40);components=@(@{id='models';version='1';files=@(@{path='dlssnr-amd/a.bin';sha256=('a'*64);bytes=42},@{path='dlssnr-amd/b.bin';sha256=('b'*64);bytes=43})})}
  'h024-assets.json'=@{schema=1;product_version='1.5.7';model_files=@(@{path='dlssnr-amd/a.bin';sha256=('a'*64);bytes=42},@{path='dlssnr-amd/b.bin';sha256=('b'*64);bytes=43})}
 }
 $mutations=@(
  @{file='model-source.json';edit={param($v)$v.model_sha256='c'*64}},
  @{file='model-source.json';edit={param($v)$v.model_bytes=99}},
  @{file='model-source.json';edit={param($v)$v.has_classic=$true}},
  @{file='components.json';edit={param($v)$v.components[0].version='2'}},
  @{file='components.json';edit={param($v)$v.components[0].files[0].sha256='c'*64}},
  @{file='components.json';edit={param($v)$v.source_revision='c'*40}},
  @{file='h024-assets.json';edit={param($v)$v.model_files[0].sha256='c'*64}},
  @{file='h024-assets.json';edit={param($v)$v.product_version='1.5.8'}}
 )
 foreach($mutation in $mutations){
  foreach($name in $examples.Keys){H024-WriteJson (Join-Path $old ('OptiScaler/'+$name)) $examples[$name];H024-WriteJson (Join-Path $new ('OptiScaler/'+$name)) $examples[$name]}
  $path=Join-Path $new ('OptiScaler/'+$mutation.file);$value=H024-Read $path;& $mutation.edit $value;H024-WriteJson $path $value;$expected=H024-Hash $path
  H024-PreserveEquivalentAssets $old $new
  Check ((H024-Hash $path) -ceq $expected) ('Changed metadata was replaced with old bytes: '+$mutation.file)
 }
 # Deterministic coverage of the observed two-model enumeration-order change.
 foreach($name in $examples.Keys){H024-WriteJson (Join-Path $old ('OptiScaler/'+$name)) $examples[$name];H024-WriteJson (Join-Path $new ('OptiScaler/'+$name)) $examples[$name]}
 $path=Join-Path $new 'OptiScaler/components.json';$value=H024-Read $path;[Array]::Reverse($value.components[0].files);H024-WriteJson $path $value
 $path=Join-Path $new 'OptiScaler/h024-assets.json';$value=H024-Read $path;[Array]::Reverse($value.model_files);H024-WriteJson $path $value
 H024-PreserveEquivalentAssets $old $new
 foreach($name in $examples.Keys){Check ((H024-Hash (Join-Path $old ('OptiScaler/'+$name))) -ceq (H024-Hash (Join-Path $new ('OptiScaler/'+$name)))) ('Equivalent reordered metadata did not preserve bytes: '+$name)}
}
[IO.File]::WriteAllText((Join-Path $Output 'cases.json'),(ConvertTo-Json -InputObject @($script:cases.ToArray()) -Depth 8),(New-Object Text.UTF8Encoding($false)))
if(@($script:cases|Where-Object {-not $_.passed}).Count){exit 1}
exit 0
