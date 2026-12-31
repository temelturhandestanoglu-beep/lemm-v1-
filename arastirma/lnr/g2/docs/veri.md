# ray2-1 sahne üretimi

`scene2.generate(split, outdir)` çiftleri doğrudan belirtilen küme dizinine yazar. Her dizi bir NPZ'dir. `manifest.json` içindeki `asset` adı, .npz uzantısı olmadan dosya adıdır. Var olan tamamlanmış küme için `verify` tarifleri, dosya sayısını ve SHA-256 kimliklerini yeniden kontrol eder. Yarım kalmış veriye ek yazılmaz. Dizinler `.work` altında ayrı tutulur. Harici görsel, model veya oyun varlığı kullanılmaz.

## Ayrım ve kayıt

Her dizi 48×48, 24 kare ve 60 Hz'dir. Girdi ve hedef aynı sıfır jitter, birim pozlama, tam aralıklı lineer Rec.709 rengindedir. Her tarifte kamera, ışık, tohum, aile ve varlık kimliği sabittir. Ana geometri denklemi aileye özgüdür. Sırasıyla kubbe, boru, sırt ve çanak eğitimde dörder, eyer ve çadır geliştirmede ikişer varlığa sahiptir. Kilitli aileler halka, merdiven, kemer, prizma, tonoz, yelpaze, sarmal ve kraterdir. Her birinin bir varlığı vardır. Tohum 62000 + 10 × aile sırası + çeşit numarasıdır. Bölümlerin alan ışığı yönü ve rengi farklıdır. İkizler, varyantlar ve tüm kareler aynı bölümde tutulur. Aileler panel düzenini, malzeme sınıflarını ve işleyiciyi paylaşır. Dört çeşit, dört bağımsız geometri sayılmaz.

X ve T tek ortografik kesişimden üretilir. Zaman, geometri, kimlik, yüzey koordinatları ve kamera matrisi ortaktır. Yükseklik alanı iki kat sık örneklenir. Gölge ışınları dört mesafede alanı sınar ve hareketli örtücünün düzlemiyle kesişir. X tek yönlü sert ışık ve sınırlı parlama içerir. T alan yayıcının beş örneğini, pürüzlülüğe bağlı parlamayı, metalde kayan pencere yansıması yaklaşımını, geçirgenlik terimini ve dört yakın örnekle yaklaşık dolaylı aydınlatmayı kullanır. Bu son terim yerel renk taşmasını modeller. Çok sıçramalı yol izleme doğruluğu varsayılmaz. Nesnesiz eşte aynı gölge ışınları korunur, yalnızca örtücü çıkarılır.

`registration`, üzerinde çalışılan çiftte boyutu, sonluluğu, SDR aralığını, yüzey kimliklerini ve değişmediği etiketlenen arka plan eşleşmesini kontrol eder. Her dizi ikinci kez hesaplanır. T ve T0 farkı 0,000001'i veya kimlik farkı sıfırı aşarsa veri reddedilir. Tekrar deneyi rastlantısal hedef gürültüsünü sınar. Ortak yönlü sistematik bir hatayı kendi başına dışlayamaz. [Veri kaydı](../evidence/scene2-checks.json) 16 eğitim ve 4 geliştirme dizisinde en büyük tekrar farkının sıfır olduğunu gösterir. Ortalama X–T mutlak RGB farkı arayüz dahil sırasıyla 0,057367 ve 0,060203'tür. Kırpma sayıları kanalları sayar.

`context` her dizi içinde 8 bitlik aynı lineer RGB kovasında ardışık örneklerle, T'de en az bir kanalı 0,02'den çok farklı çiftleri arar. 3×3 X komşuluğunda fark 0,04'ü aştığında bağlam çifti sayar. Tam eşit 3×3 yama çifti için iki örneği de `ambiguous` ile işaretler. Eğitimde 102.871 bağlam ve 36.429 belirsiz çift, geliştirmede 27.079 ve 9.249 çift bulundu. Bu sayılar bağımsız örnek sayısı değildir. Eşleştirme tüm olası çiftleri taramaz ve 3×3 eşitliği daha geniş bağlamın da aynı olduğunu kanıtlamaz.

## Malzemeler, zaman ve hareket

1. **Ten benzeri malzeme** çeşitli tonlar ve çizilmiş göz/dudak sınırları taşır. Gerçek yüz anatomisi ve kimlik koruması doğrulanmamıştır.
2. Saç ince kabartmalı koyu teller ve değişen aydınlatma ile temsil edilir.
3. Kumaşta sık örgü ve hareketli kıvrım bulunur.
4. Metalde pürüzlülük, kayan parlama ve yansıma vardır.
5. Taş yüzeyde çatlak, temas gölgesi ve ıslaklık yaklaşımı vardır.
6. Bitki ince yaprak alanları, hareket ve ışık geçirgenliği yaklaşımı içerir.

Kareler sıfırdan sayılır. Kamera 0–2 sabit, 3–6 yarım piksellik adımlarda, 7–8 hızlı düzlem dönüşünde, 9–10 sabit, 11–13 ters yönde, 14–22 ilk görüştedir. 23 kesmedir. Örtücü de hareket eder. Sabit kamera tüm piksellerin sabitliği anlamına gelmez. İlk sabit ışık bölümü, nesnesiz eş ve aynı yüzey koordinatları hız ayrımını destekler. 14'te ışık yönü ve yerel hareket değişmeye başlar. 17 flaş, 19 duman, 20 sıcak patlama, 21 hasar rengi, 22 hareket bulanıklığı ve 23 yarı saydam panel yaklaşımıdır. Silah temsili, sabit nişangâh, harita ve ince yazı şeridi ayrıdır. Bu boyutlarda tel, saç, bitki ve yüz ayrıntıları temsili kalır.

|NPZ alanı|Anlam|
|---|---|
|x, t, x0, t0|FHWC float32 RGB. 0 eki nesnesiz eştir. T yalnız eğitim ve ölçüm içindir.|
|id, material|FHW uint8. 1–6 yukarıdaki sınıflar. Hareketli örtücü 7, silah 8. İkisinde de material 0.|
|depth, depth0|FHW doğrusal derinlik, küçük değer yakın.|
|mv, mv0|FHW2 güncel merkezden önceki merkeze eklenecek yatay ve düşey piksel ötelemesi.|
|uv|FHW2 yüzeyde yerel dünya-piksel koordinatları. Örtücünün ve harekete geçen malzemenin kendi yerel hareketi çıkarılır.|
|valid|Önceki kamera alanında ve kesme dışında kalan noktalar. Tek başına aynı yüzey garantisi vermez.|
|mixed|Önceki pozitif ağırlıklı doğrusal komşuların kimlik uyuşmazlığı, arayüz veya geometrik kenar çelişkisi.|
|occluded, old|Güncel arka plan noktasının önceki konumu örtücü düzleminde gizlidir. Old, bu konumdaki en yakın önceki X rengidir. Geçerlilik ve karışma ölçerde ayrıca sınanır.|
|changed|Güncel görünür arka planda X ya da T'nin nesnesiz eşten farklı olduğu alan. Gölge ve bulanıklık katkılarının iz sayılmasını engeller.|
|hud|Ekran arayüzü. Örtüşen yarı saydam pikseller dahil T, X'i bu alanda aynen korur.|
|cut, event, flash|Sıfırlama, değişen ışık dönemi ve tek flaş karesi.|
|pose, time|Kamera dönüşünün kosinüsü, sinüsü, yatay öteleme ve saniye zamanı.|

## Cycles kontrolü

```bash
blender --background --factory-startup --python-exit-code 1 -P cycles_smoke.py -- .work/cycles-kontrol
```

Çıktı dizini yeni olmalıdır. [Cycles kaydı](../evidence/cycles.json) Blender 4.3.2, CPU, 40×40 ve 16 örnekle aynı seramik küre sahnesinin iki ayrı sonucunu içerir. Sıçrama sayısı, alan ışığı boyutu ve pürüzlülük değiştirilmiştir. Bu küçük deney yalnızca Cycles erişimi ve eşli render kontrolüdür. Eğitim için yukarıdaki bağımsız ray2-1 işleyicisi kullanılmıştır.
