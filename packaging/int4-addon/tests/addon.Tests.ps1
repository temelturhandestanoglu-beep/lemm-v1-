param([Parameter(Mandatory=$true)][string]$Source,[Parameter(Mandatory=$true)][string]$Package,[Parameter(Mandatory=$true)][string]$Output,[Parameter(Mandatory=$true)][string]$AliasCheck)
# Runs the production file transaction. Only unavailable model material,
# Windows process enumeration and native conversion have private substitutes.
$ErrorActionPreference='Stop'
$core=Join-Path $Source 'int4-core.ps1'
if(-not(Test-Path -LiteralPath $core -PathType Leaf)){throw 'ASSERT: the additive INT4 installer is missing'}
$coreHashAtStart=(Get-FileHash -LiteralPath $core -Algorithm SHA256).Hash.ToLowerInvariant()
. $core
[IO.Directory]::CreateDirectory($Output)|Out-Null
$script:checks=0;$script:cases=@();$script:generatorMode='ok';$script:generated=0;$script:processes=@()
$script:realHash=${function:Int4-Hash}
function Int4-Hash($Path){
 if([IO.Path]::GetFileName($Path) -eq 'dlssnr.bin' -and (Get-Item -LiteralPath $Path).Length -eq 147756560){
  $s=[IO.File]::OpenRead($Path);try{$b=New-Object byte[] 24;[void]$s.Read($b,0,$b.Length);$h=[Text.Encoding]::ASCII.GetString($b)}finally{$s.Dispose()}
  if($h.StartsWith('PRIVATE CLASSIC FIXTURE')){return '2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd'}
 }
 if([IO.Path]::GetFileName($Path) -eq 'dlssnr-int4.bin' -and (Get-Item -LiteralPath $Path).Length -eq 32 -and [IO.File]::ReadAllText($Path) -ceq 'PRIVATE GENERATED INT4 FIXTURE!!'){return '22a0e2d3db1c2101a67e0d9aad066e0916afbc32cba47820f5ad24d46602319c'}
 & $script:realHash $Path
}
function Get-Int4Processes {return @($script:processes)}
function Invoke-Int4Generator($Tool,$Classic,$Data,$Output){
 $script:generated++
 if((Int4-Hash $Tool) -ne '4bb465b5c4faee4063ddaae69b9006eb6c6609c6f3c2cc865668f85e9ee71580'){throw 'ASSERT: converter was not pinned before native execution'}
 if((Int4-Hash $Classic) -ne '2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd' -or -not(Test-Path -LiteralPath (Join-Path $Data 'settings.txt'))){throw 'ASSERT: wrong conversion inputs'}
 if($script:generatorMode -eq 'throw'){throw 'private native converter failure'}
 [IO.File]::WriteAllText($Output,$(if($script:generatorMode -eq 'bad'){'WRONG OUTPUT'}else{'PRIVATE GENERATED INT4 FIXTURE!!'}))
 if($script:generatorMode -eq 'edit-alias'){$r=Split-Path -Parent (Split-Path -Parent $Classic);[IO.File]::AppendAllText((Join-Path $r 'dlssnr-amd/aco/shell-aliases.txt'),"later.spv later_native.spv`n")}
}
function Check($Value,$Message){$script:checks++;if(-not $Value){throw ('ASSERT: '+$Message)}}
function RealHash($Path){& $script:realHash $Path}
function Json($Value){ConvertTo-Json -InputObject $Value -Depth 60 -Compress}
function WriteJson($Path,$Value){[IO.Directory]::CreateDirectory((Split-Path -Parent $Path))|Out-Null;[IO.File]::WriteAllText($Path,(Json $Value))}
function ManifestHash {RealHash (Join-Path $Package 'manifest.json')}
function Put($Root,$Path,$Text){$p=Join-Path $Root $Path;[IO.Directory]::CreateDirectory((Split-Path -Parent $p))|Out-Null;[IO.File]::WriteAllText($p,$Text)}
function NewGame($Name,[switch]$X86,[switch]$Receipt){
 $g=Join-Path $Output $Name;[IO.Directory]::CreateDirectory($g)|Out-Null;$r=if($X86){Join-Path $g 'OptiScaler64'}else{$g}
 Put $g 'Game.exe' 'GAME SENTINEL';Put $r 'OptiScaler.ini' "; Turkish comment: çığ`r`n[DlssNr]`r`nNrBackend=mochizuki`r`nMochizukiAco=true`r`nMochizukiInt4=false`r`n"
 Put $r 'OptiScaler.dll' 'CURRENT CLAUDE/DANIEL HOST DO NOT REPLACE';Put $r 'MochizukiNrRuntime.dll' 'WORKING MOCHI DO NOT REPLACE'
 Put $r 'RTXMFG-Universal.json' '{"mode":"follow","multiplier":6}';Put $r 'dlssnr-amd.ini' "[Network]`nModel=CC_SMALL_FP8_EXPERIMENTAL`n"
 if($X86){Put $r 'OptiScalerDx9Host.exe' 'X64 HELPER';Put $g 'd3d9.dll' 'X86 PROXY'}
 Put $r 'dlssnr-amd/aco/records/native.nrp' 'native';Put $r 'dlssnr-amd/aco/shaders/native.spv' 'native';Put $r 'dlssnr-amd/shaders/native.spv' 'native';Put $r 'dlssnr-amd/shaders/temporal/native.spv' 'native'
 Put $r 'dlssnr-amd/aco/shell-aliases.txt' "# odd comment`r`ncustom.spv custom_native.spv`r`n"
 $m=Join-Path $r 'dlssnr-amd/dlssnr.bin';$s=[IO.File]::Open($m,[IO.FileMode]::Create);try{$s.SetLength(147756560);$b=[Text.Encoding]::ASCII.GetBytes('PRIVATE CLASSIC FIXTURE');$s.Write($b,0,$b.Length)}finally{$s.Dispose()}
 if($Receipt){WriteJson (Join-Path $r 'OptiScaler/h024-assets.json') ([ordered]@{schema=1;release='H024';package_sha256=('a'*64);layout=@{runtimeRoot=$(if($X86){'OptiScaler64'}else{''})};runtime_files=@(@{path='MochizukiNrRuntime.dll';bytes=29;sha256=('b'*64)});model_files=@(@{path='dlssnr-amd/dlssnr-small.bin';bytes=7;sha256=('c'*64)});available=@{mochizuki=$true;daniel09=$true};daniel_binding=@{preserve='exact logical value'};extra=@{keep=@(1,'x',$true)}})}
 return @{game=$g;runtime=$r;target=(Join-Path $g 'Game.exe')}
}
function Protected($Game){$rows=@();foreach($p in Get-ChildItem -LiteralPath $Game -Recurse -File){$rel=$p.FullName.Substring($Game.Length+1).Replace('\','/');if($rel -notmatch '(^|/)lemmylevni-int4-history/' -and $rel -notmatch '(^|/)dlssnr-amd/(int4/|aco/int4/|aco/shell-aliases\.txt$|dlssnr-int4\.bin$)' -and $rel -notmatch '(^|/)OptiScaler/h024-assets\.json$'){$rows+=@{path=$rel;sha=(RealHash $p.FullName)}}};Json @($rows|Sort-Object path)}
function Assets($Runtime){$rows=@();foreach($p in Get-ChildItem -LiteralPath $Runtime -Recurse -File){$rel=$p.FullName.Substring($Runtime.Length+1).Replace('\','/');if($rel -notmatch '^lemmylevni-int4-history/'){$rows+=@{path=$rel;sha=(RealHash $p.FullName)}}};Json @($rows|Sort-Object path)}
function Install($G){Invoke-Int4Addon -Package $Package -Target $G.target -ManifestSha256 (ManifestHash)}
function Undo($G){Invoke-Int4Addon -Package $Package -Target $G.target -ManifestSha256 (ManifestHash) -Action undo}
function Reject($Block,$Needle,$Message){$e=$null;try{& $Block|Out-Null}catch{$e=$_};Check ($null -ne $e) $Message;if($Needle){Check ($e.Exception.Message -match $Needle) ($Message+': correct failure, got '+$e.Exception.Message)}}
function Case($Name,$Block){& $Block;$script:cases+=$Name;Write-Host "PASS $Name"}

Case 'x86 installs INT4 without changing game, host, MFG or settings' {
 $script:g=NewGame 'x86 oyun çığ [test]' -X86 -Receipt;$before=Protected $g.game;$script:originalAssets=Assets $g.runtime
 $script:originalReceipt=[IO.File]::ReadAllBytes((Join-Path $g.runtime 'OptiScaler/h024-assets.json'))
 $result=Install $g
 Check ($result.status -eq 'installed') 'successful installation status'
 Check ((Protected $g.game) -ceq $before) 'DLL, INI, classic model, game and MFG bytes are unchanged'
 Check (Test-Path -LiteralPath (Join-Path $g.runtime 'dlssnr-amd/dlssnr-int4.bin')) 'model under OptiScaler64'
 Check (-not(Test-Path -LiteralPath (Join-Path $g.game 'dlssnr-amd'))) 'no x64 runtime assets in x86 game root'
 $alias=[IO.File]::ReadAllText((Join-Path $g.runtime 'dlssnr-amd/aco/shell-aliases.txt'))
 Check ($alias.StartsWith("custom.spv custom_native.spv`r`n") -and -not $alias.Contains('#')) 'custom mapping retained, comment canonicalized for runtime fscanf'
 Check ($alias.Contains('g_fswin32nhd.spv g_fswin32nh.spv')) 'required experimental alias appended'
 & $AliasCheck (Join-Path $g.runtime 'dlssnr-amd/aco/shell-aliases.txt') (Join-Path $Package 'payload/dlssnr-amd/aco/shell-aliases.txt')
 Check ($LASTEXITCODE -eq 0) 'actual C++ fscanf parser reads all required and custom alias mappings'
 $receipt=Get-Content -LiteralPath (Join-Path $g.runtime 'OptiScaler/h024-assets.json') -Raw|ConvertFrom-Json
 Check ($receipt.daniel_binding.preserve -eq 'exact logical value' -and $receipt.extra.keep.Count -eq 3 -and $receipt.available.daniel09) 'unrelated metadata preserved'
 Check (@($receipt.model_files|Where-Object {$_.path -eq 'dlssnr-amd/dlssnr-int4.bin'}).Count -eq 1) 'INT4 model receipt appears once'
 Check (@($receipt.model_files|Where-Object {$_.path -eq 'dlssnr-amd/dlssnr.bin'}).Count -eq 1) 'classic model receipt appears once'
 $ar=@($receipt.runtime_files|Where-Object {$_.path -eq 'dlssnr-amd/aco/shell-aliases.txt'})
 Check ($ar.Count -eq 1 -and $ar[0].sha256 -eq (RealHash (Join-Path $g.runtime $ar[0].path))) 'receipt records actual merged alias bytes'
}
Case 'repeat is idempotent and does not run converter again' {
 $before=Assets $g.runtime;$n=$script:generated;$result=Install $g
 Check ($result.status -eq 'unchanged') 'repeat is unchanged'
 Check ((Assets $g.runtime) -ceq $before -and $script:generated -eq $n) 'repeat preserves bytes and avoids conversion'
}
Case 'history uses case-insensitive Windows path identity' {
 $h=Join-Path $g.runtime 'lemmylevni-int4-history';$p=Join-Path $h 'state.json';$raw=[IO.File]::ReadAllBytes($p);$s=Get-Content -LiteralPath $p -Raw|ConvertFrom-Json
 try{$s.runtime=$s.runtime.Replace('workspace','WORKSPACE');WriteJson $p $s;Check ((Read-Int4State $h $g.runtime).status -eq 'installed') 'state accepts same Windows path with different case'}finally{[IO.File]::WriteAllBytes($p,$raw)}
 $p=Join-Path $h ('operations/'+$s.baseline+'/before.json');$raw=[IO.File]::ReadAllBytes($p);$b=Get-Content -LiteralPath $p -Raw|ConvertFrom-Json
 try{$b.runtime=$b.runtime.Replace('workspace','WORKSPACE');WriteJson $p $b;Check ((Read-Int4Snapshot $h $s.baseline (RealHash $p) $g.runtime).record.schema -eq 1) 'snapshot accepts same Windows path with different case'}finally{[IO.File]::WriteAllBytes($p,$raw)}
}
Case 'repair missing owned file retains original undo baseline' {
 $p=Join-Path $g.runtime 'dlssnr-amd/int4/settings.txt';Remove-Item -LiteralPath $p
 Check ((Install $g).status -eq 'installed') 'missing file repaired'
 Check (Test-Path -LiteralPath $p) 'missing settings restored'
 Undo $g|Out-Null
 Check ((Assets $g.runtime) -ceq $script:originalAssets) 'undo after repair restores first-install byte state'
}
Case 'x64 layout and old alpha without receipt' {
 $t=NewGame x64;$before=Protected $t.game;Install $t|Out-Null
 Check (Test-Path -LiteralPath (Join-Path $t.runtime 'dlssnr-amd/dlssnr-int4.bin')) 'direct x64 model exists'
 Check (-not(Test-Path -LiteralPath (Join-Path $t.runtime 'OptiScaler/h024-assets.json'))) 'old alpha receipt is not invented'
 Check ((Protected $t.game) -ceq $before) 'x64 settings and binaries preserved'
 Undo $t|Out-Null
}
Case 'trailing folder separator and explicit runtime are normalized' {
 $t=NewGame trailing;$before=Assets $t.runtime
 $result=Invoke-Int4Addon -Package $Package -Target ($t.runtime+[IO.Path]::DirectorySeparatorChar) -ManifestSha256 (ManifestHash) -RuntimeDirectory
 Check ($result.runtime -ceq $t.runtime) 'trailing separator normalized before identity and mutex'
 Undo $t|Out-Null
 Check ((Assets $t.runtime) -ceq $before) 'EXE-selected undo restores folder-selected installation'
}
Case 'bad classic is rejected before live writes' {
 $t=NewGame badclassic;$p=Join-Path $t.runtime 'dlssnr-amd/dlssnr.bin';[IO.File]::WriteAllText($p,'wrong');$before=Assets $t.runtime
 Reject {Install $t} '310.8|model' 'wrong classic refused'
 Check ((Assets $t.runtime) -ceq $before) 'classic refusal preserves all existing files'
}
Case 'wrong converter output is rejected before live writes' {
 $t=NewGame badoutput;$before=Assets $t.runtime;$script:generatorMode='bad'
 try{Reject {Install $t} 'INT4|doğrul' 'wrong output refused'}finally{$script:generatorMode='ok'}
 Check ((Assets $t.runtime) -ceq $before) 'output refusal preserves files'
}
Case 'converter failure is rejected before live writes' {
 $t=NewGame toolfailure;$before=Assets $t.runtime;$script:generatorMode='throw'
 try{Reject {Install $t} 'converter' 'native conversion failure propagated'}finally{$script:generatorMode='ok'}
 Check ((Assets $t.runtime) -ceq $before) 'conversion failure preserves files'
}
Case 'concurrent alias change is preserved and installation is refused' {
 $t=NewGame concurrentalias;$script:generatorMode='edit-alias'
 try{Reject {Install $t} 'değiş' 'alias modification during conversion refused'}finally{$script:generatorMode='ok'}
 Check ([IO.File]::ReadAllText((Join-Path $t.runtime 'dlssnr-amd/aco/shell-aliases.txt')).Contains('later.spv later_native.spv')) 'concurrent custom mapping remains'
 Check (-not(Test-Path -LiteralPath (Join-Path $t.runtime 'dlssnr-amd/dlssnr-int4.bin'))) 'concurrent edit refusal writes no generated model'
}
Case 'corrupt converter bytes cannot execute' {
 $t=NewGame badconverter;$before=Assets $t.runtime;$p=Join-Path $Package 'tools/dlssnr-int4-weights.exe';$bytes=[IO.File]::ReadAllBytes($p);$bad=[byte[]]$bytes.Clone();$bad[100]=$bad[100] -bxor 1;$calls=$script:generated
 try{[IO.File]::WriteAllBytes($p,$bad);Reject {Install $t} 'paket|dönüştürücü' 'corrupt converter rejected'}finally{[IO.File]::WriteAllBytes($p,$bytes)}
 Check ($script:generated -eq $calls -and (Assets $t.runtime) -ceq $before) 'bad converter never executes or changes game'
}
Case 'manifest cannot claim a different converter identity' {
 $t=NewGame wrongtoolpin;$p=Join-Path $Package 'manifest.json';$bytes=[IO.File]::ReadAllBytes($p);$m=Get-Content -LiteralPath $p -Raw|ConvertFrom-Json;$tool=@($m.files|Where-Object {$_.path -eq 'tools/dlssnr-int4-weights.exe'})[0];$tool.sha256='0'*64
 try{WriteJson $p $m;Reject {Install $t} 'dönüştürücü' 'manifest cannot authorize an unpinned native converter'}finally{[IO.File]::WriteAllBytes($p,$bytes)}
}
Case 'manifest requires a complete nontraversing asset set' {
 $t=NewGame badmanifest;$p=Join-Path $Package 'manifest.json';$bytes=[IO.File]::ReadAllBytes($p);$m=Get-Content -LiteralPath $p -Raw|ConvertFrom-Json
 try{$m.files=@($m.files|Select-Object -Skip 1);WriteJson $p $m;Reject {Install $t} 'listesi' 'missing manifest record rejected'}finally{[IO.File]::WriteAllBytes($p,$bytes)}
 $m=Get-Content -LiteralPath $p -Raw|ConvertFrom-Json
 try{$m.files[0].path='payload/dlssnr-amd/int4/../../OptiScaler.dll';WriteJson $p $m;Reject {Install $t} 'yol' 'path traversal rejected'}finally{[IO.File]::WriteAllBytes($p,$bytes)}
}
Case 'conflicting alias is refused without changing it' {
 $t=NewGame aliasconflict;Put $t.runtime 'dlssnr-amd/aco/shell-aliases.txt' 'g_fswin32nhd.spv different.spv';$before=Assets $t.runtime
 Reject {Install $t} 'alias|eşleştirme' 'alias conflict refused'
 Check ((Assets $t.runtime) -ceq $before) 'alias conflict preserves all files'
}
Case 'malformed asset receipt is refused before commit' {
 $t=NewGame badreceipt;Put $t.runtime 'OptiScaler/h024-assets.json' '{broken';$before=Assets $t.runtime
 Reject {Install $t} 'kayıt|manifest|JSON' 'broken receipt refused'
 Check ((Assets $t.runtime) -ceq $before) 'receipt refusal preserves files'
}
Case 'missing base ACO is actionable and nonmutating' {
 $t=NewGame noaco;Remove-Item -LiteralPath (Join-Path $t.runtime 'dlssnr-amd/aco/records/native.nrp');$before=Assets $t.runtime
 Reject {Install $t} 'ACO' 'missing base ACO refused'
 Check ((Assets $t.runtime) -ceq $before) 'base ACO refusal preserves files'
}
Case 'active helper prevents writes' {
 $t=NewGame active -X86;$before=Assets $t.runtime;$script:processes=@([pscustomobject]@{Name='OptiScalerDx9Host.exe';ExecutablePath=(Join-Path $t.runtime 'OptiScalerDx9Host.exe');ProcessId=123})
 try{Reject {Install $t} 'kapat' 'active helper refused'}finally{$script:processes=@()}
 Check ((Assets $t.runtime) -ceq $before) 'active helper refusal preserves files'
}
Case 'missing native temporal shader is rejected without writes' {
 $t=NewGame notemporal;Remove-Item -LiteralPath (Join-Path $t.runtime 'dlssnr-amd/shaders/temporal/native.spv');$before=Assets $t.runtime
 Reject {Install $t} 'temporal' 'missing native temporal shader refused'
 Check ((Assets $t.runtime) -ceq $before) 'native temporal refusal preserves files'
}
Case 'missing Mochi runtime is rejected without writes' {
 $t=NewGame noruntime;Remove-Item -LiteralPath (Join-Path $t.runtime 'MochizukiNrRuntime.dll');$before=Assets $t.runtime
 Reject {Install $t} 'MochizukiNrRuntime.dll' 'missing Mochi runtime refused'
 Check ((Assets $t.runtime) -ceq $before) 'runtime refusal preserves files'
}
Case 'linked target subtree cannot redirect asset writes' {
 $t=NewGame linked;$outside=Join-Path $Output outside;[IO.Directory]::CreateDirectory($outside)|Out-Null;Put $outside 'sentinel.txt' 'OUTSIDE';$before=Assets $outside
 New-Item -ItemType SymbolicLink -Path (Join-Path $t.runtime 'dlssnr-amd/int4') -Target $outside|Out-Null
 Reject {Install $t} 'Bağlantı|yönlendirme' 'linked runtime subtree refused'
 Check ((Assets $outside) -ceq $before) 'outside target remains untouched'
}
Case 'ambiguous direct and child installations are refused' {
 $t=NewGame ambiguous -X86;Put $t.game 'OptiScaler.ini' '[DlssNr]';Put $t.game 'OptiScaler.dll' 'host';Put $t.game 'dlssnr-amd/placeholder' 'data'
 Reject {Install $t} 'birden|belirsiz' 'ambiguous installation refused'
}
Case 'later user edit blocks undo instead of losing data' {
 $t=NewGame edited;Install $t|Out-Null;Put $t.runtime 'dlssnr-amd/int4/settings.txt' 'later user modification'
 Reject {Undo $t} 'değiş' 'modified owned file blocks undo'
 Check ([IO.File]::ReadAllText((Join-Path $t.runtime 'dlssnr-amd/int4/settings.txt')) -eq 'later user modification') 'external edit survives refused undo'
}
Case 'partial write failure rolls back files and receipt' {
 $t=NewGame failwrite -Receipt;$before=Assets $t.runtime;$script:oldWrite=${function:Set-Int4File};$script:liveRoot=$t.runtime;$script:liveWrites=0;$script:observedLiveWrites=0;$script:injected=$false
 function Set-Int4File($From,$To){
  $live=(Int4-Inside $To $script:liveRoot) -and -not(Int4-Inside $To (Join-Path $script:liveRoot 'lemmylevni-int4-history'))
  if($live){$script:liveWrites++;if($script:liveWrites -eq 3){Check (Test-Path -LiteralPath (Join-Path $script:liveRoot 'lemmylevni-int4-history/pending.json')) 'pending journal exists at actual live failure';$script:injected=$true;throw 'private write failure'}}
  & $script:oldWrite $From $To
  if($live -and -not $script:injected){Check (Test-Path -LiteralPath $To -PathType Leaf) 'earlier live write actually created a runtime file';$script:observedLiveWrites++}
 }
 try{Reject {Install $t} 'write failure' 'injected partial commit fails'}finally{${function:Set-Int4File}=$script:oldWrite}
 Check ($script:injected -and $script:observedLiveWrites -eq 2) 'fault occurred after exactly two successful live writes'
 Check ((Assets $t.runtime) -ceq $before) 'partial commit fully rolled back'
 Check (-not(Test-Path -LiteralPath (Join-Path $t.runtime 'lemmylevni-int4-history/pending.json'))) 'rollback retires pending journal'
}
Case 'persistent pending journal recovers on a later invocation' {
 $t=NewGame pending -Receipt;$before=Assets $t.runtime;$script:oldWrite=${function:Set-Int4File};$script:liveRoot=$t.runtime;$script:liveWrites=0
 function Set-Int4File($From,$To){
  if((Int4-Inside $To $script:liveRoot) -and -not(Int4-Inside $To (Join-Path $script:liveRoot 'lemmylevni-int4-history'))){$script:liveWrites++;if($script:liveWrites -ge 3){throw 'private persistent write failure'}}
  & $script:oldWrite $From $To
 }
 try{Reject {Install $t} 'Geri alma tamamlanamadı' 'failed immediate rollback retains recovery journal'}finally{${function:Set-Int4File}=$script:oldWrite}
 Check (Test-Path -LiteralPath (Join-Path $t.runtime 'lemmylevni-int4-history/pending.json')) 'pending journal remains after blocked rollback'
 Check ((Assets $t.runtime) -cne $before) 'pending state includes actual partial live writes'
 $result=Invoke-Int4Addon -Package $Package -Target $t.target -ManifestSha256 (ManifestHash) -Action recover
 Check ($result.status -eq 'recovered') 'later invocation reports recovery'
 Check ((Assets $t.runtime) -ceq $before) 'later recovery restores all original file bytes'
 Check (-not(Test-Path -LiteralPath (Join-Path $t.runtime 'lemmylevni-int4-history/pending.json'))) 'successful recovery retires journal'
}
Check ((RealHash $core) -ceq $coreHashAtStart) 'production core bytes unchanged since dot-source'
WriteJson (Join-Path $Output 'results.json') ([ordered]@{schema=1;passed=$true;cases=$script:cases;case_count=$script:cases.Count;assertions=$script:checks;native_converter_executed=$false;windows_process_enumeration_executed=$false;gpu_executed=$false;fixture_boundaries=@('exact fake classic and output digest mapping; classic has real required byte length','native converter call replaced; converter bytes themselves are production pinned bytes','Windows process enumeration supplied as records; real path/process policy executes');core_sha256=$coreHashAtStart})
