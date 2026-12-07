# Lemmylevni 2.0.1 (deneysel)

1. Oyunu kapatın ve ZIP'in tamamını bir klasöre çıkarın.
2. `KUR.bat` dosyasını açın ve oyunun kendi `.exe` dosyasını seçin.
3. Frame Reuse için NR motoru olarak **Mochizuki** seçin. Oyunda **Insert → NR → Kare yeniden kullanımı (deneysel)** ayarını açın.

32-bit oyunlarda kurucu grafik API'sini seçer ve 64-bit NR bileşenlerini `OptiScaler64` altına kurar. 64-bit oyunlarda aynı bileşenler oyun klasörüne kurulur.

Paket Mochizuki DLL'ini, ağ ve RenoDX shader'larını, 32 Frame Reuse shader'ını, 32-bit köprüleri ve Daniel 0.10 taşıyıcısını içerir. NVIDIA model ağırlıkları ve NeuralHub kullanıcı tarafından sağlanır. Mochizuki için elinizdeki uyumlu `dlssnr.bin` dosyası runtime'ın yanındaki `dlssnr-amd` klasöründe olmalı. 32-bit oyunda yol `OptiScaler64/dlssnr-amd/dlssnr.bin`. Yerinde bulunan model dosyaları kurulumda korunur.

Frame Reuse varsayılan kapalıdır. Çift yönlü modlar için kare üretimi ve zamansal sabitleyici kapalı olmalı. Bölünmüş modlar tek NR geçişi gerektirir. BO2 ve RX 9070 XT üzerinde oyun içi doğrulama yapılmadı.

32-bit kurulumu geri almak için `KALDIR.bat` kullanın. 64-bit kurulumda oyun klasöründeki `Uninstall_OptiScaler_NR.bat` dosyasını çalıştırın.
