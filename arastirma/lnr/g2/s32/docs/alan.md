# S32'de görüş alanını büyütmek

**Geniş dal elendi.** Sekiz geliştirme ailesinin tamamında RGB hatası düştü. Ancak aynı 5×5 görüntü parçasında farklı aydınlatma gerektiren merkezlerde hedef farkını öğrenemedi. Saç, tel, metal ve koyu yüzeylerde kayıp oluştu. İlk yaşta iz alanı büyüdü.

[Ön kayıt](alan-on-kayit.md) aynı 5×5 RGB girdisinin farklı metal çevrelerinde farklı hedef gerektirebildiği [Light32 denetiminden](isik.md) sonra, iki eğitimden önce yazıldı. İki ağ da aynı özgün S32 ağırlığından başladı. Yan dalın son katmanı sıfırdan başladı. İlk çıkarımın gövde çıktısına eşitliği doğrulandı. Girdi yalnız mevcut RGB görüntüsüydü.

Her kanalda merkezi içeren dört köşe ortalamasından merkez RGB çıkarıldı. Dört ortalamayı 12×1×17×17 boyutunda sabit, üç gruplu OIHW evrişimi hesapladı. Etkin köşe boyutu tek değişkendi. 3×3 köşeler toplam 5×5, 9×9 köşeler toplam 17×17 alanı kapsadı. Aynı sapmasız 12→8→3, 1×1 evrişim ve ReLU dalı gövde çıktısına eklendi. İki ağda 10.363 öğrenilebilir parametre, ek dalda 120 parametre var. Yoğun uygulama iki kolda da piksel başına teorik 13.764 MAC gerektirir. Oyun ve süre karşılaştırması yapılmadı.

Her kol yalnız Light32 eğitimindeki 16 dizide, 391 tohumuyla 400 Adam adımı ve eş 4×24² kırpmalarla eğitildi. Son adım sabitti. Özgün kayıplara 0,15 katsayılı nötr koruma eklendi. Başlangıç ve örnek sırası özetleri eşleşti. Değerlendirmede geliştirme kümesindeki sekiz aile eşit ağırlıklı, kazanç denetim eksi geniş alan, 2027 tohumlu 4.000 aile örneklemesi ve %95 aralık kullanıldı.

## Kazancın kaynağı

|Doğrusal ölçü|5×5|17×17|17×17 dalı kapalı|
|---|---:|---:|---:|
|RGB MAE|0,020668|0,020157|0,020994|
|Doku|0,012255|0,012068|0,012501|
|Kroma|0,004286|0,004304|0,004096|
|Titreşim|0,013708|0,013557|0,014107|
|Koyu yüzey|0,009105|0,010023|0,004633|
|Ten|0,012553|0,012262|0,012658|
|Saç ve tel|0,011684|0,013681|0,005513|
|Kumaş|0,014460|0,014109|0,015043|
|Metal|0,048397|0,049339|0,052436|
|Taş|0,022054|0,021221|0,022898|
|Bitki|0,013779|0,013979|0,014990|
|İlk yaş ileri iz|0,001109|0,001433|0,000289|
|İlk yaş ters iz|0,000296|0,000469|0,000120|
|2→3 yüzey sıçraması|0,015744|0,015434|0,016612|

RGB kazancı 0,000510, aralığı [0,000293, 0,000766]. Her ailede malzemenin RGB hata farkı o malzemenin HUD dışı alan payıyla çarpıldı. Taş tek başına genel hataya +0,000539 kazanç verdi. Taşın ortalama alan payı %64,77. Saç ve telin katkısı −0,000098, metalinki −0,000056. Taş dışındaki bütün alanların toplam katkısı negatif kaldı. En kötü kayıplar chandelier'da saç ve tel için 0,003910 ve koyu yüzeylerde 0,002676, seat'te metalde 0,002605 oldu. Doku kazancının alt sınırı 0,000061.

İleri izin 0,001 üzerinde kaldığı alan %18,94'ten %34,66'ya, ters iz alanı %8,90'dan %11,73'e yükseldi. Geniş dalı yeniden eğitmeden kapatınca ileri alan %6,29'a indi. Aynı müdahalede hareketli yüzey kazanımı 0,11570'ten 0,01499'a düştü. Bütün düzeltmenin küçülmesi iz azalmasına eşlik ediyor. Sabit faz taramasında iki dalın tam piksel faz farkı sıfır. Parlak ve koyu tepe farkları 0,060788 / 0,020163'ten 0,049723 / 0,017563'e indi.

## Aynı 5×5 merkez, farklı metal çevresi

Metal yansıtma rengi değiştirilince yerel 5×5 girdisi birebir eşit, 17×17 çevresi farklı ve hedefte en az bir kanalda 0,001'den fazla değişim olan 2.580 merkez vardı. Bu alt kümede iki çizim arasındaki hedef farkı ΔT, aynı ağın yanıt farkı ΔY ile karşılaştırıldı. Aile başına 171–481 uygun merkez vardı. Ortalama |ΔT| 0,007550. Yerel modelin yanıtı beklendiği gibi hiç değişmedi. Geniş dalda |ΔY| 0,000980, hedef yönüne izdüşüm kazanımı 0,00303 ve |ΔY−ΔT| 0,007730 oldu. Eşli kazanç −0,000180, aralığı [−0,000248, −0,000109]. Komşu renklerine tepki verebilmek, o yüzeyin diğer yüzeylere ne kadar ışık yansıttığını öğrenmek için yeterli olmadı.

[Ölçüm kaydı](../evidence/alan.json.gz) tüm aileleri, her iki dalı ayrı kapatma denemelerini ve faz ölçülerini içerir. Yeniden üretmek için `g2` içinde, sabitlenmiş ortamda ve yeni çıkış dizininde aşağıdaki komutu kullanın.

```sh
PYTHONPATH=s32:. PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python3 s32/wide32.py .work/s32-probe/light/data .work/alan-yeni
```

Tek tohum ve tek malzeme müdahalesi tanı niteliğindedir. Bu ağların OIHW ağırlıkları ve eğitim durumları özel çalışma alanında kaldı. Ana oyun ağı değişmedi. Bağımsız sınava erişilmedi.
