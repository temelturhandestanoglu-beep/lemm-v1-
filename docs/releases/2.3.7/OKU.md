# Lemmylevni 2.3.7 final — NR dahil, Daniel ayar düzeltmesi

Bu tam kurulum Mochizuki ve Daniel NR, F5 hareket kılavuzu, mevcut kare üretimi
sağlayıcıları ve 32/64 bit oyun köprülerini içerir. Daniel NR için hazır NVIDIA
310.9.16.0 model kaynağı `Ekler/NeuralHub-NR/nvngx_dlssnr.dll` konumundadır.

## Kurulum ve mevcut 2.3.6 / 2.3.7'den yükseltme

1. Oyunu kapatıp arşivi oyun klasöründen ayrı bir klasöre açın.
2. `KUR.bat` ile oyunun gerçek EXE dosyasını seçin. Yükseltmede daha önce kurulum
   yaptığınız aynı EXE'yi seçin. Otomatik işlem mevcut NR motoru tercihini korur.
3. Daniel NR ilk kez kuruluyorsa `DANIEL-KURULUM.md` adımlarını kullanın. Daha
   önce içe aktarılmış modeller tekrar içe aktarma gerektirmez.
4. Oyun açıldığında menü başlığında **Lemmylevni 2.3.7 final** görünür.

Bu teslimde Daniel'in kalite, geçiş, yapı ve ton ayarları oyun çalışırken
iletilir. Sürgüyü bırakmak veya düzenlerken menüyü kapatmak son değeri iletir;
ardından motorun ayar denetimini bekleyin.
Tercihlerin sonraki açılışta da kalması için **Ayarları Kaydet** düğmesini
kullanın. Mevcut 2.3.7'nin üzerine aynı EXE seçilerek kurulur; kurulu NeuralHub
ve içe aktarılmış model için ek işlem gerekmez.

Aynı kurucu onarım yapar. `GERI-AL.bat` önceki kuruluma döner. `KALDIR.bat`
modun yönettiği dosyaları kaldırır. Kullanıcı modelleri, ayarlar ve kayıtlar
korumalı dosyalar olarak işlenir.

`2.3.7-YENILIKLER.md` değişiklikleri, `FG-UYUMLULUK.md` sağlayıcı yollarını ve
`KNOWN-LIMITATIONS.md` doğrulama sınırlarını açıklar.
