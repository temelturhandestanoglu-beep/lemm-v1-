# Lemmylevni 2.0.2 (deneysel)

## Kurulum

1. Oyunu kapatın ve ZIP'in tamamını bir klasöre çıkarın.
2. `KUR.bat` dosyasını açın ve oyunun kendi `.exe` dosyasını seçin.

- **32-bit oyunlar:** Kurucu grafik API'sini seçer ve 64-bit NR bileşenlerini `OptiScaler64` altına kurar.
- **64-bit oyunlar:** Aynı bileşenler oyun klasörüne kurulur.

## Modeller

İki Mochizuki modeli (`dlssnr-amd/dlssnr.bin` ve `dlssnr-amd/dlssnr-small.bin`) **tam kurulum ZIP'inin içindedir**. `KUR.bat` onları doğrular ve kopyalar; ayrıca model sağlamanız gerekmez.

Mevcut bir kuruluma yalnız modelleri eklemek ya da bozuk modelleri onarmak için oyun kapalıyken `MOCHIZUKI-ONAR.bat` dosyasını açın.

Daniel 0.10 için NeuralHub ayrıca gerekir.

## Bu sürümde değişenler (2.0.1'e göre)

- **Mochizuki 0.1.1-alpha-hotfix:** Üst kaynağın düzeltmelerinden bu paketin kullandığı çekirdeğe uyanlar alındı:
  - R9G9B9E5 ve RGB kayan nokta kareleri artık HDR olarak okunuyor. RE Engine oyunlarında (Resident Evil Requiem, Monster Hunter Wilds) yanlış renk ve parlak alan halkaları düzelmeli.
  - A8B8G8R8 sRGB biçimi de doğru işleniyor.
  - Hotfix shader'ları ve modelleri değiştirmedi. Paketteki shader'lar ve iki model 2.0.1'dekiyle birebir aynı; bunu CI denetliyor.
- **OpenNR 0.7.2'den seçilenler:**
  - Oyunun ölçekleyicisi NR'yi devraldığında, "ölçeklemesiz NR"nin kurduğu Mochizuki ağı VRAM'den bırakılıyor. Böylece iki ağ aynı anda VRAM'de tutulmuyor ve "yetersiz VRAM" hatası önleniyor.
  - Mochizuki bir bekleme zaman aşımından (takılan kare) sonra kendi kendine toparlanıyor. Daha önce ağ yeniden kurulana kadar her kare yaklaşık 1 saniye sürebiliyordu. `NR_WAIT_RECOVER=0` ortam değişkeni bunu kapatır.

## Değişmeyenler

Kare üretimi (XeFG/XeMFG, OpenFG ve çarpanları), F5 hareket motoru, kare zamanlaması, Frame Reuse ve ayar profilleri 2.0.1 ile aynı. Bunu CI şöyle denetliyor:

- Kare üretimi, F5, kare zamanlaması, kare sınırlayıcı, düşük gecikme, ayarlar ve 32-bit köprü kaynaklarından oluşan 139 dosya 2.0.1 ile birebir aynı.
- Paketteki kare üretimi DLL'leri 2.0.1 ile birebir aynı.
- `OptiScaler.ini` dosyası sürüm satırı dışında 2.0.1 ile aynı.

## Alınmayanlar

- OpenNR 0.7.2'nin OpenFG ve komut kuyruğu değişiklikleri.
- OpenSR 0.1.2 ve OpenRR 0.2.0: Bu çalışma zamanları pakette yok; OptiScaler tarafında yalnız sürüm numarası değişiyor.
- Mochizuki hotfix'in RDNA3 varsayılanı, üst kaynağın kendi OptiScaler/ASI ana programı ve Streamline düzeltmeleri.

## Test durumu

- Oyun içi test yapılmadı (BO2, RX 9070 XT).
- Fiziksel GPU testi yapılmadı.
- FPS ölçülmedi.

## Kaldırma

- **32-bit kurulum:** `KALDIR.bat` kullanın.
- **64-bit kurulum:** Oyun klasöründeki `Uninstall_OptiScaler_NR.bat` dosyasını çalıştırın.

Kendi koyduğunuz model ve shader dosyaları kaldırmada korunur.
