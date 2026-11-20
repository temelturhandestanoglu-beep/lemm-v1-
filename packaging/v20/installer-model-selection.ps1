# Config::readBool reads CSimpleIniA values. Inline comments and quotes are
# part of a value. Only true/false override a flag's own Config.h default.
function Get-L20OptiMochiFlags($Path){
 $defaults=@{MochizukiInt4=$false;MochizukiAco=$true;MochizukiOriginalModel=$false}
 $flags=$defaults.Clone()
 if(-not (Test-Path -LiteralPath $Path -PathType Leaf)){return $flags}
 $bytes=[IO.File]::ReadAllBytes($Path)
 $offset=0
 if($bytes.Length -ge 3 -and $bytes[0] -eq 0xef -and $bytes[1] -eq 0xbb -and $bytes[2] -eq 0xbf){$offset=3}
 # All relevant keys and boolean literals are ASCII. A non-ASCII byte cannot
 # match them. SimpleIni stops at a NUL and trims only space/tab within a line.
 $text=[Text.Encoding]::ASCII.GetString($bytes,$offset,$bytes.Length-$offset)
 $nul=$text.IndexOf([char]0)
 if($nul -ge 0){$text=$text.Substring(0,$nul)}
 $space=[char[]]" `t"
 $comparison=[StringComparison]::OrdinalIgnoreCase
 $inSection=$false
 $pendingHeader=$false
 foreach($raw in [regex]::Split($text,'\r\n|\r|\n')){
  $line=$raw.Trim($space)
  if(-not $line.Length){continue}
  if($pendingHeader -or $line[0] -eq '['){
   if(-not $pendingHeader){$line=$line.Substring(1).TrimStart($space)}
   # SimpleIni skips whitespace, including newlines, directly after '['.
   $pendingHeader=$line.Length -eq 0
   $close=$line.IndexOf(']')
   $inSection=$close -ge 0 -and $line.Substring(0,$close).TrimEnd($space).Equals('DlssNr',$comparison)
   continue
  }
  if(-not $inSection){continue}
  $equals=$line.IndexOf('=')
  if($equals -lt 1){continue}
  $key=$line.Substring(0,$equals).TrimEnd($space)
  if(-not $flags.ContainsKey($key)){continue}
  $value=$line.Substring($equals+1).TrimStart($space)
  if($value.Equals('true',$comparison)){$flags[$key]=$true}
  elseif($value.Equals('false',$comparison)){$flags[$key]=$false}
  else{$flags[$key]=$defaults[$key]}
 }
 return $flags
}

# The two INIs can have different physical roots during a component update.
# Presence decides the runtime preference. Only a pinned model can satisfy it.
function Get-L20MochiRequirements($OptiIni,$NetworkIni,[bool]$ClassicPresent){
 $flags=Get-L20OptiMochiFlags $OptiIni
 if($flags.MochizukiInt4 -and $flags.MochizukiAco){return @('dlssnr.bin','dlssnr-int4.bin')}
 if($flags.MochizukiOriginalModel){return 'dlssnr.bin'}
 if(-not $ClassicPresent){return 'dlssnr-small.bin'}

 # Match lemmy::Parse and its 16 MiB UTF-8 read limit. Absent Model means Old,
 # whereas an explicitly empty or unrecognized value selects Small.
 $model='old'
 if((Test-Path -LiteralPath $NetworkIni -PathType Leaf) -and (Get-Item -LiteralPath $NetworkIni).Length -le 16MB){
  $section=''
  $text=[Text.Encoding]::UTF8.GetString([IO.File]::ReadAllBytes($NetworkIni))
  foreach($line in $text.Split([char]10)){
   if($line.Length -and $line[0] -eq [char]0xfeff){$line=$line.Substring(1)}
   # Runtime keys are ASCII byte tokens. Unicode spaces and ignorable
   # characters in an explicit value must not turn an unknown model into Old.
   $line=($line -replace '[;#].*$','' -replace '[^\x00-\x7f]','?').Trim()
   if($line.StartsWith('[')){
    $section=($line.Substring(1) -split '\]',2)[0].Trim()
   }elseif($section.Equals('network',[StringComparison]::OrdinalIgnoreCase)){
    $pair=$line -split '=',2
    if($pair.Count -eq 2 -and $pair[0].Trim().Replace(' ','').Equals('model',[StringComparison]::OrdinalIgnoreCase)){$model=$pair[1].Trim()}
   }
  }
 }
 if($model.ToLowerInvariant() -cmatch '\A(cc_silver_aardwold(?:_optimized)?|optimized|old|310\.8|original)\z'){return 'dlssnr.bin'}
 return 'dlssnr-small.bin'
}

function Get-L20ModelPins {
 return @{'dlssnr-small.bin'='7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33';'dlssnr.bin'='2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd';'dlssnr-int4.bin'='22a0e2d3db1c2101a67e0d9aad066e0916afbc32cba47820f5ad24d46602319c'}
}

function Get-L20RefreshPath($Game,$Stage,$Layout,$Roots,$Name){
 $relative=L11-GameRelative $Layout runtime $Name
 $base=if(($relative -split '/')[0] -in $Roots){$Stage}else{$Game}
 return H024-Path $base $relative
}
