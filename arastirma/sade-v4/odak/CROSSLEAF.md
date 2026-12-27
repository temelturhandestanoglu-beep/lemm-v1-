# Q hareketini aynı pikselin diğer kanallarına iletmek

**Ham renk ve RGB hareketinin üst sınırı bu yapıyla sağlanabilir. Sekiz denemenin hiçbiri yedi aşamadaki tüm eğitim hedeflerini karşılamadı.** [Önceki sınır](SLOPEBOUND.md), Q’nun ham etkisini ortak bir parlaklığa bağladığımız düzende geçerliydi. [Daha çok tek yönlü parlaklık terimi](SLOPEFAMILY.md) de yetmedi. Burada hangi kanalın hangi kanalı değiştirebildiğini doğrudan tanımladık.

[Program](crossleaf.py) · [Test](test_crossleaf.py) · [24 eğitim turunun matrisleri, katsayıları ve ölçümleri](evidence/crossleaf.json)

## Üç kanal arasındaki yollar

X giriş, P ve Q ara görüntüler. a = P − X, b = Q − P, s = Q − X ve t = b − a. Ham sonuç Y = Q + g(X,P) + C(e(a)) + R. İlk iki ek terim [önceki 40 parlaklık özelliğini](SLOPEFAMILY.md) ve kanal ortalaması çıkarılan altı parçalı renk eğrisini kullanır. Yalnız son terim R ikinci geçişten bilgi alır. R için h olarak b, s veya t seçilir.

Bir kanalın değişimi diğer iki kanalın düzeltmesine girebilir. Kendi düzeltmesine giremez. Tek terimli yol h’yi kullanır. Beş terimli yol ayrıca h / (1 + 8X), h / (1 + 16|h|), h|h| / (1/32 + X + |h|) ve hX terimlerini içerir. Her terim, ilgili kanalda bir kodluk Q artışına 0 ile 1 kod arasında karşılık verir. Aynı yol üzerindeki katsayılar negatif olamaz ve toplamları en fazla bir olabilir. Eşli durumda bir girişin iki hedefe giden katsayıları aynı. Serbest durumda altı yön ayrı öğrenilir. Komşu pikseller kullanılmaz.

Örneğin yalnız Q’nun kırmızısı bir kod artarsa ham kırmızı tam bir kod, yeşil ve mavi ayrı ayrı 0 ile 1 kod arasında artar. Dolayısıyla herhangi iki kanalın farkı en çok bir kod değişir. Aynı sonuç diğer kanallarda ve ters yönde de geçerli. Kanıt X ve P’nin sabit kaldığı ham hesapla sınırlı. RGB kutusu, FP16 ve son kodlama ayrı sınanır. Bu özellik tek başına renk doğruluğu veya ayrıntı başarısı vermez.

## Aşama sınamaları

96 eğitim bölgesinde faz 0 kullanıldı. V3 yalnız karşılaştırma ölçülerinin kaynağı. Her stilde N1 ve N3 uzaklığı azalmalı, X ve Q uzaklıkları korunmalı. Üç birleşik sınır da önceki değerlerinde. 15 koşul × 7 aşama = 105 denetim. Sonuçlar en büyük karesel ihlali kod² cinsinden verir. Negatif değer ilgili grubun tamamının geçtiğini gösterir.

| h ve yollar | Sürekli çözücü, ilk tur | 1/8192 ızgarada ham, ilk tur | Yedi aşama, ilk tur | En küçük yedi aşama ihlali | Turu | Bu turda kalan |
|---|---:|---:|---:|---:|---:|---:|
| b tek, eşli | 0,00469 | 0,02604 | 0,59943 | 0,59943 | 1 | 34 |
| b tek, serbest | −0,00347 | 0,01326 | 0,14224 | 0,14224 | 1 | 23 |
| b beş, eşli | −0,02493 | −0,00598 | 0,64799 | 0,09060 | 5 | 45 |
| s beş, eşli | −0,00602 | 0,00016 | 0,68388 | 0,68388 | 1 | 29 |
| t beş, eşli | −0,02208 | −0,01009 | 0,20357 | 0,04599 | 3 | 22 |
| b beş, serbest | −0,03542 | −0,02627 | 0,18586 | 0,02332 | 4 | 20 |
| s beş, serbest | −0,02651 | 0,00397 | 0,52360 | 0,52360 | 1 | 27 |
| t beş, serbest | −0,04184 | −0,03972 | 0,36655 | 0,03249 | 3 | 21 |

Katsayılar en yakın 1/8192 adımına yuvarlanır. Bu işlem bir yolun toplamını birin üstüne taşıyınca yalnız o yoldaki en büyük katsayı fazla kadar azaltılır. İlk ham denetimde kalan dört aile için başka tur yok. Geçen dördü için her aşamanın ham hesaba göre fazladan ihlali bir sonraki turun sınırına eklendi. Beş turdan sonra hâlâ kayıp var. Bu arama mimarinin tüm katsayıları için olanaksızlık ispatı sağlamaz.

En iyi tur b beş, serbest dördüncü tur. Kalan en büyük hata Cinematic stilinde ham N1. İlk turdaki en büyük hata FP16’da birleşik X uzaklığıydı. İki kaybın farklı yerlerde olması, sabit bir düzeltme miktarının yeterli olmadığını gösteriyor. Hiçbir sonuç tam V4 adayı olarak sayılmadı. GPU komut sayısı ve FPS ölçülmedi.

Odak dizininde `python3 -B test_crossleaf.py` ham kanal tepkisini, özdeşliği ve matris hesabını doğrular. `python3 -B crossleaf.py` bütün katsayıları ve 105 denetimi kayıttan hesaplar. `python3 -B crossleaf.py "$DATA"` görüntüleri yeniden okur ve çıktıları doğrudan ölçer.
