[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$OutDir)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$PSNativeCommandUseErrorActionPreference=$false
$root=$PSScriptRoot
$OutDir=[IO.Path]::GetFullPath($OutDir)
if(Test-Path -LiteralPath $OutDir){throw 'A fresh evidence directory is required.'}
[IO.Directory]::CreateDirectory($OutDir)|Out-Null
$utf8=[Text.UTF8Encoding]::new($false)
function Write-Text([string]$Path,[string]$Value){[IO.File]::WriteAllText($Path,$Value,$utf8)}
function Write-Json([string]$Path,$Value){Write-Text $Path (($Value|ConvertTo-Json -Depth 60)+"`n")}
$summary=[ordered]@{schema=1;passed=$false;compile_pass=$false;windows_executed=$false;source_hashes_verified=$false;capability_preflight_passed=$false;
 actual_vendor_model_tools_executed=$false;vendor_weights=$false;full_installer=$false;full_product=$false;gpu=$false;game=$false}
function Save-Summary{Write-Json (Join-Path $OutDir 'results.json') $summary}
function Invoke-Git([string[]]$Arguments){
 $output=@(& git -C $root @Arguments 2>&1);$code=$LASTEXITCODE
 return [ordered]@{arguments=$Arguments;exit_code=$code;output=(($output|ForEach-Object {$_.ToString()}) -join "`n")}
}
function Verify-Sources($Manifest){
 $rows=@()
 foreach($file in $Manifest.files){
  if([IO.Path]::IsPathRooted($file.package_path) -or $file.package_path -match '(^|[/\\])\.\.([/\\]|$)'){throw 'Unsafe manifest path.'}
  $path=Join-Path $root $file.package_path
  $bytes=[IO.File]::ReadAllBytes($path)
  $actual=(Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
  if($bytes.Length -ne $file.bytes -or $actual -cne $file.sha256){throw ('Pinned input differs: '+$file.package_path)}
  $committed=Invoke-Git @('rev-parse','--verify',('HEAD:ci/model-prepare-native/'+$file.package_path))
  $worktree=Invoke-Git @('hash-object','--no-filters','--',$path)
  if($committed.exit_code -ne 0 -or $worktree.exit_code -ne 0 -or
     $committed.output -cne $file.git_blob -or $worktree.output -cne $file.git_blob){throw ('Git blob identity differs: '+$file.package_path)}
  $rows+=[ordered]@{path=$file.package_path;bytes=$bytes.Length;sha256=$actual;
   committed_blob=$committed;raw_worktree_blob=$worktree}
 }
 $repo=Split-Path -Parent (Split-Path -Parent $root)
 $workflow=Join-Path $repo $Manifest.workflow.path
 if((Get-Item -LiteralPath $workflow).Length -ne $Manifest.workflow.bytes -or
    (Get-FileHash -LiteralPath $workflow -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Manifest.workflow.sha256){throw 'Workflow bytes differ.'}
 $workflowBlob=Invoke-Git @('rev-parse','--verify',('HEAD:'+$Manifest.workflow.path))
 if($workflowBlob.exit_code -ne 0 -or $workflowBlob.output -cne $Manifest.workflow.git_blob){throw 'Committed workflow blob differs.'}
 return ,$rows
}
function Compile-Fixture([string]$Role,[string]$Definition){
 $exe=Join-Path $OutDir ($Role+'.exe')
 $arguments=@('/nologo','/std:c++20','/EHsc','/O2','/W4','/WX','/utf-8','/MT',('/D'+$Definition),
  (Join-Path $root 'model-tool-fixture.cpp'),('/Fo'+(Join-Path $OutDir ($Role+'.obj'))),('/Fe'+$exe))
 Write-Json (Join-Path $OutDir ($Role+'-compile-command.json')) $arguments
 $output=@(& cl.exe @arguments 2>&1);$code=$LASTEXITCODE
 Write-Text (Join-Path $OutDir ($Role+'-compile.log')) (($output|ForEach-Object {$_.ToString()}) -join "`n")
 if($code -ne 0){throw ("Fixture compile failed: $Role ($code)")}
 return [ordered]@{role=$Role;path=$exe;bytes=(Get-Item -LiteralPath $exe).Length;sha256=(Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLowerInvariant()}
}
try{
 Save-Summary
 if(-not $IsWindows){throw 'Real Windows is required.'}
 $manifestPath=Join-Path $root 'source-manifest.json'
 $manifest=Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8|ConvertFrom-Json
 $manifestHash=(Get-FileHash -LiteralPath $manifestPath -Algorithm SHA256).Hash.ToLowerInvariant()
 if($manifest.source_revision -cne 'fa558cc1ae7ff4007118d5fe14b51a8e75c8d355' -or
    $manifest.source_tree -cne '97f89f9af144b39587e6c40faa4f181b43fac191' -or
    @($manifest.legacy_cases).Count -ne 79 -or @($manifest.native_cases).Count -ne 8){throw 'Frozen source/case identity differs.'}
 $before=Verify-Sources $manifest
 Write-Json (Join-Path $OutDir 'source-before.json') $before
 Copy-Item -LiteralPath $manifestPath -Destination (Join-Path $OutDir 'source-manifest.json')
 $summary.source_hashes_verified=$true
 $summary.source_revision=$manifest.source_revision;$summary.source_tree=$manifest.source_tree
 $powershell=Join-Path $env:WINDIR 'System32/WindowsPowerShell/v1.0/powershell.exe'
 if(-not(Test-Path -LiteralPath $powershell -PathType Leaf)){throw 'Windows PowerShell executable is missing.'}
 $python=(Get-Command python.exe -ErrorAction Stop).Source
 $vswhere=Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
 $installation=& $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
 if(-not $installation){throw 'MSVC tools are unavailable.'}
 & (Join-Path $installation 'Common7/Tools/Launch-VsDevShell.ps1') -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
 $compiler=(Get-Command cl.exe -ErrorAction Stop).Source
 $provenance=[ordered]@{
  workflow_commit=((& git -C $root rev-parse HEAD).Trim());production_commit=$manifest.source_revision;
  production_tree=$manifest.source_tree;source_manifest_sha256=$manifestHash;
  os=[Environment]::OSVersion.VersionString;controller_powershell=$PSVersionTable.PSVersion.ToString();
  controller_dotnet=[Runtime.InteropServices.RuntimeInformation]::FrameworkDescription;
  child_powershell=$powershell;child_file_version=(Get-Item -LiteralPath $powershell).VersionInfo.FileVersion;
  compiler=$compiler;compiler_version=(Get-Item -LiteralPath $compiler).VersionInfo.ProductVersion;
  vc_tools_version=$env:VCToolsVersion;windows_sdk_version=$env:WindowsSDKVersion;
  runner_os=$env:RUNNER_OS;runner_image=$env:ImageVersion;python=$python;
  core_autocrlf=Invoke-Git @('config','--show-origin','--get','core.autocrlf');
  code_scope='Unchanged model Prepare/refresh package scripts with owned sentinel files and native PE fixture processes.'
 }
 Write-Json (Join-Path $OutDir 'ci-provenance.json') $provenance
 Push-Location $OutDir
 try{
  $extractor=Compile-Fixture 'extractor' 'LM_EXTRACTOR=1'
  $converter=Compile-Fixture 'converter' 'LM_CONVERTER=1'
 }finally{Pop-Location}
 Write-Json (Join-Path $OutDir 'binary-hashes.json') @($extractor,$converter)
 $summary.compile_pass=$true;$summary.windows_executed=$true;Save-Summary
 $arguments=@('-B',(Join-Path $root 'native-model-driver.py'),'--root',$root,'--out',$OutDir,
  '--powershell',$powershell,'--extractor',$extractor.path,'--converter',$converter.path)
 Write-Json (Join-Path $OutDir 'driver-command.json') $arguments
 $output=@(& $python @arguments 2>&1);$driverExit=$LASTEXITCODE
 Write-Text (Join-Path $OutDir 'driver.log') (($output|ForEach-Object {$_.ToString()}) -join "`n")
 $summary.driver_exit=$driverExit
 $after=Verify-Sources $manifest
 Write-Json (Join-Path $OutDir 'source-after.json') $after
 if((Get-FileHash -LiteralPath $manifestPath -Algorithm SHA256).Hash.ToLowerInvariant() -cne $manifestHash){throw 'Source manifest changed during execution.'}
 $resultsPath=Join-Path $OutDir 'model-results.json'
 if(-not(Test-Path -LiteralPath $resultsPath)){throw 'Model result report missing.'}
 $model=Get-Content -LiteralPath $resultsPath -Raw -Encoding UTF8|ConvertFrom-Json
 $summary.case_count=@($model.cases).Count;$summary.legacy_case_count=@($model.cases|Where-Object {$_.group -eq 'legacy-79'}).Count
 $summary.native_boundary_case_count=@($model.cases|Where-Object {$_.group -eq 'native-boundary'}).Count
 $summary.source_unchanged=$model.source_unchanged
 $capabilityProperty=$model.PSObject.Properties['capability_preflight']
 if($capabilityProperty){$summary.capability_preflight_passed=$model.capability_preflight.passed -eq $true}
 if(-not $summary.capability_preflight_passed){throw 'Windows PowerShell 5.1 capability preflight failed; inspect capability-preflight.json before any model-case result.'}
 $summary.passed=$driverExit -eq 0 -and $model.passed -eq $true -and $summary.case_count -eq 87 -and
  $summary.legacy_case_count -eq 79 -and $summary.native_boundary_case_count -eq 8 -and $model.source_unchanged -eq $true
 Save-Summary
 if(-not $summary.passed){throw 'At least one native model preparation case failed.'}
 Write-Host '79 existing model cases and 8 native process boundaries passed on Windows PowerShell 5.1.'
 exit 0
}catch{
 $summary.passed=$false;$summary.error=$_.Exception.Message;Save-Summary
 Write-Error $_.Exception.Message
 exit 1
}
