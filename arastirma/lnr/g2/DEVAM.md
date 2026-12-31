# DEVAM EDİYOR — son doğrulanmış aşama temiz oyun başlatma ve kaldırma

Araştırma dalında `arastirma/lnr/g2/` içinden **`python3 g2.py continue`**. Son sağlam kod ve çekirdek kanıt commit'i `1ea193748fc3a6ea788c333dc22fa990a81bd90b`. [state.json](state.json) kaynak, ağırlık, optimizer, rastgele durum, veri, komut ve kanıt kimliklerini içerir. [Ön kayıt](ON-KAYIT.md) ve [ilk kilit](evidence/exam-lock.json) değişmez. A1 tabanı ve son uzak gözlem `2b92ae57395e234bce435fd1881e79f4f3779360`. G2 gönderimi otomatik izin incelemesinden geçmedi. G2 yereldir. Yeni dal, ürün aktarımı ve yayın yok.

## Geçerli kayıt

- Neverball 1.6.0, Mesa llvmpipe, Xvfb. G2-F 391, 400 adım, 41 parametre, 184 bayt. Paket SHA-256 kayıtları [clean.json](evidence/clean.json) içinde. `python3 g2.py play --virtual --offline` veya yerel X11 üzerinde `python3 g2.py play --offline`. F3, kapalı başlar. `python3 g2.py rollback` yalnız doğrulanmış paketi kaldırır.
- G2-S32 ve G2-F için kontrol noktası **last.pt** dosyalarında model, en iyi ağırlıklar, Adam durumu ve iki rastgele durum yereldir. [Yeniden üretim komutları](README.md) geçerlidir. Yeni makinede önce veri ve doğrulanmış oyun kopyası oluşturulur. Kayıtlı oyun çiftleri yerinde değilse yeni yakalamanın kimliği farklı olabilir. Eski veriye ait optimizer'ı yeni verilere bağlamayın. Paketlenmiş ağırlıklar çıkarım için yeterlidir.
- Fiziksel amaç için S32, oyun örnekleme amacı için G2-F ayrı. Hareketli hatalar, hale ve kırpma nedeniyle diğer adaylar [başarısızlık kaydı](evidence/failures.md) ve state.json içinde kaldı.
- İlk 320×180 eşlenmiş sınav ve temiz başlatma sınaması geçti. Tam oyun kabulü açık. RX 9070 XT ve R/R2 bulunmuyor. Yüksek çözünürlüklü katkıyı düşük boyuttan türetmeyin.

## Sıradaki doğrulama

İlk kayıt sırasında `.work/fullPerf` altında iki çözünürlükte gerçek süreler, `.work/nativequality` altında aynı oyunun orijinal boyutlu kalite çiftleri, `.work/soakF` altında uzun kararlılık ve `.work/clean01` altında temiz eğitim tekrarı sürüyordu. Süreçleri, günlüklerin son satırını, her bölümde measure.json ve her koşuda stats.json varlığını denetleyin. Çalışan işi yeniden başlatmayın. Tam sonuçta `python3 resolution.py score .work/nativequality` ve `python3 run_evidence.py .work/fullPerf .work/performance.json` kullanılır. En az 1.000 farklı fizik adımı, 120 saniye ve 120 ısınma şartlarını doğrulayın. 60 gerçek FPS ve 16,667 ms p99 bütçeleri değişmedi. Oyun kullanıcı kabulü, görsel katkı, hız, uzun süre ve temiz kurulumun birlikte geçmesini gerektirir.
