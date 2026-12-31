# Hareketli malzeme ve ışık deneyleri

Yalnız açık geliştirme. Bu aileler eğitim, gizli sınav veya Silver görünümü için kullanılamaz. D05 ve sonraki adayların ölçümleri ayrı kimliklerde tutulur. `g2` kökünden çalışır. Çıktı yolu yeni bir dosya olmalıdır.

```sh
export PYTHONPATH="$PWD/s32/next/pixel/geometry_motion:$PWD/s32/next/pixel:$PWD/s32/next:$PWD/s32:$PWD"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python3 -B -m unittest discover -s s32/next/pixel/geometry_motion/scenarios
python3 -B -m scenarios.review s32/next/pixel/geometry_motion/models/D05.lnr .work/geometry_motion/ref/yeni-d05.json.gz
python3 -B -m scenarios.sweep "$MODEL" .work/geometry_motion/ref/yeni-aday.json.gz
```

## Sekiz aile

Her ailede 14 görüntü, her görüntüde 42×96 piksel vardır. Yeni sekiz bağımsız yapım tarifi farklı örtücü şekli, duvar profili, doku, renk ve kamera ile nesne hareketi kullanır. Bazalt önünde dönen parlak küre, koyu kayrakta beyaz çizgiyi kesen parlak silindir, kontrast mozaik önünde doygun halka, odun kömürü üstünde ince siyah teller, sisli yontulmuş levha, granit üzerindeki rotor, tuğla önünde iki çember ve kumtaşında dişli ayrı ailelerdir. Kesişen ve ters yönlü hareketler, ani duruş, hareketli sert gölge ve ışık açılması dahildir. Sınama analitik bir ortografik çizelge kullanır. Parlama, aydınlatma ve gölge hedefleri kontrollü yaklaşık karşı örneklerdir. Tam fiziksel ışık taşıması için ayrı ölçümlere ihtiyaç vardır.

Merkezden geçen dünya noktası ve nesneye bağlı yerel nokta ayrı hesaplanır. V, aynı noktanın önceki pozda ve önceki kameradaki raster konumundan güncel konumu çıkartarak bulunur. Beklenen Z kamera değişimini ve hareketli cismin derinlik değişimini içerir. Görüş alanı dışındaki iz düşümleri modelin örnekleyicisinde geçersizdir. Örtücüsüz ikizde kamera kalır ve nesneye ait D, V, beklenen Z ve önceki derinlik tamamen kaldırılır. İlk kareden sonra görünürlük için yalnız geometri geçmişi vardır.

Açılma yaşı mevcut dünya noktasını önceki anlarda örten son görülebilir yüzeyle ölçülür. Önceki nesnenin işareti hedeflerden ve tahminden bağımsız olarak o malzeme renginden çıkarılır. Yön belirlenemezse mutlak ve parlaklık hatası korunur. Düz ve ters ölçüm `(Y−Y0)−(T−T0)` farkının ayrı işaretleridir. Nesnenin gerçek gölgesi değiştiğinde T ve T0 farklıdır. Yeni tarama bu pikselleri hedefi değişmeyen alanlardan ayrıca ayırır. Bu sayılar eski Light32’nin ölçümüyle aynı sahneye ait değildir.

## Kontroller

`review.py` ilk D05 taraması. `sweep.py` seçilmiş adayda gücü veya piksel ayarını değiştirmeden tam hesap, D çıkarma, V çıkarma, önceki görünürlüğü çıkarma ve uzak bağlamı çıkarma deneylerini çalıştırır. D kaldırıldığında D bağımlı uzak bağlam da kapatılır. Tekrar kullanılabilen RGB özelliklerinden hesaplanan sonuç önce tam model ile bit düzeyinde doğrulanır. Her müdahalede tüm geometri özellikleri yeniden üretilir. Hareketi bir kare geciktirme, ters işaret, x/y takası, UV ölçeği, sıfır hız, yalnız kamera, duvarın yanlış derinliği, sabit D ve ters uzaklığı doğrusal sanma ayrı olumsuz kontrollerdir. Hatalı girdi yüzünden bozulma tek başına doğru girdinin faydasını kanıtlamaz.

Gözlenebilir hedeflerde işaretli kazanç, müdahale hatasından tam model hatasının çıkarılmasıdır. D sınırı modelden bağımsız 3×3 siluet bandıdır. V grubu, cismin kamera akışından 0,05 pikselden fazla ayrıldığı nesne noktalarıdır. Yeni açılmış yüzeyler ayrıca sayılır. Aynı ağırlıktaki bu deneylere ek olarak yeniden eğitilmiş karşılaştırmalar ana dizindeki `sensitivity.py` içinde yer alır. Her ailede destek sayısı, toplam kare, iki aktarım, 2027 tohumu ve 4.000 eşli çekimden %95 aralık ile en kötü aile raporlanır. Gerçek tekrar tabanı burada ölçülmediğinden olumlu bir kabul verilemez.

`d05-open.json.gz` ilk taramada D05’in FP32 siluet D farkı +0,00028282 ve aralığı [−0,00032397, +0,00081883]. En kötü kayrak ailesinde −0,00152564. Nesne V farkı +0,00181838 ve aralığı [+0,00061443, +0,00312960]. Açılmada +0,00011360 ve aralığı [−0,00016622, +0,00044401]. D05’in ileri ve ters ikinci yaş değerleri sırasıyla 0,02310173 ile 0,07261903. Bu son iki ölçüm gerçek gölge değişimini de içeren zor çiftlerdedir. D05’in önceki geometri ve uzak bağlam seçenekleri kapalı olduğundan bu iki müdahalede sıfır fark beklenir.

## D16 sonucu

`sweep.json.gz` D16 için her iki aktarımı, tekrar sayımını ve kaynak özetlerini içerir. Hareketli nesnelerin sekizinde de V yardımıyla azalan ortalama mutlak hata FP32’de 0,002229 ve sRGB8’de 0,002343 oldu. %95 aralıklar sırasıyla [0,000627, 0,004193] ve [0,000778, 0,004297]. Eksen takası ve ters işaret her ailede nesne hatasını artırdı. Bir kare gecikmeli veya yalnız kameradan gelen akış bazı ailelerde daha iyi sonuç verdi.

D sınırında FP32 farkı +0,000590 [−0,000415, +0,001463]. Kayrak ailesinde fark −0,002284. Yeni açılan alanlarda V farkı +0,000025 [−0,000190, +0,000223]. İkinci yaşta ileri hata 0,023556 ve ters hata 0,072911. Bu son iki hata D05’tekinden büyük. Lamba 30 piksel uzaktayken merkezdeki beklenen 0,072469 yanıta karşı 0,000738 ölçüldü. Mesafe 60 ve 90 olduğunda modelin merkez yanıtı sıfır kaldı. Bu deneyler D16’nın hareketli nesnelerdeki kazanımının yeni açılan yüzeylere ve uzak ışık değişimine taşınmadığını gösteriyor. Gerçek oyundaki izler ve Silver yakınlığı bu deneylerden çıkarılamaz.

## Gözlem sınırı

Aynı merkezi 30, 60 ve 90 piksel uzaktaki lamba değişimi, benzer parlaklıktaki hareketli cisim, gölgeyi kapatan parça ve görünür kaynağın kapanmasına rağmen süren dolaylı ışık ile karşılaştırın. Beşinci kontrol, gözlem hiç değişmezken gizli ışığın hedefi değiştirmesidir. Merkezde tüm girdilerin aynı olması tek başına bütün görüntünün aynı olduğu anlamına gelmez. Her çift için aynı gözlem, hedef yanıtı, model yanıtı ve hata ayrı verilir.

Önceki sekiz gizli örnek yeniden üretildi. `field.probe` içindeki lamba uzaklığı yerine duvar için 90−h ve panel için 90−lamba yüksekliği kullanıldı. İki durağan durumda X, D, V, önceki D ve beklenen Z tamamen aynıdır. Her ikisinde aynı sonuç veren herhangi bir tahmin için iki hedef arasındaki L1 uzaklığının yarısı alt sınırdır. Yalnız bu açık sekiz örnekte aile ortalaması 0,02595460694.

`perspective.py` perspektif dönüşümünü ayrıca kontrol eder. Düz, ters ve sonsuz uzak düzlemli Z için ters izdüşüm, boş alan, sıfıra yakın w, farklı piksel boyları, viewport ve ekran merkezi kontrolü vardır. Eğik üçgende önceki klibi perspektif düzeltmeli taşıma, bağımsız ışın ve düzlem kesişimiyle sınanır. Derinlik değişirken köşede bölünmüş vektörleri düz karıştıran olumsuz denetim ayrıca kaydedilir.
