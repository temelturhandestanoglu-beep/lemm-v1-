param([ValidateSet('Kur','GeriAl')][string]$Islem='Kur',[string]$OyunExe='', [switch]$IlkOyunKlavyeFare)
$ErrorActionPreference='Stop'
try{
 if([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT){throw 'Bu etkileşimli kurucu yalnız Windows üzerinde çalışır.'}
 . (Join-Path $PSScriptRoot 'Kane-Giris.Core.ps1')
 Write-Host 'Lemmylevni 1.3.6 — Kane & Lynch: Dead Men giriş taraması bileşeni'
 Write-Host 'Yalnız ilk oyun, 32 bit, klavye/fare. Oyun kolu desteklenmez.'
 Write-Host 'Bu isteğe bağlı bileşenin sizin oyununuzdaki takılmayı giderdiği henüz doğrulanmadı.'
 if(-not $OyunExe){
  Add-Type -AssemblyName System.Windows.Forms
  $dialog=New-Object Windows.Forms.OpenFileDialog
  try{
   $dialog.Title='İlk Kane & Lynch oyununun asıl EXE dosyasını seçin (OptiScalerDx9Host.exe değil)'
   $dialog.Filter='Oyun EXE dosyası (*.exe)|*.exe';$dialog.CheckFileExists=$true
   if($dialog.ShowDialog() -ne [Windows.Forms.DialogResult]::OK){Write-Host 'İşlem iptal edildi.';exit 0}
   $OyunExe=$dialog.FileName
  }finally{$dialog.Dispose()}
 }
 $OyunExe=Kane-Target $OyunExe
 if([IO.Path]::GetFileName($OyunExe) -ieq 'OptiScalerDx9Host.exe'){throw 'Host yerine ilk Kane & Lynch oyununun asıl EXE dosyasını seçin.'}
 Write-Host ('Seçilen oyun: '+$OyunExe)
 if($Islem -eq 'Kur' -and -not $IlkOyunKlavyeFare){
  $answer=Read-Host 'Bu, ilk Kane & Lynch oyunu ve klavye/fare kullanıyorsanız KANE yazın; iptal için Enter'
  if($answer -cne 'KANE'){Write-Host 'İşlem iptal edildi.';exit 0}
 }
 # Process enumeration failure stops the operation. No global DLL or registry writes.
 try{$processes=@(Get-CimInstance Win32_Process -ErrorAction Stop)}catch{throw 'Çalışan oyun denetlenemedi. İşlem yapılmadı.'}
 $exeName=[IO.Path]::GetFileName($OyunExe)
 if(@($processes|Where-Object {$_.Name -ieq $exeName -or ($_.ExecutablePath -and $_.ExecutablePath -ieq $OyunExe)}).Count -gt 0){throw 'Önce oyunu ve oyun başlatıcısını kapatın; sonra tekrar deneyin.'}
 Invoke-KaneInput $OyunExe (Join-Path $PSScriptRoot 'dinput8.dll') $Islem $true
 exit 0
}catch{
 if($_.Exception.GetType() -eq [System.Management.Automation.RuntimeException]){Write-Host ('İşlem durdu: '+$_.Exception.Message)}
 else{Write-Host 'Dosya işlemi tamamlanamadı. Erişim iznini, boş alanı ve oyun/kurucu işlemlerinin kapalı olduğunu kontrol edin. Mevcut dinput8.dll üzerine yazılmaz.'}
 exit 1
}
