# DEVAM EDİYOR — son doğrulanmış aşama 12 hız koşusu ve 86 test


Araştırma dalında `arastirma/lnr/g2/` içinden **`python3 g2.py continue`**. Son sağlam kod ve çekirdek kanıt commit'i `b1f38af0c906688ecbfba9fe8ea9bef39539da7e`. [state.json](state.json) kaynak, ağırlık, optimizer, rastgele durum, veri, komut ve kanıt kimliklerini içerir. [Ön kayıt](ON-KAYIT.md) ve [ilk kilit](evidence/exam-lock.json) değişmez. A1 tabanı ve son uzak gözlem `2b92ae57395e234bce435fd1881e79f4f3779360`. G2 kodu, ağırlıklar ve sayısal kanıtlar yalnız araştırma dalına gönderilebilir. Uzak kimliği canlı doğrulamak için devam komutunun verified_remote alanını inceleyin. Yeni dal, ürün aktarımı ve yayın yok.

## Geçerli kayıt

- Neverball 1.6.0, Mesa llvmpipe, Xvfb. G2-F 391, 400 adım, 41 parametre, 184 bayt. Paket SHA-256 kayıtları [clean.json](evidence/clean.json) içinde. `python3 g2.py play --virtual --offline` veya yerel X11 üzerinde `python3 g2.py play --offline`. F3, kapalı başlar. `python3 g2.py rollback` yalnız doğrulanmış paketi kaldırır.
- G2-S32 ve G2-F için kontrol noktası **last.pt** dosyalarında model, en iyi ağırlıklar, Adam durumu ve iki rastgele durum yereldir. [Yeniden üretim komutları](README.md) geçerlidir. Yeni makinede önce veri ve doğrulanmış oyun kopyası oluşturulur. Kayıtlı oyun çiftleri yerinde değilse yeni yakalamanın kimliği farklı olabilir. Eski veriye ait optimizer'ı yeni verilere bağlamayın. Paketlenmiş ağırlıklar çıkarım için yeterlidir.
- Fiziksel amaç için S32, oyun örnekleme amacı için G2-F ayrı. Hareketli hatalar, hale ve kırpma nedeniyle diğer adaylar [başarısızlık kaydı](evidence/failures.md) ve state.json içinde kaldı.
- İlk 320×180 eşlenmiş sınav ve temiz başlatma sınaması geçti. Tam oyun kabulü açık. RX 9070 XT ve R/R2 bulunmuyor. Yüksek çözünürlüklü katkıyı düşük boyuttan türetmeyin.

## Sıradaki doğrulama

İlk F ve S8 uzun koşuları geçti. F'nin [ilk 30 dakikalık kaydında](evidence/soak-fast.json) 91 açma veya kapama ve 2 boyut değişimi, sonrasında 63 karede ekran eşliği var. [Sınırlı kayıt](docs/bellek.md) kısa sınaması da geçti. 1080p katkısı yeterli değil. [Sekiz bölüm ölçümü](evidence/resolution-1920.json.gz) ve [temiz eğitim](evidence/clean-replay.json) kayıtlı.

On iki hız koşusu tamamlandı, ölçümler evidence/performance.json içinde. Bu kayıt sırasında geçiş karesi tekrarı, `.work/bounded30` altında sınırlı günlükle 30 dakika, `.work/scale-fit` altında 8+8 yeni 1080p eğitim/geliştirme bölümü sürüyordu. Bir oturum dışında çalışma sözü yoktur. Süreçleri ve dosyaları birlikte kontrol edin. Yeni yakalama veya eğitim kopyası başlatmayın. Önceki 320×180 trainAA klasörü aynı makinede `.work/scene2/.work/trainAA` altındadır. Yeni kümenin tüm measure.json dosyaları geçerliyse `python3 scale2.py .work/scene2/.work/trainAA .work/scale-fit .work/scale-result`. Ön kayıt docs/olcek-on-kayit.md içindedir. Özgün ağırlıklar değiştirilmez.

Ölçek sınaması için `python3 resolution.py score .work/nativequality --width 2560`, hız için `python3 run_evidence.py .work/fullPerf .work/performance.json`. Her koşuda 120 ısınma, en az 1.000 farklı fizik adımı, en az 120 saniye, 60 gerçek FPS ve p99 en çok 16,667 ms aranır. Araştırma kilidinden sonra yeni tanı eklendiğinde teslim dizini özeti güncellenir. Asıl sınav kilidi değiştirilmez.
