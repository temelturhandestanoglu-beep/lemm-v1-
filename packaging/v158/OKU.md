# Lemmylevni 1.5.8

## Kurulum ve yükseltme

1. Paket ZIP’ini ayrı bir klasöre tamamen çıkar. Klasör yapısını koru.
2. Windows’ta çıkarılan klasördeki **KUR.bat** dosyasını çalıştır. Kurucu istediğinde oyunun çalıştırılabilir dosyasını seç.
3. Mevcut bir kurulumda ayarlarını korumak için kurucunun sunduğu mevcut modu kullan. Yeni kurulumda kullanacağın NR, kare üretimi veya birleşik modu seç.

**GERI-AL.bat** önceki kuruluma döndürür. **KALDIR.bat** kurulumu kaldırır. **TANI.bat** kurulu bileşenleri kontrol eder.

## Bu sürüm

ANR ve XeMFG için ayrı HUD çiziminde ilk kare, alfa modu değişimi ve yeniden kullanılan grafik dokularının geçişleri düzeltildi. Geç ulaşan ANR arayüz dokusu kendi kaynak karesine bağlanır. Çözünürlük değişiminde yeni bir kopya ayrılamazsa önceki geçerli kopya korunur.

Paket ANR V.B16, XeFG, XeLL, Mochizuki NR ve mevcut x86 köprüsünü içerir. Ana çekirdek Windows x64 için derlenmiştir. Mochizuki NR model ağırlıkları ayrıca sağlanır. Mevcut kullanıcı modellerini ve INI dosyalarını koruyan yükseltme yolu kullanılabilir.

Ayrı HUD katmanı yazılım grafik aygıtında sınandı. RX 9070 XT üzerinde gerçek oyun ghosting’i ve fiziksel girişten ekrana gecikme henüz ölçülmedi.

Çekirdeğin kaynak kimliği `SOURCE_REVISION.txt`, bileşenlerin sürümleri ve SHA-256 değerleri `BUILD-INFO.json`, otomatik test sonuçları `TEST-SONUCLARI.json` içindedir.
