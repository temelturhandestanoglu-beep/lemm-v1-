# Lemmylevni 2.0 — R9 tam DXGI backbuffer RGBA denetimi

**Bu belge ürün sürümü, gerçek oyun/ekran/model kabulü değildir.** Önceki R3–R8 checkpoint'leri ve üretim `0682aaf702b94386e37fbe94720b37cd69c7f7ad` değiştirilmedi.

[Windows Server 2025 / WARP R9 run 44920115872](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44920115872), job 136894091830, CI commit `a64f3a2b02c5c2d4dcf65b62b7e8ad0ebc4cd10f`: **completed/success**. Eski R8 test tabanı `23f20ac678863ead8d32bb266946f8f95aed32f0`. Yalnız 5 yeni CI/test dosyası eklendi; üretim DLL, NeuralHub özel host/model, kurucu veya kullanıcı tercihleri değişmedi.

R8 dört piksel örneği karşılaştırıyordu; R9 mevcut IDXGISwapChain3 backbuffer'ına WARP ClearRenderTargetView, CopyTextureRegion → READBACK → DIRECT fence uygulayıp **her RGBA8 pikselini** D3D12 RowPitch üzerinden CPU'da denetliyor; doğal DXGI Present daha sonra geliyor. Tam görüntü piksel içeriği doğrulanır ama fiziksel ekranda görüntülendiği değil. R9 gerçek bir tek-piksel iç bölge ClearRTV bozulması enjekte etti: native exit17, `FULL_FRAME_MISMATCH`. Bu piksel R8'in dört örnek koordinatında değildir. 12/12 negatif oracle mutantı reddedildi; beklentiler gevşetilmedi.

| Kontrol | 12 döngü smoke | 300.035 saniye soak |
| --- | ---: | ---: |
| Çocuk çıkış | 0 | 0 |
| Doğal Present / tam buffer doğrulaması | 30 | 53.280 |
| Toplam karşılaştırılan piksel | 2.054.592 | 3.648.955.392 |
| Resize | 16 | 28.416 |
| A sonrası B devamı | 3 | 5.328 |
| Olay sayısı | 230 | 397.830 |

DXGI/D3D12 ciddi mesaj, saklanan ERROR/CORRUPTION, kayıp sayacı sıfır; gerekli filtre/callback mevcut. **WARP test döngüleri oyun FPS'i, MFG görüntüsü veya gerçek RX 9070 XT performansı değildir.** Kontrol edilen renkler test fixture'ı tarafından oluşturulur.

Başarısız R9 ara koşuları korunur: ilk workflow yol/phase tutarsızlıkları ve sonraki MSVC `C2001` JSON literal derleme hatası. Son kaynakta yalnız bu literal düzeltildi; yeni R9 oracle 12/12 başarılı kaldı.

Bu özel checkpoint'teki `job-log/part-001..007.txt` yedi Git blobu, **tam özgün Windows job.log** içeriğini sıra korunarak taşır. `replay_ci_log.py`, tüm blob kimliklerini, 14 EVIDENCE_FILE gzip/Base64 ham dosya boyutunu, gzip/SHA256 makbuzlarını, bütün 230+397.830 olayı, native çıkışları, asıl CI build SHA'larını ve 12/12 oracle testi yeniden doğrular. Komut `python3 -B checkpoints/2026-11-21-full-frame-r9/replay_ci_log.py`. Bu offline replay yeni Windows/GPU koşusu değildir. Opsiyonel artifact ZIP GitHub Actions kota sınırında yüklenemedi.

Açık gerçek kabul: Windows 11, fiziksel RX 9070 XT, değiştirilmemiş NeuralHub v0.10.0-pre.1 host/model, OptiScaler/Streamline factory → native binding → ilk doğal Present → compute-ready → Evaluate → üretilen ara karenin fiziksel ekranda görüntülenmesi, oyun FPS/frametime/latency/ghosting ve tam kurucu uyumu. Yeni ürün ZIP, PE veya release paylaşılmadı.

### İkinci ortam / bağımsız kanıt geri oynatma

[Ubuntu replay run 44921025335](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44921025335), job 136896867743, **completed/success**. Kaynak checkpoint commit'i `3c9a15c4b5f112cd0aae4470783153bb2f567876` idi. Yedi orijinal Git log bloğu birleştirilip toplam **3.708.174 bayt** / SHA-256 `f2195c1326caccc719ac7bb4cf1b94cfa07d352bbb76f76c6728ecfd9202d5aa` doğrulandı. İçindeki 14 özgün dosya / **57.584.912 bayt**, gzip ve SHA-256 makbuzlarıyla geri alındı; 230 smoke + 397.830 soak olayı ve 12/12 negatif oracle kontrolü yeniden geçti. Bu bir offline kanıt kontrolüdür, yeni Windows/WARP/GPU koşusu değildir.
