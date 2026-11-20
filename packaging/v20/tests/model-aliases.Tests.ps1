param([string]$Source,[string]$Assets,[string]$CaseRoot)
$ErrorActionPreference='Stop'
. (Join-Path $Source 'packaging/h024/overlay/installer/modern.ps1')
. (Join-Path $Source 'packaging/h024/overlay/installer/common.ps1')
. (Join-Path $Source 'packaging/h024/overlay/installer/h024/transaction.ps1')
. $Assets
$script:L20TestRoot=H024-Plain $CaseRoot
$case=H024-Read (Join-Path $CaseRoot 'case.json')
$script:L20TestPins=@{}
foreach($row in $case.fixtures){
 if($row.simulated_vendor_pin){$script:L20TestPins[$row.actual_sha256]=$row.simulated_vendor_pin}
}
$script:L20ExecutableAttempts=0
$script:L20HashCalls=New-Object 'System.Collections.Generic.List[object]'

# PRIVATE TEST BOUNDARY ONLY. Sparse sentinel bytes are not vendor weights.
# Only exact declared fixture SHA256 values inside this case can stand in for
# the unchanged production pins. Wrong content returns its actual SHA256.
function H024-Hash([string]$Path){
 $full=H024-Plain $Path
 if([IO.Path]::GetExtension($full) -ieq '.exe'){
  $script:L20ExecutableAttempts++
  throw 'A vendor executable is forbidden in this filesystem boundary test.'
 }
 $actual=(Get-FileHash -LiteralPath $full -Algorithm SHA256).Hash.ToLowerInvariant()
 $substituted=(Test-PathInside $full $script:L20TestRoot) -and $script:L20TestPins.ContainsKey($actual)
 $script:L20HashCalls.Add(@{path=$full;actual_sha256=$actual;fixture_pin_substituted=[bool]$substituted})
 if($substituted){return $script:L20TestPins[$actual]}
 return $actual
}
function Expand-H024Models {
 $script:L20ExecutableAttempts++
 throw 'Vendor extraction is forbidden in this filesystem boundary test.'
}
$record=@{error_code=$null;error=$null;ready=$null;executable_attempts=0;hash_calls=@()}
try{
 $record.ready=Prepare-H024Assets (Join-Path $CaseRoot 'package') (Join-Path $CaseRoot 'stage') `
  (Join-Path $CaseRoot 'game') mochizuki (Join-Path $CaseRoot 'models') '' ''
}catch{
 $record.error=[string]$_.Exception.Message
 $record.error_code=if($_.Exception.Data.Contains('H024Code')){[string]$_.Exception.Data['H024Code']}else{'HARNESS_OR_UNEXPECTED_ERROR'}
}
$record.executable_attempts=$script:L20ExecutableAttempts
$record.hash_calls=$script:L20HashCalls.ToArray()
[IO.File]::WriteAllText((Join-Path $CaseRoot 'actual.json'),(ConvertTo-Json $record -Depth 30))
