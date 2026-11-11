param([string]$Target='', [switch]$GeriAl)
$ErrorActionPreference='Stop'
$temporary=$null
try {
 . (Join-Path $PSScriptRoot 'installer/h024/transaction.ps1')
 . (Join-Path $PSScriptRoot 'installer/h024/assets.ps1')
 . (Join-Path $PSScriptRoot 'installer/common.ps1')
 . (Join-Path $PSScriptRoot 'installer/modern.ps1')
 if(-not $Target){
  Add-Type -AssemblyName System.Windows.Forms
  $dialog=New-Object Windows.Forms.OpenFileDialog
  $dialog.Title='1.4.1 kurulu oyunun asıl EXE dosyasını seçin'
  $dialog.Filter='Oyun uygulaması (*.exe)|*.exe'
  try {if($dialog.ShowDialog() -ne 'OK'){throw 'Dosya seçimi iptal edildi.'};$Target=$dialog.FileName}finally{$dialog.Dispose()}
 }
 if($GeriAl){
  # Existing transaction manager restores the most recent operation, preserving
  # its hash checks, live-file conflict detection and user settings policy.
  Invoke-H024 -Package $PSScriptRoot -Target $Target -Action rollback
  exit 0
 }
 H024-VerifyPackage $PSScriptRoot|Out-Null
 $Target=H024-Plain $Target;$game=Split-Path -Parent $Target
 $history=Join-Path $game 'lemmylevni-h024-history'
 if(Test-Path -LiteralPath (Join-Path $history 'pending.json')){
  Invoke-H024 -Package $PSScriptRoot -Target $Target -Action recover
 }
 $state=H024-LoadState $history (Split-Path -Leaf $Target) (H024-Hash $Target)
 if(-not $state -or $state.status -ne 'installed'){throw 'Bu yama için önce Lemmylevni 1.4.1 kurulmuş olmalı.'}
 $bits=if($state.layout.architecture -ceq 'x86'){32}else{64}
 $layout=Assert-H024Layout $state.layout $bits
 $registry=L11-LoadRegistry $game $layout $state
 $core=@($registry.components|Where-Object {$_.id -ceq 'core'})
 if($core.Count -ne 1){throw 'Kurulu çekirdek kaydı bulunamadı.'};$core=$core[0]
 $hostPath=L11-GameRelative $layout runtime '@host'
 $hostFile=@($core.files|Where-Object {$_.path -ceq $hostPath})
 if($hostFile.Count -ne 1){throw 'Kurulu ana DLL kaydı bulunamadı.'};$hostFile=$hostFile[0]
 L11-CheckFile $game $hostFile
 $patch=H024-Read (Join-Path $PSScriptRoot 'patch.json')
 $payload=Join-Path $PSScriptRoot 'opennr/OptiScaler.dll'
 if((H024-Hash $payload) -cne $patch.sha256){throw 'Yama DLL dosyasının SHA-256 doğrulaması başarısız.'}
 if($hostFile.sha256 -ceq $patch.sha256){Write-Host 'Bu manuel ton yaması zaten kurulu.';exit 0}
 if($core.version -cne '1.4.1' -or $hostFile.sha256 -cne $patch.base_sha256){throw 'Kurulu çekirdek doğrulanmış 1.4.1 tabanıyla eşleşmiyor; dosya değiştirilmedi.'}
 if($hostFile.exports_sha256 -cne $patch.exports_sha256){throw 'Yamanın DLL arayüzü kurulu çekirdekle eşleşmiyor.'}
 H024-Observe 'patch-pin-checked'
 $temporary=Join-Path ([IO.Path]::GetTempPath()) ('lemmylevni-ton-'+[guid]::NewGuid().ToString('N'))
 [IO.Directory]::CreateDirectory($temporary)|Out-Null
 Copy-Item -LiteralPath $payload -Destination (Join-Path $temporary 'OptiScaler.dll')
 $file=[ordered]@{path=$hostPath;source='OptiScaler.dll';sha256=$patch.sha256;bytes=$patch.bytes;architecture='x64';exports_sha256=$patch.exports_sha256;expected_sha256=$patch.base_sha256}
 $component=[ordered]@{id='core';version=$patch.version;expected_version='1.4.1';abi=$core.abi;requires=$core.requires;files=@($file)}
 H024-WriteJson (Join-Path $temporary 'component-update.json') ([ordered]@{schema=1;product='Lemmylevni';series='1.1';components=@($component)})
 Invoke-H024 -Package $PSScriptRoot -Target $Target -Action update -UpdatePath $temporary
 Write-Host 'Manuel ton yaması kuruldu. Menüde NR tonunu koru seçeneğini açıp istediğiniz NR tonunu seçin.'
}catch {
 Write-Host ('Yama uygulanamadı: '+$_.Exception.Message) -ForegroundColor Red
 exit 1
}finally {
 if($temporary -and (Test-Path -LiteralPath $temporary)){Remove-Item -LiteralPath $temporary -Recurse -Force}
}
