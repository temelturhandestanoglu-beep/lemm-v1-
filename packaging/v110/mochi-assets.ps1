# Mochi 0.1.0 model preparation. Loaded after the unchanged H024 helpers.
# Reads NVIDIA's verified local weight data; never loads that DLL or fetches anything.
function Get-Mochi110Pins {
 return [ordered]@{
  'dlssnr-amd/CC_SILVER_AARDWOLD.bin'='2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd'
  'dlssnr-amd/CC_SMALL_FP8.bin'='7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33'
  'dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED.bin'='6503c904f37f3081186078df68ccca766b5dc73fbab47771414af7f4ce6fba6e'
  'dlssnr-amd/CC_SMALL_FP8_OPTIMIZED.bin'='af5190597f1b5765d19b5d5881e23d3727ba0e0e2a0217d84778d90b932ac4f4'
  'dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED_INT4.bin'='af75dec162690b4b173317e56a28e35771c1c7247a06722dfbc0f39df424273f'
  'dlssnr-amd/CC_SMALL_FP8_OPTIMIZED_INT4.bin'='6b682c293adf820530b01def10b17fecc744698e6105f7b0dce8483308fd4bdc'
  'dlssnr-amd/CC_SMALL_FP8_OPTIMIZED_INT4_SINK.bin'='2467c90cf3ba494783ca567ad3ed4916c6f669ebd8062105f402dfee42ee3dd2'
  'dlssnr-amd/legacy104/dlssnr.bin'='2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd'
  'dlssnr-amd/legacy104/dlssnr-small.bin'='7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33'
  'dlssnr-amd/legacy104/dlssnr-int4.bin'='22a0e2d3db1c2101a67e0d9aad066e0916afbc32cba47820f5ad24d46602319c'
  'dlssnr-amd/legacy104/dlssnr-small-experimental.bin'='8bf68796d0994b543e539ce239b2914459c0d4a53fb48dbc1bfc392b08050755'
 }
}
function Get-Mochi110ModelPins { return Get-Mochi110Pins }
function Test-Mochi110File($Path,$Sha) {
 if(-not(Test-Path -LiteralPath $Path -PathType Leaf)){return $false}
 $plain=H024-Plain $Path
 return (H024-Hash $plain) -ceq $Sha
}
function Assert-Mochi110File($Path,$Sha) {
 if(-not(Test-Mochi110File $Path $Sha)){H024-Fail 'Mochi110.AssetIdentity' ('Mochi dosyası eksik veya sağlama toplamı farklı: '+$Path)}
}
function Read-Mochi110Sections($Path) {
 $result=New-Object System.Collections.Generic.List[object]
 if(-not(Test-Path -LiteralPath $Path -PathType Leaf)){return ,$result}
 $plain=H024-Plain $Path
 if((Get-Item -LiteralPath $plain).Length -gt 1048576){H024-Fail 'Mochi110.IniSize' 'Mochi ayar dosyası boyut sınırını aşıyor.'}
 $current=$null
 foreach($line in [IO.File]::ReadAllLines($plain)){
  $text=($line -split '[;#]',2)[0].Trim().TrimStart([char]0xFEFF)
  if(-not $text){continue}
  if($text -match '^\[([^\]]+)\]$'){$current=@{name=$matches[1].Trim().ToLowerInvariant();values=@{};entries=(New-Object System.Collections.Generic.List[object])};$result.Add($current);continue}
  if($text -notmatch '^([^=]+)=(.*)$'){H024-Fail 'Mochi110.IniSyntax' ('Geçersiz ayar satırı: '+$text)}
  if($current){
   $key=$matches[1].Trim().ToLowerInvariant() -replace '[ \t]','';$value=$matches[2].Trim()
   $current.entries.Add(@{key=$key;value=$value})
   if((($current.name -match '^layer[0-9]{1,4}$' -and $key -eq 'enabled') -or ($current.name -eq 'nrcontrol' -and $key -eq 'layers')) -and $value -notmatch '^(1|true|yes|on|0|false|no|off)$'){continue}
   $current.values[$key]=$value
  }
 }
 return ,$result
}
function Get-Mochi110Value($Sections,[string]$Section,[string]$Key,$Default,[switch]$FirstSection) {
 $value=$Default;$sectionName=$Section.ToLowerInvariant();$keyName=$Key.ToLowerInvariant() -replace '[ \t]',''
 foreach($entry in $Sections){if($entry.name -ne $sectionName){continue};if($entry.values.ContainsKey($keyName)){$value=$entry.values[$keyName]};if($FirstSection){break}}
 return $value
}
function Convert-Mochi110Bool($Value,[bool]$Default) {
 switch -Regex (([string]$Value).Trim()) {'^(1|true|yes|on)$'{return $true};'^(0|false|no|off)$'{return $false};default{return $Default}}
}
function Convert-Mochi110Layers($Value,[int]$Default) {
 switch (([string]$Value).ToLowerInvariant() -replace '[ \t]','') {
  '0'{return 0};'quality'{return 0};'1'{return 1};'balanced'{return 1};'2'{return 2};'performance'{return 2};'3'{return 3};'ultra'{return 3};'ultraperformance'{return 3};default{return $Default}
 }
}
# Keep source adapter election aligned with settings110::Route. This list is
# checked against MochizukiRenoKeys.inc by the source/control regression test.
$script:Mochi110CompatibilityRenoKeys=@(
  'nrintensity','nrstyle','nrlocaltone','nrlocalstructure','nrskinstructure','nrautomask',
  'nrskinindependent','nrpasses','nrunlockpasses','nrchainedhistory','nrpass2transfer','nrpass2color',
  'nrpass2intensity','nrpass2followpass1','nrpass2style','nrpass2localtone','nrpass2structure','nrpass2skin',
  'nrpass2automask','nrpass3transfer','nrpass3color','nrpass3intensity','nrpass3followpass1','nrpass3style',
  'nrpass3localtone','nrpass3structure','nrpass3skin','nrpass3automask','nrpass4transfer','nrpass4color',
  'nrpass4intensity','nrpass4followpass1','nrpass4style','nrpass4localtone','nrpass4structure','nrpass4skin',
  'nrpass4automask','nrcolorstrength','nrtransferstrength','nrchromaclamp','nrtransfermode','nrstylehighlightguard',
  'nrdetailstability','nrsdrblackrestore','nrdisplaypedestal','nrcodecmode','nrneuralfloorguard','nrresolutionscale',
  'nrfollowinputres','nrlookupsample','nrlookmode','nrlookstrength','nrlookbrighten','nrlookdarken',
  'nrlookcolour','nrlookhue','nrlookshadows','nrlookmidtones','nrlookhighlights','nrlookmaxbrighten',
  'nrlookmaxdarken','nrlookmaxcolour','nrlooktone','nrlookdetail','nrlookdetailradius','nrlookhalo',
  'nrlookhalobrightside','nrlookstabilize','nrlookstabilizems','nrlookstabilizedetail','nrsourceencoding','nrlinearunitnits',
  'nrproxyanchor','nrpaperwhitescale','nrdiffusewhitenits','nrpqcalibration','nrfeedmode','nrnormgovernor',
  'nrnormcutaware','nrnormattackstops','nrnormreleasestops','nrnormslewstops','nrmvecscalex','nrmvecscaley',
  'enabled','nrhookpoint','nrprehistory','nrposthistory','nrnoiseeveryframe','nrpassesmode',
  'nrfastmethod','nrfastextrapolationpasses','nrfastextrapolationfine','nrfastextrapolationhalolimit','nrfasteditstrength','nrfastinterleavedpasses',
  'nrfastinterleavedpreset','nrscreenshotkey'
)
function Test-Mochi110RequiresNative($Sections) {
 foreach($section in $Sections){foreach($entry in $section.entries){
  $s=$section.name;$k=$entry.key;$v=$entry.value
  if($s -match '^layer[0-9]+$'){return $true}
  if($k -in @('nrframereuse','framereuse') -and (Convert-Mochi110Bool $v $false)){return $true}
  if($s -eq 'wilsjo2' -and $v -ne 'auto'){return $true}
  if($s -eq 'renodx' -and $k -eq 'enabled' -and -not(Convert-Mochi110Bool $v $true)){return $true}
  if($s -eq 'hudfix' -and ($k -ne 'mode' -or $v -ne 'off')){return $true}
  if($s -eq 'inspect' -and $k -ne 'applymodel'){return $true}
  if($s -eq 'nrcontrol' -and $k -eq 'layers' -and (Convert-Mochi110Bool $v $false)){return $true}
  if($s -eq 'network' -and $k -in @('residency','osd','memoryguard')){return $true}
  if($s -eq 'renodx'){
   if($k -in @('nrfastfeedbackpasses','nrfasthybridpasses','nrpresentframes','nrpresentfgsource','nrpresentencoding','nrpresentguides')){return $true}
   if($k -notin $script:Mochi110CompatibilityRenoKeys){return $true}
   if($k -eq 'nrfastmethod' -and $v -cin @('2','3')){return $true}
  }
 }}
 return $false
}
function Get-Mochi110Selection($Stage,[string]$HostIni='',[string]$NetworkIni='') {
 if(-not $HostIni){$HostIni=Join-Path $Stage 'OptiScaler.ini'};if(-not $NetworkIni){$NetworkIni=Join-Path $Stage 'dlssnr-amd.ini'}
 $doc=Read-Mochi110Sections $NetworkIni;$hostDoc=Read-Mochi110Sections $HostIni
 $schema=Get-Mochi110Value $doc Lemmylevni SettingsSchema ''
 if($schema -and $schema -ne '110'){H024-Fail 'Mochi110.SettingsSchema' 'Desteklenmeyen Mochi ayar şeması; tercihler değiştirilmedi.'}
 $adapter=if($schema){Get-Mochi110Value $doc Lemmylevni Adapter 'auto'}else{'compatibility'}
 if($adapter -notin @('compatibility','native','auto')){H024-Fail 'Mochi110.Adapter' ('Bilinmeyen işleme yolu: '+$adapter)}
 $layerSections=@($doc|Where-Object {$_.name -match '^layer[0-9]{1,4}$' -and [int]$_.name.Substring(5) -gt 0})
 $native=$adapter -eq 'native' -or ($adapter -eq 'auto' -and (Test-Mochi110RequiresNative $doc))
 $model=Get-Mochi110Value $doc Network Model $(if($schema){'CC_SMALL_FP8'}else{'CC_SILVER_AARDWOLD'})
 $int4=(-not $native) -and (Convert-Mochi110Bool (Get-Mochi110Value $hostDoc DlssNr MochizukiInt4 false) $false)
 $original=(-not $native) -and (Convert-Mochi110Bool (Get-Mochi110Value $hostDoc DlssNr MochizukiOriginalModel false) $false)
 $optimized=Convert-Mochi110Bool (Get-Mochi110Value $doc Network Optimized ($model -in @('optimized','CC_SILVER_AARDWOLD_OPTIMIZED'))) ($model -in @('optimized','CC_SILVER_AARDWOLD_OPTIMIZED'))
 $compat=Get-Mochi110Value $doc Lemmylevni CompatibilityModel ''
 if($int4 -or ((-not $native) -and $compat -eq 'legacy_int4' -and $model -eq 'CC_SILVER_AARDWOLD')){$model='LEGACY_INT4'}
 elseif($original){$model=if($optimized){'CC_SILVER_AARDWOLD_OPTIMIZED'}else{'CC_SILVER_AARDWOLD'}}
 elseif(-not $schema){
  switch -Regex ($model){
   '^(old|original|310\.8|CC_SILVER_AARDWOLD|optimized|CC_SILVER_AARDWOLD_OPTIMIZED)$'{$model=if($optimized){'CC_SILVER_AARDWOLD_OPTIMIZED'}else{'CC_SILVER_AARDWOLD'};break}
   '^(experimental|CC_SMALL_FP8_EXPERIMENTAL)$'{$model='CC_SMALL_FP8_EXPERIMENTAL';break}
   '^CC_SMALL_FP8_OPTIMIZED$'{$model='CC_SMALL_FP8_OPTIMIZED';break}
   default{$model='CC_SMALL_FP8'}
  }
 }
 $silverLayers=Convert-Mochi110Layers (Get-Mochi110Value $doc CC_SILVER_AARDWOLD_OPTIMIZED Layers '') $(if($schema -and $native){3}else{0})
 $smallLayers=Convert-Mochi110Layers (Get-Mochi110Value $doc CC_SMALL_FP8_OPTIMIZED Layers '') 0
 $requests=New-Object System.Collections.Generic.List[object]
 $add={param($Name)
  $Name=([string]$Name).ToUpperInvariant()
  if($Name -notin @('CC_SMALL_FP8','CC_SILVER_AARDWOLD','CC_SMALL_FP8_OPTIMIZED','CC_SILVER_AARDWOLD_OPTIMIZED','CC_SMALL_FP8_EXPERIMENTAL','LEGACY_INT4')){H024-Fail 'Mochi110.SelectedModel' ('Bilinmeyen seçili model: '+$Name)}
  if($native -and $Name -in @('CC_SMALL_FP8_EXPERIMENTAL','LEGACY_INT4')){H024-Fail 'Mochi110.SelectedModel' ('Bu özel model uyumluluk yoluna aittir: '+$Name)}
  $layers=if($Name -eq 'CC_SILVER_AARDWOLD_OPTIMIZED'){$silverLayers}elseif($Name -eq 'CC_SMALL_FP8_OPTIMIZED'){$smallLayers}else{0}
  if(-not @($requests|Where-Object {$_.model -eq $Name -and $_.layers -eq $layers}).Count){$requests.Add(@{model=$Name;layers=$layers})}
 }
 if(-not $native -or -not $layerSections.Count){& $add $model}
 if($native -and $layerSections.Count){
  $layersByNumber=@{};foreach($section in $layerSections){$layersByNumber[[int]$section.name.Substring(5)]=$section}
  $numbers=@($layersByNumber.Keys|Sort-Object)
  if(-not(Convert-Mochi110Bool (Get-Mochi110Value $doc NRControl Layers false -FirstSection) $false)){$numbers=@($numbers[0])}
  foreach($number in $numbers){$layer=$layersByNumber[$number].values
   if($layer.ContainsKey('enabled') -and -not(Convert-Mochi110Bool $layer.enabled $true) -and (-not $layer.ContainsKey('togglekey') -or -not $layer.togglekey)){continue}
   & $add $(if($layer.ContainsKey('network') -and $layer.network){$layer.network}else{$model})
  }
 }
 $needed=New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
 foreach($request in $requests){
  $name=$request.model
  if($name -eq 'LEGACY_INT4'){[void]$needed.Add('dlssnr-amd/legacy104/dlssnr.bin');[void]$needed.Add('dlssnr-amd/legacy104/dlssnr-int4.bin')}
  elseif($name -eq 'CC_SMALL_FP8_EXPERIMENTAL'){[void]$needed.Add('dlssnr-amd/legacy104/dlssnr-small-experimental.bin')}
  else{
   [void]$needed.Add('dlssnr-amd/'+$name+'.bin')
   if($name -eq 'CC_SMALL_FP8_OPTIMIZED'){[void]$needed.Add('dlssnr-amd/CC_SMALL_FP8.bin')}
   if($name -eq 'CC_SILVER_AARDWOLD_OPTIMIZED'){[void]$needed.Add('dlssnr-amd/CC_SILVER_AARDWOLD.bin')}
   if(($name -eq 'CC_SILVER_AARDWOLD_OPTIMIZED' -and $request.layers -gt 0) -or ($name -eq 'CC_SMALL_FP8_OPTIMIZED' -and $request.layers -eq 3)){
    [void]$needed.Add('dlssnr-amd/'+$name+'_INT4.bin')
    if($name -eq 'CC_SMALL_FP8_OPTIMIZED'){[void]$needed.Add('dlssnr-amd/'+$name+'_INT4_SINK.bin')}
   }
  }
 }
 return @{adapter=$(if($native){'native'}else{'compatibility'});requests=$requests.ToArray();required=@($needed|Sort-Object)}
}
function Get-Mochi110Requirements($Opti,$Network) {
 return (Get-Mochi110Selection '' -HostIni $Opti -NetworkIni $Network).required
}
# Pure projection shared by installation and component receipt refresh. The
# caller supplies only full relative paths whose actual bytes passed their pin.
function Get-Mochi110Readiness($Selection,$VerifiedFiles,$Failures=@{}) {
 $available=@{}
 foreach($model in @('CC_SILVER_AARDWOLD','CC_SMALL_FP8','CC_SILVER_AARDWOLD_OPTIMIZED','CC_SMALL_FP8_OPTIMIZED')){
  $available[$model]=$VerifiedFiles.ContainsKey('dlssnr-amd/'+$model+'.bin')
 }
 $available.CC_SMALL_FP8_OPTIMIZED=$available.CC_SMALL_FP8_OPTIMIZED -and $available.CC_SMALL_FP8
 $available.CC_SILVER_AARDWOLD_OPTIMIZED=$available.CC_SILVER_AARDWOLD_OPTIMIZED -and $available.CC_SILVER_AARDWOLD
 $legacyInt4=$VerifiedFiles.ContainsKey('dlssnr-amd/legacy104/dlssnr.bin') -and $VerifiedFiles.ContainsKey('dlssnr-amd/legacy104/dlssnr-int4.bin')
 $smallUltra=$available.CC_SMALL_FP8_OPTIMIZED -and $VerifiedFiles.ContainsKey('dlssnr-amd/CC_SMALL_FP8_OPTIMIZED_INT4.bin') -and $VerifiedFiles.ContainsKey('dlssnr-amd/CC_SMALL_FP8_OPTIMIZED_INT4_SINK.bin')
 $silverInt4=$available.CC_SILVER_AARDWOLD_OPTIMIZED -and $VerifiedFiles.ContainsKey('dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED_INT4.bin')
 return @{schema=110;upstream_commit='a0b75c37f9cb78d59fee830301607f1a5f72c875';adapter=$Selection.adapter;
  selected=@($Selection.requests);required_model_files=@($Selection.required);
  missing_selected=@($Selection.required|Where-Object {-not $VerifiedFiles.ContainsKey($_)});available=$available;
  levels=@{CC_SILVER_AARDWOLD_OPTIMIZED=@($available.CC_SILVER_AARDWOLD_OPTIMIZED,$silverInt4,$silverInt4,$silverInt4);
           CC_SMALL_FP8_OPTIMIZED=@($available.CC_SMALL_FP8_OPTIMIZED,$available.CC_SMALL_FP8_OPTIMIZED,$available.CC_SMALL_FP8_OPTIMIZED,$smallUltra)};
  legacy_experimental=$VerifiedFiles.ContainsKey('dlssnr-amd/legacy104/dlssnr-small-experimental.bin');legacy_int4=$legacyInt4;
  failures=$Failures;hardware_verified=$false}
}
function Invoke-Mochi110Tool($Tool,$Arguments,$Log) {
 $eap=$ErrorActionPreference;$ErrorActionPreference='Continue'
 try{
  if([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT){
   if(-not $env:LEMMYLEVNI_WINDOWS_RUNNER -or -not(Test-Path -LiteralPath $env:LEMMYLEVNI_WINDOWS_RUNNER -PathType Leaf)){throw 'Windows model tool requires Windows or an explicit test runner.'}
   $output=@(& $env:LEMMYLEVNI_WINDOWS_RUNNER $Tool @Arguments 2>&1)
  }else{$output=@(& $Tool @Arguments 2>&1)}
  $toolExit=$LASTEXITCODE
 }finally{$ErrorActionPreference=$eap}
 [IO.File]::WriteAllLines($Log,[string[]]@(@('exit '+$toolExit)+@($output|ForEach-Object{[string]$_})),(New-Object Text.UTF8Encoding $false))
 if($toolExit -ne 0){throw ('Mochi model aracı başarısız: '+[IO.Path]::GetFileName($Tool)+' (exit '+$toolExit+'): '+(($output|Select-Object -Last 8) -join ' '))}
}
function Initialize-Mochi110Delta {
 if('Lemmylevni.Mochi110Delta' -as [type]){return}
 # NRXDIFF1 semantics from pinned upstream windows/install.ps1::New-DeltaWeights.
 # Added entries XOR the original base entry (not an already modified entry).
 # A compiled byte loop keeps the 7 MB delta inexpensive on Windows PowerShell 5.1.
 Add-Type -TypeDefinition @'
using System;
using System.IO;
using System.Text;
using System.Collections.Generic;
namespace Lemmylevni {
 public static class Mochi110Delta {
  sealed class Entry { public string Name; public int Offset, Size; public Entry(string n,int o,int s){Name=n;Offset=o;Size=s;} }
  static void Bound(byte[] b,long p,long n){if(p<0||n<0||p>b.LongLength-n)throw new InvalidDataException("Truncated model/delta");}
  static uint U32(byte[] b,int p){Bound(b,p,4);return BitConverter.ToUInt32(b,p);}
  static int Size(byte[] b,int p){Bound(b,p,8);ulong n=BitConverter.ToUInt64(b,p);if(n>int.MaxValue)throw new InvalidDataException("Oversize model entry");return (int)n;}
  static string Name(byte[] b,ref int p){uint n=U32(b,p);p+=4;if(n==0||n>4096)throw new InvalidDataException("Invalid entry name");Bound(b,p,n);string s=new UTF8Encoding(false,true).GetString(b,p,(int)n);p+=(int)n;return s;}
  public static void Apply(string input,string difference,string output){
   byte[] original=File.ReadAllBytes(input),d=File.ReadAllBytes(difference);Bound(original,0,16);Bound(d,0,12);
   if(Encoding.ASCII.GetString(original,0,8)!="NRMODEL1"||Encoding.ASCII.GetString(d,0,8)!="NRXDIFF1")throw new InvalidDataException("Wrong model/delta format");
   uint count=U32(original,8),changes=U32(d,8);if(count>65536||changes>65536)throw new InvalidDataException("Too many entries");
   var index=new Dictionary<string,Entry>(StringComparer.Ordinal);var entries=new List<Entry>();int at=16;
   for(uint k=0;k<count;k++){string name=Name(original,ref at);int off=Size(original,at),size=Size(original,at+8);at+=16;Bound(original,off,size);var e=new Entry(name,off,size);index.Add(name,e);entries.Add(e);}
   int indexEnd=at;foreach(var e in entries)if(e.Offset<indexEnd)throw new InvalidDataException("Model entry overlaps index");
   byte[] pack=(byte[])original.Clone();var added=new List<KeyValuePair<string,byte[]>>();var seen=new HashSet<string>(StringComparer.Ordinal);at=12;
   for(uint k=0;k<changes;k++){
    string name=Name(d,ref at);int size=Size(d,at);at+=8;Bound(d,at,size);if(!seen.Add(name))throw new InvalidDataException("Duplicate delta entry");
    Entry source;bool extra=!index.TryGetValue(name,out source);
    if(extra){int slash=name.IndexOf('/');if(slash<0||!index.TryGetValue(name.Substring(slash+1),out source))throw new InvalidDataException("Added entry has no base");}
    if(source.Size!=size)throw new InvalidDataException("Delta size differs from base");
    if(extra){var bytes=new byte[size];for(int i=0;i<size;i++)bytes[i]=(byte)(original[source.Offset+i]^d[at+i]);added.Add(new KeyValuePair<string,byte[]>(name,bytes));}
    else for(int i=0;i<size;i++)pack[source.Offset+i]=(byte)(original[source.Offset+i]^d[at+i]);
    at+=size;
   }
   if(at!=d.Length)throw new InvalidDataException("Trailing delta bytes");
   if(added.Count==0){File.WriteAllBytes(output,pack);return;}
   int grow=0;foreach(var e in added)grow=checked(grow+4+Encoding.UTF8.GetByteCount(e.Key)+16);
   using(var stream=new MemoryStream())using(var writer=new BinaryWriter(stream)){
    writer.Write(pack,0,8);writer.Write(checked(count+(uint)added.Count));writer.Write(pack,12,4);
    foreach(var e in entries){byte[] name=Encoding.UTF8.GetBytes(e.Name);writer.Write((uint)name.Length);writer.Write(name);writer.Write((ulong)checked(e.Offset+grow));writer.Write((ulong)e.Size);}
    ulong offset=(ulong)checked(pack.Length+grow);
    foreach(var e in added){byte[] name=Encoding.UTF8.GetBytes(e.Key);writer.Write((uint)name.Length);writer.Write(name);writer.Write(offset);writer.Write((ulong)e.Value.Length);offset+=(ulong)e.Value.Length;}
    writer.Write(pack,indexEnd,pack.Length-indexEnd);foreach(var e in added)writer.Write(e.Value);writer.Flush();File.WriteAllBytes(output,stream.ToArray());
   }
  }
 }
}
'@
}
function Prepare-Mochi110Assets($Package,$Stage,$Game,$Engine,$Models,$ModelDll,$Binding,[string]$RuntimeGame='',[string]$StageRoot='') {
 # Use the unchanged installer's exact admission reader before entering any Mochi-specific parser.
 $config=Join-Path $Stage 'OptiScaler.ini'
 $enabled=(H024-IniValue $config DlssNr Enabled true) -match '^(true|1|yes|on)$'
 $backend=H024-IniValue $config DlssNr NrBackend ''
 if(-not $enabled -or $backend -notin @('','auto','mochizuki')){
  return Prepare-H024Assets $Package $Stage $Game $Engine $Models $ModelDll $Binding -RuntimeGame $RuntimeGame -StageRoot $StageRoot
 }
 if(-not $RuntimeGame){$RuntimeGame=$Game};if(-not $StageRoot){$StageRoot=$Stage}
 $Package=H024-Plain $Package;$Stage=H024-Plain $Stage;$StageRoot=H024-Plain $StageRoot;$RuntimeGame=H024-Plain $RuntimeGame
 if(($RuntimeGame -ne $Game -and -not(Test-PathInside $RuntimeGame $Game)) -or ($Stage -ne $StageRoot -and -not(Test-PathInside $Stage $StageRoot))){H024-Fail 'H024.ModelSourceLocation' 'Geçersiz model hazırlama konumu.'}
 $selection=Get-Mochi110Selection $Stage;$pins=Get-Mochi110Pins;$found=@{};$failures=@{}
 $ready=@{mochizuki=$false;files=@();model_source=$null}
 $source='';$record=$null;$explicitBinding=[bool]$Binding
 if(-not $Binding){foreach($path in @('OptiScaler/model-source.json','OptiScaler/Daniel09/runtime-binding.json')){$candidate=Join-Path $RuntimeGame $path;if(Test-Path -LiteralPath $candidate -PathType Leaf){$Binding=$candidate;break}}}
 if($Binding){try{$record=Assert-H024ModelSource $Binding $StageRoot}catch{if($explicitBinding){throw};$failures['source_record']=$_.Exception.Message}}
 if($ModelDll){$source=H024-Plain $ModelDll}elseif($record){$source=$record.model_file}
 if($source -and (-not(Test-Path -LiteralPath $source -PathType Leaf) -or (Test-PathInside $source $StageRoot))){H024-Fail 'H024.ModelSourceMissing' 'Seçili model DLL dosyası okunamadı veya geçici hazırlık klasörünün içinde.'}
 $dirs=@((Join-Path $Stage 'dlssnr-amd'),$Models,(Join-Path $RuntimeGame 'dlssnr-amd'),(Join-Path $Game 'dlssnr-amd'),(Join-Path $Game 'OptiScaler64/dlssnr-amd'),(Join-Path $Package 'models'),(Join-Path $Package 'normal/dlssnr-amd'),(Join-Path $Package 'mochi110/dlssnr-amd'))
 if($env:LOCALAPPDATA){$dirs+=Join-Path $env:LOCALAPPDATA 'DLSSNR-AMD'}
 $aliases=@{'CC_SILVER_AARDWOLD.bin'=@('CC_SILVER_AARDWOLD.bin','dlssnr.bin');'CC_SMALL_FP8.bin'=@('CC_SMALL_FP8.bin','dlssnr-small.bin')}
 foreach($relative in $pins.Keys){
  $leaf=[IO.Path]::GetFileName($relative);$names=@($leaf);if($aliases.ContainsKey($leaf)){$names=$aliases[$leaf]}
  if($relative -eq 'dlssnr-amd/legacy104/dlssnr.bin'){$names=@('dlssnr.bin','CC_SILVER_AARDWOLD.bin')}
  if($relative -eq 'dlssnr-amd/legacy104/dlssnr-small.bin'){$names=@('dlssnr-small.bin','CC_SMALL_FP8.bin')}
  $chosen=''
  foreach($dir in $dirs){if(-not $dir -or -not(Test-Path -LiteralPath $dir -PathType Container)){continue}
   foreach($sub in @('','legacy104')){foreach($name in $names){$candidate=Join-Path (Join-Path $dir $sub) $name;if(Test-Mochi110File $candidate $pins[$relative]){$chosen=$candidate;break}};if($chosen){break}}
   if($chosen){break}
  }
  if($chosen){$destination=Join-Path $Stage $relative;if([IO.Path]::GetFullPath($chosen) -ne [IO.Path]::GetFullPath($destination)){Modern-Copy $chosen $destination};Assert-Mochi110File $destination $pins[$relative];$found[$relative]=$destination}
 }
 $explicitModelsUsable=$false
 if($Models){foreach($entry in $found.Values){if(Test-PathInside $entry $Models){$explicitModelsUsable=$true;break}}
  # The prepared paths above are in Stage. Inspect the explicit root itself for either verified base.
  foreach($name in $aliases.Keys){foreach($alias in $aliases[$name]){if(Test-Mochi110File (Join-Path $Models $alias) $pins[('dlssnr-amd/'+$name)]){$explicitModelsUsable=$true}}}
 }
 # An installed selected Small model is sufficient. Unrelated Silver absence
 # must not force a DLL read/tool execution in automatic reuse mode.
 $needsAutomaticSource=$selection.required.Count -gt 0 -and $found.Count -eq 0
 foreach($relative in @($selection.required|Where-Object {-not $found.ContainsKey($_)})){
  $base=if($relative -match '(?i)small'){'dlssnr-amd/CC_SMALL_FP8.bin'}else{'dlssnr-amd/CC_SILVER_AARDWOLD.bin'}
  if(-not $found.ContainsKey($base)){$needsAutomaticSource=$true}
 }
 if(-not $source -and $needsAutomaticSource -and -not $explicitBinding -and -not $explicitModelsUsable){
  $candidate=Join-Path $Package 'Ekler/NeuralHub-NR/nvngx_dlssnr.dll'
  if(Test-Path -LiteralPath $candidate -PathType Leaf){
   Assert-Mochi110File $candidate '2bc19bc09a7b89dd44f73e2ac0108fcc586e2154bdd0830f242f4f040e28789f'
   if((Get-Item -LiteralPath $candidate).Length -ne 266424944){H024-Fail 'Mochi110.ModelSourceSize' 'Paket model kaynağının boyutu farklı.'}
   $source=H024-Plain $candidate
  }
 }
 $work=Join-Path $StageRoot ('.mochi110-prepare-'+[guid]::NewGuid().ToString('N'));[IO.Directory]::CreateDirectory($work)|Out-Null
 try{
  $install={param($Relative,$PreparedFile)
   Assert-Mochi110File $PreparedFile $pins[$Relative]
   $destination=Join-Path $Stage $Relative
   if([IO.Path]::GetFullPath($PreparedFile) -ne [IO.Path]::GetFullPath($destination)){Modern-Copy $PreparedFile $destination}
   Assert-Mochi110File $destination $pins[$Relative];$found[$Relative]=$destination
  }
  $silver='dlssnr-amd/CC_SILVER_AARDWOLD.bin';$small='dlssnr-amd/CC_SMALL_FP8.bin'
  if($source -and ($ModelDll -or $needsAutomaticSource)){
   $tool=Join-Path $Package 'mochi110/model-tools/dlssnr_extract_model.exe';Assert-Mochi110File $tool '5347d30993f10ce388891fbc8f348768a2fdbdb6efc6a5407c824f3dfdf83e83'
   $before=H024-Hash $source;$bytes=(Get-Item -LiteralPath $source).Length;$output=Join-Path $work 'extracted';[IO.Directory]::CreateDirectory($output)|Out-Null
   Invoke-Mochi110Tool $tool @($source,$output) (Join-Path $work 'extract.log')
   if((H024-Hash $source) -cne $before){H024-Fail 'H024.ModelSourceChanged' 'Model DLL dosyası okunurken değişti.'}
   foreach($relative in @($silver,$small)){$file=Join-Path $output ([IO.Path]::GetFileName($relative));if(Test-Path -LiteralPath $file -PathType Leaf){& $install $relative $file}}
   $record=@{schema=1;model_file=$source;model_sha256=$before;model_bytes=$bytes;has_classic=(Test-Path -LiteralPath (Join-Path $output 'CC_SILVER_AARDWOLD.bin'));has_small=(Test-Path -LiteralPath (Join-Path $output 'CC_SMALL_FP8.bin'))}
  }
  foreach($pair in @(@($silver,'dlssnr-amd/legacy104/dlssnr.bin'),@($small,'dlssnr-amd/legacy104/dlssnr-small.bin'))){if($found.ContainsKey($pair[0]) -and -not $found.ContainsKey($pair[1])){& $install $pair[1] $found[$pair[0]]}}
  Initialize-Mochi110Delta
  $deltaJobs=@(
   @($small,'dlssnr-amd/CC_SMALL_FP8_OPTIMIZED.bin','mochi110/CC_SMALL_FP8_OPTIMIZED/CC_SMALL_FP8_OPTIMIZED.delta','5864e450d4af69bd9886e14aec3d5488314b6201658193988ba1008af1d290d1'),
   @($silver,'dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED.bin','mochi110/CC_SILVER_AARDWOLD_OPTIMIZED/CC_SILVER_AARDWOLD_OPTIMIZED.delta','056a3702f01800498a7285ead35b41e3f21c47a1759fed60b12be75666847b07'),
   @($small,'dlssnr-amd/legacy104/dlssnr-small-experimental.bin','compat-assets/dlssnr-amd/experimental/dlssnr-small-experimental.delta','8a2e7a655d2b6564357d31d56471607b60f467656a368a26960f138d1c961ac9'))
  foreach($job in $deltaJobs){if($found.ContainsKey($job[1]) -or -not $found.ContainsKey($job[0])){continue}
   try{$delta=Join-Path $Package $job[2];Assert-Mochi110File $delta $job[3];$output=Join-Path $work ([IO.Path]::GetFileName($job[1]));[Lemmylevni.Mochi110Delta]::Apply($found[$job[0]],$delta,$output);& $install $job[1] $output}
   catch{$failures[$job[1]]=$_.Exception.Message}
  }
  $int4Jobs=@(
   @('dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED.bin','dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED_INT4.bin','CC_SILVER_AARDWOLD_OPTIMIZED',$false),
   @('dlssnr-amd/CC_SMALL_FP8_OPTIMIZED.bin','dlssnr-amd/CC_SMALL_FP8_OPTIMIZED_INT4.bin','CC_SMALL_FP8_OPTIMIZED',$false),
   @('dlssnr-amd/CC_SMALL_FP8_OPTIMIZED.bin','dlssnr-amd/CC_SMALL_FP8_OPTIMIZED_INT4_SINK.bin','CC_SMALL_FP8_OPTIMIZED',$true),
   @($silver,'dlssnr-amd/legacy104/dlssnr-int4.bin','legacy',$false))
  foreach($job in $int4Jobs){if($found.ContainsKey($job[1]) -or -not $found.ContainsKey($job[0])){continue}
   try{
    $output=Join-Path $work ([IO.Path]::GetFileName($job[1]));$arguments=@()
    if($job[2] -eq 'legacy'){$tool=Join-Path $Package 'compat-model-tools/dlssnr-int4-weights.exe';Assert-Mochi110File $tool '4bb465b5c4faee4063ddaae69b9006eb6c6609c6f3c2cc865668f85e9ee71580';$data=Join-Path $Package 'normal/dlssnr-amd/int4'}
    else{$tool=Join-Path $Package 'mochi110/model-tools/dlssnr-int4-weights.exe';Assert-Mochi110File $tool 'a2eabcdb5aacb0d280073051260aa404cfd6e264e811bf847e8846db65a44730';$data=Join-Path $Package ('mochi110/dlssnr-amd/'+$job[2]+'-ultra');$arguments=@('--network',$job[2]);if($job[3]){$arguments+='--sink'}}
    Invoke-Mochi110Tool $tool @($arguments+@($found[$job[0]],$data,$output)) (Join-Path $work ([IO.Path]::GetFileName($job[1])+'.log'))
    & $install $job[1] $output
   }catch{$failures[$job[1]]=$_.Exception.Message}
  }
  foreach($relative in @($found.Keys|Sort-Object)){Assert-Mochi110File $found[$relative] $pins[$relative];$ready.files+=@{path=$relative;sha256=$pins[$relative];bytes=(Get-Item -LiteralPath $found[$relative]).Length}}
  $ready.mochi110=Get-Mochi110Readiness $selection $found $failures
  $legacyInt4=$ready.mochi110.legacy_int4;$missing=@($ready.mochi110.missing_selected)
  $ready.int4=@{files_ready=$legacyInt4;reason=$(if($legacyInt4){'files_ready'}else{'required_files_missing'});message='Eski INT4 seçimi yalnız legacy104 içindeki kendi doğrulanmış ağırlıklarını kullanır.';classic_model_verified=$found.ContainsKey($silver);int4_model_verified=$found.ContainsKey('dlssnr-amd/legacy104/dlssnr-int4.bin');classic_source_eligible=($record -and $record.has_classic);classic_recovery_requested=$false;missing_files=@(@('dlssnr-amd/legacy104/dlssnr.bin','dlssnr-amd/legacy104/dlssnr-int4.bin')|Where-Object {-not $found.ContainsKey($_)});hardware_verified=$false}
  if($record){$ready.model_source=$record;H024-WriteJson (Join-Path $Stage 'OptiScaler/model-source.json') $record}
  $ready.mochizuki=$missing.Count -eq 0
  if(-not $ready.mochizuki){H024-Fail 'Mochi110.SelectedModelMissing' ('Seçili Mochi modeli hazırlanamadı; başka model seçilmedi: '+($missing -join ', '))}
  return $ready
 }finally{if(Test-Path -LiteralPath $work){Remove-Item -LiteralPath $work -Recurse -Force}}
}
