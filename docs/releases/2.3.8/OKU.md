# Lemmylevni 2.3.8 final — NR dahil

Tam kurulum Mochizuki ve Daniel NR, F5 hareket kılavuzu, kare üretimi
sağlayıcıları ve 32/64 bit oyun köprülerini içerir. Daniel NR için NVIDIA
310.9.16.0 model kaynağı `Ekler/NeuralHub-NR/nvngx_dlssnr.dll` konumundadır.

## Kurulum ve 2.3.7'den yükseltme

1. Oyunu kapatın ve arşivi oyun klasörünün dışında bir klasöre açın.
2. `KUR.bat` ile oyunun gerçek EXE dosyasını seçin. Yükseltmede önceki
   kurulumda seçtiğiniz EXE'yi kullanın.
3. Daniel NR'yi ilk kez kullanacaksanız `DANIEL-KURULUM.md` adımlarını izleyin.
   Mevcut NeuralHub kurulumu ve içe aktarılmış modeller yükseltmede kullanılabilir.
4. Oyunu açtığınızda menü başlığında **Lemmylevni 2.3.8 final** görünür.

Otomatik yükseltme mevcut NR/FG tercihlerini, normal Daniel geçiş sayısını ve
kullanıcı model dosyalarını korur. 2.3.7'den gelen profilde **Daniel hızlı
geçişler** başlangıçta kapalıdır. Denemek için **Neural Rendering** sayfasında
kutuyu açıp kuvveti seçin. Sonraki açılışta aynı tercihi kullanmak için
**Ayarları Kaydet** düğmesine basın.

Aynı kurucu onarım yapar. `GERI-AL.bat` önceki kuruluma döner. `KALDIR.bat`
modun yönettiği dosyaları kaldırır. Ayar ve model dosyaları korumalı
kullanıcı dosyaları olarak işlenir.

Değişiklikler `2.3.8-YENILIKLER.md`, sağlayıcı yolları `FG-UYUMLULUK.md`
ve ölçüm kapsamı `OLCUM.md` dosyalarındadır.
