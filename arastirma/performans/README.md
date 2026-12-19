# Performans: neler yapılabilir (18 Aralık 2026)

**19 Aralık güncellemesi.** [DX9 deneyleri ve hesaplama kuyruğu kararı](dx9-compute-216.md), [aktarım sayaçları](../../evidence/2.1.16/dx9.md) ve [Cronos tampon testi](../../evidence/2.1.16/cronos.md) aşağıdaki ilk tahminleri değerlendiriyor. Aşağıdaki tahminlerin toplamı oyunda elde edilebilecek kazancı vermez.

Bu belge kod okuması, 18 Aralık oyun günlükleri (World at War, Call of Duty 2, Cronos), proje notları ve AMD/Microsoft belgeleri üzerine kuruldu. Yeni bir ölçüm yapılmadı, fiziksel GPU yok. Aşağıdaki "beklenti"lerin hepsi tahmindir, FPS kazancı olarak okunmamalı.

## 1. Bugünkü tablo

**Kare tavanı.** 144 Hz'de XeFG 2× ile gerçek kare hızı en fazla 72 (13,89 ms). Call of Duty 2 bu tavanda duruyor (medyan 71,99). Bu yüzden orada kazanılan GPU süresi FPS olarak görünmez; görünebileceği yer boşta kalan GPU payı ve gecikmedir.

| Oyun | Gerçek kare | NR'nin GPU süresi (D3D12 sayacı) | NR dışındaki iş (kalan) |
|---|---:|---:|---:|
| World at War (DX9) | 70,55 kare/sn = 14,17 ms | 10,1 → 11,7 ms | ~2,5–4 ms |
| Call of Duty 2 (DX9) | 72 (tavan) | 9,95 ms (durağan) – 11,2 ms (hareketli) | ≤ 2,7–3,9 ms |
| Cronos (DX12, 3×) | çoğu 41–48 | 4,6–4,8 ms | oyunun kendisi sınırlıyor |

- World at War'un 72'ye çıkması için kare başına yalnız ~0,29 ms GPU süresi gerekiyor. Present yolunda karelerin ~%95'inde işlemci ~3,8 ms GPU'yu bekliyor: GPU sınırı.
- Model: CC_SILVER_AARDWOLD_OPTIMIZED, Optimized layers = Quality (int4 yok), FP8 (VK_EXT_shader_float8), ACO makine kodu, 2560×1440, 1 geçiş.
- Aynı oyunda (CoD2, 23:14) CC_SMALL_FP8 1440p'de 6,08 ms ölçüldü; Silver Quality ~9,95 ms. Model farkı ~3,9 ms (%39).
- mochi'nin Linux ölçümünde Silver Quality 1440p 8,44 ms. Oyunda ~9,95–10,1 ms: %18–20 fazla. Olası nedenler: GPU saatinin oyun içinde düşük kalması, oyunun DX9 işinin aynı grafik motorunda ağın arasına girmesi (hareketli sahnede süre 0,5–1,3 ms uzuyor), Windows/Linux sürücü farkı. Hangisi olduğu bilinmiyor.
- Ekim ölçümüne göre küçük model RX 9070 XT'nin FP8 yoğun tepesinin (389 TFLOPS) ~%47'sini kullanıyordu. Ağın kendisi verimli; kalan pay küçük ve pahalı.

## 2. Ölçülmemiş ama büyük olabilecek kalemler

**DX9 bellek aktarımı (World at War, Call of Duty 2 ve bütün düz D3D9 oyunları).** Günlük: `stage 1: 2560x1440 D3D9 format 21 through shared memory`. Düz D3D9 doku paylaşamadığı için her karede:

1. Oyun tarafı (`tools/dx9-x86/proxy.cpp` `Stage::Capture`): `StretchRect` → `GetRenderTargetData` (GPU kareyi bitirene kadar oyunun iş parçacığı bekler, sonra sistem belleğine okuma) → `LockRect` → 14,7 MB `memcpy` ortak bellek bölümüne.
2. Host tarafı (`host.cpp:284`): `UpdateSubresource` ile aynı 14,7 MB önce sürücünün ara belleğine kopyalanır, sonra GPU'ya yüklenir (D3D11 anlık bağlamı, büyük olasılıkla grafik motorunda).

72 kare/sn'de bu, her yönde ~1,06 GB/s, işlemcide iki tam kare kopyası demek. Hiçbir sayaç bu süreyi ölçmüyor (Perf212 yalnız NR'yi ölçüyor). DX11 (Black Ops II) ve D3D9Ex oyunları paylaşılan dokuyla GPU'da kalıyor; sorun yalnız düz D3D9'da.

**XeFG ve optik akış.** Kılavuzlar 2560×1440'ta FidelityFX Optical Flow ve sentetik derinlikten geliyor; XeFG'nin ara kare üretimi de GPU'da. Süreleri hiç ölçülmedi. World at War'daki ~2,5–4 ms'lik NR dışı işin içinde bunlar, oyunun kendi çizimi, aktarım kopyaları, koruma ve birleştirme var.

**GPU saati.** World at War'da NR süresi ilk dakikada 10,1 → 11,7 ms çıkıp orada kaldı. Isınmayla saat düşmesine uyuyor, ama saat günlüğe yazılmıyor.

## 3. Seçenekler

### Görüntüyü değiştirmeyenler (aynı girdide aynı çıktı)

| # | İş | Beklenti (tahmin) | Risk | Emek |
|---|---|---|---|---|
| 1 | **Ölçüm sürümü**: D3D12 zaman damgaları (yükleme, ağ, koruma, optik akış, XeFG), Vulkan ağ süresi, GPU saati ve gücü, DX9 tarafında yakalama süreleri (bekleme, kopya), host'ta yükleme süresi. Yalnız günlük. | Kazanç yok; hangi kalemin büyük olduğunu gösterir | Yok | Küçük |
| 2 | **DX9 sıfır kopya aktarım**: okuma hedefi doğrudan ortak bölüm üzerine kurulan sistem belleği dokusu (D3D9, Vista'dan beri kullanıcı belleğinden `D3DPOOL_SYSTEMMEM` doku); host'ta bölümü D3D12'de `OpenExistingHeapFromFileMapping` ile açıp kopya kuyruğunda GPU'ya yükleme. Varsayılan kapalı, olmazsa bugünkü yol. | Karede iki 14,7 MB işlemci kopyası kalkar (işlemciye göre ~1–3 ms'şer); yükleme grafik motorundan kopya motoruna geçer. Asıl etki gecikmede, ölçülmeli | Orta: kullanıcı belleği dokusu bazı sürücülerde reddedilebilir; dosya eşlemeli yığın "tanılama" amaçlı belgeli | Orta |
| 3 | **Ağ için ayrı compute kuyruğu**: bugün ağ Vulkan'da grafik+compute ailesinde (aile 0) çalışıyor; oyunun DX9 işi ve XeFG ile aynı grafik motorunu sırayla paylaşıyor. Yalnız compute ailesine taşımak, oyun ve XeFG işiyle aynı anda çalışmasına izin verir. Varsayılan kapalı. | Seri çalışan GPU zamanından 0,5–2 ms gizlenebilir; World at War 72'ye oturur, CoD2'de hareketli sahne beklemeleri azalır | Orta: kare zamanlaması, öncelik; sürücüye bağlı | Orta |
| 4 | **Cronos biçim değişimi**: iki tampon setini tutmak (DXGI 10 ve 26) | 10 dakikada ~61 adet 7–12 ms'lik takılma kalkar; bedeli ~150 MB VRAM | Düşük | Küçük–orta |
| 5 | **D3D12'de doğrudan ağ** (mochi 0.0.9'un D3D12 passthrough'u, MIT): Vulkan köprüsü ve el değiştirme yok | Ekim ölçümünde kuyruklar arası geçiş 0,16–0,34 ms, kopyalar 0,03 ms: ~0,2–0,4 ms | Orta–yüksek: AMD sürücü uzantısı | Yüksek |
| 6 | **Ağ çekirdekleri** (ACO kayıt aracıyla yeni makine kodu) | %3–8 (0,3–0,8 ms) | Her deneme senin kartında test ister; hata olursa yanlış görüntü (bayt karşılaştırmasıyla yakalanır) | Çok yüksek |

Önerilen sıra: 1 → (ölçüme göre) 2 ve 3 → 4. 5 ve 6 şimdilik önerilmiyor.

### Görüntüyü değiştirenler (yalnız senin kararınla; kalite kuralına aykırı)

| Ayar | Kazanç | Görüntü |
|---|---|---|
| Optimized layers: Quality → Ultra Performance | 1440p'de 8,44 → 7,55 ms (−0,89 ms, mochi'nin Linux ölçümü) | int4 katmanlar. mochi'ye göre dört seviyenin hepsi optimize edilmemiş 310.8 modelinden 39,4–41,0 dB uzakta, Quality dahil. Quality ile Ultra arasındaki fark burada ölçülmedi |
| CC_SMALL_FP8 (310.9.16 modeli) | CoD2'de 9,95 → 6,08 ms (−3,9 ms) | Başka model, farklı görünüm |
| NR çözünürlüğü, kenar sıkıştırma, kare yeniden kullanımı, ViT Turbo | Büyük | Ekim'de "görüntüyü bozabilir" diye atıldı |
| XeFG 3× | NR yükü −%33 | Gerçek kare 48'e iner, gecikme artar |

## 4. Beklentiler

- **FPS:** Call of Duty 2'de değişmez (72 tavanı). World at War'da en fazla ~70,5 → 72. Cronos'ta NR sınırlayan değil.
- **Asıl kazanç alanı gecikme ve pay:** DX9 aktarımındaki iki işlemci kopyası ve grafik motorundaki sıralı çalışma, görüntüye dokunmadan azaltılabilecek en büyük kalemler gibi görünüyor. Ama ikisi de ölçülmedi. Uçtan uca gecikme de hiç ölçülmedi; bu iş yapılacaksa ölçüm sürümüne pasif bir gecikme ölçümü de eklenmeli (oyunun fareyi okuduğu an ve o karenin gösterildiği an; 15 Aralık gecikme notundaki öneri).
- **Görüntüyü değiştirmeden ağın kendisinden** büyük kazanç beklenmemeli: verim zaten tepenin yarısına yakın, kalan pay %3–8 ve pahalı.
- Görüntüyü değiştiren ayarlar daha büyük kazanç verir, ama hepsi kalite kuralına takılır.

## Kaynaklar

- RX 9070 XT: FP8 matris 389 TFLOPS (yoğun), FP16 matris 195 TFLOPS, 640 GB/s, 304 W (AMD ürün sayfası).
- AMD GPUOpen, "Leveraging Asynchronous Queues for Concurrent Execution": direct kuyrukları tek donanım kuyruğunda sıralanır, yalnız compute işleri eşzamanlı çalışır.
- Microsoft: `IDirect3DDevice9::CreateTexture` (Vista'dan beri sistem belleği işaretçisinden doku), `ID3D12Device3::OpenExistingHeapFromFileMapping`.
- Kod: `tools/dx9-x86/proxy.cpp` (`Stage::Make`, `Stage::Capture`), `tools/dx9-x86/host.cpp:284`, `MochizukiNrRuntime.cpp` (kuyruk ailesi seçimi ~979, öncelikler ~1237), `PresentExperimental.h` (NR zamanlayıcısı 1074–1325), `third_party/mochizuki/UPSTREAM.md`.
- Günlükler: 18 Aralık 2026 World at War, Cronos, Call of Duty 2 (`evidence/2.1.15/oyun-analizi/README.md`, `ana`).
