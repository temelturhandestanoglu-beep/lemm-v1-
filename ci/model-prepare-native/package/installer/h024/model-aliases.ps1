# Current CC filenames are aliases for the same pinned Small/Classic weights.
# Existing legacy paths always take precedence, including invalid/non-file paths;
# an alias must not hide a legacy verification failure. The caller keeps the
# existing vendor SHA256 checks, directory ordering and INT4 preparation policy.
function Get-L20ModelCandidate([string]$Directory,[string]$Name,[switch]$PresenceOnly){
 $legacy=H024-Path $Directory $Name
 if(Test-Path -LiteralPath $legacy){return $legacy}
 $alias='';$bytes=0
 switch($Name){
  'dlssnr-small.bin' {$alias='CC_SMALL_FP8.bin';$bytes=113917248}
  'dlssnr.bin' {$alias='CC_SILVER_AARDWOLD.bin';$bytes=147756560}
 }
 if(-not $alias){return $legacy}
 $candidate=H024-Path $Directory $alias
 if((Test-Path -LiteralPath $candidate -PathType Leaf) -and ($PresenceOnly -or (Get-Item -LiteralPath $candidate).Length -eq $bytes)){return $candidate}
 return $legacy
}
