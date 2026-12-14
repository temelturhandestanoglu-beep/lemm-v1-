# Lemmylevni 2.1.4

Eski oyunlarda AMD ekran kartıyla Neural Rendering (Mochizuki) ve XeFG kare üretimi. OpenNR 0.7.2 tabanı, 2.0.6 Stable Base üzerine kurulu.

**Varsayılan ayarlarla 2.0.6 gibi çalışır.** 2.1.x'te eklenen görüntü ve kare üretimi seçeneklerinin hepsi kapalı gelir ve menüden açılır. Tek istisna, görüntüyü değiştirmeyen renk ölçümüdür (aşağıda).

## 2.1.4'te yeni (2.1.3'e göre)

- **XeFG çarpanı artık kaydedildiği gibi açılır.** 2.0.6'dan beri menüde 2X seçilse bile ayar dosyasına "auto" yazılıyordu. World at War gibi 32 bit köprüdeki oyunlarda auto 3X demek olduğu için oyun her açılışta 3X ile başlıyordu. Seçtiğiniz çarpan artık olduğu gibi kaydedilir.
- **Menü gerçek çarpanı gösterir.** Çarpan hiç seçilmemişse (auto) kaydırıcı artık "Auto (3X)" gibi gerçekte çalışan değeri gösterir. 2X'i doğrudan seçebilirsiniz.
- **Renk ölçümü (her zaman açık, görünmez).** NR açıkken ilk 15 saniyeden sonra her 30 saniyede bir kareyi ölçer. Oyunun kendi karesi, NR'nin cevabı ve ekrana giden kare aynı noktalarda karşılaştırılır: siyah seviyesi, parlaklık, renk, renk tonu, hale ve bantlaşma. Sonuç `OptiScaler.log`'a `LemmySDR` satırı olarak yazılır.
  - Görüntüyü değiştirmez, beklemez ve ayrı bir GPU gönderimi yapmaz. Her karede GPU işi eklemez; 30 saniyede bir tek kareye küçük bir ölçüm işi eklenir.
  - Menüde ya da INI'de ayarı yoktur. Bir hata olursa o oturum için kendini kapatır ve günlüğe yazar.
  - Yalnız 8 bit SDR görüntüde çalışır. 10 bit görüntüde günlüğe bir kez "LemmySDR off" yazar.
  - Sizin bir şey yapmanız gerekmez. Bir oturumdan sonra `OptiScaler.log` dosyasını gönderirseniz renk seçeneklerinin işe yarayıp yaramadığı bu satırlardan okunur (geliştirici aracı: `arastirma/renk/pasif/review.py`).

## Kurulum

1. Oyunu kapatın. ZIP'in tamamını oyun klasörünün dışında bir klasöre çıkarın.
2. `KUR.bat` dosyasını açın ve oyunun kendi `.exe` dosyasını seçin.
   - **32 bit oyunlar (Direct3D 9, 10, 11, OpenGL):** Oyunun yanına 32 bit köprü kurulur, 64 bit NR bileşenleri `OptiScaler64` klasörüne gider.
   - **64 bit oyunlar:** OpenNR'nin kendi kurulumu açılır; soruları İngilizcedir.
3. Soruların hepsinde Enter varsayılanı seçer:
   - **NR motoru:** Mevcut kurulumda önceki seçim kalır. Yeni kurulumda Mochizuki seçilir.
   - **NVIDIA dosyaları:** Yalnız OpenFG ve OpenSR için gerekir. Enter atlar.

Önceki bir Lemmylevni kuruluysa (2.0.x, 2.1.x ya da test paketi) üzerine kurabilirsiniz:
- Mevcut `OptiScaler.ini` ayarlarınız korunur.
- Üzerine yazılan dosyalar oyun klasöründeki `Lemmylevni-yedek-<tarih>` klasörüne yedeklenir.
- Test paketlerinden kalan test ve ölçüm ayarları INI'de dursa bile 2.1.4 onları okumaz.

## Kaldırma

- **32 bit kurulum:** `KALDIR.bat`.
- **64 bit kurulum:** Oyun klasöründeki `Uninstall_OptiScaler_NR.bat`.

Kendi koyduğunuz model ve shader dosyaları korunur.

## Modeller

İki Mochizuki modeli (`dlssnr-amd/dlssnr.bin` ve `dlssnr-amd/dlssnr-small.bin`) paketin içindedir. `KUR.bat` onları doğrulayıp kopyalar. Eksik ya da bozuk modelleri onarmak için oyun kapalıyken `MOCHIZUKI-ONAR.bat` dosyasını açın.

Daniel 0.10 motoru için NeuralHub v0.10.0-pre.1 ayrıca kurulmalıdır.

## 2.1.x'te yeni (2.0.6'ya göre)

Hepsi kapalı gelir. Yalnız eski oyunlardaki "Upscaling olmadan NR" yolunda ve 8 bit SDR görüntüde çalışırlar.

### Görüntü ve renk koruması

Insert menüsünde gelişmiş görünüm: Neural → DLSS Neural Rendering → Model → **Lemmylevni görüntü koruması (eski oyunlar)**. NR'den sonra, kare üretiminden önce çalışır. Oyunu yeniden başlatmadan açıp kapatabilirsiniz.

- **Ton sadakati (0–1):** NR'nin kaydırdığı siyah seviyesini ve genel parlaklık dengesini oyunun kendi karesine geri çeker. NR'nin ince ayrıntısı kalır.
- **Renk sadakati (0–1):** Aynısını doygunluk ve renk tonu için yapar.
- **HUD koruması (0–1):** Kamera hareket ederken hiç değişmeyen arayüz piksellerine (harita, cephane, yazı) oyunun kendi pikselini koyar.
- **Dither (bantlaşma önleme):** Gökyüzü, sis ve karanlık geçişlerde basamaklanmayı önler.
- **Sabit bölgelerde titreşim azaltma (deneysel)**, **Gölge ayrıntılarını koru**, **Kenar halelerini azalt**, **İnce ton ve renk blokları (8x8)**.
- **Sahneye göre siyah seviyesini koru (deneysel):** NR'den sonra açılan ya da kararan düz, koyu alanları kaynağa doğru en fazla 5 ton geri çeker.
- **Parlak bölgeleri ve renkleri geri kazan (deneysel):** Sönen parlak bölgeleri en fazla 10 ton, kaybolan rengi en fazla 7 ton geri getirir.

NR açıkken siyahlar ya da renkler farklı görünüyorsa başlangıç önerisi: Ton sadakati 1, Renk sadakati 1, Gölge ayrıntılarını koru açık. Bu öneri laboratuvar ölçümlerine dayanır. Etkisi oyunda henüz ölçülmedi; 2.1.4'ün renk ölçümü bunun için eklendi.

### Kare üretimi (XeFG)

- **Ara karelerde sabit HUD'u geri yükle (deneysel):** 32 bit köprüdeki oyunlarda Insert → Neural → Temel sayfasında, "Upscaling olmadan NR" açıkken "Hareket motoru" satırının altındadır.
  - Sabit ve opak arayüz parçalarını ayrı bir katman olarak XeFG'ye verir; ara karelerde HUD bulanıklaşmaz.
  - Yalnız açıldığı oturum için çalışır.
  - Tekrar eden dünya desenleri (çit, fayans) arayüz sanılıp ara karelerde donuk kalabilir.

### Kararlılık

- F5 hareket motorundaki gölgelendirici kaynaklı çökme düzeltildi. Varsayılan motor FidelityFX'tir; F5'i seçmediyseniz bu değişiklik sizi etkilemez.

## Kaldırılanlar

2.1.x test paketlerindeki şu özellikler 2.1.3'te koddan, menüden ve kurulumdan tamamen çıkarıldı:

- **Deneysel hareket düzeltmeleri:** Kenar ve ters dönüş düzeltmesi, H1, FidelityFX kenar genişletme, hareketli nesne koruması ve çift yönlü doğrulama. Yazılım GPU'sundaki ölçümlerde ara kare izlerini %1–2'den fazla azaltmadılar.
- **Kör oyun testi ve sonuç toplama aracı.**
- **Pasif SDR renk ölçümünün menü seçeneği ve test zamanlaması.** Ölçümün kendisi 2.1.4'te ayarsız olarak geri geldi.
- **Kare kaydı sürümü:** Direct3D 9 için araştırma köprüsü ve NR kare çiftleri.
- **Gecikme deneyleri** (E1–E4) ve modelsiz güncelleme paketi.

## Korunanlar

- Kare üretimi kodu OpenNR 0.7.2 ile aynı. Tek değişiklik, yalnız HUD seçeneği açıkken çalışan işaretli bloklar.
- F5 hareket motoru (Smooth düzeltmesi dışında), Daniel 0.10, Mochizuki Frame Reuse, Mochizuki 0.1.1-alpha-hotfix düzeltmeleri, OpenFG 0.1.1, OpenSR 0.1.2, Türkçe kurucu.
- Gecikme, VSync ve kuyruk ayarları 2.0.6 ile aynı. Çarpanın varsayılanı da aynı; yalnız seçtiğiniz çarpan artık doğru kaydedilir.

## OpenFG ve OpenSR (isteğe bağlı)

OpenFG `nvngx_dlssg.dll`, OpenSR `nvngx_dlss.dll` dosyasına ihtiyaç duyar. İkisi de NVIDIA'nındır ve pakette yoktur. `KUR.bat` sorduğunda dosyanın ya da klasörünün yolunu yazın veya dosyayı pencereye sürükleyin; Enter atlar. Dosya 64 bit olmalı ve sürümü 310.x ya da üstü olmalıdır. `KALDIR.bat` bu kopyaları da siler.

## Test durumu

- **GitHub CI:** Derleme, birim testleri (çarpanın kaydedilip geri okunması dahil), kurulum ve kaldırma (Windows PowerShell 5.1, Direct3D 9 yolu dahil). Yazılım GPU'su (WARP) üzerinde görüntü koruması (sahne seçenekleri dahil), renk ölçümü (sayaçlar işlemci karşılığıyla, ölçüm açıkken ve kapalıyken çıktı baytları aynı) ve F5 hareket motoru testleri. WARP gerçek ekran kartı değildir.
- **Gerçek kart, 2.1.3:** RX 9070 XT, 1440p, Call of Duty: World at War, 38 dakika. XeFG oturum boyunca açık kaldı; 8 açma ve 7 kapama başarılı. HUD katmanı 3 dakika çalıştı, çarpan değişimlerinde sorun çıkmadı. Görüntü korumasının deneysel seçeneklerinin çoğu açıktı. Çökme kaydı yok.
- **Gerçek kart, 2.1.4:** Denenmedi. Çarpan düzeltmesi ve renk ölçümü yalnız CI'da sınandı; renk ölçümünün gerçek kartta çalıştığına dair bir kayıt henüz yok.
- **Ölçülmeyenler:** Renk seçeneklerinin oyundaki etkisi (2.1.4'ün ölçümü bunu gösterecek) ve GPU maliyeti.

Sorun olursa 2.0.6 Stable Base paketine dönebilirsiniz; kaynağı `kaynak/2.0.6-stable-base` dalındadır.
