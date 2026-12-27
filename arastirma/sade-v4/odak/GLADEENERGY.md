# Glade · NVIDIA karşılaştırması ve renk yönü

**3,00 tam güvende Ash ve Birch, 288 bölgenin birleşik N1 ve N3 hatalarını V3’e göre sırasıyla 0,00571 ve 0,04492 kod düşürdü. Üç stilin hiçbirinde iki hata birlikte düşmedi.** N3 kazancı Natural’dan, N1 kazancı Standard ve Cinematic’ten geldi. N3 hatası 191 bölgede, N1 hatası 59 bölgede arttı. X ve Q’ya uzaklıklar birleşik ölçümde arttı ancak sırasıyla 203 ve 144 bölgede azaldı.

Beech ve Maple’da N1 hatası 0,03599 kod düştü, N3 hatası 0,00343 kod arttı. N3 hatası 205 bölgede arttı. Bu sonuçlar için yalnız bir sahnenin üç stili kullanıldı.

**Renk normunun artması yönün korunduğunu göstermiyor.** Ash’te renk normu artan ve açısı tanımlı 260.668 pikselin 137.938’inde renk yönü N3’ten uzaklaştı. Elm’de bu sayı 450.148’di. Yalnız 1° üzerindeki bozulmaları sayınca Ash’te 73.105, Elm’de 69.311 piksel bulundu. Ash’in toplam RGB hatası Elm’e göre daha düşükken N3 renk hatası 2,7459’dan 2,8608’e yükseldi. Q ile N3 baştan birebir eşken norm artışıyla birlikte açı bozulması Ash’te 3.360, Elm’de 41.830 pikselde görüldü.

**İlk kare onarımının sonucu slota göre değişti.** Geçmiş geçersiz ve giriş özgünken Birch’in N3 hatası Ash’e göre slot 0’da 4,0138’den 4,0705’e çıktı, slot 1’de 3,9203’e indi. N1 iki slotta da arttı. Eksiltilmiş girdide her iki çiftte de N3 hatası iki slotta yükseldi. Geçerli geçmişte, yeni yüzey işareti açıkken ve kapalıyken çiftlerin üyeleri bit düzeyinde aynı çıktıyı verdi.

## Sonuçlar

Eğitim olarak işaretlenmeyen sonuçlar 288 değerlendirme bölgesine aittir. Uzaklıklar 0–255 ölçeğinde RMS kod değerleridir. İki değerli hücreler slot 0 / slot 1 sırasındadır. Beş ana koşulun tümünde hem eğitimde hem değerlendirmede Ash ile Birch ve Beech ile Maple bit düzeyinde aynı çıktıyı verdi. Bu tablolarda çiftlerden yalnız ilk üyeler yer alıyor. N3 gerilemesi tam güvende V3’e göre, ek altı koşulda Birch için Ash’e ve Maple için Beech’e göre sayılıyor.

### Stile göre V3’ten fark

N1 ve N3’te eksi değer hata düşüşü, X ve Q’da eksi değer etki düşüşü demektir. Her stilin 96 değerlendirme bölgesi vardır. Her iki çift de N1, X ve Q için üç stilin dokuz göreli koşulundan dördünü sağladı.

| Yöntem | Stil | ΔN1 | ΔN3 | ΔX | ΔQ |
| --- | --- | ---: | ---: | ---: | ---: |
| Ash | Standard | −0,16821 | +0,05251 | −0,02007 | −0,06420 |
| Ash | Natural | +0,22460 | −0,23255 | +0,26810 | +0,35190 |
| Ash | Cinematic | −0,07269 | +0,03678 | +0,03748 | +0,11687 |
| Beech | Standard | −0,19420 | +0,10999 | −0,01199 | −0,05092 |
| Beech | Natural | +0,17899 | −0,18817 | +0,24497 | +0,32879 |
| Beech | Cinematic | −0,09101 | +0,07856 | +0,04541 | +0,12739 |

### Eğitimde tam güven

| Yöntem | Y−N1 | Y−N3 | Y−X | Y−Q | Stil koşulları |
| --- | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,4734 | 3,8852 | 13,9541 | 1,8034 | 2/9 |
| Jasper | 7,3724 | 4,1406 | 14,0601 | 1,9729 | 9/9 |
| Elm | 7,4553 | 3,8285 | 14,0341 | 1,9405 | 4/9 |
| Pine | 7,3723 | 4,0104 | 14,0444 | 1,9401 | 4/9 |
| Ash | 7,4525 | 3,8237 | 14,0377 | 1,9413 | 4/9 |
| Beech | 7,4241 | 3,8682 | 14,0357 | 1,9407 | 4/9 |

### Değerlendirmede tam güven

| Yöntem | Y−N1 | Y−N3 | Y−X | Y−P | Y−Q | N3 renk | N3 ayrıntı | N3 gerileyen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,6103 | 4,0588 | 14,3412 | 7,6219 | 1,8266 | 2,7826 | 2,7047 | 0 |
| Jasper | 7,6375 | 4,2599 | 14,5743 | 7,5867 | 2,0906 | 2,7912 | 2,7177 | 247 |
| Elm | 7,6111 | 4,0216 | 14,4320 | 7,5716 | 1,9674 | 2,7459 | 2,6821 | 197 |
| Pine | 7,5264 | 4,2067 | 14,4484 | 7,4709 | 1,9648 | 2,6549 | 2,7142 | 220 |
| Ash | 7,6046 | 4,0138 | 14,4345 | 7,5621 | 1,9686 | 2,8608 | 2,6549 | 191 |
| Beech | 7,5743 | 4,0622 | 14,4323 | 7,5242 | 1,9674 | 2,8773 | 2,6511 | 205 |

### Tüm merkezlerde norm artışı ve açı

| Yöntem | Merkez | Açı tanımlı | Artan | Artan ve tanımlı | Açı kötü | 1° üzeri kötü | Açı iyi |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 3.359.232 | 3.336.252 | 935.634 | 927.934 | 636.298 | 331.790 | 275.202 |
| Elm | 3.359.232 | 3.336.254 | 771.474 | 765.479 | 450.148 | 69.311 | 285.546 |
| Pine | 3.359.232 | 3.336.254 | 772.607 | 766.595 | 452.661 | 114.713 | 284.149 |
| Ash | 3.359.232 | 3.336.254 | 261.696 | 260.668 | 137.938 | 73.105 | 121.991 |
| Beech | 3.359.232 | 3.336.254 | 269.057 | 268.004 | 143.644 | 90.033 | 123.621 |

### Q ile N3 birebir eşken norm artışı ve açı

| Yöntem | Merkez | Açı tanımlı | Artan | Artan ve tanımlı | Açı kötü | 1° üzeri kötü | Açı iyi |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 256.654 | 255.066 | 67.450 | 67.067 | 65.768 | 19.419 | 0 |
| Elm | 256.654 | 255.066 | 45.036 | 44.729 | 41.830 | 5.406 | 0 |
| Pine | 256.654 | 255.066 | 45.093 | 44.786 | 41.887 | 9.265 | 0 |
| Ash | 256.654 | 255.066 | 3.389 | 3.376 | 3.360 | 1.918 | 0 |
| Beech | 256.654 | 255.066 | 3.421 | 3.408 | 3.392 | 2.299 | 0 |

### Renk normu düşenler

İlk dört veri sütunu sürekli çıktıyı, son ikisi değerlendirmede saklanan RGB8 çıktısını gösteriyor.

| Yöntem | Eğitim · toplam | Eğitim · Q=N3 | Değerlendirme · toplam | Değerlendirme · Q=N3 | RGB8 · toplam | RGB8 · Q=N3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Ash | 370.645 | 2.558 | 1.226.258 | 8.459 | 1.068.636 | 5.221 |
| Beech | 369.759 | 2.578 | 1.218.897 | 8.427 | 1.087.198 | 5.710 |

### N3 karesel hatasının bileşenleri (kod²)

| Yöntem | Eğitim · ortak | Eğitim · renk | Değerlendirme · ortak | Değerlendirme · renk |
| --- | ---: | ---: | ---: | ---: |
| Ash | 10,9781 | 3,6426 | 12,2191 | 3,8917 |
| Beech | 11,3262 | 3,6367 | 12,5957 | 3,9057 |

### Yarı güven, özgün çift

| Yöntem | Sapma | Renk değişimi | Y−N1 | Y−N3 | Y−X | Y−Q |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,0000 / 0,0000 | 0,0000 / 0,0000 | 7,6103 / 7,6103 | 4,0588 / 4,0588 | 14,3412 / 14,3412 | 1,8266 / 1,8266 |
| Jasper | 1,8429 / 2,5533 | 0,0000 / 0,0000 | 7,9059 / 8,2268 | 5,0024 / 4,0233 | 14,9387 / 14,7108 | 3,1045 / 2,7646 |
| Elm | 2,2859 / 2,6053 | 1,3509 / 1,4285 | 8,4118 / 8,2982 | 4,7293 / 4,1488 | 15,4785 / 14,4378 | 3,4792 / 3,1095 |
| Pine | 1,9541 / 2,8942 | 1,3628 / 1,4675 | 8,2983 / 8,1908 | 4,8552 / 4,1198 | 15,4017 / 14,3969 | 3,4342 / 2,9278 |
| Ash | 2,3341 / 2,5692 | 1,2084 / 1,5731 | 8,3996 / 8,2658 | 4,7377 / 4,1557 | 15,4716 / 14,4133 | 3,4806 / 3,0856 |
| Beech | 2,2426 / 2,6433 | 1,1743 / 1,6128 | 8,3635 / 8,2291 | 4,7738 / 4,1510 | 15,4442 / 14,3946 | 3,4719 / 3,0386 |

### Yarı güven, eksiltilmiş çift

| Yöntem | Sapma | Y−N1 | Y−N3 | Y−X | Y−Q | Y−Q′ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,1064 / 2,4861 | 6,6783 / 6,6149 | 5,0694 / 5,3611 | 13,7740 / 12,6114 | 1,8107 / 2,3148 | 1,6997 / 1,8301 |
| Jasper | 2,2504 / 3,5120 | 7,4798 / 7,2018 | 5,4936 / 5,0510 | 14,6223 / 13,1198 | 3,2298 / 2,6885 | 2,7431 / 2,4159 |
| Elm | 2,6229 / 3,2960 | 8,0538 / 7,7356 | 5,1470 / 4,9483 | 15,1932 / 13,4905 | 3,5158 / 3,2393 | 3,2367 / 2,9057 |
| Pine | 2,3473 / 3,5570 | 8,0055 / 7,5540 | 5,2739 / 4,9300 | 15,1744 / 13,3828 | 3,5516 / 2,9995 | 3,1767 / 2,7067 |
| Ash | 2,6001 / 3,3555 | 8,0251 / 7,7037 | 5,1434 / 4,9824 | 15,1644 / 13,4437 | 3,4869 / 3,2467 | 3,2053 / 2,8787 |
| Beech | 2,5031 / 3,4276 | 7,9844 / 7,6577 | 5,1825 / 4,9683 | 15,1263 / 13,4188 | 3,4829 / 3,1832 | 3,1707 / 2,8322 |

### Eksiltilmiş çiftte renk ve ayrıntı

| Yöntem | Renk değişimi | Ayrıntı değişimi | N3 renk | N3 ayrıntı | En yüksek sapma |
| --- | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,8874 / 2,3948 | 1,5390 / 1,1682 | 3,1205 / 4,2505 | 2,7442 / 3,1525 | 5,1668 / 7,4200 |
| Jasper | 1,6143 / 2,7231 | 1,9419 / 2,4914 | 3,3914 / 4,2630 | 3,4096 / 3,3633 | 8,0671 / 11,3537 |
| Elm | 2,1949 / 2,8366 | 2,1606 / 2,3706 | 3,3945 / 4,3546 | 3,3365 / 3,5346 | 8,0805 / 11,9821 |
| Pine | 2,2318 / 2,9030 | 1,8885 / 2,5915 | 3,3918 / 4,2456 | 3,3773 / 3,4306 | 6,8376 / 13,0658 |
| Ash | 1,8802 / 3,0883 | 2,1968 / 2,3111 | 3,4509 / 4,3865 | 3,3140 / 3,5419 | 8,0334 / 12,8189 |
| Beech | 1,7972 / 3,1561 | 2,1206 / 2,3719 | 3,4904 / 4,3373 | 3,3281 / 3,5116 | 7,6985 / 12,9886 |

### Eksiltilmiş çiftte bölgesel gerilemeler

| Yöntem | Elm’e göre sapma | Elm’e göre N1 | Elm’e göre N3 | Pine’a göre sapma | Pine’a göre N3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ash | 129 / 128 | 67 / 123 | 101 / 226 | 248 / 18 | 25 / 232 |
| Beech | 26 / 218 | 27 / 41 | 182 / 190 | 224 / 27 | 39 / 217 |

### Eksiltilmiş çiftte sapmanın stillere dağılımı

| Yöntem | Eğitim · 96 | Standard · 96 | Natural · 96 | Cinematic · 96 |
| --- | ---: | ---: | ---: | ---: |
| V3 | 2,0856 / 2,4224 | 2,3816 / 2,5390 | 1,9933 / 2,2540 | 1,9145 / 2,6485 |
| Jasper | 2,1723 / 3,3961 | 2,7789 / 3,6983 | 1,9150 / 3,0272 | 1,9503 / 3,7630 |
| Elm | 2,5339 / 3,1866 | 2,9172 / 3,6286 | 2,2912 / 2,8297 | 2,6230 / 3,3787 |
| Pine | 2,2744 / 3,4318 | 2,5850 / 3,9318 | 2,0919 / 3,0220 | 2,3391 / 3,6557 |
| Ash | 2,5119 / 3,2398 | 2,9291 / 3,6693 | 2,2425 / 2,8754 | 2,5832 / 3,4709 |
| Beech | 2,4223 / 3,3082 | 2,8184 / 3,7546 | 2,1617 / 2,9362 | 2,4861 / 3,5393 |

### Yeni yüzey işareti açıkken değişim

| Girdi | Yöntem | Doğrudan fark | Renk farkı | 8 bitte değişen piksel | N1 | N3 | N3 gerileyen |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Geçerli | Birch | 0,0000 / 0,0000 | 0,0000 / 0,0000 | 0 / 0 | 7,6046 / 7,6046 | 4,0138 / 4,0138 | 0 / 0 |
| Geçerli | Maple | 0,0000 / 0,0000 | 0,0000 / 0,0000 | 0 / 0 | 7,5743 / 7,5743 | 4,0622 / 4,0622 | 0 / 0 |
| İlk kare | Birch | 0,9014 / 0,5901 | 0,4773 / 0,1312 | 517.742 / 96.251 | 7,8464 / 7,7480 | 4,0705 / 3,9203 | 180 / 27 |
| İlk kare | Maple | 0,8660 / 0,6078 | 0,4653 / 0,1354 | 511.804 / 96.768 | 7,8112 / 7,7191 | 4,1224 / 3,9604 | 182 / 23 |
| Eksiltilmiş | Birch | 0,1162 / 0,0466 | 0,1406 / 0,0481 | 291.221 / 50.893 | 8,0752 / 7,7193 | 5,1726 / 4,9847 | 283 / 236 |
| Eksiltilmiş | Maple | 0,1158 / 0,0473 | 0,1400 / 0,0483 | 289.481 / 52.058 | 8,0345 / 7,6738 | 5,2105 / 4,9707 | 283 / 237 |

## Ölçüm düzeni

[Ön kayıt](GLADE-PLAN.md), [seçilen katsayılar](gladeplan.py) ve [CPU modeli](glademodel.py) 18f257f sürümünde sabitlendi. İki geçişin katkıları P−X ve Q−P. Model bunların her birinden kanal ortalamasını çıkarıyor. Böylece elde edilen iki renk vektörünün toplamı ve farkı, ortak eğitilen 16 parlaklık terimiyle birlikte kullanılıyor. Ash ve Birch, Joint 7,46 katsayılarına sahip. Beech ve Maple, Balance 7,43 ile ayrıca iki katkının bağıl gücünü kullanıyor.

[Ölçüm](gladeenergy.py) [Crown’daki](CROWNENERGY.md) dokuz Witcher JPEG’inin SHA-256 özetlerini doğruluyor. Standard, Natural ve Cinematic aynı sahnenin üç stili. Sıfırdan sayılan satır i ve sütun j için (2i+j) mod 4 = 0 koşulunu sağlayan 96 bölge eğitim, kalan 288 bölge değerlendirme kümesi. Her bölgenin 108 × 108 iç pikseli incelendi. Önceki serilerin de kullandığı bu ayrım farklı sahnelere aktarımı sınamıyor.

X giriş, P ve Q sırasıyla birinci ve ikinci ara görüntü, Y son RGB sınırlamasından sonraki çıktı. N1 ve N3 iki NVIDIA referansıdır. Modelin girdileri görüntüler ve durum değişkenleridir. V3 ve hedefler yalnız puanlamada kullanıldı. CPU hesabı FP64 ile yapıldı. RGB8 renk sayımında önce FP16’ya, ardından en yakın koda yuvarlandı. Burada hareketli sahne, GPU maliyeti ve donanım davranışı ölçülmedi.

### Renk ölçüleri

O(z) = (R−G, B−G). Norm artışı, ‖O(Y)‖ değerinin ‖O(Q)‖ değerinden 10⁻⁹ koddan fazla büyük olması. Azalışta aynı tolerans ters yönde. Açı hatası O(N3) ile yapılan 0–180° arasındaki küçük açı. Q, Y veya N3 renk normlarından biri 10⁻⁹ kodu aşmıyorsa o piksel açı sayımına girmiyor. Norm artış ve azalış sayımları sürüyor.

- **Artan ve tanımlı** hem normu artan hem de açı hesabına giren piksellerdir. Açı iyi ve kötü sütunları bu kümenin alt kümeleri. Sapma 10⁻⁸ dereceden fazla değişirse yön değişmiş sayıldı. 1° üzeri kötü sütunu kötü grubuna dahildir.
- **Q = N3** üç RGB kanalının da baştan birebir aynı olduğu piksellerdir. Bu alt küme tüm gözlemlerin içindedir. İki tablonun sayıları toplanmaz. Kısmen gri görüntülerde çok küçük renk vektörleri bile büyük açılar yapabilir. Bu tanı görülebilir ton farkını veya algısal doygunluğu ölçmüyor.
- N3 renk uzaklığı O(Y−N3) üzerinden ölçülür. N3 ayrıntı uzaklığı bölge içi yatay ve dikey parlaklık farklarından hesaplanır. N3 hata karesini ayırırken her pikseldeki RGB hata ortalamasının karesi ortak bileşeni, ortalama çıkarıldıktan sonraki hata karesi renk bileşenini verir. Bu iki miktarın ortalamaları N3 RMS değerinin karesine toplanır.

### Ana karşılaştırma ve ek yüzey koşulları

Beş ana koşulda yeni yüzey işareti n = 0. Tam güvende eksik pay b = 0 ve girişler özgün. Yarı güvende b = 0,5 ile iki slotta hem özgün hem [eksiltilmiş çift](share.py) kullanıldı. Eksiltme sırasında a = P−X ve d = Q−P olmak üzere her ara değer 0–1 aralığına kırpılır.

- Slot 0’da P′ = kırp(X+a), Q′ = kırp(P′+0,5d+0,3a).
- Slot 1’de P′ = kırp(X+0,5a+0,3d), Q′ = kırp(P′+d).

Eksiltmede model yalnız X, P′, Q′ ve durum parametrelerini görür. Y−Q özgün ikinci ara görüntüye, Y−Q′ kullanılan ikinci görüntüye göre ölçülür. V3’ün sabit görüntü hesabında güven parametresi yok. Sapma her yöntemin kendi tam güvenli özgün çıktısından uzaklığıdır. En yüksek sapma tek bölgenin en büyük RMS değeridir.

Altı ek koşulda iki slot için üç ayrı durum kuruldu.

- **Geçerli geçmiş** durumunda n = 1, b = 0 ve geçmişteki katkı güncel katkıya aynen eşit. Kullanılabilir geçmiş varken yeni yüzey terimi sıfır olmalı.
- **İlk kare** durumunda aynı özgün çift, n = 1 ve b = 0 verilir. Önceki katkı geçersiz.
- **Eksiltilmiş** durumda geçersiz geçmiş, n = b = 0,5 ve eksiltilmiş çift kullanılır.

Doğrudan fark, aynı koşulda Birch ile Ash veya Maple ile Beech arasındaki RMS uzaklığıdır. 8 bit sayımında üç kanaldan en az biri en yakın tamsayıya yuvarlandığında değişmelidir. Tüm piksellere aynı yeni yüzey işaretini vermek, hareketli görüntüde yeni yüzeylerin dağılımını temsil etmez.

### Denetim izi

[Önceki kayıttan](evidence/energy_crown.json) tam güvenli 49 yöntem ve beş koşullu 23 yöntem korundu. Yeni yöntemlerle sayılar 53 ve 27 oldu. V3, Elm, Cedar, Pine ve Spruce yeniden hesaplandı. V3 komşu kullandığından tam görüntüde çalıştırıldı. Bölgesel gerileme sayımı için ortalama kare hata artışı 10⁻⁹ kod² değerini aşmalı.

[Sayısal kayıtta](evidence/energy_glade.json) `glade_fit_delta` üç stilin N1, X, Q ve N3 sonuçlarını [eğitimde](evidence/gladepair.json) seçilen son `projected` aşamasıyla karşılaştırır. `parts_glade` ortak ve renk hata karelerini, `colour_glade` renk kayıplarını, `angle_glade` açı tanısını, `paired_glade` ana koşulları, `surface_glade` ek altı koşulu içerir. `fit` ve `test` kayıtlarında ana koşulların stil tabloları ayrı tutulur.

Üç stilde yeniden hesaplanan 48 eğitim değerinin kayıttan en büyük mutlak farkı 8,89 × 10⁻¹⁶ kodun altında. Sürekli ve saklanan renk azalışı sayıları her stilde birebir eşleşti. `jointaudit.pictures` ile [sabit görüntü](evidence/stills_glade.json) ve [malzeme](evidence/material_glade.json) sonuçlarının sayısal tutarlılığı doğrulandı. Dokuz sentetik test geçti. Doğrulayıcı bellekte tek tek değiştirilen dokuz kayıt değerini reddetti.

## Tekrarlama

Odak dizininde [sentetik testler](test_gladeenergy.py), tüm ölçüm ve kaydın çevrimdışı denetimi sırayla çalıştırılır.

```sh
source /workspace/scratch/env.sh
DATA=/workspace/scratch/data
taskset -c 0 python3 -B test_gladeenergy.py
taskset -c 0 python3 -B gladeenergy.py "$DATA"
taskset -c 0 python3 -B gladeenergy.py
```
