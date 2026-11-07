# Additive INT4 asset installation. Windows PowerShell 5.1 compatible.
# This script never loads/replaces a DLL and never writes an INI file.
Set-StrictMode -Version 2

function Int4-Hash([string]$Path){(Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()}
function Int4-Plain([string]$Path){
 $full=[IO.Path]::GetFullPath($Path);$root=[IO.Path]::GetPathRoot($full)
 if($full.Length -gt $root.Length){$full=$full.TrimEnd([char]'\',[char]'/')};$p=$full
 while($p){
  if([IO.File]::Exists($p) -or [IO.Directory]::Exists($p)){if([IO.File]::GetAttributes($p) -band [IO.FileAttributes]::ReparsePoint){throw "Bağlantı veya yönlendirme içeren yol kullanılamaz: $p"}}
  if($p.Equals($root,[StringComparison]::OrdinalIgnoreCase)){break};$p=[IO.Path]::GetDirectoryName($p)
 }
 return $full
}
function Int4-Relative([string]$Path){
 if(-not $Path -or [IO.Path]::IsPathRooted($Path) -or $Path -match '[\\:\x00-\x1f\x7f]' -or $Path.Length -gt 1024){throw "Güvenli olmayan göreli dosya yolu: $Path"}
 foreach($part in ($Path -split '/')){if($part -in @('','.','..') -or $part -match '[. ]$' -or $part -match '^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\.|$)'){throw "Güvenli olmayan göreli dosya yolu: $Path"}}
}
function Int4-Path([string]$Base,[string]$Relative){Int4-Relative $Relative;$p=$Base;foreach($part in ($Relative -split '/')){$p=Join-Path $p $part};Int4-Plain $p}
function Int4-Inside([string]$Path,[string]$Root){$prefix=$Root.TrimEnd([char]'\',[char]'/')+[IO.Path]::DirectorySeparatorChar;return $Path.Equals($Root,[StringComparison]::OrdinalIgnoreCase) -or $Path.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase)}
function Int4-Owned([string]$Path){
 Int4-Relative $Path
 return $Path -cmatch '^dlssnr-amd/(?:int4/|aco/int4/).+' -or $Path -ceq 'dlssnr-amd/aco/shell-aliases.txt' -or $Path -ceq 'dlssnr-amd/dlssnr-int4.bin' -or $Path -ceq 'OptiScaler/h024-assets.json'
}
function Int4-Json($Value){ConvertTo-Json -InputObject $Value -Depth 80 -Compress -WarningAction Stop}
function Int4-ReadJson([string]$Path,[long]$MaxBytes=2097152){
 $p=Int4-Plain $Path
 if(-not(Test-Path -LiteralPath $p -PathType Leaf) -or (Get-Item -LiteralPath $p).Length -le 0 -or (Get-Item -LiteralPath $p).Length -gt $MaxBytes){throw "JSON kayıt dosyası eksik veya boyutu geçersiz: $p"}
 try{return [IO.File]::ReadAllText($p,[Text.Encoding]::UTF8)|ConvertFrom-Json -ErrorAction Stop}catch{throw "JSON kayıt dosyası okunamadı: $p"}
}
function Write-Int4Json([string]$Path,$Value){
 $p=Int4-Plain $Path;$parent=Split-Path -Parent $p;[IO.Directory]::CreateDirectory($parent)|Out-Null
 $temp=Join-Path $parent ([guid]::NewGuid().ToString('N')+'.tmp');$bytes=[Text.Encoding]::UTF8.GetBytes((Int4-Json $Value)+"`n")
 $file=[IO.File]::Open($temp,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
 try{$file.Write($bytes,0,$bytes.Length);$file.Flush($true)}finally{$file.Dispose()}
 try{if(Test-Path -LiteralPath $p){[IO.File]::Replace($temp,$p,[NullString]::Value)}else{[IO.File]::Move($temp,$p)}}finally{if(Test-Path -LiteralPath $temp){Remove-Item -LiteralPath $temp -Force}}
}
function Get-Int4Record([string]$Root,[string]$Path){
 $p=Int4-Path $Root $Path
 if(-not(Test-Path -LiteralPath $p)){return [pscustomobject]@{path=$Path;kind='absent';bytes=0;sha256=''}}
 if(-not(Test-Path -LiteralPath $p -PathType Leaf)){throw "Dosya yerine klasör var; işlem durduruldu: $p"}
 return [pscustomobject]@{path=$Path;kind='file';bytes=(Get-Item -LiteralPath $p).Length;sha256=(Int4-Hash $p)}
}
function Test-Int4Same($A,$B){return $A.path -ceq $B.path -and $A.kind -ceq $B.kind -and $A.bytes -eq $B.bytes -and $A.sha256 -ceq $B.sha256}
function Assert-Int4Records($Rows){
 if($Rows -isnot [Array] -or $Rows.Count -ne 560){throw 'INT4 işlem kaydının dosya listesi geçersiz.'}
 $seen=@{}
 foreach($r in $Rows){
  foreach($key in @('path','kind','bytes','sha256')){if(-not $r.PSObject.Properties[$key]){throw 'INT4 işlem kaydında eksik alan var.'}}
  if($r.path -isnot [string] -or -not(Int4-Owned $r.path) -or $seen.ContainsKey($r.path) -or $r.kind -cnotin @('file','absent') -or ($r.bytes -isnot [int] -and $r.bytes -isnot [long]) -or $r.bytes -lt 0 -or $r.bytes -gt 1099511627776){throw 'INT4 işlem kaydında geçersiz dosya yolu veya boyutu var.'}
  if(($r.kind -eq 'file' -and ($r.sha256 -isnot [string] -or $r.sha256 -cnotmatch '^[0-9a-f]{64}$')) -or ($r.kind -eq 'absent' -and ($r.bytes -ne 0 -or $r.sha256 -cne ''))){throw 'INT4 işlem kaydında geçersiz dosya özeti var.'}
  $seen[$r.path]=$true
 }
}
function Assert-Int4Current([string]$Runtime,$Rows,[switch]$AllowMissing){
 foreach($r in $Rows){$current=Get-Int4Record $Runtime $r.path;if(-not(Test-Int4Same $current $r) -and -not($AllowMissing -and $current.kind -eq 'absent' -and $r.kind -eq 'file')){throw "INT4 işleminden sonra dosya değişmiş; kullanıcı değişikliği korunuyor: $($r.path)"}}
}
function Get-Int4Runtime([string]$Target,[switch]$Exact){
 $targetPath=Int4-Plain ($Target.Trim().Trim('"'));$exe=''
 if(Test-Path -LiteralPath $targetPath -PathType Leaf){if([IO.Path]::GetExtension($targetPath) -ine '.exe'){throw 'Oyunun EXE dosyasını veya kurulu olduğu klasörü seçin.'};$exe=$targetPath;$base=Split-Path -Parent $targetPath}
 elseif(Test-Path -LiteralPath $targetPath -PathType Container){$base=$targetPath}else{throw 'Seçilen oyun dosyası veya klasörü bulunamadı.'}
 $candidates=@()
 $choices=if($Exact){@($base)}else{@($base,(Join-Path $base 'OptiScaler64'))}
 foreach($dir in $choices){
  $dir=Int4-Plain $dir
  if(-not(Test-Path -LiteralPath (Int4-Path $dir 'OptiScaler.ini') -PathType Leaf) -or -not(Test-Path -LiteralPath (Int4-Path $dir 'dlssnr-amd') -PathType Container)){continue}
  $runtimeHostFound=$false;foreach($name in @('OptiScaler.dll','dxgi.dll','d3d11.dll','d3d12.dll','version.dll','winmm.dll','winhttp.dll')){if(Test-Path -LiteralPath (Int4-Path $dir $name) -PathType Leaf){$runtimeHostFound=$true}}
  if($runtimeHostFound){$candidates+=$dir}
 }
 if($candidates.Count -ne 1){if($candidates.Count -gt 1){throw 'Birden fazla OptiScaler kurulumu bulundu. OptiScaler64 klasörünü seçin veya doğrudan x64 kurulum için int4-ekle.ps1 -Target <klasör> -RuntimeDirectory kullanın.'};throw 'Mevcut OptiScaler/Mochi kurulumu bulunamadı. OptiScaler.ini ve dlssnr-amd klasörünün bulunduğu konumu seçin.'}
 $runtime=$candidates[0];$game=if((Split-Path -Leaf $runtime) -ieq 'OptiScaler64'){Split-Path -Parent $runtime}else{$runtime}
 return [pscustomobject]@{runtime=$runtime;game=$game;exe=$exe}
}
function Get-Int4Processes {
 if([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT){throw 'Bu kurucu Windows üzerinde çalıştırılmalıdır.'}
 try{Get-CimInstance -ClassName Win32_Process -Property Name,ExecutablePath,ProcessId -ErrorAction Stop}catch{throw 'Çalışan oyun süreçleri doğrulanamadı. Oyunu ve OptiScalerDx9Host.exe sürecini kapatıp yeniden deneyin.'}
}
function Assert-Int4Closed($Location){
 $names=@{'OptiScalerDx9Host.exe'=$true}
 if($Location.exe){$names[[IO.Path]::GetFileName($Location.exe)]=$true}
 foreach($e in Get-ChildItem -LiteralPath $Location.game -Filter '*.exe' -File){$names[$e.Name]=$true}
 foreach($p in @(Get-Int4Processes)){
  if($p.ExecutablePath){if(Int4-Inside ([IO.Path]::GetFullPath($p.ExecutablePath)) $Location.game){throw "Önce oyunu ve yardımcı süreci kapatın: $($p.Name)"}}
  elseif($names.ContainsKey([string]$p.Name)){throw "Çalışan sürecin konumu doğrulanamadı; önce kapatın: $($p.Name)"}
 }
}
function Assert-Int4Package([string]$Package,[string]$ManifestSha256){
 if($ManifestSha256 -cnotmatch '^[0-9a-f]{64}$'){throw 'Bu kaynak dosyası dağıtım paketi değil. Hazırlanmış INT4 ek paketini kullanın.'}
 $manifest=Int4-Path $Package 'manifest.json'
 if((Int4-Hash $manifest) -cne $ManifestSha256){throw 'INT4 paketinin doğrulama listesi değişmiş. Arşivi yeniden çıkarın.'}
 $m=Int4-ReadJson $manifest
 if($m -isnot [pscustomobject] -or -not $m.PSObject.Properties['schema'] -or -not $m.PSObject.Properties['files'] -or ($m.schema -isnot [int] -and $m.schema -isnot [long]) -or $m.schema -ne 1 -or $m.files -isnot [Array] -or $m.files.Count -ne 559){throw 'INT4 paketinin dosya listesi geçersiz.'}
 $seen=@{};$counts=@{int4=0;aco=0;alias=0;tool=0};$rows=@()
 foreach($r in $m.files){
  foreach($key in @('path','bytes','sha256')){if(-not $r.PSObject.Properties[$key]){throw 'INT4 paketinin dosya kaydı eksik.'}}
  if($r.path -isnot [string] -or $r.sha256 -isnot [string] -or $r.sha256 -cnotmatch '^[0-9a-f]{64}$' -or ($r.bytes -isnot [int] -and $r.bytes -isnot [long]) -or $r.bytes -le 0 -or $r.bytes -gt 268435456 -or $seen.ContainsKey($r.path)){throw 'INT4 paketinde geçersiz veya yinelenen dosya kaydı var.'}
  Int4-Relative $r.path;$seen[$r.path]=$true
  if($r.path -cmatch '^payload/dlssnr-amd/int4/.+\.(?:bin|iu4|spv|txt)$'){$counts.int4++}
  elseif($r.path -cmatch '^payload/dlssnr-amd/aco/int4/.+\.(?:nrp|iu4|spv|txt)$'){$counts.aco++}
  elseif($r.path -ceq 'payload/dlssnr-amd/aco/shell-aliases.txt'){$counts.alias++}
  elseif($r.path -ceq 'tools/dlssnr-int4-weights.exe'){$counts.tool++;if($r.bytes -ne 3712405 -or $r.sha256 -cne '4bb465b5c4faee4063ddaae69b9006eb6c6609c6f3c2cc865668f85e9ee71580'){throw 'INT4 dönüştürücüsünün kimliği beklenen sürümle eşleşmiyor.'}}
  else{throw "INT4 ek paketine ait olmayan dosya yolu: $($r.path)"}
  $path=Int4-Path $Package $r.path
  if(-not(Test-Path -LiteralPath $path -PathType Leaf) -or (Get-Item -LiteralPath $path).Length -ne $r.bytes -or (Int4-Hash $path) -cne $r.sha256){throw "INT4 paket dosyası eksik veya bozuk: $($r.path)"}
  $rows+=$r
 }
 if($counts.int4 -ne 381 -or $counts.aco -ne 176 -or $counts.alias -ne 1 -or $counts.tool -ne 1){throw 'INT4 paketinde gerekli model yardımcı verileri veya shader grubu eksik.'}
 return ,$rows
}
function Assert-Int4Base([string]$Runtime){
 $mochi=Int4-Path $Runtime 'MochizukiNrRuntime.dll'
 if(-not(Test-Path -LiteralPath $mochi -PathType Leaf) -or (Get-Item -LiteralPath $mochi).Length -le 0){throw 'MochizukiNrRuntime.dll bulunamadı veya boş. Önce mevcut Mochi çalışma zamanını tamamlayın.'}
 foreach($rel in @('dlssnr-amd/aco/records','dlssnr-amd/aco/shaders','dlssnr-amd/shaders','dlssnr-amd/shaders/temporal')){
  $p=Int4-Path $Runtime $rel
  if(-not(Test-Path -LiteralPath $p -PathType Container) -or -not @(Get-ChildItem -LiteralPath $p -Recurse -File|Select-Object -First 1).Count){throw "Temel Mochi/ACO dosyaları eksik: $rel. Önce mevcut Mochi paketinin temel dosyalarını tamamlayın."}
 }
 $classic=Int4-Path $Runtime 'dlssnr-amd/dlssnr.bin'
 if(-not(Test-Path -LiteralPath $classic -PathType Leaf) -or (Get-Item -LiteralPath $classic).Length -ne 147756560 -or (Int4-Hash $classic) -cne '2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd'){throw 'Doğrulanmış 310.8 modeli bulunamadı: dlssnr-amd\dlssnr.bin. INT4 için bu eski model gerekir; FP8 küçük model onun yerine kullanılamaz.'}
 return $classic
}
function Invoke-Int4Generator([string]$Tool,[string]$Classic,[string]$Data,[string]$Output){
 & $Tool $Classic $Data $Output | Out-Host
 if($LASTEXITCODE -ne 0){throw "INT4 dönüştürücüsü başarısız oldu (çıkış kodu $LASTEXITCODE). Oyun dosyaları değiştirilmedi."}
}
function Merge-Int4Aliases([string]$Existing,[string]$Required,[string]$Output){
 $encoding=[Text.Encoding]::GetEncoding(28591);$text=if(Test-Path -LiteralPath $Existing -PathType Leaf){$encoding.GetString([IO.File]::ReadAllBytes($Existing))}else{''}
 if($text.StartsWith([string][char]255+[char]254) -or $text.StartsWith([string][char]254+[char]255)){throw 'ACO alias dosyasının UTF-16 biçimi desteklenmiyor.'}
 $known=New-Object 'System.Collections.Generic.Dictionary[string,string]' ([StringComparer]::Ordinal);$ordered=New-Object 'System.Collections.Generic.List[string]';$canonical=$false;$parse=$text
 if($parse.StartsWith([string][char]239+[char]187+[char]191)){$parse=$parse.Substring(3);$canonical=$true}
 foreach($line in ($parse -split '\r?\n')){
  $line=$line.Trim();if(-not $line){continue};if($line.StartsWith('#') -or $line.StartsWith(';')){$canonical=$true;continue}
  if($line -notmatch '^(\S+)\s+(\S+)(?:\s+[#;].*)?$'){throw 'Mevcut ACO alias dosyasında okunamayan eşleştirme var.'}
  $key=$Matches[1];$value=$Matches[2]
  if($key.Length -gt 127 -or $value.Length -gt 127){throw 'ACO alias eşleştirmesindeki ad çalışma zamanı sınırını aşıyor.'}
  if($line -match '\s+[#;]'){$canonical=$true}
  if($known.ContainsKey($key)){if($known[$key] -cne $value){throw "ACO alias eşleştirmesi çakışıyor: $key"}}
  else{$known[$key]=$value;$ordered.Add($key)}
 }
 $nl=if($text.Contains("`r`n")){"`r`n"}else{"`n"}
 # ConfigureAco uses fscanf("%127s %127s"), not a comment-aware parser.
 # Canonicalize comments/BOM only; the transaction keeps all original bytes.
 if($canonical){$text='';foreach($key in $ordered){$text+="$key $($known[$key])$nl"}}
 foreach($line in [IO.File]::ReadAllLines($Required)){
  $line=$line.Trim();if(-not $line -or $line.StartsWith('#')){continue}
  if($line -notmatch '^(\S+)\s+(\S+)$'){throw 'Paketteki ACO alias eşleştirmesi geçersiz.'};$key=$Matches[1];$value=$Matches[2]
  if($known.ContainsKey($key)){if($known[$key] -cne $value){throw "ACO alias eşleştirmesi çakışıyor: $key"};continue}
  if($text -and -not $text.EndsWith("`n")){$text+=$nl};$text+="$key $value$nl";$known[$key]=$value
 }
 [IO.File]::WriteAllBytes($Output,$encoding.GetBytes($text))
}
function Assert-Int4AssetRows($Rows){
 if($Rows -isnot [Array] -or $Rows.Count -gt 4096){throw 'Mevcut h024-assets.json dosya listesi geçersiz.'};$seen=@{}
 foreach($r in $Rows){
  foreach($key in @('path','bytes','sha256')){if(-not $r.PSObject.Properties[$key]){throw 'Mevcut h024-assets.json dosya kaydı eksik.'}}
  if($r.path -isnot [string] -or $r.sha256 -isnot [string] -or $r.sha256 -notmatch '^[0-9a-fA-F]{64}$' -or ($r.bytes -isnot [int] -and $r.bytes -isnot [long]) -or $r.bytes -le 0 -or $r.bytes -gt 1099511627776 -or $seen.ContainsKey($r.path)){throw 'Mevcut h024-assets.json dosya kaydı geçersiz veya yinelenmiş.'}
  Int4-Relative $r.path;$seen[$r.path]=$true
 }
}
function Update-Int4AssetReceipt([string]$Runtime,[string]$Desired,$PayloadRows){
 $old=Int4-Path $Runtime 'OptiScaler/h024-assets.json';if(-not(Test-Path -LiteralPath $old)){return $false}
 $m=Int4-ReadJson $old
 foreach($key in @('schema','release','runtime_files','model_files')){if(-not $m.PSObject.Properties[$key]){throw 'Mevcut h024-assets.json kayıt biçimi eksik.'}}
 if(($m.schema -isnot [int] -and $m.schema -isnot [long]) -or $m.schema -ne 1 -or $m.release -cne 'H024'){throw 'Mevcut h024-assets.json kayıt sürümü desteklenmiyor.'}
 Assert-Int4AssetRows $m.runtime_files;Assert-Int4AssetRows $m.model_files
 $updates=@{};foreach($r in $PayloadRows){$path=$r.path.Substring(8);$f=Int4-Path $Desired $path;$updates[$path]=[pscustomobject]@{path=$path;bytes=(Get-Item -LiteralPath $f).Length;sha256=(Int4-Hash $f)}}
 $runtimeRows=@();foreach($r in $m.runtime_files){if($updates.ContainsKey($r.path)){$runtimeRows+=$updates[$r.path];$updates.Remove($r.path)}else{$runtimeRows+=$r}};foreach($key in @($updates.Keys|Sort-Object)){$runtimeRows+=$updates[$key]}
 $modelUpdates=@{};foreach($name in @('dlssnr.bin','dlssnr-int4.bin')){$path='dlssnr-amd/'+$name;$f=if($name -eq 'dlssnr.bin'){Int4-Path $Runtime $path}else{Int4-Path $Desired $path};$modelUpdates[$path]=[pscustomobject]@{path=$path;bytes=(Get-Item -LiteralPath $f).Length;sha256=(Int4-Hash $f)}}
 $modelRows=@();foreach($r in $m.model_files){if($modelUpdates.ContainsKey($r.path)){$modelRows+=$modelUpdates[$r.path];$modelUpdates.Remove($r.path)}else{$modelRows+=$r}};foreach($key in @($modelUpdates.Keys|Sort-Object)){$modelRows+=$modelUpdates[$key]}
 $m.runtime_files=@($runtimeRows);$m.model_files=@($modelRows);Assert-Int4AssetRows $m.runtime_files;Assert-Int4AssetRows $m.model_files
 $out=Int4-Path $Desired 'OptiScaler/h024-assets.json';Write-Int4Json $out $m
 if((Get-Item -LiteralPath $out).Length -gt 2097152){throw 'Güncellenmiş h024-assets.json kayıt dosyası çalışma zamanı sınırını aşıyor.'}
 return $true
}
function Set-Int4File([string]$From,[string]$To){
 $toPath=Int4-Plain $To
 if(-not $From){if(Test-Path -LiteralPath $toPath){if(-not(Test-Path -LiteralPath $toPath -PathType Leaf)){throw "Dosya yerine klasör bulundu: $toPath"};Remove-Item -LiteralPath $toPath -Force};return}
 $fromPath=Int4-Plain $From;$parent=Split-Path -Parent $toPath;[IO.Directory]::CreateDirectory($parent)|Out-Null
 $temp=Join-Path $parent ('.int4-'+[guid]::NewGuid().ToString('N')+'.tmp')
 try{[IO.File]::Copy($fromPath,$temp,$false);if(Test-Path -LiteralPath $toPath){[IO.File]::Replace($temp,$toPath,[NullString]::Value)}else{[IO.File]::Move($temp,$toPath)}}finally{if(Test-Path -LiteralPath $temp){Remove-Item -LiteralPath $temp -Force}}
}
function Get-Int4CreatedDirs([string]$Runtime,$Rows){
 $dirs=@{}
 foreach($r in $Rows){if($r.kind -ne 'file'){continue};$p=Split-Path -Parent (Int4-Path $Runtime $r.path)
  while(-not $p.Equals($Runtime,[StringComparison]::OrdinalIgnoreCase)){
   if(Test-Path -LiteralPath $p){if(-not(Test-Path -LiteralPath $p -PathType Container)){throw "Klasör yerine dosya var: $p"};break}
   $dirs[$p.Substring($Runtime.Length+1).Replace('\','/')]=$true;$p=Split-Path -Parent $p
  }
 }
 return ,@($dirs.Keys|Sort-Object)
}
function Remove-Int4EmptyDirs([string]$Runtime,$Dirs,$Rows){
 foreach($rel in @($Dirs|Sort-Object Length -Descending)){
  Int4-Relative $rel;$owned=$false;foreach($r in $Rows){if($r.path.StartsWith($rel+'/',[StringComparison]::Ordinal)){$owned=$true;break}};if(-not $owned){throw 'INT4 işlem kaydında yönetilmeyen klasör yolu var.'}
  $p=Int4-Path $Runtime $rel;if(Test-Path -LiteralPath $p -PathType Container){if(@(Get-ChildItem -LiteralPath $p -Force).Count -eq 0){[IO.Directory]::Delete($p)}}
 }
}
function Read-Int4State([string]$History,[string]$Runtime){
 $p=Int4-Path $History 'state.json';if(-not(Test-Path -LiteralPath $p)){return $null}
 $s=Int4-ReadJson $p
 foreach($key in @('schema','runtime','status')){if(-not $s.PSObject.Properties[$key]){throw 'INT4 kurulum geçmişi geçersiz.'}}
 if($s.schema -ne 1 -or $s.runtime -isnot [string] -or -not $s.runtime.Equals($Runtime,[StringComparison]::OrdinalIgnoreCase) -or $s.status -cnotin @('installed','removed')){throw 'INT4 kurulum geçmişi bu çalışma klasörüyle eşleşmiyor.'}
 if($s.status -eq 'installed'){foreach($key in @('baseline','baseline_sha256','files')){if(-not $s.PSObject.Properties[$key]){throw 'INT4 ilk yedek kaydı eksik.'}};Assert-Int4Records $s.files;if($s.baseline -cnotmatch '^[0-9a-f]{32}$' -or $s.baseline_sha256 -cnotmatch '^[0-9a-f]{64}$'){throw 'INT4 ilk yedek kimliği geçersiz.'}}
 return $s
}
function Read-Int4Snapshot([string]$History,[string]$Id,[string]$Sha,[string]$Runtime){
 if($Id -cnotmatch '^[0-9a-f]{32}$' -or $Sha -cnotmatch '^[0-9a-f]{64}$'){throw 'INT4 yedek kimliği geçersiz.'}
 $op=Int4-Path $History ('operations/'+$Id);$file=Int4-Path $op 'before.json'
 if((Int4-Hash $file) -cne $Sha){throw 'INT4 yedek dosya listesi değişmiş.'};$s=Int4-ReadJson $file
 if($s.schema -ne 1 -or $s.runtime -isnot [string] -or -not $s.runtime.Equals($Runtime,[StringComparison]::OrdinalIgnoreCase)){throw 'INT4 yedek kaydı bu çalışma klasörüyle eşleşmiyor.'};Assert-Int4Records $s.files
 foreach($r in $s.files){if($r.kind -eq 'file'){$actual=Get-Int4Record (Join-Path $op 'before') $r.path;if(-not(Test-Int4Same $actual $r)){throw "INT4 yedek dosyası eksik veya değişmiş: $($r.path)"}}}
 return [pscustomobject]@{directory=$op;record=$s}
}
function Restore-Int4Pending([string]$History,[string]$Runtime){
 $pendingPath=Int4-Path $History 'pending.json';if(-not(Test-Path -LiteralPath $pendingPath)){return $false}
 $pending=Int4-ReadJson $pendingPath
 if($pending.schema -ne 1 -or $pending.operation -cnotmatch '^[0-9a-f]{32}$' -or $pending.plan_sha256 -cnotmatch '^[0-9a-f]{64}$'){throw 'Yarım kalan INT4 işleminin kaydı geçersiz.'}
 $op=Int4-Path $History ('operations/'+$pending.operation);$planFile=Int4-Path $op 'plan.json'
 if((Int4-Hash $planFile) -cne $pending.plan_sha256){throw 'Yarım kalan INT4 işleminin planı değişmiş.'};$plan=Int4-ReadJson $planFile
 if($plan.schema -ne 1 -or $plan.runtime -isnot [string] -or -not $plan.runtime.Equals($Runtime,[StringComparison]::OrdinalIgnoreCase)){throw 'Yarım kalan INT4 işlemi bu klasöre ait değil.'};Assert-Int4Records $plan.after
 $snapshot=Read-Int4Snapshot $History $pending.operation $plan.before_sha256 $Runtime;$before=$snapshot.record.files
 if((($before.path|Sort-Object) -join "`n") -cne (($plan.after.path|Sort-Object) -join "`n")){throw 'INT4 kurtarma planındaki dosya kümeleri eşleşmiyor.'}
 $after=@{};foreach($r in $plan.after){$after[$r.path]=$r}
 foreach($r in $before){$actual=Get-Int4Record $Runtime $r.path;if(-not(Test-Int4Same $actual $r) -and -not(Test-Int4Same $actual $after[$r.path])){throw "Yarım kalan INT4 işleminden sonra dosya değişmiş; otomatik geri alma durdu: $($r.path)"}}
 foreach($r in $before){$source=if($r.kind -eq 'file'){Int4-Path (Join-Path $op 'before') $r.path}else{''};Set-Int4File $source (Int4-Path $Runtime $r.path)}
 Assert-Int4Current $Runtime $before
 $statePath=Int4-Path $History 'state.json';if($null -ne $plan.prior_state){Write-Int4Json $statePath $plan.prior_state}elseif(Test-Path -LiteralPath $statePath){Remove-Item -LiteralPath $statePath -Force}
 Remove-Int4EmptyDirs $Runtime $snapshot.record.created_dirs $plan.after
 Remove-Item -LiteralPath $pendingPath -Force
 return $true
}
function Invoke-Int4Commit([string]$History,$Location,[string]$Desired,$After,$State,[string]$ManifestSha256,[ValidateSet('install','undo')][string]$Kind,$Baseline=$null,$ExpectedCurrent=$null){
 $runtime=$Location.runtime;$id=[guid]::NewGuid().ToString('N');$op=Int4-Path $History ('operations/'+$id);[IO.Directory]::CreateDirectory((Join-Path $op 'before'))|Out-Null
 $before=@();foreach($r in $After){$record=Get-Int4Record $runtime $r.path;$before+=$record;if($record.kind -eq 'file'){Set-Int4File (Int4-Path $runtime $r.path) (Int4-Path (Join-Path $op 'before') $r.path)}}
 $created=Get-Int4CreatedDirs $runtime $After;$snapshot=[ordered]@{schema=1;runtime=$runtime;files=$before;created_dirs=$created}
 $snapshotFile=Join-Path $op 'before.json';Write-Int4Json $snapshotFile $snapshot;$snapshotSha=Int4-Hash $snapshotFile
 [void](Read-Int4Snapshot $History $id $snapshotSha $runtime)
 if($Kind -eq 'install'){
  $baselineId=if($State -and $State.status -eq 'installed'){$State.baseline}else{$id};$baselineSha=if($State -and $State.status -eq 'installed'){$State.baseline_sha256}else{$snapshotSha}
  $next=[ordered]@{schema=1;runtime=$runtime;status='installed';baseline=$baselineId;baseline_sha256=$baselineSha;manifest_sha256=$ManifestSha256;files=$After;updated_utc=[DateTime]::UtcNow.ToString('o')}
 }else{$next=[ordered]@{schema=1;runtime=$runtime;status='removed';updated_utc=[DateTime]::UtcNow.ToString('o')}}
 $plan=[ordered]@{schema=1;runtime=$runtime;kind=$Kind;before_sha256=$snapshotSha;after=$After;prior_state=$State;next_state=$next}
 $planFile=Join-Path $op 'plan.json';Write-Int4Json $planFile $plan
 if($null -ne $ExpectedCurrent){Assert-Int4Current $runtime $ExpectedCurrent}
 Assert-Int4Current $runtime $before;Assert-Int4Current $Desired $After;Assert-Int4Closed $Location
 $pending=Join-Path $History 'pending.json';Write-Int4Json $pending ([ordered]@{schema=1;operation=$id;plan_sha256=(Int4-Hash $planFile)})
 try{
  foreach($r in $After){$current=Get-Int4Record $runtime $r.path;if(Test-Int4Same $current $r){continue};$from=if($r.kind -eq 'file'){Int4-Path $Desired $r.path}else{''};Set-Int4File $from (Int4-Path $runtime $r.path)}
  Assert-Int4Current $runtime $After
  Write-Int4Json (Join-Path $History 'state.json') $next
  if($Kind -eq 'undo' -and $Baseline){Remove-Int4EmptyDirs $runtime $Baseline.record.created_dirs $After}
  Remove-Item -LiteralPath $pending -Force
 }catch{
  $original=$_.Exception.Message
  try{[void](Restore-Int4Pending $History $runtime)}catch{throw "$original Geri alma tamamlanamadı: $($_.Exception.Message). Yedek korunuyor; kurucuyu yeniden çalıştırın."}
  throw $original
 }
}
function Get-Int4AcoSetting([string]$Runtime){
 $section='';$value=$true
 foreach($line in [IO.File]::ReadAllLines((Int4-Path $Runtime 'OptiScaler.ini'))){if($line -match '^\s*\[([^]]+)\]'){$section=$Matches[1].Trim()}elseif($section -ieq 'DlssNr' -and $line -match '^\s*MochizukiAco\s*=\s*([^;#]*?)\s*(?:[;#].*)?$'){$value=$Matches[1].Trim() -notmatch '^(false|0|no|off)$'}}
 return $value
}
function Invoke-Int4Addon {
 [CmdletBinding()]param([Parameter(Mandatory=$true)][string]$Package,[Parameter(Mandatory=$true)][string]$Target,[Parameter(Mandatory=$true)][string]$ManifestSha256,[ValidateSet('install','undo','recover')][string]$Action='install',[switch]$RuntimeDirectory)
 $ErrorActionPreference='Stop';$packageRoot=Int4-Plain $Package;$location=Get-Int4Runtime $Target -Exact:$RuntimeDirectory;$runtime=$location.runtime
 if(Int4-Inside $packageRoot $runtime){throw 'INT4 ek paketini oyun klasörünün dışında ayrı bir klasöre çıkarın.'}
 # Share the full installer's per-game mutex so an asset commit cannot race it.
 $sha=[Security.Cryptography.SHA256]::Create();try{$lockId=[BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($location.game.ToUpperInvariant()))).Replace('-','')}finally{$sha.Dispose()}
 $mutex=New-Object Threading.Mutex($false,('Local\LemmylevniH024-'+$lockId));$owned=$false;$temporary='';$classicHandle=$null
 try{
  try{$owned=$mutex.WaitOne(0)}catch [Threading.AbandonedMutexException]{$owned=$true};if(-not $owned){throw 'Bu oyun için başka bir kurulum işlemi çalışıyor. Bitmesini bekleyin.'}
  Assert-Int4Closed $location;$history=Int4-Path $runtime 'lemmylevni-int4-history';$recovered=Restore-Int4Pending $history $runtime
  if($Action -eq 'recover'){return [pscustomobject]@{status=$(if($recovered){'recovered'}else{'unchanged'});runtime=$runtime}}
  $state=Read-Int4State $history $runtime
  if($Action -eq 'undo'){
   if(-not $state -or $state.status -ne 'installed'){throw 'Geri alınabilecek etkin INT4 ek kurulumu bulunamadı.'}
   Assert-Int4Current $runtime $state.files -AllowMissing;$undoBefore=@();foreach($r in $state.files){$undoBefore+=Get-Int4Record $runtime $r.path};$baseline=Read-Int4Snapshot $history $state.baseline $state.baseline_sha256 $runtime
   if((($state.files.path|Sort-Object) -join "`n") -cne (($baseline.record.files.path|Sort-Object) -join "`n")){throw 'INT4 ilk yedeği ile etkin dosya kümesi eşleşmiyor.'}
   Invoke-Int4Commit $history $location (Join-Path $baseline.directory 'before') $baseline.record.files $state $ManifestSha256 undo $baseline $undoBefore
   return [pscustomobject]@{status='removed';runtime=$runtime}
  }
  $rows=Assert-Int4Package $packageRoot $ManifestSha256;$classic=Assert-Int4Base $runtime
  # Keep the validated model stable through conversion, receipt generation and
  # commit, including the branch that reuses an existing INT4 model.
  $classicHandle=[IO.File]::Open($classic,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
  if($classicHandle.Length -ne 147756560 -or (Int4-Hash $classic) -cne '2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd'){throw '310.8 modeli hazırlık sırasında değişti.'}
  $metadataBefore=@((Get-Int4Record $runtime 'dlssnr-amd/aco/shell-aliases.txt'),(Get-Int4Record $runtime 'OptiScaler/h024-assets.json'))
  if($state -and $state.status -eq 'installed'){Assert-Int4Current $runtime $state.files -AllowMissing;[void](Read-Int4Snapshot $history $state.baseline $state.baseline_sha256 $runtime)}
  $temporary=Join-Path ([IO.Path]::GetTempPath()) ('lemmylevni-int4-'+[guid]::NewGuid().ToString('N'));[IO.Directory]::CreateDirectory($temporary)|Out-Null
  $desired=Join-Path $temporary 'desired';[IO.Directory]::CreateDirectory($desired)|Out-Null;$payload=@($rows|Where-Object {$_.path.StartsWith('payload/',[StringComparison]::Ordinal)})
  foreach($r in $rows){$dest=if($r.path.StartsWith('payload/',[StringComparison]::Ordinal)){Int4-Path $desired $r.path.Substring(8)}else{Int4-Path $temporary $r.path};Set-Int4File (Int4-Path $packageRoot $r.path) $dest;if((Get-Item -LiteralPath $dest).Length -ne $r.bytes -or (Int4-Hash $dest) -cne $r.sha256){throw "Geçici INT4 dosyası doğrulanamadı: $($r.path)"}}
  $aliases=Int4-Path $desired 'dlssnr-amd/aco/shell-aliases.txt';Merge-Int4Aliases (Int4-Path $runtime 'dlssnr-amd/aco/shell-aliases.txt') $aliases (Join-Path $temporary 'merged-aliases.txt');Set-Int4File (Join-Path $temporary 'merged-aliases.txt') $aliases
  $derived=Int4-Path $desired 'dlssnr-amd/dlssnr-int4.bin';$existing=Int4-Path $runtime 'dlssnr-amd/dlssnr-int4.bin'
  if((Test-Path -LiteralPath $existing -PathType Leaf) -and (Get-Item -LiteralPath $existing).Length -gt 0 -and (Int4-Hash $existing) -ceq '22a0e2d3db1c2101a67e0d9aad066e0916afbc32cba47820f5ad24d46602319c'){Set-Int4File $existing $derived}
  else{Write-Host '310.8 modelinden INT4 ağırlıkları hazırlanıyor...';Invoke-Int4Generator (Int4-Path $temporary 'tools/dlssnr-int4-weights.exe') $classic (Int4-Path $desired 'dlssnr-amd/int4') $derived}
  if(-not(Test-Path -LiteralPath $derived -PathType Leaf) -or (Get-Item -LiteralPath $derived).Length -le 0 -or (Int4-Hash $derived) -cne '22a0e2d3db1c2101a67e0d9aad066e0916afbc32cba47820f5ad24d46602319c'){throw 'Üretilen INT4 modeli doğrulanamadı. Oyun dosyaları değiştirilmedi.'}
  $receiptUpdated=Update-Int4AssetReceipt $runtime $desired $payload
  $paths=@($payload|ForEach-Object {$_.path.Substring(8)})+@('dlssnr-amd/dlssnr-int4.bin','OptiScaler/h024-assets.json');$after=@();foreach($path in @($paths|Sort-Object)){$after+=Get-Int4Record $desired $path};Assert-Int4Records $after
  if($state -and $state.status -eq 'installed'){
   if((($after.path|Sort-Object) -join "`n") -cne (($state.files.path|Sort-Object) -join "`n")){throw 'Bu INT4 paketi mevcut ek kurulumun dosya kümesiyle eşleşmiyor. Önce önceki ek kurulumu geri alın.'}
   $same=$true;foreach($r in $after){if(-not(Test-Int4Same (Get-Int4Record $runtime $r.path) $r)){$same=$false;break}}
   if($same){return [pscustomobject]@{status='unchanged';runtime=$runtime;aco_enabled=(Get-Int4AcoSetting $runtime);receipt_updated=$receiptUpdated}}
  }
  Assert-Int4Current $runtime $metadataBefore
  Invoke-Int4Commit $history $location $desired $after $state $ManifestSha256 install -ExpectedCurrent $metadataBefore
  return [pscustomobject]@{status='installed';runtime=$runtime;aco_enabled=(Get-Int4AcoSetting $runtime);receipt_updated=$receiptUpdated}
 }finally{
  try{if($temporary -and (Test-Path -LiteralPath $temporary)){Remove-Item -LiteralPath $temporary -Recurse -Force}}
  finally{if($null -ne $classicHandle){$classicHandle.Dispose()};try{if($owned){$mutex.ReleaseMutex()}}finally{$mutex.Dispose()}}
 }
}
