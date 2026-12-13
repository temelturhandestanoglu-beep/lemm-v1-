# Lemmylevni 2.1.3 (deneysel, OpenNR 0.7.2 tabanı)

## 2.1.3 ara kare deneyleri

World at War’ın 32 bit köprüsünde Insert → Neural → Temel yolunu açın. “Upscaling olmadan NR” açıkken “Hareket motoru” satırının altında deneysel seçenekler görünür. Tümü her oturumda kapalı başlar. FidelityFX varsayılandır.

- **Ara karelerde sabit HUD’u geri yükle (deneysel)** sabit, opak arayüz ayrıntılarını ayrı bir katmanda XeFG’ye verir. Tek başına kullanılabilir. Sabit sahne ayrıntıları da seçilebilir.
- **FidelityFX kenar duyarlı hareket genişletme (deneysel)** yalnız FidelityFX ile kullanılabilir.
- **Hareketli nesneleri koruyan kamera düzeltmesi (deneysel)** ve **Çift yönlü doğrulamalı kamera düzeltmesi (deneysel)** ayrı ayrı ya da birlikte çalışır. Eski “Kenar ve ters dönüş hareket düzeltmesi” kutusunu ayrıca açmanız gerekmez.

Windows WARP 2× deneyinde sabit HUD hatası düştü. Hareket değişiklikleri %15 iz azaltma hedefine ulaşmadı. Bazı sahnelerde ince şerit ve hareketli kenar hatası arttı. Fiziksel ekran kartında oyun sonucu henüz yok.

## 2.1.2 kararlılık düzeltmeleri

- 8×8 ve 16×16 arasında geçişte yalnız blok tabloları yeniden oluşturulur. Tam ekran dokuları korunur.
- Koruma geçmişi, NR kare atladığında, zaman aşımından dönüşte, hareket verisi hazır olduğunda ve işlem ızgarası değiştiğinde sıfırlanır.
- Zamansal filtre kapatılınca artık kullanılmayan geçmiş dokuları bırakılır. Kare kaydında okuma tamponları kopyalama sonrası serbest bırakılır.
- Menü ve varsayılan ayarlar 2.1.1 ile aynıdır. Fiziksel GPU ve oyun performansı ölçülmedi.

## 2.1.1 deneysel görüntü ayarları

Insert → DLSS Neural Rendering → Lemmylevni görüntü koruması. Yeni seçenekler kapalı gelir.
Yalnız 8 bit SDR ve ölçeklemesiz NR yolunda çalışır. Oyun yeniden başlatılmadan değiştirilebilir.

- Sabit bölgelerde titreşim azaltma, çevredeki 5×5 piksel değişmediyse önceki sonucu sınırlı oranda kullanır. Sahne kesiminde ve koruma ayarı değiştiğinde geçmiş sıfırlanır.
- Gölge ayrıntılarını koru, koyu alanlarda oyundan sapmayı en fazla iki seviye azaltır. Kaybolmuş ayrıntıyı yeniden üretemez.
- Kenar halelerini azalt, yüksek kontrastlı kenarlarda yerel parlaklık aralığının dışına taşan değerleri yumuşatır.
- İnce ton ve renk blokları, 16×16 yerine 8×8 kullanır. Ton veya renk sadakati açıkken karşılaştırın.
- HUD artık tek seviyelik 8 bit değişimleri algılar. Değişen piksel eski HUD maskesinden hemen çıkar.

Önerilen başlangıç ayarı ton ve renk sadakati 1, gölge koruması açık. Diğer seçenekleri ihtiyaca göre açın.
RX 9070 XT oyun performansı ölçülmedi. WARP süreleri yazılım tabanlıdır.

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

- Geliştirme sürümü. Yeni ayarlar kapalıyken oyunda çalışan davranış 2.0.6 ile aynı.
- **Görüntü koruması (yeni, hepsi varsayılan kapalı; yalnız eski oyunlardaki "NR without upscaling" yolu):** Insert
  menüsü, DLSS Neural Rendering sayfası, **Lemmylevni image guard (old games)** başlığı. NR'den sonra, kare üretiminden
  önce çalışır. İngilizce menüdeki karşılıkları:
  - **Tone fidelity (ton sadakati), 0–1:** NR'nin değiştirdiği siyah seviyesini ve genel parlaklık dengesini oyunun
    kendi karesine geri çeker (16 piksellik alanlar ölçeğinde). NR'nin ince ayrıntısı ve kenarları kalır. 1 = oyunun tonu.
  - **Colour fidelity (renk sadakati), 0–1:** Aynısı renk için: NR'nin kaydırdığı doygunluk ve renk tonu oyununkine döner.
    Sahne geçişlerinden sonraki ton sıçramasını da bastırır.
  - **HUD guard (HUD koruması), 0–1:** Kamera hareket ederken hiç değişmeyen kenar pikselleri (harita, cephane, yazı)
    HUD sayılır ve oraya oyunun kendi pikseli konur. Birkaç kare kamera hareketinden sonra devreye girer.
  - **Dither (bantlaşma önleme):** NR'nin sonucu ekranın 8 bitine yuvarlanmadan önce görünmez bir gürültü ekler;
    gökyüzü, sis ve karanlık geçişlerde basamak basamak bantlar oluşmaz.
  - İşlemci karşılığıyla sınandı (yapay NR kaymasında kaba renk farkı 0,047 → 0,0008, NR ayrıntısının %99,7'si kaldı);
    GPU kodu GitHub'da yazılım GPU'su (WARP) üstünde aynı sonuçla sınandı. **Oyunda denenmedi, FPS ölçülmedi.**
- **Kare kaydı sürümü (araştırma; yalnız 32-bit Direct3D 9 oyunları: World at War gibi):** `KUR.bat` Direct3D 9
  köprüsünü kurarken "Kare kaydı sürümü kurulsun mu?" diye sorar. Varsayılan "Hayır": normal köprü kurulur, hiçbir şey
  değişmez. "Evet" seçilirse oyun içinde iki tuş çalışır:
  - **Pause/Break (A, yalnız renk):** sonraki 45 karenin görüntüsü.
  - **Scroll Lock (B, renk + derinlik + NR çiftleri):** sonraki 30 karenin görüntüsü ve derinliği; ayrıca NR açıksa
    sonraki 4 karenin NR'den önceki hâli, NR'nin cevabı ve ekrana giden hâli ayrı bir klasöre (`<tarih-saat>-nr`:
    `giris-NNN.png`, `nr-NNN.png`, `cikis-NNN.png`) yazılır. Bu çiftler siyah, renk, HUD, bantlaşma ve hale ölçümü içindir. **Oyunda kenar yumuşatma
    (Anti-Aliasing) kapalı olmalı**; açıksa kayıt başlamaz, hata bip sesi gelir. Derinliği okuyabilmek için kayıt
    süresince oyunun derinlik tamponu okunabilen bir kopyayla değiştirilir, kayıt bitince geri konur.
  - Başlarken ve yazma bitince bip sesi gelir. Kayıt sırasında oyun yavaşlar.
  - Klasör: oyun klasöründe `OptiScaler64\Lemmylevni-Kareler\<tarih-saat>-renk` ya da `-derinlik`. Klasörü ZIP'leyip
    gönder; kayıt sırasındaki görüş açısını (FOV) da yaz. Tuşa basınca `OptiScaler64\\dx9-x86.log`'a "tuşu algılandı" yazılır.
  - F11/F12 kullanılmaz: Call of Duty'de F12 oyunun kendi ekran görüntüsü tuşu.
  - World at War'da Pause oyunu duraklatır (menü açılır); orada yalnız Scroll Lock kullanın.
  - Kayıttan sonra oyunda bozukluk görürsen (gölge, sis, siyah ekran) oyunu yeniden başlat ve bana yaz.
  - Normal köprüye dönmek için `KUR.bat`'i yeniden çalıştırıp "Hayır" de.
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
