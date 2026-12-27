# Echo · Eski uçlarda kazanç ve kalan renk sıçramaları

**Echo, Witness’ın en çok hareket kaybettiği 12 Phaseveil pikselinde ve 12 yamada da hatayı düşürdü.** En büyük kalan 5×5 kayıp renkli çaprazlarda. Bu zemindeki 4.889 renk sıçramasının 3.646’sında renk eşitliği şartı komşudan aktarımı zaten kapatıyor. Bu merkezlerde tüm yaşların RGB8 çıktısı Variance ile birebir aynı. Kalan sorunu araştırmak için ilk bakılacak yer [Variance düzeltmesinin](PAIRWEIGHT-PLAN.md) bu merkezlerdeki etkisi.

[İnceleme](echoregret26.py) yalnız [eski sekiz](evidence/local26_old.json) ve [Phaseveil’deki on iki](evidence/local26_camera.json) geliştirme koşulunun kayıtlarını okur. Güç 3,00. İki vekil ağ aynı konumları kullanır. Yeni kare üretilmedi. [Ayrıntılı kayıt](evidence/echoregret26.json) piksel, yama, yaş, yuva ve karşılaştırmaları ayrı saklar. Sonuçlar yeni sahnelere ilişkin bir başarı ölçüsü sunmaz.

## Eski en kötü koordinatta ne oldu?

Her koşulda Witness − V3 farkının en büyük olduğu piksel ve yama [önceki Phaseveil](evidence/phaseveil25_score.json) veya [Reach](evidence/reach25stats.json) kaydından alındı. Aynı açılış, konum, yaş ve referans ile yeniden toplandı. Hareket enerjisi, olaylı ve olaysız gösterim farkının iki yaş arasındaki RGB değişiminin kareleri toplamı. Yamadaki 25 merkez aynı karede açılmış olmalı. Tablodaki ilk iki çift sütun V3’ten farkı, son sütun Echo’nun koşulun tamamındaki en yüksek 5×5 farkını gösterir. Birim kod².

|Ağ / zemin / hareket|Eski pikselde Witness → Echo|Eski 5×5’te Witness → Echo|Echo 5×5 üst ucu|
|---|---:|---:|---:|
|A düz 30|3 → 3|50 → 50|50|
|A karanlık ışık|167 → 167|623 → 623|623|
|A düz 60|2 → 2|16 → 16|16|
|A karanlık 30|27 → 27|82 → 82|82|
|B düz 30|4 → 4|48 → 31|47|
|B karanlık ışık|49 → 49|534 → 534|534|
|B düz 60|4 → 4|15 → 16|25|
|B karanlık 30|27 → 27|146 → 146|146|
|A basamak zıt|446 → 0|860 → 1|68|
|A basamak fren|395 → 0|396 → 2|25|
|A tel zıt|899 → −1|11.563 → 0|899|
|A tel fren|899 → −1|10.045 → 6|528|
|A çapraz zıt|746 → −1|5.936 → −14|3.848|
|A çapraz fren|792 → 0|4.863 → −40|460|
|B basamak zıt|430 → 1|480 → 52|126|
|B basamak fren|445 → 1|300 → 12|83|
|B tel zıt|650 → 0|6.173 → −14|603|
|B tel fren|677 → 1|7.087 → 7|305|
|B çapraz zıt|650 → 5|4.178 → −20|2.386|
|B çapraz fren|650 → 5|3.724 → 26|805|

Phaseveil’deki 12 eski uç pikselin **mutlak hareket toplamı** V3 için 4, Witness için 7.683, Echo için 14. Eski 12 yamanın toplamları aynı sırayla 209, 55.814 ve 227. Bu yerler Witness’ın kayıplarına göre seçildi. Tüm sahnenin ortalaması bu toplamlardan çıkarılamaz. İlk sekiz koşulda aynı adresteki tek kötüleşme B düz 60’ta (34,81), kare 2’de bir kod².

- A tel fren, (134,119), kare 6. V3 ve Bridge 0, Variance 18, Cadence 4.103, Witness 10.045, Echo 6. V3’te renk sabitken aynı geçişteki yeni renk sıçramaları Witness’ta 13, Echo’da 0. Altı yaş boyunca aynı yamada yön değiştiren kanal yolları 0’dan 3’e çıktı. Echo’nun beş geçişi sırasıyla 6, 10, 0, 0, 0. En yüksek kalan fark (183,188), kare 2’de +528.
- A tel fren, (119,47), kare 4. Piksel hareketi V3’te 1, Witness’ta 900 ve Echo’da 0. Aynı sahnede V3’ün renk farkları sabitken Witness’ın 11 kodluk en büyük renk adımı (111,58), kare 4’te Echo’da sıfır.
- A çapraz zıt, (158,99), kare 5. Echo’nun 20 koşuldaki en büyük 5×5 artışı +3.848. V3 402, Variance 4.253, Bridge, Cadence, Witness ve Echo aynı 4.250 kod². Yakındaki (157,102) noktasında V3 sabit, beş yöntemin de RGB adımı (0,−17,−10). R−G adımı +17.

## Dönüş ve renk adımı

Altı yaşta her RGB kanalının olay−kontrol farkında hem artan hem azalan adım varsa o kanal yolu bir dönüş olarak sayıldı. İşaret değişimi için farkın kendisi hem pozitif hem negatif olmalı. Aradaki sıfırlar iki ölçüyü de kesmiyor. Yeni renk sıçraması, olay görüntüsünde V3’ün R−G ve B−G adımları sıfırken yöntemin bu iki adımdan en az birinin mutlak değerinin 1’i aşması. Yeni RGB sıçraması üç V3 kanalı da sabitken en az bir kanalda 1’in aşılması. Bu iki sayaç örtüşebilir.

20 koşul toplamı 286.400 merkez, 859.200 kanal yolu ve 1.432.000 geçiş. V3’ün renk farkları 812.014 geçişte, üç RGB kanalı birlikte 790.558 geçişte sabit. Olaysız eşlerde yeni renk sıçraması yok.

|Yöntem|Dönüş|İşaret değişimi|Yeni RGB|Yeni renk|Renk sıçramasında G’ye ters giden R veya B|
|---|---:|---:|---:|---:|---:|
|V3|151.922|38.775|0|0|0|
|Variance|40.725|10.909|4.576|7.995|5.895|
|Bridge|42.551|12.309|5.471|8.673|6.092|
|Cadence|41.222|11.252|6.576|8.434|5.039|
|Witness|38.603|10.755|5.433|7.768|5.206|
|Echo|40.717|11.121|4.783|6.985|4.897|

Echo, Witness’a göre 1.118 renk sıçramasını giderirken 335 tane ekledi. Dönüşlerde 1.225 kanal yolunu düzeltip 3.339 yeni yol ekledi. Echo’nun 6.985 renk sıçramasının 2.127’sinde her RGB kanalı en çok bir kod oynuyor. G ile R veya B zıt yönlere gittiğinde renk farkı iki kod değişebiliyor.

## Renkli çaprazlar · aktarımın erişemediği bölge

Dört `inlay` koşulunda V3’ün renk farklarının sabit kaldığı 57.541 geçişten 4.889’unda Echo renk sıçraması veriyor. 4.827’si zemin renginde, 32’si sıcak çizgide ve 30’u soğuk çizgide. Kesişimde yok. 4.573’ünde V3’ün tüm RGB kanalları da sabit. 1.092’sinde Echo’nun RGB kanallarının her biri en çok bir kod oynuyor.

|İlk açık yuvaya göre|1→2|2→3|3→4|4→5|5→6|Toplam|
|---|---:|---:|---:|---:|---:|---:|
|Yuva 0|1.068|979|151|10|2|2.210|
|Yuva 1|1.593|953|128|3|2|2.679|

Bu zeminde 4.593 sıçrama ilk iki geçişte. Echo’daki 17.942 kanal dönüşünün 13.624’ü üçüncü yaşta, yani iki geçiş sonunda ilk kez saptanıyor. B çapraz zıt, (120,63), kare 8’de V3 tamamen sabitken Variance ve onu izleyen dört yöntemin adımı (+7,−7,−3). R−G’deki +14 bu aşamada sürüyor.

[Echo](local26.py) ve [Bridge](transport25.py) için aktarım bölgesine girmenin gerekli koşulu merkez X ile dört eksen komşusunun aynı olması. Açılma sonrası altı yaşta çevredeki 5×5 alanın açık kalması Phaseveil’in merkez tanımında var. Kod, eşitlik sağlanmadığında Variance ve onu izleyen dört yöntemin RGB8 olay çıktılarının her yaşta birebir aynı olduğunu doğrular.

|Echo’nun 4.889 sıçramasını ayrık gruplara ayırma|Adım|
|---|---:|
|Eksen komşuları eşit değil, aktarım kapalı|3.646|
|Eksen eşit, iki uç Variance ile aynı|127|
|Eksen eşit, iki uç Bridge ile aynı, Variance’dan farklı|993|
|Eksen eşit, iki uç birlikte karşılaştırıldığında Variance ve Bridge ile tam eşleşme yok|123|

Plum 558, Variance 4.316, Bridge 5.284, Echo 4.889 sıçrama üretiyor. Aktarımın kapalı olduğu 3.646 olayın 3.498’i Plum’da yok. Ayrıca 912 Echo olayında iki uç Bridge ile aynıyken Variance eşiği aşmıyor. Bu 912 olayın tümü ilk geçişte, 892’si yuva 1’de açılan merkezlerde.

Echo’nun 4.765 sıçramasında iki RGB ucu da Bridge’le aynı. Bridge’e göre 432 olay kalkıyor ve 37 yeni olay geliyor. Yeni 37’nin 33’ünde iki uç da Cadence ile aynı. Kalan dördünde uçların biri Bridge, biri Cadence ile uyuşuyor. Bu karşılaştırma hangi vericinin seçildiğini veya iç hesapta kabul edildiğini kanıtlamaz. En büyük ortak sorun aktarımın dışındaki düzeltilmiş yanıtta görülüyor. Aktarım denetimini tek başına değiştirmek, kapının zaten kapalı olduğu adımları doğrudan düzeltemez.

## Doğrulama

[Betik](echoregret26.py) eski ham izler, kayıtlar, kaynak özetleri, tekrarlanan V3, yöntem başına SHA-256, yaş toplamları, konum ve dönüş sayılarını sınar. [Dört test](test_echoregret26.py) karşıt kanal adımını, sıfırlar arasındaki ilk dönüşü, iki ucun ayrı denetimini ve kayıt özdeşliklerini sınar. `ROOT` altında `check-raw/samples/surface_orchard`, `weight24`, `transfer25`, `relay25`, `reach25`, `local26`, `veil25` ve `cam26a/run` yakalamaları bulunur. İlk üretimde `--write` eklenir. Normal çağrı kaydı yeniden hesaplayıp birebir karşılaştırır.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
taskset -c 1 python3 -B echoregret26.py "$ROOT"
taskset -c 1 python3 -B -m unittest test_echoregret26
```
