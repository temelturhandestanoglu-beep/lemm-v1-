# 2.3.7 kare üretimi uyumluluğu

Kare üretimi (FG) ve Neural Rendering (NR) ayrı seçimlerdir. Mochizuki ve Daniel
için seçilen NR motoru oturum açılışında sabitlenir. Değişiklikten sonra ayarları
kaydedip oyunu yeniden başlatın.

| Yol | Kullanım |
| --- | --- |
| XeFG / MFG | Uyumlu D3D12 yolu, sabit Intel bileşenleri ve MFG Unlocker 1.7.2 |
| DLSS-G uyumluluğu | Mevcut Streamline yolu ve paketlenmiş NVIDIA bileşenleri |
| FSR FG | Uyumlu swapchain ve mevcut sağlayıcı |
| Daniel FG | NeuralHub FG kaydı ve aynı veri klasörü |
| 32 bit D3D9, DXGI, OpenGL | Oyun içinde x86 vekil, ayrı x64 yardımcı süreç |

ANR B20 ve F5 hareket kılavuzu korunur. Alpha11 düzeltmeleri mevcut sağlayıcı
yollarında COM nesne ömrü ve Vulkan görüntü listesi sınırlarını ele alır.
Kullanılabilir sağlayıcı oyunun API'sine, bağımlılıklarına ve mevcut
ayarlarına bağlıdır. `KNOWN-LIMITATIONS.md` doğrulama sınırlarını açıklar.
