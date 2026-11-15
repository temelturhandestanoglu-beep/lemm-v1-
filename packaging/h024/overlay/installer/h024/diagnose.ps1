param([string]$Target='',[ValidateSet('tr','en')][string]$Language='tr',[switch]$Json,[switch]$WaitOnExit)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'transaction.ps1')
. (Join-Path $PSScriptRoot 'diagnostics.ps1')
try {
if(-not $Target){
 Add-Type -AssemblyName System.Windows.Forms
 $dialog=New-Object Windows.Forms.OpenFileDialog;$dialog.Filter=Get-L135Text $Language 'filter';$dialog.Title=Get-L135Text $Language 'dialog-title'
 try{if($dialog.ShowDialog() -ne 'OK'){exit 0};$Target=$dialog.FileName}finally{$dialog.Dispose()}
}
$report=Get-L135Diagnosis $Target
if($Json){$report|ConvertTo-Json -Depth 12}else{Show-L135Diagnosis $report $Language}
if($WaitOnExit){$prompt=Get-L135Text $Language 'enter';Read-Host $prompt|Out-Null}
}catch{
 $template=Get-L135Text $Language 'failed'
 [Console]::Error.WriteLine(($template -f $_.Exception.Message))
 if($WaitOnExit){$prompt=Get-L135Text $Language 'enter';Read-Host $prompt|Out-Null}
 exit 1
}
