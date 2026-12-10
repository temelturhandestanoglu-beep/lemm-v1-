# Lemmylevni 2.0.4 (deneysel, OpenNR 0.7.2 tabanı)

## Kurulum

1. Oyunu kapatın ve ZIP'in tamamını bir klasöre çıkarın.
2. `KUR.bat` dosyasını açın ve oyunun kendi `.exe` dosyasını seçin.

- **32-bit oyunlar:** Kurucu grafik API'sini seçer ve 64-bit NR bileşenlerini `OptiScaler64` altına kurar.
- **64-bit oyunlar:** Aynı bileşenler oyun klasörüne kurulur.

## Modeller

İki Mochizuki modeli (`dlssnr-amd/dlssnr.bin` ve `dlssnr-amd/dlssnr-small.bin`) **tam kurulum ZIP'inin içindedir**. `KUR.bat` onları doğrular ve kopyalar; ayrıca model sağlamanız gerekmez.

Mevcut bir kuruluma yalnız modelleri eklemek ya da bozuk modelleri onarmak için oyun kapalıyken `MOCHIZUKI-ONAR.bat` dosyasını açın.

Daniel 0.10 için NeuralHub ayrıca gerekir.

## Bu sürümde değişenler (2.0.3'e göre)

- **OpenFG 0.1.1 eklendi** (DLSS Frame Generation'ın AMD'de çalışan açık kaynak karşılığı, GPL-3.0). `OpenFgRuntime.dll` ve `openfg\` klasörü pakette; `KUR.bat` onları OptiScaler'ın yanına kurar.
  - Seçmek için Insert menüsündeki FG çıkışı seçeneğinden OpenFG'yi seçin ya da INI'de `[FrameGen] FGOutput=openfg` yazın.
  - Varsayılan FG değişmedi; kurulum yine XeFG'yi seçer.
  - Oyunun kendi `nvngx_dlssg.dll`'i gerekir. OpenFG ağırlıkları oradan okur; NVIDIA dosyası pakette yoktur.
  - Asıl hedefi DLSS-FG'li D3D12 oyunlar. D3D11, Vulkan, ölçekleyicisi olmayan oyunlar ve 32-bit oyunlar OpenNR'nin kendi tanımıyla deneysel ve varsayılan kapalıdır.
- **OpenSR 0.1.2 eklendi** (DLSS Super Resolution K, L ve M ön ayarları AMD'de, GPL-3.0). `OpenSrRuntime.dll` ve `opensr\` klasörü pakette; varsayılan kapalı.
  - Açmak için Insert menüsünden ya da INI'de `[OpenSR]` bölümünden.
  - Oyunun `nvngx_dlss.dll` 310.5 veya üstü gerekir.
- İkisi de OpenNeuralRendering'in kaynak kodundan CI'da derlendi: OpenFG 0.1.1 (`83ca4ddb`), OpenSR 0.1.2 (`582d0f6f`). Lisansları `Licenses\` altında.
- OpenRR eklenmedi.

## Korunanlar

- Kare üretimi kodu OpenNR 0.7.2 ile birebir aynı. F5 hareket motoru 2.0.2 ile birebir aynı.
- Daniel 0.10 NR.
- Mochizuki Frame Reuse (dört mod).
- Mochizuki 0.1.1-alpha-hotfix düzeltmeleri.
- Türkçe kurucu.
- Paketteki iki model ve bütün shader'lar 2.0.3 ile birebir aynı. Kare üretimi DLL'leri de değişmedi.

## Test durumu

- Oyun içi test yapılmadı.
- Fiziksel GPU testi yapılmadı.
- FPS ölçülmedi.

## Kaldırma

- **32-bit kurulum:** `KALDIR.bat` kullanın.
- **64-bit kurulum:** Oyun klasöründeki `Uninstall_OptiScaler_NR.bat` dosyasını çalıştırın.

Kendi koyduğunuz model ve shader dosyaları kaldırmada korunur.
