# Windows koşu denetimi

G2 kökünde Python 3.12+ standart kitaplığıyla sınayın.

```
python3 -B -m unittest discover -s s32/next/audit -v
python3 -B s32/next/audit/windows_audit.py PLAN.json OTURUMLAR
```

`readable` kayıtların okunabildiğini, `valid` ölçüm koşullarını, `targets` geçerli koşulda sayısal hedefleri gösterir. Çıkış 2 koşul veya hedef eksikliği, 3 bağımsız fiziksel incelemesi bulunmayan sayısal başarı, 0 ilgili koşu grubunun doğrulanmış sonucu içindir. Bozuk plan doğrulama öncesinde hata verir. `native` yalnız bu grubun kararıdır. Model kalitesini, ekranı veya tüm kabulü içermez.

## Bağlama

Koşudan önce `make_plan(spec, package, settings, campaign, kind, source)` ile bağımsız beklentiyi üretip kilitleyin. `spec` modelin name, sha256, format, width ve params alanlarını içerir. `settings` için örnek `test_audit.SETUP`. `speed` 1080p ve 1440p için ayrı AB / BA / AB ister. `long` 1440p sürekli, döngü ve ayrı süreçte yeniden başlatma ister. Başlatıcı her iş için yeni oturum dizinine `request(plan,job)` çıktısını run.json olarak yazar. Bağlam, ağırlık, açma olayları, değerlendirme ve kapanış run.log içinde, kareler frames.csv içindedir. Oturum ve beklenti SHA özeti istemcinin çıktısına da yazılır. Başlatıcı çıkışta `seal` ile ham dosyaları tek seferlik finish.json kaydına bağlar. Yeniden kullanım, çakışma, eksik iş ve dosya değişimi geçişi engeller.

`source=synthetic` hiçbir koşulda fiziksel kabul vermez. Windows kanıtı için kaydın kapanmasından önce bağımsız izleyicinin monitor.json üretmesi gerekir. Zorunlu alanlar `monitor` işlevinde ve `test_bound_process_and_no_surrogate_latency` testinde bulunur. Aktif WGL bağlamının LUID değeri fiziksel adaptör ve sürücüyle eşleşmelidir. Uzun koşularda VRAM tahsisleri, kaynak hataları, siyah kare, donma ve yaşam döngüsü ek kanıt gerektirir. Doğrudan gecikme yoksa değer null kalır. Yazılımsal çizici geçmez. Bağımsız doğrulayıcı, yetkili kaynağı ve ham oturumları inceleyip ayrı yerde sakladığı plan ve sıralı oturum mühürlerinin ortak SHA değerini `--reviewed-ledger` ile verebilir. Denetleyici SHA ile sonradan değişikliği saptar. Kendi ürettiği ledger değerini geri vermek oturumun kaynağını ispatlamaz. Dış izleyici ve bağımsız inceleme burada sağlanmıyor.

## Sayım

Hızda 120 oyun sunumunu ayırır. Aynı fizik anının sunumlarını bir sonraki ilerlemeye kadar tek aralıkta toplar. Atlanan ara adımları kare saymaz. Gerçek FPS paydası duraklayan fizik sırasında uzamaya devam eder. Kredi için aynı boyuttaki bitişik oynanış, geçen zaman ve 90 Hz simülasyon ilerlemesi birlikte gerekir. En fazla bir fizik adımının yuvarlama payı komşu aralığa taşınır. Geçişte ve bir saniyeden uzun boşlukta bu pay kapanır. Sondaki ilerlemesiz süre kredi almaz. Aşırı boşluklar, en kötü kare, ilk 16 takılma, gecikme kümeleri ve dakika RSS ayrıca saklanır. Eski durable yalnız sunum süresini sayıyordu. Eski uzun araç kesintisiz blok toplamını fizik süresiyle sınırlıyordu.

P99 sıralı örneklerde doğrusal ara değer, 1% low en yavaş yukarı yuvarlanmış yüzde birlik grubun ortalama süresinin tersidir. Her etkin koşu tek başına en az 60 FPS ve en çok 16,667 ms p99 ister. Eşik öncesinde sonuç yuvarlanmaz.

## Görüntü

`verify_frames(folder, player, env, play)` yalnız ayrı tanı rotasında çalışır. Piksele bakmadan 3, 24, 60, 160, son oynanış ve her açma veya kapamada ilk kareyi seçer. Her etkin seçili örnekte bağımsız C++ CPU ile en çok bir RGB8 kod farkı ve orta yarıda en az 64 görünür değişiklik gerekir. X/Y alfa, kapalı yol, X/D/B, T/U ve Z/P için ham RGBA, RGB ve alfa ayrı kontrol edilir. P yalnız WGL ön tamponudur. Masaüstü ve fiziksel ekran doğrulanmış sayılmaz. Testlerdeki kasıtlı sapmalar hiçbir oyun veya donanım delili üretmez.
