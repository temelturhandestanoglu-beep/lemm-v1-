# Lemmylevni 2.3.8 final — NR dahil

Tam kurulum Mochizuki ve Daniel NR, F5 hareket kılavuzu, kare üretimi
sağlayıcıları ve 32/64 bit oyun köprülerini içerir. Daniel NR için NVIDIA
310.9.16.0 model kaynağı `Ekler/NeuralHub-NR/nvngx_dlssnr.dll` konumundadır.

## Kurulum ve 2.3.7'den yükseltme

1. Oyunu kapatın ve arşivi oyun klasörünün dışında bir klasöre açın.
2. `KUR.bat` ile oyunun gerçek EXE dosyasını seçin. Yükseltmede önceki
   kurulumda seçtiğiniz EXE'yi kullanın.
3. KUR mevcut NeuralHub hostunu doğrular. Eksikse doğrulanmış özgün Manager veya kurucu üzerinden çalışma zamanını hazırlar. Otomatik veri yolunda NR ve FG modelleri aynı özel indekse kaydedilir.
4. Oyunda Daniel NR'yi kullanmak için **Neural Rendering → Daniel** seçimini kaydedip oyunu yeniden başlatın. Menü başlığı **Lemmylevni 2.3.8 final** olur.

Otomatik yükseltme mevcut NR/FG tercihlerini, normal Daniel geçiş sayısını ve
kullanıcı model dosyalarını korur. 2.3.7'den gelen profilde **Daniel hızlı
geçişler** başlangıçta kapalıdır. Denemek için **Neural Rendering** sayfasında
kutuyu açıp kuvveti seçin. Sonraki açılışta aynı tercihi kullanmak için
**Ayarları Kaydet** düğmesine basın.

Aynı kurucu onarım yapar. `GERI-AL.bat` önceki kuruluma döner. `KALDIR.bat`
değişmemiş yönetilen dosyaları kaldırır. Kullanıcı ayarları, dışarıdaki model
dosyaları ve özel model dizinindeki kullanıcı değişiklikleri korunur.
KUR'un yedeklediği bilinen bağımsız NeuralHub `winmm.dll` özgün konumuna döner.
Açık veri yollarının önceliği ve dosya kimlikleri `DANIEL-KURULUM.md` dosyasındadır.

Değişiklikler `2.3.8-YENILIKLER.md`, sağlayıcı yolları `FG-UYUMLULUK.md`
ve ölçüm kapsamı `OLCUM.md` dosyalarındadır.
