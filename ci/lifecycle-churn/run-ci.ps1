param([Parameter(Mandatory=$true)][ValidateSet('prepare','smoke','soak','export')][string]$Phase)
$ErrorActionPreference='Stop'
$root=(Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$out=Join-Path $env:RUNNER_TEMP 'lemmylevni-lifecycle-r6'
Push-Location $root
try {
 if ($Phase -eq 'prepare') {
  git config --global core.autocrlf false
  if ($LASTEXITCODE -ne 0) { throw 'git config failure' }
  if ((& git hash-object -- 'ci/lifecycle-churn/lifecycle.cpp').Trim() -cne 'be001d1219ba1feb211907476ec86b0cee6939e7') { throw 'R6 native source changed' }
  if ((& git hash-object -- 'ci/lifecycle-churn/verify.py').Trim() -cne '6ee20b027c90a9ea282fdeacbc0e78e35d0e50b9') { throw 'R6 verifier changed' }
  python -B ./ci/lifecycle-churn/verify.py --self-test
  if ($LASTEXITCODE -ne 0) { throw 'oracle failed mutation self-test' }
  if (Test-Path $out) { throw 'evidence output exists' }
  New-Item -ItemType Directory -Path $out | Out-Null
  $vswhere=Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Microsoft Visual Studio/Installer/vswhere.exe'
  $vs=& $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
  if (-not $vs) { throw 'MSVC missing' }
  & (Join-Path $vs 'Common7/Tools/Launch-VsDevShell.ps1') -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
  $src=(Resolve-Path ./ci/lifecycle-churn/lifecycle.cpp).Path
  $exe=Join-Path $out 'lifecycle.exe'
  $cmd=@('/nologo','/std:c++20','/O2','/W4','/EHsc','/MD','/utf-8',$src,"/Fe:$exe",'/link','d3d12.lib','dxgi.lib','dxguid.lib','user32.lib')
  Push-Location $out
  try {
   $log=@(& cl.exe @cmd 2>&1);$code=$LASTEXITCODE
   $log | Set-Content -LiteralPath (Join-Path $out 'compile.log') -Encoding utf8NoBOM
   if ($code -ne 0) { $log | Write-Host;throw "MSVC exit $code" }
  } finally { Pop-Location }
  $record=[ordered]@{
   schema='Lemmylevni.R6Build.1';run=$env:GITHUB_RUN_ID;sha=$env:GITHUB_SHA;ref=$env:GITHUB_REF
   runner=$env:ImageVersion;os=[Environment]::OSVersion.VersionString;compiler=(Get-Command cl.exe).Source
   production='0682aaf702b94386e37fbe94720b37cd69c7f7ad'
   sourceSha256=(Get-FileHash -LiteralPath $src -Algorithm SHA256).Hash.ToLowerInvariant()
   binarySha256=(Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLowerInvariant()
   hostUsed=$false;rx9070xtUsed=$false;actualGameUsed=$false
  }
  [IO.File]::WriteAllText((Join-Path $out 'build.json'),($record|ConvertTo-Json -Depth 5))
  Write-Host "R6_COMPILED sourceSha=$($record.sourceSha256) binarySha=$($record.binarySha256)"
 } elseif ($Phase -eq 'smoke' -or $Phase -eq 'soak') {
  $p=[Diagnostics.Process]::new()
  $p.StartInfo.FileName=Join-Path $out 'lifecycle.exe'
  $p.StartInfo.WorkingDirectory=$out
  $p.StartInfo.UseShellExecute=$false
  $p.StartInfo.RedirectStandardOutput=$true
  $p.StartInfo.RedirectStandardError=$true
  foreach($arg in @('--mode',$Phase,(Join-Path $out "$Phase.jsonl"))) { $p.StartInfo.ArgumentList.Add($arg) }
  $null=$p.Start()
  $stdout=$p.StandardOutput.ReadToEndAsync();$stderr=$p.StandardError.ReadToEndAsync()
  $limit=if ($Phase -eq 'smoke') { 290000 } else { 420000 }
  $done=$p.WaitForExit($limit)
  if (-not $done) { $p.Kill($true);$p.WaitForExit() }
  $code=$p.ExitCode;$p.Dispose()
  [IO.File]::WriteAllText((Join-Path $out "$Phase.json"),$stdout.GetAwaiter().GetResult())
  [IO.File]::WriteAllText((Join-Path $out "$Phase.stderr.log"),$stderr.GetAwaiter().GetResult())
  [IO.File]::WriteAllText((Join-Path $out "$Phase.exit"),[string]$code)
  Write-Host "R6_$Phase exit=$code timeout=$(-not $done)"
  Get-Content -LiteralPath (Join-Path $out "$Phase.json")
  if (-not $done -or $code -ne 0) {
   Get-Content -LiteralPath (Join-Path $out "$Phase.stderr.log")
   throw "R6 $Phase native failed"
  }
  $verification=@(python -B ./ci/lifecycle-churn/verify.py --summary (Join-Path $out "$Phase.json") --events (Join-Path $out "$Phase.jsonl"))
  $checkCode=$LASTEXITCODE
  $verification | Set-Content -LiteralPath (Join-Path $out "$Phase-verification.json") -Encoding utf8NoBOM
  $verification | Write-Host
  if ($checkCode -ne 0) { throw "R6 $Phase semantic verifier rejected trace" }
 } else {
  if (Test-Path -LiteralPath $out) {
   python -B ./ci/lifecycle-churn/emit_evidence.py --root $out
   if ($LASTEXITCODE -ne 0) { throw 'R6 raw evidence export incomplete' }
  } else { Write-Host 'R6_NO_EVIDENCE_ROOT' }
 }
} finally { Pop-Location }
