# Birinci yaşta aynı hedefli ikizlerle S32 tanısı

**Varyant elendi.** Birinci yaşta eski renk yönündeki iz %34,6 ve ters yöndeki iz %24,0 azaldı. Dört dizide de iki ortalama düştü. Buna karşılık genel fiziksel hata %3,2 arttı. Hareketli yüzeylerde hedefe doğru düzeltme zayıfladı. En yüksek koyu hale iki katını geçti.

## Yöntem ve eş denetim

[Ön kayıt](ikiz-on-kayit.md), [koruma örnekleri denemesinden](hale.md) sonra ve bu iki eğitimden önce yazıldı. Önceki denemede özgün fiziksel yamaların bir bölümü çıkarılmıştı. Bu tanıda iki kolda da dört birincil 24×24 yamanın tümü korundu. 391 tohumlu S32, 400 Adam adımı ve her adımda aynı ağdan geçirilen dört ek nesnesiz ikiz kullanıldı. Her kol, doğrulama dışında 921.600 birincil ve 921.600 ikiz pikseli işledi. Adım başına işlem sayısı eşitlendi. Duvar saati performans ölçütü olarak kullanılmadı.

Birinci yaş, önceden örtülmüş yüzeyin ilk görünür karesidir. Özgün eğitim maskesi ve gerçek geometriyle bu yaştaki merkezleri seçtik. X ile X0 ve T ile T0 eşit olmalı, değişim etiketi kapalı olmalı ve 5×5 çevre yamanın içinde kalmalıydı. Bu konumlarda modelin kırpılmamış iki RGB çıktısı arasındaki mutlak farkı kanal ve konum başına ortaladık. Uygun piksel olmayan partide terim sıfırdı. Toplam kayıp özgün fiziksel kayıp ile bu farkın katsayıyla çarpılmış toplamıdır. Tek değişken, denetimde 0 ve varyantta 0,2 olan katsayıydı. T ve T0 yalnız eğitim veya ölçüm içindir. Çıkarımda ağ tek bir X alır.

İki kol aynı başlangıçtan ve aynı örneklerden geçti. Tüm eş yama ve maskelerin sıralı SHA-256 özeti iki kolda da `91f163f783ff4533d907214910123e8976b98fa808a820dd4f6fbaf02072ff87`. 400 partinin 127'sinde toplam 3.339 uygun piksel örneği vardı. Her kolda hem birincil hem ikiz çıkışının geri yayılımı 400 kez gözlendi. Sıfır katsayılı kontrol, özgün S32'nin son ağırlıklarını, doğrulama hatasını, geliştirme yüzey ölçülerini ve faz taramasını birebir üretti. İlk dört karede 40 adım arayla seçilen en iyi nokta iki kolda da 400. adımdı. Seçim hataları sırasıyla 0,042582 ve 0,044473'tü.

## Yüzeylerdeki sonuç

Tablo dört geliştirme dizisini eşit ağırlıkla ve 96 karenin tümünü kullanır. Örtücüsüz ikizler aynı ağla işlendi. İz ölçeri yerinde kalan arka planı, aydınlatma değişimi ve belirsiz yön içeren örneklerden ayırır. İleri ve ters alanlar ilgili iz genliğinin 0,001'i aştığı konumların oranıdır.

|Ölçü|Ham X|Denetim|İkiz kaybı|
|---|---:|---:|---:|
|Yaş 1 ileri iz|0|0,012909|0,008445|
|Yaş 1 ters iz|0|0,005892|0,004480|
|İleri iz p95|0|0,084317|0,047518|
|Ters iz p95|0|0,029160|0,024129|
|İleri iz alanı|0|%31,07|%28,79|
|Ters iz alanı|0|%36,20|%33,69|
|Yaş 2 ileri iz|0|0,00000026|0,00000006|
|Yaş 2 ters iz|0|0|0,00000007|
|Yaş 3–6 ve 7+ iki yön|0|0|0|
|Yaş 1 arka plan hatası|0,075281|0,058279|0,054268|
|Yaş 2 arka plan hatası|0,076581|0,041671|0,043367|
|Yaş 3–6 arka plan hatası|0,075918|0,043798|0,045231|
|Yaş 7+ arka plan hatası|0,064374|0,039858|0,040764|
|2→3 yüzey sıçraması|0,029616|0,022310|0,023236|

Yaş 1'de 7.298 geçerli merkez vardı. Bunlardan 2.795'inde ikizlerden ilk fark merkez dışındaki 3×3 çevresindeydi. Bu grupta ileri iz toplamı 69,645'ten 51,029'a ve ters iz toplamı 29,177'den 24,096'ya düştü. Yalnız 5×5 dış halkasında fark bulunan 2.604 konumda toplamlar sırasıyla 24,424'ten 10,671'e ve 14,114'ten 8,823'e düştü. Kalan 1.899 merkezde tam 5×5 girdiler eşit olduğunda en büyük RGB farkı iki ağda da sıfırdı. Toplamlarda tüm konumlar birleştirildi. Bunlar zaman belleği içermeyen bir ağda mevcut komşuların etkisini ölçer.

Ortalama alanlar azalırken saddle-0'da ileri iz alanı 1,70 yüzde puan, saddle-1'de ters iz alanı 1,17 yüzde puan büyüdü. Birinci yaşta arka plan hatası her dizide düştü. İkinci yaşta ve 3–6 aralığında her dizide 0,001'den fazla arttı. tent-0'da 2→3 yüzey sıçraması 0,001792 büyüdü.

## Görünüm ve hareket

|Ölçü|Ham X|Denetim|İkiz kaybı|
|---|---:|---:|---:|
|RGB MAE|0,062358|0,039732|0,041004|
|Doku|0,016343|0,016159|0,016126|
|Renk farkı|0,008843|0,009134|0,009038|
|Gölge|0,026134|0,019373|0,019627|
|Titreşim|0,018564|0,018868|0,018862|
|Koyu alan titreşimi|0,016512|0,014055|0,014059|
|Ten RGB MAE|0,035183|0,018284|0,017856|
|Saç|0,051072|0,034206|0,034617|
|Kumaş|0,019757|0,011985|0,012564|
|Metal|0,232214|0,144380|0,148893|
|Taş|0,050035|0,028802|0,029965|
|Bitki|0,032057|0,020753|0,022408|
|Statik hedef yönünde kazanım|0|0,397970|0,370950|
|Hareketli hedef yönünde kazanım|0|0,394143|0,357612|
|Hareketli enerji oranı|0|0,239070|0,198796|
|Maskesiz HUD hatası|0|0,086341|0,086805|
|HUD çevresi hatası|0,072905|0,054457|0,054703|
|Kırpılan kanal oranı|0|0,000418|0,000506|

Hareketli kazanım, mevcut RGB düzeltmesinin fiziksel hedef düzeltmesi yönündeki katsayısıdır. Dört dizinin tamamında hem hareketli hem sabit kazanım azaldı. Metal hatası her dizide arttı. En büyük artış saddle-1'de 0,005821 oldu. Aynı dizide genel MAE 0,001883 arttı. Yeni açılmış arka plan kazanımı ile diğer alanlardaki zayıflama ayrı izlenmelidir.

## Basamaklar ve alt piksel hareketi

İki ağda da tam piksel faz ve dönem farkları sıfırdı. On sekiz basamakta en büyük parlak tepe 0,105489'dan 0,045060'a indi. Koyu tepe 0,030212'den 0,061751'e çıktı. Koyu tepenin görüldüğü düşey koordinatta azalan gri basamakta parlak genişlik 1 pikselden 2 piksele çıktı. Birinci neslin gri testinde koyu tepe tek başına 0,010134'ten 0,008935'e indiği için yalnız o profil sorun için yeterli değildi. Yavaş harekette 2.496 geçişte işaret değişimi 12'den 4'e, ortalama profil titreşimi 0,000923'ten 0,000818'e düştü.

Gözlenen gerilemeler 0,001 hata ve alan ile 0,1 piksel genişlik sınırlarını aşıyor. İki aile sekiz aile koşulunu karşılamıyor. Geliştirme dizileri seçim için de kullanıldı. Bir katsayı, bir tohum ve aynı işleyiciyle elde edilen bu sonuç genelleme kanıtı sağlamaz. Ana sınav ve oyun verilerine erişilmedi.

## Yeniden üretim

`g2` içinde sabitlenmiş ortam ve ray2-1 eğitim ile geliştirme dosyaları hazırken yeni bir çıktı dizini seçin.

```sh
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python twin2.py .work/scene2/.work .work/yeni-ikiz
```

[Ölçüm kaydı](../evidence/ikiz.json.gz) dizi ölçülerini, faz taramasını, ağırlık ve örnek kimliklerini, seçim eğrilerini ve destek sayılarını içerir. Varyantın SHA-256 kimliği `2008ff5a609763eaa50a1c5cc99592db0fc198d441c0f0543779fc19bfae78ff`. İki devam dosyası ve ağırlıklar yalnız özel çalışma dizininde saklandı.
