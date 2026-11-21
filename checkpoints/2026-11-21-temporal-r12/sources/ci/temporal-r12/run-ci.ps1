param([Parameter(Mandatory=$true)][ValidateSet('prepare','bad-age','bad-ghost','smoke','soak','export')][string]$Phase)
$ErrorActionPreference='Stop'
$root=(Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$out=Join-Path $env:RUNNER_TEMP 'lemmylevni-temporal-r12'
Push-Location $root
try {
 if($Phase -eq 'prepare'){
  git config --global core.autocrlf false
  if($LASTEXITCODE -ne 0){throw 'git config'}
  if((& git hash-object -- ci/temporal-r12/main.cpp).Trim() -cne '460b7e01544ea0c575cade02092d86120852c710'){throw 'R12 main source unpinned'}
  if((& git hash-object -- ci/temporal-r12/verify.py).Trim() -cne 'c43410c3f6aa122169dba9b1746de294bd2eddba'){throw 'R12 verifier unpinned'}
  if((& git hash-object -- ci/backbuffer-r11/verify.py).Trim() -cne 'c7aa76ba2257cd90fc37d4ad661d0aa78ba988d0'){throw 'R11 inherited oracle unpinned'}
  if((& git hash-object -- ci/lifecycle-churn/lifecycle.cpp).Trim() -cne '139ecc4e842af198ce5f3d34b91a2e046922529a'){throw 'R7 native dependency unpinned'}
  if((& git hash-object -- ci/lifecycle-churn/verify.py).Trim() -cne 'bb8b3ce0fc0ef2f9d2ddfae4a2cd47de332722ba'){throw 'R7 oracle dependency unpinned'}
  if((& git hash-object -- ci/backbuffer-r10/verify.py).Trim() -cne '5f1edeab8cfff13e0a2a00f04f3729281e85f27d'){throw 'inherited R10 oracle unpinned'}
  python -B ./ci/temporal-r12/verify.py --self-test
  if($LASTEXITCODE -ne 0){throw 'R12 oracle preflight failed'}
  if(Test-Path $out){throw 'evidence output already exists'}
  New-Item -ItemType Directory -Path $out | Out-Null
  $vswhere=Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Microsoft Visual Studio/Installer/vswhere.exe'
  $vs=& $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
  if(-not $vs){throw 'MSVC missing'}
  & (Join-Path $vs 'Common7/Tools/Launch-VsDevShell.ps1') -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
  $src=(Resolve-Path ./ci/temporal-r12/main.cpp).Path
  $exe=Join-Path $out 'temporal-scene.exe'
  $args=@('/nologo','/std:c++20','/O2','/W4','/EHsc','/MD','/utf-8',$src,"/Fe:$exe",'/link','d3d12.lib','dxgi.lib','dxguid.lib','user32.lib','d3dcompiler.lib')
  Push-Location $out
  try{
   $compile=@(& cl.exe @args 2>&1);$code=$LASTEXITCODE
   $compile|Set-Content -LiteralPath (Join-Path $out 'compile.log') -Encoding utf8NoBOM
   if($code -ne 0){$compile|Write-Host;throw "MSVC exit $code"}
  }finally{Pop-Location}
  $record=[ordered]@{schema='Lemmylevni.R12Build.1';run=$env:GITHUB_RUN_ID;sha=$env:GITHUB_SHA;ref=$env:GITHUB_REF
   os=[Environment]::OSVersion.VersionString;image=$env:ImageVersion
   production='0682aaf702b94386e37fbe94720b37cd69c7f7ad'
   cppSha256=(Get-FileHash -LiteralPath $src -Algorithm SHA256).Hash.ToLowerInvariant()
   exeSha256=(Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLowerInvariant()
   privateHost=$false;physicalGpu=$false;actualGame=$false}
  [IO.File]::WriteAllText((Join-Path $out 'build.json'),($record|ConvertTo-Json -Depth 5))
  Write-Host "R12_COMPILED source=$($record.cppSha256) exe=$($record.exeSha256)"
 }elseif($Phase -eq 'bad-age' -or $Phase -eq 'bad-ghost' -or $Phase -eq 'smoke' -or $Phase -eq 'soak'){
  $p=[Diagnostics.Process]::new()
  $p.StartInfo.FileName=Join-Path $out 'temporal-scene.exe'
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
  Write-Host "R12_$Phase exit=$code timeout=$(-not $done)"
  if($Phase -in @('bad-age','bad-ghost')){
    if(-not $done -or $code -ne 17 -or -not $errText.Contains('TEMPORAL_FRAME_MISMATCH')){throw 'expected pixel mismatch not detected'}
    Write-Host 'R12_BAD_PIXEL_POSITIVE_REJECTION'
  }else{
    Write-Host $outText
    if(-not $done -or $code -ne 0){Write-Host $errText;throw "R12 $Phase native failed"}
    $v=@(python -B ./ci/temporal-r12/verify.py --summary (Join-Path $out "$Phase.json") --events (Join-Path $out "$Phase.jsonl"))
    $vcode=$LASTEXITCODE
    $v|Set-Content -LiteralPath (Join-Path $out "$Phase-verification.json") -Encoding utf8NoBOM
    $v|Write-Host
    if($vcode -ne 0){throw "R12 $Phase verification failed"}
  }
 }else{
  if(Test-Path $out){
   python -B ./ci/temporal-r12/emit.py --root $out
   if($LASTEXITCODE -ne 0){throw 'R12 evidence export incomplete'}
  }else{Write-Host 'R12_NO_EVIDENCE'}
 }
}finally{Pop-Location}
