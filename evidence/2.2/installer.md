# 2.2 · Windows kurulumu ve AMD MFG seçimi

[Kur.ps1](../../lemmylevni/Kur.ps1) 64 bit kurulumda Enter ile mevcut kare üretimi ayarlarını korur. Yeni profilde paketin kare üretimi varsayılanları geçerlidir. Windows 11 menüsünde AMD MFG seçeneği yer alır. Oyunda kullanabilmek için uyumlu bir RX 9000, doğrudan DX12 ve etkin bir oyun içi yükseltici gerekir. Sessiz kurulum bir profil yazar. Bağdaştırıcı ve oyun yolu çalışma sırasında denetlenir.

| Seçim | Profildeki etkisi |
|---|---|
| `-Sessiz` | Önceden seçilmiş kare üretimi girişine, çıkışına ve NR yoluna dokunmaz. |
| `-Sessiz -KareUretimi AmdMfg` | `[FrameGen]` içinde `Enabled=true`, `FGInput=upscaler` ve `FGOutput=AmdMfg` yazar. `[DlssNr]` içinde `PresentWithoutUpscaler=false` ve `RunBeforeSR=true` yapar. |
| `-Sessiz -KareUretimi XeFG` | `[FrameGen]` içinde `Enabled=true`, `FGInput=upscaler` ve `FGOutput=XeFG` yazar. NR yolunu korur. |

Kare üretimi seçimi kapatılmış NR motorunu açmaz. Çarpanlar, kuyruk, zamanlama, süreklilik ve diğer ayarlar korunur. 32 bit köprü önceki XeFG davranışını sürdürür. Özel AMD sağlayıcısı köprüye kopyalanmaz.

## Bütünlük ve geri alma

- 64 bit kurulum, oyuna dosya yazmadan önce `OptiScaler/AmdMfg` altındaki iki DLL için x64 makine tipini ve `SHA256SUMS.txt` içindeki tekil özeti kontrol eder. `LemmyFsr402.dll` için ayrıca `e6843252f58b0341a0d80f6a20bc0d840643ee95bc48c22cac08745344577bb6` gerekir. Paket içindeki liste tek başına bağımsız kaynak doğrulaması sağlamaz.
- Çalışan kurulumun güncellenmesi sırasında sağlayıcı kopyalanamazsa [kurulum betiği](../../tools/install-amd-presr.ps1) önceki dosyaları geri alır. İki bölümdeki seçenekler tek bir geçici INI üzerinden işlenir. Ardından isteğe bağlı NVIDIA kopyası başarısız olursa önceki profil geri yüklenir. Bu son durumda tamamlanmış temel kurulum korunur.
- [Kaldırma](../../tools/uninstall-amd-presr.ps1) iki özel DLL için kurulumun sahiplik kaydını ve dosya özetini denetler. Kurulumdan önce aynı içerikle var olan veya sonradan değiştirilen DLL korunur.

## Test kapsamı

[Tam paket testi](../../tests/lemmylevni2/installer_test.ps1) önceki yayın olarak SHA-256 değeri `e9aecd6c230df40e8aa04636d447c92cff1534e7b620bffb83d07a9749eaa28e` olan 2.1.17 arşivini kullanır. İki mimaride önceki INI baytlarını, otomatik sürekliliği ve üç RenoDX dosyasını karşılaştırır. 64 bitte özel sağlayıcı hedefini bir klasörle kapatarak çalışır durumdaki 2.1.17 kurulumunun geri alınmasını ve ardından başarıyla güncellenebilmesini sınar. Diğer örnekler yanlış özet, yinelenen kayıt, değiştirilmiş çekirdek, AMD ve XeFG tercihi, isteğe bağlı kopya hatası, onarım ve kaldırmayı kapsar.

Yerel Linux kontrolünde PowerShell 7.4.6 üç betiği ayrıştırdı. [Geçiş testi](../../tests/lemmylevni2/installer_migration.ps1) dokuz profil geçişinden ve dört kopyalama, geri alma ve kaldırma kontrolünden geçti. Windows'a özgü açık dosya kilidi örneği bu ortamda çalışmaz.

Ek geçici düzeneklerde 11 profil ve doğrulama çağrısı ile dokuz kurulum çağrısı geçti. Önceki sürümün ve yeni sürümün betikleri geçici oyun klasörlerinde denendi. Özel FSR çekirdeği gerçek dosyaydı. Oyun, modeller ve diğer ikililer test girdileriydi. Windows yol ayracı, sürüm bilgisi ve alt süreç çağrısı yerel ortama uyarlandı. Bunlar Windows PowerShell 5.1'de tam paket kurulumunun veya fiziksel kartta oyun denemesinin sonucu olarak değerlendirilmemelidir.
