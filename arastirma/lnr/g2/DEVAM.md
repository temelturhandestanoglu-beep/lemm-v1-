# ENGELLİ — oyun kabulü tamamlanmadı

Bu bilgisayarda `arastirma/lnr/g2/` içinden **`../.work/fresh/bin/python3 g2.py continue`** çalıştırın. Başka bir makinede [gereken ortamı](README.md) etkinleştirdikten sonra aynı aracın komutu `python3 g2.py continue`. Program kayıtlı delilleri ve uzak ucu denetler. Erişilebilir bir fiziksel çizim aygıtı ve X11 varsa yalıtılmış test istemcisini açabilir. Etkin deney veya önceden bulunan çıktı varsa üstüne yazmaz.

Son sağlam deney ve rapor commit'i `68e45040b6d5aa4d1a8d2763489d27ea21042b89`. [state.json](state.json) kaynak ağacının özeti, ağırlık, ortam, öğrenme, Adam, rastgele durum, veri ve ölçüm kimliklerini içerir. A1 tabanı `2b92ae57395e234bce435fd1881e79f4f3779360`. Önceki doğrulanmış uzak nokta `15ce778ddfacd59819ab61003b168aaeb7e36d05`. Yeni kanıtları içeren uç yeniden okunduğunda canlı kimlik `verified_remote` alanına gelir. [Ön kayıt](ON-KAYIT.md), [kilit](evidence/exam-lock.json), [sonuç](SONUC.md). G2 kapsamı yalnız araştırma dalı. Oyun görselleri ve üçüncü taraf dosyaları gönderilmez. Ürün aktarımı ve sürüm yayını yok.

## Geçerli kayıt

- Neverball 1.6.0, Mesa llvmpipe, Xvfb. G2-F 391, 400 adım, 41 parametre, 184 bayt. Paket SHA-256 kayıtları [clean.json](evidence/clean.json) içinde. `python3 g2.py play --virtual --offline` veya yerel X11 üzerinde `python3 g2.py play --offline`. F3, kapalı başlar. `python3 g2.py rollback` yalnız doğrulanmış paketi kaldırır.
- G2-S32 ve G2-F için kontrol noktası **last.pt** dosyalarında model, en iyi ağırlıklar, Adam durumu ve iki rastgele durum yereldir. [Yeniden üretim komutları](README.md) geçerlidir. Yeni makinede önce veri ve doğrulanmış oyun kopyası oluşturulur. Kayıtlı oyun çiftleri yerinde değilse yeni yakalamanın kimliği farklı olabilir. Eski veriye ait optimizer'ı yeni verilere bağlamayın. Paketlenmiş ağırlıklar çıkarım için yeterlidir.
- Fiziksel amaç için S32, oyun örnekleme amacı için G2-F ayrı. Hareketli hatalar, hale ve kırpma nedeniyle diğer adaylar [başarısızlık kaydı](evidence/failures.md) ve state.json içinde kaldı.
- İlk 320×180 eşlenmiş sınav ve temiz başlatma sınaması geçti. Tam oyun kabulü açık. RX 9070 XT ve R/R2 bulunmuyor. Yüksek çözünürlüklü katkıyı düşük boyuttan türetmeyin.

## Son doğrulama

[Oyun hızının](evidence/performance.json) 12 koşusu, [yeniden giriş tanısı](evidence/transition.json), [sınırlı kayıtla 30 dakika](evidence/bounded-30.json), [temiz kurulum](evidence/clean-final.json), [91 G2 testi](evidence/tests-91.txt) ve [43 A1 testi](evidence/a1-final.json) tamamlandı. [Aynı bit derinliğinde karşılaştırma](docs/hassasiyet.md) ve [1080p eğitimi](docs/olcek.md) genel kaliteyi geçiremedi. Kurulu F değişmedi. Bu teslimde devam eden deney yoktur.

## Tek sonraki deney

Aynı fast.g2 ile PCI kimliği ve etkin çizicisi doğrulanmış fiziksel RX 9070 XT üzerinde [Linux X11 ölçümü](docs/yerel-kart.md). 1080p ve 1440p, kapalı/açık AB/BA/AB. Her koşuda 120 hazırlık sunumu, en az 1.000 farklı fizik adımı ve 120 saniye etkin oynanış, en az 60 gerçek FPS ve p99 en fazla 16,667 ms. Karar yalnız o karttaki oyun hızına ait. Eşlenmiş R ve bağımsız R2 ile Silver kıyası, fiziksel gecikme ve yeni aday için bağımsız kalite sınavı açık kalır.

Kayıtlı gelişim verileri ve kontrol noktaları eksikse [temiz tekrar](docs/temiz.md) yolunu kullanın. Yeni oyun oturumunu eski veri kimliğiyle değerlendirmeyin. Rapor ve hazır ağırlıklar ham görüntü gerektirmez. Yerel kaynak önbelleği veya oyun ikilisi olmayan makinede ilk hazırlık için README'deki game-build komutu gerekir.
