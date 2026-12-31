# Fiziksel ışık, çevre bilgisi ve yüzey denetimleri

Tüm sahneler bu araştırma için yazılan analitik geometri ve malzeme işlemlerinden oluşur. Dış varlık, oyun içeriği veya Silver verisi kullanılmıyor. Kaynaklar araştırma ağacının lisansına tabidir. Üretici yalnız CPU ve NumPy ile tek kare üretir. Yüzey izleri için G2'nin measure2 modülü, donmuş kontroller için aynı ortamın PyTorch paketi kullanılır.

## Üç karşı örnek

`field.probe.pair(split, index, kind)` bir sözlük döndürür. index her bölümde 0–7. x ve t, doğrusal Rec.709 float32, biçimi 2×88×88×3. mat iki kez 88×88 ve 1–6 değerlerini taşıyor. mask 88×88, yalnız [32:56, 32:56] merkezidir. Her iki karede aynı 576 merkez, malzeme başına 96 merkez. Tellerin ve bitkilerin açıklıkları kendi panel gruplarında ve ayrıca gap alanında işaretli. Malzeme karşılaştırmasında emitter maskesinin dışı kullanılmalı. Işık kutularının altındaki malzeme etiketi kutunun kendisini tanımlamaz. probe.depth, alıcı yüksekliğinin ışık düzlemine uzaklığıdır.

Her iki ışık kutusunun iç sınırı |x| = 14. Merkezdeki her 5×5 girdi sabit kalır. Görülebilir değişimde bütün merkezler en çok 17 piksel yarıçapta ipucu bulur. X aynı yüzey kesişiminde ana ışığı ve gök bileşenini içerir. T, GGX mikro yüzey dağılımı, Smith örtme terimi, Schlick Fresnel ve dağınık altlıkla hesaplanan sonlu alan ışığını da içerir. Her yayıcı için dört örnekli Gauss yaklaşımı var. Dört örneğin alanı 4×80 = 320 dünya birimi karedir. Tüm görüntüler aynı sabit v/(1+v) eğrisinden geçer. Birim pozlama, jitter sıfır, hareket bulanıklığı yok.

|Çift|Kameraya görünen yüz|Alıcıya bakan yüz|Beklenen merkez|
|---|---|---|---|
|cue|İki farklı ışık|Aynı iki ışık|T değişir|
|decoy|Değişen yatay ızgaralı pano|Kapalı|T sabit|
|hidden|İki karede de sabit kapak|Değişen ışık|T değişir, tüm X sabit|

decoy karşılaştırmasında yayıcının kendi yüzü değişebilir. Alıcı T'si iki karede aynıdır. hidden çiftinde tüm X özdeş olduğundan tek kareli deterministik bir model iki çıktıyı ayırt edemez. Bu bilgi sınırı ayrı raporlanır. Böyle bir çifti öğrenilebilir örnek gibi saymak doğru olmaz.

`audit.evaluate(fn, split="dev", pad=31)` doğrusal NHWC dizisi alıp aynı biçimde döndüren fonksiyonla çalışır. Bölümler train ve dev ile sınırlı. Önce gri kimlik ve gerçek gölge, sonra üç türde sekiz aile. Her merkezde a=Y₂−Y₁, b=T₂−T₁. Hata ortalama |a−b|, kazanç toplam a·b bölü toplam b·b, enerji toplam a·a bölü toplam b·b. Sıfır payda null. ‖b‖≥0,01 olduğunda a·b<0 yanlış yön, ‖a‖<0,001 kaçırmadır. Tam sıfır b için ‖a‖>0,001 gereksiz tepkidir. Bir göstergede 64 geçerli piksel yoksa o aile o göstergenin toplu hesabına girmez. Sekiz aile tamamlanmadan güven aralığı yok. 2027 tohumu ve 4.000 aile örneklemi. İkizler bağımsız aile sayılmıyor.

Karıştırmada sıradaki ailenin kutu pikselleri alınır. Merkez ve orijinal T sabit tutulur. Bu giriş fiziksel hedef taşıyan yeni bir örnek olarak kullanılamaz. Modelin dış ipucuna bağlılığını sınar. crop_max tam kare ile merkez ve çevresinin kesilmiş görüntüdeki tahmininin en büyük farkıdır. Varsayılan çevre her tarafta 31 piksel. Yarıçapı daha büyük bir ağa bu kapsam yetmez.

## Ayrı fiziksel müdahaleler

`stage.neutral(False)` gölgesiz gri duvar ve düz pano, True seçeneği duvardan 18 birim yüksekteki örtücü. Ana ışığın yönü (1,0,1) ile orantılı olduğunda örtücü gölgesi merkeze düşer. Gölgenin gri parlaklığı 0,13, açık alanın 0,36. İki X merkezinin 5×5 komşulukları özdeştir, dış pano parlaklığı değişir. Nötr kimlik ile gerekli nötr parlaklık değişimi ayrı ölçülür.

`stage.frame(split,index,k,options)` perspektif bozulması olmayan bir 3B sahne örneği üretir. Giriş ve hedef aynı birincil ışınlarla aynı poz, geometri ve anda hesaplanır. X sabit pürüzlülük ve ana aydınlatmayı kullanır. options boşsa X=T. Tam hedeften aşağıdaki müdahaleler tek tek çıkarılırken X'in aynı kaldığı doğrulanır.

|Anahtar|Müdahale|
|---|---|
|fill|Kamera dışında karşılıklı iki duvar, her biri dört alan örneği|
|shadow|z=19 örtücü düzlemindeki gerçek ışın kesişimleri|
|tint|Ana ışığın tayfsal RGB oranı|
|contact|Taş kaideye teğet metal kürenin analitik gölgesi|
|highlight|İkinci yönlü ışık ve kendine ait gölge ışınları|
|roughness|Sabit 0,6 yerine malzemeye ve konuma bağlı GGX pürüzlülüğü|
|radiosity|İki duvar arasındaki dağınık yansımanın yüksek dereceleri|

Duvar alanı 108×48 ve mesafe 184. Merkez örnekli biçim çarpanı F = alan/(π·184²). İki yamanın ışınımları L₁ = S₁ + ρ₁FL₂ ve L₂ = S₂ + ρ₂FL₁ olarak birlikte çözülür. Sonsuz serinin kapalı çözümü doğrudan duvar teriminden ayrı ölçülür. Bu yaklaşımda duvarlar kendi içlerinde tek renkli ve görülebilir, yerel kabartma gökyüzünü veya duvarları perdelemez. Her ışın yolunu çok kez örnekleyen bir yol izleyici doğruluğu iddia edilmez. Saç, yaprak ve dikiş dokusu analitik kabartma ve renk ayrıntılarıdır. Küçük yüz şekli gerçek insan kimliği deneyi sağlamaz.

## Hareket, malzeme ve kayıt

`stage.sequence(split,index)` 128×88 boyutunda 24 kare üretir. Kamera 0–2 durur, 3–6 yavaşlar, 7–9 hızlanır, 10–12 durur ve 13–15 ters yönde ilerler. 16 karanlık, 17 sert ışık, 18 güçlü gök dolgusu, 19 mesafeye bağlı sis, 20 flaş, 21 güçlü dolaylı ışık, 22 ters geçiş ve 23 kesme. Yakın siluet kameradan bağımsız hareket eder. Ekran dönüşü ve kamera ötelemesinden yüzeyin önceki karedeki yeri çözülür. Akış güncel pikselden önceki piksele eklenen x,y uzaklığıdır. Yüzey kimliği ve UV birlikte doğrulanır. Kesirli komşularda birden çok yüzey varsa mixed doğrudur. Yüzey yaşı measure2.ages ile hesaplanır. Bu resimlerde HUD yoktur. Nesnesiz ikizde duran duvarlar, küre gölgesi ve ışıklar korunur. Sonuçta değişen bütün T pikselleri changed maskesine girer. Gerçek gölge farkı iz sayılmaz.

`detail.score(d,y,split,index)` ten ve göz/dudak, saç telleri ve açıklıklar, çözgü ve atkı, metal küre, taş çukur ve temas gölgesi, yaprak ve açıklık gruplarını ayrı ölçer. Parlak alan eşiği her karede küre T parlaklığının %95 yüzdeliği. Eşiği aşan piksellerin ağırlıksız merkezi ve eş alanlı disk çapı karşılaştırılır. Hedefte olup tahminde kaybolan parlama sıfır hata yerine missing olarak kaydedilir. Dokuda parlaklık hatasının 3×3 ortalamasından sapma ölçülür. Malzeme ortalaması altı gruba eşit ağırlık verir. Tüm görüntü ortalaması silueti de içerir.

## Ayrım ve gerçek örnekleme

24 ayrı kabartma formülü, ayrık kaynak tohumu, azimut, lamba yüksekliği ve hareket çarpanları probe.recipe içinde sabitlenmiştir. Geometri aileleri eğitimde flute ile stitch, geliştirmede screw ile wing arasındadır. Son sekiz ifade ayrılmış bölüm içindir. Birleştirilmiş üretim reçeteleri aileye özgüdür. Panel yerleşimi, malzeme denklemleri, kaide ve gölge ilkeleri ortaktır. Bu paylaşılan düzenek üzerinde genelleme farklı bir oyuna aktarım kanıtı vermez. Aynı aileye ait kesitler, ana görüntü, ikizler ve tüm kareler birlikte tutulur.

`stage.native(split,index,width,rows=16,k=0)` satır başlangıcını ve sözlüğü verir. Alanın yüksekliği 88 dünya birimi, genişliği 16/9 katı. Doğrudan 1.920×1.080 veya 2.560×1.440 yeni birincil ışın kesişimi hesaplanır. Küçük kare büyütülmez. Kaydedilen doğal örnekleme deneyinde k=0, bütün geliştirme aileleri. Tekrarda 16 yerine 13 satırlık bloklarla tüm görüntü yeniden hesaplanır. X, T, X₀, T₀ ve kimlik özetleri birebir eşleşmeli. Bu denetim üretici doğruluğu ve X hatasını ölçer. Tam karede model veya oyun başarısı göstermez. Hiçbir görüntü yazılmaz.

## Yeniden yürütme

G2 dizininden araştırma Python ortamında çalışır. Örnek yollar yeni özel sonuç dizinini belirtir.

```sh
export PYTHONPATH=s32/next:. PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m unittest field.test_field -v
python3 -m field.checks .work/field-report.json.gz
python3 -m field.native_check .work/field-native
```

İlk komut eşit ışık, değişen ışık, erişilemeyen bilgi, kapalı çözüm, katman ayrımı, siluet, eksik parlama ve örnekleme denetimleridir. İkinci komut eğitim ve geliştirme çiftlerini, geliştirme hareket dizilerini ve donmuş kontrolleri ölçer. Son komut her çözünürlük ve aileyi ayrı sayısal kayıtta tutar. NumPy ve CPU hesaplama sırası değişirse dosya özetlerinin de değişebileceği dikkate alınmalıdır.

## Ölçülen geliştirme özeti

9/9 test geçti. Eğitim ve geliştirme çiftlerinin tam tekrarları aynı. Merkezde ortalama mutlak hedef değişimi eğitimde 0,053783, geliştirmede 0,051909. Her malzeme için ‖ΔT‖≥0,01 olan piksel sayısı eğitimde en az 70, geliştirmede en az 71. Geliştirmede cue için hem S32 hem G32 merkez tepkisi ve kazancı sıfır. G32 gri kimlikte sıfır hata verirken gerçek gri gölge alanında 0,23 hata veriyor. S32'de bu değerler 0,101864 ve 0,331864.

24 karelik küçük geliştirme dizilerinde X'in T'ye ortalama mutlak hatası 0,019292, altı grubu eşit ağırlıklandırınca 0,019987. Yaş 1 için aile başına en az 709, yaş 2 için 345 karşılaştırılabilir piksel var. Dolgu kaldırıldığında ortalama mutlak hedef değişimi 0,008106, yüksek yansıma dereceleri kaldırıldığında 0,000184. Bunlar ayrı müdahaleler, toplamları doğrusal ayrıştırma sayılmaz.

|Tüm sahne ilk karede X hatası|1920×1080|2560×1440|
|---|---:|---:|
|Ten|0,018715|0,018716|
|Saç|0,008397|0,008400|
|Kumaş|0,017101|0,017100|
|Metal|0,056662|0,056667|
|Taş|0,018126|0,018127|
|Bitki|0,012218|0,012221|
|Altı gruba eşit ağırlık|0,021870|0,021872|
|Tüm pikseller|0,021292|0,021294|

Tam ekran 8×2 üretimde ve farklı blok yüksekliğiyle yeniden çizimde X, T, X₀, T₀ ve kimlik özetleri eşleşti. İki çözünürlük farklı birincil ışın örneklerine sahiptir. Ayrılmış bölüm çalıştırılmadı.
