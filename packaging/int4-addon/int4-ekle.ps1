param([string]$Target='', [ValidateSet('install','undo','recover')][string]$Action='install',[switch]$RuntimeDirectory)
$ErrorActionPreference='Stop'
try {
 if([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT){throw 'Bu ek paket Windows üzerinde çalıştırılmalıdır.'}
 if(-not $Target){$Target=Read-Host 'Oyun EXE dosyasını veya oyun klasörünü buraya sürükleyin ve Enter tuşuna basın'}
 if(-not $Target.Trim()){throw 'Oyun yolu girilmedi.'}
 . (Join-Path $PSScriptRoot 'int4-core.ps1')
 $result=Invoke-Int4Addon -Package $PSScriptRoot -Target $Target -ManifestSha256 '__INT4_MANIFEST_SHA256__' -Action $Action -RuntimeDirectory:$RuntimeDirectory
 switch($result.status){
  installed {Write-Host 'INT4 Mixed dosyaları eklendi ve doğrulandı.'}
  unchanged {Write-Host 'INT4 dosyaları zaten güncel; değişiklik yapılmadı.'}
  removed {Write-Host 'INT4 ek kurulumu geri alındı; önceki dosyalar geri yüklendi.'}
  recovered {Write-Host 'Yarım kalan INT4 işlemi geri alındı.'}
 }
 Write-Host ('Çalışma klasörü: '+$result.runtime)
 if($Action -eq 'install'){
  if(-not $result.aco_enabled){Write-Host 'Mochi ayarlarında ACO makine kodunu etkinleştirin, ayarları kaydedin ve oyunu yeniden başlatın.'}
  Write-Host 'Oyunu başlatın. NR > Ağ listesinden INT4 Mixed (310.8) seçin.'
  Write-Host 'Mevcut NR seçimi ve diğer oyun ayarları korundu.'
 }
 exit 0
} catch {Write-Host ('HATA: '+$_.Exception.Message);exit 1}
