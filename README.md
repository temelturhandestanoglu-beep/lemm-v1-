# Lemmylevni 2.1.22

**[Lemmylevni-2.1.22-Tam-Kurulum.zip](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.22/Lemmylevni-2.1.22-Tam-Kurulum.zip)** · 392.057.798 bayt · 64 bit Windows

[Sürüm notları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.22) · [Kurulum](#kurulum) · [Ayar kılavuzu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/lemmylevni/OKU.md) · [Doğrulama raporu](evidence/2.1.22/README.md) · [Çalışma dizini](DAL-ENVANTERI.md#çalışma-dizini)

Lemmylevni, AMD Radeon kartlarda Mochizuki ile görüntü işleme ve XeFG ile ara kare üretimi sunar. Türkçe kurulum ve oyun içi menü, 32 ve 64 bit oyunları destekler. Kaynak arşivleri kurulum için gereken iki modeli içermez.

> **Çevrim içi veya hile korumalı oyunlarda kullanmayın.** Hile koruma yazılımı modu algılarsa hesabınız yasaklanabilir.

ZIP SHA-256 `5896b270fc4c8571e93f5c98249c9cf6274447eb6840eb3e814bd8f26a790759`

## Son değişiklikler

| Konu | 2.1.22 ile gelen değişiklik |
|---|---|
| Görüntü | Sade ve Ekstrapolasyon ayrı güç değerlerini hatırlar. Hale koruması bir listede toplanır. Aynı karede önce ve sonra karşılaştırılabilir. |
| Boiling Filter | Komşu değerler pikseller arasında paylaşılır. #503 ayrıca seçilir. İkisi de varsayılan olarak kapalıdır. [Ölçüm kapsamı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/evidence/2.1.22/GHOST-HIZ.md) |
| Kare üretimi | OpenFG kaydı ve etkin oturum ayrılır. XeFG dinamik çarpanı yük artışı geçince hedefe döner. Gecikme ayarları korunur. |
| Eski oyunlar | DX9 çözünürlük değişimlerinde NR geçmişi, 32 bit köprü ve Türkçe Windows kurulumu düzeltildi. |
| Ölçüm | Kısa hazırlığın ardından 90 saniyede gerçek FPS, üretilen kareler ve takılmalar ayrı değerlendirilir. |

[Tüm yenilikler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.22) · [GitHub değişiklikleri](evidence/2.1.22/GITHUB-GECMISI.md) · [2.1.21’e göre kod farkı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/9532cdcd5d791e10b106ff6b1c886a3a044bd35a...63312fbb6eed0e4ce8f803119dc171c88f5ac9be)

## Kurulum

1. Oyunu kapatın. Ayarlarınızı yedekleyin. ZIP’in tamamını oyun klasörünün dışında boş bir klasöre çıkarın. Dosyaları oyuna elle kopyalamayın.
2. **KUR.bat → 1 · Kur / güncelle** yolunu izleyin. Oyunun kendi EXE dosyasının bulunduğu klasörü seçin. Kurucu 32 veya 64 bit olduğunu belirler. 2.1.19, 2.1.20 veya 2.1.21 kuruluysa aynı yolu izleyin. Temiz kurulum için önceki bir sürüm gerekmez.
3. İki Mochizuki modeli pakette. Yalnız NR ve XeFG kullanacaksanız NVIDIA dosyaları sorulduğunda **Enter** ile atlayın. OpenFG ve OpenSR kendi NVIDIA dosyalarınızı gerektirir.
4. Oyunu açın. **Insert → NR** sayfasında **NR’yi aç** seçeneğini etkinleştirin. Seçimlerinizi korumak için **Ayarları kaydet** düğmesine basın.

Paketi saklayın. **KUR.bat** içindeki **2 · Mochizuki modellerini onar** eksik veya bozuk modelleri yeniler. **3 · Kaldır** modu kaldırır. Kesilmiş bir işlemi geri almak için aynı oyun klasörünü yeniden seçin.

**2.2’den dönüyorsanız** önce `OptiScaler.ini` dosyasını oyun klasörü dışına yedekleyin. 32 bit oyunlarda dosya `OptiScaler64` içindedir. 2.2’nin kendi paketinden **KUR.bat → 3 · Kaldır** yolunu izleyin. Kaldırma bitince 2.1.22’i kurup yedeğinize bakarak ayarlarınızı yeniden seçin.

## Görüntü profili

**Sade 2,00 görünümünüzü korumak için** mevcut ağınızı ve geçiş yönteminizi koruyun. Orijinal profili seçin. Daha önce elle etkinleştirdiğiniz bağımsız korumalar profil değişikliğiyle kapanmaz. Standart Small ve tek gerçek geçiş temiz kurulumun başlangıç ayarlarıdır.

## Geçiş modu

**Insert → NR → Geçiş modu** altında Gerçek geçişler, Sade ve Ekstrapolasyon bulunur. Gelişmiş görünümde Geri besleme, Karma, Düzenleme gücü ve Dönüşümlü de seçilebilir. Sade 2,00 ile Ekstrapolasyon 2,60 ayrı kaydedilebilir. Yeniden aynı değeri kullanmak için **Ortak güce dön** düğmesine basıp kaydedin.

[Geçiş tablosu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/lemmylevni/OKU.md#geçiş-modu) · [Ekran ayarları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/lemmylevni/OKU.md#görüntü-ayarları) · [OpenFG, XeFG ve OpenSR](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/lemmylevni/OKU.md#openfg-xefg-ve-opensr)

## Bilinen sınırlar

Bu sürüm yazılımsal doğrulamadan geçti. RX 9070 XT üzerinde Cronos ve Call of Duty 2 oyun testleri, gerçek FPS ve girişten ekrana gecikme ölçümleri yapılmadı.

Sade’de koyu bir yüzey açıldığında kısa süreli şerit veya ani ışık değişiminde renk izi görülebilir. Boiling gücü yüksekse ince ayrıntılar yumuşayabilir. Eski oyunlarda gerçek derinlik veya nesne hareketi yoksa filtreler sınırlı çalışır. OpenSR ilk seçiminde duraklama olabilir.

[Oyun kayıtları](evidence/README.md) · [Yedi uyumluluk maddesi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/evidence/2.1.22/YEDI.md) · [Önceki sürüm](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.21)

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

Lemmylevni [GPL-3.0](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.1.22/LICENSE), [Mochizuki](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.1.22/third_party/mochizuki/LICENSE) MIT, [F5](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.1.22/OptiScaler/legacy_motion/LICENSE) GPL-3.0 lisanslıdır. Diğer lisans ve atıflar kaynakta ve paketin `Licenses` klasöründedir.

Lemmylevni’nin NVIDIA, AMD veya Intel ile resmî bağlantısı yoktur. DLSS, FSR ve XeSS ilgili şirketlerin ticari markalarıdır.

## Geliştirme

[Kaynak kodu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.1.22) · [Proje rehberi](docs/PROJE-REHBERI.md) · [Dal envanteri](DAL-ENVANTERI.md)
