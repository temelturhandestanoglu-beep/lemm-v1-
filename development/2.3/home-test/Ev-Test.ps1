param([string]$Target='',[string]$PackageRoot='',[string]$OutputRoot='')
$ErrorActionPreference='Stop'
try{
 if(-not $PackageRoot){$PackageRoot=Join-Path (Split-Path -Parent $PSScriptRoot) 'Kurulum'}
 if(-not $OutputRoot){$OutputRoot=Join-Path (Split-Path -Parent $PSScriptRoot) 'Sonuclar'}
 . (Join-Path $PSScriptRoot 'Ev-Test.Core.ps1') -PackageRoot $PackageRoot
 if(-not $Target){
  Add-Type -AssemblyName System.Windows.Forms
  $dialog=New-Object Windows.Forms.OpenFileDialog;$dialog.Filter='Oyun EXE dosyası (*.exe)|*.exe';$dialog.Title='Kurulu oyunun gerçek EXE dosyasını seç'
  try{if($dialog.ShowDialog() -ne [Windows.Forms.DialogResult]::OK){exit 0};$Target=$dialog.FileName}finally{$dialog.Dispose()}
 }
 Write-Host 'Lemmylevni 2.3 — ev test oturumu'
 Write-Host 'Başlangıç dosya kimlikleri okunuyor...'
 $session=Start-EvSession -Target $Target -OutputRoot $OutputRoot
 if($session.before.installation.state -eq 'matched'){
  Write-Host 'Çekirdek, NR runtime ve MFG disk kimlikleri 2.3 ile eşleşti.'
 }else{
  Write-Host ('Kurulum kimliği tam eşleşmedi: '+$session.before.installation.reason)
  Write-Host 'Bu kayıt sorunu incelemek içindir. Tam kurulum doğrulaması veya oyun kabulü yapılmış sayılmaz.'
 }
 if($session.before.installation.pending_transaction){Write-Host 'Yarım kalmış kurulum kaydı var. Bu araç kurtarma veya onarma çalıştırmadı.'}
 Write-Host ''
 Write-Host '1. Oyunu her zamanki yoluyla aç; NR çözünürlüğünü ve mevcut FG/F5 ayarlarını sabit tut.'
 Write-Host '2. OptiScaler menüsü > Türkçe tanılama raporu > Oyun testini başlat.'
 Write-Host '3. Aynı sahnede en az 60 saniye oyna; ardından Testi bitir ve sonucu yaz.'
 Write-Host '4. Menüde ZIP kaydının tamamlanmasını bekle, oyunu kapat ve bu pencereye dön.'
 Write-Host 'Oyun açılmaz veya çökerse de bu pencereye dönüp devam edebilirsin.'
 Write-Host 'Oyun içi test düğmesi FPS düşüş kaydını açar. Bu araç render/NR/FG ayarını değiştirmez.'
 [void](Read-Host 'Oyun kapandıktan sonra Enter')
 $result=Complete-EvSession -Session $session
 Write-Host ''
 Write-Host ('Toplanan yeni/değişmiş oyun raporu: '+$result.summary.reports_collected)
 if(-not $result.summary.reports_collected){Write-Host 'Oyun içi rapor bulunmadı. Dosya kayıtları alındı; oyun testi başarılı sayılmadı.'}
 Write-Host ('Gönderebileceğin sonuç ZIP: '+$result.zip_path)
 Write-Host 'Rapor kendiliğinden gönderilmez. Fiziksel GPU kabulü ayrıca değerlendirilir.'
 [void](Read-Host 'Çıkmak için Enter')
}catch{
 [Console]::Error.WriteLine(('Test aracı tamamlanamadı: '+$_.Exception.Message))
 [Console]::Error.WriteLine('Oyun dosyalarında onarma veya değişiklik yapılmadı. Varsa başlangıç kaydı Sonuclar klasöründe durur.')
 exit 1
}
