# Tenon · İlk iki geçişte renk sıçramaları

**Saçakta 2.930 olayın 2.900’ü ilk iki geçişte.** Tenon ve Filament bu 2.930 olayda hem olaylı hem de temiz görüntünün renk adımlarını birebir aynı üretti. İkisinin de temiz eşinde aynı adreslerde bir kodu aşan adım yok. Fener’de ise Filament’e göre yeni 12 olayın 12’sinde temiz Tenon da bir kodu aşıyor. Onunda iki uçta da Tenon’un temiz ve olaylı renkleri aynı.

[Ham veriyi yeniden ölçen betik](onion28.py) · [Sınamalar](test_onion28.py) · [Kayıt](evidence/onion28.json)

Güç 3,00. Fener için sekiz, saçak için 16 geliştirme koşulu. Önceki çekimlerden V3, Filament, Rivet ve Tenon alındı. Sınavlar açıldıktan sonra yapılan bu tanıda yeni aday veya görüntü üretilmedi.

## Sayım

Bir merkezin renk vektörü C = (R−G, B−G). Hareket, ardışık iki yaşın C farkı. V3’ün olaylı görüntüsünde iki bileşen de sabitken yöntemin olaylı görüntüsünde en az bir bileşenin mutlak değişimi 1 kodu aşarsa bir olay sayılır. Eşik her tabloda aynı. V3 bu koşul altında tanımı gereği sıfır olay verir. Temiz eş, örtücüler çıkarılıp ışık ve zamanlama korunduğunda yöntemin ürettiği görüntüdür.

|Grup|Yaşlar|V3 sabit|Filament|Rivet|Tenon|Filament’e göre yeni / giden|Rivet’e göre yeni / giden|
|---|---|---:|---:|---:|---:|---:|---:|
|Fener|1→2|17.948|1.018|1.018|1.018|0 / 0|0 / 0|
|Fener|2→3|19.829|334|312|308|2 / 28|2 / 6|
|Fener|3→4|21.981|298|276|276|4 / 26|4 / 4|
|Fener|4→5|23.334|200|168|170|5 / 35|5 / 3|
|Fener|5→6|28.467|210|177|174|1 / 37|1 / 4|
|Saçak|1→2|21.961|1.995|1.995|1.995|0 / 0|0 / 0|
|Saçak|2→3|64.890|1.018|914|905|0 / 113|0 / 9|
|Saçak|3→4|99.036|485|58|22|0 / 463|0 / 36|
|Saçak|4→5|86.864|345|24|4|0 / 341|0 / 20|
|Saçak|5→6|88.497|4|4|4|0 / 0|0 / 0|

İlk geçişte yöntemlerin olay adresleri de aynı. Tenon’un sonraki yaşlardaki kazancı ilk geçişe yayılmıyor. Saçaktaki 917 giderilmiş olayın 804’ü üçüncü ve dördüncü geçişte.

|Sahne veya yüzey|Filament|Rivet|Tenon|Filament’e göre yeni / giden|Tenon ilk iki geçiş|
|---|---:|---:|---:|---:|---:|
|Fener · parlama|908|854|850|1 / 59|443 / 126|
|Fener · gölge|1.152|1.097|1.096|11 / 67|575 / 182|
|Fener · koyu|1.056|1.056|1.054|10 / 12|609 / 225|
|Fener · ince çizgi|135|26|25|0 / 110|20 / 0|
|Fener · dokulu|869|869|867|2 / 4|389 / 83|
|Saçak · sıcak ön|1.937|1.515|1.477|0 / 460|984 / 479|
|Saçak · soğuk ön|1.910|1.480|1.453|0 / 457|1.011 / 426|
|Saçak · düz|214|214|202|0 / 12|155 / 39|
|Saçak · aralık|570|570|570|0 / 0|483 / 65|
|Saçak · tel|2.840|1.988|1.988|0 / 852|1.218 / 770|
|Saçak · mavi|57|57|55|0 / 2|51 / 4|
|Saçak · kırmızı|166|166|115|0 / 51|88 / 27|

Sahne ve yüzey satırları aynı olayları farklı biçimde gruplar. Birbiriyle toplanmaz.

## Tenon’un temiz eşinde ne oldu?

Aşağıdaki ilk dört sınıf, Tenon olaylarının aynı yer ve zamandaki iki temiz kontrolün hareketine göre ayrımıdır. Temiz eş için de eşik >1 kod. Son iki sütun kendi temiz eşinde >1 adım olan diğer yöntemlerin Tenon olaylarıyla kesişimi.

|Grup|Hem Tenon hem Filament|Yalnız Tenon|Yalnız Filament|İkisinde de yok|Rivet temiz|V3 temiz|
|---|---:|---:|---:|---:|---:|---:|
|Fener|644|11|1|1.290|645|555|
|Saçak|0|0|0|2.930|0|0|

- Fener’de 1.946 olayın 655’inde Tenon temiz eşinde de >1 adım görüldü. 287 olayda işaretli iki bileşenin adımı temiz eşle tam aynı. Bu 287’nin 270’inde iki uçta da renk hatası sıfır. 17’sinde hata sabit ve sıfırdan farklı.
- Fener’de yeni 12 olayın tamamı Tenon temiz eşinde de >1. Yalnız dördü Filament temizinde >1. Yeni olayların 11’i gölgede, onu koyu yüzeyde. Onunda iki uçta da renk hatası sıfır. Böyle bir adım örtücüden kalan hatayla açıklanamaz. Önceki kontrolün de hareket etmesi yeni sıçramayı geçerli saymak için yeterli değildir.
- V3’te olay rengi sabitken kendi temiz eş rengi de sabitse Fener’de 100.361 geçişe karşılık 888 Tenon olayı, saçakta 361.224 geçişe karşılık 2.930 Tenon olayı kalıyor. Bu sayım yalnız neden ayrımı içindir. Asıl sayımdan hiçbir olay çıkarılmadı.

## Girdinin hareketi ve geçici hata

Girdi rengi örtücü çekildikten sonraki gerçek RGB8 zeminden yeniden üretildi. Fener’in ışık darbeleri ve kare hızları hesaba katıldı. İki hareketin renk vektörleri arasında iç çarpım negatifse karşıt yön kaydedildi. Sıfır hareketin yönü yoktur. Karşıtlık, algısal doğruluk veya fiziksel neden kanıtı değildir.

|Grup ve yöntem|Olay|Temizinde >1|Girdi rengi değişen|Girdiye karşıt|Kendi temizine karşıt|Temiz renge dönen|
|---|---:|---:|---:|---:|---:|---:|
|Fener · Filament|2.060|652|52|28|52|1.188|
|Fener · Rivet|1.951|651|52|28|52|1.134|
|Fener · Tenon|1.946|655|49|27|51|1.131|
|Saçak · Filament|3.847|0|0|0|12|2.094|
|Saçak · Rivet|2.995|0|0|0|12|1.669|
|Saçak · Tenon|2.930|0|0|0|12|1.625|

Fener’de Tenon olaylarının 58’inde RGB girdi değişti, 49’unda renk de değişti. Girdiye karşıt 27 olayın tümü gölgede. Kendi temizine karşıt 51 olayın 15’inde temiz hareket de bir kodu aşıyor. Girdi rengi sabit olduğu halde 618 olayda temiz Tenon >1. Bu eş hareketinin sebebini ham RGB8 tek başına açıklamıyor. Saçakta kendi temizine karşıt 12 olayda temiz hareket yalnız bir kod.

Renk hatası e = C(olay) − C(temiz eş). Geçişte sıfıra dönüş, başlangıçta e ≠ 0 ve sonda e = 0 demek. Tersine geçiş hatanın başlangıcı. İki uçta da sapma varsa yön değişimi ayrıca ölçüldü.

|Tenon|Dönüş|Başlangıç|İki uçta da sıfır|İki uçta da sapma|Sapmalar karşıt|
|---|---:|---:|---:|---:|---:|
|Fener|1.131|56|270|489|173|
|Saçak|1.625|106|0|1.199|740|

Saçakta 1→2 geçişinin 691’inde, 2→3 geçişinin 45’inde sapma yönü tersine dönüyor. İlk iki geçişin ikisinde de olay bulunan 193 merkezin 193’ü üçüncü yaşta temiz renge dönüyor. Bunların 185’i tel ve 102’si ilk geçişte yön değiştirip üçüncü yaşta sıfıra dönüyor. Telin 2→3 olaylarının 742/770’i temiz renge dönüş. Fener’de iki geçişte birden yalnız dokuz merkez var.

**Deney sonucu.** Saçak için ilk iki yaştaki renk hatasını ve yön değişimini birlikte izlemek yararlı. Üçüncü yaşta doğru renge dönmeyi geciktirmek görünür bir adımı azaltırken iz bırakabilir. Fener’de örtücü olmadan oluşan renk hareketi de ayrı izlenmeli. Bu ölçüm ağın geçici iç girdisini, güven bayrağını veya shader’da seçilen dalı okumuyor.

## Tekrar

~~~sh
source /workspace/scratch/env.sh
taskset -c 3 python3 -B onion28.py
taskset -c 3 python3 -B -m unittest -v test_onion28
~~~

Betik odak dizininden çalıştırılır. /workspace/scratch altında lantern27a/run, fener27b/run, rb26d/run ve rb27a/run okunur. Ağ, GPU ve Vulkan çağrısı yoktur. Ham dosya, yöntem, adres ve önceki puanların SHA-256 özetleri kontrol edilir. Yeniden yakalanmış V3 piksel çiftleri, önceki yaş dağılımları, [Fener](evidence/assess27.json) ve [saçak](evidence/rivetsteps27.json) sayımlarıyla eşlik gerekir. --out yalnız yeni bir kayıt yolu kabul eder. Kayıtta added_cases alanı 12 yeni olayın tüm RGB8 tanıklarını taşır. Koordinat ve kareler sıfırdan, yaşlar birden başlar.
