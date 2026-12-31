# S32 • Şekil, hareket ve renk

**KALDI.** N32, özgün S32'nin gri basamakta iki beyaz sütun üretmesini önledi. Önceki P1 telinde ölçülemeyen 192 geçişin tamamı geri geldi. Ancak yeni çizgi ailelerinde 2.368 kenar eşleşmedi. Tel ailesinde fazladan kenarlar, çitte çift çizgiler arttı. P1'de en kötü kalınlık hatası da arttı. Bu geliştirme tanıları ışık veya Silver görünümünü ölçmez. X = T olan örnekler için doğru davranış korumadır. Ağırlıklar burada güncellenmedi.

[Ön kayıt](kalite-onkayit.md) · [S32](../evidence/shape32-v2.json.gz) · [N32](../evidence/shape-n32.json.gz) · [Eşli ölçüm](../evidence/shape-paired.json)

## B ve C • Kenar, kırpma ve faz

| FP32 ölçümü | S32 | N32 |
|---|---:|---:|
| Gri basamakta yeni beyaz piksel / 2.304 | 96 | 0 |
| x=24 yeşil, kırpılmadan önce | 1,0972345 | 0,8019867 |
| x=32 kanallar arası aralık | 0,0819845 | 0,0001235 |
| 18 basamakta en büyük açık artık | 0,105489 | 0,072415 |
| En büyük koyu artık büyüklüğü | 0,030212 | 0,024872 |
| 16 tamsayı hizası, en büyük iç fark | 0 | 0 |
| Tam dönem, en büyük iç fark | 0 | 0 |
| Karolu ve tam sonuç, en büyük fark | 5,96e−8 | 5,96e−8 |

S32'de x=24 ve x=25 için kırpma öncesi X+artık üç kanalda da birin üstünde. x=32'de kırpma yokken mavi ve yeşil kanallar da kaymış. N32'nin x=24 değeri hâlâ 0,8'den 0,001 üst sınırının ötesinde. İlk bozulma ekran kodlamasından önce.

`gray` gri basamağın altı sütununda X, artık, kırpılmamış sonuç, kırpılmış sonuç ve sRGB8 kodlarını saklar. `phase` önceki 18 basamağın 16 hizasını, üç tam dönem denetimini ve sekizde bir piksel kayma deneyini çalıştırır. `steps` altında komşu platoya yönelim RGB fark vektörü boyunca izdüşümdür. Bu yönelim tek başına nedensellik göstermez. Her iki yönde parlaklık hatasından kendi düzlüğünün kayması çıkarılır. Altı piksel genişliğindeki iki bantta işaretli tepe, 0,001 üstü alan, eşdeğer genişlik ve kareler toplamı raporlanır. Kırpılmamış RGB'nin iki hedef rengi sınırlayan aralıktan taşması kanal başına ayrıdır. %10, %50 ve %90 konumları hem sabit hedef hem çıktı platolarına göre hesaplanır. Eğik basamakta yatay fark, kenar normaline izdüşürülür.

`alignment` içinde 48×48, 65×39 ve 71×53 girişleri sağa ve aşağıya kaydırıp üç piksel genişliğinde kenar kuşağını ayrı tuttuk. Aynı 5×5 alıcı alanın 21×17 karolarını iki piksellik komşu payıyla birleştirdik. Bu sayılar CPU üzerindeki ağ içindir. OpenGL, Vulkan ve fiziksel ekran ayrı doğrulama gerektirir.

## D • İnce çizgi

[P1 protokolü](../../docs/profil-onkayit.md) 12 şekil, iki yön, 35 kare ve 12 kesitin tamamını kullanır. Sürekli şekil, örneklenmiş hedef ve sonuç ayrıdır. Düz alanlara göre kalibrasyon sonrası tepe hataları piksel cinsindendir.

| 10.080 kesit | Kayıp geçiş | Konum | Genişlik | %10–90 geçiş |
|---|---:|---:|---:|---:|
| S32 FP32 | 192 | 0,51575 | 0,66755 | 1,33385 |
| N32 FP32 | 0 | 0,51059 | 0,78572 | 0,85522 |
| S32 sRGB8 | 384 | 0,53010 | 0,69300 | 1,36545 |
| N32 sRGB8 | 0 | 0,52446 | 0,80328 | 0,81657 |

Sekiz ek ailede iki farklı uzaklık benzetimi ve 15 an vardır. Her piksel için 4×4 alt örnek alınır. Kamera önce sabit, sonra çeyrek ve bir piksel adımlarla sağa, ters yönde sola ve sonunda durur. Parlak veya koyu ön planın sabit RGB doğrultusunda %50 eşiğini aşan yatay kesişimler aynı yönde, en fazla iki piksel içinde ve bire bir eşleştirilir. Bir şeridin iki sınırı arasındaki çıkışın bölünmesi çift çizgidir. Hedefte görülen şerit iki sınırını korumayıp içinde yarı düzeyde tek örnek bırakmıyorsa kaybolmuştur. Bu sayılar eşik tabanlı görünürlük ölçüsüdür. Aynı telin ayrı satırları ayrı fiziksel tel sayılmaz.

| Aile | FP32 hedef kenar | Kayıp S32 / N32 | Fazla S32 / N32 | Çift S32 / N32 |
|---|---:|---:|---:|---:|
| Tel | 1.456 | 0 / 0 | 148 / 174 | 0 / 0 |
| Çit | 10.464 | 838 / 740 | 52 / 80 | 26 / 40 |
| Saç | 6.990 | 1.802 / 1.552 | 26 / 26 | 13 / 13 |
| Nişangâh | 2.736 | 82 / 32 | 16 / 12 | 0 / 0 |
| Kablo | 2.948 | 0 / 0 | 26 / 26 | 13 / 13 |
| Yaprak | 1.208 | 8 / 8 | 0 / 0 | 0 / 0 |
| Yazı | 1.708 | 36 / 36 | 0 / 0 | 0 / 0 |
| Eğik | 1.320 | 0 / 0 | 0 / 0 | 0 / 0 |

FP32'de 14.415 şerit kesitinin 1.342 ve 1.168'i kayboldu. Her yöntemde eşleşen kenarlar üzerinden ortalama konum sapması ailelere eşit ağırlık verildiğinde sırasıyla 0,14317 ve 0,11289 piksel. Kayıplar konum ortalamasına sıfır hata olarak girmedi. Bu iki ortalamanın eşleşmiş kenar kümeleri farklıdır. Düz alanlara göre kalibre edilen çapraz kontrol `scales.*.calibrated` içinde ayrıca kayıtlıdır.

Eşli tanıda her ailenin iki uzaklığına eşit ağırlık verdik. Fark özgün S32 eksi N32. Aileler 2027 tohumuyla 4.000 kez geri koymalı örneklendi. Kayıp kenar oranındaki azalma 0,00809, %95 aralığı [0,00121, 0,01889]. Fazladan kenar oranı farkı −0,00272, aralık [−0,00826, 0,00053]. En kötü ailedeki artış 0,02110. sRGB8'de farklı örnekleme desteği nedeniyle hedef kenar sayısı 28.562. S32'de 2.836 ve N32'de 2.480 kayıp, 658 ve 706 fazla kenar var. İki hassasiyetin sayıları birbirine eklenmez.

## E ve G • Renk ve arayüz

17 düz gri kademesinde en yüksek kanal aralığı 0,081984'ten 0,002572'ye indi. Saf siyaha eklenen mavi kanal ortalaması 0,002254 ve 0,000036. `color` altında ayrıca gölge içi dokunun yatay gradyanı, koyudan açığa rampa, ten benzeri düz yüzeyler, doygun renkler ve karşı ışık için üç kanalın ayrı ortalama mutlak ve işaretli sapmaları var. Bunlar insan yüzü veya malzeme kimliği hakkında hüküm vermez.

Arayüz kontrolü sahne işlemi → alfa bileşimini hedef alır. Karşı örnek HUD'u önce ekleyip ağdan geçirir. Bu yanlış sırada yarı saydam alan hatası S32 için 0,137764, N32 için 0,042837. Dünya renginin normal değişimi 0,010568 ve 0,011156 olarak ayrı tutulur. Arayüz çevresindeki sızıntı 0,010340'tan 0,015659'a yükselir. Rakam, can göstergesi, nişangâh, silah, altyazı ve menü basit geometrik benzetimlerdir. Renk, gradyan ve yüksek karşıtlıkta tahmini alfa sınırı ölçülür. Tahmini alfa için çıktıya göre görünür kalan satırlar farklı olabilir. Gerçek arayüz konumu için bu sayılar kabul kanıtı değildir. Yanlış koruma ve maske titreşimi G2'nin eski beyaz piksel kuralını sınar.

## Hareket

Aynı konuma dönüşte ve önceki veya sonraki kareler değiştirilince çıkış farkı sıfırdı. 1 ve 3 piksel/kare kaymalarında ters hizalanmış iç alan farkı da sıfır. Duruşta geçmiş kaynaklı fazladan etki gözlenmedi. İlk geri dönüş karesinde sönme sıfır kare, varsayılan 60 Hz örnek saatinde 0 ms. Bu sayı girdi gecikmesi değildir. Geçmişsiz ağ akış veya derinlik almaz. Hatalı kılavuzların etkisi bu yolda ölçülemez. Yakın komşu rengi sızıntısı aynı karede bulunabilir.

`events` ayrıca dönüş, kesme, örtme ve açılma, parlama, karanlık, flaş, yaralanma, patlama, bulanıklık, parçacık, kare atlama ve yeniden boyutlandırma denetimlerini içerir. Hareketli çizgilerde hedef çıkarıldıktan sonra yüzeye hizalanmış parlaklık hatası değişimi aile ortalaması 0,001365 ve 0,001214. Etki yönünü X=T görüntüleriyle sınayamayız. Işık kazancı ve yaşa göre iz ayrı ölçülmelidir.

## Yeniden üretim ve ölçer hataları

G2 dizininde yeni çıktı adları kullanılır.

```sh
export PYTHONPATH=.:s32 PYTHONDONTWRITEBYTECODE=1
python3 -m unittest discover -s s32/tests -p test_shape32.py
python3 s32/shape32.py --model models/s32.g2 --out .work/s32-shape.json.gz
python3 s32/shape32.py --model s32/models/n32.g2 --out .work/n32-shape.json.gz
python3 s32/shape_diff.py .work/s32-shape.json.gz .work/n32-shape.json.gz
```

İlk modül testinden sonra kaydırılmış basamakta soldaki tek parlak piksel asıl kesişimi gizledi. Ölçer ilk yükselen geçişi arayacak biçimde düzeltildi. Kimlik denetimi sırasında FP32 hedef ile sRGB8 çıktının karışması 172 sahte kenar kaybına yol açtı. İlk deneme reddedildi. İkinci ölçümde hem giriş hem hedef hem de sonuç aynı kodlama yolunda. Beş test geçti. Son ölçer kimliği her sonuç dosyasındaki `script` alanında. Eşli karşılaştırma araç kimliğini, bağımlılıkları ve kaynak görüntü özetlerini eşleştirir.
