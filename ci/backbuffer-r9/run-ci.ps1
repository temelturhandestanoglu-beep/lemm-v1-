param([Parameter(Mandatory=$true)][ValidateSet('prepare','bad-interior','smoke','soak','export')][string]$Phase)
$ErrorActionPreference='Stop'
$root=(Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$out=Join-Path $env:RUNNER_TEMP 'lemmylevni-backbuffer-r9'
Push-Location $root
try {
 if($Phase -eq 'prepare'){
  git config --global core.autocrlf false
  if($LASTEXITCODE -ne 0){throw 'git config'}
  if((& git hash-object -- ci/backbuffer-r9/main.cpp).Trim() -cne 'c711b00004396b304a570226716d0be595ae5164'){throw 'R9 main source unpinned'}
  if((& git hash-object -- ci/backbuffer-r9/verify.py).Trim() -cne '6c6079451a325d83dfe28356c8ab8bc10a378138'){throw 'R9 verifier unpinned'}
  if((& git hash-object -- ci/lifecycle-churn/lifecycle.cpp).Trim() -cne '139ecc4e842af198ce5f3d34b91a2e046922529a'){throw 'R7 native dependency unpinned'}
  if((& git hash-object -- ci/lifecycle-churn/verify.py).Trim() -cne 'bb8b3ce0fc0ef2f9d2ddfae4a2cd47de332722ba'){throw 'R7 oracle dependency unpinned'}
  python -B ./ci/backbuffer-r9/verify.py --self-test
  if($LASTEXITCODE -ne 0){throw 'R9 oracle preflight failed'}
  if(Test-Path $out){throw 'evidence output already exists'}
  New-Item -ItemType Directory -Path $out | Out-Null
  $vswhere=Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Microsoft Visual Studio/Installer/vswhere.exe'
  $vs=& $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
  if(-not $vs){throw 'MSVC missing'}
  & (Join-Path $vs 'Common7/Tools/Launch-VsDevShell.ps1') -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
  $src=(Resolve-Path ./ci/backbuffer-r9/main.cpp).Path
  $exe=Join-Path $out 'backbuffer.exe'
  $args=@('/nologo','/std:c++20','/O2','/W4','/EHsc','/MD','/utf-8',$src,"/Fe:$exe",'/link','d3d12.lib','dxgi.lib','dxguid.lib','user32.lib')
  Push-Location $out
  try{
   $compile=@(& cl.exe @args 2>&1);$code=$LASTEXITCODE
   $compile|Set-Content -LiteralPath (Join-Path $out 'compile.log') -Encoding utf8NoBOM
   if($code -ne 0){$compile|Write-Host;throw "MSVC exit $code"}
  }finally{Pop-Location}
  $record=[ordered]@{schema='Lemmylevni.R9Build.1';run=$env:GITHUB_RUN_ID;sha=$env:GITHUB_SHA;ref=$env:GITHUB_REF
   os=[Environment]::OSVersion.VersionString;image=$env:ImageVersion
   production='0682aaf702b94386e37fbe94720b37cd69c7f7ad'
   cppSha256=(Get-FileHash -LiteralPath $src -Algorithm SHA256).Hash.ToLowerInvariant()
   exeSha256=(Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLowerInvariant()
   privateHost=$false;physicalGpu=$false;actualGame=$false}
  [IO.File]::WriteAllText((Join-Path $out 'build.json'),($record|ConvertTo-Json -Depth 5))
  Write-Host "R9_COMPILED source=$($record.cppSha256) exe=$($record.exeSha256)"
 }elseif($Phase -eq 'bad-interior' -or $Phase -eq 'smoke' -or $Phase -eq 'soak'){
  $p=[Diagnostics.Process]::new()
  $p.StartInfo.FileName=Join-Path $out 'backbuffer.exe'
  $p.StartInfo.WorkingDirectory=$out
  $p.StartInfo.UseShellExecute=$false
  $p.StartInfo.RedirectStandardOutput=$true
  $p.StartInfo.RedirectStandardError=$true
  foreach($arg in @('--mode',$Phase,(Join-Path $out "$Phase.jsonl"))){$p.StartInfo.ArgumentList.Add($arg)}
  $null=$p.Start()
  $stdout=$p.StandardOutput.ReadToEndAsync()
  $stderr=$p.StandardError.ReadToEndAsync()
  $timeout=if($Phase -eq 'soak'){420000}else{290000}
  $done=$p.WaitForExit($timeout)
  if(-not $done){$p.Kill($true);$p.WaitForExit()}
  $code=$p.ExitCode;$p.Dispose()
  $outText=$stdout.GetAwaiter().GetResult()
  $errText=$stderr.GetAwaiter().GetResult()
  [IO.File]::WriteAllText((Join-Path $out "$Phase.json"),$outText)
  [IO.File]::WriteAllText((Join-Path $out "$Phase.stderr.log"),$errText)
  [IO.File]::WriteAllText((Join-Path $out "$Phase.exit"),[string]$code)
  Write-Host "R9_$Phase exit=$code timeout=$(-not $done)"
  if($Phase -eq 'bad-interior'){
    if(-not $done -or $code -ne 17 -or -not $errText.Contains('FULL_FRAME_MISMATCH')){throw 'expected pixel mismatch not detected'}
    Write-Host 'R9_BAD_PIXEL_POSITIVE_REJECTION'
  }else{
    Write-Host $outText
    if(-not $done -or $code -ne 0){Write-Host $errText;throw "R9 $Phase native failed"}
    $v=@(python -B ./ci/backbuffer-r9/verify.py --summary (Join-Path $out "$Phase.json") --events (Join-Path $out "$Phase.jsonl"))
    $vcode=$LASTEXITCODE
    $v|Set-Content -LiteralPath (Join-Path $out "$Phase-verification.json") -Encoding utf8NoBOM
    $v|Write-Host
    if($vcode -ne 0){throw "R9 $Phase verification failed"}
  }
 }else{
  if(Test-Path $out){
   python -B ./ci/backbuffer-r9/emit.py --root $out
   if($LASTEXITCODE -ne 0){throw 'R9 evidence export incomplete'}
  }else{Write-Host 'R9_NO_EVIDENCE'}
 }
}finally{Pop-Location}
