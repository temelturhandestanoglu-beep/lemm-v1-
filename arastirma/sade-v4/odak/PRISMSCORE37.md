# PRISM37 · Açılan yüzey, karşıt renk ve ortak zaman

[Ön kayıt](PRISM37-PLAN.md) · [Üretici](prism37.py) · [Koşucu](prismrun37.py) · [Puanlayıcı](prismscore37.py) · [Sınamalar](test_prismscore37.py)

Güç 3,00. Hazırlık aşamasında yalnız uydurma küçük diziler kullanılır. Bu belge yöntem tanımıdır. Gerçek sahne sonucu veya kabul kararı içermez.

## İşlem sırası

```sh
nice -n 12 taskset -c 1 python3 -B -m unittest -v test_prismscore37
```

Aşağıdaki komutlar yalnız tam kilit ve çekimden sonra çalıştırılır. `ROOT` çekim dizinidir. `PREP` ve `RECORD` sırasıyla ilk hazırlık ve ilk `run.json` için dışarıda sabitlenmiş SHA-256 değerleridir.

```sh
nice -n 12 taskset -c 1 python3 -B prismscore37.py "$ROOT" --prepared-sha "$PREP" --record-sha "$RECORD" --draft "$ROOT/score.json"
nice -n 12 taskset -c 1 python3 -B prismscore37.py "$ROOT" --prepared-sha "$PREP" --record-sha "$RECORD" --verify "$ROOT/score.json"
```

İlk komut yalnız yeni dosya açar. Her okumada çekim, girdiler, plan, program kimlikleri, kaynaklar, ağlar, günlükler, yöntem sırası ve ham bloklar koşucunun doğrulamasından geçer. Puanlayıcı ayrıca yöntem başına ham blok özetini ve temiz oyun girdisinin üç düzlemini sınar. İlk okumada üç boyutlu adresleme, ikincide yaş başına düz tampon adresleri kullanılır. İkinci okuma taslağın bütün baytlarını karşılaştırır. Puan formülleri bu iki okumada ortaktır. [Ayrı C++ karşılaştırması](prismcheck37.py) da gereklidir. Adres ve tamsayı uyuşmazlığı veya günlükte 10⁻¹⁰ ve üzeri fark geçersizdir.

## Puan ve adresler

`records[ağ/hız/yön/kanal/rehber]` her birini ayrı tutar. İki ağda 32 koşul aynı sahne ailesinin tekrarlarıdır. Her koşulda yöntem sırası V3, Mast ve tek seçilmiş adaydır. Yöntemler arasında parça seçimi yapılmaz.

- Adres dizisi dünya y, x sırasındadır. Her satır x, y, ilk açık yerel karedir. `address_sha256` bu n×3 dizisini (int32, düşük anlamlı bayt önce), `screen_sha256` altı yaşın 6×n ekran sütunlarını bağlar. Aynada da konumlar dünya adresidir. `starts` yerel kare 1'den son kareye kadarki açılış sayılarıdır. `sha[yöntem]` olay ve temiz kol sırasıyla 2×6×n×3 RGB8 dizisini bağlar.
- Son örtünün ardından 5×5 çevresi açık kalan binden fazla merkez, her yaşta beş piksel ekran payı ve fiziksel maskeler doğrulanır. Yama hesabında ayrıca 25 merkezin açılışı aynı olmalıdır. Boş alt grupta payda sıfır, ölçüm boş bırakılır.
- [Phaseveil](phaseveilscore.py) sayısal çekirdeğinin zaman ve görüntü boyutları uyarlanır. `scores[yöntem].all` altında altı yaş için `absolute`, `squared`, `chroma`, beş geçiş için `movement` tamsayı toplamları bulunur. Artık, yöntemin olay çıktısı eksi kendi temiz çıktısıdır. Karşıt renk R−G ve B−G'dir. `means[yöntem]` için MAE paydası 18n, RGB RMS 18n, karşıt renk RMS 12n ve hareket RMS 15n kullanır. Karesel ortalamalarda son işlem kareköktür. Adımın zamanı ikinci karedir.
- `peaks` ve `contrasts` mutlak ve aynı konumlu en kötü piksel, yama ve kareyi taşır. `scores[yöntem].reversal` dönüşleri, `jumps` ve `halo` sabit Phaseveil eşiklerini kullanır. V3 olay çıktısında iki karşıt renk sabitken yöntemde herhangi birinde bir kodu kesin aşan adım tek olaydır. Taşma için 3×3 temiz komşuluk ve saklanan koddaki sabit Rec.709 ağırlıkları kullanılır.
- `groups` yerel ilk açık yuva, çizgi fazı, motif, pozlama, zemin, önceki örtü ve rehber maskeleri için paydaları, yaş toplamlarını ve ortalamaları verir. `contrasts[önceki/sonraki]` sonraki eksi önceki yöndedir. Her yöntem kendinden önceki kontrollerin her biriyle eş konumda karşılaştırılır. `higher/lower` ölçünün yüksek/düşük olduğu merkez-yaş veya merkez-adım sayısıdır. `positive/negative` bu iki taraftaki mutlak toplamdır. Kesişen alt gruplar toplanmaz.

## Ayrıntı ve eşlemeler

`detail[x veya y].line` aynı açılışlı çizgi ve zemin komşularını çizgi eksi zemin yönünde karşılaştırır. Oyun girdisi ile yöntemin **temiz** çıktısı ayrı ölçülür. Her eksende payda yaş başına `pairs`. `rg/bg` giriş, `rg_clean/bg_clean` çıkış toplamlarıdır. `_abs` mutlak değerleri toplar. `_flip` kesin ters işareti, `_lower` mutlak genlik azalmasını sayar. İki bileşenin iç çarpımı negatifse `reversed`, kare normu küçülmüşse `weaker`, sıfıra düşmüşse `erased` kaydedilir. `by_line` kırılımları çizgi ucuna göredir. `all` ve `dark` için ilk konum soldaki veya üstteki merkezdir. Temiz çizgiyi zayıflatarak iz azaltma tek başına kazanç sayılmaz.

`axes` aynı hızda ayna eksi özgün ve BGR eksi RGB etkilerini gösterir. BGR farkında önce kanallar geri çevrilir. `change` her ölçünün farkı, `residual_difference` iki artığın farkının ölçüsüdür. `twins` taşan eksi doğru rehberi olay, temiz ve artıkta ayrı inceler. `moving` fiziksel t≤14 bölümüdür ve ara beklemeyi de içerir. `entry` son duruşa giriş, `still` ondan sonraki bölümdür.

`matched[ağ/yön/kanal/rehber]` iki hızın kesişimidir. Eşleştirme anahtarı dünya x, y ve 1/60 saniye birimindeki fiziksel t anıdır. Aynı yaş numarası eşzamanlılık sağlamaz. Yalnız her iki uçta da ortak gözlem varsa aynı konumda 2/60 saniyelik geçiş alınır. Bu geçiş 30 Hz'de bir, 60 Hz'de iki yerel kare kapsar. İki hız ve 60 eksi 30 artığı ayrı kalır. Karma süreler için `n` ve `transitions` ayrı paydalardır. Hiç geçiş yoksa zamansal RMS boş bırakılır.
