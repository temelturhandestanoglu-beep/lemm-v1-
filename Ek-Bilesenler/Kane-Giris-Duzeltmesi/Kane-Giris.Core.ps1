Set-StrictMode -Version 2
$script:KaneSha='5e4a5402c670d1e088ff9e96c44d0fba44b828b9b57af69f8fc88f4150e2c390'
function Kane-NoLinks([string]$Path){
 $p=[IO.Path]::GetFullPath($Path)
 while($p){
  if(Test-Path -LiteralPath $p){
   $item=Get-Item -LiteralPath $p -Force
   if(($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0){throw 'Bağlantı veya yönlendirilmiş klasör kullanılamaz.'}
  }
  $parent=[IO.Path]::GetDirectoryName($p);if($parent -eq $p){break};$p=$parent
 }
}
function Kane-Hash([string]$Path){
 Kane-NoLinks $Path
 if(-not (Test-Path -LiteralPath $Path -PathType Leaf)){throw 'Beklenen dosya bulunamadı.'}
 return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}
function Kane-Target([string]$Path){
 $p=[IO.Path]::GetFullPath($Path);Kane-NoLinks $p
 if([IO.Path]::GetExtension($p) -ine '.exe' -or -not (Test-Path -LiteralPath $p -PathType Leaf)){throw 'İlk Kane & Lynch oyununun EXE dosyasını seçin.'}
 $dir=[IO.Path]::GetDirectoryName($p)
 if($env:WINDIR){$win=[IO.Path]::GetFullPath($env:WINDIR).TrimEnd('\','/');if($dir -ieq $win -or $dir.StartsWith($win+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)){throw 'Windows klasörüne kurulum yapılamaz.'}}
 $f=[IO.File]::OpenRead($p)
 try{
  $b=New-Object byte[] 64
  if($f.Read($b,0,64) -ne 64 -or $b[0] -ne 77 -or $b[1] -ne 90){throw 'Geçerli bir oyun EXE dosyası seçin.'}
  $offset=[BitConverter]::ToInt32($b,60)
  if($offset -lt 64 -or $offset -gt ($f.Length-24)){throw 'EXE başlığı geçersiz.'}
  $null=$f.Seek($offset,[IO.SeekOrigin]::Begin);$h=New-Object byte[] 24
  if($f.Read($h,0,24) -ne 24 -or [BitConverter]::ToUInt32($h,0) -ne 17744 -or [BitConverter]::ToUInt16($h,4) -ne 332){throw 'Bu bileşen yalnız 32 bit ilk Kane & Lynch oyunu içindir.'}
  $flags=[BitConverter]::ToUInt16($h,22)
  if(($flags -band 2) -eq 0 -or ($flags -band 8192) -ne 0){throw 'Seçilen dosya oyun EXE dosyası değil.'}
 }finally{$f.Dispose()}
 return $p
}
function Kane-WriteNew([string]$Path,[byte[]]$Bytes){
 $f=[IO.File]::Open($Path,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
 try{$f.Write($Bytes,0,$Bytes.Length);$f.Flush($true)}finally{$f.Dispose()}
}
function Kane-ReadReceipt([string]$State,[string]$Exe){
 Kane-NoLinks $State
 foreach($item in Get-ChildItem -LiteralPath $State -Force){
  Kane-NoLinks $item.FullName
  if($item.PSIsContainer -or $item.Name -cnotin @('receipt.json','dinput8.stage')){throw 'Bileşen kayıt klasöründe tanınmayan dosya var; hiçbir dosya silinmedi.'}
 }
 $p=Join-Path $State 'receipt.json'
 if(-not (Test-Path -LiteralPath $p -PathType Leaf) -or (Get-Item -LiteralPath $p).Length -gt 4096){throw 'Kurulum kaydı eksik veya geçersiz. Mevcut dosyalara dokunulmadı.'}
 try{
  $j=[IO.File]::ReadAllText($p)|ConvertFrom-Json
  if($j.schema -ne 1 -or $j.product -cne 'Lemmylevni-Kane-Input' -or $j.file -cne 'dinput8.dll' -or $j.sha256 -cne $script:KaneSha -or $j.exe -cne [IO.Path]::GetFileName($Exe)){throw 'invalid'}
 }catch{throw 'Kurulum kaydı bu bileşen ve oyunla eşleşmiyor. Mevcut dosyalara dokunulmadı.'}
}
function Invoke-KaneInput {
 param([string]$OyunExe,[string]$Payload,[ValidateSet('Kur','GeriAl')][string]$Islem,[bool]$KlavyeFareOnayi)
 if($Islem -eq 'Kur' -and -not $KlavyeFareOnayi){throw 'İlk oyun ve klavye/fare kullanımı açıkça seçilmelidir.'}
 $exe=Kane-Target $OyunExe;$dir=[IO.Path]::GetDirectoryName($exe)
 $dest=Join-Path $dir 'dinput8.dll';$state=Join-Path $dir '.lemmylevni-kane-input'
 $stage=Join-Path $state 'dinput8.stage';$receipt=Join-Path $state 'receipt.json';$lockPath=Join-Path $dir '.lemmylevni-kane-input.lock'
 foreach($p in @($dest,$state,$lockPath)){Kane-NoLinks $p}
 if($Islem -eq 'Kur' -and (Kane-Hash $Payload) -cne $script:KaneSha){throw 'Paket dinput8.dll doğrulaması başarısız; kurulum yapılmadı.'}
 try{$lock=New-Object IO.FileStream($lockPath,[IO.FileMode]::CreateNew,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None,4096,[IO.FileOptions]::DeleteOnClose)}catch{throw 'Başka bir Kane giriş işlemi açık veya kilit dosyası var. Oyun ve diğer kurucuları kapatın.'}
 try{
  if(Test-Path -LiteralPath $state){
   Kane-ReadReceipt $state $exe
   foreach($p in @($dest,$stage)){if((Test-Path -LiteralPath $p) -and (Kane-Hash $p) -cne $script:KaneSha){throw 'Kurulumdan sonra değişmiş dosya bulundu. Dosyanız korunuyor; işlem yapılmadı.'}}
  }else{
   if(Test-Path -LiteralPath $dest){throw 'Oyunda zaten dinput8.dll var. Üzerine yazılmadı; diğer giriş modu/ASI yükleyicisiyle otomatik birleştirme yapılmaz.'}
   if($Islem -eq 'GeriAl'){Write-Host 'Bu oyun için kaldırılacak Kane giriş bileşeni yok.';return}
   [IO.Directory]::CreateDirectory($state)|Out-Null
   $j=@{schema=1;product='Lemmylevni-Kane-Input';file='dinput8.dll';sha256=$script:KaneSha;exe=[IO.Path]::GetFileName($exe);exe_sha256=(Kane-Hash $exe);phase='prepared'}|ConvertTo-Json
   Kane-WriteNew $receipt ([Text.Encoding]::UTF8.GetBytes($j))
  }
  if($Islem -eq 'GeriAl'){
   foreach($p in @($dest,$stage)){if(Test-Path -LiteralPath $p){[IO.File]::Delete($p)}}
   [IO.File]::Delete($receipt);[IO.Directory]::Delete($state,$false)
   Write-Host 'Kane giriş bileşeni geri alındı. Oyun ayarları değiştirilmedi.';return
  }
  if(Test-Path -LiteralPath $dest){Write-Host 'Aynı Kane giriş bileşeni zaten kurulu.';return}
  if(-not (Test-Path -LiteralPath $stage)){Kane-WriteNew $stage ([IO.File]::ReadAllBytes($Payload))}
  if((Kane-Hash $stage) -cne $script:KaneSha){throw 'Hazırlanan DLL doğrulanamadı. GERI-AL.cmd ile kayıt durumunu kontrol edin.'}
  # The two-argument Move never overwrites an existing destination.
  [IO.File]::Move($stage,$dest)
  Write-Host 'Kane giriş bileşeni kuruldu. Takılmanın giderilip giderilmediği oyunda karşılaştırılmalıdır.'
 }finally{$lock.Dispose()}
}
