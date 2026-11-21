param([Parameter(Mandatory=$true)][string]$SamplePath)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=New-Object Text.UTF8Encoding $false
function Emit([string]$Name,[string]$Value){
 [Console]::WriteLine('LM_PS_MODULE_PROBE|'+$Name+'|'+[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($Value)))
}
Emit 'module_path' $env:PSModulePath
Emit 'pshome' $PSHOME
Emit 'version' $PSVersionTable.PSVersion.ToString()
Emit 'edition' $PSVersionTable.PSEdition
Emit 'apartment' ([Threading.Thread]::CurrentThread.GetApartmentState().ToString())
$self=[Diagnostics.Process]::GetCurrentProcess()
try{Emit 'executable' $self.MainModule.FileName}finally{$self.Dispose()}
try{
 $command=Get-Command Get-FileHash -ErrorAction Stop
 Emit 'command_module' $command.Module.Path
 Emit 'command_module_name' $command.ModuleName
 $hash=Get-FileHash -LiteralPath $SamplePath -Algorithm SHA256 -ErrorAction Stop
 Emit 'sample_sha256' $hash.Hash.ToLowerInvariant()
 Emit 'passed' 'true'
 exit 0
}catch{
 Emit 'error' $_.Exception.Message
 Emit 'passed' 'false'
 exit 23
}
