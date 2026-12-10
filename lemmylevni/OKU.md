# Lemmylevni 2.1.0 (deneysel, OpenNR 0.7.2 tabanı)

## Kurulum

1. Oyunu kapatın ve ZIP'in tamamını bir klasöre çıkarın.
2. `KUR.bat` dosyasını açın ve oyunun kendi `.exe` dosyasını seçin.

- **32-bit oyunlar:** Kurucu grafik API'sini seçer ve 64-bit NR bileşenlerini `OptiScaler64` altına kurar.
- **64-bit oyunlar:** Aynı bileşenler oyun klasörüne kurulur.

## Modeller

İki Mochizuki modeli (`dlssnr-amd/dlssnr.bin` ve `dlssnr-amd/dlssnr-small.bin`) **tam kurulum ZIP'inin içindedir**. `KUR.bat` onları doğrular ve kopyalar; ayrıca model sağlamanız gerekmez.

Mevcut bir kuruluma yalnız modelleri eklemek ya da bozuk modelleri onarmak için oyun kapalıyken `MOCHIZUKI-ONAR.bat` dosyasını açın.

Daniel 0.10 için NeuralHub ayrıca gerekir.

## Bu sürümde değişenler (2.0.6 Stable Base'e göre)

- Geliştirme sürümü. Oyunda çalışan davranış 2.0.6 ile aynı.
- **Kare kaydı (yalnız 32-bit oyunlar: World at War, BO2 gibi):** Oyun içinde **Ctrl + F12**'ye basınca bir bip sesi
  gelir ve oyunun sonraki 45 karesi kaydedilir (60 FPS'te yaklaşık 0,75 saniye). Yazma bitince ikinci bip gelir.
  - Kareler NR'den ve kare üretiminden önceki, oyunun kendi görüntüsüdür.
  - Klasör: oyun klasöründe `OptiScaler64\Lemmylevni-Kareler\<tarih-saat>`. İçinde 45 gri kare (`kare-000.png` ...),
    bir renkli kare (`renk-000.png`) ve `bilgi.txt` var. Bir kayıt 1440p'de yaklaşık 15–25 MB.
  - Tuşa basılmadıkça hiçbir şey yapmaz. Kayıt sırasında oyun bir an takılabilir (kopyalar okunurken).
  - Amaç: hareket araştırması (N3). Kayıt klasörünü ZIP'leyip gönder.
- **Kare kaydı B: renk + derinlik (yalnız 32-bit DirectX 9 oyunları: World at War gibi):** **Ctrl + F11**. Sonraki
  30 karenin rengini ve derinliğini kaydeder; başlarken ve yazma bitince bip sesi gelir. Klasör adı `-derinlik` ile biter.
  - **Oyunda kenar yumuşatma (Anti-Aliasing) kapalı olmalı.** Açıksa kayıt başlamaz, hata bip sesi gelir.
  - Derinliği okuyabilmek için kayıt süresince oyunun derinlik tamponu geçici olarak okunabilen bir kopyayla
    değiştirilir; kayıt bitince oyunun kendi tamponu geri konur. Kayıt sırasında oyun yavaşlar.
  - Kayıttan sonra oyunda bir bozukluk görürsen (gölge, sis, siyah ekran) oyunu yeniden başlat ve bana yaz.
  - Kayıt sırasında oyundaki görüş açısını (FOV) not et.
  - Tuşa basılmadıkça hiçbir şey yapmaz.
- 2.0.6 Stable Base `kaynak/2.0.6-stable-base` dalında donduruldu. Sorun olursa 2.0.6 Tam paketine dönülür.

## 2.0.6'da değişenler (2.0.5'e göre)

- Düzeltme: 2.0.5 kurulumu gerçek NVIDIA dosyalarını "dosya nvngx_dlssg.dll değil (OriginalFilename: CL ...)" diyerek reddediyordu. NVIDIA bu alana dosya adı değil derleme numarası yazıyor; ad artık dosya adından denetleniyor. Başka değişiklik yok.

## 2.0.5'te değişenler (2.0.4'e göre)

- **`KUR.bat` NVIDIA dosyalarını soruyor.** OpenFG `nvngx_dlssg.dll`'e, OpenSR `nvngx_dlss.dll`'e ihtiyaç duyar; ikisi de NVIDIA'nındır ve pakette yoktur. Kurulum sırasında sırayla sorulur:
  - Dosyanın ya da bulunduğu klasörün yolunu yazın veya dosyayı pencereye sürükleyin. Enter atlar.
  - Denetim: 64-bit DLL olmalı, adı (ya da iç adı) doğru olmalı, sürümü 310.x veya üstü olmalı. `nvngx_dlssg.dll` 3.5.0 farklı bir ağdır, OpenFG onu kullanamaz; reddedilir.
  - `nvngx_dlssg.dll` OptiScaler'ın yanına kopyalanır (32-bit oyunda `OptiScaler64\`, 64-bit oyunda oyun klasörü). 64-bit oyunun kendi `nvngx_dlssg.dll`'i varsa ona dokunulmaz; OpenFG onu kullanır.
  - `nvngx_dlss.dll` `opensr\` klasörüne kopyalanır. OptiScaler'ın kendi DLSS araması oraya bakmaz; yalnız OpenSR kullanır.
  - `KALDIR.bat` (64-bit oyunda `Uninstall_OptiScaler_NR.bat`) bu kopyaları da siler. Oyunun kendi dosyası silinmez.
  - Sessiz kurulum: `Kur.ps1 ... -NvngxDlssg <yol> -NvngxDlss <yol>`.
- Başka değişiklik yok. OpenFG ve OpenSR yine varsayılan kapalı (FG varsayılanı XeFG).

## Önceki sürüm (2.0.4)

- OpenFG 0.1.1 ve OpenSR 0.1.2 eklendi (OpenNeuralRendering, GPL-3.0, CI'da kaynaktan derlendi: `83ca4ddb`, `582d0f6f`). Lisansları `Licenses\` altında.
  - OpenFG: Insert menüsündeki FG çıkışı seçeneğinden ya da INI'de `[FrameGen] FGOutput=openfg`. Asıl hedefi DLSS-FG'li D3D12 oyunlar; D3D11, Vulkan ve 32-bit oyunlar OpenNR'nin kendi tanımıyla deneysel.
  - OpenSR: Insert menüsünden ya da INI'de `[OpenSR]` bölümünden. 310.5 ve üstü `nvngx_dlss.dll` K, L ve M ön ayarlarını taşır.
- OpenRR eklenmedi.

## Korunanlar

- Kare üretimi kodu OpenNR 0.7.2 ile birebir aynı. F5 hareket motoru 2.0.2 ile birebir aynı.
- Daniel 0.10 NR.
- Mochizuki Frame Reuse (dört mod).
- Mochizuki 0.1.1-alpha-hotfix düzeltmeleri.
- Türkçe kurucu.
- Paketteki iki model, bütün shader'lar, OptiScaler dışındaki bütün DLL'ler ve OpenFG/OpenSR dosyaları 2.0.4 ile aynı kaynaktan.

## Test durumu

- Oyun içi test yapılmadı.
- Fiziksel GPU testi yapılmadı.
- FPS ölçülmedi.

## Kaldırma

- **32-bit kurulum:** `KALDIR.bat` kullanın.
- **64-bit kurulum:** Oyun klasöründeki `Uninstall_OptiScaler_NR.bat` dosyasını çalıştırın.

Kendi koyduğunuz model ve shader dosyaları kaldırmada korunur.
