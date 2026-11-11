param($Target)
$ErrorActionPreference='Stop'
. '/dev/shm/lemmylevni-146-625b/package/Lemmylevni-1.4.6/installer/h024/transaction.ps1'
. '/dev/shm/lemmylevni-146-625b/package/Lemmylevni-1.4.6/installer/h024/assets.ps1'
function H024-Checkpoint($Name){if($Name -eq 'write-1'){[Environment]::Exit(99)}}
Invoke-H024 -Package '/dev/shm/lemmylevni-146-625b/package/Lemmylevni-1.4.6' -Target $Target -Mode mfg
