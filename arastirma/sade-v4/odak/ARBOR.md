# 22. seri için CPU tanısı · İlk geçişin etkisini sınırlama

[Glade’de](GLADEJAC.md) bir kodluk P değişimi iki yerde büyüyordu. Katsayıları belirleyen geçiş şiddeti değişiyordu ve zıt renk yönü doğrudan iki kat oynuyordu. [Arbor](arborfit.py) ilk bağımlılığı kaldırıyor. İkinci bağımlılığı sınırlandırıyor. Bu çalışma 3,00 eğitim ve geliştirme tanısı. Glade’in ayrılmış sahnelerini veya [Latticewall](LATTICEWALL-SCENE.md) çıktısını kullanmıyor.

## Sürekli hesapta garanti

X, P ve Q giriş ile iki geçiş. 8 bit kod cinsinden s = Q−X, t = Q−2P+X, h = maks |sᵢ|, G = 1−6/maks(6,h). C kanal ortalamasını çıkarır. Ortak parlaklık yine 16 terimli g. İstenen düzeltme

    d = g · 1 + G [(a + b h/(h+24)) C(s) + β C(ψ(t))]

ψ her kanalda ayrı çalışır. X ve Q sabitken g serbesttir. G ve h değişmez.

| Biçim | Bir kanaldaki ψ |
|---|---|
| Plain | t |
| Soft | t h/(h + abs(t) + 6) |
| Tent | işaret(t) maks(0, min(abs(t), abs(s)−abs(t))) |
| Peak | Tent içinde abs(s) yerine h |
| Fold | işaret(s) maks(0, abs(s)−abs(t)) |

Her fonksiyonun Lipschitz sabiti en fazla 1. Parçalı doğrusal olanlarda eğimler −1, 0 veya 1. Soft için türevin en büyük değeri h/(h+6). P’nin tek kanalı bir kod değişince t’nin yalnız o kanalı iki kod değişir. C’nin tek birim vektördeki normu √(2/3). Bu yüzden ortalaması çıkarılmış d’nin Öklid değişimi en fazla 2 |β| √(2/3).

[RGB sınırlandırması](PROJECTION.md) d ile kutudaki bir z arasındaki renk bileşeni uzaklığını en küçük yapar. Renk düzleminde bu, kapalı dışbükey C(kutu) kümesine en yakın noktayı bulmaktır. Q sabit kaldığı için iki uçta aynı kümeye izdüşüm yapılıyor. Bu işlem Öklid uzaklığını büyütmez. R−G veya B−G ölçüm vektörü √2 uzunluğunda. Her iki farkın değişimi böylece 4 |β| / √3 ile sınırlı. |β| ≤ 3/8 seçimi en fazla 0,866026 kod verir. Kanıt sürekli hesapta, tek P kanalı için ve hareket düzeltmesi yokken geçerlidir. Q, kutu veya geçmiş değiştiğinde ve yuvarlamadan sonra bu güvence yoktur.

## Ölçüm

[20 koşul](evidence/arborfit.json) beş yön, iki eğim sınırı ve iki N1 bütçesinden oluştu. Serbest katsayı eğim sınırını aştığında β sınırda sabitlendi ve dört hedef de β’nın katkısı kadar ötelenerek diğer katsayılar yeniden çözüldü. Tüm koşullar yedi eğitim sınamasını geçti. Bazı sınırlarda aynı katsayılar elde edildi. Her koşulu ayrı yöntem olarak saymıyoruz.

[32.768 merkez](arborstep.py) ve üç ayrı hareketin her birinde altı yön. 196.608 yönün tamamında sürekli P sınırı her ayarda doğrulandı. [Kayıt](evidence/arborstep.json) ayrıca V3’ün saklanan renk farkları değişmezken bir koddan fazla oynayan yeni olayları gösterir. Q ve ters hareket sütunlarında seçilen merkezler P’den farklıdır.

| Yön / sınır / N1 | Eğitim N3 | P ham tepe | P yeni | Q yeni | Ters yeni |
|---|---:|---:|---:|---:|---:|
| Fold / 0,125 / 7,43 | 3,89338 | 0,05476 | 0 | 486 | 701 |
| Fold / 0,125 / 7,46 | 3,83546 | 0,01617 | 1 | 459 | 638 |
| Soft / 0,125 / 7,46 | 3,82860 | 0,22246 | 37 | 357 | 434 |
| Plain / 0,375 / 7,46 | 3,82068 | 0,33111 | 503 | 220 | 158 |

Ham tepesi en küçük olanın dahi yuvarlamada bir olayı var. Fold’un P sütununda sıfır olan ayarı Q ve karşıt harekette geriliyor. Sonraki adım, [üç hareketi birlikte sınırlamak](SPRIG.md).
