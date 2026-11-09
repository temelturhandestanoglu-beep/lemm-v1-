# Lemmylevni 1.3: dlssnr-amd.ini [Network] Optimized is 1 by default. A file from an earlier package is moved over
# once; the marker line written with it keeps a later choice of 0 through reinstalls. A file that is not valid UTF-8
# or cannot be read is left as it is.
function H024-OptimizedDefault($Runtime){
 $path=Join-Path $Runtime 'dlssnr-amd.ini';$marker='; Optimized varsayilani: 1 (Lemmylevni 1.3)'
 if(-not(Test-Path -LiteralPath $path -PathType Leaf)){return}
 try{
  $raw=[IO.File]::ReadAllBytes($path);$skip=0
  if($raw.Length -ge 3 -and $raw[0] -eq 0xEF -and $raw[1] -eq 0xBB -and $raw[2] -eq 0xBF){$skip=3}
  $text=(New-Object Text.UTF8Encoding($false,$true)).GetString($raw,$skip,$raw.Length-$skip)
  if($text.Contains($marker)){return}
  $nl="`n";if($text.Contains("`r`n")){$nl="`r`n"}
  $lines=New-Object 'System.Collections.Generic.List[string]'
  foreach($l in [regex]::Split($text,"`r?`n")){$lines.Add($l)}
  $section='';$found=$false;$end=-1;$set=-1
  for($i=0;$i -lt $lines.Count;$i++){
   if($lines[$i] -match '^\s*\[([^\]]+)\]'){
    if($section -eq 'network' -and $end -lt 0){$end=$i}
    $section=$Matches[1].Trim().ToLowerInvariant();if($section -eq 'network'){$found=$true}
   }elseif($section -eq 'network' -and $lines[$i] -match '^\s*optimized\s*='){$lines[$i]='Optimized = 1';if($set -lt 0){$set=$i}}
  }
  if($set -ge 0){$lines.Insert($set,$marker)}
  elseif($found){
   if($end -lt 0){$end=$lines.Count}
   while($end -gt 0 -and -not $lines[$end-1].Trim()){$end--}
   $lines.Insert($end,'Optimized = 1');$lines.Insert($end,$marker)
  }else{
   if($lines.Count -gt 0 -and $lines[$lines.Count-1] -eq ''){$lines.RemoveAt($lines.Count-1)}
   $lines.Add('');$lines.Add('[Network]');$lines.Add($marker);$lines.Add('Optimized = 1');$lines.Add('')
  }
  [IO.File]::WriteAllText($path,[string]::Join($nl,$lines.ToArray()),(New-Object Text.UTF8Encoding($skip -eq 3)))
 }catch{}
}
