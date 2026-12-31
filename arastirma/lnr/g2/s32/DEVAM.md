# G32 devam kaydı

G2 dizininden, kurulu Python ortamıyla tek komut çalıştırın.

```sh
python3 s32/lnr.py continue
```

Bu işlem kayıtlı `arastirma/lnr` çalışma ağacında, tanımlı GitHub ucunu okuyarak çalışır. Uzak ucun farklı olması, kirli ağaç, bozuk kilit veya değiştirilmiş aday işlem başlatmayı durdurur. İkinci kopya ve istemci ile çakışma iki süreç kilidiyle engellenir. Kaynak, model, eğitim ve yerel kontrol noktasının kimlikleri ayrı doğrulanır. Yeni oturumda adım eksikse eğitim işini sürdürür. Kontrol noktası yoksa sabit eğitim ve geliştirme verisini yeniden üretir ve S32'den G32'ye geçişi 391 tohumu ile baştan çalıştırır. Kilitli ağırlıkları değiştirmez. Tam eğitim varsa geliştirme alanında parlaklığı sabit tutup kromayı beş düzeyde değiştiren deneyi yürütür. Ekran kartı veya R/R2 gerektirmez. Tekrar çalıştırma bu tanının bağımsız tekrarını verir. Sonuç `.work/s32/contrast.json`, atomik durum `.work/s32/progress.json`. Komut push, yayın veya ürün kurulumu yapmaz.

[Paylaşılan durum](state.json) ve [başarısız denemeler](evidence/failures.md) birlikte okunmalı. Çıkarımın kullandığı `g32.g2` dosyasının SHA-256 değeri `6d1486568826a21e54b4f2e0cd16f349b11158f278bf8927685f654833756afe`. Karşılaştırmalar sırasında Q32 için yeni geliştirme kimliği kullanıldı. G32'nin yeniden üretimine Q32 girmiyor.

## Yeniden üretim

Arşivde Git geçmişi yoksa çevrimdışı bütünlük kontrolü ve tek tek deneyler çalışır. Uzak uç gerektiren `continue` için Git çalışma ağacı kullanılır. Yeni kopyada veri üretme, kesinti denetimi ve ana tohumu baştan çalıştırma adımları aşağıdadır.

```sh
python3 s32/lnr.py data
python3 s32/lnr.py checkpoint-test
python3 s32/lnr.py train --model g32 --seed 391
python3 s32/lnr.py score --model g32 --split dev
python3 s32/lnr.py score --model g32 --split exam
python3 s32/supplement/summarize.py
```

Son iki ölçüm kilitli çalışmayı tekrarlar. Bu sekiz sınav ailesi artık herhangi bir yeni model için gerileme verisidir. Yeni bir modelde bağımsız karar için yeni geometri, ayrı kilit ve açılmamış sınav gerekir. Kodlama deneyi yalnız geliştirmeye baktı. Bozuk checkpoint ile başarı üretilmez. Geçerli kayıtların üzerine yeni optimizer yazılmaz. Baştan üretim için ayrı temiz kaynak dizini kullanılır.

## Açık deneyler

* Ekrandaki sRGB8 etkisini korurken çizgi kaybını azaltmak için hareketli tel ve bağımsız gölge yönlerini aynı yüzey üzerinde değiştirerek eşli karşı örnekler üretmek gerekiyor. Q32 tek başına yeterli olmadı. 5×5 girdi aynıyken ışık hedefi değişebildiği için yeni adayda geniş çevre katkısı ayrı doğrulanmalı. Önceki 17×17 dalının saç ve metal kaybını kabul etmeyin.
* Gerçek çiziciye bağlı 1080p ve 1440p için uygun fiziksel X11/DRM oturumunda `python3 s32/lnr.py native-perf` ve `python3 s32/lnr.py stability` ayrı çalıştırılır. Windows'ta [aynı modelin kurulumu](README.md) ve [uzun deneme](supplement/windows_long/UZUN.md) kullanılabilir. 30 dakikalık iki kabul kaydı eksik. GPU süresi doğrudan giriş gecikmesi sayılmaz.
* İzinli, bağımsız ve zaman eşli gerçek iki Silver kaydı geldiğinde `python3 s32/lnr.py reference --input KLASOR` ile LNR-R1 denetlenir. Her ek aile için `--input` tekrarlanır. [Toplama ve ayarlar](docs/silver32.md). Bağımsız kör görünüm kararı için ayrıca yeni oturum kilidi gerekir. Referanslar eğitime veya oyuna verilmez.
