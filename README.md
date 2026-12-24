# Lemmylevni 2.1.18

**[Lemmylevni-2.1.18-Tam-Kurulum.zip](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.18/Lemmylevni-2.1.18-Tam-Kurulum.zip)** · 417.782.672 bayt · 64 bit Windows

[Sürüm notları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.18) · [Kurulum](#kurulum) · [Ayar kılavuzu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.1.18/lemmylevni/OKU.md) · [Test raporu](evidence/2.1.18/README.md)

Lemmylevni, AMD Radeon kartlarda Mochizuki ile DLSS 5 Neural Rendering (NR) görüntü işlemesini ve Intel XeFG ile ara kare üretimini bir araya getirir. Türkçe menü ve kurucu içerir. *Call of Duty: World at War* gibi DLSS veya FSR desteği olmayan 32 bit oyunlarda da kullanabilirsiniz.

> **Çevrim içi veya hile korumalı oyunlarda kullanmayın.** Hile koruma yazılımı modu algılarsa hesabınız yasaklanabilir.

ZIP dosyasının SHA-256 özeti `f2f120f0f3abd3eb7fe7f795ecaaa9c724c8fbc8675544bf11fe2e74cdbaffc8`

## Kurulum

1. Oyunu kapatın. ZIP’in tamamını oyun klasörünün dışında boş bir klasöre çıkarın. Dosyaları oyuna elle kopyalamayın.
2. **KUR.bat → 1 · Kur / güncelle** yolunu izleyin. Oyunun kendi EXE dosyasının bulunduğu klasörü seçin. Kurucu 32 veya 64 bit olduğunu belirler.
3. İki Mochizuki modeli pakette. Yalnız NR ve XeFG kullanacaksanız NVIDIA dosyaları sorulduğunda **Enter** ile atlayın. OpenFG ve OpenSR kendi NVIDIA dosyalarınızı gerektirir.
4. Oyunu açın. **Insert → NR** sayfasında **NR’yi aç** seçeneğini etkinleştirin. Seçimlerinizi korumak için **Ayarları kaydet** düğmesine basın.

Paketi saklayın. **KUR.bat** içindeki **2 · Mochizuki modellerini onar** eksik veya bozuk modelleri yeniler. **3 · Kaldır** modu kaldırır. **2.1.17’ye dönmek için** oyunu kapatıp önceki Ekstrapolasyon paketinin **KUR.bat** dosyasında aynı oyunu seçin.

**2.2’den dönüyorsanız** önce `OptiScaler.ini` dosyasını oyun klasörü dışına yedekleyin. 32 bit oyunlarda dosya `OptiScaler64` içindedir. 2.2’nin kendi paketinden **KUR.bat → 3 · Kaldır** yolunu izleyin. Kaldırma bitince 2.1.18’i kurup yedeğinize bakarak ayarlarınızı yeniden seçin.

## Geçiş modu

**Insert → NR → Geçiş modu** listesinden seçin. Gelişmiş görünümde liste **Geçişler** başlığındadır.

| Seçim | Ne zaman kullanmalı? |
|---|---|
| **Gerçek geçişler** | Yeni kurulumun varsayılanı. Model her kareyi seçtiğiniz sayıda işler. Diğer yöntemleri bununla karşılaştırabilirsiniz. |
| **Sade** | İki geçişe yakın görüntü istiyorsanız deneyin. Başlangıçta ve geçmiş sıfırlandığında iki geçişi birlikte hesaplar. Ardından hareket verisiyle her karede birini yeniler. |
| **Ekstrapolasyon** | Koyu zeminde silahın veya karakterin arkasında açık gri bir şerit görüyorsanız deneyin. Tek geçişin etkisini artırır. |

Ortak Hızlı ve eski Sade profilleri artık **Sade** ile açılır. Gerçek geçişler ve Ekstrapolasyon seçiminiz, geçiş sayısı ve gücü korunur. Menüyü açmak ayar dosyasını değiştirmez.

## Bilinen sınırlar

- Karakterin çevresinde ince beyaz çizgi varsa Sade’de **Parlak kenar halelerini azalt** seçeneğini açın. Geniş ışımalar kalabilir.
- Yükseltmesiz SDR oyunlarında ışık veya renk kayıyorsa **Ton ve renk eşleme** ile bölge bölge düzeltmeyi deneyin.
- XeFG ara karelerinde silah, nişangâh veya altyazı bozuluyorsa hareket verisi vermeyen eski oyunlarda **Kenar hareketini onar (test)** seçeneğini deneyin.

Üç ayar da yeni kurulumda kapalıdır. Sade’de ani ışık değişiminden sonra duvarda birkaç kare leke kalabilir. OpenSR’yi ilk seçtiğinizde oyun yaklaşık dört saniye donabilir.

Ana hedef RX 9000 serisidir. RX 6000 ve 7000 desteği deneyseldir. Yazılım testleri oyun performansını ölçmez. [Oyun kayıtları](evidence/README.md) · [Önceki ayrıntılı kılavuz](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8186f276bccb40721a25bcdc5402d9ceeb4d0957/README.md)

## Kullanılan projeler ve teşekkürler

OptiScaler, OpenNR ve Mochizuki başta olmak üzere aşağıdaki projelerin geliştiricilerine ve katkıda bulunan herkese teşekkürler.

<details>
<summary>Projeler, geliştiriciler ve lisanslar</summary>

| Projeler ve katkıda bulunanlar | Lisans |
|---|---|
| [OptiScaler](https://github.com/optiscaler/OptiScaler) (cdozdil ve katkıcılar), [OpenNR OptiScaler](https://github.com/MatheusFerreiraS/OpenNR-OptiScaler) | GPL-3.0 |
| [Mochizuki DLSSNR-AMD](https://gitlab.com/mochizuki0323/DLSSNR-AMD) (mochizuki0323), [DLSSNR-RDNA3](https://github.com/mauri870/DLSSNR-RDNA3) (mauri870) | MIT |
| [OpenFG](https://github.com/OpenNeuralRendering/OpenFG), [OpenSR](https://github.com/OpenNeuralRendering/OpenSR) | GPL-3.0-or-later |
| [janblade/F5](https://github.com/janblade/OptiScaler-F5-DLSSNR-Multipass), [Dagherbou/OptiScaler_DLSSNR](https://github.com/Dagherbou/OptiScaler_DLSSNR), [wilsjo2/PreSR-Multipass](https://github.com/wilsjo2/OptiScaler-DLSSNR-PreSR-Multipass) | GPL-3.0 |
| DLSS5-Feeder (Jean-Laurent ROUZIES ve NIGos), Kien | MIT |
| [MatheusGViana](https://github.com/MatheusGViana/dlss-5-amd-project) | Belirtilmemiş |
| [TheAutomatic](https://github.com/TheAutomatic/dlss-5-amd-project) (OpenNR’nin yararlandığı zamanlama çalışmaları) | PolyForm NC |
| [OptiScalerDp4aUnlock](https://github.com/Coldwood1026/OptiScalerDp4aUnlock) (Coldwood1026 ve YiBoF), burak113/OptiScaler, [NRLive](https://github.com/Caliel666/NRLive) | GPL-3.0 |
| [RenoDX](https://github.com/clshortfuse/renodx) (clshortfuse), PEQHUB/RenoDX-DLSS5-Generic, [FoveatedDLSS5](https://github.com/maximedgoulet/FoveatedDLSS5), Dear ImGui | MIT |
| AMD FidelityFX SDK, [AMD Display Library](https://github.com/GPUOpen-LibrariesAndSDKs/display-library) | SDK lisansları, MIT başlık dosyaları |
| Intel XeSS SDK | Intel Simplified Software License |
| Microsoft DirectX Agility SDK | Microsoft lisansı |
| FreeType | FTL |

</details>

## Lisans

Lemmylevni [GPL-3.0](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.1.18/LICENSE), [Mochizuki](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.1.18/third_party/mochizuki/LICENSE) MIT, [F5](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.1.18/OptiScaler/legacy_motion/LICENSE) GPL-3.0 lisanslıdır. Diğer lisans ve atıflar kaynakta ve paketin `Licenses` klasöründedir.

Lemmylevni’nin NVIDIA, AMD veya Intel ile resmî bağlantısı yoktur. DLSS, FSR ve XeSS ilgili şirketlerin ticari markalarıdır.

## Geliştirme

[Kaynak kodu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.1.18) · [Geliştirme dalı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/work/lemmylevni-2.1.18) · [Proje rehberi](docs/PROJE-REHBERI.md) · [Dal envanteri](DAL-ENVANTERI.md)
