# Lemmylevni 2.1.14 · Kayıpsız performans çalışması

**17 Aralık 2026 · Claude · temel `kaynak/2.1.13` = `b78b5356` · dal `work/lemmylevni-mochizuki-only`**

Bu çalışma 2.1.13'ün aynı kareyi, aynı Mochizuki modeliyle ve aynı ayarlarla daha az işle üretmesini hedefledi. Değişen her yol için görüntü eşitliği bit düzeyinde sınandı. **Fiziksel ekran kartı kullanılmadı.** Testler Linux işlemcisinde, Windows'un yazılımsal grafik işlemcisi WARP'ta ve GitHub'ın Windows makinelerinde çalıştı. Bu yüzden aşağıdaki FPS veya milisaniye kazancı yazmıyorum. Kaldırılan iş, kendi birimiyle (komut, bayt, işlemci süresi, WARP süresi) veriliyor.

Gecikme, XeLL, Anti-Lag, VSync, FPS sınırı, kare çarpanı, kuyruk, `Pipelined`, model, ağırlıklar, foveation, Frame Reuse, FG ayarları ve kullanıcı ayarları değişmedi. Kilitli kare üretimi dosyalarına (142 dosya, `fg-korunan.txt`) dokunulmadı; `smooth_lock.py` aynı özetlerle geçti.

## Sonuç

| Aday | Ne değişti | Nerede işe yarar | Görüntü | Karar |
|---|---|---|---|---|
| **A** DX9 köprüsünde kare kopyası | Yok (yalnız yoklama) | — | — | **Uygulanamaz.** Kilitli dosya, ayrıca düz D3D9 aygıtı belleği saran dokuyu reddediyor |
| **B1** Hareket tamponu temizliği | Geçerli optik akışta temizlik yok | NR'siz Present yolu, FidelityFX (varsayılan) | Bit bit aynı | **Uygulandı** |
| **B2** Sentetik derinlik temizliği | Doku başına bir kez | Gerçek derinliği olmayan Present yolu | Bit bit aynı | **Uygulandı** |
| **B3** Optik akış girişi kopyası | RGBA8 karede kopya yok | RGBA8 Present yolu | Bit bit aynı | **Uygulandı** |
| **C** Görüntü korumasının blok geçişi | Ton/renk kapalıyken OKLab hesabı yok | HUD koruması veya zamansal titreşim açık, ton ve renk kapalı | Bit bit aynı (676 kare) | **Uygulandı** |
| **D** Son birleştirme | Gölgelendirici + kopya yerine tek kopya | RGBA8 ve RGB10A2 Present yolu, ek koruma kapalı | Bit bit aynı | **Uygulandı** |
| **E** Kapalı kişi koruması | Her karede yol kurulmuyor | Kişi koruması kapalı (varsayılan) | Etkisiz | **Uygulandı** |
| **F** Mochizuki çalışma zamanı | Yok | — | — | **İncelendi, değişmedi.** Kalan işler sürücüye bağlı, gerçek kart ölçümü gerekiyor |

**World at War için:** köprü görüntüyü BGRA8 olarak verdiği için B3 ve D WaW'a uygulanmaz. WaW'da B1 ve B2 (varsayılan FidelityFX ve yapay derinlik), HUD koruması veya zamansal titreşim azaltma ton/renk kapalıyken açıksa C de çalışır. **Black Ops 2** (32 bit DX11) köprüsü oyunun biçimini korur: arka tampon RGBA8 ise B3 ve D de uygulanır. BO2'nin biçimi günlükte görünür; bu çalışmada doğrulanmadı.

## Aday tablosu

1440p bir kare 2560 × 1440 × 4 bayt = 14,06 MiB. Bayt sayıları kuramsaldır: sürücünün hızlı temizleme ve sıkıştırması gerçek maliyeti bunun altına indirebilir.

| Aday | Değişen dosya ve fonksiyon | 2.1.13 | Aday | Fark ve birim | Görüntü eşitliği | Kanıt türü | Karar ve gerekçe |
|---|---|---|---|---|---|---|---|
| A.1–A.3 | Yok (`tests/dx9_sysmem214.cpp` yoklaması) | Düz D3D9: GetRenderTargetData + LockRect + 14,06 MiB memcpy | Düz D3D9: `CreateTexture(D3DPOOL_SYSTEMMEM, kullanıcı belleği)` **D3DERR_INVALIDCALL** (0x8876086C) | — | — | Windows CI, Microsoft Basic Render Driver | **Elendi.** Dosyalar kilitli; üstelik WaW'ın aygıt türü bu yolu reddediyor. D3D9Ex kabul ediyor (kopya 1,474 → 0,597 ms) ama köprü Ex aygıtta zaten GPU dokusu paylaşıyor |
| A.6 | Yok | `UpdateSubresource` sonrası bekleme | — | — | — | Kod | Kilitli `host.cpp`; dokunulmadı |
| B1 | `PresentExperimental.h`: `Frame`, `RecordMotion`, `ClearGuide` | Her karede hareket temizliği (R16G16F) | Yalnız F5'ten önce ve densify çalışmayan karede | Kararlı karede −1 temizlik, −14,06 MiB yazma (1440p) | Densify temizlenmiş ve çöp dolu tamponda bit bit aynı (7 boyut × 8 durum) | WARP D3D12, işlemci benzetimi | Uygulandı |
| B2 | `PresentExperimental.h`: `Frame`, `depthHalf` | Her karede 0,5 temizliği (R32F) | Doku başına bir kez; bayrak liste kuyruğa verilince konur | Kararlı karede −1 temizlik, −14,06 MiB yazma | Kılavuz içeriği her karede 2.1.13 ile aynı (165 kare, 3 biçim) | İşlemci benzetimi (başlıktaki gerçek kod) | Uygulandı. Derinliğe yalnız `Frame` yazıyor; FG, çalışma zamanı, F5 ve foveation okuyor, XeFG'nin çevirme ve ters çevirme geçişleri kendi kopyasına yazıyor |
| B3 | `PresentExperimental.h`: `RecordFlow`, `FlowReady`, `FlowReadsInput` | RGBA8 karede `PresentCompose` ile `flowInput` kopyası | FidelityFX `input`'u okur | RGBA8'de −1 dağıtım, −28,13 MiB okuma+yazma; `flowInput` yapılmıyor (−14,06 MiB VRAM) | Gölgelendirici her 8 bit kodu birebir saklıyor; FidelityFX iki dokudan da aynı RGBA8 SRV'yi yapıyor (`RegisterResourceDX12`) | WARP D3D12 + FidelityFX kaynak incelemesi + işlemci benzetimi | Uygulandı. BGRA8 ve RGB10A2 eski yoldan |
| C | `GoruntuKoruma.h`: `Changes` (yeni), `Record`, `Compile`; `tools/gen_nr_guard.ps1` | Ton/renk kapalıyken de `Blocks` her pikselde iki sRGB→doğrusal ve iki OKLab dönüşümü | `Changes` yalnız değişen piksel payını, aynı indirgeme ve bölmeyle | 4K'da en çok 16.588.800 piksel dönüşümü. WARP yazılım süresi 720p: 79,09 → 65,96 ms; 121,77 → 92,88 ms; 91,41 → 68,24 ms (GPU süresi değil) | 676 çıktı karesi 2.1.13 ile SHA-256 düzeyinde aynı; maskeler ve zamansal geçmiş karelere yansıdığı için onlar da | WARP D3D12, 3 boyut, 21 yapılandırma (16 HUD/zamansal, 5 ton/renk) | Uygulandı. Ton/renk yolu değişmedi (aynı karşılaştırmada) |
| D | `PresentExperimental.h`: `Compose`, `ComposeCopies`, `Frame` | `PresentCompose` (`result → output`) + `CopyResource(back, output)` | `CopyTextureRegion(back, result)` | −1 dağıtım, −28,13 MiB okuma+yazma (1440p); 4K'da −63,28 MiB | Gölgelendirici, kopya ve kaynak kodları RGBA8 ve RGB10A2'nin her kodunda aynı (büyük yanıt dokusu dahil) | WARP D3D12 + çalışma zamanı kaynağı | Uygulandı. Yalnız yanıt çalışma zamanının kendisininse (`RecordOutputs` onu NON_PIXEL_SHADER_RESOURCE'ta bırakıyor); BGRA8 çizimi, kararlılaştırıcı, koruma ve foveation çıktısı eski yoldan |
| E | `PersonInference.h`: `Provider::Off`; `AmdBridge.cpp` | Kapalıyken her karede yol kopyası, `absolute()`, iki kilit | `Off()` doğruysa `Prepare` çağrılmıyor | Windows işlemcisi: 485 ns → 21 ns / kare | Etkisiz (kişi koruması kapalı) | Windows CI ölçümü | Uygulandı. Başarısız veya çalışan bir işçi varken eski yol aynen çalışıyor |
| F.1 | Yok | `NR_STEP_TIMES` ortam değişkeni ürün DLL'inde var; yalnız ilk geçişin ağ dağıtımlarını ölçüyor | — | — | — | Kod | Kopyaları ve diğer geçişleri kapsamıyor |
| F.2–F.3 | Yok | NR'nin çevresinde D3D12 doku ↔ paylaşılan arabellek ↔ Vulkan görüntü kopyaları (karede dört tam kopya ve hareket) | — | — | — | Kod | Değiştirilmedi: arabellek yerine görüntü paylaşmak sürücü ve eşitleme davranışına bağlı, gerçek kart profili olmadan risklidir |
| F.4 | Yok | — | — | — | — | — | ACO'nun gerçekten çalıştığı ancak oyun günlüğünden görülebilir |

1440p'de RGBA8 bir Present karesinde kaldırılan bellek trafiği kuramsal olarak 84,4 MiB'tır (B1 + B2 + B3 + D). Yaklaşık 640 GB/s bant genişliğinde bu tavan değeri 0,14 ms eder. World at War'da (BGRA8) B1 ve B2 toplam 28,1 MiB yazmadır, yani kuramsal tavan 0,05 ms. 69 FPS'lik bir karenin %0,3'ü kadardır. Gerçek etki ölçülmedi; farkın ölçüm gürültüsü içinde kalması mümkündür.

## Testler

| Test | Ne sınıyor | Sonuç |
|---|---|---|
| `tests/lemmylevni2/guides214.py` (Linux) | `Frame`'in kılavuz bloğu, `RecordMotion`, `RecordFlow` ve `ClearGuide` başlıktan çıkarılıp durum denetleyen sahte listeyle 165 karede çalışır: ısınma, kararlı, gerçek derinlik, gönderilmeden önce hata, F5, F5'in ortada çökmesi, FidelityFX hatası, yeniden boyutlandırma; RGBA8, BGRA8, RGB10A2 | FG'nin aldığı hareket ve derinlik her karede 2.1.13 ile aynı. Temizlik 321 → 93, kararlı 60 karede 120 → 0. 2.1.13 başlığında kırmızı. Kasıtlı üç hata (bayrağı erken koymak, geç temizliği atlamak, yığını bağlamamak) yakalandı |
| `tests/present214_warp.cpp` (WARP D3D12) | Densify, temizlenmiş ve çöp (NaN, sonsuz dahil) dolu tamponda; `PresentCompose` ile kopya | 56/56 densify durumu bit bit aynı; 6 birleştirme durumu (RGBA8, RGB10A2, büyük yanıt, 1440p, 4K) aynı |
| `tests/lemmylevni2/guard214.py` (WARP D3D12) | 2.1.13 ve 2.1.14 korumaları aynı hareketli dizilerde: HUD, zamansal, hale, titreşim, sahne seçenekleri, sıfırlama, geçersizleştirme, boşta kareler, küçülen alan; ton/renk yolu | 676 karenin hepsi aynı |
| `tests/person_off214.cpp` (Windows) | `Off()` durumları ve kapalı karede işlemci süresi | 15 kontrol geçti; 485 → 21 ns |
| `tests/dx9_sysmem214.cpp` (Windows, x86) | A yoklaması | Düz D3D9 reddetti; D3D9Ex kabul etti |
| `halo210.py` | Gömülü altı koruma programı D3DCompile ile aynı | Geçti |
| Uyarlanan testler | `nr_descriptors`, `nr_fence`, `foveation210`, `present_skip`, `f5_engine_select` | Hepsi geçti. Kontroller kesin kaldı: beklenen iz 2.1.13 izinden tam olarak çıkarılan temizliklerle hesaplanıyor, hareket temizliği hâlâ kendi görünümlerini kullanıyor, `ResetSize` bayrağı düşürüyor |
| Mevcut testler | `run.py` 32/32, OpenNR 0.7.1 tabanında 0/32 (beklenen kırmızı), 2.1.10–2.1.13 grupları, kilit, F5 | Geçti |
| Tam paket ve kurucu | 2.1.12 model paketiyle kurulan tam paket; x86 ve x64 temiz kurulum, güncelleme, ayarları koruma, onarım, kaldırma | 142/142 kontrol geçti. 2.1.12'ye göre 2468 dosyanın 2455'i aynı; modeller ve kare üretimi DLL'leri birebir aynı; değişen 13 dosya yeniden derlenen programlar ve sürüm metinleri |

## Çalıştırılamayan testler

- Fiziksel RX 9070 XT, gerçek oyun, FPS, kare süresi, giriş gecikmesi: bu oturumda kart yok.
- Bağlamın tamamı (`Context::Frame`) WARP'ta uçtan uca çalıştırılmadı: OptiScaler'ın yapılandırması, FidelityFX ve Mochizuki çalışma zamanı gerekiyor. Değişen kod parçaları başlıktan çıkarılıp sınandı, gölgelendirici eşitlikleri WARP'ta ayrıca ölçüldü.
- D3D12 hata ayıklama katmanı ve GPU doğrulaması bu yeni testlerde açık değil; durum geçişleri sahte listenin denetimiyle sınandı.
- A yoklaması Microsoft Basic Render Driver'da çalıştı. Reddin çalışma zamanından geldiği düşünülüyor, AMD sürücüsünde denenmedi.
- `clang-format Check` her çalışmada olduğu gibi kırmızı (üst kaynak kodu, AGENTS.md'de bilinen durum).

## Kalan riskler

1. **D, çalışma zamanının sözleşmesine dayanıyor.** Yanıt dokusunu NON_PIXEL_SHADER_RESOURCE'ta bırakan `RecordOutputs`, ileride değişirse kopya yanlış durumdan geçiş ister. Koşul `result == runtimeAnswer` olduğu sürece başka doku bu yola girmez.
2. **B2'nin bayrağı.** Derinliğe yalnız `Frame`'in yazdığı bugünkü koda göre doğru. İleride derinliğe yazan bir geçiş eklenirse bayrak da düşürülmeli. Kod yorumu bunu söylüyor.
3. **B3, FidelityFX'in SRV'si.** Kaynakta doğrulandı; FidelityFX SDK güncellenirse yeniden bakılmalı.
4. **Kazanç küçük olabilir.** Kaldırılan işlerin bir kısmı (temizlikler) AMD donanımında zaten çok ucuz olabilir. Gerçek kartta ölçülmedikçe performans iddiası yok.

## Gerçek kartta yapılması gerekenler

1. World at War, 1440p, XeFG 2×: 2.1.13 ve 2.1.14 aynı sahnede, sırayla, en az beşer 120 sn. `LemmyFrame213` satırlarından kaynak FPS, 50 ms üstü aralıklar, p99.
2. Black Ops 2: günlükte arka tampon biçimi (RGBA8 ise B3 ve D çalışır) ve aynı ölçüm.
3. HUD koruması açık, ton/renk kapalı bir WaW oturumu (C).
4. Görüntü: aynı sahnenin 2.1.13 ve 2.1.14 ekran görüntüleri.
5. İsteğe bağlı: `NR_STEP_TIMES=20` ile ağ dağıtımlarının süreleri (F).

## Yayın görüşü

Kod yayına teknik olarak hazır: değişen her yolun görüntüsü bit düzeyinde aynı, bütün CI ve kurucu testleri geçti. Ama kazancı gerçek kartta ölçülmedi ve büyük olasılıkla küçük. Öneri: önce yukarıdaki 1. ve 2. maddeyle WaW ve BO2'de denemek, sonra yayımlamak. Sürüm numarası kodda hâlâ 2.1.13; yayından önce 2.1.14'e çekilmeli (AGENTS.md, "Sürüm numarası").

## Kayıtlar

- Commit'ler: `4929db1` (değişiklikler ve testler), `0f1679d` (test düzeltmesi, A yoklaması), bu rapor
- CI: [50071645508](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50071645508) (ilk çalışma: derleme, WARP ve Linux testleri geçti; `guard214.py`'nin kendi kurgusundaki geçersiz bir durum, iki sürümde de reddedildiği için kırmızıydı), [50074860661](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50074860661) (`0f1679d`: bütün işler, tam paket ve 142 kurucu kontrolü yeşil)
- Yayın: yapılmadı. Etiket, `ana` ve yayın iş akışı değişmedi.
