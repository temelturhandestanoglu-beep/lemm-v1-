# VC++ runtime is machine-wide. Never copy its setup EXE into a game's runtime.
function Get-H155VcDecision([string]$Minimum,[string]$Installed,[bool]$WindowsPlatform){
 if(-not $WindowsPlatform){return 'skip-platform'}
 $required=[version]$Minimum;$current=$null
 if([version]::TryParse(($Installed -replace '^v',''),[ref]$current) -and $current -ge $required){return 'ready'}
 return 'install'
}
function Get-H155VcExitState([int]$ExitCode){
 if($ExitCode -eq 0){return 'ready'}
 if($ExitCode -eq 3010){return 'restart-required'}
 return 'failed'
}
function Get-H155VcInstalledVersion{
 $base=$null;$key=$null
 try{
  $base=[Microsoft.Win32.RegistryKey]::OpenBaseKey([Microsoft.Win32.RegistryHive]::LocalMachine,[Microsoft.Win32.RegistryView]::Registry64)
  $key=$base.OpenSubKey('SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64')
  if($key -and $key.GetValue('Installed',0) -eq 1){return [string]$key.GetValue('Version','')}
  return ''
 }finally{if($key){$key.Dispose()};if($base){$base.Dispose()}}
}
function H155-EnsurePrerequisites($Package){
 $manifest=H024-Path $Package 'installer/prerequisites.json'
 if(-not(Test-Path -LiteralPath $manifest -PathType Leaf)){return}
 $catalog=H024-Read $manifest
 if($catalog.schema -ne 1){H024-Fail 'H155.PrerequisiteManifest' (L11-T 'prerequisite.invalid')}
 foreach($item in @($catalog.prerequisites)){
  if($item.id -cne 'vc-runtime-x64' -or $item.path -cne 'prerequisites/VC_redist.x64.exe' -or $item.sha256 -cnotmatch '^[a-f0-9]{64}$'){
   H024-Fail 'H155.PrerequisiteManifest' (L11-T 'prerequisite.invalid')
  }
  $file=H024-Path $Package $item.path
  if((H024-Hash $file) -cne $item.sha256){H024-Fail 'H155.PrerequisiteIdentity' (L11-T 'prerequisite.identity')}
  $windows=[Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT
  $installed=if($windows){Get-H155VcInstalledVersion}else{''}
  if((Get-H155VcDecision $item.minimum_version $installed $windows) -ne 'install'){continue}
  $signature=Get-AuthenticodeSignature -LiteralPath $file
  if($signature.Status -ne 'Valid' -or -not $signature.SignerCertificate -or $signature.SignerCertificate.Subject -notmatch '(^|,\s*)O=Microsoft Corporation(,|$)'){
   H024-Fail 'H155.PrerequisiteSignature' (L11-T 'prerequisite.signature')
  }
  Write-Host (L11-T 'prerequisite.install')
  try{$process=Start-Process -FilePath $file -ArgumentList @('/install','/passive','/norestart') -Verb RunAs -Wait -PassThru}
  catch{H024-Fail 'H155.PrerequisiteLaunch' (L11-T 'prerequisite.failed')}
  $state=Get-H155VcExitState $process.ExitCode
  if($state -eq 'failed'){H024-Fail 'H155.PrerequisiteExit' (L11-T 'prerequisite.exit' @($process.ExitCode))}
  if($state -eq 'restart-required'){Write-Host (L11-T 'prerequisite.restart') -ForegroundColor Yellow}
  if((Get-H155VcDecision $item.minimum_version (Get-H155VcInstalledVersion) $true) -ne 'ready'){
   H024-Fail 'H155.PrerequisiteNotReady' (L11-T 'prerequisite.failed')
  }
 }
}
