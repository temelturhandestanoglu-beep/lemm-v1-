param([string]$Source=(Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))))
$ErrorActionPreference='Stop'
$module=Join-Path $Source 'packaging/h024/overlay/installer/h024/prerequisites.ps1'
if(-not(Test-Path -LiteralPath $module)){throw 'Prerequisite decision helper missing'}
. $module
function Equal($Actual,$Expected){if($Actual -cne $Expected){throw "Expected $Expected; got $Actual"}}
Equal (Get-H155VcDecision '14.50.35719.0' '' $false) 'skip-platform'
Equal (Get-H155VcDecision '14.50.35719.0' '' $true) 'install'
Equal (Get-H155VcDecision '14.50.35719.0' '14.40.33810.0' $true) 'install'
Equal (Get-H155VcDecision '14.50.35719.0' 'v14.50.35719.0' $true) 'ready'
Equal (Get-H155VcDecision '14.50.35719.0' '14.51.1.0' $true) 'ready'
Equal (Get-H155VcDecision '14.50.35719.0' 'invalid' $true) 'install'
Equal (Get-H155VcExitState 0) 'ready'
Equal (Get-H155VcExitState 3010) 'restart-required'
Equal (Get-H155VcExitState 1603) 'failed'
Equal (Get-H155VcExitState 1638) 'failed'
'10 prerequisite decision/outcome checks passed'
