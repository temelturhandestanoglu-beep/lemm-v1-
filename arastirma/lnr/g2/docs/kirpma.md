# G2-F ve 8 bit sınır kodları

**Varyant elendi.** Sekiz geliştirme bölümünün yedisinde kırpma azaldı, birinde değişmedi. Özgün G2-F'ye göre 490 daha az kanal örneği sınırda kaldı. Ortalama RGB hatası ve doku hatası çok az düştü. Kırpma kazancının %95 alt sınırı 0,00007039 oldu ve gereken 0,0001'i geçmedi. On iki katsayılı renk dönüşümüyle karşılaştırmada en kötü bölümdeki kırpma farkı da sınırı aştı.

## Deney

[Ön kayıt](kirpma-on-kayit.md) eğitim öncesinde yazıldı. [Neverball eşlerinde](aa-veri.md) 16 eğitim bölümünün 48 karesi ve 8 geliştirme bölümünün 24 karesi kullanıldı. Her girdi özgün 320×180 RGB8 oyun görüntüsü, T ise aynı durumdan çizilmiş 640×360 görüntünün lineer RGB uzayında 2×2 ortalamasıdır. Girdiler ve hedefler özgün eğitim özetleriyle karşılaştırıldı. T tekrarında kod farkı sıfırdı. Ölçüm, bu kayıtlı girdilerden çevrimdışı yeniden oynatmadır. Aday özel oyun kopyasına yüklenmedi. Yeni canlı GPU, sunum veya hız ölçümü yapılmadı.

Her kanalda X merkez, A dört komşunun ortalaması, g öğrenilmiş ham değer olsun. G2-F, g'yi [0,1] aralığına sınırlar ve X'ten A'ya bu oranda ilerler. Aynı 41 parametreli ağ iki kolda da **değişmeden** çalıştı. Aşağıdaki koşullar birlikte sağlanırsa eğitime bir ceza eklendi.

- X uçta olmalı ve T kesinlikle 0 ile 1 arasında kalmalı.
- X=0 ise m, 0,51 sRGB8 kodundan doğrusal uzaya geçilerek elde edilir. X=1 ise m, 254,49 kodunun doğrusal karşılığının 1'e uzaklığıdır.
- |A−X| en az m olmalı. Bu durumda ceza max(0, m−|A−X|g) olur. Ham g kullanımı, sıfıra sınırlanmış bir ağırlığa eğitim sinyali verebilir.

Diğer kanallarda ceza sıfırdır. Tüm örnekler üzerinden ortalanan cezanın katsayısı denetimde 0, tek varyantta 2 oldu. Her iki eğitimde aynı 391 başlangıcı, Adam, 0,003 öğrenme hızı, norm sınırı 1 ve 400 adımda 4×24×24 aynı kırpmalar kullanıldı. Her 40 adımda doğrusal geliştirme MAE en düşüğü seçildi. Son değerlendirmede bütün yöntemlerin çıktısı sRGB8'e yuvarlandı ve doğrusal RGB'ye açıldı. T'nin hassasiyeti korundu.

Kırpma koşulunu sağlayan 14.017 eğitim kanal örneği vardı. Eğitimdeki 400 partinin giriş ve hedef özeti iki kolda aynı çıktı. Sıfır katsayılı tekrar özgün G2-F'nin başlangıç, son ve seçili ağırlıklarını birebir üretti. İki kolda da 400. adım seçildi. Seçimde kullanılan yuvarlanmamış MAE denetimde 0,00429345, varyantta 0,00429482 idi. **Yuvarlama kazancın işaretini değiştirdi.** Aradaki fark küçük ve tek başına üstünlük kanıtı değil.

## Aynı karelerin RGB8 karşılaştırması

Her düzeyde üç kare, ardından sekiz düzey eşit ağırlıklı. Doku, parlaklık hatasından 3×3 ortalaması çıkarıldıktan sonra kalan mutlak hatadır. Kırpma, T kesinlikle 0 ile 1 arasındayken çıktı kodu 0 ya da 255 kalan kanalların tüm kanallara oranıdır. Bu ölçü X'ten miras kalan uç değerleri de sayar.

|Yöntem|MAE|Doku|Kırpma|En yüksek MAE|En yüksek doku|En yüksek kırpma|
|---|---:|---:|---:|---:|---:|---:|
|Ham X|0,00451966|0,00472914|0,00555290|0,01035770|0,01052258|0,00872106|
|12 katsayılı renk|0,00528308|0,00473126|0,00216508|0,01097749|0,01047913|0,00539159|
|Oyun refit 391|0,00452719|0,00472896|0,00529225|0,01037253|0,01052081|0,00875000|
|Oyun tek piksel 391|0,00452933|0,00472920|0,00550661|0,01038780|0,01052271|0,00935764|
|Komşulara %25 karışım|0,00529201|0,00481120|0,00185306|0,01076562|0,00934391|0,00335069|
|Klasik keskinleştirme|0,01601671|0,00585657|0,05448399|0,02446168|0,01222013|0,19758295|
|G2-F 391|0,00430314|0,00435495|0,00360725|0,00912284|0,00902066|0,00606096|
|Ek ceza|0,00430234|0,00434439|0,00348910|0,00911796|0,00900123|0,00585648|

En yüksek MAE klasik yöntemde accordian, diğerlerinde airways bölümünde görüldü. En yüksek doku hatası tüm yöntemlerde airways bölümündeydi. En yüksek kırpma iki F kolunda easy, komşu karışımında accordian, klasik yöntemde climb ve diğerlerinde airways bölümündeydi.

|Bölüm|Varyant MAE|Varyant doku|Varyant kırpma|F'ye göre değişen kırpma sayısı|Kaçınılmaz oran|
|---|---:|---:|---:|---:|---:|
|easy|0,00628869|0,00664085|0,00585648|−106|0,00074460|
|accordian|0,00638547|0,00636967|0,00541474|−62|0,00073881|
|airways|0,00911796|0,00900123|0,00459684|−70|0,00126736|
|01|0,00136371|0,00176947|0,00076582|−16|0,00002894|
|atrium|0,00403234|0,00412416|0,00413580|−79|0,00064815|
|climb|0,00277070|0,00243803|0,00360147|−62|0,00194637|
|03_stepsramps|0,00102312|0,00135180|0,00138310|−95|0|
|bigtube|0,00343673|0,00305993|0,00215856|0|0,00101273|

Toplam 4.147.200 kanal konumundan özgün F'de 14.960, varyantta 14.470 tanesi ölçüye girdi. Siyah kodlar 2.512'den 2.235'e, beyazlar 12.448'den 12.235'e indi. İki modelde de X'in iç koddaki bir kanalını uç koda çeviren hata görülmedi. Renk dönüşümünde bu sayı 1.730, oyun refit'te 1.389 oldu.

Merkez X ve komşu ortalaması A aynı uç koda yuvarlanıyorsa aralarındaki her karışım bu kodda kalır. T iç değerdeyken böyle 3.311 konum vardı. Dolayısıyla bu mimarinin mevcut örneklerdeki kırpma alt sınırı 0,00079837. Geri kalanların hepsinin tek ortak ağırlık kümesiyle düzelebileceği sonucuna varılamaz.

## Eşikler ve risk

2027 tohumuyla 4.000 eşli bölüm örneklemesi yapıldı. Kazanç, karşılaştırma değeri eksi varyant değeridir.

- Özgün F'ye göre ortalama kırpma kazancı 0,00011815, %95 aralığı [0,00007039, 0,00016107]. Ortalama MAE kazancı 0,00000080, aralığı [−0,00000288, 0,00000465]. Doku kazancı 0,00001056, aralığı [0,00000516, 0,00001544]. F'ye göre en büyük MAE ve doku kayıpları climb'da 0,00000503 ve 0,00000371.
- Oyun refit'e göre kırpma kazancı 0,00180314, aralığı [0,00114556, 0,00262299]. Ancak MAE kazancının alt sınırı 0,00005359. Ham X ve oyun tek piksel denetiminde de MAE kazancı alt sınırları 0,0001'in altında.
- Renk dönüşümüne göre ortalama kırpma 0,00132403 daha yüksek. En büyük eşli gerileme easy'de 0,00371914 oldu. Aynı bölümde %25 komşu karışımına göre kayıp 0,00319830 oldu. Her ikisi de 0,001 sınırını aştı.

Bu küçük farkların farklı donanımdaki yarım kod yuvarlamalarına ve yeni bölümlere taşınacağı bilinmiyor. Sekiz geliştirme düzeyi aynı oyundan ve model seçimi için de kullanıldı. Kör oyuna ve fiziksel ana sınava erişilmedi. Ek katsayı veya tohum denenmedi. Aday terfi ettirilmedi.

## Yeniden üretim

`g2` içinden, aynı yerel eğitim ve geliştirme kayıtları hazırken yeni bir çıktı dizini seçin.

```sh
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 nice -n 10 python clip2.py .work/scene2/.work/trainAA .work/scene2/.work/target05 .work/yeni-kirpma
```

[Ölçüm kaydı](../evidence/kirpma.json.gz) her yöntemin bölüm değerlerini, eşli aralıkları, seçim eğrilerini ve kimlikleri içerir. Varyantın SHA-256 kimliği `2f0f4a7c5fd75f29703eadd21ee7cf47b93517d32c985596d497981a49bc29cf`. Ağırlıklar, devam dosyaları ve oyun pikselleri yerel kaldı.
