param([Parameter(Mandatory=$true)][string]$PackageRoot,[Parameter(Mandatory=$true)][string]$WorkRoot,[string]$ResultPath='')
$ErrorActionPreference='Stop'
Set-StrictMode -Version 2
$cases=New-Object 'System.Collections.Generic.List[object]'
function Assert-EvTest([bool]$Condition,[string]$Message){if(-not $Condition){throw $Message}}
function Run-EvCase([string]$Name,[scriptblock]$Body){
 $watch=[Diagnostics.Stopwatch]::StartNew()
 try{& $Body;$cases.Add([pscustomobject]@{name=$Name;passed=$true;milliseconds=$watch.ElapsedMilliseconds});Write-Host ('PASS '+$Name)}
 catch{$cases.Add([pscustomobject]@{name=$Name;passed=$false;milliseconds=$watch.ElapsedMilliseconds;error=$_.Exception.Message});Write-Host ('FAIL '+$Name+': '+$_.Exception.Message)}
}
function Write-TestJson([string]$Path,$Value){[IO.File]::WriteAllText($Path,($Value|ConvertTo-Json -Depth 20),[Text.UTF8Encoding]::new($false))}
function Test-Hash([string]$Path){(Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()}
function Write-TestPe([string]$Path,[int]$Bits){
 $bytes=New-Object byte[] 1024;$stream=[IO.MemoryStream]::new($bytes,$true);$w=[IO.BinaryWriter]::new($stream)
 try{
  $w.Write([uint16]0x5a4d);$stream.Position=60;$w.Write([uint32]128);$stream.Position=128;$w.Write([uint32]0x4550)
  $w.Write([uint16]$(if($Bits -eq 64){0x8664}else{0x14c}));$w.Write([uint16]1)
  $stream.Position=148;$optional=if($Bits -eq 64){240}else{224};$w.Write([uint16]$optional);$w.Write([uint16]2)
  $stream.Position=152;$w.Write([uint16]$(if($Bits -eq 64){0x20b}else{0x10b}))
  $stream.Position=208;$w.Write([uint32]8192);$w.Write([uint32]512)
  $stream.Position=152+$(if($Bits -eq 64){108}else{92});$w.Write([uint32]16)
  $stream.Position=152+$optional+8;$w.Write([uint32]512);$w.Write([uint32]4096);$w.Write([uint32]512);$w.Write([uint32]512)
 }finally{$w.Dispose();$stream.Dispose()}
 [IO.File]::WriteAllBytes($Path,$bytes)
}
function New-TestFixture([string]$Name,[int]$Bits=64,[string]$Entry='dxgi'){
 $game=Join-Path $WorkRoot $Name;[void][IO.Directory]::CreateDirectory($game)
 $target=Join-Path $game 'Oyun [Türkçe].exe';Write-TestPe $target $Bits
 $layout=if($Bits -eq 64){New-H024Layout 64 none $Entry}else{New-H024Layout 32 $Entry}
 $runtime=if($layout.runtimeRoot){Join-Path $game $layout.runtimeRoot}else{$game}
 [void][IO.Directory]::CreateDirectory((Join-Path $runtime 'OptiScaler/plugins'))
 $core=Join-Path $runtime $(if($Bits -eq 64){$layout.proxy}else{'OptiScaler.dll'})
 [IO.File]::Copy((Join-Path $PackageRoot 'opennr/OptiScaler.dll'),$core)
 [IO.File]::Copy((Join-Path $PackageRoot 'opennr/MochizukiNrRuntime.dll'),(Join-Path $runtime 'MochizukiNrRuntime.dll'))
 [IO.File]::Copy((Join-Path $PackageRoot 'mfg/MFGUnlocker.dll'),(Join-Path $runtime 'OptiScaler/plugins/MFGUnlocker.asi'))
 $registryPath=Join-Path $runtime 'OptiScaler/components.json';$assetsPath=Join-Path $runtime 'OptiScaler/h024-assets.json'
 $revision='a0674f5098cbf20cd5b397abcad5d9c543c1c973'
 Write-TestJson $registryPath ([ordered]@{schema=1;product='Lemmylevni';series='1.1';source_revision=$revision;layout=$layout;components=@()})
 Write-TestJson $assetsPath ([ordered]@{schema=1;release='H024';product_version='2.3.0';source_revision=$revision;components_sha256=(Test-Hash $registryPath);layout=$layout;runtime_files=@();model_files=@()})
 $history=Join-Path $game 'lemmylevni-h024-history';[void][IO.Directory]::CreateDirectory($history)
 $state=[pscustomobject][ordered]@{schema=1;exeName=[IO.Path]::GetFileName($target);exeHash=(Test-Hash $target);status='installed';layout=$layout;componentsHash=(Test-Hash $registryPath);assetsHash=(Test-Hash $assetsPath);packageHash='not-used-as-proof'}
 Write-TestJson (Join-Path $history 'state.json') $state
 [IO.File]::WriteAllText((Join-Path $runtime 'OptiScaler.ini'),'[Network]'+[Environment]::NewLine+'PrivateSetting=unchanged')
 return [pscustomobject]@{game=$game;target=$target;runtime=$runtime;core=$core;registry=$registryPath;assets=$assetsPath;history=$history;state=$state;reports=(Join-Path $runtime 'Lemmylevni-Raporlar')}
}
function New-TestReport([string]$Directory,[string]$Name,[string]$Text='report-content'){
 [void][IO.Directory]::CreateDirectory($Directory);$path=Join-Path $Directory ('Lemmylevni-Tanilama-'+$Name+'.zip')
 $file=[IO.File]::Open($path,[IO.FileMode]::Create,[IO.FileAccess]::Write,[IO.FileShare]::None)
 try{$zip=[IO.Compression.ZipArchive]::new($file,[IO.Compression.ZipArchiveMode]::Create,$true);try{$entry=$zip.CreateEntry('report.txt');$s=$entry.Open();try{$b=[Text.Encoding]::UTF8.GetBytes($Text);$s.Write($b,0,$b.Length)}finally{$s.Dispose()}}finally{$zip.Dispose()}}finally{$file.Dispose()}
 return $path
}
function Get-TestTree([string]$Root){
 @((Get-ChildItem -LiteralPath $Root -File -Recurse -Force)|ForEach-Object {($_.FullName.Substring($Root.Length))+' '+(Test-Hash $_.FullName)}|Sort-Object) -join "`n"
}
$started=[DateTime]::UtcNow.ToString('o')
if(-not(Test-Path -LiteralPath (Join-Path $PSScriptRoot 'Ev-Test.Core.ps1'))){
 Run-EvCase 'session-helper-exists' {Assert-EvTest $false 'Ev-Test.Core.ps1 implementation is absent'}
 if($ResultPath){Write-TestJson $ResultPath ([ordered]@{started_utc=$started;passed=$false;cases=$cases.ToArray()})};exit 1
}
. (Join-Path $PSScriptRoot 'Ev-Test.Core.ps1') -PackageRoot $PackageRoot
if(Test-Path -LiteralPath $WorkRoot){throw 'WorkRoot must not already exist'}
[void][IO.Directory]::CreateDirectory($WorkRoot)
$output=Join-Path $WorkRoot 'results'
foreach($entry in @('dxgi','dx9','opengl','version','winmm','winhttp')){
 $script:currentEntry=$entry
 Run-EvCase ('identity-x64-'+$entry) {
  $f=New-TestFixture ('x64-'+$script:currentEntry) 64 $script:currentEntry
  $snap=Get-EvSnapshot -Target $f.target
  Assert-EvTest ($snap.installation.state -eq 'matched') 'Pinned x64 core/runtime/MFG did not match'
  Assert-EvTest ($snap.installation.disk_files.Count -eq 3) 'Expected exactly three scoped binary identities'
  Assert-EvTest (-not $snap.gpu_verified -and -not $snap.stable_release_accepted) 'Offline probe claimed GPU/stable acceptance'
 }
}
foreach($entry in @('dx9','dxgi','opengl')){
 $script:currentEntry=$entry
 Run-EvCase ('identity-x86-'+$entry) {
  $f=New-TestFixture ('x86-'+$script:currentEntry) 32 $script:currentEntry
  $snap=Get-EvSnapshot -Target $f.target
  Assert-EvTest ($snap.installation.state -eq 'matched') 'Pinned x86 host runtime paths did not match'
  Assert-EvTest (@($snap.installation.disk_files|Where-Object {$_.relative_path -notlike 'OptiScaler64/*'}).Count -eq 0) 'x86 path escaped runtime'
 }
}
$base=New-TestFixture 'Oyun köşeli [alan] boşluk' 64 'dxgi'
Run-EvCase 'literal-unicode-path-and-read-only-game-tree' {
 $before=Get-TestTree $base.game;$session=Start-EvSession -Target $base.target -OutputRoot $output;$finished=Complete-EvSession -Session $session
 Assert-EvTest ($before -ceq (Get-TestTree $base.game)) 'Session altered game files'
 Assert-EvTest ($finished.summary.game_evidence -eq 'oyun_kaniti_yok') 'No-report session reported game evidence'
 Assert-EvTest (Test-Path -LiteralPath $finished.zip_path -PathType Leaf) 'Completed result ZIP missing'
 $json=[IO.File]::ReadAllText((Join-Path $session.work_directory 'baslangic.json'))
 Assert-EvTest (-not $json.Contains($base.game)) 'Game path leaked into report'
}
Run-EvCase 'pending-transaction-is-not-recovered' {
 $pending=Join-Path $base.history 'pending.json';[IO.File]::WriteAllText($pending,'do-not-recover-invalid-pending')
 $before=Get-TestTree $base.game;$snap=Get-EvSnapshot -Target $base.target
 Assert-EvTest $snap.installation.pending_transaction 'Pending transaction not reported'
 Assert-EvTest ($before -ceq (Get-TestTree $base.game)) 'Pending transaction or files changed'
 [IO.File]::Delete($pending)
}
Run-EvCase 'tampered-core-is-mismatch' {
 $f=[IO.File]::Open($base.core,'Open','ReadWrite','None');try{$f.Position=500;$f.WriteByte(123)}finally{$f.Dispose()}
 try{$snap=Get-EvSnapshot $base.target;Assert-EvTest ($snap.installation.state -eq 'mismatch') 'Tampered core accepted'}finally{[IO.File]::Copy((Join-Path $PackageRoot 'opennr/OptiScaler.dll'),$base.core,$true)}
}
Run-EvCase 'missing-nr-is-mismatch' {
 $p=Join-Path $base.runtime 'MochizukiNrRuntime.dll';[IO.File]::Move($p,$p+'.held')
 try{$snap=Get-EvSnapshot $base.target;Assert-EvTest ($snap.installation.state -eq 'mismatch') 'Missing NR accepted';Assert-EvTest (@($snap.installation.disk_files|Where-Object {$_.status -eq 'missing'}).Count -eq 1) 'Missing NR not distinguished'}finally{[IO.File]::Move($p+'.held',$p)}
}
Run-EvCase 'invalid-state-does-not-fallback' {
 $p=Join-Path $base.history 'state.json';$bytes=[IO.File]::ReadAllBytes($p);[IO.File]::WriteAllText($p,'broken-json')
 try{$snap=Get-EvSnapshot $base.target;Assert-EvTest ($snap.installation.state -eq 'unknown' -and $snap.installation.disk_files.Count -eq 0) 'Broken state selected guessed runtime'}finally{[IO.File]::WriteAllBytes($p,$bytes)}
}
Run-EvCase 'wrong-exe-hash-does-not-fallback' {
 $state=$base.state.PSObject.Copy();$state.exeHash=('a'*64);Write-TestJson (Join-Path $base.history 'state.json') $state
 try{$snap=Get-EvSnapshot $base.target;Assert-EvTest ($snap.installation.reason -eq 'exe_binding_mismatch') 'Wrong EXE binding accepted'}finally{Write-TestJson (Join-Path $base.history 'state.json') $base.state}
}
Run-EvCase 'same-exe-case-insensitive-windows-binding' {
 $state=$base.state.PSObject.Copy();$state.exeName=$state.exeName.ToUpperInvariant();Write-TestJson (Join-Path $base.history 'state.json') $state
 try{$snap=Get-EvSnapshot $base.target;Assert-EvTest ($snap.installation.state -eq 'matched') 'Case-only filename difference rejected despite exact hash'}finally{Write-TestJson (Join-Path $base.history 'state.json') $base.state}
}
Run-EvCase 'registry-tamper-rejected' {
 $bytes=[IO.File]::ReadAllBytes($base.registry);[IO.File]::AppendAllText($base.registry,' ')
 try{$snap=Get-EvSnapshot $base.target;Assert-EvTest ($snap.installation.state -eq 'unknown') 'Registry mismatch accepted'}finally{[IO.File]::WriteAllBytes($base.registry,$bytes)}
}
Run-EvCase 'forged-receipt-source-rejected' {
 $bytes=[IO.File]::ReadAllBytes($base.assets);$a=Get-Content -LiteralPath $base.assets -Raw|ConvertFrom-Json;$a.source_revision=('b'*40);Write-TestJson $base.assets $a
 $state=$base.state.PSObject.Copy();$state.assetsHash=Test-Hash $base.assets;Write-TestJson (Join-Path $base.history 'state.json') $state
 try{$snap=Get-EvSnapshot $base.target;Assert-EvTest ($snap.installation.state -eq 'unknown') 'Wrong source receipt accepted'}finally{[IO.File]::WriteAllBytes($base.assets,$bytes);Write-TestJson (Join-Path $base.history 'state.json') $base.state}
}
Run-EvCase 'registry-contract-series-rejected' {
 $bytes=[IO.File]::ReadAllBytes($base.registry);$assetBytes=[IO.File]::ReadAllBytes($base.assets)
 $r=Get-Content -LiteralPath $base.registry -Raw|ConvertFrom-Json;$r.series='9.9';Write-TestJson $base.registry $r
 $a=Get-Content -LiteralPath $base.assets -Raw|ConvertFrom-Json;$a.components_sha256=Test-Hash $base.registry;Write-TestJson $base.assets $a
 $state=$base.state.PSObject.Copy();$state.componentsHash=Test-Hash $base.registry;$state.assetsHash=Test-Hash $base.assets;Write-TestJson (Join-Path $base.history 'state.json') $state
 try{$snap=Get-EvSnapshot $base.target;Assert-EvTest (-not $snap.installation.receipt_binding_verified) 'Unknown registry contract accepted'}finally{[IO.File]::WriteAllBytes($base.registry,$bytes);[IO.File]::WriteAllBytes($base.assets,$assetBytes);Write-TestJson (Join-Path $base.history 'state.json') $base.state}
}
Run-EvCase 'assets-contract-release-rejected' {
 $bytes=[IO.File]::ReadAllBytes($base.assets);$a=Get-Content -LiteralPath $base.assets -Raw|ConvertFrom-Json;$a.release='H999';Write-TestJson $base.assets $a
 $state=$base.state.PSObject.Copy();$state.assetsHash=Test-Hash $base.assets;Write-TestJson (Join-Path $base.history 'state.json') $state
 try{$snap=Get-EvSnapshot $base.target;Assert-EvTest (-not $snap.installation.receipt_binding_verified) 'Unknown assets contract accepted'}finally{[IO.File]::WriteAllBytes($base.assets,$bytes);Write-TestJson (Join-Path $base.history 'state.json') $base.state}
}
Run-EvCase 'output-under-game-rejected-before-writing' {
 $p=Join-Path $base.game 'results-forbidden';$threw=$false
 try{[void](Start-EvSession $base.target $p)}catch{$threw=$true}
 Assert-EvTest ($threw -and -not(Test-Path -LiteralPath $p)) 'Output under game was allowed'
}
Run-EvCase 'stale-report-not-collected' {
 [void](New-TestReport $base.reports 'old')
 $s=Start-EvSession $base.target $output;$result=Complete-EvSession $s
 Assert-EvTest ($result.summary.reports_collected -eq 0 -and $result.summary.game_evidence -eq 'oyun_kaniti_yok') 'Stale ZIP treated as new game evidence'
}
Run-EvCase 'new-report-collected-without-old' {
 $s=Start-EvSession $base.target $output;[void](New-TestReport $base.reports 'new')
 $result=Complete-EvSession $s
 Assert-EvTest ($result.summary.reports_collected -eq 1) 'New report was not collected exactly once'
 Assert-EvTest ($result.summary.reports[0].relative_path -like '*-new.zip') 'Old report selected'
 Assert-EvTest (-not $result.summary.gpu_verified) 'Collected report incorrectly accepted GPU'
}
Run-EvCase 'changed-report-content-collected' {
 $s=Start-EvSession $base.target $output;[void](New-TestReport $base.reports 'new' 'different bytes')
 $result=Complete-EvSession $s
 Assert-EvTest ($result.summary.reports_collected -eq 1 -and $result.summary.reports[0].change -eq 'changed') 'Changed report bytes missed'
}
Run-EvCase 'ini-hash-change-reported-without-content' {
 $s=Start-EvSession $base.target $output;$p=Join-Path $base.runtime 'OptiScaler.ini';[IO.File]::AppendAllText($p,"`nprivate_model_path=C:\Users\SECRET\model.bin")
 $result=Complete-EvSession $s
 Assert-EvTest ($result.summary.settings_changes.Count -eq 1) 'INI hash change missed'
 $joined=Get-ChildItem -LiteralPath $s.work_directory -Filter '*.json' -File|ForEach-Object {[IO.File]::ReadAllText($_.FullName)}
 Assert-EvTest (-not(($joined -join "`n").Contains('SECRET'))) 'INI content leaked'
}
Run-EvCase 'oversized-report-skipped' {
 $s=Start-EvSession $base.target $output;$p=Join-Path $base.reports 'Lemmylevni-Tanilama-oversized.zip';$f=[IO.File]::Open($p,'Create','Write','None');try{$f.SetLength(33554433)}finally{$f.Dispose()}
 try{$result=Complete-EvSession $s;Assert-EvTest ($result.summary.reports_collected -eq 0) 'Oversized report copied';Assert-EvTest ($result.after.reports.issues -contains 'report_too_large') 'Oversized report not surfaced';Assert-EvTest ($result.summary.issues -contains 'report_too_large') 'Summary hid oversized skipped report'}finally{[IO.File]::Delete($p)}
}
Run-EvCase 'eight-report-copy-limit' {
 $s=Start-EvSession $base.target $output;for($i=0;$i -lt 9;$i++){[void](New-TestReport $base.reports ('limit'+$i))}
 $result=Complete-EvSession $s
 Assert-EvTest ($result.summary.reports_collected -eq 8 -and $result.summary.issues -contains 'report_count_limit') 'Eight-report cap not enforced'
}
Run-EvCase 'report-total-byte-budget' {
 $s=Start-EvSession $base.target $output
 for($i=0;$i -lt 5;$i++){
  $p=Join-Path $base.reports ('Lemmylevni-Tanilama-large-'+$i+'.zip');$file=[IO.File]::Open($p,'Create','Write','None')
  try{$z=[IO.Compression.ZipArchive]::new($file,[IO.Compression.ZipArchiveMode]::Create,$true);try{$entry=$z.CreateEntry('bounded.bin',[IO.Compression.CompressionLevel]::NoCompression);$stream=$entry.Open();try{$buffer=New-Object byte[] 65536;for($j=0;$j -lt 511;$j++){$stream.Write($buffer,0,$buffer.Length)}}finally{$stream.Dispose()}}finally{$z.Dispose()}}finally{$file.Dispose()}
 }
 try{$result=Complete-EvSession $s;Assert-EvTest ($result.summary.reports_collected -eq 4 -and $result.summary.issues -contains 'report_total_size_limit') '128 MiB aggregate budget not enforced'}finally{Get-ChildItem -LiteralPath $base.reports -Filter '*large-*.zip' -File|ForEach-Object {[IO.File]::Delete($_.FullName)}}
}
Run-EvCase 'bounded-copy-rejects-size-race-before-output' {
 $p=Join-Path $WorkRoot 'changed-report.zip';[IO.File]::WriteAllBytes($p,(New-Object byte[] 2048));$out=Join-Path $WorkRoot 'not-created.zip';$threw=$false
 Assert-EvTest ([bool](Get-Command Copy-EvBoundedReport -ErrorAction SilentlyContinue)) 'Bounded report copy implementation is absent'
 try{Copy-EvBoundedReport -Source $p -Destination $out -ExpectedBytes 1024 -ExpectedHash ('a'*64)}catch{$threw=$true}
 Assert-EvTest ($threw -and -not(Test-Path -LiteralPath $out)) 'Changed source size was copied'
}
Run-EvCase 'unlisted-worktree-content-not-packaged' {
 $s=Start-EvSession $base.target $output;[IO.File]::WriteAllText((Join-Path $s.work_directory 'foreign-secret.txt'),'do not include')
 $outside=Join-Path $WorkRoot 'outside-secret';[void][IO.Directory]::CreateDirectory($outside);[IO.File]::WriteAllText((Join-Path $outside 'secret.txt'),'do not traverse')
 $kind=if($env:OS -eq 'Windows_NT'){'Junction'}else{'SymbolicLink'};[void](New-Item -ItemType $kind -Path (Join-Path $s.work_directory 'foreign-link') -Target $outside)
 $result=Complete-EvSession $s;$z=[IO.Compression.ZipFile]::OpenRead($result.zip_path)
 try{$names=@($z.Entries|ForEach-Object {$_.FullName});Assert-EvTest (@($names|Where-Object {$_ -like '*foreign*' -or $_ -like '*secret*'}).Count -eq 0) 'Unlisted files or linked tree included'}finally{$z.Dispose()}
}
Run-EvCase 'scan-limit-does-not-misclassify-unseen-old-report' {
 for($i=0;$i -lt 130;$i++){[void](New-TestReport $base.reports ('scan'+$i))}
 $s=Start-EvSession $base.target $output;[void](New-TestReport $base.reports 'scan-new')
 $result=Complete-EvSession $s
 Assert-EvTest (-not $s.before.reports.enumeration_complete) 'Scan limit not reported'
 Assert-EvTest ($result.summary.reports_collected -eq 0) 'Incomplete baseline allowed false fresh report'
 Get-ChildItem -LiteralPath $base.reports -Filter '*scan*.zip' -File|ForEach-Object {[IO.File]::Delete($_.FullName)}
}
Run-EvCase 'linked-game-root-rejected' {
 $link=Join-Path $WorkRoot 'linked-game';$kind=if($env:OS -eq 'Windows_NT'){'Junction'}else{'SymbolicLink'}
 [void](New-Item -ItemType $kind -Path $link -Target (Join-Path $WorkRoot 'x64-dxgi'))
 $threw=$false;try{[void](Get-EvSnapshot (Join-Path $link ([IO.Path]::GetFileName($base.target))))}catch{$threw=$true}
 Assert-EvTest $threw 'Linked game path was followed'
}
Run-EvCase 'linked-report-directory-skipped' {
 $f=New-TestFixture 'linked-reports' 32 'dxgi';$kind=if($env:OS -eq 'Windows_NT'){'Junction'}else{'SymbolicLink'}
 $outside=Join-Path $WorkRoot 'outside-reports';[void](New-TestReport $outside 'linked-evidence')
 [void](New-Item -ItemType $kind -Path $f.reports -Target $outside)
 $snap=Get-EvSnapshot $f.target
 Assert-EvTest ($snap.reports.issues -contains 'report_path_unsafe') 'Linked report directory not rejected'
 Assert-EvTest ($snap.reports.files.Count -eq 0) 'Linked reports enumerated'
}
Run-EvCase 'zip-publication-failure-is-not-success' {
 $s=Start-EvSession $base.target $output;[void][IO.Directory]::CreateDirectory($s.zip_path);$threw=$false
 try{[void](Complete-EvSession $s)}catch{$threw=$true}
 Assert-EvTest $threw 'ZIP publication failure reported success'
 Assert-EvTest (-not(Test-Path -LiteralPath ($s.zip_path+'.partial') -PathType Leaf)) 'Partial ZIP left as completed artifact'
}
Run-EvCase 'preexisting-partial-file-is-preserved' {
 $s=Start-EvSession $base.target $output;$partial=$s.zip_path+'.partial';[IO.File]::WriteAllText($partial,'foreign-owned-partial');$threw=$false
 try{[void](Complete-EvSession $s)}catch{$threw=$true}
 Assert-EvTest ($threw -and [IO.File]::Exists($partial)) 'Preexisting partial file was removed'
 Assert-EvTest ([IO.File]::ReadAllText($partial) -ceq 'foreign-owned-partial') 'Preexisting partial file was altered'
}
Run-EvCase 'preexisting-readme-is-not-overwritten' {
 $s=Start-EvSession $base.target $output;$p=Join-Path $s.work_directory 'OKU.txt';[IO.File]::WriteAllText($p,'foreign-owned-readme');$threw=$false
 try{[void](Complete-EvSession $s)}catch{$threw=$true}
 Assert-EvTest $threw 'Preexisting output file was overwritten'
 Assert-EvTest ([IO.File]::ReadAllText($p) -ceq 'foreign-owned-readme') 'Preexisting output content changed'
}
Run-EvCase 'invalid-executable-rejected' {
 $p=Join-Path $WorkRoot 'invalid.exe';[IO.File]::WriteAllText($p,'not a PE file');$threw=$false
 try{[void](Start-EvSession $p $output)}catch{$threw=$true}
 Assert-EvTest $threw 'Invalid executable accepted'
}
$failed=@($cases|Where-Object {-not $_.passed}).Count
$result=[ordered]@{schema=1;started_utc=$started;finished_utc=[DateTime]::UtcNow.ToString('o');powershell_version=$PSVersionTable.PSVersion.ToString();platform=[Environment]::OSVersion.ToString();windows_executed=($env:OS -eq 'Windows_NT');physical_gpu_tested=$false;synthetic_pe_executed=$false;passed=($failed -eq 0);total=$cases.Count;failed=$failed;cases=$cases.ToArray()}
if($ResultPath){Write-TestJson $ResultPath $result}
Write-Host ('TOTAL '+$cases.Count+' FAILED '+$failed)
if($failed){exit 1}
