# Lemmylevni 2.0 — R11 D3D12 compute → DXGI backbuffer → Present kanıtı

**21 Kasım 2026; yalnız üretim dışı Windows Server 2025 / WARP fixture'ı.** Bu çalışma gerçek NeuralHub/Daniel FG üretimi, Windows 11/RX 9070 XT oyunu veya fiziksel monitörde ara kare kanıtı değildir.

## R10'a göre somut gelişme

[R10](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/5d1ea172e27058c1c8570cf96cba2e7e8509e5a9/checkpoints/2026-11-21-motion-scene-r10) sahneyi CPU üzerinde üreterek D3D12 UPLOAD ile native swapchain'e yazıyordu. R11 aynı sentetik hareketli sprite, ön plan örtüsü, sabit HUD ve değişen arka planı **native D3D12 HLSL compute shader** ile DEFAULT heap RGBA8 UAV texture içinde üretir. Akış: compute dispatch → UAV/transition barriers → GPU texture'ı aynı IDXGISwapChain3 current backbuffer'ına CopyTextureRegion → aynı backbuffer'dan GPU READBACK → tamamlanan DIRECT fence → tüm RGBA piksellerinin beklenen kareyle byte eşliği → doğal Present(0,0). İki ayrı swapchain, resize, A retire/reopen ve B devamı korunur.

Bu sentetik shader **iki gerçek oyun karesi arasında sinir ağıyla interpolasyon değildir**. Tam piksel karşılaştırması Present'ten önce gerçekleşir; fiziksel monitörde görüntülendiğini ispatlamaz. gpuUploadVerifiedPixels önceki R10 oracle uyumluluk adıdır; gerçek R11 işi d3d12ComputeGenerated/gpuDispatches/gpuComputedPixels ile ayırt edilir.

## Kesin Windows koşusu

[Windows R11 Actions run 44942131772](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44942131772), job 136961447709, **completed/success**. İzole CI commit a1760193fdd0c80d23b1f1f554ed9945a9daa723; R10 tabanı 302a29024836418f74152825558e8d83c878198f üzerine **yalnız beş yeni CI/test dosyası**, ürün değişikliği sıfır.

- MSVC kaynak SHA-256: 48dde662e8d3bef382776cb12c0ddbb2962531bdcb11a3b11c3ca4eb087c4e90.
- Native EXE SHA-256: 069d75b2bede15c35b1ca8f257d795500c585f4569ff02cc6dc01540726d5ccd.
- bad-age ve bad-ghost gerçek native negatifleri ayrı ayrı beklenen exit 17 / SCENE_FRAME_MISMATCH üretti.
- Yeni R11 oracle 11/11 sentetik negatif mutantı reddetti; R10 8/8, R9 12/12 ve R7 17/17 önceki doğrulayıcıları değiştirilmeden çağrıldı.

| Ölçüm | Smoke | 300 saniye soak |
| --- | ---: | ---: |
| Çocuk exit | 0 | 0 |
| Gerçek süre | 314 ms | 300.023 ms |
| Döngü | 12 | 14.651 |
| GPU compute dispatch | 30 | 36.626 |
| Tam backbuffer kontrolü / doğal Present | 30 | 36.626 |
| Doğrulanan RGBA piksel | 2.054.592 | 2.508.359.040 |
| Resize | 16 | 19.534 |
| A kapanınca B devamı | 3 | 3.662 |
| Tam JSONL olay | 260 | 310.104 |

DXGI ciddi ERROR/CORRUPTION stored ve discarded = 0; D3D12 ciddi stored/live ve discarded = 0. Depolama filtreleri ve D3D12 canlı callback mevcuttur. Bu sayılar yalnız WARP testinin teşhis sınırıdır, oyun kalite veya performans ölçümü değildir.

## Kaynak ve orijinal ham kanıt

Bu checkpoint dalı önceki R10 checkpoint'i korur. sources/ altında **dokuz** byte-özdeş yeni/bağımlı test kaynağı vardır. job-log/part-001.txt…part-013.txt sıralı birleştirilince özgün tam Windows job.log:

- 2.875.171 UTF-8 bayt, SHA-256: d30cc794c253ec3b88a1dfd1dfbeda82c20ab7fcb904a474730594d4e27a54f0.
- Logdan geri alınan 17 asıl Windows dosyası / 45.070.102 bayt. Her dosya için orijinal boyut + SHA-256 + gzip boyutu/SHA, chunk sıra ve tamamlanma kontrolü uygulandı.
- VALIDATION.json tam Git blob/kip değil ama snapshot kaynak Git blob kimlikleri ile her log parçasının bayt sayısı/Git blob kimliğini tutar; replay bunları zorunlu doğrular.
- [Bağımsız Ubuntu replay 44942850994](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44942850994), job 136963643235, completed/success: 13 parça, 17 dosya, iki native negatifin gerçek çıkışı, 260 + 310.104 tam olay ve önceki doğrulayıcılar tekrar denetlendi. İkinci Windows/GPU çalıştırması değildir.

Komut:

~~~bash
python3 -B checkpoints/2026-11-21-compute-scene-r11/replay_ci_log.py
~~~

Actions artifact yüklemesi GitHub depolama kotası yüzünden başarısızdır (opsiyonel continue-on-error); var olmayan artifact ZIP'i sunulmaz. Zorunlu kanıt export adımı başarılı, orijinal log Git üzerinde kayıpsız saklanır.

## Kabul sınırı

Üretim 0682aaf702b94386e37fbe94720b37cd69c7f7ad, özel Daniel/NeuralHub v0.10.0-pre.1 host ve modelleri, Mochi NR, ANR B20, XeMFG, F5, diğer kullanıcı özellikleri, kurucu ve ayarlar değiştirilmedi. Ayrı 2.2.0 candidate.1 ürün teslimi ve dalına dokunulmadı. Ürün ZIP/release veya final yok.

Gerçek Windows 11/RX 9070 XT üzerinde değiştirilmemiş özel host/modelle factory → native bağ → ilk doğal Present → compute-ready → Evaluate → gerçekten üretilmiş ara karenin fiziksel ekranda görülmesi; oyun FPS/kare zamanı/gecikme/ghosting ve tüm NR/FG birlikte çalışma kabulü hâlâ açık. WARP sayıları gerçek AMD oyun FPS'i veya model kalitesine çevrilemez.
