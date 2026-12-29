# Lemmylevni 2.1.20

**[Lemmylevni-2.1.20-Tam-Kurulum.zip](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.20/Lemmylevni-2.1.20-Tam-Kurulum.zip)** · 425.753.596 bayt · 64 bit Windows

[Sürüm notları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.20) · [Kurulum](#kurulum) · [Geçiş modu](#geçiş-modu) · [Ayar kılavuzu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ad0e36ff6a0ab158e46c557c46843413590fe635/lemmylevni/OKU.md) · [Test raporu](evidence/2.1.20/README.md) · [Çalışmalar ve araştırmalar](DAL-ENVANTERI.md#çalışma-dizini)

Lemmylevni, AMD Radeon kartlarda Mochizuki ile DLSS 5 Neural Rendering (NR) görüntü işlemesini ve Intel XeFG ile ara kare üretimini bir araya getirir. Türkçe menü ve kurucu içerir. *Call of Duty: World at War* gibi DLSS veya FSR desteği olmayan 32 bit oyunlarda da kullanabilirsiniz.

> **Çevrim içi veya hile korumalı oyunlarda kullanmayın.** Hile koruma yazılımı modu algılarsa hesabınız yasaklanabilir.

ZIP dosyasının SHA-256 özeti `1ca186d8aa2aed118312197b65b6da8bc6e0b7cde96f9a0e506f4729ddf3f90c`

**Arşiv** · [Önceki yayın notları, raporlar ve araştırma kayıtları](docs/arsiv/2026-12-30/README.md). Kaynak etiketleri ve araştırma dalları geçmiş çalışmaları incelemek için korunuyor.

Yeni sürüm [2.1.22 kaynak kodu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/63312fbb6eed0e4ce8f803119dc171c88f5ac9be) üzerinde geliştiriliyor. [2.1.20](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/ad0e36ff6a0ab158e46c557c46843413590fe635) kararlılık karşılaştırması ve geri dönüş için korunuyor.

## 2.1.20’de neler değişti?

- **Test 3 üzerine dört Fast Pass yöntemi** eklendi. Geri besleme, Karma, Düzenleme gücü ve Dönüşümlü hem temel hem gelişmiş menüde bulunuyor. Sade V3 ve Ekstrapolasyon aynı güç ayarını kullanmaya devam ediyor. Ortak Hızlı listede yok.
- **Mochizuki v0.1.2-alpha-hotfix** ile aygıt kaybı, DX11 kopyası, geçersiz hareket ve derinlik verileri, 10 bit SDR ve DX12 menüsü ele alındı. Ağ kurulumu yarıda kalırsa geçici görüntüler serbest bırakılıyor.
- **Pencere ve menü** geçişlerinde GPU’nun kullandığı kaynaklar korunuyor. Menü çizimi durduğunda klavye ve fare denetimi oyuna dönüyor.
- **32 bit oyunlarda** düşük gecikme açıksa ortalama kare süresi 12 ms altına indiğinde erken bekleme denemesi temizleniyor. OpenSR, DX12’de art arda üç geçersiz boyut bildirimi alırsa FSR’ye dönüyor.
- **Kurucu ve onarım** eski 64 bit kurulumların kaldırılmasını ve 232 OPTIMIZED dosyasının denetimini kapsıyor. Yeni süre kayıtları ağ maliyeti ile toplam Vulkan süresini ayırıyor.

[Değişikliklerin tamamı ve bilinen sınırlar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.20) · [Test 3’ten sonraki kod farkları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/f94347547fea396495eaa083221f0afca5b5f3f4...ad0e36ff6a0ab158e46c557c46843413590fe635)

## Kurulum

1. Oyunu kapatın. Ayarlarınızı yedekleyin. ZIP’in tamamını oyun klasörünün dışında boş bir klasöre çıkarın. Dosyaları oyuna elle kopyalamayın.
2. **KUR.bat → 1 · Kur / güncelle** yolunu izleyin. Oyunun kendi EXE dosyasının bulunduğu klasörü seçin. Kurucu 32 veya 64 bit olduğunu belirler. 2.1.20 Test 1, 2 veya 3 kuruluysa aynı yolu izleyin.
3. İki Mochizuki modeli pakette. Yalnız NR ve XeFG kullanacaksanız NVIDIA dosyaları sorulduğunda **Enter** ile atlayın. OpenFG ve OpenSR kendi NVIDIA dosyalarınızı gerektirir.
4. Oyunu açın. **Insert → NR** sayfasında **NR’yi aç** seçeneğini etkinleştirin. Seçimlerinizi korumak için **Ayarları kaydet** düğmesine basın.

Paketi saklayın. **KUR.bat** içindeki **2 · Mochizuki modellerini onar** eksik veya bozuk modelleri yeniler. **3 · Kaldır** modu kaldırır.

**2.2’den dönüyorsanız** önce `OptiScaler.ini` dosyasını oyun klasörü dışına yedekleyin. 32 bit oyunlarda dosya `OptiScaler64` içindedir. 2.2’nin kendi paketinden **KUR.bat → 3 · Kaldır** yolunu izleyin. Kaldırma bitince 2.1.20’yi kurup yedeğinize bakarak ayarlarınızı yeniden seçin.

## Geçiş modu

**Insert → NR → Geçiş modu** altında temel ve gelişmiş menüler aynı yedi seçeneği gösterir. Yöntemi seçtikten sonra **Ayarları kaydet** düğmesine basın. Temiz kurulum standart Small ve bir gerçek geçişle başlar. Ortak Hızlı listede yoktur.

| Yöntem | Ne yapar? | Ayar |
|---|---|---|
| Gerçek geçişler | Her karede modeli seçtiğiniz sayıda çalıştırır. Görüntüyü karşılaştırmak için 2 geçişi deneyebilirsiniz. | Varsayılan 1 |
| Sade | İlk karede iki aşamayı da hesaplar. Sonraki karelerde sırayla birini yeniler. Sade’ye özgü parlak kenar koruması korunur. | 1,00–3,00. Önceki 2,00 ayarı geçerli. |
| Ekstrapolasyon | Güncel karede tek geçişin oluşturduğu farkı güçlendirir. Hareketli karakterin arkasında iz görürseniz Sade ile karşılaştırın. | Sade ile ortak güç, 1,00–3,00 |
| **Geri besleme** (Feedback) | Önceki karedeki düzeltmeyi hareket vektörleriyle bugünkü konumuna taşır. | 1,00–8,00 |
| **Karma** (Hybrid) | Güncel karenin düzeltmesini hizalanmış geçmişle birlikte kullanır. | 1,00–8,00 |
| **Düzenleme gücü** (Edit strength) | Modelin o karede yaptığı değişikliği doğrudan ölçekler. Ek hareket bilgisi gerektirmez. | 0,00–4,00. 1,00 modelin doğal etkisidir. |
| **Dönüşümlü** (Interleaved) | Her aşama kendi geçmişini tutar. Başlangıçta ve sıfırlamada bütün aşamaları, ardından kare başına bir aşamayı çalıştırır. | 2–8 aşama. Varsayılan 3, eski birinci ön ayar. |

- Geri besleme ve Karma için **ince ayrıntı** ile **hale sınırı** gelişmiş menüde ayrı ayrı ayarlanır. Güç değerleri, her karede o sayıda ağ çalıştırıldığı anlamına gelmez.
- Geri besleme, Karma ve Dönüşümlü geçerli hareket verisi alamadığında o karede tek normal geçiş kullanır. Dönüşümlü’de aşama sayısı yükseldikçe bellek ve ilk kare maliyeti artabilir. Yüksek çözünürlükte 2–3 ile başlayın.
- Hızlı yöntemlerde kare yeniden kullanımı durur. Gerçek geçişlere dönünce kayıtlı tercihiniz yeniden geçerli olur.
- 2.1.18, 2.1.19 ve 2.1.20 test profillerindeki Gerçek geçişler, Sade ve Ekstrapolasyon seçimleri korunur. Eski profillerde gizli kalmış yöntemler kendiliğinden açılmaz. Yalnız menüyü görüntülemek ayarları değiştirmez.

## Bilinen sınırlar

- Karakterin çevresinde ince beyaz çizgi varsa Sade’de **Parlak kenar halelerini azalt** seçeneğini açın. Geniş ışımalar kalabilir.
- Yükseltmesiz SDR oyunlarında ışık veya renk kayıyorsa **Ton ve renk eşleme** ile bölge bölge düzeltmeyi deneyin.
- XeFG ara karelerinde silah, nişangâh veya altyazı bozuluyorsa hareket verisi vermeyen eski oyunlarda **Kenar hareketini onar (test)** seçeneğini deneyin.

Üç ayar da yeni kurulumda kapalıdır. Sade’de ani ışık değişiminden sonra duvarda birkaç kare leke kalabilir. OpenSR’yi ilk seçtiğinizde oyun yaklaşık dört saniye donabilir.

Ana hedef RX 9000 serisidir. RX 6000 ve 7000 desteği deneyseldir. RX 9070 XT’de Silver OPTIMIZED ile bu sürümün oyun içi görüntüsü, FPS ve gecikmesi ölçülmedi. [Oyun kayıtları](evidence/README.md) · [Önceki ayrıntılı kılavuz](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8186f276bccb40721a25bcdc5402d9ceeb4d0957/README.md)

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

Lemmylevni [GPL-3.0](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.1.20/LICENSE), [Mochizuki](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.1.20/third_party/mochizuki/LICENSE) MIT, [F5](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.1.20/OptiScaler/legacy_motion/LICENSE) GPL-3.0 lisanslıdır. Diğer lisans ve atıflar kaynakta ve paketin `Licenses` klasöründedir.

Lemmylevni’nin NVIDIA, AMD veya Intel ile resmî bağlantısı yoktur. DLSS, FSR ve XeSS ilgili şirketlerin ticari markalarıdır.

## Geliştirme

[Kaynak kodu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.1.20) · [Proje rehberi](docs/PROJE-REHBERI.md) · [Dal envanteri](DAL-ENVANTERI.md)
