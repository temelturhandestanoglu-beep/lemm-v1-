# Aynı yüzey gerçekten hareket ettiğinde ne değişti?

G2-M1, [ön kayıt](hareket-onkayit.md) sonrasında model seçimine dokunmadan yürütülen bir geliştirme tanısıdır. [Ham eşli satırlar](../evidence/motion2.json.gz) ve [özet](../evidence/motion2-summary.json) birlikte okunmalıdır. Karşılaştırma hedefi yalnız fiziksel sahnenin temiz T görüntüsüdür. İki geliştirme ailesi kalite kabulündeki sekiz bağımsız sahne şartını karşılamaz.

**Bulgular**

Aynı ışık altında aynı yüzey tam piksel adımlarıyla kaydığında S32'nin çıktısı hizalama sonrasında değişmedi. F de değişmedi ancak bu hedef yönünde ortalama kazancı sıfıra yakın kaldı. Görüntünün işlenmiş olması tek başına istenen iyileşmenin korunduğunu göstermez. A1'de ızgaraya göre çıktı değişti. G2-T'de yanlış hareket bilgisi, görüntü sabitken dahi değişime yol açtı.

## Düzenek

Saddle-0 ve tent-0, ray2-1 geliştirme tarifleridir. İlk anın nesnesiz gölgelendirmesinden alınan ayrı X ve T dokularında HUD ve silah yoktur. Kamera yuvarlanmasını veya tam piksel kaydırmayı hem X'e hem T'ye aynı şekilde uygularız. Dönüşmüş 80×80 ekrandaki aynı 40×40 dünya alanı ters dönüşümle çıkarılır. Bu alanda girdi ve hedefin başlangıçla bit düzeyinde eşliği zorunludur. Yalnız değerlendirme maskesi malzeme kimliğini kullanır.

Her klipte dört kare hareketsiz, dört ileri, dört geri ve sekiz kare tekrar hareketsizdir. Yatay ve düşey 1 ve 3 piksel/kare hızları, mod 4 hizalarının her birini tam bir kez ziyaret eder. Ayrı 16 hizalı kontrolde geçmiş her kare sıfırlanır. Ek dönüş dört çeyrek tur gidiş, dört çeyrek tur dönüştür. Bu, örnekleme kaynaklı farkı dışarıda tutarak ağın yön duyarlılığını ölçer. Yavaş perspektif değişimini, yeni açılan yüzeyleri ve hareket bulanıklığını temsil etmez.

## Ölçümler

|Yol|Sabit g|Öteleme g|Duruş g|Hareket enerjisi|Dik hata|Öteleme titreşimi|Dönüş titreşimi|
|---|---:|---:|---:|---:|---:|---:|---:|
|Renk|0,358214|0,358214|0,358214|0,234069|0,041219|0|0|
|A1|0,202268|0,201696|0,202268|0,076225|0,023426|0,000407|<1e−8|
|S32|0,434688|0,434688|0,434688|0,245994|0,030689|0|0,006218|
|F|−0,002298|−0,002298|−0,002298|0,001165|0,004372|0|<1e−8|
|T doğru akış|0,434688|0,434688|0,434688|0,245994|0,030689|<1e−8|0,003637|
|T yalnız renk|0,434688|0,428801|0,433989|0,240684|0,030568|0,000956|0,006660|
|T ters akış|0,434688|0,420942|0,431755|0,235844|0,030939|0,001788|0,006648|

g, hedef düzeltme doğrultusunda kazançtır. İdeal 1'dir. Enerji, hedef düzeltme enerjisine bölünür. Dik hata küçülürken g'nin sıfıra yaklaşması hedef etkinin kaybını gizleyebilir. Tabloda T doğru akış yolu s32 gövdeli G2-T'dir. Geçmişi her kare sıfırlanan G2-T, S32'yi aynı değerlerle verdi. Tek kare kolları kılavuz okumaz. G2-T yalnız renk halinde geçmişi ekran koordinatında kullanır. F bu ölçümdeki T yönüne göre zayıftır. F'nin farklı bir oyun hedefinde nasıl çalıştığı ayrı bir sınamadır.

|Malzeme|En az etkin örnek/kare|Renk g|A1 g|S32 g|F g|T doğru g|T ters g|A1 faz aralığı|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|Ten benzeri|240|1,874124|0,951928|1,136885|−0,001485|1,136885|1,147491|0,028634|
|Saç|232|0,299531|0,059633|0,308544|0,000247|0,308544|0,304097|0,002997|
|Kumaş|205|1,473670|1,235443|0,680466|−0,082452|0,680466|0,698257|0,026522|
|Metal|240|0,301659|0,178503|0,430900|−0,000222|0,430900|0,415796|0,001850|
|Taş|232|0,691787|0,332860|0,418727|−0,020396|0,418727|0,411969|0,009640|
|Bitki|219|0,461280|0,172052|0,537752|−0,025517|0,537752|0,537771|0,006342|

* Hız 1 ile 3 aynı fazları ziyaret ettiğinde A1'in genel g farkı 1e−15 altında kaldı. Buna karşın hizalanmış pikselde azami kanal farkı 0,014161 oldu. S32 ve F için hem faz aralığı hem azami öteleme farkı 0 çıktı. A1'in eski sabit/hareketli grup farkını tek başına hızla açıklayamayız.
* Doğru akışlı G2-T'de genel hız farkının en büyüğü 1,68e−8, yön farkı 1,46e−8 altındaydı. Ters akışta bunlar 0,019688 ve 0,068858'e yükseldi. Bu bozuk kılavuz karşı örneği model üstünlüğü için taban alınmadı.
* X dizisi sabitken yalnız sahte bir piksellik yatay akış vermek G2-T'de en çok 0,055838 kanal farkı oluşturdu. En büyük fark metaldeydi. Yalnız derinliği değiştirmekle en fazla 2,09e−7 görüldü. S32, F, A1 ve renk için iki fark da sıfırdı.
* Dönüşte S32'nin doku yönü değişimine duyarlılığı görülüyor. G2-T doğru akışla titreşimi azalttı. Duruşun ilk karesinde tüm hareket yollarındaki en yüksek fark 0,012703, son karesinde 0,0000307. 0,001 üstünde son kare doğru akışta 3, ters akışta 5. Bunlar önceki sabit duruma göre kalan farklardır. Nesne izi ve yüzey yaşı ölçümü ayrı tutulur.

## Yeniden üretim

G2 dizininde kurulu Python ortamıyla yeni ve boş bir çıktı yolu seçilir.

```bash
python -m unittest discover -s tests -p test_motion2.py -v
python motion2.py .work/hareket-tekrar
```

İlk testte modül eksikti. Uygulamadan sonra doğru geri izdüşüm, yönlere göre faz dengesi, bilinen kazanç ve titreşim ile boş payda kontrollerini içeren üç test geçti. Çalışma tek iş parçacığındadır.

Ham JSON dizilimi aile → yöntem → segments, phase, decay veya constant → klip/hiza → malzemedir. `n` piksel-kare, `coverage` aynı zaman aralığındaki 40² alanın oranı, `effect_n` etkin sayı, `target_norm2` kazanç paydasıdır. `flicker_n` dahil edilen zamansal fark sayısıdır. `protect` için sayı n−effect_n. Doku, hizalanmış parlaklık hatasından 3×3 yerel ortalamasının çıkarılmasının mutlak ortalamasıdır. Materyal seçimi merkez piksele uygulanır. `constant` iki kılavuz denemesi için aynı sabit görüntünün sekiz sunumundaki azami kanal farkını içerir. `phase` anahtarındaki ilk rakam x, ikinci rakam y ötelemesidir. Özetler önce hareket ve yön dilimlerine, sonra ailelere eşit ağırlık verir. Tepe, faz aralığı ve sönme için en kötü aile, örnek sayısı için en küçük destek korunur. Aynı ailenin varyantları bağımsız tekrar olarak sayılmaz.
