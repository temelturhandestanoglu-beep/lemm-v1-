# Sector’ın N3 avantajı nereden geliyor?

**Beş yöntemde de aynı 96 eğitim bölgesini ölçtük. Sector’ın ortalama N3 hatasını düşüren başlıca etken üç kanala ortak parlaklık bileşeni.** Sector, Mica’ya göre bu bileşende 0,87592 kod² kazanırken renk hatası 0,25649 kod² arttı. Net fark 0,61943 kod². Larch’a göre parlaklık kazancı 2,12835 kod², renk kaybı 0,42833 kod². Renk farklarının yönü ve uzunluğu her bölgede aynı ölçüde iyileşmedi.

## Sabit formüllerin karşılaştırması

Seviye 3,00, tam güven, geçmiş kapalı. X giriş, P ve Q ilk iki ara görüntü, Y yöntem çıktısı, N1 ve N3 NVIDIA karşılaştırmaları. Tablodaki ilk dört uzaklık 8 bit kod cinsinden RMS. Son iki sütun 96 bölgenin kaçında Sector’ın N3 hatasının ilgili yöntemden daha küçük veya daha büyük olduğunu gösteriyor.

| Yöntem | N1 | X | Q | N3 | Sector daha iyi | Sector daha kötü |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Sector | 7,45396 | 14,03285 | 1,94156 | 3,79461 | — | — |
| Ellipse | 7,45599 | 14,03126 | 1,94062 | 3,80410 | 65 | 31 |
| Mica | 7,44932 | 14,03150 | 1,94050 | 3,87537 | 57 | 39 |
| Jasper | 7,37241 | 14,06010 | 1,97288 | 4,14064 | 84 | 12 |
| Larch | 7,37506 | 14,04693 | 1,94265 | 4,01237 | 68 | 28 |

[Sector ve Ellipse](bandmodel.py), [22 RGB vektörünü ve bunların 22 kanal ortalamasını](bandbasis.py) kullanıyor. Sector’da öğrenilmiş düzeltme doğrudan kanal sınırlarına giriyor. Ellipse’te düzeltme, ölçülen katkının yönüne ve genliğine bağlı olarak (Q−X)/2 ile karıştırılıyor. İki yöntemin öğrenilmiş katsayıları da farklı. [Mica](supportmodel.py) tam güven ve geçmişsiz durumda Helium merkezine eşit. [Jasper](lockmodel.py) ve [Larch](grovemodel.py) ise 7,38’lik daha sıkı N1 hedefiyle seçilmişti. Sector’ın N1 hatası bu iç hedefin üstünde. Dolayısıyla sonuç farkını yalnız terim sayısına ya da tek bir formül değişikliğine bağlayamayız.

## Hata karesini ayırma

Her pikselde e = Y−N3, m(e) üç kanalın aritmetik ortalaması, C(e) = e−m(e). Kanal başına ortalama kare hata tam olarak m(e)² + ‖C(e)‖²/3. Buradaki parlaklık ortak kanal kaymasıdır. Görsel algıya göre ağırlıklandırılmış parlaklık ölçülmedi.

| Yöntem | Toplam | Ortak parlaklık | Renk | Rengin genlik payı | Rengin yön payı |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sector | 14,39909 | 10,92743 | 3,47166 | 2,64248 | 0,82918 |
| Ellipse | 14,47115 | 10,99899 | 3,47216 | 2,63302 | 0,83914 |
| Mica | 15,01852 | 11,80335 | 3,21517 | 2,44967 | 0,76550 |
| Jasper | 17,14488 | 13,74954 | 3,39534 | 2,57778 | 0,81756 |
| Larch | 16,09912 | 13,05579 | 3,04333 | 2,24305 | 0,80028 |

Bütün sütunlar kod². Rengin genlik payı (‖C(Y)‖−‖C(N3)‖)²/3. Yön payı renk hatasından bu payın çıkarılmasıyla bulunur. Sıfıra yakın vektörlerde açı büyük olsa bile yön payı küçük kalabilir.

Sector her üç stilde de bu beş yöntem arasındaki en düşük ortak parlaklık hatasını verdi. Natural’da Mica’nın renk avantajı parlaklık farkını aştı. Cinematic’te de Ellipse öne geçti.

| Stil · 32 eğitim bölgesi | Sector N3 | Ellipse N3 | Mica N3 | Jasper N3 | Larch N3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Standard | 4,21914 | 4,22360 | 4,40988 | 4,45464 | 4,58394 |
| Natural | 3,77572 | 3,80167 | 3,75726 | 4,24291 | 3,96958 |
| Cinematic | 3,33767 | 3,33496 | 3,38991 | 3,68626 | 3,39519 |

## Q zaten hedefteyken ne oluyor?

Bu bölüm ve açı ölçümleri için önceki [renk uzunluğu tanısını](chromaloss.py) izleyerek O(z) = (R−G, B−G) kullanıldı. ‖O(z)‖ renk farkının uzunluğu. Yukarıdaki RGB hata karesinin dik ayrıştırması C ile hesaplanıyor. O ve C farklı ölçüler.

Üç stilde 1.119.744 gözlem var. Son üç sütunda sırasıyla Q ve N3’ün renk uzunluğu, renk vektörü veya tam RGB değeri başlangıçta eşitken çıkışın renk uzunluğunu azalttığı gözlemler sayılıyor. Bu kümeler iç içe ve toplanmamalı.

| Yöntem | Q’ya göre azalan | N3 uzunluğuna yaklaştıran | Uzaklaştıran | Uzunluk eşit · 229.357 | Vektör eşit · 218.624 | RGB eşit · 76.719 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Sector | 716.484 | 399.336 | 317.148 | 120.176 | 114.795 | 38.269 |
| Ellipse | 695.960 | 399.007 | 296.953 | 117.883 | 112.499 | 37.362 |
| Mica | 810.167 | 422.747 | 387.420 | 135.009 | 128.951 | 43.309 |
| Jasper | 948.132 | 463.421 | 484.711 | 173.652 | 166.576 | 54.899 |
| Larch | 656.650 | 413.735 | 242.915 | 109.541 | 104.025 | 33.385 |

Sector, Q = N3 olan 76.719 gözlemin 38.269’unda renk uzunluğunu düşürdü, 34.870’inde yükseltti. Her iki değişiklik de hedef uzunluğundan uzaklaştırdı. Bu kümede renk hata karesi Sector’da 0,24480, Mica’da 0,04987 kod². Mica daha fazla gözlemde uzunluğu düşürse de toplam renk hatası daha küçük. Yalnız kayıp sayısını izlemek değişimin büyüklüğünü ve yönünü gözden kaçırır.

## Açı değişikliği hedefe yaklaşıyor mu?

Q, Y ve N3’ün renk vektörleri sıfırdan farklıyken iki vektör arasındaki küçük açıyı derece cinsinden ölçtük. Yön değişimi sayacı, Q ile Y arasında 1° üzerinde açı gördüğümüz yerleri kapsıyor. Son iki sütun bu yerlerde Y’nin N3’e göre açı hatasında Q’ya kıyasla iyileşme veya gerileme sayısı.

| Yöntem | Geçerli | Q hatası | Y hatası | Yön değişen | Daha yakın | Daha uzak |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Sector | 1.112.851 | 8,93° | 9,96° | 836.347 | 371.595 | 464.752 |
| Ellipse | 1.112.849 | 8,93° | 10,03° | 813.380 | 354.842 | 458.538 |
| Mica | 1.112.851 | 8,93° | 9,17° | 625.640 | 285.380 | 340.260 |
| Jasper | 1.112.851 | 8,93° | 9,43° | 510.074 | 199.857 | 310.217 |
| Larch | 1.112.851 | 8,93° | 9,41° | 630.329 | 249.107 | 381.222 |

Q ile N3 açısının başlangıçta 5° üzerinde olduğu 555.732 gözlemde Sector ortalama açı hatasını 16,38°’den 15,22°’ye indirdi. Yönün 1° üzerinde değiştiği bu alt kümede 276.002 iyileşme ve 165.638 gerileme görüldü. Alt küme hedef görüntüyle seçildiği için çalışma sırasında bu seçimi yapabildiğimizi göstermiyor.

## Düşük ve yüksek genlik

Aşağıdaki eşikler tanıyı ayrıntılandırmak için seçildi. Giriş ve ara görüntüde düşük renk uzunluğu en fazla 4, yüksek renk uzunluğu en az 64 kod. Zayıf net etki, Q−X farkının her kanalda en fazla 2 kod olması. Kümeler örtüşebilir. Açı ortalamaları yalnız geçerli gözlemlere ait.

| Sector alt kümesi | Gözlem | N3 karesi | Parlaklık | Renk | Q açısı → Y açısı | Uzunluğu azalan | Hedefe yaklaşan azalma |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| X düşük | 68.517 | 3,87046 | 2,47101 | 1,39945 | 15,97° → 18,64° | 31.275 | 6.280 |
| X yüksek | 125.448 | 40,20267 | 28,27274 | 11,92993 | 4,33° → 4,04° | 121.173 | 105.624 |
| Q düşük | 59.058 | 3,33649 | 2,21497 | 1,12152 | 19,51° → 25,16° | 20.682 | 3.768 |
| Q yüksek | 18.305 | 45,48184 | 30,04427 | 15,43757 | 3,91° → 3,19° | 14.103 | 11.597 |
| Zayıf net etki | 165.809 | 2,90149 | 2,01294 | 0,88855 | 11,30° → 13,47° | 80.722 | 28.591 |

**Genliğin düştüğü her pikselde N3’ten uzaklaşılmıyor.** Yüksek X grubunda azalmaların %87,2’si N3 uzunluğuna yaklaştırdı. Düşük X grubunda bu oran %20,1. Düşük Q grubunda Sector’ın renk hata karesi 1,12152 kod² iken Mica’nınki 0,84355. Zayıf net etkide Mica’nın toplam N3 karesi de daha düşük, 2,66033 kod². Çok kısa vektörlerde bir kodluk oynama bile açıyı büyütebildiğinden açı ve hata karesi birlikte okunmalı.

## Denetim ve tekrar

[Betik](sectorprobe.py) yalnız [faz sıfırın](calibration.py) üç stildeki 32’şer 108 × 108 bölgesini okuyor. Özgün X, P, Q değerleriyle her yöntemin sınırlama sonrası FP64 çıkışı yeniden üretildi. [Bandfit](evidence/bandfit.json), [Helium’un 28 yönlü çözümü](evidence/sensitivity.json), [Jasper’ın izdüşümü](evidence/lockfit.json) ve [Larch’ın 16 terimli izdüşümü](evidence/sparsegrey.json) ile 20 birleşik puan arasındaki en büyük mutlak fark 1,78 × 10⁻¹⁵ kodun altında. Yöntemler NVIDIA hedeflerini girdi olarak almıyor. Sıfır ve yön karşılaştırmalarında 10⁻⁹, bölge gerilemelerinde 10⁻⁹ kod² tolerans var.

[Sayısal kayıt](evidence/sectorprobe.json) her stilin ayrı ölçülerini, bölgesel N3 karelerini, karşılaştırma farklarını ve kaynak özetlerini içeriyor. Tek sahnenin eğitim görüntülerine ait bu tanıda yeni bir model, değerlendirme bölgesi veya hareket sınavı kullanılmadı. Sonuçlar daha önceki yöntemler arasındaki ölçülebilir farkları açıklıyor. Bir terimi kaldırmanın etkisi bu karşılaştırmadan tek başına çıkarılamaz.

Odak dizininde ilk iki Python komutu [birim testlerini](test_sectorprobe.py) ve sayısal kaydı denetler. `--check` görüntülerle yeniden hesaplayıp mevcut kaydı değiştirmeden karşılaştırır. Son komut kaydı üretir.

```sh
source /workspace/scratch/env.sh
DATA=/workspace/scratch/data
taskset -c 1 python3 -B test_sectorprobe.py
taskset -c 1 python3 -B sectorprobe.py
taskset -c 1 python3 -B sectorprobe.py --check "$DATA"
taskset -c 1 python3 -B sectorprobe.py "$DATA"
```
