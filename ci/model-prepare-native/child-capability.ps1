param([string]$KnownFile,[string]$ExpectedSha256,[string]$Result,[string]$ProbeLabel)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$OutputEncoding=[Console]::OutputEncoding

# This diagnostic must still serialize when Utility autoloading is broken.
# No replacement Get-FileHash, explicit module import or production script is loaded.
function Probe-JsonString([string]$Value){
 $escaped=$Value.Replace('\','\\').Replace('"','\"')
 for($code=0;$code -lt 32;$code++){
  $escaped=$escaped.Replace(([string][char]$code),('\u{0:x4}' -f $code))
 }
 return '"'+$escaped+'"'
}
function Probe-Json($Value){
 if($null -eq $Value){return 'null'}
 if($Value -is [string]){return Probe-JsonString $Value}
 if($Value -is [bool]){if($Value){return 'true'}else{return 'false'}}
 if($Value -is [int] -or $Value -is [long]){return $Value.ToString([Globalization.CultureInfo]::InvariantCulture)}
 if($Value -is [Collections.IDictionary]){
  $parts=@()
  foreach($key in $Value.Keys){$parts+=((Probe-JsonString ([string]$key))+':'+(Probe-Json $Value[$key]))}
  return '{'+($parts -join ',')+'}'
 }
 if($Value -is [Collections.IEnumerable]){
  $parts=@();foreach($item in $Value){$parts+=(Probe-Json $item)}
  return '['+($parts -join ',')+']'
 }
 throw ('Unsupported diagnostic JSON type: '+$Value.GetType().FullName)
}
function Probe-Module($Module){
 return @{name=[string]$Module.Name;version=$Module.Version.ToString();path=[string]$Module.Path;module_base=[string]$Module.ModuleBase}
}

$self=[Diagnostics.Process]::GetCurrentProcess()
try{$executable=$self.MainModule.FileName}finally{$self.Dispose()}
$record=[ordered]@{
 schema=1;probe_label=$ProbeLabel;passed=$false;get_file_hash_available=$false
 pid=$PID;executable=$executable;major=$PSVersionTable.PSVersion.Major;minor=$PSVersionTable.PSVersion.Minor
 version=$PSVersionTable.PSVersion.ToString();edition=[string]$PSVersionTable.PSEdition
 clr=[Environment]::Version.ToString();platform=[Environment]::OSVersion.Platform.ToString()
 apartment=[Threading.Thread]::CurrentThread.GetApartmentState().ToString();ps_home=$PSHOME
 psmodulepath=[string]$env:PSModulePath;winpsmodulepath=[string]$env:WinPSModulePath
 localappdata_absent=(-not $env:LOCALAPPDATA);console_encoding=[Console]::OutputEncoding.WebName
 known_file=$KnownFile;expected_sha256=$ExpectedSha256;known_file_bytes=0;actual_sha256=''
 command_name='';command_type='';command_source='';command_module_name='';command_script_file=''
 module_path='';module_base='';module_version='';utility_candidates=@();utility_loaded=@()
 error='';error_type='';error_id='';module_diagnostic_error=''
}
try{
 if($record.platform -cne 'Win32NT'){throw 'Native Windows is required before model cases.'}
 $expectedExecutable=[IO.Path]::Combine($env:WINDIR,'System32\WindowsPowerShell\v1.0\powershell.exe')
 if($record.platform -cne 'Win32NT' -or $record.major -ne 5 -or $record.minor -ne 1 -or
    $record.edition -cne 'Desktop' -or $record.apartment -cne 'STA' -or -not $record.localappdata_absent -or
    -not [StringComparer]::OrdinalIgnoreCase.Equals($executable,$expectedExecutable)){
  throw 'Native Windows PowerShell 5.1 Desktop STA identity is required before model cases.'
 }
 $command=Get-Command -Name Get-FileHash -ErrorAction Stop
 $record.get_file_hash_available=$true
 $record.command_name=$command.Name;$record.command_type=$command.CommandType.ToString()
 $record.command_source=[string]$command.Source;$record.command_module_name=[string]$command.ModuleName
 if($command -is [Management.Automation.FunctionInfo]){$record.command_script_file=[string]$command.ScriptBlock.File}
 if($null -eq $command.Module){throw 'Get-FileHash did not resolve to a Windows module.'}
 $record.module_path=[string]$command.Module.Path;$record.module_base=[string]$command.Module.ModuleBase
 $record.module_version=$command.Module.Version.ToString()
 $expectedModuleBase=[IO.Path]::Combine($PSHOME,'Modules\Microsoft.PowerShell.Utility')
 if($record.command_name -cne 'Get-FileHash' -or $record.command_type -notin @('Function','Cmdlet') -or
    $record.command_module_name -cne 'Microsoft.PowerShell.Utility' -or
    -not [StringComparer]::OrdinalIgnoreCase.Equals($record.module_base,$expectedModuleBase) -or
    -not $record.module_path.StartsWith(($expectedModuleBase+'\'),[StringComparison]::OrdinalIgnoreCase) -or
    -not [IO.File]::Exists($record.module_path) -or -not $record.module_version){
  throw 'Get-FileHash did not resolve to the built-in Windows PowerShell Utility module.'
 }
 $record.known_file_bytes=[IO.FileInfo]::new($KnownFile).Length
 $hash=& $command -LiteralPath $KnownFile -Algorithm SHA256 -ErrorAction Stop
 $record.actual_sha256=$hash.Hash.ToLowerInvariant()
 if($record.known_file_bytes -ne 3 -or $record.actual_sha256 -cne $ExpectedSha256){
  throw 'The real Get-FileHash result differs from the known owned abc fixture.'
 }
 $record.passed=$true
}catch{
 $record.error=$_.Exception.Message;$record.error_type=$_.Exception.GetType().FullName
 $record.error_id=[string]$_.FullyQualifiedErrorId
}
try{
 foreach($module in @(Get-Module -ListAvailable -Name Microsoft.PowerShell.Utility)){$record.utility_candidates+=(Probe-Module $module)}
 foreach($module in @(Get-Module -All -Name Microsoft.PowerShell.Utility)){$record.utility_loaded+=(Probe-Module $module)}
}catch{$record.module_diagnostic_error=$_.Exception.Message}
[IO.File]::WriteAllText($Result,((Probe-Json $record)+"`n"),[Text.UTF8Encoding]::new($false))
if(-not $record.passed){exit 42}
exit 0
