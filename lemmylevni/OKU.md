# Lemmylevni 2.0.3 (deneysel, OpenNR 0.7.2 tabanı)

## Kurulum

1. Oyunu kapatın ve ZIP'in tamamını bir klasöre çıkarın.
2. `KUR.bat` dosyasını açın ve oyunun kendi `.exe` dosyasını seçin.

- **32-bit oyunlar:** Kurucu grafik API'sini seçer ve 64-bit NR bileşenlerini `OptiScaler64` altına kurar.
- **64-bit oyunlar:** Aynı bileşenler oyun klasörüne kurulur.

## Modeller

İki Mochizuki modeli (`dlssnr-amd/dlssnr.bin` ve `dlssnr-amd/dlssnr-small.bin`) **tam kurulum ZIP'inin içindedir**. `KUR.bat` onları doğrular ve kopyalar; ayrıca model sağlamanız gerekmez.

Mevcut bir kuruluma yalnız modelleri eklemek ya da bozuk modelleri onarmak için oyun kapalıyken `MOCHIZUKI-ONAR.bat` dosyasını açın.

Daniel 0.10 için NeuralHub ayrıca gerekir.

## Bu sürümde değişenler (2.0.2'ye göre)

Taban OpenNR 0.7.1'den **OpenNR 0.7.2**'ye geçti. 0.7.2'nin 50 değişikliğinin tamamı alındı:

- **Kare üretimi:** OpenNR 0.7.2'ninkiyle birebir aynı. Bu XeFG, OpenFG, FSR FG, DLSSG, XeLL, Anti-Lag 2, 32-bit köprü, Streamline ve swapchain kodunu kapsıyor. Öne çıkan düzeltmeler:
  - yarım kalmış XeFG bağlamının temizlenmesi;
  - FG kendi swapchain'ini kurarken oyunun GPU kuyruğunun korunması;
  - oyun DLSSG'yi kapatınca FG'nin durması;
  - Vulkan FG'de swapchain görüntü sayısının sınırlanması;
  - Streamline kilitlenmesi;
  - 32-bit köprüde kanca çakışması (GTA IV) ve menüde fare girişi.
- **Diğer düzeltmeler:**
  - Vulkan'da kapanış çökmesi;
  - NGX çalışma zamanlarına doğru argüman geçirilmesi;
  - sRGB'de soluk menü;
  - Phantom Blade Zero ve Metro Redux düzeltmeleri.
- **Mochizuki:**
  - İş grubu sayısı ekran kartına göre ayarlanıyor.
  - Ultra Performance modu düzeltildi.
  - "ReserveAtStart" seçeneği eklendi (varsayılan kapalı).
- **Menü:** NR tuşunun Açık/Kapalı bildirimini kapatma seçeneği eklendi (Türkçe).
- **Kaldırılan:** "Harici FG / MFG unlocker" seçeneği (OpenNR 0.7.2 kaldırdı).

## Korunanlar

- F5 hareket motoru (2.0.2 ile birebir aynı).
- Daniel 0.10 NR.
- Mochizuki Frame Reuse (dört mod).
- Mochizuki 0.1.1-alpha-hotfix düzeltmeleri.
- Türkçe kurucu.
- Paketteki iki model ve bütün shader'lar 2.0.2 ile birebir aynı. Kare üretimi DLL'leri de değişmedi; OpenNR 0.7.2 onları değiştirmedi.

## Test durumu

- Oyun içi test yapılmadı.
- Fiziksel GPU testi yapılmadı.
- FPS ölçülmedi.

## Kaldırma

- **32-bit kurulum:** `KALDIR.bat` kullanın.
- **64-bit kurulum:** Oyun klasöründeki `Uninstall_OptiScaler_NR.bat` dosyasını çalıştırın.

Kendi koyduğunuz model ve shader dosyaları kaldırmada korunur.
