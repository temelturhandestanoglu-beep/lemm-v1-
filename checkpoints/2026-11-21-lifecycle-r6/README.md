# Lemmylevni 2.0 — R6 gerçek Windows/WARP kuyruk ve yaşam döngüsü deneyi

**21 Kasım 2026. Bu bir ürün paketi, yeni release veya gerçek RX 9070 XT/oyun kabulü değildir.** Üretim kaynağı `0682aaf702b94386e37fbe94720b37cd69c7f7ad`, R3/R4/R5 kanıtları, Daniel/NeuralHub özel host/modeli ve kullanıcı ayarları değiştirilmedi.

## Yeni ve bağımsız kapsam

R5 gerçek DXGI ERROR/CORRUPTION pozitif testinden sonra, farklı bir sınırı hedefleyen R6 oluşturuldu: Native Windows Server 2025 / WARP, iki eşzamanlı gerçek `IDXGISwapChain3` ve iki ayrı DIRECT kuyruk, her Present sonrası kendi `ID3D12Fence` sinyali/beklemesi, art arda `ResizeBuffers`, A zincirini bırakıp yeniden oluşturma, A kapandıktan sonra B'nin kesintisiz ilerlemesi. Bu bir headless VM DXGI/D3D12 sınır deneyi; özel NVIDIA modeli ya da OptiScaler'ın tam sunum zinciri çalıştırılmadı.

[Başarılı Windows R6 Actions koşusu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44889957368), job `136803415624`, kesin CI commit `1d3ea49c8588c1997c3ec8bcc8fd843b7113b748`. Ayrı CI dalı `ci/lemmylevni-20-lifecycle-churn-20261121-r6`, R5 CI `2a44a22db75b0760f2752066cefaf28f9ce31dfa` tabanından yalnız beş yeni dosya; mevcut üretim dosyası değişmedi.

| Gerçek yürütüm | Smoke | 300 saniyelik churn |
| --- | ---: | ---: |
| Native çocuk süreç exit | 0 | 0 |
| Süre | 525 ms | 300.028 ms |
| Döngü | 12 | 31.072 |
| A kuyruk/swapchain açılış-kapanış | 4 / 4 | 7.769 / 7.769 |
| A kapandıktan sonra B devam | 3 | 7.768 |
| A resize | 12 | 31.072 |
| B resize | 4 | 10.357 |
| Native Present (A+B) | 30 | 77.680 |
| Tamamlanan fence beklemesi | 51 | 126.879 |
| Seri olay | 110 | 269.296 |

İki gerçek Windows oturumunda DXGI ERROR/CORRUPTION = 0; DXGI depolama kaybı = 0, D3D12 depolama kaybı = 0 ve D3D12 canlı ciddi callback hatası = 0. İki ciddi-seviye depolama filtresi geri okunarak doğrulandı; canlı D3D12 callback'i etkin. 14/14 kasıtlı bozuk bağımsız semantik kanıt reddedildi. **Bu sayılar oyun FPS/gecikme/ghosting ölçümü değildir; senaryoda sentetik FG modeli veya fiziksel AMD GPU yoktur.**

Derlenen C++ fixture SHA256: `953cf200accd9dfff9437c3c77cbbe7c89e9fdb177651dc711ff6f42c8d32214`; binary SHA256: `b2f5ae3f28df8c441ac274a6d3fcde988be5ee4e54afa95f887db2cdd184ca24`. Tam olay izleri SHA256: smoke `f4eaba41cf851748e25ce47952d93303232eba41d0192916b889f148a58bd2a2`, soak `ac9354ef6c2b69cf2108c6a59ee5c75e560a1a70242c93e29dcc3ca021136548`.

## Kalıcı ham kanıt ve Linux üzerinde tam ikinci okuma

Özgün GitHub Actions job logunun **2.781.447 UTF-8 baytı** burada `job-log/part-001.txt` … `part-010.txt` olarak saklandı; on dosyanın tamamı GitHub'dan geri okunup özgün araç metniyle birebir eşleştirildi. Birleştirilmiş job logu SHA256: `9cc97c0d826a101d38c8dda6306ff3fb51a68afdd11ad47adc8003b8f8245c39`. Log içindeki on bir ham kanıt dosyası (toplam **38.255.680 bayt**) gzip+Base64 ile kayıpsız saklandı; dosya boyutları, gzip SHA256 ve özgün SHA256 kayıtları vardır. `soak.jsonl` tek başına **38.238.681 bayt** ve **269.296** olaydır.

[Başarılı bağımsız Ubuntu tekrar denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44890641111), job `136805485500`, replay commit `0d7619d646b7bd88f45e42358f5c12be41638403`. Bu ayrı işlem tüm on log segmentini birleştirdi, on bir dosyayı bit düzeyinde kurtarıp SHA256 eşledi; saklanan orijinal oracle ile 110 + 269.296 olayı baştan sona anlamsal yeniden doğruladı, 14/14 mutantı yeniden reddetti. Gerçek Windows tekrar yürütümü değildir.

Bağımsız tekrar: Bu checkpoint'i checkout edip `python3 -B checkpoints/2026-11-21-lifecycle-r6/replay_ci_log.py` çalıştır. Ham dosyaları dışarı çıkarmak için aynı komuta `--out <boş-klasör>` ekle. `oracle/verify.py` orijinal R6 semantik doğrulayıcı baytlarıdır. Tam bilgiler `VALIDATION.json` içindedir. Actions artifact listeleme boş döndüğünden artifact ZIP'i varmış gibi iddia edilmez; kanıt bu özel depoda kayıpsızdır.

## Kesin sınır

Bu test yalnız WARP native iki gerçek swapchain'in kaynak bırakma / resize / yeniden oluşturma hattını kapsar; üründeki COM wrapper'ın tamamını, vendor NeuralHub `v0.10.0-pre.1` modelini, gerçek ilk Evaluate / ekranda gösterilmiş üretilmiş kareyi, Windows 11/RX 9070 XT oyunu, bütün API yollarını, FPS, frame pacing, gecikme veya ghosting'i kanıtlamaz. Zaman sınırının dolması kalite kapılarını kaldırmaz. **Yeni ürün ZIP'i veya release yayımlanmadı; final/kararlı kabulü hâlâ false.**
