# Lemmylevni 2.1.14 · Kayıpsız performans çalışması

**17 Aralık 2026 · Claude · temel `kaynak/2.1.13` = `b78b5356` · dal `work/lemmylevni-mochizuki-only` · aday 2.1.14, yayımlanmadı**

Bu çalışma 2.1.13'ün aynı kareyi, aynı Mochizuki modeliyle ve aynı ayarlarla daha az işle üretmesini hedefledi. İki turda yapıldı: ilk tur A–F adaylarını uyguladı, ikinci tur (P0/P1) bağımsız kaynak kod incelemesinin bulduğu eksikleri kapattı. Değişen her yol için görüntü eşitliği bit düzeyinde sınandı. **Fiziksel ekran kartı kullanılmadı.** Testler Linux işlemcisinde, Windows'un yazılımsal grafik işlemcisi WARP'ta (D3D12 debug layer ve GPU-based validation ile) ve GitHub'ın Windows makinelerinde çalıştı. Bu yüzden FPS veya milisaniye kazancı yazmıyorum. Kaldırılan iş kendi birimiyle (komut, bayt, işlemci süresi, WARP yazılım süresi) veriliyor.

Gecikme, XeLL, Anti-Lag, Reflex, VSync, FPS sınırı, kare çarpanı, kuyruk, `Pipelined`, model, ağırlıklar, çözünürlük, foveation, Frame Reuse, FG ayarları ve kullanıcı ayarları değişmedi. Yeni özellik eklenmedi. Kilitli kare üretimi dosyalarına (142 dosya, `fg-korunan.txt`, `LEMMY_HUD213` blokları) dokunulmadı; `smooth_lock.py` aynı özetlerle geçti. ASD kapsam dışında.

## Sonuç

| Değişiklik | Ne değişti | Nerede işe yarar | Görüntü | Karar |
|---|---|---|---|---|
| **A** DX9 köprüsünde kare kopyası | Yok (yalnız yoklama) | — | — | **Uygulanamaz.** Kilitli dosya, ayrıca düz D3D9 aygıtı belleği saran dokuyu reddediyor |
| **B1** Hareket tamponu temizliği | Geçerli optik akışta temizlik yok | NR'li ve NR'siz Present yolu, FidelityFX (varsayılan) | Bit bit aynı | **Uygulandı** |
| **B2** Sentetik derinlik temizliği | Doku başına bir kez | Gerçek derinliği olmayan Present yolu | Bit bit aynı | **Uygulandı** |
| **B3** Optik akış girişi kopyası | 8 bit karede (RGBA8 ve BGRA8) kopya yok | RGBA8 ve BGRA8 Present yolu | Bit bit aynı | **Uygulandı** (BGRA8 ikinci turda) |
| **C** Görüntü korumasının blok geçişi | Ton/renk kapalıyken OKLab hesabı yok | HUD koruması veya zamansal titreşim azaltma açık, ton ve renk kapalı | Bit bit aynı | **Uygulandı** |
| **P0-1** Changes yedeği | Changes yapılamazsa aynı karede Blocks, tek deneme, tek uyarı | C'nin çalıştığı her durum | Changes'i çalışan korumayla aynı | **Uygulandı** |
| **D** Son birleştirme | Gölgelendirici + kopya yerine tek kopya | RGBA8 ve RGB10A2 Present yolu, ek koruma kapalı | Bit bit aynı | **Uygulandı** |
| **BGRA8 çizim durumu** | Çizimin okuduğu doku çizim boyunca PIXEL_SHADER_RESOURCE'ta | BGRA8 Present yolu | Bit bit aynı | **Uygulandı** (2.1.13'ten gelen API hatası) |
| **E** Kapalı kişi koruması | Her karede yol kurulmuyor | Kişi koruması kapalı (varsayılan) | Etkisiz | **Uygulandı** |
| **F / P1** Mochizuki çalışma zamanı | B3'ün BGRA8'e genişlemesi dışında yok | — | — | **İncelendi.** Kalan büyük iş D3D12–Vulkan aktarımı; gerçek kart gerektiriyor ([mochizuki-p1.md](mochizuki-p1.md)) |

**World at War** (köprü görüntüyü BGRA8 verir): B1, B2, B3 ve BGRA8 çizim düzeltmesi çalışır. HUD koruması veya zamansal titreşim azaltma açık ve ton/renk kapalıysa C de çalışır. D, BGRA8 çizimini değiştirmez. 1440p'de kaldırılan bellek trafiği kuramsal olarak karede 56,25 MiB (B1 + B2 + B3); 640 GB/s'de yaklaşık 0,09 ms, 69 FPS'lik bir karenin yaklaşık %0,6'sı. Düzeltme karşılığında karede iki okuma→okuma durum geçişi eklenir.

**Black Ops II** (29 Kasım 2026 kayıtları: 2560x1440, DXGI biçimi 28, paylaşılan doku, gerçek sahne derinliği): B1, B3 ve D çalışır; C aynı koşulla. B2 çalışmaz, çünkü gerçek derinlik her karede gelir. Kuramsal fark karede 70,3 MiB, yaklaşık 0,115 ms.

Bu değerler tavan hesaplarıdır. Sürücünün hızlı temizleme ve sıkıştırması gerçek maliyeti bunun altına indirebilir. Gerçek etki ölçülmedi; farkın ölçüm gürültüsü içinde kalması mümkündür.

## İkinci tur: P0 ve P1

### P0-1 Changes gölgelendiricisi: ayrı hata yolu

Changes derlenemezse veya PSO'su oluşturulamazsa görüntü koruması artık kapanmıyor (`broken` bayrağı kullanılmıyor). Hazırlık karede hiçbir komut kaydedilmeden önce yapılıyor; hata kendi `try/catch` bloğunda yakalanıyor, `changesFailed` ve `changesError` dolduruluyor. Dağıtım `changes` yoksa `blocks` seçtiği için ilk karede de Blocks çalışıyor. `changesFailed` yeni denemeyi engelliyor; doku bırakma, boyut değişimi ve boşta kalma bayrağı sıfırlamıyor. `PresentExperimental.h` günlüğe bir kez `light HUD pass unavailable (...); the full block pass runs instead` yazıyor.

`tests/guard_changes214.cpp` (WARP, debug layer) hatalı korumayı her karede Changes'i çalışan bir referans korumayla karşılaştırıyor. Adımlar: HUD ve zamansal kareler, sıfırlama, 3 ve 10 karelik boşta kalma, geçersizleştirme, yalnız renk, yalnız zamansal; bir varyant ton/renkle başlıyor.

| Senaryo | Enjeksiyon | Sonuç |
|---|---|---|
| Changes PSO reddedildi, 643x367 ve 1920x1080 | `CreateComputePipelineState` vtable kancası, E_OUTOFMEMORY | 35 kare; çıktı ve 31 HUD maskesi bit bit aynı; koruma açık; Changes 1 kez denendi |
| Ton/renk karelerinden sonra Changes PSO reddedildi | Aynı | 41 kare, 37 maske aynı; 1 deneme |
| Changes gölgelendiricisi derlenemedi (çalışma anında derleyen yapı) | `D3DCompile` kancası | 35 ve 41 kare aynı; derleme 1, PSO 0 |
| Blocks PSO reddedildi (zorunlu program) | Aynı | `Record` bir kez hata verdi, sonraki 34 karede NR yanıtı değiştirilmeden geçti (2.1.13 davranışı) |

CI iki yapı derliyor: çalışma anında HLSL derleyen (5 Changes senaryosu + Blocks) ve ürünün gömülü bayt koduyla (`LEMMY_GUARD_DXBC`; 3 PSO senaryosu + Blocks). Debug layer 222 ve 146 gönderimi denetledi, uyarı 0.

### P0-2 Görüntü eşitliği: 1080p, 1440p ve 4K

`tests/lemmylevni2/guard214.py` iki sürümün korumasını kendi başlıklarından ayrı ad alanlarıyla (`Guard213`, `Guard214`) derleyip aynı karelerle çalıştırıyor ve her karede her tamponu ayrı ayrı okuyor. Hücreler, o tamponun karşılaştırılıp aynı bulunduğu kare sayısı:

| Boyut | Yapılandırma | Kare | Çıktı | HUD maskesi | Önceki kare | Zamansal geçmiş | Değişim payı | Denetlenen gönderim |
|---|---|---|---|---|---|---|---|---|
| 323x193 | 18 | 286 | 286 | 270 | 270 | 172 | 257 | 882 |
| 643x367 | 18 | 215 | 215 | 203 | 203 | 130 | 192 | 666 |
| 1920x1080 | 10 | 100 | 100 | 100 | 100 | 69 | 86 | 310 |
| 2560x1440 | 6 | 48 | 48 | 48 | 48 | 39 | 40 | 150 |
| 3840x2160 | 5 | 40 | 40 | 40 | 40 | 31 | 33 | 125 |

- Ton/renk açıkken blok ortalamaları (`blockFrame`, `blockAnswer`) tam karşılaştırılıyor. Yalnız HUD/zamansal modda yalnız `.w`; C bu modda OKLab ortalamalarını hesaplamıyor ve onları okuyan bir geçiş yok.
- HUD geçmişinin yeni yapıldığı 81 karede değişim payı ve `blockFrame.w` karşılaştırılmıyor (aşağıda "Bulunan eski sorunlar"). O karelerde de çıktı, maske, önceki kare ve geçmiş karşılaştırılıyor.
- WARP yazılım süresi (GPU süresi değil), HUD açık, ton/renk kapalı: 1080p 159,46 → 116,30 ms, 1440p 223,62 → 159,42 ms, 4K 506,18 → 365,99 ms. Ton/renk açıkken C çalışmadığı için süre aynı (4K 1545,98 → 1563,83 ms).

Korumanın hareket veya derinlik girdisi yok. Hareket vektörleri ve derinlik `tests/lemmylevni2/guides214_warp.py` ile aynı çözünürlüklerde, her gönderilen karede ayrı ayrı karşılaştırıldı (hareket, derinlik, Optical Flow vektörleri, tutulan hareket, bayraklar):

| Boyut | Diziler | Kare | Geçerli Optical Flow | F5 | Gerçek derinlik | Doğrulama |
|---|---|---|---|---|---|---|
| 1920x1080 | RGBA8, BGRA8, RGB10A2, biçim geçişi | 205 | 97 | 15 | 9 | Debug layer + GBV, 618 gönderim |
| 2560x1440 | RGBA8, BGRA8, RGB10A2, biçim geçişi, BO2 | 235 | 121 | 15 | 39 | Debug layer |
| 3840x2160 | RGBA8, biçim geçişi | 95 | 43 | 5 | 3 | Debug layer |

1440p ve 4K birlikte 994 gönderim denetlendi; bütün çalışmalarda uyarı 0. NR'nin kendi zamansal geçmişi Mochizuki çalışma zamanında; 2.1.14 o koda dokunmadı.

### P0-3 B3 ve D

B3'te kopya sayısı her karede zorunlu kontrol (`guides214.py` Linux, `guides214_warp.py` WARP): Optical Flow çalışma sayısı iki sürümde aynı; 2.1.13'ün kopyası çalışma sayısına eşit; 2.1.14'ün kopyası RGBA8 ve BGRA8'de 0, RGB10A2'de çalışma sayısına eşit; `flowInput` yalnız RGB10A2 bağlamında var. `FlowReadsInput()` kasıtlı olarak yanlış döndürülünce test ilk karede kırmızı.

| Biçim | Linux çalışma | Linux 2.1.13 / 2.1.14 kopya | WARP çalışma | WARP 2.1.13 / 2.1.14 kopya |
|---|---|---|---|---|
| RGBA8 (28) | 110 | 110 / 0 | 231 | 231 / 0 |
| BGRA8 (87) | 59 | 59 / 0 | 124 | 124 / 0 |
| RGB10A2 (24) | 59 | 59 / 59 | 124 | 124 / 124 |

Aynı bağlamda RGBA8 → BGRA8 → RGB10A2 → RGBA8 geçişi Linux'ta ve WARP'ta 1080p, 1440p ve 4K'da (boyut başına 40 kare) 2.1.13 ile aynı. FidelityFX SDK v2 (`60f4ea81`) SRV'yi dokunun kendi biçiminde yapıyor (`RegisterResourceDX12`, `convertFormatSrv` BGRA8'i değiştirmiyor); prepare-luma `.rgb` okuyor. WARP'ta her 8 bit kodda BGRA8 ve RGBA8 karenin kendi görünümü `flowInput` görünümüyle aynı float4'ü yükledi (`present214_warp.cpp`); RGB10A2 kontrolünde 8 bit kopya beklendiği gibi farklı.

D için `tests/lemmylevni2/compose214.py`, `ComposeBgra`'dan `Compose`'a kadarki gövdeyi (`ComposeCopies` dahil), `Texture`'ı, `CHECK` ve `TRANSITION` yardımcılarını iki sürümün başlığından kesip aynı düzenekte çalıştırıyor. Boyutlar 1283x721, 1080p, 1440p, 4K; biçimler RGBA8, RGB10A2, BGRA8; yanıt türleri çalışma zamanının yanıtı (aynı boyut ve daha büyük), başka biçimde yanıt, kararlılaştırıcı/foveation çıktısı (RGBA16F, NON_PIXEL_SHADER_RESOURCE) ve koruma çıktısı (RGBA16F, iki okuma durumu); arka tampon PRESENT ve RENDER_TARGET (BGRA8 + RENDER_TARGET çıkarıldı: ürün bunu vermiyor, iki sürüm de orada geçersiz RT→RT bariyeri kuruyor). 88 durum × 3 kare: 2.1.14 84 karede kopyaladı, 120'sinde gölgelendiriciyi çalıştırdı, 60'ında çizdi.

Her karede `ID3D12DebugCommandList::AssertResourceState` ile yanıtın kendi durumuna (çalışma zamanı yanıtında NON_PIXEL_SHADER_RESOURCE), arka tamponun gelen durumuna ve `output`'un COMMON'a döndüğü denetlendi (1584 kontrol). İkinci bir komut listesi yanıtı NON_PIXEL_SHADER_RESOURCE'tan geçiren bir bariyerle başlıyor. `ComposeCopies` kararı beklenene eşit, iki sürümün arka tamponu bayt bayt aynı. Debug layer + GBV: 880 gönderim, uyarı 0. Kırmızı/yeşil: GBV 2.1.13'ün BGRA8 çiziminde "Incompatible resource state" bildiriyor, 2.1.14 temiz.

### Black Ops II senaryosu

29 Kasım 2026 kayıtlarındaki yapılandırma (2560x1440, biçim 28, paylaşılan doku, gerçek derinlik) üç teste eklendi. `guides214.py`: 30 kare, sentetik derinlik hiç temizlenmiyor (zorunlu kontrol), kılavuzlar aynı, `flowInput` kopyası 0. `guides214_warp.py`: 30 kare, 24'ünde geçerli Optical Flow, hepsinde gerçek derinlik, her tampon aynı. `compose214.py`: 2560x1440 biçim 28'de D'nin kopya yolu dahil arka tampon aynı. DX11–DX12 paylaşılan dokunun kendisi canlandırılmadı; D arka tampona 2.1.13 gibi yine bir kopyayla yazıyor (`CopyResource` yerine `CopyTextureRegion`). Gerçek BO2 oyun testi yapılmadı.

### P1: Mochizuki NR çalışma motoru

Ayrıntı [mochizuki-p1.md](mochizuki-p1.md)'de. Kayıpsız kalan en büyük iş D3D12 ile Vulkan arasındaki aktarım: karede 12 tam kare, 1440p'de 168,8 MiB (≤0,28 ms kuramsal). Arabellek yerine paylaşılan görüntü (P1-2) sürücüye bağlı ve WARP/lavapipe'ta çalıştırılamadığı için uygulanmadı; gerçek kartta varsayılan kapalı ayrı bir deney ister. Descriptor hazırlığı, bariyerler, işlemci–GPU eşitlemesi, ACO/RDNA4 ve aynı karede tekrar incelendi; güvenli ve ölçülebilir bir değişiklik bulunmadı. Uygulanan tek P1 değişikliği B3'ün BGRA8'e genişlemesi.

### P1: 2.1.13 tam kurulumundan yükseltme

`tam-paket` işi yayımdaki `Lemmylevni-2.1.13-Tam-Kurulum.zip`'i indirip SHA-256 ile doğruladı (`e0b362ec…`), 2.1.14 tam paketini oluşturup karşılaştırdı ve `installer_test.ps1`'in J bölümünde 2.1.13'ü kendi `KUR.bat`'ıyla kurup üstüne 2.1.14'ü kurdu (x86: 32 bit köprü, `-Api dxgi`; x64: `-Proxy dxgi.dll`).

- İki mimaride: 2.1.13 kuruldu; yükseltme yeni çekirdeği kurdu; 2.1.13'ün INI'si bayt bayt korundu; NR ağacı 2088 dosya, yeniden kurulan 863 dosya SHA-256 ile doğru; çalışma zamanı ve iki model yeni paketle aynı; bozuk model onarıldı ve INI yine aynı; kaldırma oyunun programını korudu.
- Paket: 2468 dosyanın 2455'i aynı, 13'ü değişik, eklenen ve çıkan yok. `dlssnr-amd/` altındaki 2088 dosya ve üç kare üretimi DLL'i birebir aynı. Değişenler yeniden derlenen programlar ve sürüm metinleri; `MochizukiNrRuntime.dll`'in kaynağı değişmedi, CI yeniden derlediği için bayt farkı var. INI'nin etkin ayarları aynı.
- Kurucu testlerinin tamamı: 142 kontrol geçti, 0 başarısız.

## Aday tablosu

1440p bir kare 2560 × 1440 × 4 bayt = 14,06 MiB. Bayt sayıları kuramsaldır.

| Aday | Değişen dosya ve fonksiyon | 2.1.13 | Aday | Fark ve birim | Görüntü eşitliği | Kanıt türü | Karar ve gerekçe |
|---|---|---|---|---|---|---|---|
| A.1–A.3 | Yok (`tests/dx9_sysmem214.cpp` yoklaması) | Düz D3D9: GetRenderTargetData + LockRect + 14,06 MiB memcpy | Düz D3D9: `CreateTexture(D3DPOOL_SYSTEMMEM, kullanıcı belleği)` **D3DERR_INVALIDCALL** (0x8876086C) | — | — | Windows CI, Microsoft Basic Render Driver | **Elendi.** Dosyalar kilitli; üstelik WaW'ın aygıt türü bu yolu reddediyor. D3D9Ex kabul ediyor (kopya 1,474 → 0,597 ms) ama köprü Ex aygıtta zaten GPU dokusu paylaşıyor |
| A.6 | Yok | `UpdateSubresource` sonrası bekleme | — | — | — | Kod | Kilitli `host.cpp`; dokunulmadı |
| B1 | `PresentExperimental.h`: `Frame`, `RecordMotion`, `ClearGuide` | Her karede hareket temizliği (R16G16F) | Yalnız F5'ten önce ve densify çalışmayan karede | Kararlı karede −1 temizlik, −14,06 MiB yazma | Densify temizlenmiş ve çöp dolu tamponda bit bit aynı (7 boyut × 8 durum); FG'ye giden hareket her karede aynı | WARP D3D12 (debug layer, GBV) + Linux benzetimi | Uygulandı |
| B2 | `PresentExperimental.h`: `Frame`, `depthHalf` | Her karede 0,5 temizliği (R32F) | Doku başına bir kez; bayrak liste kuyruğa verilince konur | Kararlı karede −1 temizlik, −14,06 MiB yazma | Derinlik her karede aynı | Aynı | Uygulandı. Derinliğe yalnız `Frame` yazıyor |
| B3 | `PresentExperimental.h`: `RecordFlow`, `FlowReady`, `FlowReadsInput` | Her Optical Flow karesinde `PresentCompose` ile `flowInput` kopyası | 8 bit karede FidelityFX `input`'u okur | Karede −1 dağıtım, −28,13 MiB okuma+yazma; `flowInput` yapılmıyor (−14,06 MiB VRAM) | Akış vektörleri ve hareket aynı; her 8 bit kodda aynı float4 | FidelityFX kaynağı + WARP + Linux | Uygulandı. RGBA8 ilk turda, BGRA8 ikinci turda; RGB10A2 eski yoldan |
| C | `GoruntuKoruma.h`: `Changes`, `Record`, `Compile`; `tools/gen_nr_guard.ps1` | Ton/renk kapalıyken de `Blocks` her pikselde iki sRGB→doğrusal ve iki OKLab dönüşümü | `Changes` yalnız değişen piksel payını, aynı indirgeme ve bölmeyle | 4K'da en çok 16.588.800 piksel dönüşümü | Çıktı, maske, önceki kare, geçmiş, değişim payı ve blok değerleri 689 karede aynı | WARP, 5 boyut, debug layer | Uygulandı. Ton/renk yolu değişmedi |
| P0-1 | `GoruntuKoruma.h`: `Record`, `ChangesUnavailable`; `PresentExperimental.h` günlük | Yok (Changes 2.1.14'te geldi) | Changes hatasında aynı karede Blocks, tek deneme, tek uyarı | Normal çalışmada fark yok | Changes'i çalışan korumayla aynı | Hata enjeksiyonu, WARP, iki yapı | Uygulandı |
| D | `PresentExperimental.h`: `Compose`, `ComposeCopies`, `Frame` | `PresentCompose` (`result → output`) + `CopyResource(back, output)` | `CopyTextureRegion(back, result)` | −1 dağıtım, −28,13 MiB okuma+yazma (1440p); 4K'da −63,28 MiB | Arka tampon 4 boyut, 3 biçimde aynı; 1584 durum kontrolü | Ürün kodu, WARP, debug layer + GBV | Uygulandı. Yalnız yanıt çalışma zamanının kendisiyse (`RecordOutputs` onu NON_PIXEL_SHADER_RESOURCE'ta bırakıyor) |
| BGRA8 durum | `PresentExperimental.h`: `Compose` (`resultState`), `Frame` | Piksel gölgelendiricisi NON_PIXEL_SHADER_RESOURCE'taki `result`'u okuyor | Çizim boyunca iki okuma durumu, sonra geri; koruma çıktısında ek geçiş yok | WaW'da karede +2 okuma→okuma geçişi | Arka tampon aynı | GBV kırmızı/yeşil | Uygulandı (doğruluk) |
| E | `PersonInference.h`: `Provider::Off`; `AmdBridge.cpp` | Kapalıyken her karede yol kopyası, `absolute()`, iki kilit | `Off()` doğruysa `Prepare` çağrılmıyor | Windows işlemcisi: 485 ns → 21 ns / kare | Etkisiz | Windows CI ölçümü | Uygulandı |
| F / P1 | Yok (B3 BGRA8 dışında) | Karede 12F D3D12–Vulkan aktarımı | — | — | — | Kod incelemesi | Değiştirilmedi; ayrıntı `mochizuki-p1.md` |

## Testler

| Test | Ne sınıyor | Sonuç |
|---|---|---|
| `tests/guard_changes214.cpp` (WARP, debug layer) | Changes'in PSO ve gölgelendirici hatası, Blocks'un hatası; iki yapı | Bütün senaryolar geçti (yukarıda) |
| `tests/lemmylevni2/guard214.py` + `tests/guard214_warp.cpp` (WARP, debug layer) | Koruma, 5 boyut, her ara tampon | 689 kare aynı |
| `tests/lemmylevni2/guides214_warp.py` (WARP, debug layer, 1080p'de GBV) | `Frame`'in kılavuz bloğu, `RecordMotion`, `RecordFlow`, B3 sayıları, biçim geçişi, BO2 | 535 kare aynı, 1612 gönderim, uyarı 0 |
| `tests/lemmylevni2/compose214.py` (WARP, debug layer + GBV) | Üründeki `Compose` ve `ComposeCopies`, durumlar, kırmızı/yeşil | 88 durum × 3 kare, 1584 durum kontrolü, 880 gönderim, uyarı 0 |
| `tests/present214_warp.cpp` (WARP) | Densify, birleştirme ile kopya, Optical Flow'un okuduğu renk | 56/56 densify; 6 birleştirme durumu; BGRA8 ve RGBA8 renk eşit, RGB10A2 kontrolü farklı |
| `tests/lemmylevni2/guides214.py` (Linux) | Aynı parçalar durum denetleyen sahte listede, 251 kare, üç biçim, biçim geçişi, BO2 | Kılavuzlar her karede aynı. Temizlik 463 → 132, kararlı 82 karede 164 → 0; B3 sayıları yukarıda. 2.1.13 başlığında `--expect-waste` ile kırmızı |
| `tests/person_off214.cpp`, `tests/dx9_sysmem214.cpp` (Windows) | E ve A | Geçti; 485 → 21 ns; düz D3D9 reddetti |
| `foveation210.py`, `nr_descriptors`, `nr_fence`, `present_skip`, `f5_engine_select`, `halo210.py` | Uyarlanan mevcut testler | Geçti; kontroller kesin kaldı (`foveation210.py` yeni `resultState` çağrısını ve ataması da arıyor) |
| Mevcut testler | `run.py` 32/32, 2.1.10–2.1.13 grupları, kilit, F5 | Geçti |
| Tam paket ve kurucu | 2.1.13 ile paket karşılaştırması; x86 ve x64 temiz kurulum, güncelleme, onarım, kaldırma, 2.1.13'ten yükseltme | 142/142 kontrol geçti |

Test ortamı: D3D12 debug layer, NuGet'teki Microsoft.Direct3D.D3D12 1.615.1 paketinden. Paketin `D3D12Core.dll`'i depodaki kopyayla bayt bayt aynı (SHA-256 07D286C3…), iki DLL de geçerli Microsoft imzalı; `tools/warp214-agility.ps1` imza veya eşitlik tutmazsa duruyor. GBV her çalışmada kasıtlı bir hatayı yakalayarak kendini sınıyor.

## Bulunan eski sorunlar

1. **BGRA8 çiziminin kaynak durumu (düzeltildi).** World at War'da son birleştirme bir çizimdir (`ComposeBgra`); piksel gölgelendiricisi `result`'u okur. Çalışma zamanının yanıtı, kararlılaştırıcının çıktısı ve foveation çözümü o anda yalnız NON_PIXEL_SHADER_RESOURCE'tadır. GBV bunu "Incompatible resource state … Shader Stage: PIXEL" olarak bildirdi (CI 50107848809). WaW'da görünür bir hata bilinmiyor; sonuç sürücünün bu ihlale nasıl davrandığına bağlıydı. 2.1.14 çizim için durumu iki okuma durumuna yükseltip geri indiriyor.
2. **Görüntü korumasının ilk karesi (değiştirilmedi).** Koruma HUD geçmiş dokularını yeni yaptığı karede (ilk kare, boyut değişimi, uzun boşta kalma) henüz yazılmamış `previous` dokusunu okuyor; 2.1.13 ve 2.1.14'te aynı. O karenin `share` ve `blockFrame.w` değerleri yeni belleğin içeriğine bağlı, ama kare bir sıfırlama karesi (flags & 8) olduğu için çıktı, maske, önceki kare ve geçmiş bunları kullanmıyor. CI 50110679604 (1080p) ve 50112710170 (1440p) bu iki değerin iki koruma örneği arasında ayrıştığını yakaladı; çıktı, maske ve geçmiş aynıydı. Görüntüye etkisi olmadığı için ürün kodu değişmedi; test yalnız bu iki değeri yalnız bu karelerde dışarıda bırakıyor.

## Çalıştırılamayan testler

- Fiziksel RX 9070 XT, gerçek oyun, FPS, kare süresi, giriş gecikmesi: bu oturumda kart yok.
- `Context::Frame`'in tamamı uçtan uca çalıştırılmadı. OptiScaler'ın yapılandırması, gerçek FidelityFX ve Mochizuki çalışma zamanı gerekiyor. Değişen kod parçaları başlıktan kesilip çalıştırıldı; FidelityFX yerine sahte bir akış geçişi, F5 yerine bir UAV temizliği kullanıldı.
- D3D12–Vulkan aktarımı WARP ve lavapipe'ta çalışmıyor; P1-2 burada sınanamaz.
- GBV 1080p kılavuz testinde ve `compose214`'te açık; 1440p/4K kılavuz testi ve koruma testi yalnız debug layer ile (GBV WARP'ta bu boyutlarda çok yavaş).
- BO2'nin paylaşılan dokusu canlandırılmadı.
- A yoklaması Microsoft Basic Render Driver'da çalıştı; AMD sürücüsünde denenmedi.
- `clang-format Check` her çalışmada olduğu gibi kırmızı (üst kaynak kodu, AGENTS.md'de bilinen durum).

## Kalan riskler

1. **D, çalışma zamanının sözleşmesine dayanıyor.** `RecordOutputs` yanıtı NON_PIXEL_SHADER_RESOURCE'ta bırakmazsa kopyanın geçişi yanlış olur. Kopya yalnız `result == runtimeAnswer` iken seçiliyor.
2. **B2'nin bayrağı.** Derinliğe yalnız `Frame`'in yazdığı bugünkü koda göre doğru. Derinliğe yazan yeni bir geçiş bayrağı da düşürmeli.
3. **B3, FidelityFX'in SRV'si.** FidelityFX SDK güncellenirse yeniden bakılmalı.
4. **BGRA8 düzeltmesinin maliyeti.** WaW'ın her karesine iki durum geçişi ekliyor; sürücüdeki maliyeti ölçülmedi.
5. **Kazanç küçük olabilir.** Kaldırılan işlerin bir kısmı (temizlikler) AMD donanımında zaten çok ucuz olabilir.

## Gerçek kartta yapılması gerekenler

1. World at War, 1440p, XeFG 2×: 2.1.13 ve 2.1.14 aynı sahnede, sırayla, beşer kez 120 sn. `LemmyFrame213` satırlarından kaynak FPS, 50 ms üstü aralıklar, p99.
2. Black Ops II: günlükte biçim 28 ve aynı ölçüm.
3. HUD koruması açık, ton/renk kapalı bir WaW oturumu (C); günlükte `light HUD pass unavailable` uyarısı çıkmamalı.
4. Aynı sahnenin 2.1.13 ve 2.1.14 ekran görüntüleri, WaW ve BO2.
5. P1-2 ancak bunlardan sonra, ayrı ve varsayılan kapalı bir deney olarak.

## Yayın görüşü

Aday teknik olarak hazır: değişen her yolun görüntüsü bit düzeyinde aynı, P0 maddelerinin hepsi kanıtlandı, CI'nin bütün işleri ve 2.1.13'ten yükseltme dahil 142 kurucu kontrolü yeşil. Kazancı gerçek kartta ölçülmedi ve büyük olasılıkla küçük. Öneri: yukarıdaki 1. ve 2. maddeyi yapmadan yayımlamamak. Sürüm numarası kodda 2.1.14; yayın zamanı `ana`'daki `surum-yayimla.yml` 2.1.14'e çekilmeli (AGENTS.md, "Sürüm numarası").

## Kayıtlar

| Commit | İçerik | CI |
|---|---|---|
| `4929db1`, `0f1679d` | İlk tur: B1, B2, B3 (RGBA8), C, D, E; testler; A yoklaması | [50071645508](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50071645508), [50074860661](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50074860661) (bütün işler ve 142 kurucu kontrolü yeşil) |
| `3b48e80`, `6729b3d` | İlk tur raporu | — |
| `46191c1` | P0: Changes hata yolu; `guard_changes214`, `guard214` (5 boyut), `guides214_warp`, `compose214`; debug layer ve GBV | [50107848809](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50107848809): GBV BGRA8 durum hatasını buldu; bir test karşılaştırması henüz yazılmamış tamponu okuyordu |
| `d5a595c` | B3 BGRA8, BGRA8 durum düzeltmesi, 2.1.14 adayı, yükseltme denetimi, P1 belgesi | [50110679604](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50110679604): BGRA8 + RENDER_TARGET test kurgusu; korumanın ilk karesi (1080p) |
| `0852c97` | `compose214`: BGRA8'de yalnız ürünün verdiği arka tampon durumu | [50112710170](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50112710170): hareket işi yeşil; korumanın ilk karesi (1440p) |
| `785e018` | `guard214`: HUD geçmişinin yeni yapıldığı karede iki ara değer dışarıda | [50113921625](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50113921625): bütün işler yeşil, tam paket ve 2.1.13'ten yükseltme dahil |

Yayın: yapılmadı. Etiket, release, `ana`, `kaynak/*` dalları ve yayın iş akışı değişmedi.
