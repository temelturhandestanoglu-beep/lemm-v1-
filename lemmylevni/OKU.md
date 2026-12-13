# Lemmylevni 2.1.3

Eski oyunlarda AMD ekran kartıyla Neural Rendering (Mochizuki) ve XeFG kare üretimi. OpenNR 0.7.2 tabanı, 2.0.6 Stable Base üzerine kurulu.

**Varsayılan ayarlarla 2.0.6 gibi çalışır.** 2.1.x'te eklenen her şey kapalı gelir ve menüden açılır.

## Kurulum

1. Oyunu kapatın. ZIP'in tamamını oyun klasörünün dışında bir klasöre çıkarın.
2. `KUR.bat` dosyasını açın ve oyunun kendi `.exe` dosyasını seçin.
   - **32 bit oyunlar (Direct3D 9, 10, 11, OpenGL):** Oyunun yanına 32 bit köprü kurulur, 64 bit NR bileşenleri `OptiScaler64` klasörüne gider.
   - **64 bit oyunlar:** OpenNR'nin kendi kurulumu açılır; soruları İngilizcedir.
3. Soruların hepsinde Enter varsayılanı seçer:
   - **NR motoru:** Mevcut kurulumda önceki seçim kalır. Yeni kurulumda Mochizuki seçilir.
   - **Pasif SDR renk ölçümü:** Kapalı. Açarsanız oyun sırasında renk ölçümleri `OptiScaler.log` dosyasına yazılır. Görüntü kaydedilmez.
   - **NVIDIA dosyaları:** Yalnız OpenFG ve OpenSR için gerekir. Enter atlar.
   - **Kare kaydı sürümü (yalnız Direct3D 9):** Araştırma aracıdır. "Hayır" kalsın.

Önceki bir Lemmylevni kuruluysa (2.0.x, 2.1.x ya da test paketi) üzerine kurabilirsiniz:
- Mevcut `OptiScaler.ini` ayarlarınız korunur.
- Üzerine yazılan dosyalar oyun klasöründeki `Lemmylevni-yedek-<tarih>` klasörüne yedeklenir.
- Bir test paketinin kör test modu açık kaldıysa kurulum onu kapatır.

## Kaldırma

- **32 bit kurulum:** `KALDIR.bat`.
- **64 bit kurulum:** Oyun klasöründeki `Uninstall_OptiScaler_NR.bat`.

Kendi koyduğunuz model ve shader dosyaları korunur.

## Modeller

İki Mochizuki modeli (`dlssnr-amd/dlssnr.bin` ve `dlssnr-amd/dlssnr-small.bin`) paketin içindedir. `KUR.bat` onları doğrulayıp kopyalar. Eksik ya da bozuk modelleri onarmak için oyun kapalıyken `MOCHIZUKI-ONAR.bat` dosyasını açın.

Daniel 0.10 motoru için NeuralHub v0.10.0-pre.1 ayrıca kurulmalıdır.

## 2.1.3'te yeni (2.0.6'ya göre)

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
- **Pasif SDR renk ölçümü:** NR'nin rengi nerede değiştirdiğini üç noktada ölçer (oyun, NR sonrası, ekrana gitmeden önce). Sonuçları `OptiScaler.log` dosyasına `LemmySDR` satırları olarak yazar. Görüntüyü değiştirmez.

NR açıkken siyahlar ya da renkler farklı görünüyorsa başlangıç önerisi: Ton sadakati 1, Renk sadakati 1, Gölge ayrıntılarını koru açık. Bu öneri laboratuvar ölçümlerine dayanır; oyunda denenmedi.

### Kare üretimi (XeFG)

- **Ara karelerde sabit HUD'u geri yükle (deneysel):** 32 bit köprüdeki oyunlarda Insert → Neural → Temel sayfasında, "Upscaling olmadan NR" açıkken "Hareket motoru" satırının altındadır.
  - Sabit ve opak arayüz parçalarını ayrı bir katman olarak XeFG'ye verir; ara karelerde HUD bulanıklaşmaz.
  - Yalnız açıldığı oturum için çalışır.
  - Tekrar eden dünya desenleri (çit, fayans) arayüz sanılıp ara karelerde donuk kalabilir.

### Kararlılık

- F5 hareket motorundaki gölgelendirici kaynaklı çökme düzeltildi. Varsayılan motor FidelityFX'tir; F5'i seçmediyseniz bu değişiklik sizi etkilemez.

## Bu sürüme alınmayanlar

- **Deneysel hareket düzeltmeleri** (kenar ve ters dönüş, FidelityFX kenar genişletme, hareketli nesne koruması, çift yönlü doğrulama): Yazılım GPU'sundaki ölçümlerde ara kare izlerini %1–2'den fazla azaltmadılar. Menüde yoklar; kod yalnız test aracı olarak duruyor.
- **Gecikme deneyleri** (E1–E4) ve ayrı H1/E4 çekirdekleri.
- **Kör oyun testi ve sonuç toplama araçları:** Yalnız test paketlerinde.

## Korunanlar

- Kare üretimi kodu OpenNR 0.7.2 ile aynı. Tek değişiklik, yalnız HUD seçeneği açıkken çalışan işaretli bloklar.
- F5 hareket motoru (Smooth düzeltmesi dışında), Daniel 0.10, Mochizuki Frame Reuse, Mochizuki 0.1.1-alpha-hotfix düzeltmeleri, OpenFG 0.1.1, OpenSR 0.1.2, Türkçe kurucu.
- Gecikme, VSync, kuyruk ve çarpan ayarları 2.0.6 ile aynı.

## OpenFG ve OpenSR (isteğe bağlı)

OpenFG `nvngx_dlssg.dll`, OpenSR `nvngx_dlss.dll` dosyasına ihtiyaç duyar. İkisi de NVIDIA'nındır ve pakette yoktur. `KUR.bat` sorduğunda dosyanın ya da klasörünün yolunu yazın veya dosyayı pencereye sürükleyin; Enter atlar. Dosya 64 bit olmalı ve sürümü 310.x ya da üstü olmalıdır. `KALDIR.bat` bu kopyaları da siler.

## Test durumu

- **GitHub CI:** Derleme, birim testleri, kurulum ve kaldırma (Windows PowerShell 5.1), yazılım GPU'su (WARP) üzerinde görüntü koruması, HUD katmanı ve F5 testleri. WARP gerçek ekran kartı değildir.
- **Gerçek kart:** RX 9070 XT ve Call of Duty: World at War'da 2.1.3 test paketi yaklaşık 4 dakika çalıştı. 1440p, 3X kare üretimi: 48 gerçek, 144 gösterilen kare/s; takılma ve XeFG hatası olmadı. Oturum HUD deneyinin ortasında kapandı; nedeni bilinmiyor.
- **Ölçülmeyenler:** Yeni renk ve HUD seçeneklerinin oyundaki etkisi ve GPU maliyeti.

Sorun olursa 2.0.6 Stable Base paketine dönebilirsiniz; kaynağı `kaynak/2.0.6-stable-base` dalındadır.
