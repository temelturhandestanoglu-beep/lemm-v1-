# Lemmylevni 2.0 — DXGI serious-only storage evidence / Windows R4

**Durum: R4 Windows MSVC/DXGI/D3D12/WARP kanıt koşusu tamamlandı ve geçti.** Bu yalnız kaynak/test kanıtı kontrol noktasıdır. Ürün paketi veya kararlı/final sürüm değildir.

## İlişkili kesin kimlikler

- Üretim ana kaynağı: `0682aaf702b94386e37fbe94720b37cd69c7f7ad`; hiçbir üretim dosyası değiştirilmedi
- R3 başarı kaydı: run [44855582967](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44855582967), hosting `fa13bd844514fdb43e6a4f6bd80723ad7127a54f`
- Eski R3 checkpoint: `7aef1dd6ec27325a9fa3b5181d6daa1b19120165`; bu dal oradan türetildi; tüm R3 dosyaları korundu
- R4 kaynak/CI commit: `ba5ae8750f736d02a02e629736ded2c8bc495d4f`, dal `ci/lemmylevni-20-dxgi-lossless-20261121-r4`. Altı değiştirilmiş test/kanıt/workflow dosyasının tam metni `source/` altında Git blob kimliğiyle saklıdır.
- R4 Windows run [44862297715](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44862297715), job `136718160341`. Son kontrol: GitHub API `completed/success`; payload-seal, 13/13 oracle regression, smoke, 300 saniyelik soak, iki ayrı native kanıt doğrulayıcısı ve metin dışa aktarımı `success`.
- İlkel iki R4 denemesi: [44862117071](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44862117071) ve [44862207379](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44862207379). Source-manifest R3 fixture hash'leri sırasıyla driver ve verifier için güncel değildi; her iki koşu smoke ön kontrolünde durdu. Native başarı sayısı değildir.

## Aynı R4 kaynağına bağlı gerçek Windows kanıtı

[Başarılı Windows koşusu 44862297715](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44862297715), job `136718160341`, head `ba5ae8750f736d02a02e629736ded2c8bc495d4f`, branch `ci/lemmylevni-20-dxgi-lossless-20261121-r4`. 21 Kasım 2026, 03:40:07–03:46:33 UTC.

13/13 negatif oracle regresyonu geçti; gerçek native smoke 3/3 alt süreç exit0, tam piksel ve olay/kare semantik doğrulayıcıları geçti. 300,014 ms'lik soak tamamlandı: **3.699 kaynak grubu**, 11.095 test-ngX Evaluate callback, 14.794 görüntü `Present` ve sentetik ara kare. Çarpan başına 2×/3×/4×/5×/6× sayısı sırasıyla 740/740/740/740/739. Bu R3'teki 4.205 grup sayısından düşüktür; WARP yazılım iş yükünden oyun FPS/gecikme çıkarılmaz.

DXGI ciddi mesaj depolama filtresi gerçek Windows API geri okumasında dört alt süreçte de açık. DXGI `GetNumMessagesDeniedByStorageFilter`: early **100**, injected **107**, game **187**, soak **39.312**. Saklanan ciddi `ERROR/CORRUPTION` mesajı **0**, `GetNumMessagesDiscardedByMessageCountLimit` **0** ve olay doğrulayıcıda getirilen/saklanan tutarlı. D3D12 canlı ciddi callback + depolama kontrollerinin hiçbiri yeni ciddi hata bildirmedi. Bu sonuçlar sadece test süreçlerinin denetlenen zaman dilimidir; fiziksel GPU/oyun veya bütün DLL yolları değildir.

`native/r4/job.log`: Git blob `3654965c9e341616fbcb25d12e652e707af9c834`, **1.302.519 UTF-8 bayt**, SHA-256 `a3e90854eade30a0116e50398f4418a0c0ca9d9460b9068d76892ed4929d8883`. Tam ham Actions metni ve sıkıştırılmış, hash'li text evidence transport satırları korunmuştur. `VALIDATION.json` SHA-256 `078d11b3860aef164861034b10c890d5c8419c410588e96ea4894665584ec2a4`; dört senaryonun makinece okunabilir doğrulama raporları, süreç/commit kimlikleri ve sınırları içerir.

[Microsoft IDXGIInfoQueue API sözleşmesi](https://learn.microsoft.com/en-us/windows/win32/api/dxgidebug/nn-dxgidebug-idxgiinfoqueue): storage filter / allowed / denied / discarded / stored / retrieval sayaçları. Uyarıları logdan veya kuyruktan sonuçtan sonra temizleyerek başarı üretilmedi.

## Tamamlanan kod / sıkı kanıt tasarımı

Önceki R3, DXGI'nin en fazla 1.024 son uyarısını koruduğundan ciddi hata yok iddiası kayıpsız değildi. R4, gerçek `IDXGIInfoQueue` nesnesine `DXGI_DEBUG_ALL` için yalnız `CORRUPTION` ve `ERROR` şiddetlerinin *storage* filtresini, DXGI factory oluşmadan önce kurar ve gerçek `GetStorageFilter` ile geri okur. Görülen uyarıları sonradan silmez ve sonradan retrieval maskesiyle kaybı saklamaz. `GetNumMessagesAllowedByStorageFilter`, `GetNumMessagesDeniedByStorageFilter`, `GetNumMessagesDiscardedByMessageCountLimit`, `GetNumStoredMessages` ve retrieval sayıları ayrı gözlenir. Gözlem/filtre yoksa, discard pozitifse, saklanan/getirilen sayısı farklıysa, beklenmeyen ciddi mesaj varsa durum FAIL'dir. Önceki D3D12 canlı ciddi callback kontrolü durur.

Üretim görüntü/güvenlik davranışı, gerçek özel Daniel host/model, ANR, XeFG, Mochi, ayarlar ve çözünürlük değiştirilmedi. Orijinal WARP R3 300 s ve 2x–6x yükü aynen korunur; R4 yalnız kanıt gözlem kapsamını güçlendirir.

`ci/game-simulation/test_oracle.py` içinde 4 yeni sahte negatif kontrol eklendi: storage filter eksik, discarded mesaj > 0, stored/retrieval uyuşmaz, filtrenin dışından WARNING sızması. Bunların yanı sıra eski 9 kontrol de vardır: R4 Windows job'unda 13 regresyon PASS. Bu kontroller tek başlarına gerçek GPU/oyun kabulü değildir.

## Son kabul engeli

Gerçek Windows 11 / RX 9070 XT üzerinde değiştirilmemiş NeuralHub v0.10.0-pre.1 host/model, oyun ve fiziksel görüntülenmiş ara kare zinciri, FPS/gecikme/ghosting hâlâ açık. WARP sentetik ara kareleri ve yazılım render süreleri AMD oyun performansı değildir. Yeni ürün ZIP/release yok.
