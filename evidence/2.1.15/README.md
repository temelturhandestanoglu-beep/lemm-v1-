# Lemmylevni 2.1.15 · Yayın doğrulaması

18 Aralık 2026 tarihinde yayımlandı. [Tam kurulum](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.15/Lemmylevni-2.1.15-Tam-Kurulum.zip) · [Sürüm notları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.15) · [Kaynak kodu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.1.15)

[Derleme ve testler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50177932552) · [Yayın doğrulaması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50250907124) · [Test sayaçları](sayaclar.json)

İş akışı yüklenen ZIP’i taslaktan indirip derlenen paketle bayt bayt karşılaştırdı. Etiket ve kaynak dalı `263491d175b034449427062ef6c476620940c03a` kaydında doğrulandı.

- ZIP boyutu 416.270.347 bayt, SHA-256 `f73898225bda82cf7eb5010c50ce3e86e6a1cd50f7578ab25fbc986d9c6409db`
- 2.468 kurulu dosyanın 13’ü değişti. Yeni dosya eklenmedi, dosya çıkarılmadı.
- Her iki model dahil `dlssnr-amd/` altındaki 2.088 dosya 2.1.14 ile aynı kaldı.
- Ayrı çalışan [clang-format denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50177932585) başarısız oldu.

## Yayın öncesi karar raporu

**18 Aralık 2026 · Claude · temel `lemmylevni-2.1.14` = `kaynak/2.1.14` = `5c1e4b99` · dal `work/lemmylevni-mochizuki-only` · aday 2.1.15, yayımlanmadı**

**Karar:** 2.1.15 adayı ölçümü güvenilir hâle getiren P0 düzeltmelerini ve koruma açıkken işlemci işini azaltan P1-C'yi içeriyor. Görüntü değişmedi; değişen her yol 2.1.14 ile bit düzeyinde karşılaştırıldı. **Fiziksel ekran kartı kullanılmadı; FPS, kare süresi veya gecikme kazancı ölçülmedi ve yazılmıyor.** Varsayılan ayarlarda (korumalar kapalı) ürün yolunda hız kazancı beklenmiyor: P1-C ve P1-A yalnız koruma ya da zamansal filtre açıkken çalışır. Bu yüzden öneri: yayını gerçek kartta, bu adayla gelen ölçüm araçlarıyla yapılacak A/B'ye bağlamak; belirgin kazanç çıkmazsa 2.1.14'ü korumak.

Kaynaktan çıkan hipotezler, yazılım testleri ve fiziksel kart sonuçları aşağıda ayrı yazıldı. Fiziksel kart sonucu yoktur.

## Teslim tablosu

| Aday | 2.1.14 | Aday sonucu | Fark ve birim | Görüntü ve geçmiş | Kanıt ve CI | Karar |
|---|---|---|---|---|---|---|
| P0 · Zaman sorguları | Hazır olmayan, geçersiz veya hiç çalışmamış okuma önceki `gpu_ms`'i bırakıyor, RunNetwork her pozitif değeri yeniden sayıyor; D3D12'de etiket eşleşmesi tamamlanmayı kanıtlamıyor | Vulkan çifti bir kez kabul, geç/geçersiz/çalışmamış/eşleşmeyen ayrı sayılıyor; D3D12 örneği günlüğe yalnız fence'i tamamlanmış listeden | Test dizisinde pencere 8 → 3 örnek ([4, 4, 7]); GPU iki kare gerideyken günlükte yanlış kareye ait değer 195 → 0 | Değişmedi (yalnız ölçüm ve günlük). Süreklilik kararının girdisi 2.1.14 ile aynı | `timing215.py` (2.1.14 kırmızı), `gputime215.py`; CI 50174280825 | **Ürüne alındı** |
| P1-A · Zamansal tarama | Zamansal filtrede her piksel 25 konumu yeniden sınıyor | Dokunduğu blokların hepsinde `blockFrame.w == 0` ise tarama atlanıyor (yalnız test başlığında) | Pikselin %28,0'ı (sahneye göre %21–72) hâlâ tam 5×5'e dönüyor; derlenmiş Apply +37 komut, +4 yükleme, +5 dallanma; WARP yazılım süresi durağan 507 → 247 ms (GPU süresi değil) | 7.536 karede her tampon bit bit aynı (Changes, Blocks, sahne SDR, RGB10A2) | `guard215.py` (WARP, debug layer); CI 50174280825 | **Deneyde kaldı** (gerçek GPU doğrulaması yok) |
| P1-B · Çıkış dokusu | RGBA8/RGB10A2'de `Context::output` ilk boyutta ayrılıyor; doğrudan kopyada kullanılmıyor | Uygulanmadı | 1440p 14,06 MiB, 4K 31,69 MiB ayrılış (tek seferlik bellek, kare başına iş değil) | — | Kod incelemesi, WARP ayrılış ölçümü | **Elendi**: geç ayırmanın güvenli geri dönüşü yok |
| P1-C · D3D12 görünümleri | Etkin karede 8 SRV + 8 UAV | Sabit 8 görünüm set ve nesil başına bir kez | Soğuk başlangıçtan 1.000 karede 16.000 → 8.064 yazım; WARP + debug layer'da Record işlemci süresi 1.467,8 → 1.419,8 µs/kare | 1.220 karede her tampon bit bit aynı; boşta 8/9 kare, A→B→A, aç/kapa, Changes yok, ton/renk, cihaz yenileme | `guard215.py`; CI 50174280825 | **Ürüne alındı** |
| P2 · Hareket aktarımı | Hareket karede 4F kopyalanıyor (D3D12 2F + Vulkan 2F), toplam 12F | Karar ve yaşam döngüsü kodu, sahte sürücü testi, sürücü yoklaması (yalnız test) | Olası mantıksal düşüş 2F veya 4F (1440p'de 28,1 veya 56,3 MiB); ölçülmedi | Ürüne girmedi | `motion_share215.py`, `motion_share215_probe.cpp`; CI yoklaması "Vulkan yükleyicisi yok" | **Ölçülemedi** (fiziksel kart gerekiyor) |

## Başlangıç durumu

- `git fetch` sonrası: `work/lemmylevni-mochizuki-only` ve `kaynak/2.1.14` ucu `5c1e4b99`; `lemmylevni-2.1.14` etiketi aynı commit'e çözümleniyor; `ana` ucu `41dcb2d5`. Dalda bilinmeyen commit yoktu, açık iş yoktu.
- Yayın: `lemmylevni-2.1.14` en son sürüm; tek dosya `Lemmylevni-2.1.14-Tam-Kurulum.zip`, 416.272.166 bayt, GitHub özeti `sha256:431bddc6…` iş emriyle aynı.
- Bu çalışmada `ana`, `kaynak/*`, etiketler, yayınlar ve `surum-yayimla.yml` değişmedi. Yalnız geliştirme dalına normal commit ve push yapıldı.

## P0 · Ölçüm

### Vulkan zaman sorguları

**Kaynak bulgusu (kesin hata, ölçümde).** `nr_runtime.cpp` `read_timing()` dört yuvalı halkanın en eski yuvasını, bir sonraki kayıt onu ezmeden hemen önce okur. `VK_NOT_READY` veya geçersiz çiftte `gpu_ms` önceki değerde kalır. `MochizukiNrRuntime.cpp` RunNetwork her işte pozitif `last_gpu_ms()`'i 120 örneklik pencereye ekler, böylece bir örnek birden çok sayılır. Ayrıca kaydı hiç gönderilmemiş bir yuva eski çiftini "hazır" olarak korur ve yeni sanılabilir. Bu pencere yalnız menü, durum ve günlükte gösteriliyor; hiçbir karar onu kullanmıyor.

**Düzeltme.** Her yuvanın son okunan çifti tutuluyor. `VK_NOT_READY` "geç" (yuva ezilecek, örnek kayıp), başarısız okuma veya bitişin başlangıçtan sonra olmaması "geçersiz", yuvanın hâlâ eski çifti taşıması "çalışmamış" (gönderilmemiş ya da başlamamış), sayılmış bir örnekten eski çift "eşleşmeyen" sayılıyor. Yeni ve geçerli çift süreç içinde tekil bir kimlik alıyor (`timing_sample_id()`); karşılaştırma `timestampValidBits`'e göre modüler. RunNetwork örneği yalnız kimlik değişince ekliyor, pencere yeni ağla sıfırlanıyor. Günlükte iş, `record_all`, zamanlanan, kabul edilen, geç, geçersiz, çalışmamış ve eşleşmeyen sayılar ayrı yazılıyor. Süre `record_all`'ın tamamı (ağ ve çevresindeki iş); ağın kendi ortalaması ayrı; D3D12 kopyaları zamanlanmıyor. Yeni GPU/CPU beklemesi yok, DLL dışa aktarımları değişmedi.

**Test.** `tests/lemmylevni2/timing215.py` üretim kodunu kesip sahte `vkGetQueryPoolResults` ile çalıştırıyor. Ana dizi: geçerli 4 ms, iki kez `VK_NOT_READY`, başka damgalı yeni 4 ms, geçersiz çift, geçerli 7 ms, ilk çift başka yuvada, dördüncü çift kendi yuvasında (kaydı çalışmamış).

| | Pencere | Medyan / p95 | Sayaçlar |
|---|---|---|---|
| 2.1.14 (`--ref 5c1e4b99 --expect-red`) | [4, 4, 4, 4, 4, 7, 4, 4] | 4 / 7 ms | — |
| 2.1.15 | [4, 4, 7] | 4 / 7 ms | 12 kayıt, 12 zamanlanan, 3 kabul, 2 geç, 1 geçersiz, 1 çalışmamış, 1 eşleşmeyen |

2.1.14'te bu örnekte medyan ve p95 tesadüfen aynı çıkıyor ama örnek sayısı 8; gerçek oyunda eski değerlerin tekrar sayılma sıklığı bilinmiyor. Ek durumlar: halka 250 kez sarıldı (1.000 kabul, pencere son 120), 36 bit sayaç sarımı, zaman damgası olmayan kuyruk, bölünmüş kayıt, başarısız okuma, üç geçişin ağ süresi, yeni çalışma zamanının ilk örneği; istatistiği iki kez sormak durumu değiştirmiyor.

### D3D12 ve günlükler

**Kaynak bulgusu.** Present yolu `GpuTime_Dx12`'yi End'den hemen sonra iki kare gerideki yuvadan okur. Etiket (`ReadTicket`) yalnız yuvanın kime ait olduğunu söyler; GPU o listeyi henüz çalıştırmadıysa okuma geri okuma tamponundaki önceki turun damgasını verir. Değer `Perf212`, `LemmyFrame213` ve `AmdBridge::ReportNeuralMs`'e gider; sonuncusu süreklilik kararında kullanılabiliyor.

**Düzeltme.** Present yolu gönderimden sonra işaretlediği fence değerini `Covered` ile bildiriyor. `ReadGpuTime` yuvayı okurken fence'i beklemeden soruyor: Done, Pending (liste çalışmamış), Missing (fence bildirilmemiş, yani liste gönderilmemiş), Unknown (fence vermeyen eski çağıranlar). Günlük örnekleri yalnız Done/Unknown iken alınıyor. `ReportNeuralMs` 2.1.14'teki gibi her 0,1 ms üstü değeri alıyor: yeni ölçüm karar girdisine karışmadı.

**Test.** `tests/lemmylevni2/gputime215.py` 2.1.14 ve 2.1.15 `GpuTime_Dx12`'sini sahte D3D12 nesneleriyle aynı olaylarda çalıştırıyor.

| Program | ReadGpuTime değerleri | Günlüğe giren yanlış kare: 2.1.14 → 2.1.15 | Ayrılanlar |
|---|---|---|---|
| GPU yetişiyor / bir kare geride | 2.1.14 ile aynı (198) | 0 → 0 | — |
| GPU iki veya üç kare geride | 2.1.14 ile aynı (195) | 195 → 0 | 195 Pending |
| 3 liste gönderilmemiş | 2.1.14 ile aynı (198) | 3 → 0 | 3 Missing |
| Fence vermeyen çağıran | 2.1.14 ile aynı | 195 → 195 (değişmedi) | 195 Unknown |

**Yan bulgu (risk).** Üç yuvalı halka iki kare geriden okunduğu için GPU iki kare veya daha geride çalışırken her okuma eski turun değeridir. 2.1.15 bunları günlükten çıkarır; o durumda günlükte GPU örneği kalmaz. Süreklilik kararı 2.1.14'teki gibi gecikmeli (eski bir karenin gerçek) süresini almaya devam eder. Halkayı büyütmek karar girdisinin zamanlamasını değiştireceği için yapılmadı.

### LemmyFrame213 ve NR_STEP_TIMES

- `LemmyFrame213` satırları yaklaşık 30 saniyelik pencerelerin özetidir. Seriler (`XeFG-input`, `NR-present-call`, `NR-SR-call`, `NR-dispatch-call`) karıştırılmamalı. `p99_upper_us` ve `p999_upper_us` 250 µs basamaklı üst sınırlardır; pencerelerin yüzdelikleri ortalanmaz. `gpu_slot_us` en uzun aralığa ait tek örnektir. `n/30` kesin FPS değildir; ham aralık gerekir (`tools/ab215.py`).
- `NR_STEP_TIMES=20` yalnız ayrı bir tanı koşusunda, süreç başlamadan ortam değişkeni olarak verilmeli; ilk iç geçişin GPU sürelerini verir, bölünmüş kayıtta zamanlama kapalıdır. ACO/gfx1201 yolunun seçildiği oyun günlüğünden doğrulanmalı. Bu iki iş gerçek kart gerektiriyor.

## P1 · Üç aday

### A. Zamansal filtrede 5×5 tarama (deneyde kaldı)

Önerilen algoritma birebir uygulandı, ama **yalnız test başlığında**: `tests/lemmylevni2/guard215.py` ürün başlığına metin olarak uygulayıp `Guard215A` üretiyor; ürün shader'ı ve gömülü DXBC değişmedi. Merkez değişmişse kendi bloğunun payı sıfır olmadığı için tam tarama çalışır ve `still=false` çıkar. Pencere sınırları görüntüye sıkıştırılıyor, en çok dört blok okunuyor, biri bile sıfırdan farklıysa 2.1.14'ün özgün döngüsü aynen çalışıyor; `share` kullanılmıyor.

Sonuçlar (WARP, debug layer): 7.536 karede çıktı, HUD maskesi, önceki kare, zamansal geçmiş, değişim payı ve blok dokuları 2.1.15 ile bit bit aynı. Sahneler: 40×36'nın her pikseli tek başına değişti (Changes ve Blocks), 23×19 sahne SDR, 21×17 RGB10A2 (0,5/255 eşiği çevresinde 1–3 kodluk adım), 97×61 seyrek rastgele değişim, duman ve hızlı ters dönüş; her biri sıfırlamayla başladı.

| Ölçü | 2.1.15 | P1-A |
|---|---|---|
| Tam 5×5'e dönen piksel | %100 | %28,0 (tek piksel %21,0; sahne SDR %55,6; RGB10A2 %34,3; karışık %72,4) |
| Apply: komut / yükleme / dallanma | 1.958 / 153 / 38 | 1.995 / 157 / 43 |
| Scene: komut / yükleme / dallanma | 3.425 / 278 / 135 | 3.463 / 282 / 140 |
| WARP yazılım süresi, 1080p, ms/kare (GPU değil) | durağan 507,5; kaydırma 448,1; 600 parçacık 506,6 | 247,4; 402,1; 322,4 |

Derlenmiş kodda dört koşullu blok yüklemesi ve dallar ekleniyor; tamamen hareketli sahnede bu ek iş kazançsız kalır. WARP yazılımsal olduğu için süreler GPU'daki etkiyi göstermez. Gerçek kart doğrulaması olmadan ürüne alınmadı.

### B. Doğrudan kopyada çıkış dokusu (elendi)

`Context::output` yalnız Compose'un gölgelendirici yolunda yazılıyor. BGRA8 (World at War) onu zaten ayırmıyor; kazanç yalnız RGBA8/RGB10A2'de tek seferlik bellek: 1440p'de 14,06 MiB, 4K'da 31,69 MiB (WARP'ın bildirdiği ayrılış, 64 KiB hizalama). Geç ayırma, koruma/kararlılaştırıcı/foveation açıldığı ilk karede, komut listesi kaydedilirken yapılmak zorunda. Orada ayırma başarısız olursa Present yolunun hata yakalayıcısı `stopped = true` yapıp NR'yi oturum boyunca kapatıyor; dokusuz güvenli bir gölgelendirici yolu yok. İş emrindeki "güvenli geri dönüş sorunu çıkarsa adayı ele" koşulu sağlandı. İlk ayırmanın süresi WARP'ta 0,1–6,8 ms çıktı ama sürücüyü temsil etmiyor.

### C. Görüntü korumasının sabit görünümleri (ürüne alındı)

`GoruntuKoruma::Record` sabit görünümleri (t3 t4 t6 u0 u1 u2 u3 u6) set başına ve nesil başına bir kez yazıyor; adres atlanan yuvalarda da ilerliyor. Yeni heap, `Size`, `ReleaseTextures` ve `RecordSurface` nesli artırıyor. İşaretçi karşılaştırması ve ek COM referansı yok. Sekizli dönüş, bariyerler ve `RecordSurface` yolu aynı.

`tests/guard215_warp.cpp` cihazın SRV/UAV yuvalarını (vtable 18, 19) sayıyor ve her karede 2.1.14'ün sabit commit'teki korumasıyla her tamponu karşılaştırıyor:

| Senaryo | 2.1.14 yazım | 2.1.15 yazım |
|---|---|---|
| Soğuk başlangıçtan 1.000 kare | 16.000 | 8.064 (8 sette 128, sonraki 992 karede 7.936) |
| 20 kare, 8 boşta, 20 kare | 640 | 384 |
| 20 kare, 9 boşta (dokular bırakılır), 20 kare | 640 | 448 |
| 96×64 → 80×48 → 96×64 | 480 | 432 |
| HUD ve geçmiş aç/kapa | 480 | 304 |
| Changes yok, Blocks | 320 | 224 |
| Ton/renk + HUD + zamansal + dither | 320 | 224 |
| Cihaz yenileme (yeni nesneler) | 640 | 448 |

Record'un işlemci süresi WARP + debug layer'da 3 × 1.000 karede 1.467,8 → 1.419,8 µs/kare. Bu sürücü süresi değildir; gerçek sürücüde görünüm yazımı çok daha ucuzdur, fark gürültüde kalabilir.

## P2 · D3D12–Vulkan aktarımı

Kopyalar kaynaktan yeniden doğrulandı (F tek görüntünün bayt boyutu; renk RGBA8 ve hareket R16G16_FLOAT piksel başına 4 bayt, tam çözünürlük, ürünün RenoDX yolu, derinlik yok):

| # | Yer | Kopya | Koşul | Trafik |
|---|---|---|---|---|
| 1 | `RecordInputs` (`CopyToBuffer`) | Renk dokusu → paylaşılan arabellek | Her iş | 2F |
| 2 | `RecordInputs` | Hareket dokusu → arabellek | `j.motion` | 2F |
| 3 | `RunNetwork` `upload` | Arabellek → `colourImage` | Süreklilik yolu değilse | 2F |
| 4 | `RunNetwork` `upload` | Arabellek → `motionImage` | `motionPath == Uploaded` (kare boyutunda) | 2F |
| 5 | `RunNetwork` | `colourImage` → çıkış arabelleği (model kapalıysa arabellek → arabellek) | Her iş | 2F |
| 6 | `RecordOutputs` | Çıkış arabelleği → `result` | Her iş | 2F |

Toplam 12F: 1440p'de 168,75 MiB, 4K'da 379,69 MiB; bunlar mantıksal kopya baytlarıdır, VRAM tüketimi veya ölçülmüş süre değildir. Hareketin payı 2 ve 4 (4F). Ayrı bir paylaşılan dokuya kopya gerekirse düşüş en çok 2F, üretici doğrudan paylaşılan dokuya yazabilirse 4F olur.

Yapılan deney yalnız test kodudur: `tests/motion_share215.h` sürücünün bildirmesi gereken yetenekleri (LUID, `VK_EXTERNAL_MEMORY_HANDLE_TYPE_D3D12_RESOURCE_BIT` ile R16G16_SFLOAT içe aktarımı, bellek tipi, D3D12 fence'in timeline semaphore olarak içe aktarımı, en büyük boyut) ve CPU beklemesiz kare çizelgesini tanımlar. Çizelge: D3D12 COMMON → UNORDERED_ACCESS → COMMON ve `produced` sinyali; Vulkan GPU'da `produced`'ı bekler, GENERAL düzeni ömür boyu (dış veriyi silecek UNDEFINED geçişi yok), `VK_QUEUE_FAMILY_EXTERNAL` ile edinme/bırakma, `consumed` sinyali; sonraki D3D12 yazımı GPU'da `consumed`'ı bekler. Boyut değişiminde eski nesil son `consumed` değeri tamamlanınca bırakılır. `motion_share215.py` sahte sürücüyle: her yetenek tek başına tampon yoluna düşürüyor; 20.000 karede 14 boyut nesli, 0–3 kare geride GPU, 50 karelik durma ve terk edilen karelerde uçuştaki kaynak bırakılmadı, iş iki kez verilmedi, tutamaçlar sıfıra döndü; reddedilen oluşturma ve kayıp cihaz kalıcı tampon yoluna döndü. `motion_share215_probe.cpp` CI'da derlendi; makinede Vulkan yükleyicisi yok, yani yetenek bilgisi alınamadı. **Devam kararı:** yalnız fiziksel kartta yoklama, ardından ayrı ve varsayılan kapalı bir deney; ürün ikilisine eklenmedi.

## Kabul testleri

| İstenen | Karşılık | Sonuç |
|---|---|---|
| 2.1.13 → 2.1.14 hata testleri korunuyor | `guard214.py` (BASE değişmedi), `guides214`, `compose214` | Geçti; 689 görüntü, 661 HUD maskesi, 661 önceki kare, 441 zamansal geçmiş, 134 sıfırlama karesinde pay tam 1 |
| Adaya karşı 2.1.14 sabit SHA'dan | `guard215.py` (5c1e4b99) | P1-C: 1.220 kare, farklı piksel 0 |
| 605 kılavuz karesi, BO2 30/30/40, 88 × 3 birleştirme, 1.584 durum, hata enjeksiyonu, biçim geçişi | `guides214_warp`, `compose214`, `guard_changes214` | Geçti, uyarı 0 |
| Debug layer, desteklenen gruplarda GBV | Bütün WARP testleri | Yeni durum uyarısı 0; `guard215` 23.566 gönderim |
| 30×2, 36×4, 48×3, 72×2 birer milyon kare | `xefg_rejection.py` | Geçti (saat okuma, ayarlayıcı, duraklama 0) |
| 142 dosyalık kilit | `smooth_lock.py` | Geçti |
| x86/x64 kurulum, 2.1.14'ten yükseltme, INI bayt bayt, onarım, kaldırma, ZIP CRC, modeller | `tam-paket` işi, `installer_test.ps1`, `zip-denetim.py`, `paket215_bozuk.py` | Geçti (CI 50177932552): yayımlanan 2.1.14 ZIP'i SHA-256 ile doğrulandı; 142 kurucu denetimi; dört bozuk paketin her biri kendi iletisiyle reddedildi |
| clang-format | Ayrı denetim | 2.1.14'te de başarısız; dosya başına tanı sayıları 2.1.14 CI çalışmasıyla birebir aynı, dokunulan satırlarda yeni tanı yok; eski tanılar toplu biçimlendirme olmasın diye bırakıldı |

Gerçek FidelityFX Optical Flow ve F5 ile kılavuz bütünleşme testi yapılmadı: kılavuz testi benzetim kullanıyor (F5 için ayrıca `f5_warp.py` WARP'ta gerçek motoru çalıştırıyor).

## Kart olmadan teslim edilen ölçüm aracı

`tools/ab215.py` (yalnız geliştirme dalında). Ham kaynak kare kayıtlarını (CSV: `time_ms` veya `interval_ms`, isteğe bağlı `id`, `gpu_ms` ve koşul sütunları) ve `LemmyFrame213` satırlarını okur; kullanıcı sistemine yazmaz, ağ kullanmaz, INI'ye dokunmaz. `--self-test` iki sentetik kayıtla kendini sınıyor: bilinen aralıklar ve tekrarlanan örnek doğru okunuyor; GPU verisi eksik ve başka çözünürlükteki koşudan hız yüzdesi üretilmiyor.

```
python tools/ab215.py --a A1.csv A2.csv A3.csv A4.csv A5.csv --b B1.csv B2.csv B3.csv B4.csv B5.csv --aa AA1.csv AA2.csv --budget-ms 33.33 --log-a A/OptiScaler.log --log-b B/OptiScaler.log
```

## Fiziksel GPU gerektiren işler

1. World at War 1440p, DX9 x86, BGRA8, XeFG 2×: korumalar kapalı ve ayrıca HUD + zamansal açık; 2.1.14 ve 2.1.15 için A/A, ardından AB/BA sırasıyla en az beş eşleşmiş 120 saniyelik koşu.
2. Black Ops II 1440p, DX11 x86: biçim günlükten (28 ise doğrudan kopya, yapay derinlik), ilk koruma açılışı.
3. 4K ve modern DX12 yükseltici: VRAM, çözünürlük geçişi, NR sürekliliği, FG teslimi, sıfırlama sayısı.
4. 30×2 ve 36×4: 33,33 ve 27,78 ms kaynak bütçesi, uzun aralıklar.
5. P1-A'nın gerçek GPU süresi (koruma + zamansal açık), `NR_STEP_TIMES` tanı koşusu, ACO/gfx1201 seçiminin günlükten doğrulanması.
6. P2 sürücü yoklaması ve ayrı deney.

## Çalıştırılamayan testler

- Fiziksel kart, gerçek oyun, FPS, kare süresi, giriş gecikmesi, görüntü yakalama.
- `Context::Frame` ve Mochizuki çalışma zamanının uçtan uca çalışması (ölçüm kodu üretimden kesilerek sahte sürücüyle sınandı).
- D3D12–Vulkan paylaşımı: WARP ve lavapipe kanıt sayılmaz; CI'da Vulkan yükleyicisi yok.
- P1-A'nın gömülü DXBC çeşidi (deney yalnız çalışma anında derlenen test başlığında).
- `RecordSurface` aynı nesnede `Record` ile birlikte (ayrı SR korumasında kullanılıyor; yalnız nesil artışı eklendi).

## Riskler

1. P0 sonrası günlükte GPU örneği daha az görünebilir (GPU iki kare gerideyken hiç); bu bir eksik değil, eski örneğin artık sayılmamasıdır.
2. P1-C'nin doğruluğu, sabit kaynakların yalnız `Size`, `ReleaseTextures` ve `RecordSurface`'te değişmesine dayanıyor. Bu kaynakları değiştiren yeni bir yol nesli de artırmalı; test 2.1.14 ile her karede karşılaştırıyor.
3. Süreklilik kararı GPU iki kare gerideyken gecikmeli süre almaya devam ediyor (2.1.14'te de böyle).

## Sürüm ve paket

`OptiScaler/resource.h`, `KUR.bat`, `Kur.ps1` başlıkları, `lemmylevni/OKU.md` (2.1.15 notları ve ölçüm sınırı) ve `.github/workflows/lemmylevni-2.yml` 2.1.15'e çekildi; `ONCEKI_*` yayımlanan 2.1.14'ü (SHA-256 `431bddc6…`), `YENI_SURUM` `2.1.15-lemmylevni`'yi gösteriyor. `tools/lemmylevni-tam-paket.py` kurulu dosya listesi, kurucu betikleri, sürüm dışı INI ve `NrCopies.ps1` denetimlerini 2.1.14 → 2.1.15 için de uyguluyor; `tests/lemmylevni2/paket215_bozuk.py` gerçek paketin dört bozuk kopyasının her birinin reddedildiğini gösteriyor. Tek `KUR.bat` düzeni korunuyor. Yayın yapılmadı.

## Tekrar üretim

```
python3 -B tests/lemmylevni2/timing215.py
python3 -B tests/lemmylevni2/timing215.py --ref 5c1e4b990385f1450f6375293057fc6d44e22ce3 --expect-red
python3 -B tests/lemmylevni2/gputime215.py --ref 5c1e4b990385f1450f6375293057fc6d44e22ce3
python3 -B tests/lemmylevni2/motion_share215.py
python3 -B tools/ab215.py --self-test
python -X utf8 -I -B tests/lemmylevni2/guard215.py            (Windows, cl, WARP; WARP214_AGILITY_DIR isteğe bağlı)
python -X utf8 -B tests/lemmylevni2/paket215_bozuk.py ONCEKI.zip YENI.zip 2.1.14-lemmylevni 2.1.15-lemmylevni
```

Araçlar: g++ 13+ (C++20, ASan/UBSan), MSVC 2022 (CI `windows-2022`), DirectX Agility SDK 1.615.1 debug layer (imzalı, depodaki D3D12Core ile aynı), Vulkan SDK 1.4.335.0 (yalnız yoklama derlemesi), clang-format 18 (yerel) / 22 (CI). Makinece okunabilir sayaçlar: [sayaclar.json](sayaclar.json).

## Kayıtlar

| Commit | İçerik |
|---|---|
| `9faeee6f` | P0 Vulkan zaman çifti bir kez |
| `016c51cf` | P0 D3D12 örneği yalnız biten listeden |
| `9b3f9b18` | P1-C görünüm yeniden kullanımı; P1-A deney varyantı ve P1-B ölçümü testte |
| `ff93df5b` | P2 karar ve yaşam döngüsü (test kodu) |
| `514de22f` | `tools/ab215.py` |
| `f8bce1df` | 2.1.15 aday sürüm, paket denetimleri, CI |
| `2a6d2f15` | CI: guard215 için 2.1.14 commit'i getiriliyor |
| `263491d1` | Karar raporu ve sayaçlar (tam CI) |

CI: [50172068928](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50172068928) (guard215 sığ klonda 2.1.14 commit'ini bulamadı; diğer işler yeşil, tam paket bu yüzden atlandı), [50174280825](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50174280825) (paket üretmeyen tam test: bütün işler yeşil), [50177932552](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50177932552) (`263491d1`, paket ve kurucu dahil tam CI: bütün işler yeşil; `mochizuki-kaynak` koşullu olarak atlandı). clang-format denetimi 2.1.14'te de başarısızdı; dosya başına tanı sayıları 2.1.14 çalışmasıyla ([50130490317](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50130490317)) birebir aynı.

## Tam paket sonucu (CI 50177932552)

Paket yalnız CI artefaktı olarak üretildi; yayın yok.

- Yayımlanan `Lemmylevni-2.1.14-Tam-Kurulum.zip` indirildi ve SHA-256 `431bddc6…` ile doğrulandı.
- `Lemmylevni-2.1.15-Tam-Kurulum.zip`: 1.605 giriş, 416.270.347 bayt, ZIP SHA-256 `6D4F7149…F9D3A213`, `SHA256SUMS.txt` özeti `3e8b2588…7617aba`; CRC, adlar ve SHA256SUMS doğrulandı.
- Kurulu dosya listesi 2.468 → 2.468: aynı 2.455, değişen 13, eklenen 0, çıkan 0. Değişenler: `KUR.bat`, `MochizukiNrRuntime.dll`, `OKU.md`, `OpenFgRuntime.dll`, `OpenSrRuntime.dll`, `OptiScaler.dll`, `OptiScaler.ini` (yalnız sürüm satırı), `SHA256SUMS.txt`, `kurulum/Kur.ps1` (yalnız başlıklar), `x86/OptiScalerDx9Host.exe`, `x86/d3d9.dll`, `x86/dxgi.dll`, `x86/opengl32.dll`.
- `dlssnr-amd/` 2.088 dosya birebir aynı (iki model, 32 Frame Reuse shader, ağ ve RenoDX shader'ları, ACO kayıtları); modeller `dlssnr.bin` `2B41C888…` ve `dlssnr-small.bin` `7E966E26…`. Kare üretimi dosyaları (`amd_fidelityfx_framegeneration_dx12.dll`, `libxell.dll`, `libxess_fg.dll`) birebir aynı. OpenFG/OpenSR sabit kaynak commit'inden yeniden derlendi; derleme bayt düzeyinde tekrarlanabilir olmadığı için farklı.
- `OptiScaler.ini` etkin ayarları korunuyor; tek giriş `KUR.bat`.
- Kurucu: x86 ve x64 kurulum, 2.1.14 üstüne yükseltme (önceki INI bayt bayt korundu, 863 yeniden üretilen NR dosyası SHA-256 ile doğrulandı), onarım, kaldırma, eksik NR listesinin köprü kurulmadan reddi: 142 denetim geçti.
- `paket215_bozuk.py`: eklenmiş dosya, `Kur.ps1`'de değişmiş çalışan satır, sürüm dışı INI satırı ve değişmiş `NrCopies.ps1` ayrı ayrı reddedildi.
