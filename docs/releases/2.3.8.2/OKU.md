# Lemmylevni 2.3.8.2 final — NR dahil

Tam paket Mochizuki ve Daniel NR, F5 hareket kılavuzu, kare üretimi
sağlayıcıları ve 32/64 bit oyun köprülerini içerir. Daniel NR ve FG aynı
**KUR.bat** akışıyla hazırlanır.

## Kurulum ve 2.3.8.1'den yükseltme

1. Oyunu kapatın ve arşivi oyun klasörünün dışında açın.
2. **KUR.bat** ile oyunun gerçek EXE dosyasını seçin. Yükseltmede önceki
   kurulumda seçtiğiniz EXE'yi kullanın.
3. KUR mevcut NeuralHub hostunu doğrular. Eksikse paketteki doğrulanmış
   özgün kurucu veya Manager üzerinden hazırlar. Otomatik model yolunda
   NR ve FG kayıtları aynı oyuna özel indekse yerleştirilir.
4. Oyundaki **Neural Rendering** sayfasından NR motorunu seçin. Gerekli
   çalışma zamanı ve model hazırsa geçiş aynı oyun oturumunda uygulanır.
   Hazırlık sürerken gösterilen geçiş durumunu izleyin. Tercihin sonraki
   açılışta da kullanılmasını istiyorsanız **Ayarları Kaydet** düğmesine basın.

NR motoru geçişi ve FG sağlayıcısı seçimi ayrı işlemlerdir. FG menüsünde
yeniden başlatma gerektirdiği belirtilen bir değişiklik için oyunu yeniden açın.

Yükseltme mevcut NR/FG tercihlerini, Daniel geçiş sayısını, hızlı geçiş
ayarlarını ve kullanıcı model dosyalarını korur. **GERI-AL.bat** önceki
kurulumu geri getirir; **KALDIR.bat** değişmemiş yönetilen dosyaları kaldırır.
Model konumları ve özgün NeuralHub yükleyicisinin kimliği
**DANIEL-KURULUM.md** dosyasında açıklanır.

Değişiklikler **2.3.8.2-YENILIKLER.md**, sağlayıcı yolları
**FG-UYUMLULUK.md**, ölçüm kapsamı **OLCUM.md** ve
**KNOWN-LIMITATIONS.md** dosyalarındadır.
