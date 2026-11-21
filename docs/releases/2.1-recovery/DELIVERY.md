# Lemmylevni 2.1.0-recovery.1

Bu çalışma, eksik 2.1 teslimini yeniden üretilebilir kaynak ve kurulabilir paket olarak tamamlar. Kaynağın doğrulanmış tabanı 0682aaf, kurtarılan iki üretim dosyasının özgün 2.1 kimliği eb013cee kayıtlarından gelir. Teslimin kendi yeni Git commit'i, kaynak manifesti ve altı Windows bileşeni arasında eşitlik zorunludur. Tam özgün eb013cee ağacının geri kurulduğu iddia edilmez.

## Üretim değişiklikleri

1. DX11–DX12 köprüsünün LocalPresent yeniden boyutlandırma kilidi, DO_NOT_WAIT çağrısında try_lock kullanır. Kilit meşgulse hazırlık başlamadan DXGI_ERROR_WAS_STILL_DRAWING döner.
2. FGPresent, DO_NOT_WAIT çağrısında ReflexSleep ve FrameLimit::sleep beklemelerini atlar; PresentEnd işaretini korur. Normal Present çağrılarındaki zamanlama davranışı korunur.
3. Ürün sürümü 2.1.0 olarak ayrılır; paket kanalı recovery.1 olur.

Yeni test kaynakları, 2.1'den geri alınan 86 vaka ve pending-GPU probe/exporter/oracle dosyalarıdır. Kurtarılan test dosyalarının özgün pinleri ayrı JSON'dadır. Eksik özgün exporter testi yerine yeni yazılan sözleşme testi kendi adıyla belirtilir. Tarihsel 2.0 kaynak testi sabit 2.0 header'ına bağlanır; yeni 2.1 testi canlı kaynak ve builder kimliğini doğrular.

## Kurulum ve içerik

Ana ZIP'in tamamını çıkarıp KUR.bat ile oyun EXE'sini seç. GERI-AL.bat geri alma, KALDIR.bat kaldırma yoludur. Kurulum testleri kullanıcı INI dosyalarını, modellerini, oyun dosyalarını ve kullanıcıya ait Daniel verilerini korumayı zorunlu tutar.

XeMFG, ANR B20, Mochizuki NR, F5 ve mevcut Daniel entegrasyonu korunur. Kullanıcıya ait özel NeuralHub host ve içe aktarılmış Daniel model verileri pakete dahil değildir; bu sağlayıcının gerçek çalışması için gerekli mevcut dosyalar kullanılır. Menüdeki destek sınırları genişletilmez.

Derleme ve test komutları packaging/v21/README.md içindedir. Kaynak ZIP'i bütün izlenen kaynak dosyalarını doğrudan okunabilir biçimde verir. Git geçmişi ve kaynak kimliği ayrıca doğrulanır. Test kanıtları ana paketten ayrı tutulur; mühürlü paket kurulum testlerinden sonra değiştirilmez.

## Doğrulama sınırı

Bu sürüm bir kurtarma adayıdır. CPU/ASan/UBSan, çapraz Windows derlemesi ve gerçek PowerShell kurulum işlemleri, gerçek oyun veya fiziksel GPU sonucu değildir. Önceki WARP çalışmasının kaynak kayıtları köken kanıtıdır; o çalışma yeni derlemenin yürütülmesi olarak sayılmaz.

Bağımsız incelemede görülen mevcut sınırlar KNOWN-LIMITATIONS.md içindedir. Her Present yolunun tamamen beklemesiz olduğu, ekranda belirli ara kare sayısına ulaşıldığı, FPS/görüntü kalitesi veya tüm oyunlarda kararlılık doğrulandığı iddia edilmez. Stable ve fiziksel oyun kabulü false kalır.
