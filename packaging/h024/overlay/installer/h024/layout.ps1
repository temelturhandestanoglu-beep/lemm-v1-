# Deployment roles for the common x64 host and the existing x86 transport.
# PE parsing is bounded by file/section/directory extents; no DLL is loaded.
function H024-PeBytes($Reader,[long]$Length,[long]$Offset,[int]$Count){
 if($Offset -lt 0 -or $Count -lt 0 -or $Offset -gt $Length-$Count){H024-Fail 'H024.TargetPeInvalid' (L11-T 'ui.f617ca8905b60360')}
 $Reader.BaseStream.Position=$Offset;$bytes=$Reader.ReadBytes($Count)
 if($bytes.Length -ne $Count){H024-Fail 'H024.TargetPeInvalid' (L11-T 'ui.a834d34314cf4a08')}
 return ,$bytes
}
function H024-PeOffset($Sections,[long]$Headers,[long]$Length,[long]$Rva,[long]$Count){
 if($Rva -lt 0 -or $Count -le 0 -or $Rva+$Count -gt 4294967296){H024-Fail 'H024.TargetPeInvalid' (L11-T 'ui.a68f60ebd57df6ba')}
 if($Rva -lt $Headers){if($Rva+$Count -le $Headers -and $Rva+$Count -le $Length){return $Rva};H024-Fail 'H024.TargetPeInvalid' (L11-T 'ui.c02a833b278fe678')}
 foreach($s in $Sections){
  if($Rva -ge $s.va -and $Rva -lt $s.va+$s.span){
   $delta=$Rva-$s.va
   if($delta+$Count -gt $s.rawSize -or $s.raw+$delta+$Count -gt $Length){H024-Fail 'H024.TargetPeInvalid' (L11-T 'ui.5d5e2e66e2266968')}
   return $s.raw+$delta
  }
 }
 H024-Fail 'H024.TargetPeInvalid' (L11-T 'ui.dce3f5ae3772cf8b')
}
function Get-H024Pe([string]$Path,[switch]$Imports,[switch]$Exports){
 $file=[IO.File]::Open($Path,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
 $reader=New-Object IO.BinaryReader($file)
 try{
  $length=$file.Length;$dos=H024-PeBytes $reader $length 0 64
  if($dos[0] -ne 77 -or $dos[1] -ne 90){H024-Fail 'H024.TargetPeInvalid' (L11-T 'ui.b92a147d0f83868d')}
  $pe=[BitConverter]::ToInt32($dos,60)
  if($pe -lt 64){H024-Fail 'H024.TargetPeInvalid' (L11-T 'ui.2c723de7a93fa3fd')}
  $coff=H024-PeBytes $reader $length $pe 24
  if([BitConverter]::ToUInt32($coff,0) -ne 17744){H024-Fail 'H024.TargetPeInvalid' (L11-T 'ui.f97f45e9a5e18d9a')}
  $machine=[BitConverter]::ToUInt16($coff,4);$count=[BitConverter]::ToUInt16($coff,6);$optionalSize=[BitConverter]::ToUInt16($coff,20)
  if($machine -notin @(332,34404)){H024-Fail 'H024.TargetArchitecture' (L11-T 'ui.e694407c77bcac98')}
  $bit=if($machine -eq 332){32}else{64};$baseSize=if($bit -eq 32){96}else{112};$expectedMagic=if($bit -eq 32){267}else{523}
  if($count -lt 1 -or $count -gt 96 -or $optionalSize -lt $baseSize -or $optionalSize -gt 4096){H024-Fail 'H024.TargetPeInvalid' (L11-T 'ui.1508b231f399416e')}
  $optional=H024-PeBytes $reader $length ($pe+24) $optionalSize
  if([BitConverter]::ToUInt16($optional,0) -ne $expectedMagic){H024-Fail 'H024.TargetPeInvalid' (L11-T 'ui.42901dabab5a5e50')}
  $headers=[long][BitConverter]::ToUInt32($optional,60);$imageSize=[long][BitConverter]::ToUInt32($optional,56)
  $table=$pe+24+$optionalSize;$tableEnd=$table+40*$count
  if($headers -lt $tableEnd -or $headers -gt $length -or $imageSize -lt $headers){H024-Fail 'H024.TargetPeInvalid' (L11-T 'ui.a1c18a2a0ff47341')}
  $directoryCount=[BitConverter]::ToUInt32($optional,$baseSize-4)
  if($directoryCount -gt 16 -or $baseSize+8*$directoryCount -gt $optionalSize){H024-Fail 'H024.TargetPeInvalid' (L11-T 'ui.610f3c9a4c305bd7')}
  $sections=@()
  for($i=0;$i -lt $count;$i++){
   $s=H024-PeBytes $reader $length ($table+40*$i) 40
   $virtual=[long][BitConverter]::ToUInt32($s,8);$va=[long][BitConverter]::ToUInt32($s,12);$rawSize=[long][BitConverter]::ToUInt32($s,16);$raw=[long][BitConverter]::ToUInt32($s,20);$span=if($virtual -gt 0){$virtual}else{$rawSize}
   if(($span -gt 0 -and ($va -lt $headers -or $va+$span -gt $imageSize)) -or ($rawSize -gt 0 -and ($raw -lt $headers -or $raw+$rawSize -gt $length))){H024-Fail 'H024.TargetPeInvalid' (L11-T 'ui.8014ab6253a6ac06')}
   foreach($prior in $sections){if($span -gt 0 -and $prior.span -gt 0 -and $va -lt $prior.va+$prior.span -and $prior.va -lt $va+$span){H024-Fail 'H024.TargetPeInvalid' (L11-T 'ui.456c27079f876bee')}}
   $sections+=@{va=$va;span=$span;raw=$raw;rawSize=$rawSize}
  }
  $names=New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
  $directNames=New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
  $delayNames=New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
  if($Imports){
   # Import descriptors and delay-load descriptors use different layouts.
   foreach($kind in @(@(1,20,12),@(13,32,4))){
    if($directoryCount -le $kind[0]){continue}
    $entry=$baseSize+8*$kind[0];$rva=[long][BitConverter]::ToUInt32($optional,$entry);$size=[long][BitConverter]::ToUInt32($optional,$entry+4)
    if($rva -eq 0 -and $size -eq 0){continue}
    # The Windows loader reads descriptors up to the all-zero one and does not trust the
    # directory size: older linkers and packers (Call of Duty World at War) declare a size
    # without the terminator, or a smaller one. Read the same way, bounded.
    if($rva -eq 0 -or $size -gt $kind[1]*4096){H024-Fail 'H024.TargetPeInvalid' (L11-T 'ui.90de36a43b444c44')}
    $ended=$false
    for($n=0;$n -lt 4096;$n++){
     $descriptor=H024-PeBytes $reader $length (H024-PeOffset $sections $headers $length ($rva+$n*$kind[1]) $kind[1]) $kind[1]
     $nonzero=$false;foreach($b in $descriptor){if($b -ne 0){$nonzero=$true;break}}
     if(-not $nonzero){$ended=$true;break}
     $nameRva=[long][BitConverter]::ToUInt32($descriptor,$kind[2])
     if($kind[0] -eq 13){
      $attributes=[BitConverter]::ToUInt32($descriptor,0)
      if($attributes -gt 1){H024-Fail 'H024.TargetPeInvalid' (L11-T 'ui.c45e220a7ee85792')}
      if($attributes -eq 0){
       if($bit -ne 32){H024-Fail 'H024.TargetPeInvalid' (L11-T 'ui.f0937d121b52606e')}
       $nameRva-=[long][BitConverter]::ToUInt32($optional,28)
      }
     }
     if($nameRva -le 0){H024-Fail 'H024.TargetPeInvalid' (L11-T 'ui.8c960f8aae077b9d')}
     $name='';$terminated=$false
     for($j=0;$j -lt 260;$j++){
      $offset=H024-PeOffset $sections $headers $length ($nameRva+$j) 1
      $b=(H024-PeBytes $reader $length $offset 1)[0]
      if($b -eq 0){$terminated=$true;break}
      if($b -lt 32 -or $b -gt 126){H024-Fail 'H024.TargetPeInvalid' (L11-T 'ui.abe20947e5d06f99')}
      $name+=[char]$b
     }
     if(-not $terminated -or -not $name -or $name -match '[\\/:]' -or $name -in @('.','..')){H024-Fail 'H024.TargetPeInvalid' (L11-T 'ui.2983a1720f9d6856')}
     [void]$names.Add($name.ToLowerInvariant())
     if($kind[0] -eq 1){[void]$directNames.Add($name.ToLowerInvariant())}else{[void]$delayNames.Add($name.ToLowerInvariant())}
    }
    if(-not $ended){H024-Fail 'H024.TargetPeInvalid' (L11-T 'ui.71b9655dd5ec5d77')}
   }
  }
  $exportHash=''
  if($Exports){
   $records=New-Object Text.StringBuilder
   if($directoryCount -gt 0){
    $rva=[long][BitConverter]::ToUInt32($optional,$baseSize);$size=[long][BitConverter]::ToUInt32($optional,$baseSize+4)
    if($rva -ne 0 -or $size -ne 0){
     if($rva -eq 0 -or $size -lt 40){H024-Fail 'L11.ExportInvalid' (L11-T 'ui.99dc5c92fded5512')}
     $at=H024-PeOffset $sections $headers $length $rva 40;$directory=H024-PeBytes $reader $length $at 40
     $ordinalBase=[long][BitConverter]::ToUInt32($directory,16);$functions=[long][BitConverter]::ToUInt32($directory,20);$nameCount=[long][BitConverter]::ToUInt32($directory,24)
     $functionRva=[long][BitConverter]::ToUInt32($directory,28);$nameRva=[long][BitConverter]::ToUInt32($directory,32);$ordinalRva=[long][BitConverter]::ToUInt32($directory,36)
     if($functions -gt 65536 -or $nameCount -gt $functions){H024-Fail 'L11.ExportInvalid' (L11-T 'ui.5e4dce50869c4a66')}
     $byOrdinal=@{}
     for($n=0;$n -lt $nameCount;$n++){
      $at=H024-PeOffset $sections $headers $length ($nameRva+4*$n) 4;$entry=[long][BitConverter]::ToUInt32((H024-PeBytes $reader $length $at 4),0)
      $at=H024-PeOffset $sections $headers $length ($ordinalRva+2*$n) 2;$ordinal=[int][BitConverter]::ToUInt16((H024-PeBytes $reader $length $at 2),0)
      if($ordinal -ge $functions){H024-Fail 'L11.ExportInvalid' (L11-T 'ui.15643191f705608e')}
      $name='';$terminated=$false
      for($j=0;$j -lt 4096;$j++){
       $at=H024-PeOffset $sections $headers $length ($entry+$j) 1;$b=(H024-PeBytes $reader $length $at 1)[0]
       if($b -eq 0){$terminated=$true;break}
       if($b -lt 32 -or $b -gt 126){H024-Fail 'L11.ExportInvalid' (L11-T 'ui.7c4a2cc9d8661464')}
       $name+=[char]$b
      }
      if(-not $terminated -or -not $name){H024-Fail 'L11.ExportInvalid' (L11-T 'ui.7f4f34e4a31f990c')}
      if(-not $byOrdinal.ContainsKey($ordinal)){$byOrdinal[$ordinal]=New-Object 'System.Collections.Generic.List[string]'}
      $byOrdinal[$ordinal].Add($name)
     }
     for($n=0;$n -lt $functions;$n++){
      $at=H024-PeOffset $sections $headers $length ($functionRva+4*$n) 4;$address=[BitConverter]::ToUInt32((H024-PeBytes $reader $length $at 4),0)
      if($address -eq 0){continue}
      $entryNames=[string[]]@('');if($byOrdinal.ContainsKey($n)){$entryNames=$byOrdinal[$n].ToArray();[Array]::Sort($entryNames,[StringComparer]::Ordinal)}
      foreach($name in $entryNames){[void]$records.Append(($ordinalBase+$n).ToString([Globalization.CultureInfo]::InvariantCulture)).Append("`t").Append($name).Append("`n")}
     }
    }
   }
   $hash=[Security.Cryptography.SHA256]::Create();try{$exportHash=[BitConverter]::ToString($hash.ComputeHash([Text.Encoding]::UTF8.GetBytes($records.ToString()))).Replace('-','').ToLowerInvariant()}finally{$hash.Dispose()}
  }
  $characteristics=[BitConverter]::ToUInt16($coff,22)
  return [pscustomobject]@{machine=$machine;bit=$bit;is_dll=([bool]($characteristics -band 8192));is_executable=([bool]($characteristics -band 2));imports=@($names|Sort-Object);direct_imports=@($directNames|Sort-Object);delay_imports=@($delayNames|Sort-Object);exports_sha256=$exportHash}
 }finally{$reader.Dispose();$file.Dispose()}
}
function Get-H024TargetPe([string]$Path){
 $pe=Get-H024Pe $Path
 if($pe.is_dll -or -not $pe.is_executable){H024-Fail 'H024.TargetRole' (L11-T 'target.role_invalid')}
 return $pe
}
function H024-EntryProxy([string]$Entry){
 switch($Entry){dx9{return 'd3d9.dll'};dxgi{return 'dxgi.dll'};opengl{return 'opengl32.dll'};version{return 'version.dll'};winmm{return 'winmm.dll'};winhttp{return 'winhttp.dll'};default{H024-Fail 'H024.EntryInvalid' (L11-T 'entry.invalid')}}
}
function Get-H024LayoutEntry($Layout){
 foreach($entry in @('dxgi','dx9','opengl','version','winmm','winhttp')){if($Layout.proxy -ceq (H024-EntryProxy $entry)){return $entry}}
 H024-Fail 'H024.LayoutInvalid' (L11-T 'ui.65805e9cc7b73307')
}
function Assert-H024EntryArguments([int]$Bit,[string]$X86Api,[string]$Entry){
 if($Bit -notin @(32,64)){H024-Fail 'H024.TargetArchitecture' (L11-T 'ui.e694407c77bcac98')}
 if($X86Api -notin @('auto','dx9','dxgi','opengl')){H024-Fail 'H024.X86ApiInvalid' (L11-T 'ui.4ec6634dda7606dc')}
 if($Entry -notin @('auto','dx9','dxgi','opengl','version','winmm','winhttp')){H024-Fail 'H024.EntryInvalid' (L11-T 'entry.invalid')}
 if($Bit -eq 64 -and $X86Api -ne 'auto'){H024-Fail 'H024.X86ApiOnX64' (L11-T 'ui.aff76339b8af2d50')}
 if($Bit -eq 32 -and $Entry -ne 'auto'){H024-Fail 'H024.EntryOnX86' (L11-T 'entry.on_x86')}
}
function Get-H024EntryCandidates($Pe){
 $imports=@($Pe.imports);$choices=@()
 if($imports -contains 'd3d9.dll'){$choices+='dx9'}
 if($imports -contains 'dxgi.dll' -or $imports -contains 'd3d10.dll' -or $imports -contains 'd3d10_1.dll' -or $imports -contains 'd3d11.dll' -or $imports -contains 'd3d12.dll'){$choices+='dxgi'}
 if($imports -contains 'opengl32.dll'){$choices+='opengl'}
 # The core has no vulkan-1 loader exports. Only a normal import proves an
 # existing bootstrap will be loaded; a delayed import alone is insufficient.
 if($imports -contains 'vulkan-1.dll'){
  foreach($entry in @('version','winmm','winhttp')){if(@($Pe.direct_imports) -contains (H024-EntryProxy $entry)){$choices+=$entry}}
 }
 return $choices
}
function New-H024Layout([int]$Bit,[string]$X86Api='none',[string]$Entry='dxgi'){
 if($Bit -eq 64){return [pscustomobject][ordered]@{schema=1;architecture='x64';runtimeRoot='';proxy=(H024-EntryProxy $Entry);x86Api='none'}}
 if($Bit -ne 32){H024-Fail 'H024.TargetArchitecture' (L11-T 'ui.e694407c77bcac98')}
 $proxy=switch($X86Api){dx9{'d3d9.dll'};dxgi{'dxgi.dll'};opengl{'opengl32.dll'};default{H024-Fail 'H024.X86ApiInvalid' (L11-T 'ui.63cb4149a5325ccf')}}
 return [pscustomobject][ordered]@{schema=1;architecture='x86';runtimeRoot='OptiScaler64';proxy=$proxy;x86Api=$X86Api}
}
function Assert-H024Layout($Layout,[int]$Bit){
 foreach($key in @('schema','architecture','runtimeRoot','proxy','x86Api')){if(-not $Layout -or -not $Layout.PSObject.Properties[$key]){H024-Fail 'H024.LayoutInvalid' (L11-T 'ui.854cddae1b2c1327')}}
 if(($Layout.schema -isnot [int] -and $Layout.schema -isnot [long]) -or $Layout.schema -ne 1 -or $Layout.x86Api -isnot [string]){H024-Fail 'H024.LayoutInvalid' (L11-T 'ui.ba8dd5062a89871b')}
 $canonical=if($Bit -eq 64){New-H024Layout 64 none (Get-H024LayoutEntry $Layout)}else{New-H024Layout $Bit $Layout.x86Api}
 foreach($key in @('architecture','runtimeRoot','proxy','x86Api')){if($Layout.$key -isnot [string] -or $Layout.$key -cne $canonical.$key){H024-Fail 'H024.LayoutInvalid' (L11-T 'ui.65805e9cc7b73307')}}
 return $canonical
}
function Resolve-H024Layout([string]$Target,[int]$Bit,[string]$X86Api='auto',[string]$Entry='auto'){
 Assert-H024EntryArguments $Bit $X86Api $Entry
 if($Bit -eq 64){
  if($Entry -ne 'auto'){return New-H024Layout 64 none $Entry}
  $pe=Get-H024Pe $Target -Imports;$choices=@(Get-H024EntryCandidates $pe)
  $vulkan=$pe.imports -contains 'vulkan-1.dll'
  $graphics=@($choices|Where-Object {$_ -in @('dx9','dxgi','opengl')})
  if($choices.Count -gt 1 -or ($vulkan -and $graphics.Count)){H024-Fail 'H024.EntryRequired' (L11-T 'entry.required')}
  if($choices.Count -eq 1){return New-H024Layout 64 none $choices[0]}
  if($vulkan){H024-Fail 'H024.X64ApiUnsupported' (L11-T 'ui.224726194062a8c1')}
  # Preserve the historical dynamic-loader default, with the existing warning.
  return New-H024Layout 64
 }
 if($X86Api -ne 'auto'){return New-H024Layout 32 $X86Api}
 $imports=(Get-H024Pe $Target -Imports).imports;$choices=@()
 if($imports -contains 'd3d9.dll'){$choices+='dx9'}
 # DXGI alone also serves DX12 and does not prove a DX10/11 colour source.
 if($imports -contains 'd3d11.dll' -or $imports -contains 'd3d10.dll' -or $imports -contains 'd3d10_1.dll'){$choices+='dxgi'}
 if($imports -contains 'opengl32.dll'){$choices+='opengl'}
 $unsupported=$imports -contains 'vulkan-1.dll' -or $imports -contains 'd3d12.dll'
 if($choices.Count -ne 1 -or $unsupported){H024-Fail 'H024.X86ApiRequired' (L11-T 'ui.7269ad5b531c055b')}
 return New-H024Layout 32 $choices[0]
}
function H024-RuntimeRoot([string]$Root,$Layout){if($Layout.runtimeRoot){return H024-Path $Root $Layout.runtimeRoot};return $Root}
function H024-HostName($Layout){if($Layout.architecture -eq 'x86'){return 'OptiScaler.dll'};return $Layout.proxy}
function H024-ManagedRoots($Map,$Layout){
 if($Layout.architecture -eq 'x86'){return @('OptiScaler64',$Layout.proxy)}
 return @($Map|ForEach-Object {($_[0] -split '[\\/]')[0]})+@($Layout.proxy,'OptiScaler.ini','dlssnr-amd.ini')
}
function Assert-H024InstallApi([string]$Target,$Layout,[bool]$Existing=$false){
 $pe=Get-H024Pe $Target -Imports;$imports=@($pe.imports)
 $dxgi=$imports -contains 'dxgi.dll' -or $imports -contains 'd3d10.dll' -or $imports -contains 'd3d10_1.dll' -or $imports -contains 'd3d11.dll' -or $imports -contains 'd3d12.dll'
 $other=$imports -contains 'd3d9.dll' -or $imports -contains 'opengl32.dll' -or $imports -contains 'vulkan-1.dll'
 if($Layout.architecture -eq 'x64'){
  $entry=Get-H024LayoutEntry $Layout
  if($entry -in @('version','winmm','winhttp')){
   if($imports -notcontains 'vulkan-1.dll' -or @($pe.direct_imports) -notcontains $Layout.proxy){H024-Fail 'H024.BootstrapMissing' (L11-T 'entry.bootstrap_missing' @($Layout.proxy))}
   return
  }
  $entryMatches=switch($entry){dxgi{$dxgi};dx9{$imports -contains 'd3d9.dll'};opengl{$imports -contains 'opengl32.dll'}}
  if($entryMatches){return}
  if($Existing -and $entry -eq 'dxgi' -and $other){
   Write-Host (L11-T 'ui.1173928a3ae8da99') -ForegroundColor Yellow
   return
  }
  if($dxgi -or $other -or $entry -ne 'dxgi'){H024-Fail 'H024.EntryNotImported' (L11-T 'entry.not_imported' @($Layout.proxy))}
  Write-Host (L11-T 'ui.f1fcc9d2a1f62ba4') -ForegroundColor Yellow
 }else{
  $unsupported=$imports -contains 'd3d12.dll' -or $imports -contains 'vulkan-1.dll'
  # Evidence must match the selected transport. An unrelated supported API
  # must not turn a DX12/Vulkan-only selection into an accepted x86 route.
  $entryMatches=switch($Layout.x86Api){
   dx9{$imports -contains 'd3d9.dll'}
   dxgi{$imports -contains 'd3d10.dll' -or $imports -contains 'd3d10_1.dll' -or $imports -contains 'd3d11.dll' -or (-not $unsupported -and $imports -contains 'dxgi.dll')}
   opengl{$imports -contains 'opengl32.dll'}
  }
  if($entryMatches){return}
  if($unsupported){H024-Fail 'H024.X86ApiUnsupported' (L11-T 'ui.cbd7a8475ab78904')}
  if($dxgi -or $other){H024-Fail 'H024.EntryNotImported' (L11-T 'entry.not_imported' @($Layout.proxy))}
  # With no graphics imports, preserve the existing explicit dynamic-loader choice.
 }
}
function Assert-H024InstallationClosed([string]$Target,[int]$Bit){
 Assert-H024GameClosed $Target
 if($Bit -eq 32){Assert-H024GameClosed (Join-Path (Split-Path -Parent $Target) 'OptiScaler64/OptiScalerDx9Host.exe')}
}
function Assert-H024HelperIdentity($Package){
 # A helper replacement is a separate, explicit build. All paths below are
 # fixed package roles; metadata can never select an arbitrary executable.
 $name='OptiScalerDx9Host.exe';$relative='opennr/x86/'+$name
 $legacy='c098b60feb21242a8940d3715ac80b982dd07a6bf90783ee7d4149bc0eac7dbb'
 $path=H024-Path $Package $relative;$digest=H024-Hash $path;$pe=Get-H024Pe $path -Exports
 if($pe.bit -ne 64 -or $pe.is_dll){H024-Fail 'H024.TransportIdentity' (L11-T 'ui.5982922962e2cf42')}
 $payloadPath=H024-Path $Package 'installer/h024/payload.json';$payload=$null
 if(Test-Path -LiteralPath $payloadPath -PathType Leaf){
  if((Get-Item -LiteralPath $payloadPath).Length -gt 4194304){H024-Fail 'H024.TransportIdentity' (L11-T 'ui.5982922962e2cf42')}
  $payload=H024-Read $payloadPath
 }
 if(-not $payload -or -not $payload.PSObject.Properties['helper_host']){
  if($digest -ceq $legacy){return}
  H024-Fail 'H024.TransportIdentity' (L11-T 'ui.5982922962e2cf42')
 }
 L11-Required $payload @('source_revision','helper_host','x86_transport')
 $helper=$payload.helper_host
 L11-Required $helper @('path','source','architecture','sha256','bytes','source_revision','inherited_pinned_binary','rebuilt')
 if($helper.path -cne $name -or $helper.source -cne $relative -or $helper.architecture -cne 'x64' -or
    $helper.sha256 -isnot [string] -or $helper.sha256 -cnotmatch '^[0-9a-f]{64}$' -or $helper.sha256 -cne $digest -or
    ($helper.bytes -isnot [int] -and $helper.bytes -isnot [long]) -or $helper.bytes -le 0 -or $helper.bytes -gt 67108864 -or
    (Get-Item -LiteralPath $path).Length -ne $helper.bytes -or $helper.rebuilt -isnot [bool] -or
    $helper.inherited_pinned_binary -isnot [bool] -or $helper.rebuilt -eq $helper.inherited_pinned_binary -or
    $payload.source_revision -isnot [string] -or $payload.source_revision -cnotmatch '^[0-9a-f]{40}$'){
  H024-Fail 'H024.TransportIdentity' (L11-T 'ui.5982922962e2cf42')
 }
 if($helper.rebuilt){
  if($helper.source_revision -isnot [string] -or $helper.source_revision -cnotmatch '^[0-9a-f]{40}$'){
   H024-Fail 'H024.TransportIdentity' (L11-T 'ui.5982922962e2cf42')
  }
 }elseif($digest -ceq $legacy){
  if($helper.bytes -ne 182272 -or $null -ne $helper.source_revision){
   H024-Fail 'H024.TransportIdentity' (L11-T 'ui.5982922962e2cf42')
  }
 }else{
  # 1.5.7 reuses the actual rebuilt 1.5.6 helper. Trust this released binary
  # and its original build inputs, never a new hash asserted by a manifest.
  $releasedHash='22d23d293c46bafea0579e883b2d9ff10e448e245033b125f2a8343a158cdb7f'
  $releasedRevision='d534b7083ad0b2836b5a7cc6d2436064376d9678'
  $releasedPackage='19813a200a94887c0525bf1bde38d889e4516d68c4f9195a21e38da52eb02499'
  L11-Required $payload @('base_package_sha256','inherited_binary_base_revision')
  L11-Required $helper @('build','inherited_from_package_sha256')
  $build=$helper.build
  L11-Required $build @('source_revision','source_sha256','sha256','bytes','passed','source_unchanged')
  L11-Required $build.source_sha256 @('tools/dx9-x86/host.cpp','tools/dx9-x86/dx9_wire.h')
  if($digest -cne $releasedHash -or $helper.bytes -ne 178688 -or
     $helper.source_revision -cne $releasedRevision -or
     $helper.inherited_from_package_sha256 -cne $releasedPackage -or
     $payload.base_package_sha256 -cne $releasedPackage -or
     $payload.inherited_binary_base_revision -cne $releasedRevision -or
     $build.source_revision -cne $releasedRevision -or $build.sha256 -cne $releasedHash -or
     ($build.bytes -isnot [int] -and $build.bytes -isnot [long]) -or $build.bytes -ne 178688 -or
     $build.passed -isnot [bool] -or -not $build.passed -or
     $build.source_unchanged -isnot [bool] -or -not $build.source_unchanged -or
     $build.source_sha256.'tools/dx9-x86/host.cpp' -cne '5b72852a9b300f73e76de9dbecc69982956499a0f7ae86e0288694d1181eb50b' -or
     $build.source_sha256.'tools/dx9-x86/dx9_wire.h' -cne '20667e4ef4ca1107c84f53f394462d59fbecc9ed8ec98485b551494f55f3dd89'){
   H024-Fail 'H024.TransportIdentity' (L11-T 'ui.5982922962e2cf42')
  }
 }
 # Verify these metadata files independently, even when this function is
 # called outside the normal whole-package preflight.
 $critical=H024-Path $Package 'installer/critical-files.txt'
 if((Get-Item -LiteralPath $critical).Length -gt 16777216){H024-Fail 'H024.TransportIdentity' (L11-T 'ui.5982922962e2cf42')}
 $known=@{}
 foreach($line in [IO.File]::ReadAllLines($critical)){
  if(-not $line -or $line.StartsWith('#')){continue};$row=$line -split "`t"
  if($row.Count -ne 2 -or $row[0] -notmatch '^[a-fA-F0-9]{64}$' -or $known.ContainsKey($row[1])){
   H024-Fail 'H024.TransportIdentity' (L11-T 'ui.5982922962e2cf42')
  }
  H024-Path $Package $row[1]|Out-Null;$known[$row[1]]=$row[0].ToLowerInvariant()
 }
 foreach($entry in @($relative,'installer/h024/payload.json','installer/components.json','BUILD-INFO.json')){
  $file=H024-Path $Package $entry
  if(-not $known.ContainsKey($entry) -or -not(Test-Path -LiteralPath $file -PathType Leaf) -or
     (H024-Hash $file) -cne $known[$entry]){H024-Fail 'H024.TransportIdentity' (L11-T 'ui.5982922962e2cf42')}
  if($entry -ne $relative -and (Get-Item -LiteralPath $file).Length -gt 4194304){H024-Fail 'H024.TransportIdentity' (L11-T 'ui.5982922962e2cf42')}
 }
 $build=H024-Read (H024-Path $Package 'BUILD-INFO.json');L11-Required $build @('source_revision','helper_host')
 if($build.source_revision -cne $payload.source_revision -or (H024-Json $build.helper_host) -cne (H024-Json $helper)){
  H024-Fail 'H024.TransportIdentity' (L11-T 'ui.5982922962e2cf42')
 }
 $transport=@($payload.x86_transport|Where-Object {$_.path -ceq $relative})
 if($transport.Count -ne 1){H024-Fail 'H024.TransportIdentity' (L11-T 'ui.5982922962e2cf42')}
 $record=$transport[0];L11-Required $record @('path','bytes','sha256','machine','role','inherited_pinned_binary','source_revision')
 if($record.bytes -ne $helper.bytes -or $record.sha256 -cne $digest -or $record.machine -cne 'AMD64' -or
    $record.role -cne 'helper-process' -or $record.inherited_pinned_binary -isnot [bool] -or
    $record.inherited_pinned_binary -ne $helper.inherited_pinned_binary -or $record.source_revision -cne $helper.source_revision){
  H024-Fail 'H024.TransportIdentity' (L11-T 'ui.5982922962e2cf42')
 }
 $catalog=H024-Read (H024-Path $Package 'installer/components.json')
 L11-Required $catalog @('schema','product','series','source_revision','components')
 if($catalog.schema -ne 1 -or $catalog.product -cne 'Lemmylevni' -or $catalog.series -cne '1.1' -or $catalog.source_revision -cne $payload.source_revision){
  H024-Fail 'H024.TransportIdentity' (L11-T 'ui.5982922962e2cf42')
 }
 $bridges=@($catalog.components|Where-Object {$_.id -ceq 'bridges'})
 if($bridges.Count -ne 1){H024-Fail 'H024.TransportIdentity' (L11-T 'ui.5982922962e2cf42')}
 $bridge=$bridges[0];L11-Required $bridge @('abi','requires','files','helper_host');L11-Required $bridge.requires @('core')
 if($bridge.abi -cne 'Bridge1' -or $bridge.requires.core -cne 'L11Core1' -or (H024-Json $bridge.helper_host) -cne (H024-Json $helper)){
  H024-Fail 'H024.TransportIdentity' (L11-T 'ui.5982922962e2cf42')
 }
 $files=@($bridge.files|Where-Object {$_.path -ceq $name})
 if($files.Count -ne 1){H024-Fail 'H024.TransportIdentity' (L11-T 'ui.5982922962e2cf42')}
 $file=$files[0];L11-Required $file @('path','source','scope','selector','architecture','sha256','bytes','exports_sha256')
 if($file.source -cne $relative -or $file.scope -cne 'runtime' -or $file.selector -cne 'x86' -or
    $file.architecture -cne 'x64' -or $file.sha256 -cne $digest -or $file.bytes -ne $helper.bytes -or
    $file.exports_sha256 -cne $pe.exports_sha256){H024-Fail 'H024.TransportIdentity' (L11-T 'ui.5982922962e2cf42')}
}
function Assert-H024Transport($Package,$Layout){
 if($Layout.architecture -ne 'x86'){return}
 $pins=@{'d3d9.dll'='dbc24f61836fc42767a860230cdbeda783dc906f8d304c14d13b03f4846ae994';'dxgi.dll'='8c4e71f6cf4284feceeb3c5d4081802bb948e5b53ab01cf377a2ad832ae7783f';'opengl32.dll'='2937802b75c48b45473be318e26785d53d85d10d3bec95b55f8727085b14ea7d'}
 foreach($name in @($Layout.proxy)){
  $path=H024-Path $Package ('opennr/x86/'+$name);$pe=Get-H024Pe $path
  if((H024-Hash $path) -ne $pins[$name] -or $pe.bit -ne 32 -or -not $pe.is_dll){H024-Fail 'H024.TransportIdentity' (L11-T 'ui.5982922962e2cf42')}
 }
 Assert-H024HelperIdentity $Package
 $core=Get-H024Pe (H024-Path $Package 'opennr/OptiScaler.dll')
 if($core.bit -ne 64 -or -not $core.is_dll){H024-Fail 'H024.HostArchitecture' (L11-T 'ui.100cdaf896077ef2')}
}
function Assert-H024LegacyTransport($Game,$Layout){
 # An old classic journal can own a different active proxy. Retiring that
 # journal while leaving its proxy would enable two transports. Do not guess
 # which original/user bytes to remove: the classic uninstaller owns that move.
 foreach($name in @('lemmylevni-install.txt','lemmylevni-opennr-kurulum.txt','dlssnr-amd-install.txt')){
  $journal=H024-Path $Game $name;if(-not(Test-Path -LiteralPath $journal -PathType Leaf)){continue}
  foreach($line in Get-Content -LiteralPath $journal){
   $line=$line.TrimStart([char]0xFEFF)
   # Modern-Replay owns every accepted record: B restores a backup; F/D/N/L
   # remove the recorded path. Only an active top-level file can be a proxy.
   if($line -match '^[FBDNL] (d3d9\.dll|dxgi\.dll|opengl32\.dll|version\.dll|winmm\.dll|winhttp\.dll)$'){
    $proxy=$Matches[1]
    if($proxy -ine $Layout.proxy -and (Test-Path -LiteralPath (H024-Path $Game $proxy) -PathType Leaf)){H024-Fail 'H024.TransportConflict' (L11-T 'ui.f0b46e6bbe63d1fa' @($proxy))}
   }
  }
 }
 # Modern/Daniel journals also declare their owned roots. A different active
 # proxy must be restored by that installer's uninstaller before entry changes.
 foreach($name in @('lemmylevni-modern.json','lemmylevni-daniel09.json')){
  $journal=H024-Path $Game $name;if(-not(Test-Path -LiteralPath $journal -PathType Leaf)){continue}
  $record=H024-Read $journal
  foreach($proxy in @($record.roots)){
   if($proxy -in @('d3d9.dll','dxgi.dll','opengl32.dll','version.dll','winmm.dll','winhttp.dll') -and
      $proxy -ine $Layout.proxy -and (Test-Path -LiteralPath (H024-Path $Game $proxy) -PathType Leaf)){
    H024-Fail 'H024.TransportConflict' (L11-T 'entry.legacy_transport_conflict' @($proxy))
   }
  }
 }
}
