# Tenon · Hareket, fren ve kakma adaları

**İlk geçişte 3.258 olayın hiçbiri giderilmedi.** Filament, Rivet ve Tenon aynı adreslerde eşiği aşıyor. Bunların 2.610’u kakmanın şeritler arasındaki koyu zemininde. İlk geçişte en yüksek sayı alt/inlay/counter koşulunda 1.286 / 3.810. En yüksek oran alt/inlay/brake koşulunda 711 / 1.848, yani %38,47.

[Kayıt](evidence/brake28.json) · [Betik](brake28.py) · [Sınamalar](test_brake28.py) · [Sahne](PHASEVEIL.md) · [Önceki ayrım](ONION28.md)

“Kamera” adıyla anılan bu 12 geliştirme koşulunda **kamera ve zemin sabit**. Hareket eden iki örtücü levha. counter sırasında öndeki levha kare başına (+23,+4), arkadaki (−24,−3) piksel ilerliyor. brake sırasında düşey hareket ağırlıklı. Uzak levha beşinci, yakın levha altıncı karede son konumuna varıyor. İki düzende de 6→7 ve sonraki geçişlerde iki levha da sabit. Gerçek kamera kaydırmasında ne olacağı bu kayıttan bilinemez.

## 12 koşul

Renk vektörü (R−G, B−G). V3’ün olaylı renk vektörü ardışık iki yaşta aynıyken yöntemde iki değişimden en az birinin mutlak değeri bir kodu aşıyorsa bir olay sayıldı. İlk sütunlar beş geçiş toplamı. Son sütun her iki karesi de duruşta olan olaylar.

|Ağ|Yüzey|Hareket|Filament|Rivet|Tenon|İlk geçiş / V3 sabit|Duruş|
|---|---|---|---:|---:|---:|---:|---:|
|base|Basamak|Karşı|39|39|39|24 / 7.171|13|
|base|Basamak|Fren|10|10|10|4 / 3.807|6|
|base|Tel|Karşı|72|72|72|58 / 3.437|28|
|base|Tel|Fren|29|26|25|22 / 1.493|9|
|base|Kakma|Karşı|890|890|883|436 / 3.523|526|
|base|Kakma|Fren|417|417|417|207 / 1.825|212|
|alt|Basamak|Karşı|319|319|319|288 / 5.428|47|
|alt|Basamak|Fren|94|94|94|83 / 2.585|14|
|alt|Tel|Karşı|128|110|105|89 / 2.472|34|
|alt|Tel|Fren|109|68|65|50 / 973|23|
|alt|Kakma|Karşı|2.353|2.353|2.342|1.286 / 3.810|1.359|
|alt|Kakma|Fren|1.021|1.021|1.021|711 / 1.848|318|

Tenon beş geçişte toplam 5.392 olay verdi. Filament’in 5.481 olayından 90’ı gitti, biri eklendi. Rivet’in 5.419 olayından 28’i gitti, biri eklendi. İkisine göre de yeni olan tek olay alt/inlay/counter içinde (191,152) noktasında 6→7. karelerde. Tenon RGB (12,86,174) değerinden (11,87,174) değerine geçti. Tek tek kanallar birer kod değişirken R−G iki kod düştü.

|Yörünge ve yöntem|1→2|2→3|3→4|4→5|5→6|
|---|---:|---:|---:|---:|---:|
|Karşı · Filament|2.181|1.379|213|19|9|
|Karşı · Rivet|2.181|1.378|208|12|4|
|Karşı · Tenon|2.181|1.372|193|10|4|
|Fren · Filament|1.077|500|69|0|34|
|Fren · Rivet|1.077|493|62|0|4|
|Fren · Tenon|1.077|493|62|0|0|

Yaş, her merkezin son açılmasından itibaren sayılır. Duruş sırasında karşı hareket grubunda 121.485 sabit V3 geçişinin 2.007’sinde, fren grubunda 37.419’un 582’sinde olay kaldı. İki grupta da en fazla olay 6→7. fiziksel karelerde, sırasıyla 1.298 ve 442. 9→10 ve 10→11. karelerde olay kalmadı.

## En belirgin ayrım çizgi komşuluğunda

Kakmada yalnız zemin merkezleri için dört yatay ve düşey komşuyu sınıflandırdık. Payda o sınıfta V3’ün renginin sabit kaldığı geçiş sayısı. Bu geometride zemin noktalarının yalnız bir çizgi komşusu olması veya iki komşunun ayrı renklerde olması gözlenmedi.

|Kakmadaki konum|V3 sabit|Tenon|1→2|2→3|Duruş|
|---|---:|---:|---:|---:|---:|
|Ada içi, çizgi komşusu yok|38.059|1.237|1.103|134|139|
|Zemin, iki sıcak komşu|3.099|1.371|629|595|883|
|Zemin, iki soğuk komşu|3.683|1.868|800|963|1.291|
|Zemin, en az üç çizgi komşusu|674|126|78|43|78|
|Sıcak çizgi|5.624|34|23|10|14|
|Soğuk çizgi|5.403|27|7|14|10|
|İki çizginin kesişimi|999|0|0|0|0|

İki renkli komşusu olan zemindeki oran %47,76. Ada içinde %3,25. İki komşulu 3.239 olayın 2.174’ü duruş sırasında. Alt ağda ada içi de ilk geçiş için ayrıca izlenmeli. Basamak yüzeyinde 462 olayın 95’i alçak, 78’i kenar, 289’u yüksek kesimde. Tel yüzeyinde 267 olayın 205’i zeminde, 10’u telde, 50’si şeritte, ikisi kesişimde.

## Temiz eş ve kötü alanlar

Tenon olaylarının 5.392’sinde de kendi örtücüsüz eşinin rengi sabit. 4.974’ünde V3’ün RGB’si de üç kanalda sabit. Olaylı görüntüden örtücüsüz eş çıkarıldığında kalan renk sapması 1.069 kez sıfıra döndü, 174 kez sıfırdan başladı ve 4.149 kez iki uçta da sıfırdan farklıydı. Bu son grupta 1.898 kez iki sapmanın iç çarpımı negatif. Fiziksel giriş bütün bu geçişlerde aynı. Ham baytlar iç güven değerini veya shader dalını göstermiyor.

|5×5 ölçüsü|Koşul|Merkez|Kare / yaş|Sonuç|
|---|---|---|---|---|
|Bir geçişte en çok olay|alt/step/counter|(182,135)|6 / 2|25 / 25|
|Beş geçişte en çok olay|alt/inlay/counter|(180,95)|İlk açık kare 5|29 / 125|
|En yüksek dalgalanma hatası|alt/inlay/counter|(158,99)|5 / 2|5.605|
|V3’e göre en büyük dalgalanma artışı|base/inlay/counter|(158,99)|5 / 2|402 → 4.481|
|V3’e göre en büyük renk hatası artışı|alt/inlay/counter|(176,113)|5 / 1|1.245 → 3.723|
|V3’e göre en büyük mutlak iz artışı|alt/inlay/brake|(168,190)|1 / 1|129 → 194|

Tek geçişte 25 olay alt/inlay/counter (146,82) ve alt/inlay/brake (198,102) için de görülüyor. Yalnız aynı açılma zamanındaki 25 tam merkez kullanıldı. Dalgalanma, işaretli RGB eş farkındaki değişimin kare toplamı. Renk, aynı eş farkının iki renk bileşeninin kare toplamı. İz, üç kanaldaki mutlak eş farkı toplamı. Bu yerel sayılar normalleştirilmedi.

## Tekrar

~~~sh
source /workspace/scratch/env.sh
taskset -c 4 python3 -B brake28.py
taskset -c 4 python3 -B -m unittest -v test_brake28
~~~

Betik odak dizininden /workspace/scratch altındaki cam26e/run ve cam27a/run kayıtlarını okur. Varsayılan çağrı ham RGB8 üzerinden kanıtı karşılaştırır. --out yalnız yeni yol kabul eder. İki arşivin V3, Echo ve Cadence kontrolleri eşleşti. SHA-256 özetleri, adresler, maskeler, koşul başına beş geçiş ve altı yaş toplamları, tepe ve V3 farkı konumları doğrulandı. Vulkan çalıştırılmadı.
