# Film renk ve ton tablosu

`Lemmylevni_Film_33.cube`, çekirdekte gömülü bulunan özgün renk tablosunun
aynı float32 verilerini taşıyan isteğe bağlı kopyasıdır. Kullanmak için dosyayı
kurmanız gerekmez; oyun menüsünden **Film renk ve ton LUT’unu ekle** yeterlidir.

Bu dosya bir Lecram/ShortFuse varlığı değildir ve bunlardan kopyalanmamıştır.
SDR/sRGB giriş ve çıkış, 33³ nokta, 0–1 domain, R-en-hızlı sıralama kullanır.
Üreticisi tam kaynakta `tools/generate-film-lut.py`; `--check` seçeneği
gömülü başlık ile bu `.cube` dosyasının yeniden üretimini denetler.

Gömülü katmanla beraber aynı tabloyu dosyadan da eklemek dönüşümü iki kez uygular.
HDR, kamera-log ve geniş gamut dönüşümü içermez. Tam kullanım açıklaması üst
klasördeki `KULLANIM.md` içindedir.
