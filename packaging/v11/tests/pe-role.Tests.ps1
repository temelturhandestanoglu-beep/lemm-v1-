param([string]$Source,[string]$Package,[string]$Output)
$ErrorActionPreference='Stop'
. (Join-Path $Source 'packaging/h024/overlay/installer/h024/transaction.ps1')
[IO.Directory]::CreateDirectory($Output)|Out-Null
foreach($case in @(@('opennr/OptiScaler.dll','candidate.dll',$false),@('opennr/x86/OptiScalerDx9Host.exe','candidate.exe',$true))){
 $sourceFile=Join-Path $Package $case[0];$path=Join-Path $Output $case[1]
 $bytes=[IO.File]::ReadAllBytes($sourceFile);$pe=[BitConverter]::ToInt32($bytes,60);$flags=[BitConverter]::ToUInt16($bytes,$pe+22)
 $flags=if($case[2]){$flags -bor 8192}else{$flags -band 57343}
 [Array]::Copy([BitConverter]::GetBytes([uint16]$flags),0,$bytes,$pe+22,2);[IO.File]::WriteAllBytes($path,$bytes)
 $record=[pscustomobject]@{path=$case[1];sha256=(H024-Hash $path);bytes=$bytes.Length;architecture='x64';exports_sha256=(Get-H024Pe $sourceFile -Exports).exports_sha256}
 $rejected=$false
 try{L11-CheckFile $Output $record}catch{if($_.Exception.Data['H024Code'] -eq 'L11.FileRole'){$rejected=$true}else{throw}}
 if(-not $rejected){throw ('PE DLL/EXE role mismatch accepted: '+$case[1])}
 Write-Output ('PASS DLL/EXE role mismatch rejected: '+$case[1])
}
