param([Parameter(Mandatory=$true)][string]$PackageRoot)
Set-StrictMode -Version 2
$ErrorActionPreference='Stop'
$script:EvRevision='a0674f5098cbf20cd5b397abcad5d9c543c1c973'

function Assert-EvPlainPath([string]$Path){
 if([string]::IsNullOrWhiteSpace($Path)){throw 'Dosya yolu boş.'}
 $full=[IO.Path]::GetFullPath($Path);$current=$full
 while($current){
  try{$attributes=[IO.File]::GetAttributes($current)}
  catch [IO.FileNotFoundException]{$attributes=0}
  catch [IO.DirectoryNotFoundException]{$attributes=0}
  if($attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Bağlantılı dosya veya klasör yolu kullanılmaz.'}
  $parent=[IO.Path]::GetDirectoryName($current.TrimEnd([char[]]@('/','\')))
  if(-not $parent -or $parent -ceq $current){break};$current=$parent
 }
 return $full
}
function Test-EvWithin([string]$Path,[string]$Root){
 $p=[IO.Path]::GetFullPath($Path).TrimEnd([char[]]@('/','\'));$r=[IO.Path]::GetFullPath($Root).TrimEnd([char[]]@('/','\'))
 return $p.Equals($r,[StringComparison]::OrdinalIgnoreCase) -or $p.StartsWith($r+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)
}
function Get-EvHash([string]$Path){
 $path=Assert-EvPlainPath $Path
 $file=[IO.File]::Open($path,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
 $sha=[Security.Cryptography.SHA256]::Create()
 try{return [BitConverter]::ToString($sha.ComputeHash($file)).Replace('-','').ToLowerInvariant()}finally{$sha.Dispose();$file.Dispose()}
}
function Read-EvBoundedJson([string]$Path,[int]$Maximum=4194304){
 $path=Assert-EvPlainPath $Path;$file=[IO.File]::Open($path,'Open','Read','Read')
 try{
  if($file.Length -gt $Maximum){throw 'JSON boyut sınırı aşıldı.'}
  $bytes=New-Object byte[] ([int]$file.Length);$read=0
  while($read -lt $bytes.Length){$n=$file.Read($bytes,$read,$bytes.Length-$read);if(-not $n){throw 'JSON okuma tamamlanamadı.'};$read+=$n}
 }finally{$file.Dispose()}
 $sha=[Security.Cryptography.SHA256]::Create()
 try{$hash=[BitConverter]::ToString($sha.ComputeHash($bytes)).Replace('-','').ToLowerInvariant()}finally{$sha.Dispose()}
 $text=[Text.Encoding]::UTF8.GetString($bytes).TrimStart([char]0xfeff)
 return [pscustomobject]@{value=($text|ConvertFrom-Json);sha256=$hash}
}
function Write-EvJson([string]$Path,$Value){
 $path=Assert-EvPlainPath $Path
 $bytes=[Text.UTF8Encoding]::new($false).GetBytes(($Value|ConvertTo-Json -Depth 24))
 $file=[IO.File]::Open($path,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
 try{$file.Write($bytes,0,$bytes.Length);$file.Flush()}finally{$file.Dispose()}
}
function Write-EvNewText([string]$Path,[string]$Text){
 $path=Assert-EvPlainPath $Path;$file=[IO.File]::Open($path,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
 try{$writer=[IO.StreamWriter]::new($file,[Text.UTF8Encoding]::new($true));try{$writer.Write($Text)}finally{$writer.Dispose()}}finally{$file.Dispose()}
}
function Copy-EvExactStream($InputStream,$OutputStream,[long]$ExpectedBytes,[string]$ExpectedHash){
 if($ExpectedBytes -lt 0 -or $ExpectedBytes -gt 33554432 -or $ExpectedHash -notmatch '^[0-9a-f]{64}$' -or $InputStream.Length -ne $ExpectedBytes){throw 'Dosyanın beklenen boyutu veya özeti değişti.'}
 $hash=[Security.Cryptography.SHA256]::Create();$buffer=New-Object byte[] 65536;$remaining=$ExpectedBytes
 try{
  while($remaining -gt 0){
   $read=$InputStream.Read($buffer,0,[int][Math]::Min($buffer.Length,$remaining))
   if($read -le 0){throw 'Dosya kopyası tamamlanamadı.'}
   [void]$hash.TransformBlock($buffer,0,$read,$buffer,0);$OutputStream.Write($buffer,0,$read);$remaining-=$read
  }
  [void]$hash.TransformFinalBlock((New-Object byte[] 0),0,0)
  $actual=[BitConverter]::ToString($hash.Hash).Replace('-','').ToLowerInvariant()
  if($InputStream.Length -ne $ExpectedBytes -or $actual -cne $ExpectedHash){throw 'Dosya kopyalanırken değişti.'}
 }finally{$hash.Dispose()}
}
function Copy-EvBoundedReport([string]$Source,[string]$Destination,[long]$ExpectedBytes,[string]$ExpectedHash){
 $source=Assert-EvPlainPath $Source;$destination=Assert-EvPlainPath $Destination
 $inputFile=[IO.File]::Open($source,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read);$owned=$false;$outputFile=$null
 try{
  if($ExpectedBytes -lt 0 -or $ExpectedBytes -gt 33554432 -or $inputFile.Length -ne $ExpectedBytes){throw 'Rapor boyutu değişti veya sınırı aştı.'}
  $outputFile=[IO.File]::Open($destination,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None);$owned=$true
  Copy-EvExactStream $inputFile $outputFile $ExpectedBytes $ExpectedHash
 }catch{
  if($outputFile){$outputFile.Dispose();$outputFile=$null}
  if($owned -and [IO.File]::Exists($destination)){[IO.File]::Delete($destination)}
  throw
 }finally{if($outputFile){$outputFile.Dispose()};$inputFile.Dispose()}
}
$script:EvPackageRoot=Assert-EvPlainPath $PackageRoot
$revisionPath=Assert-EvPlainPath (Join-Path $script:EvPackageRoot 'SOURCE_REVISION.txt')
if([IO.File]::ReadAllText($revisionPath).Trim() -cne $script:EvRevision){throw 'Bu araç yalnız paketlenmiş Lemmylevni 2.3 kaynağıyla çalışır.'}
# These scripts define helpers only. Never call Invoke-H024, H024-Recover or
# the install/status entry point from this tool: status can recover transactions.
. (Join-Path $script:EvPackageRoot 'installer/h024/transaction.ps1')
. (Join-Path $script:EvPackageRoot 'installer/h024/diagnostics.ps1')
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem

function Get-EvRelative([string]$Path,[string]$Root){
 if(-not(Test-EvWithin $Path $Root)){return '[oyun-disinda]'}
 return $Path.Substring($Root.TrimEnd([char[]]@('/','\')).Length).TrimStart([char[]]@('/','\')).Replace('\','/')
}
function Get-EvBinary([string]$Game,[string]$Relative,[string]$Role,[string]$Expected){
 $record=[ordered]@{role=$Role;relative_path=$Relative.Replace('\','/');status='missing';sha256=$null;expected_sha256=$Expected;bytes=$null}
 try{
  $path=Assert-EvPlainPath (Join-Path $Game $Relative)
  if(-not [IO.File]::Exists($path)){return [pscustomobject]$record}
  $record.bytes=([IO.FileInfo]$path).Length
  if($record.bytes -gt 67108864){$record.status='too_large';return [pscustomobject]$record}
  $record.sha256=Get-EvHash $path;$record.status=if($record.sha256 -ceq $Expected){'matched'}else{'mismatch'}
 }catch{$record.status='unreadable_or_unsafe'}
 return [pscustomobject]$record
}
function Get-EvInstallation([string]$Target,[int]$Bits,[string]$ExeHash){
 $game=Split-Path -Parent $Target
 $result=[ordered]@{state='unknown';reason='state_missing';receipt_binding_verified=$false;pending_transaction=$false;layout=$null;disk_files=@();scope='Only core, NR runtime and MFG disk bytes; not loaded modules or complete installation'}
 try{
  $history=Assert-EvPlainPath (Join-Path $game 'lemmylevni-h024-history')
  $pending=Assert-EvPlainPath (Join-Path $history 'pending.json');$result.pending_transaction=[IO.File]::Exists($pending)
  $statePath=Assert-EvPlainPath (Join-Path $history 'state.json')
  if(-not [IO.File]::Exists($statePath)){return [pscustomobject]$result}
  $result.reason='state_invalid';$state=(Read-EvBoundedJson $statePath 262144).value
  if($state.schema -ne 1 -or $state.status -cne 'installed'){return [pscustomobject]$result}
  $result.reason='exe_binding_mismatch'
  if($state.exeName -ine [IO.Path]::GetFileName($Target) -or $state.exeHash -cne $ExeHash){return [pscustomobject]$result}
  $result.reason='layout_invalid';$layout=Assert-H024Layout $state.layout $Bits
  $runtime=if($layout.runtimeRoot){Assert-EvPlainPath (Join-Path $game $layout.runtimeRoot)}else{$game}
  $result.reason='receipt_binding_invalid'
  $registry=Read-EvBoundedJson (Join-Path $runtime 'OptiScaler/components.json')
  $assets=Read-EvBoundedJson (Join-Path $runtime 'OptiScaler/h024-assets.json')
  if($state.componentsHash -cne $registry.sha256 -or $state.assetsHash -cne $assets.sha256){return [pscustomobject]$result}
  $r=$registry.value;$a=$assets.value
  if($r.schema -ne 1 -or $r.product -cne 'Lemmylevni' -or $r.series -cne '1.1' -or $r.source_revision -cne $script:EvRevision -or
     $a.schema -ne 1 -or $a.release -cne 'H024' -or $a.product_version -cne '2.3.0' -or $a.source_revision -cne $script:EvRevision -or $a.components_sha256 -cne $registry.sha256){return [pscustomobject]$result}
  foreach($registered in @($r.layout,$a.layout)){
   $checked=Assert-H024Layout $registered $Bits
   if((H024-Json $checked) -cne (H024-Json $layout)){return [pscustomobject]$result}
  }
  $prefix=if($layout.runtimeRoot){$layout.runtimeRoot+'/'}else{''}
  $core=if($Bits -eq 64){$layout.proxy}else{$prefix+'OptiScaler.dll'}
  $result.layout=$layout;$result.receipt_binding_verified=$true
  $result.disk_files=@(
   Get-EvBinary $game $core 'core' 'c1dea4330fc3c68511875778087bc5e39a1ecdcced34a6000d1d04e14cc8f16d'
   Get-EvBinary $game ($prefix+'MochizukiNrRuntime.dll') 'nr-runtime' '6e3e584c0140e075ad375d4c45f2de2b1ed8e4d798dfc3da86db5dad47f3480e'
   Get-EvBinary $game ($prefix+'OptiScaler/plugins/MFGUnlocker.asi') 'mfg' 'a9b1c01727fa72763bef8f604e44ec165ce1c98272de00719572b766a11cf28f'
  )
  $result.state=if(@($result.disk_files|Where-Object {$_.status -ne 'matched'}).Count){'mismatch'}else{'matched'}
  $result.reason=if($result.state -eq 'matched'){'three_disk_identities_match'}else{'disk_identity_incomplete'}
 }catch{if($result.reason -eq 'state_missing'){$result.reason='state_path_unsafe'}}
 return [pscustomobject]$result
}
function Get-EvSettings([string]$Game,$Layout){
 if(-not $Layout){return ,@()}
 $prefix=if($Layout.runtimeRoot){$Layout.runtimeRoot+'/'}else{''}
 $rows=New-Object 'System.Collections.Generic.List[object]'
 foreach($name in @('OptiScaler.ini','dlssnr-amd.ini','lemmylevni-lut.ini','RTXMFG-Universal.json','OptiScaler/plugins/RTXMFG-Universal.json','OptiScaler/custom/Apex Neural Rendering FG/dlssg/nr_fg.ini')){
  $row=[ordered]@{relative_path=$prefix+$name;status='missing';sha256=$null}
  try{$path=Assert-EvPlainPath (Join-Path $Game ($prefix+$name));if([IO.File]::Exists($path)){
   if(([IO.FileInfo]$path).Length -gt 1048576){$row.status='too_large'}else{$row.sha256=Get-EvHash $path;$row.status='read'}
  }}catch{$row.status='unreadable_or_unsafe'}
  $rows.Add([pscustomobject]$row)
 }
 return ,$rows.ToArray()
}
function Get-EvReportInventory([string]$Game,$Layout){
 $rows=New-Object 'System.Collections.Generic.List[object]';$issues=New-Object 'System.Collections.Generic.List[string]';$complete=$true
 if(-not $Layout){return [pscustomobject]@{files=@();issues=@('installation_layout_unverified');enumeration_complete=$false}}
 $roots=@('Lemmylevni-Raporlar');if($Layout.runtimeRoot){$roots+=($Layout.runtimeRoot+'/Lemmylevni-Raporlar')};$seen=0
 foreach($relativeRoot in $roots){
  try{
   $root=Assert-EvPlainPath (Join-Path $Game $relativeRoot);if(-not [IO.Directory]::Exists($root)){continue}
   foreach($path in [IO.Directory]::EnumerateFiles($root,'Lemmylevni-Tanilama-*.zip',[IO.SearchOption]::TopDirectoryOnly)){
    $seen++;if($seen -gt 128){$issues.Add('report_scan_limit');$complete=$false;break}
    $row=[ordered]@{relative_path=(Get-EvRelative $path $Game);sha256=$null;bytes=$null;modified_utc=$null;status='unreadable_or_unsafe'}
    try{
     [void](Assert-EvPlainPath $path);$info=[IO.FileInfo]$path;$row.bytes=$info.Length;$row.modified_utc=$info.LastWriteTimeUtc.ToString('o')
     if($info.Length -gt 33554432){$row.status='too_large';$issues.Add('report_too_large')}
     else{$row.sha256=Get-EvHash $path;$row.status='read'}
    }catch{$issues.Add('report_unreadable_or_unsafe')}
    $rows.Add([pscustomobject]$row)
   }
  }catch{$issues.Add('report_path_unsafe');$complete=$false}
  if($seen -gt 128){break}
 }
 return [pscustomobject]@{files=$rows.ToArray();issues=@($issues|Select-Object -Unique);enumeration_complete=$complete}
}
function Select-EvDiagnosticFields($Fields){
 $selected=[ordered]@{}
 foreach($key in $Fields.Keys){
  $value=[string]$Fields[$key]
  # Log fields are data. Do not retain paths, free text, commands or arbitrary long values.
  if($key -match '^[A-Za-z][A-Za-z0-9]{0,47}$' -and $value -match '^[A-Za-z0-9_.+-]{1,96}$'){$selected[$key]=$value}
 }
 return $selected
}
function Get-EvSnapshot([Parameter(Mandatory=$true)][string]$Target){
 $target=Assert-EvPlainPath $Target
 if(-not [IO.File]::Exists($target) -or ([IO.FileInfo]$target).Length -gt 2147483648){throw 'Geçerli oyun EXE dosyası seçilmedi.'}
 $pe=Get-H024TargetPe $target;$game=Split-Path -Parent $target;$exeHash=Get-EvHash $target
 $installation=Get-EvInstallation $target $pe.bit $exeHash
 $diagnostic=[ordered]@{state='diagnosis_unavailable';gpuVerified=$false;runningGameVerified=$false;ageHours=$null;continuity=[ordered]@{};timing=[ordered]@{};logs=@()}
 $apiEvidence=@();$launcher=$false
 try{
  $d=Get-L135Diagnosis $target;$apiEvidence=@($d.executable.apis);$launcher=[bool]$d.executable.launcherSuspected
  $diagnostic.state=$d.session.state;$diagnostic.ageHours=$d.session.ageHours
  $diagnostic.continuity=Select-EvDiagnosticFields $d.session.continuity;$diagnostic.timing=Select-EvDiagnosticFields $d.session.timing
  $diagnostic.logs=@($d.session.logs|ForEach-Object {[pscustomobject]@{relative_path=(Get-EvRelative $_.path $game);modified_utc=$_.modifiedUtc;truncated=$_.truncated}})
 }catch{}
 return [pscustomobject][ordered]@{
  schema=1;tool_version='2.3-home-test-r1';source_revision=$script:EvRevision;created_utc=[DateTime]::UtcNow.ToString('o')
  target=[ordered]@{name=[IO.Path]::GetFileName($target);sha256=$exeHash;bits=$pe.bit;api_evidence=$apiEvidence;launcher_suspected=$launcher}
  installation=$installation;diagnostic=$diagnostic;settings=(Get-EvSettings $game $installation.layout)
  reports=(Get-EvReportInventory $game $installation.layout);gpu_verified=$false;stable_release_accepted=$false
 }
}
function Assert-EvOutput([string]$OutputRoot,[string]$Target){
 $output=Assert-EvPlainPath $OutputRoot;$game=Split-Path -Parent (Assert-EvPlainPath $Target)
 if((Test-EvWithin $output $game) -or (Test-EvWithin $output $script:EvPackageRoot)){throw 'Sonuç klasörü oyun veya mühürlü Kurulum klasörünün içinde olamaz.'}
 return $output
}
function Start-EvSession([Parameter(Mandatory=$true)][string]$Target,[Parameter(Mandatory=$true)][string]$OutputRoot){
 $target=Assert-EvPlainPath $Target;$output=Assert-EvOutput $OutputRoot $target
 $before=Get-EvSnapshot $target
 [void][IO.Directory]::CreateDirectory($output);[void](Assert-EvPlainPath $output)
 $id='Lemmylevni-Ev-Test-'+[DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss')+'-'+[guid]::NewGuid().ToString('N').Substring(0,10)
 $work=Join-Path $output $id;[void][IO.Directory]::CreateDirectory($work)
 Write-EvJson (Join-Path $work 'baslangic.json') $before
 return [pscustomobject]@{target=$target;output_root=$output;work_directory=$work;zip_path=(Join-Path $output ($id+'.zip'));before=$before;before_file_sha256=(Get-EvHash (Join-Path $work 'baslangic.json'));completed=$false}
}
function Complete-EvSession([Parameter(Mandatory=$true)]$Session){
 if($Session.completed){throw 'Bu oturum zaten tamamlandı.'}
 [void](Assert-EvOutput $Session.output_root $Session.target);[void](Assert-EvPlainPath $Session.work_directory)
 $after=Get-EvSnapshot $Session.target
 $summary=[ordered]@{schema=1;source_revision=$script:EvRevision;game_evidence='oyun_kaniti_yok';gpu_verified=$false;stable_release_accepted=$false;reports_collected=0;reports=@();settings_changes=@();issues=@();executable_changed=($Session.before.target.sha256 -cne $after.target.sha256);scope='Disk snapshots and copied report files only; no GPU or game acceptance is inferred.'}
 $issues=New-Object 'System.Collections.Generic.List[string]';$copied=New-Object 'System.Collections.Generic.List[object]';$old=@{};$total=[long]0
 foreach($issue in $after.reports.issues){$issues.Add($issue)}
 if(-not $after.reports.enumeration_complete){$issues.Add('final_report_inventory_incomplete')}
 foreach($row in $Session.before.reports.files){$old[$row.relative_path]=$row}
 if(-not $Session.before.reports.enumeration_complete){$issues.Add('baseline_report_inventory_incomplete')}
 elseif($summary.executable_changed){$issues.Add('executable_changed_no_reports_collected')}
 else{
  foreach($row in @($after.reports.files|Sort-Object relative_path)){
   if($row.status -ne 'read'){continue}
   $change='new'
   if($old.ContainsKey($row.relative_path)){
    $prior=$old[$row.relative_path]
    if($prior.status -ne 'read'){$issues.Add('baseline_report_unreadable');continue}
    if($prior.sha256 -ceq $row.sha256){continue};$change='changed'
   }
   if($copied.Count -ge 8){$issues.Add('report_count_limit');continue}
   if($total+$row.bytes -gt 134217728){$issues.Add('report_total_size_limit');continue}
   $reportDir=Join-Path $Session.work_directory 'oyun-raporlari';[void][IO.Directory]::CreateDirectory($reportDir);[void](Assert-EvPlainPath $reportDir)
   $destination=Join-Path $reportDir ('rapor-'+($copied.Count+1).ToString('D2')+'.zip')
   try{
    $source=Assert-EvPlainPath (Join-Path (Split-Path -Parent $Session.target) $row.relative_path)
    Copy-EvBoundedReport -Source $source -Destination $destination -ExpectedBytes $row.bytes -ExpectedHash $row.sha256
    $total+=$row.bytes;$copied.Add([pscustomobject]@{relative_path=$row.relative_path;copied_as=('oyun-raporlari/'+[IO.Path]::GetFileName($destination));sha256=$row.sha256;bytes=$row.bytes;change=$change})
   }catch{$issues.Add('report_copy_failed_or_changed')}
  }
 }
 $settingsBefore=@{};foreach($row in $Session.before.settings){$settingsBefore[$row.relative_path]=$row}
 $changes=New-Object 'System.Collections.Generic.List[object]'
 foreach($row in $after.settings){if($settingsBefore.ContainsKey($row.relative_path)){$prior=$settingsBefore[$row.relative_path];if($prior.sha256 -cne $row.sha256 -or $prior.status -cne $row.status){$changes.Add([pscustomobject]@{relative_path=$row.relative_path;before_status=$prior.status;after_status=$row.status;before_sha256=$prior.sha256;after_sha256=$row.sha256})}}}
 $summary.settings_changes=$changes.ToArray();$summary.reports=$copied.ToArray();$summary.reports_collected=$copied.Count
 if($copied.Count){$summary.game_evidence='yeni_veya_degismis_rapor_var_kabul_degil'}
 $summary.issues=@($issues|Select-Object -Unique)
 Write-EvJson (Join-Path $Session.work_directory 'bitis.json') $after
 Write-EvJson (Join-Path $Session.work_directory 'ozet.json') ([pscustomobject]$summary)
 Write-EvNewText (Join-Path $Session.work_directory 'OKU.txt') "Bu ZIP dosya kimlikleri ve bu oturum sırasında yeni veya değişmiş oyun içi raporları taşır. Fiziksel GPU/oyun kabulü otomatik yapılmaz. Oyun ayarları, DLL'ler ve modeller bu araç tarafından değiştirilmez. Rapor bulunmaması oyunun çalıştığını veya çökmediğini göstermez. Arşiv kendiliğinden gönderilmez."
 $allowed=New-Object 'System.Collections.Generic.List[object]'
 foreach($name in @('baslangic.json','bitis.json','ozet.json','OKU.txt')){
  $path=Assert-EvPlainPath (Join-Path $Session.work_directory $name)
  if(([IO.FileInfo]$path).Length -gt 4194304){throw 'Oturum dosyasının boyutu beklenen sınırı aştı.'}
  $expected=if($name -eq 'baslangic.json'){$Session.before_file_sha256}else{Get-EvHash $path}
  $allowed.Add([pscustomobject]@{relative_path=$name;bytes=([IO.FileInfo]$path).Length;sha256=$expected})
 }
 foreach($report in $copied){$allowed.Add([pscustomobject]@{relative_path=$report.copied_as;bytes=$report.bytes;sha256=$report.sha256})}
 $partial=Assert-EvPlainPath ($Session.zip_path+'.partial');$ownedPartial=$false;$zipFile=$null
 try{
  if([IO.File]::Exists($Session.zip_path) -or [IO.Directory]::Exists($Session.zip_path)){throw 'Çıktı adı zaten kullanılıyor.'}
  [void](Assert-EvPlainPath $Session.zip_path)
  $zipFile=[IO.File]::Open($partial,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None);$ownedPartial=$true
  $archive=[IO.Compression.ZipArchive]::new($zipFile,[IO.Compression.ZipArchiveMode]::Create,$true)
  try{
   # Deliberately avoid recursive directory packaging: only files created and
   # identified by this session may enter the result, never injected children.
   foreach($row in $allowed){
    $path=Assert-EvPlainPath (Join-Path $Session.work_directory $row.relative_path)
    $inputFile=[IO.File]::Open($path,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
    try{$entry=$archive.CreateEntry($row.relative_path,[IO.Compression.CompressionLevel]::Optimal);$entryStream=$entry.Open();try{Copy-EvExactStream $inputFile $entryStream $row.bytes $row.sha256}finally{$entryStream.Dispose()}}finally{$inputFile.Dispose()}
   }
  }finally{$archive.Dispose()}
  $zipFile.Dispose();$zipFile=$null
  [IO.File]::Move($partial,$Session.zip_path)
  $ownedPartial=$false
 }catch{if($zipFile){$zipFile.Dispose();$zipFile=$null};if($ownedPartial -and [IO.File]::Exists($partial)){[IO.File]::Delete($partial)};throw}
 finally{if($zipFile){$zipFile.Dispose()}}
 $Session.completed=$true
 return [pscustomobject]@{zip_path=$Session.zip_path;summary=[pscustomobject]$summary;after=$after}
}
