param([string]$Source,[string]$Package)
$ErrorActionPreference='Stop'
. (Join-Path $Source 'packaging/h024/overlay/installer/h024/transaction.ps1')
$cases=@(
 @('opennr/OptiScaler.dll','023eec349d141062c27083ee500ec0eba8a5ae4cb6082447f4cc9d5a76f58aa4',64),
 @('opennr/MochizukiNrRuntime.dll','29b5e51d178982de1a38952548e729d7875e5f1b844503802276e5bc468f6966',64),
 @('opennr/x86/d3d9.dll','b89ca061039ed2d48e137c70858578cf7ff4f20bd1ab384dae9471f07a354c13',32)
)
foreach($case in $cases){$pe=Get-H024Pe (Join-Path $Package $case[0]) -Exports;if($pe.bit -ne $case[2] -or $pe.exports_sha256 -cne $case[1]){throw ('Export contract mismatch: '+$case[0]+' '+$pe.exports_sha256)};Write-Output ('PASS '+$case[0])}
