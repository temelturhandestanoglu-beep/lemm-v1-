# Lemmylevni 1.3.5: read-only evidence, inspired by OpenNR-Installer's executable selection.
# Uses the existing bounded PE parser; imports are possible API evidence, never proof of the running API.
function Get-L135ExecutableEvidence([string]$Path){
 $name=[IO.Path]::GetFileName($Path)
 $suspect=$name -match '(?i)(launcher|crash|unins|setup|redist|updater|helper|optiscalerdx9host|person-worker)'
 try{
  $pe=Get-H024Pe (H024-Plain $Path) -Imports
  if($pe.is_dll){throw [IO.InvalidDataException]::new()}
  $apis=@();$map=[ordered]@{'d3d9.dll'='D3D9';'d3d10.dll'='D3D10';'d3d10_1.dll'='D3D10.1';'d3d11.dll'='D3D11';'d3d12.dll'='D3D12';'opengl32.dll'='OpenGL';'vulkan-1.dll'='Vulkan'}
  foreach($key in $map.Keys){if(@($pe.imports) -contains $key){$apis+=,$map[$key]}}
  if(-not $apis.Count -and @($pe.imports) -contains 'dxgi.dll'){$apis+=,'DXGI (D3D version unknown)'}
  return [pscustomobject][ordered]@{path=$Path;state='pe-read';bits=$pe.bit;apis=@($apis);directImports=@($pe.direct_imports);delayImports=@($pe.delay_imports);launcherSuspected=[bool]$suspect;runningApiVerified=$false}
 }catch{return [pscustomobject][ordered]@{path=$Path;state='invalid-pe';bits=0;apis=@();directImports=@();delayImports=@();launcherSuspected=[bool]$suspect;runningApiVerified=$false}}
}
function Read-L135LogTail([string]$Path){
 $path=H024-Plain $Path
 $stream=[IO.File]::Open($path,[IO.FileMode]::Open,[IO.FileAccess]::Read,([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
 try{
  $take=[int][Math]::Min($stream.Length,524288);$truncated=$stream.Length -gt $take
  [void]$stream.Seek(-$take,[IO.SeekOrigin]::End);$bytes=New-Object byte[] $take;$read=0
  while($read -lt $take){$n=$stream.Read($bytes,$read,$take-$read);if(-not $n){break};$read+=$n}
  $text=[Text.Encoding]::UTF8.GetString($bytes,0,$read)
  if($truncated){$newline=$text.IndexOf("`n");$text=if($newline -ge 0){$text.Substring($newline+1)}else{''}}
  return [pscustomobject]@{text=$text;truncated=$truncated;path=$path;modifiedUtc=[IO.File]::GetLastWriteTimeUtc($path).ToString('o')}
 }finally{$stream.Dispose()}
}
function Convert-L135Fields([string]$Line){
 $fields=[ordered]@{}
 foreach($m in [regex]::Matches($Line,'([A-Za-z][A-Za-z0-9]*)=([^\s]+)')){$fields[$m.Groups[1].Value]=$m.Groups[2].Value}
 return $fields
}
function Get-L135Diagnosis([string]$Target){
 $Target=H024-Plain $Target;$folder=Split-Path -Parent $Target
 $exe=Get-L135ExecutableEvidence $Target;$candidates=@()
 # Bounded, explicit common native-game directories. Never follow links or execute candidates.
 $dirs=@($folder,(Join-Path $folder 'Binaries/Win64'),(Join-Path $folder 'Binaries/Win32'),(Join-Path $folder 'bin/x64'),(Join-Path $folder 'bin/x86'))
 $children=@(Get-ChildItem -LiteralPath $folder -Directory -ErrorAction SilentlyContinue|Where-Object { -not ($_.Attributes -band [IO.FileAttributes]::ReparsePoint)}|Select-Object -First 32)
 foreach($child in $children){$dirs+=(Join-Path $child.FullName 'Binaries/Win64');$dirs+=(Join-Path $child.FullName 'Binaries/Win32')}
 foreach($dir in $dirs){
  if(-not [IO.Directory]::Exists($dir)){continue}
  try{$plain=H024-Plain $dir}catch{continue}
  foreach($file in @(Get-ChildItem -LiteralPath $plain -Filter '*.exe' -File -ErrorAction SilentlyContinue|Select-Object -First 32)){
   if($candidates.Count -ge 64){break};if($file.FullName -eq $Target){continue}
   $item=Get-L135ExecutableEvidence $file.FullName
   if($item.state -eq 'pe-read' -and -not $item.launcherSuspected -and $item.apis.Count){$candidates+=,$item}
  }
 }
 $logs=@();$latestContinuity='';$latestTiming='';$latestAt=[DateTime]::MinValue
 foreach($base in @($folder,(Join-Path $folder 'OptiScaler64'))){
  foreach($name in @('OptiScaler.log','dx9-host.log','dxgi-x86.log','d3d9-x86.log','mochizuki_nr.log')){
   $path=Join-Path $base $name;if(-not [IO.File]::Exists($path)){continue}
   try{$tail=Read-L135LogTail $path}catch{continue}
   $stamp=[DateTime]::Parse($tail.modifiedUtc).ToUniversalTime()
   $logs+=,[pscustomobject]@{path=$tail.path;modifiedUtc=$tail.modifiedUtc;truncated=$tail.truncated}
   if($name -eq 'OptiScaler.log' -and $stamp -ge $latestAt){
    # Only the newest host log supplies NR status; do not mix counters between sessions/files.
    $latestAt=$stamp;$latestContinuity='';$latestTiming=''
    foreach($line in ($tail.text -split "`n")){
     if($line.Contains('NR-CONTINUITY ')){$latestContinuity=$line;$latestTiming=''}
     if($line.Contains('NR-TIMING-135 ') -and $latestContinuity){$latestTiming=$line}
    }
   }
  }
 }
 $fields=Convert-L135Fields $latestContinuity;$timing=Convert-L135Fields $latestTiming
 $state=if($logs.Count){'log-without-nr-evidence'}else{'no-log'}
 if($timing.Contains('ctx') -and $fields.Contains('ctx') -and $timing['ctx'] -cne $fields['ctx']){$timing=[ordered]@{}}
 if($fields.Contains('reason') -and [string]$fields['reason'] -match '^(?:[0-9]|1[0-2])$'){
  switch([string]$fields['reason']){'0'{$state='nr-off'};'1'{$state='nr-submission-seen'};'2'{$state='nr-bypass'};'3'{$state='nr-submission-unknown'};default{$state='nr-no-output'}}
 }
 return [pscustomobject][ordered]@{schema=1;version='1.4.1';executable=$exe;candidates=@($candidates);session=[ordered]@{state=$state;gpuVerified=$false;runningGameVerified=$false;ageHours=$(if($latestAt -ne [DateTime]::MinValue){[Math]::Max(0,([DateTime]::UtcNow-$latestAt).TotalHours)}else{$null});continuity=$fields;timing=$timing;logs=@($logs)}}
}
function Get-L135Text([string]$Language,[string]$Key){
 $locale=if($Language -eq 'en'){'diagnostics.en-US.json'}else{'diagnostics.tr-TR.json'}
 $catalog=Get-Content -LiteralPath (Join-Path $PSScriptRoot $locale) -Raw -Encoding UTF8|ConvertFrom-Json
 return [string]$catalog.PSObject.Properties[$Key].Value
}
function Get-L135ApiText([string]$Language,[string[]]$Apis){
 $unknown=Get-L135Text $Language 'dxgi-version-unknown'
 $labels=foreach($api in $Apis){if($api -ceq 'DXGI (D3D version unknown)'){$unknown}else{$api}}
 return ($labels -join ', ')
}
function Show-L135Diagnosis($Report,[string]$Language='tr'){
 $e=$Report.executable;$template=Get-L135Text $Language 'exe'
 $apiText=Get-L135ApiText $Language $e.apis;$stateText=Get-L135Text $Language $e.state
 Write-Host ($template -f $e.path,$e.bits,$apiText,$stateText)
 if($e.launcherSuspected){$message=Get-L135Text $Language 'launcher';Write-Host $message}
 foreach($candidate in $Report.candidates){$template=Get-L135Text $Language 'candidate';$apiText=Get-L135ApiText $Language $candidate.apis;Write-Host ($template -f $candidate.path,$candidate.bits,$apiText)}
 $template=Get-L135Text $Language 'session';$stateText=Get-L135Text $Language $Report.session.state
 Write-Host ($template -f $stateText)
 $message=Get-L135Text $Language 'limits';Write-Host $message
 if($null -ne $Report.session.ageHours){$template=Get-L135Text $Language 'age';Write-Host ($template -f $Report.session.ageHours)}
 if($Report.session.timing.Count){Write-Host ($Report.session.timing|ConvertTo-Json -Compress)}
}
