# 20. seri · RGB kutusu içinde teğet renk adımı

**Gerçek kanal sınırları içinde, her eğitim pikseline iki bağımsız katsayı verilirse üç birleşik koşul birlikte sağlanabiliyor.** N1 üst sınırı 7,46 için en düşük N3 hatası yaklaşık **3,11225**, 7,38 için **3,34536** kod. [İlk sekiz denemedeki](evidence/tangentfit.json) X kaybı, bu geniş çözüm sınıfının zorunlu bir özelliği olarak açıklanamıyor.

Bu bir **FP64 sayısal tanı**. Her pikselde ortak kayma ve teğet katsayısı seçilirken NVIDIA hedeflerine doğrudan erişildi. Böyle bir çözüm eğitim görüntülerini ezberleyebilir. Kanal sınırlarına uyum, bu değerlerin çalışma sırasında eldeki girdilerden hesaplanabileceğini göstermiyor.

| N1 üst sınırı | Sayısal N3 alt sınırı | Uygun örneğin N3 hatası | Q uzaklığı | İkil fark, kod² | Kutu yüzündeki piksel |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 7,46 | 3,1122529121 | 3,1122529126 | 2,69102 | 3,08 × 10⁻⁹ altında | 160.437 |
| 7,38 | 3,3453617204 | 3,3453617210 | 2,67442 | 4,41 × 10⁻⁹ altında | 166.611 |

[Önceki yalnız parlaklık hesabında](GREYBOX.md) aynı kutu ve aynı eşiklerde alt sınırlar 3,43655 ve 3,79068 koddu. Teğet adımına izin verince ideal hata sırasıyla 0,32429 ve 0,44532 kod düştü.

## On altı ortak terimle fark

[Tangentfit](tangentfit.py) her piksele ayrı katsayı vermek yerine 16 ortak parlaklık terimiyle birlikte 1, 2, 4 veya 8 teğet terimini üç stilde aynı ağırlıklarla kullanıyor. Her satır ilgili deneyin ilk denemesi. Ham N3, katsayıları yuvarlamadan ve RGB kutusunu uygulamadan önceki doğrusal çözüm. Son N3 ise katsayılar 1/8192 adımına yuvarlanıp `admit` uygulandıktan sonra, FP16 saklama öncesindeki sonuç. X açığı 14,03 − RMS(Y−X). İki fark sütunu ilgili N3 değerinden yukarıdaki serbest piksel örneğinin N3 hatası çıkarılarak hesaplandı.

| N1 sınırı | Teğet terimi | Ham N3 | Son N3 | X açığı | Ham fark | Son fark |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 7,46 | 1 | 4,02168 | 4,04427 | 0,12429 | 0,90943 | 0,93202 |
| 7,46 | 2 | 4,00634 | 4,02039 | 0,08605 | 0,89408 | 0,90814 |
| 7,46 | 4 | 3,97629 | 3,99542 | 0,07972 | 0,86403 | 0,88317 |
| 7,46 | 8 | 3,97280 | 3,99063 | 0,08040 | 0,86055 | 0,87838 |
| 7,38 | 1 | 4,32382 | 4,31484 | 0,17449 | 0,97846 | 0,96948 |
| 7,38 | 2 | 4,29774 | 4,28425 | 0,12385 | 0,95238 | 0,93889 |
| 7,38 | 4 | 4,22894 | 4,22792 | 0,10782 | 0,88358 | 0,88255 |
| 7,38 | 8 | 4,22579 | 4,22388 | 0,10787 | 0,88043 | 0,87852 |

En zengin ham çözümün yaklaşık 0,86 ve 0,88 kodluk farkı kutu uygulanmadan önce de var. Kutu ve yuvarlama toplam N3 hatasını daha az değiştiriyor, fakat X koşulu sekiz satırda da kaçıyor. Bu iki kısıt kümesi farklı olduğu için farklar gerçekleşebilir kazanç sayılmaz. İlk çözümdeki etki kaybı veya sonraki denemelerdeki çözücü hatası, aynı 16 terimle başka bir uygun nokta bulunamayacağını kanıtlamaz.

## Uygun çıkışların tanımı

Seviye 3,00 ve [faz sıfır](calibration.py) kullanıldı. Standard, Natural ve Cinematic stillerinde 32’şer bölgenin her birinde 108 × 108 piksel, toplam 1.119.744 gözlem var. X giriş, Q ikinci ara görüntü, N1 ve N3 NVIDIA karşılaştırma görüntüleri. Bütün uzaklıklar eşit ağırlıklı RGB kanallarının RMS değeri, birim 8 bit kod.

O(Q) = (R−G, B−G) = (r,b). Üç kanaldan ortalamasını çıkarma işlemine C denirse

```text
t = C(−b, 0, r)
Y = Q + g · (1,1,1) + k t
```

olur. O(Y) = (r,b) + k(−b,r) olduğu için uzunluğun karesi (1+k²)(r²+b²). Renk farkı kuralı tam aritmetikte uzunluğu küçültmez. Gri Q bulunan 4.266 gözlemde t sıfır ve yalnız ortak kayma mümkün. [Kanal kutusunun](rgbprojection.py) alt ve üst sınırları Q’ya göre hesaplandı. Her kanalda lo ≤ Y−Q ≤ hi zorunlu.

Amaç RMS(Y−N3) değerini en aza indirmek. Üç stili birleştiren koşullar RMS(Y−N1) ≤ L, RMS(Y−X) ≥ 14,03 ve RMS(Y−Q) ≥ 1,94. Son iki koşul küre dışını gerektiriyor. Sorun bu nedenle genel olarak konveks değil.

## Sayısal doğrulama

Her hedef T için f_T = RMS(Y−T)². [Betik](tangentbox.py) uygun herhangi bir çıkış için f_N3 değerinden büyük olamayacak şu yardımcı fonksiyonu kullanıyor.

```text
D = f_N3 + λ₁(f_N1−L²) − λₓ(f_X−14,03²) − λq(f_Q−1,94²)
K = 1 + λ₁ − λₓ − λq
```

Çarpanlar negatif değil ve K > 0. İki çözümde de λq = 0, çünkü Q uzaklığı alt sınırın üzerinde. 7,46 için (λ₁, λₓ) yaklaşık (1,066073, 0,471740), 7,38 için (1,495099, 0,708973). Arama sırasında N1 ve X için yaklaşık 2 × 10⁻⁹ kod² iç pay kullanıldı. Son denetim özgün koşullarda yapıldı.

Gri olmayan piksellerde t, kanal RMS değeri bir olacak biçimde ölçeklendi. Bu yön ile ortak kayma yönü birbirine dik. İki katsayı için altı kanal eşitsizliğinin kesişimi kapalı bir çokgen veya onun doğru ve nokta gibi özel durumları. K pozitif olduğu için D’nin piksel başına en küçük değeri, serbest merkezin bu çokgendeki en yakın noktasından elde edilir. Merkez içeride değilse altı olası kenar parçasına dik izdüşümler alınıp uçlara sınırlandırılır. Gri piksellerde hesap tek boyutlu bir aralığa iner.

Ek denetimde her pikselin çözüm noktasındaki doğrusal alt tahmin, çokgenin bütün uçlarında sınandı. Konveks karesel fonksiyon bu doğrusal tahminin üzerinde kaldığından, olası iyileşmenin üst sınırı D’den çıkarılarak sayısal alt sınır elde edildi. İki deneyde de bu düzeltme 5,44 × 10⁻¹⁶ kod² altında. [Kayıt](evidence/tangentbox.json) doğrudan kanal uzaklıklarını, çarpanları, kutu hatalarını ve karşılaştırma satırlarını içeriyor.

Gerçek `tangentfit.admit` ile en büyük kanal farkı ve kutu taşması 3,56 × 10⁻¹⁵ kod altında. Renk uzunluğu kaybı 7,11 × 10⁻¹⁵ kod altında. Kutu yüzü sayımı 10⁻¹⁰ kod yakınlığı kullanıyor. Bu kontroller kayan nokta duyarlığıyla sınırlı.

Birleşik X ve N1 eşikleri her stili ayrı korumuyor. Örneğin L = 7,46 için Natural’da N1 hatası 7,95289, Standard’da X uzaklığı 13,93515 kod. Eğitim dışı bölgeler, teğet katsayılarının girdiden tahmini, geçmiş, saklama ve GPU uygulaması bu ölçümün dışında.

## Tekrarlama

Odak dizininde ilk iki Python komutu [dört sentetik testi](test_tangentbox.py) ve kaydın sayısal tutarlılığını sınar. `--check` özgün piksellerde kayıtlı çarpanlarla hesabı yeniden kurar. Son komut çarpanları baştan arayıp kayıt üretir.

```sh
source /workspace/scratch/env.sh
DATA=/workspace/scratch/data
taskset -c 0 python3 -B test_tangentbox.py
taskset -c 0 python3 -B tangentbox.py
taskset -c 0 python3 -B tangentbox.py --check "$DATA"
taskset -c 0 python3 -B tangentbox.py "$DATA"
```
