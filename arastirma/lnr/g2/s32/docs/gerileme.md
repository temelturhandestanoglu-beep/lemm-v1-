# Bilinen sekiz ray2 ailesinde gerileme

**Koruma sağlanamadı.** Eski G2'de görülen 8 aile, 8×24 kare, 48×48 doğrusal FP32. Tekrar üretimde manifest ve dizi özetleri doğrulandı. X, A1, eski refit ve pixel, F ve S32'nin arşivdeki ortak ölçülerinde en büyük fark sıfır. Eski refit, A1 topolojisinin ray2 üzerinde yeniden eğitimidir. Yeni katalogdaki modeller aynı veriyi gördü. Bu karşılaştırma yeni kör sonuca veya oyun kalitesine kanıt oluşturmaz.

`PYTHONPATH=s32:. python3 s32/regression32.py .work/scene2/.work/exam .work/yeni-gerileme.json.gz` komutu G2 dizininden çalışır. `regression32.run(folder, names=None)` aynı sözlüğü döndürür. Yalnız eski kayıtla eşleşen klasör kabul edilir. `--names g32 e32 u32` alt kümesini seçmek de mümkün. [Ölçüler](../evidence/regression32.json.gz) model SHA-256'larını, dizi değerlerini, geçerli sayıları, aile ortalamalarını, kuyrukları, etki yönü ve enerjisini içerir. Her dizide en az 64 piksel, aile başına eşit ağırlık, 2027 ile 4.000 eşli yeniden örnek ve %95 aralık kullanıldı. `improved` yalnız ortalama kazancın alt sınırını, `safe` yalnız en kötü aile farkını ifade eder. İkisi de tek başına kabul sağlamaz. Siyah kayması işaretli. Ek kırpma kanalların oranıdır. Tüm tablolar açıkça belirtilmedikçe doğrusal hatadır.

## Işık, doku ve gölge

İlk sütunlar 427.080 HUD dışı pikselin geldiği aileler için. Gölge, T parlaklığı 0,2 altındaki parlaklık hatasıdır. Siyah kayması T parlaklığı 0,05 altındaki Y−T ortalamasıdır. Son sütun yalnız sarmal ailedir.

|Model|RGB MAE|Doku|Gradyan|Renk|Gölge|Siyah kayması|Ek kırpma|Sarmal|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|X|0,05017|0,01929|0,02479|0,01256|0,02217|-0,00239|0,00000|0,04004|
|A1|0,04384|0,01893|0,02462|0,01076|0,02458|-0,00120|0,00171|0,03608|
|refit|0,03657|0,01760|0,02271|0,00968|0,02091|0,01112|0,00119|0,03335|
|pixel|0,03762|0,01799|0,02307|0,00979|0,02195|0,01997|0,00123|0,03661|
|F|0,05172|0,02131|0,02823|0,01379|0,02328|0,00221|0,00000|0,04232|
|s32|0,03393|0,01826|0,02388|0,00970|0,02019|0,00918|0,00334|0,03492|
|n32|0,03399|0,01870|0,02469|0,00912|0,02020|0,01594|0,00230|0,03609|
|l32|0,05034|0,02058|0,02674|0,01264|0,02297|0,00929|0,00000|0,04286|
|fresh|0,05094|0,02084|0,02712|0,01268|0,02332|0,00492|0,00082|0,04329|
|p32|0,05007|0,01961|0,02535|0,01258|0,02265|0,00173|0,00005|0,04037|
|pruned|0,04969|0,01967|0,02544|0,01257|0,02248|0,00284|0,00007|0,04053|
|student8|0,04983|0,01960|0,02533|0,01258|0,02247|0,00208|0,00005|0,04044|
|g32|0,04954|0,01936|0,02504|0,01256|0,02166|0,00270|0,00002|0,04023|
|e32|0,04967|0,01932|0,02494|0,01263|0,02147|0,00184|0,00000|0,04008|
|u32|0,04972|0,02035|0,02641|0,01263|0,02258|0,00836|0,00000|0,04229|

S32'nin eski refit üzerindeki ortalama MAE kazancı 0,002645 [0,000968, 0,004239]. En kötü **fark** sarmalda 0,001568 kayıp. Bu, 0,001 koruma sınırını aşar. En yüksek mutlak hata merdivendedir. Doku hatası refit'e göre 0,000661 [0,000380, 0,000918] artıyor. Renk hatası farkı +0,000020 [−0,000130, 0,000151]. G32, E32 ve U32'nin refit'e göre ortalama RGB kayıpları 0,012970, 0,013099 ve 0,013146. Bu üçünde en kötü fark tonozda.

## Sarmal hatasının dağılımı

53.385 geçerli pikselde her grubun RGB mutlak hata toplamını tüm geçerli piksel sayısına böldük. Aşağıdaki değerler model eksi refit. Pozitif değer kötüleşme. Farklı ayrımlar aynı pikselleri içerebilir.

- S32 için taş +0,000732, metal +0,000620, hareketli nesne ve silah +0,000299, ten +0,000226. Saç, kumaş ve bitkinin toplamı −0,000310. G32'de metal +0,004114, taş +0,001791. E32'de +0,004106 ve +0,001754. U32'de +0,004463 ve +0,002211.
- X parlaklığı en az 0,2 olan 18.070 piksel S32'de +0,001580, G32'de +0,008565 katkı yapıyor. S32'de orta tonlar +0,000182, karanlık bölgeler −0,000194. Beş ışık yönünden en az biri hareketli örtücüyle kesişiyorsa S32 arka plan katkısı −0,000240, diğer arka plan +0,001509. Bu ayrım bütün gölge kaynaklarını sınıflamaz.
- Kabartmada merkezden uzaklık 0,2'yi aşarken |sin(12r + 2θ)| < 0,25 bandı için S32 farkı −0,000098. Bandın dışı +0,001367. Hatayı yalnız kıvrımların tepe ve diplerine yükleyemiyoruz.
- S32'de 3–6 yavaş hareket +0,000170, 7–8 dönüş +0,000134, 9–10 duruş +0,000087, 11–13 geri dönüş +0,000192, 14–16 ve 18 yeniden aydınlanma +0,000239, 19 duman +0,000303. Olay bölümleri farklı uzunlukta. Nedensellik çıkarılamaz.

## Malzeme ve hareket

Ten, saç, kumaş, metal, taş ve bitki sentetik malzeme panelleridir. Sabit ve hareketli grupları aynı yüzeyde 0,05 piksel hız eşiğiyle ayrıldı. Yeni grup görünürlük yaşı bir veya iki olan pikseldir.

|Model|Ten|Saç|Kumaş|Metal|Taş|Bitki|Sabit|Hareketli|Yeni|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|X|0,03226|0,04125|0,01420|0,17209|0,04409|0,02601|0,06841|0,04051|0,05257|
|A1|0,01945|0,03724|0,02448|0,13475|0,02737|0,02216|0,05190|0,03896|0,05062|
|refit|0,01900|0,03095|0,01273|0,12608|0,02282|0,01792|0,04742|0,03033|0,04841|
|pixel|0,02326|0,02856|0,01243|0,12936|0,02306|0,01812|0,04928|0,03060|0,04991|
|F|0,03361|0,04221|0,01644|0,17259|0,04550|0,02757|0,06968|0,04148|0,05423|
|s32|0,01947|0,02878|0,01239|0,11123|0,02431|0,01786|0,04457|0,02749|0,04720|
|n32|0,02066|0,02781|0,01109|0,11332|0,02406|0,01830|0,04511|0,02698|0,04814|
|l32|0,03347|0,03935|0,01633|0,17276|0,04392|0,02403|0,06902|0,04041|0,05306|
|fresh|0,03329|0,04074|0,01698|0,17236|0,04435|0,02523|0,06934|0,04118|0,05261|
|p32|0,03252|0,04094|0,01403|0,17153|0,04401|0,02514|0,06847|0,04017|0,05325|
|pruned|0,03247|0,04053|0,01327|0,17097|0,04371|0,02470|0,06812|0,03976|0,05281|
|student8|0,03255|0,04082|0,01334|0,17137|0,04389|0,02481|0,06830|0,03991|0,05292|
|g32|0,03243|0,04086|0,01275|0,17200|0,04351|0,02340|0,06808|0,03961|0,05250|
|e32|0,03216|0,04072|0,01402|0,17206|0,04374|0,02362|0,06814|0,03979|0,05248|
|u32|0,03280|0,03885|0,01562|0,17206|0,04267|0,02367|0,06829|0,03983|0,05291|

S32'nin refit'e göre ortalama avantajının önemli bölümü metaldeki düşük hatadan geliyor. Taşta +0,00149 kayıp var. G32'de sabit ve hareketli bölgelerdeki hata X'e yakın. Hareketli bölgede düşük iz tek başına hedef aydınlatmaya ulaşıldığını göstermez.

## İz ve zaman

Örtücüsüz ikizle karşılaştırılan yüzey yaşları 1, 2, 3–6 ve 7+ için destek sırasıyla 3.124, 6.413, 31.955 ve 29.938 piksel. İz ve ters iz eski renk doğrultusundaki etkidir. Yüzey yaşı 2→3 geçişi 6.912, karanlık titreşimi 22.238 destekli piksele dayanır. İz alanı, p95, uzun yaşlar ve sönüm sansürü dosyada. Kılavuzlar yalnız ölçümde kullanıldı.

|Model|İz 1|Ters 1|İz 2|Ters 2|Sıçrama|Karanlık titreşimi|
|---|---:|---:|---:|---:|---:|---:|
|X|0,00000|0,00000|0,00000|0,00000|0,04268|0,00683|
|A1|0,00288|0,00012|0,00011|0,00007|0,04549|0,00659|
|refit|0,00311|0,00056|0,00010|0,00008|0,04505|0,00662|
|pixel|0,00000|0,00000|0,00000|0,00000|0,04399|0,00646|
|F|0,00917|0,00038|0,00011|0,00011|0,04211|0,00893|
|s32|0,00924|0,00439|0,00072|0,00030|0,04773|0,00803|
|n32|0,01120|0,00523|0,00078|0,00054|0,04892|0,00951|
|l32|0,00212|0,00069|0,00002|0,00025|0,04247|0,00900|
|fresh|0,00161|0,00195|0,00009|0,00038|0,04223|0,00879|
|p32|0,00372|0,00064|0,00007|0,00011|0,04261|0,00839|
|pruned|0,00378|0,00115|0,00008|0,00013|0,04240|0,00868|
|student8|0,00374|0,00096|0,00007|0,00013|0,04256|0,00838|
|g32|0,00074|0,00047|0,00004|0,00004|0,04275|0,00745|
|e32|0,00038|0,00030|0,00002|0,00003|0,04275|0,00718|
|u32|0,00212|0,00060|0,00002|0,00023|0,04252|0,00861|

## Yerel ışın yoğunluğu denetimi

Aşağıdaki bağımsız geliştirme tanısında Light32'nin sekiz geliştirme ailesinde ilk karede ten cismi ve sahne merkezi çevresine yeni ışın atıldı. Yatay 96 dünya birimi için 1.920 veya 2.560 örnek aralığı. Her 96×64 kesitte sekiz piksellik çevre atılarak 80×48 kaldı. Kesitler aynı ailede birlikte ağırlıklandırılır. Tam ekran, oyun veya zaman ölçüsü yok. Eski ray2 görüntüleri büyütülmedi.

|Model|1920 MAE|1920 doku|2560 MAE|2560 doku|
|---|---:|---:|---:|---:|
|X|0,02259|0,00227|0,02251|0,00214|
|A1|0,04554|0,00255|0,04314|0,00233|
|refit|0,05604|0,00268|0,05298|0,00244|
|pixel|0,05460|0,00247|0,05180|0,00227|
|F|0,02245|0,00213|0,02238|0,00202|
|s32|0,08890|0,00289|0,08402|0,00263|
|n32|0,08732|0,00303|0,08268|0,00275|
|l32|0,02208|0,00222|0,02205|0,00211|
|fresh|0,02217|0,00215|0,02209|0,00206|
|p32|0,02246|0,00225|0,02239|0,00213|
|pruned|0,02249|0,00224|0,02240|0,00212|
|student8|0,02249|0,00224|0,02242|0,00211|
|g32|0,02229|0,00227|0,02222|0,00214|
|e32|0,02240|0,00228|0,02233|0,00214|
|u32|0,02213|0,00222|0,02205|0,00211|

G32'nin X'e göre RGB kazancı 1.920'de 0,000301 [0,000151, 0,000465], 2.560'ta 0,000294 [0,000154, 0,000445]. En küçük aile kazancı sırasıyla 0,000032 ve 0,000004. E32 alt sınırları 0,00009964 ile 0,00009073. U32'de iki aralık da sıfırı içeriyor. Kesitlerdeki sınırlı sonuç, eski alan gerilemesini gidermez.
