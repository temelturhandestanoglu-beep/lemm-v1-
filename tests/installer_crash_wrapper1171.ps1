param([Parameter(Mandatory)][string]$Installer,[Parameter(Mandatory)][string]$Target,
      [Parameter(Mandatory)][string]$Action,[Parameter(Mandatory)][string]$Flag,[Parameter(Mandatory)][string]$Api)
# Test seam only: the shipped installer calls H024-Checkpoint at each commit
# step when the function exists. Exiting there simulates a power loss / kill.
function global:H024-Checkpoint($Name){
 if($env:LEMMYLEVNI_CRASH_AT -and $Name -ceq $env:LEMMYLEVNI_CRASH_AT){[Environment]::Exit(99)}
}
$arguments=@{Target=$Target;Action=$Action}
$arguments[$Flag.TrimStart('-')]=$Api
& $Installer @arguments
exit $LASTEXITCODE
