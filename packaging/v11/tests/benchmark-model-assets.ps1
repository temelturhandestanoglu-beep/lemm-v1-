# Measures the real cached model preparation phase with three synthetic weights.
# The digest adapter only translates exact fixture identities to production pins.
param([Parameter(Mandatory=$true)][string]$Source,[Parameter(Mandatory=$true)][string]$Work,
      [ValidateRange(1,100)][int]$Iterations=7,[ValidateRange(1,1073741824)][long]$Bytes=67108864)
$ErrorActionPreference='Stop'
$installer=Join-Path $Source 'packaging/h024/overlay/installer'
. (Join-Path $installer 'h024/transaction.ps1')
. (Join-Path $installer 'h024/assets.ps1')
. (Join-Path $installer 'modern.ps1')
. (Join-Path $installer 'common.ps1')
$script:realHash=${function:H024-Hash}
$script:pins=@{}
$work=[IO.Path]::GetFullPath($Work)
if(Test-Path -LiteralPath $work){throw 'Use a fresh benchmark work directory.'}
$game=Join-Path $work 'oyun çığ'
$models=Join-Path $game 'dlssnr-amd'
$pkg=Join-Path $work 'paket'
$env:LOCALAPPDATA=Join-Path $work 'empty-localappdata'
[IO.Directory]::CreateDirectory($models)|Out-Null
[IO.Directory]::CreateDirectory($pkg)|Out-Null
$files=[ordered]@{'dlssnr-small.bin'='7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33';'dlssnr.bin'='2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd';'dlssnr-int4.bin'='22a0e2d3db1c2101a67e0d9aad066e0916afbc32cba47820f5ad24d46602319c'}
$index=0
foreach($name in $files.Keys){
 $index++
 $file=Join-Path $models $name
 $stream=[IO.File]::Open($file,[IO.FileMode]::Create)
 try{
  $random=[Random]::new(137+$index)
  $buffer=[byte[]]::new(1048576)
  for($remaining=$Bytes;$remaining -gt 0;$remaining-=$buffer.Length){$random.NextBytes($buffer);$stream.Write($buffer,0,[Math]::Min($remaining,$buffer.Length))}
 }finally{$stream.Dispose()}
 $script:pins[(& $script:realHash $file)]=$files[$name]
}
function H024-Hash([string]$Path){
 $watch=[Diagnostics.Stopwatch]::StartNew()
 $actual=& $script:realHash $Path
 $watch.Stop()
 $script:hashes.Add([ordered]@{relative=$Path.Substring($work.Length+1);ms=$watch.Elapsed.TotalMilliseconds})
 if($script:pins.ContainsKey($actual)){return $script:pins[$actual]}
 return $actual
}
$rows=@()
for($iteration=0;$iteration -le $Iterations;$iteration++){
 $stage=Join-Path $work 'stage'
 [IO.Directory]::CreateDirectory($stage)|Out-Null
 [IO.File]::WriteAllText((Join-Path $stage 'OptiScaler.ini'),"[DlssNr]`nEnabled=true`nMochizukiInt4=false`n")
 $script:hashes=[Collections.Generic.List[object]]::new()
 $watch=[Diagnostics.Stopwatch]::StartNew()
 $ready=Prepare-H024Assets $pkg $stage $game 'mochizuki' '' '' ''
 $watch.Stop()
 if(-not $ready.mochizuki -or $ready.files.Count -ne 3){throw 'Invalid synthetic benchmark result'}
 foreach($file in $ready.files){if($file.bytes -ne $Bytes){throw 'Invalid synthetic benchmark bytes'}}
 $rows+=[ordered]@{warmup=($iteration -eq 0);iteration=$iteration;total_ms=$watch.Elapsed.TotalMilliseconds;hashes=$script:hashes.ToArray()}
 [IO.Directory]::Delete($stage,$true)
}
[ordered]@{bytes_per_weight=$Bytes;powershell=$PSVersionTable.PSVersion.ToString();rows=$rows}|ConvertTo-Json -Depth 8
