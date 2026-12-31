# Piksel adayının gerileme denetimi

Bu dizin yalnız daha önce görülen örnekleri ve açık sentetik tanıları kullanır. Olumsuz sonuç veto edebilir. Sorunsuz gerileme yeni bir sınav veya oyuncu tercihi yerine geçmez. Araçların sıfır çıkış kodu, ölçüm kaydının tamamlandığını gösterir. Görüntü, model veya öğretmen kopyası kaydetmezler.

G2 kökünde, araştırma ortamıyla ve her komutta yeni çıktı yolu seçerek çalıştırın.

```sh
export PYTHONPATH="$PWD/s32/next/pixel:$PWD/s32/next:$PWD/s32:$PWD"
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
PY=../.work/fresh/bin/python3
D=.work/pixel
Y="$D/runs/p01/model.lnr"
"$PY" -B -m unittest discover -s s32/next/pixel/assess/tests -v
"$PY" -B -m assess.quick "$Y" "$D/probe/p01.json.gz"
"$PY" -B -m assess.replay "$D/runs" "$D/replay" p01 p02 p03 p03c p03s p03d
"$PY" -B -m assess.replay "$D/runs" "$D/replay" p01 p02 p03 --report
"$PY" -B -m assess.identity_scene temporal "$Y" "$D/probe/p01-temporal.json.gz"
"$PY" -B -m assess.identity_scene geometry "$Y" "$D/probe/p01-geometry.json.gz"
"$PY" -B -m assess.power "$Y" "$D/probe/p01.json.gz" "$D/probe/p01-power.json.gz"
"$PY" -B -m assess.fieldcheck "$Y" "$D/probe/p01-field.json.gz" --student "$D/runs/p03d/model.lnr"
```

## Fiziksel hedef

`assess.quick` eski iki kümenin sekizer açık ailesini `benefit.base.legacy` ile doğrular. Üç arşiv dosyasının SHA-256 kimlikleri sabittir. Model, ölçer, aktarım, aileler ve tekrar tabanı eşleşmelidir. R42, R50 ve R52 için kaydedilmiş aile satırlarında X, S32 ve G32 eşliği ayrıca aranır. Yeni hesaplanan X satırı tüm ölçülerde aynı olmalıdır. Her aday bütün dizilerde hem X'i hem örtücüsüz X₀'ı tam kare işler. Ortak `projection.features` yalnız aynı görüntünün farklı ağlara uygulanması için bellekte tekrar kullanılabilir. Her alan, aktarım ve adayın ilk X dizisi özgün `pnet.infer` ile bit düzeyinde denetlenir. Doğrulama öncesinde R42 yeniden çalıştırıldığında her iki aktarımda toplam 32 ailenin yöntem satırı arşivle aynıdır. Bunlar 16 bağımsız aile ve her biri için iki ölçümdür.

Her aktarımda doğrusal, tam aralıklı Rec.709 RGB kullanılır. HUD dışı hedef T değişmez. Bu dizilerde alfa girişi yoktur. FP32 ile sRGB8 ayrı raporlanır. İkinci yolda her yöntem `game.proof` ile aynı üç sRGB8 kodundan tekrar doğrusal RGB'ye çözülmüş girişleri işler. Ağın kırpılmış sonucu bir kez kodlanıp çözülür. Fark T'ye karşı doğrusal uzayda ölçülür.

* `sets[alan_aktarim].rows` adayın aile satırlarıdır. Aynı veriyi her dosyada tekrarlamamak için karşı yöntemlerin satırları `archives` kimlikli üç eski kayıttadır. `summary` her kontrol ve aday için ortalama, güven aralığı ve destek verir. `contrast` aday eksi kontrol farkıdır. Hata farkında artı, yararlı etki yönünde eksi kayıptır. `worst3` en büyük üç farkı verir.
* `paired.Y` aynı sabit maskede B=MAE(X)−MAE(S32), A=MAE(X)−MAE(Y), K=A/B ile iki koruma marjını verir. Her aileye eşit ağırlık verilir. Bir gözlem için 64 geçerli piksel gerekir. En az sekiz ailede, aynı aile indisleriyle 2027 tohumlu 4.000 çekiliş ve %2,5–97,5 yüzdelikleri kullanılır. B alt sınırı 0,0001 ve ölçülmüş tekrar farkını aşmazsa K tanımsız kalır. Bootstrap çekilişinde B pozitif kalmazsa K için güven aralığı üretilmez. Yeni iyileşme iddiasında aynı alt sınır A için de aranır. Genel, sabit, hareket, yavaş, hızlı, gölge ve altı malzemeye ek olarak eski güvenilir gruplar korunur.
* `flags.screen` güvenilir B grubunda A−0,9B<0. `preservation` A−B<0 veya en kötü S32 kaybı >0,001. Güvenilmez B'de eski X'e karşı 0,001 ortalama sınırı uygulanır. `worst` ilgili denetime karşı 0,001'den büyük tek aile kaybını, `uncertain` aralığın sınır dışına uzanmasını, `missing` zorunlu desteğin eksilmesini gösterir. `joint` ray2 genel ve hareketli hata ile yararlı etki için R42'yi, metal ve taş için R52'yi, Light32 düz ikinci, 3–6 ve 7+ için R50'yi, ters ikinci için R52'yi koruyamayan grupları verir. `trails` her iki alanda G32'ye karşı sekiz ortalama izden 1e−6'yı aşan farkları sayar. Tüm işaret, p95 ve 0,001 üzerindeki alan ölçüleri ayrı kayıtlıdır. Yoğunluk sınırı alan oranına aktarılmaz.
* `extra` hareketli taş, karanlık metal, aydınlanan ten, yüksek kontrastlı bitki, geçersiz ya da eşlenemeyen hareket, patlama, güçlü ve korunan hedef, değişen ve sabit ikiz maskelerindeki hataları verir. Eşlenemeyen grupta ilk kare ve kesmeler de olabilir. Ayrıntılı nedenler `motion_counts` içinde kesişebilir. `twin` eşli çıktı farkıyla gerçek hedef farkı arasındaki mutlak RGB hatasıdır. Eksik ve küçük maskeler yalnız keşif içindir.

`assess.fieldcheck` eski sekiz açık field geliştirme ailesinin 24 karesini ve nesnesiz ikizlerini yeniden üretir. Kontroller `controls/development.json.gz` kimliğine ve ölçer kaynaklarına bağlanır. X yeniden hesaplanır ve sıfır ağ eşliği aranır. Burada `gain` kontrol eksi aday hatasıdır. X, renk, 391 yeniden eğitilmiş A1, 391 tek piksel, klasik ve rastgele yöntem için 0,001 en kötü kayıp ile 0,0001 alt sınırı ayrı denetlenir. Karşılaştırılan eğitim bütçeleri ve verileri eski `controls/README.md` içinde belirtilir. `--student` tek başlıklı v18 denetimi ekler. Adaylarla aynı genişlik veya eğitim bütçesi ancak eğitim kayıtları da eşleşirse söylenebilir.

## Güç ve görünür kenarlar

`assess.power` aday için hızlı ölçüm dosyasını model, kaynak, kontrol ve veri özetleriyle doğrular. S32 ve R42'nin iki katsayısı yalnız açık ray2 geliştirme FP32 g aile ortalamalarıyla sabitlenir. İki aile kalibrasyon içindir. Aile başına önce iki benzer dizinin ortalaması alınır. `g`, güçlü hedef piksellerinde düzeltme ile hedef farkının toplam iç çarpımının hedef farklarının kareleri toplamına oranıdır. Güçlü hedef koşulu ‖T−X‖₂≥0,01. Geliştirmede her ağın g değeri iki defa ölçülür. Eşleme toleransı her kontrol ve adayın g tekrar farklarının büyüğü artı 1e−6. Her iki aktarım ve her iki fiziksel alanda aynı katsayı kullanılır. Eş güç iddiası için ilgili aktarımda hem geliştirme hem gerileme eşleşmelidir.

Her iki kontrol için 0, 0,05, 0,25, 0,50, 0,75, 1 ile dondurulmuş katsayının doğrusal karışımı çıkış kodlamasından önce uygulanır. Sıfır ve tam güç satırları eski X ve tam kontrolle aynı olmalıdır. Ham eğrilerde hata, yön, enerji, dik RMS, kosinüs ve sekiz izin p95 ile alanı bulunur. Ek 18 basamak ilk fazında açık ve koyu tepeler karşılaştırılır. Sürekli katsayı ve bu görüntüler oyuna girmez.

`assess.identity_scene` her iki aktarımda X=T kimlik hedefine karşı eski `geometry/evaluate.py` ve `temporal/evaluate.py` yöntemlerini kullanır. P1, 10.080 kesit, iki yönlü 18 basamak, 31 px paylı karolar, eski sekiz hareket ailesi, renk ve nötr kontrol korunur. Yeni sekiz ince desen çatal, düğüm, spiral, filiz, halkalar, ızgara, dalgalı şerit ve kama şeklindedir. Farklı yönlerle, 8×8 alt örnekle, yavaş, hızlı, ters ve duruş içeren yolda iki tarama ekseninde eşlenir. Kayıp, yeni veya çift kenar sıfır olmalı. Konum, kalınlık veya geçiş sapması 0,1 pikseli aşamaz. Nötr hata ve kanal aralığı en fazla 0,001. Yeni nötr beyaz ve siyah sıfır.

Görünürlüğü yeni açılan sekiz sentetik yüzeyde 1, 2, 3–6 ve 7+ yaşlarında her kutbun iki işaretli izleri ayrı ayrı tam sıfır olmalıdır. Önceki tekillik, geçmiş/gelecek takası, eş pencere, hareket, yüzey 2→3 ve sansürlü sönüm denetimleri korunur. Koyu yüzeyde sekiz pozlama, iki renk ve iki aktarım toplam 32 koşul, tek bağımsız ailedir. Eski 0,001 üzeri çözümsüz iz ayrıca denetlenir. Bu tanılarda kimlik işlevi başarılı olabilir. Fiziksel ışığın korunumu için gerekli karar ayrı kalır.

## Ortak tablo ve birim testleri

`assess.table` birlikte gösterilen her ölçümün model SHA-256 değerini, aile listesini, 64 piksel desteğini ve tabloda gösterilen ana hata ortalamalarını ham aile satırlarıyla karşılaştırır. Aday dosyalarını adlandırılmış eğitim dizinlerinde veya tek model klasöründe arar. Tabloya aldığı ilk beş yüzde ray2 üzerindedir. Düz ve ters iz sütunları Light32 üzerindedir. Tüm yaşların veto sayıları son iki sütundadır. Kayıtlar birleştirilmez, her satır tek aday ve tek aktarım kullanır.

```sh
"$PY" -B -m assess.table "$D/replay" "$D/runs" p01 p02 p03 p03c p03s p03d
```

İlk sınama, henüz bulunmayan eşli ölçüm modülünde durdu. Aile desteği, yürütme ve sayısal sınır kontrolleri uygulandıktan sonra 7, 8, 9 aile ve 63, 64 piksel denetimleri geçti. Tam kare ortak özellik sınaması ilk denemede eksik yürütücüyü yakaladı. Düzeltmeyle sürüm 15–21 ayrı ayrı özgün tek model çıkarımına birebir eşlendi. Üç eski ağırlığın ortak X, S32 ve G32 kayıtları ile R42’nin bilinen olumsuz iz sonucu ayrıca denetlendi. Bozuk maske, eksik aile, NaN, kaymış kenar, değiştirilmiş dizi ve +0,07 yüzey sıçraması olumsuz denetimler arasındadır.

## Birden fazla aday

Aynı tanıyı birden çok ağda çalıştırırken yalnız değişmez hesaplar bellekte paylaşılır. `assess.together` tam görüntü şekli ve baytlarıyla anahtarlanan girdilerde ortak sabit özellikleri bir kez hesaplar. Her ağın kendi katmanları ve kırpılmamış çıktısı kullanılır. İlk görüntüde her ağ özgün `pre` yoluyla birebir denetlenir. `assess.curves` her denetimin sabit altı katsayısını bir kere ölçer, geliştirmeden gelen sürekli katsayılar adaylara özgüdür. `assess.fieldcheck.batch` tam field-dev ikizlerinin ortak giriş özelliklerini paylaşır. Bu üç yardımcının tek aday eşleri yukarıdadır.

```sh
"$PY" -B -m assess.together "$D/runs" "$D/replay" p03 p03d
"$PY" -B -m assess.curves "$D/runs" "$D/replay" p03 p03d
```

Zaman ölçümünün eşdeğer toplu aracı `assess.times` aynı girdi paylaşımını kullanır. `assess.mixed` hareketli taş, karanlık metal, aydınlanan ten, bitki sınırı ve diğer ek kesişimlerde en kötü üç aileyi, Y−X hata farkını ve eşli aralığı ham satırlardan çıkarır. 64 piksel altındaki bir aile atlanınca `omitted` içindeki özgün sayı korunur. Örneğin ray2'de karanlık metal grubunda bir aile için yalnız 6 piksel vardır. Bu kesişimde sekiz aile desteği sağlanmaz.

```sh
"$PY" -B -m assess.times "$D/runs" "$D/replay" p03 p03d
"$PY" -B -m assess.mixed "$D/replay" "$D/runs" "$D/kesisim.json.gz" p03 p03d
```

## Sıralama yönü

Fiziksel hata satırlarında `contrast` ve `loss` içindeki `worst3`, aday eksi kontrol farkının en büyük üç değeridir. Yalnız `contrast` içindeki `.gain` son ekli yön satırlarında aynı sıralama g artışını gösterir. Orada en büyük düşüş `minimum` alanındadır. `fieldcheck` sonuçlarındaki kontrol eksi aday hata kazancında ise `worst3` en küçük üç değerdir. İlk field taslağında en büyük değerin etiketi en kötü diye gösteriliyor, sayısal eşikte doğru minimum kullanılıyordu. Aile satırlarından en küçük üç kazanç tekrar sıralandı ve dokuz aileli ters yön kontrolü eklendi.
