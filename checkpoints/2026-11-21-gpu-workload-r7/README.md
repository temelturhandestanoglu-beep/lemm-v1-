# Lemmylevni 2.0 — R7 Windows WARP: gerçek komut listesi, GPU verisi ve yaşam döngüsü

**21 Kasım 2026 — Test/kanıt kontrol noktası. Ürün sürümü, final paket veya gerçek RX 9070 XT oyun kabulü değildir.** Üretim `0682aaf702b94386e37fbe94720b37cd69c7f7ad` ve kullanıcı tercihleri değiştirilmedi. R3–R6, ayrı oyun-kanıt kapısı ve özel NeuralHub host/model korunmuştur.

## Neden yeni test gerekiyordu?

R6 gerçek DXGI Present, çift DIRECT queue, fence, resize ve retire/reopen davranışını kanıtladı. Ancak R6 `queue->Signal()` öncesinde kendi `ExecuteCommandLists` GPU işini göndermiyordu. Bu nedenle R6'daki 126.879 tamamlanmış fence, bu fixture'ın GPU komut listesi çalıştırıp üretilmiş veriyi koruduğunu kanıtlamıyordu. Bu somut kapsam boşluğu için R6'nın başarı sayısını artırmak yerine R7 geliştirildi.

R7, R6 CI üretim-dışı fixture'ını yeni izole `ci/lemmylevni-20-warp-workload-20261121-r7` dalında genişletti. Her kaynak Present için ayrı swapchain'e bağlı DIRECT queue üzerinde:

1. 256 baytlık, zincir/nesil/döngüye özgü CPU örüntüsünü UPLOAD heap'e yazar;
2. D3D12 komut listesiyle UPLOAD → DEFAULT buffer `CopyBufferRegion` ve `COPY_DEST` → `COPY_SOURCE` bariyerini uygular;
3. DEFAULT → READBACK buffer kopyalar, bariyeri geri çevirir, `ExecuteCommandLists` ile gerçekten gönderir;
4. Kendi DIRECT queue fence'ini bekler, READBACK heap'i CPU'da Map eder ve 256 baytı beklenen desenle `memcmp` karşılaştırır; yalnız eşitlikten sonra `gpu-verified` olayı yazar.

Bu yaklaşım D3D12 queue ve kaynak davranışına gerçek GPU işi ekler; **WARP yazılım adaptörü** kullanır. Gerçek Daniel modeli, frame generation, ekran görüntüsü kalitesi veya AMD ekran kartı değildir.

## Kanıtlanmış Windows sonuçları

[Windows R7 CI run 44900123245](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44900123245), job `136834064113`, CI commit `f771b49e72ac3c880764392b320d7521210819ab`, **completed / success**. MSVC derlemesi, native smoke, 300 saniyelik soak, Windows hata denetimi ve sıkı oracle geçti. Kaynak SHA-256 `601069bafc73ebd586e4865a90393ce8cd3962b617f1dfad6e147cb16b19f2cc`; test EXE SHA-256 `6e04c5924cc3cc94549042ba165b4c6548227b78c0ae1cdfaf5df2cd14112265`.

| Kanıt | Smoke | 300 sn soak |
| --- | ---: | ---: |
| Child exit | 0 | 0 |
| Süre (ms) | 643 | 300.030 |
| Döngü | 12 | 25.316 |
| Native Present A+B | 30 | 63.290 |
| **256 baytlık birebir GPU READBACK** | **30** | **63.290** |
| A resize | 12 | 25.316 |
| B resize | 4 | 8.438 |
| A kapanıp yeniden açıldıktan sonra B devamı | 3 | 6.329 |
| Tamamlanan queue fence | 81 | 166.665 |
| Sıralı olay | 170 | 345.990 |

Her iki koşuda DXGI ERROR/CORRUPTION, D3D12 canlı ciddi hata, DXGI/D3D12 storage discard = 0. Severity filtreleri ve canlı D3D12 callback varlığı oracle tarafından denetlendi. **17/17 kasıtlı bozuk bağımsız semantik fixture reddedildi.** Doğrudan kaynak kodu, derleyici/çalıştırma kimliği ve her olayın çift fence + gpu-verified düzeni tutuldu. Bunlar oyun FPS veya gecikme ölçümü değildir.

İlk R7 önkoşul çalışması [44900036144](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44900036144), yeni synthetic oracle fixture'ının `gpuChecks` sayısını oluşturmadığını yakalayıp derlemeden önce reddetti. Test beklentisi azaltılmadan fixture düzeltildi; başarı sayısına bu başarısız deneme eklenmez.

## Kayıpsız kanıt ve ikinci bilgisayarda tekrar

11 Windows kanıt dosyasının tümü, Actions artifact kotası nedeniyle ZIP yüklenemeyince, zorunlu log export ile kayıpsız gzip+Base64 olarak arşivlendi. 3.312.588 baytlık orijinal Windows job logu SHA-256 `2fef7dbfaaf250317e31b08dd538f4d66bf67ee6978129b66250013815aac94a`. `job-log/part-001.txt`…`part-012.txt` dosyaları aynı logdan bölündü; **12/12 GitHub geri okuması birebir eşleşti**. Çıkarılan 11 kanıt dosyasının toplamı 49.671.419 bayt.

[Bağımsız Ubuntu offline replay 44900888809](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44900888809), job `136836341529`, replay workflow commit `949b605e48a9f7d6e65e81e37de746af5f748230`: **completed / success**. 11 dosyanın SHA-256/gzip SHA-256 ve ham bayt sayıları, 170 + 345.990 olay, CI'nin özgün doğrulama makbuzları, 17/17 negatif oracle ve `build.json` kaynağı tekrar kontrol edildi. Linux replay yeni bir Windows/GPU çalıştırması değildir.

Aynı özel checkpoint üzerinde yeniden doğrulama:

```bash
python3 -B checkpoints/2026-11-21-gpu-workload-r7/replay_ci_log.py
```

Orijinal dosyaları boş klasöre kurtarmak için komuta `--out /bos/klasor` eklenebilir. `native/` altında test edilen Windows kaynaklarının tam blob-eşit metni; `oracle/verify.py` altında bağımsız özgün oracle; `VALIDATION.json` altında kimlik ve sınırlar korunuyor. Bu dal eski R6 checkpoint üzerine **yalnız yeni R7 kayıtlarını ekler**, önceki kanıtları üzerine yazmaz.

## Değişmeyen kabul koşulları

R7'de GPU işi WARP ile gerçekten yürüdü, ancak tam OptiScaler/Streamline factory → özel NeuralHub v0.10.0-pre.1 model → doğal ilk Present → compute-ready → ilk Evaluate → fiziksel ekrana üretilmiş ara kare **çalıştırılmadı**. Windows 11 / RX 9070 XT, oyun, kullanıcı gecikmesi, ghosting, gerçek FPS/frametime, tüm API/oyun uyumu ve gerçek kurucu kabulü hâlâ açık. Üretim/özel host/modeli değiştirmeden ilerle; GPU fiziksel kabulü tamamlanmadan yeni ürün ZIP/release yayımlama veya kararlı/final deme.
