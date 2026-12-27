# 19. seri öncesi · Tek Q katsayısı ve giriş rengi

**İki ara geçiş X’i değiştirmediğinde çıkışın da aynı kalması isteniyorsa, sabit bir X renk düzeltmesinin bedeli yüksek.** Yalnız giriş rengine bağlı terimleri kullanan 20 çözüm, P = Q = X koşulunda 373.248 konumun 112.294 ile 196.546 arasındaki bir bölümünde en az bir RGB8 kanalını değiştirdi. Bu terimleri kaldırıp Q’nun renk katsayısını serbest bırakmak aynı denemede bütün konumları korudu.

N1 üst sınırı 7,46 iken X renk terimi olmadan Q katsayısı α = 1,09373 seçildiğinde doğrusal N3 alt sınırı 3,84431 kod. Tek X renk terimi ve sabit α = 1 ile 3,83672 kod. Aradaki fark yalnız 0,00760 kod. **Gerçek RGB sınırlamasından sonra iki çözüm de X ve Q için gereken etkiye ulaşmadı.** Bu çalışma sabit katsayıları sınayan bir eğitim tanısı.

## Veriler ve kısıtlar

[Hesap](anchorbound.py) yalnız [faz sıfırın](calibration.py) 96 eğitim bölgesini kullanıyor. Standard, Natural ve Cinematic stillerinin her birinde 32 × 108 × 108 piksel var. Konum konum aynı X dizisi üç kez gözleniyor. N1 ve N3, NVIDIA karşılaştırma görüntüleri. X giriş, P ve Q sırasıyla ilk iki ara görüntü. Uzaklıklar bütün RGB kanalları üzerinde eşit ağırlıklı RMS, birim 8 bit kod. Sabit katsayılar üç stilde ortak.

Amaç RMS(Y−N3) değerini en aza indirmek. Üç koşul bütün eğitim örneklerine birlikte uygulanıyor.

- RMS(Y−N1) ≤ 7,46 veya sıkı deneyde 7,38.
- RMS(Y−X) ≥ 14,03.
- RMS(Y−Q) ≥ 1,94.

## Renk ve ortak kayma nasıl ayrıldı?

Bir RGB vektörünün kanal ortalamasına m, her kanalından bu ortalamanın çıkarılmasına C diyelim. s = Q−X ve t = (Q−P)−(P−X). Sınırlama öncesinde çıkış

```text
Y = Q + L(X,s,t) · (1,1,1) + F(X) + (α−1) C(s)
```

biçiminde. L, [önceki 44 sütunun](sensitivity.py) sıfırdan sayılan 1, 3, …, 43 indekslerindeki 22 ortak yönün doğrusal birleşimi. F yalnız X’ten hesaplanan, kanal ortalaması sıfır olan vektörlerin doğrusal birleşimi. Sabit deneyde α = 1. Serbest deneyde C(s) için tek bir ek ağırlık var. Dolayısıyla aynı X’e sahip iki örnek arasında C(Y−X) farkı, C(Q−X) farkının α katı. Bu ilişki sınırlama öncesinde geçerli. α bütün RGB değerlerinin veya son geçişin güç çarpanı olarak yorumlanamaz.

X için ilk satırdan başlanıp sonraki her satırda önceki yönler tutuldu. Burada X, P, Q 0–1 aralığında. h = C(X), d = 32 / (255 m(X) + 32), c = 18² / (255² ‖h‖² + 18²). Norm üç kanalın Öklid normu.

| F için yön sayısı | Eklenen vektörler |
| ---: | --- |
| 0 | F = 0 |
| 1 | h |
| 3 | dh, ch |
| 6 | cdh, k = C(h²), dk |
| 9 | r = (hG−hB, hB−hR, hR−hG), dr, cr |
| 15 | u = (hR−hG)(1,−1,0), v = (hB−hG)(0,−1,1), du, dv, cu, cv |

Kareler bileşen bazında. Bütün terimler aynı pikselden hesaplanıyor. İki geçiş de etkisizken s = t = 0, dolayısıyla 22 ortak yön ve C(s) tam sıfır. Geriye yalnız F(X) kalıyor. Her X için bu durumda Y = X garantisi, **F(X) = 0** gerektiriyor. F’yi geçiş büyüklüğüne bağlı bir ağırlıkla söndürmek mümkün, ancak böyle bir düzeltme artık yalnız X’e bağlı olmaz. Bu deneyde böyle bir ağırlık kullanılmadı.

## Sınırlama öncesi N3 alt sınırları

Her N1 sınırı altında solda α = 1 için N3, ortada serbest deneyin α değeri, sağda bu katsayının verdiği N3 var. Her satırda aynı 22 ortak yön kullanıldı.

| X yönü | 7,46 · N3 (α = 1) | 7,46 · α | 7,46 · N3 (serbest) | 7,38 · N3 (α = 1) | 7,38 · α | 7,38 · N3 (serbest) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 4,09457 | 1,09373 | 3,84431 | 4,46725 | 1,11217 | 3,99550 |
| 1 | 3,83672 | 1,03010 | 3,83459 | 3,99083 | 1,04715 | 3,98529 |
| 3 | 3,83329 | 1,01786 | 3,83265 | 3,98757 | 1,03924 | 3,98430 |
| 6 | 3,83278 | 1,01756 | 3,83216 | 3,98659 | 1,03881 | 3,98342 |
| 9 | 3,83277 | 1,01776 | 3,83215 | 3,98647 | 1,03933 | 3,98324 |
| 15 | 3,83139 | 1,01605 | 3,83089 | 3,98475 | 1,03734 | 3,98187 |

İlk X yönü α = 1 iken N3 sınırını 7,46’da 0,25785 kod, 7,38’de 0,47642 kod düşürdü. Kalan 14 yönün ilave kazancı sırasıyla 0,00532 ve 0,00608 kod. İlk yönün katsayısı −0,04264 ve −0,05028. Bu değerler P = Q = X olsa da renkleri kanal ortalamasına yaklaştırıyor.

[Serbest grup hesabında](COLOURFLOOR.md) α = 1 ve N1 üst sınırı 7,46 için 2,94052 kod bulunmuştu. O hesap her örnekte ortak kaymayı ve her RGB8 değerinde renk düzeltmesini bağımsız seçebiliyordu. Burada kayma 22 yön ve renk düzeltmesi en çok 15 yön ile sınırlı. İki deney arasındaki fark, bu iki kısıtın toplam etkisini içeriyor.

## Sabit katsayılarla gerçek sınırlama

[Kanal sınırları](rgbprojection.py) kullanılarak aynı doğrusal düzeltme Δ = Y−Q için son çıkış `Q + protect(Q, Δ)` biçiminde hesaplandı. Katsayılar sınırlamaya göre yeniden öğrenilmedi. Aşağıdaki N3, N1, X ve Q sütunları bu son çıkışın ilgili görüntülere uzaklığı. Son iki sütunda yalnız giriş X kullanılarak P = Q = X karşı deneyi yapıldı. X aynı olduğu için 373.248 konum bir kez sayıldı. RGB8 değişen, en yakın tam koda yuvarlandığında en az bir kanalı değişen konum sayısı.

| N1 sınırı | X yönü | α | N3 | N1 | X | Q | P = Q = X sapması | RGB8 değişen |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 7,46 | 0 | 1,00000 | 4,12225 | 7,28610 | 13,83439 | 1,97887 | 0,00000 | 0 |
| 7,46 | 1 | 1,00000 | 3,84330 | 7,44827 | 14,01494 | 1,91795 | 1,00579 | 173.854 |
| 7,46 | 15 | 1,00000 | 3,83330 | 7,44967 | 14,01728 | 1,91818 | 1,02391 | 130.429 |
| 7,46 | 0 | 1,09373 | 3,84742 | 7,44905 | 14,01888 | 1,91242 | 0,00000 | 0 |
| 7,46 | 1 | 1,03010 | 3,83797 | 7,45092 | 14,01866 | 1,91660 | 0,71160 | 141.968 |
| 7,46 | 15 | 1,01605 | 3,83164 | 7,45096 | 14,01900 | 1,91768 | 0,86885 | 125.680 |
| 7,38 | 0 | 1,00000 | 4,44372 | 7,13343 | 13,75355 | 2,10840 | 0,00000 | 0 |
| 7,38 | 1 | 1,00000 | 3,98822 | 7,37858 | 14,02091 | 1,92019 | 1,19122 | 196.546 |
| 7,38 | 15 | 1,00000 | 3,97782 | 7,38061 | 14,02413 | 1,92170 | 1,21018 | 144.850 |
| 7,38 | 0 | 1,11217 | 3,98714 | 7,38119 | 14,02763 | 1,91331 | 0,00000 | 0 |
| 7,38 | 1 | 1,04715 | 3,97805 | 7,38335 | 14,02808 | 1,91783 | 0,72628 | 142.540 |
| 7,38 | 15 | 1,03734 | 3,97244 | 7,38417 | 14,02919 | 1,92028 | 0,84929 | 134.180 |

Tam duyarlıklı 24 çözümün tümü sınırlama öncesinde koşulları sağladı. Sınırlama sonrasında 24’ünde X, 22’sinde Q ve 10’unda N1 koşulu ihlal edildi. X koşuluna en yakın sonuç 14,029702. Kayıtta katsayıların 1/8192 adımına yuvarlandığı ayrı bir tekrar da var. Yuvarlama son N3 ölçüsünü en çok 0,00081 kod değiştirdi. Yuvarlanmış 24 çözümde de üç koşulu birlikte sağlayan çıkmadı.

Bu başarısızlık aynı yönlerle başka katsayıların olamayacağını kanıtlamıyor. Doğrusal en iyi çözüm sınırlama öncesine ait. `protect` doğrusal uzayın dışına çıkabilir ve sınırlamadan sonra bazı N3 değerleri daha düşük görünürken etki koşulları kaçabilir. Katsayılar tek sahnenin üç stilinde hesaplandı. Stil başına ayrı kısıtlar, ayrılan bölgeler, hareket, FP16 ve donanım bu deneyin dışında.

## Denetim ve tekrar

[Gram matrisleri](evidence/anchorbound.json) stil başına ayrı toplandı. Ortak yönler ve hedefler [önceki faz sıfır kaydıyla](evidence/stylebound.json) karşılaştırıldı. [İzdüşüm hesabı](tonalbound.py) ile [etkin küre denetimi](frontier.py) birlikte kullanıldı. 24 çözümde amaç değerinin karesi ile ikil alt sınır arasındaki en büyük mutlak fark 1,21 × 10⁻¹³ kod² altında. Yalnız α = 1 ve F = 0 olan iki çözümde Q alt sınırı etkin değildi. Diğer 22 çözümde üç koşul da etkin.

Kayıttaki `solution` sınırlama öncesi çözümü, `exact` tam duyarlıklı katsayılarla ve `rounded` yuvarlanmış katsayılarla yapılan ölçümleri içeriyor. Dört uzaklığın sırası N3, N1, X, Q. `pooled` ortak ölçüm, `styles` stil sonuçları, `unchanged` ise P = Q = X deneyi. Yalnız kayıt denetimi Gram çözümlerini ve ölçülerin tutarlılığını tekrar sınar. Piksel düzeyindeki sınırlamayı yeniden hesaplamak için veri dizinini verin.

```sh
source /workspace/scratch/env.sh
taskset -c 0 python3 -B test_anchorbound.py
taskset -c 0 python3 -B anchorbound.py
taskset -c 0 python3 -B anchorbound.py /workspace/scratch/data
```
