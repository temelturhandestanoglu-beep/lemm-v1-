# Lemmylevni 2.0 — R10 native WARP hareketli sahne kanıtı (21 Kasım 2026)

**Bu, ürün sürümü veya gerçek AMD/oyun/NeuralHub kabulü değil.** Üretim kaynağı `0682aaf702b94386e37fbe94720b37cd69c7f7ad`, R9 ve önceki checkpointler, özel Daniel/NeuralHub host/model, FG/NR motorları, kurucu ve kullanıcı tercihleri değiştirilmedi.

## Neden ayrı R10?
R9 gerçek DXGI backbuffer'ının tüm RGBA piksellerini ClearRTV ile doğruluyordu; ancak düz tek-kanallı temizleme, hareketli nesne/ön plan örtme/HUD içeren görüntü aktarımını sınamaz. R10 bağımsız `ci/backbuffer-r10` fixture'ı, her doğal Present öncesinde D3D12 UPLOAD belleğinden **aynı swapchain'in gerçek current backbuffer'ına** değişken renkli arka plan, hareketli sprite, ön planda occluder ve sabit HUD'li tam RGBA görüntü gönderir. COPY→READBACK, tamamlanan DIRECT fence ve RowPitch ile **tüm pikseller** kayıpsız karşılaştırılır. Daha sonra aynı zincirin gerçek `Present(0,0)` çağrısı yapılır. İki native negatif: önceki karenin yüklenmesi (`bad-age`) ve bir pikselin ghost/artefakt olarak bozulması (`bad-ghost`); her ikisi kasıtlı exit17 ve `SCENE_FRAME_MISMATCH`.

Bunlar yapay kural tabanlı sahne verileridir; gerçek Daniel FG, NeuralHub Evaluate, görüntü kalitesi, monitörde görünme veya FPS/latency/ghosting iyileştirmesi **değildir**.

## Kesin Windows sonucu
[Windows WARP R10 run 44930515630](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44930515630), job `136925885632`, **completed/success**, 21 Kasım 2026. Kaynak CI head `302a29024836418f74152825558e8d83c878198f`; çalışma PR merge kaynağı `19ff771a646a32fce06ebd01cfd3dfc8acdea8d0`. C++ SHA256 `e1af0d95c62b84fb0d62f5b4a2cf6767790aaf54312d7ba508994a94ba39e039`, MSVC EXE `bbe444bc3d44002d2e17478c5ca9ba4a4032895be25d7ba60570d9095d25a07b`.

| Kontrol | Smoke | 300 saniye soak |
| --- | ---: | ---: |
| Çocuk exit | 0 | 0 |
| Döngü | 12 | 17.395 |
| Native Present + tam sahne doğrulaması | 30 | 43.486 |
| RGBA piksel kıyaslaması | 2.054.592 | 2.978.209.728 |
| Resize | 16 | 23.193 |
| A retire sonrası B devamı | 3 | 4.348 |
| Ham olay | 230 | 324.700 |
| Süre | 276 ms | 300.013 ms |

DXGI/D3D12 ciddi stored/live ERROR/CORRUPTION ve gerçek discarded sayaçları 0, gerekli filtre ve canlı callback mevcut. R9'un 12/12 oracle negatifi ve yeni R10 8/8 oracle negatifi geçti; ayrı iki **native** kasıtlı bozuk görüntü testinin her biri exit17 döndürdü. Smoke/soak sırasıyla 30 ve 43.486 tam kare sahne ve doğal Present gözlemidir, fiziksel ekrana sunum kanıtı değildir.

## Kayıpsız kanıt
Orijinal Windows job.log **3.024.364 UTF-8 bayt**, SHA256 `437090473a307e8e7c9ea40f44cf0be6f2e78239fd4ac95e45c07b814057eecd`. Sıralı `job-log/part-001..008.txt` Git blobları tam orijinal logu korur. `sources/` sekiz tam CI/oracle/bağımlılık dosyasını kendi blob kimliğiyle tutar. `replay_ci_log.py` sıfır trust ile her blobu, logu ve bütün `EVIDENCE_FILE` gzip/Base64 aktarımını geri çıkarıp 17 özgün dosya, **46.931.210 özgün bayt**, her SHA256, iki native exit17, iki gerçek event trace ve 20/20 sentetik negatif oracle mutasyonunu yeniden kontrol eder.

[Bağımsız Ubuntu replay run 44931383554](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44931383554), job `136928549845`, **completed/success**. Tam job logu `replay-job.log`. Komut:

```bash
python3 -B checkpoints/2026-11-21-motion-scene-r10/replay_ci_log.py
```

Bu Ubuntu koşusu kaynak Windows testinin SHA/semantik offline replay'idir; ikinci Windows/WARP/GPU çalıştırması değil. Actions artifact API boş; varsayımsal artifact ZIP iddiası yok. R9 checkpoint tabanı ve tüm daha eski arşivler korunmuş; bu dal sadece yeni R10 kanıtı taşır.

## Açık ürün kabulü
Gerçek Windows 11 ve fiziksel RX 9070 XT üzerinde değiştirilmemiş özel NeuralHub v0.10.0-pre.1 model ile OptiScaler/Streamline factory → native binding → doğal ilk Present → compute-ready → Evaluate → fiziksel ekranda üretilmiş ara kare zinciri hâlâ denenmedi. İlgili oyunlardaki FPS, kare zamanı, gecikme/ghosting, ANR/XeFG/Daniel/Mochi birlikte çalışma ve tek kurucu kabulü açık. Yeni ürün ZIP/release, kararlı/final yok.

İnceleme: [R10 test-only draft PR #1](https://github.com/temelturhandestanoglu-beep/lemm-v1-/pull/1); [bu kanıt checkpoint draft PR #2](https://github.com/temelturhandestanoglu-beep/lemm-v1-/pull/2). Hiçbiri birleştirilmedi.
