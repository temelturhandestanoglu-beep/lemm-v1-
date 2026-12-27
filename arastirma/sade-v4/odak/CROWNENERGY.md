# Crown · NVIDIA referansları ve yeni yüzey onarımı

**3,00 düzeyinde, 288 ayrı değerlendirme bölgesinde hiçbir aday V3’e göre N1 ve N3 hatalarının ikisini birden düşürmedi.** Tam güvende Elm ve Cedar’ın N3 hatası 0,03715 kod düştü, N1 hatası 0,00082 kod arttı. Pine ile Spruce’un N1 hatası 0,08394 kod düştü, N3 hatası 0,14791 kod arttı.

Elm’in birleşik N3 kazancı Natural stilinden geliyor. N3 hatası 288 bölgenin 197’sinde arttı. Yalnızca 91 bölgedeki düşüşler birleşik kare hata toplamını aşağı çekti. En belirgin düşüş Natural 45’te 2,6655 koddu. Aynı bölgede N1 hatası 2,9073 kod arttı. Elm’in X’e ve Q’ya uzaklıkları birleşik ölçümde V3’ten yüksek olsa da sırasıyla 188 ve 138 bölgede daha düşük.

Yeni yüzey işareti sıfırken hem eğitimde hem değerlendirmede beş koşulun tümünde Elm ve Cedar’ın çıktıları bit düzeyinde eşti. Pine ve Spruce için de aynı sonuç alındı. Bu nedenle ana tablolarda her çiftin ilk üyesi gösteriliyor. **Yeni yüzey işareti açıkken** Cedar ve Spruce’un N3 hatası, kendi çiftindeki ilk üyeye göre dört koşulun tümünde arttı. Eksiltilmiş çiftte bu artış slot başına 288 bölgenin en az 275’inde görüldü. İşaret tüm piksellere aynı anda verildi. Bu sonuç gerçek hareketli yüzeylerdeki hatanın büyüklüğünü göstermez.

## Sonuçlar

Uzaklıklar 0–255 ölçeğinde RMS kod birimindedir. İki değerli hücreler slot 0 / slot 1 sırasındadır. N3 gerilemesi tam güven tablosunda V3’e göre, yeni yüzey tablosunda ise Cedar için Elm’e ve Spruce için Pine’a göre sayıldı. Eğitim olarak belirtilmeyen sonuçlar 288 değerlendirme bölgesine aittir.

### Aynı sahnenin üç stilinde tam güven

| Yöntem | Standard N1 | Standard N3 | Natural N1 | Natural N3 | Cinematic N1 | Cinematic N3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 8,0485 | 4,6786 | 7,5825 | 4,0484 | 7,1749 | 3,3380 |
| Elm | 7,8266 | 4,7880 | 7,8529 | 3,7902 | 7,1319 | 3,3510 |
| Pine | 7,6931 | 5,0536 | 7,7060 | 3,9366 | 7,1674 | 3,4717 |

Birleşik eğitimde her iki çift de kendi N1 sınırını ve ortak X, Q alt sınırlarını karşıladı. Dokuz göreli stil koşulunun eğitimde yalnız dördü sağlandı. Değerlendirmede bu sayı Elm ve Cedar için dört, Pine ve Spruce için beş.

### Eğitimde tam güven

| Yöntem | Y−N1 | Y−N3 | Y−X | Y−Q | Stil koşulları |
| --- | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,4734 | 3,8852 | 13,9541 | 1,8034 | 2/9 |
| Mica | 7,4493 | 3,8754 | 14,0315 | 1,9405 | 4/9 |
| Jasper | 7,3724 | 4,1406 | 14,0601 | 1,9729 | 9/9 |
| Larch | 7,3751 | 4,0124 | 14,0469 | 1,9426 | 4/9 |
| Alder | 7,3751 | 4,0124 | 14,0469 | 1,9426 | 4/9 |
| Elm | 7,4553 | 3,8285 | 14,0341 | 1,9405 | 4/9 |
| Pine | 7,3723 | 4,0104 | 14,0444 | 1,9401 | 4/9 |

### Değerlendirmede tam güven

| Yöntem | Y−N1 | Y−N3 | Y−X | Y−P | Y−Q | N3 renk | N3 ayrıntı | N3 gerileyen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,6103 | 4,0588 | 14,3412 | 7,6219 | 1,8266 | 2,7826 | 2,7047 | 0 |
| Mica | 7,6936 | 4,0500 | 14,5321 | 7,6580 | 2,0694 | 2,7106 | 2,6661 | 204 |
| Jasper | 7,6375 | 4,2599 | 14,5743 | 7,5867 | 2,0906 | 2,7912 | 2,7177 | 247 |
| Larch | 7,5263 | 4,2118 | 14,4491 | 7,4703 | 1,9658 | 2,6773 | 2,7191 | 220 |
| Alder | 7,5263 | 4,2118 | 14,4491 | 7,4703 | 1,9658 | 2,6773 | 2,7191 | 220 |
| Elm | 7,6111 | 4,0216 | 14,4320 | 7,5716 | 1,9674 | 2,7459 | 2,6821 | 197 |
| Pine | 7,5264 | 4,2067 | 14,4484 | 7,4709 | 1,9648 | 2,6549 | 2,7142 | 220 |

### N3 karesel hatasının bileşenleri (kod²)

Elm, Pine’a göre değerlendirmede ortak kanal hatasını 1,8498 kod² düşürdü. Renk hatası 0,3270 kod² arttı.

| Yöntem | Eğitim · ortak | Eğitim · renk | Değerlendirme · ortak | Değerlendirme · renk |
| --- | ---: | ---: | ---: | ---: |
| Elm | 11,3468 | 3,3104 | 12,6446 | 3,5286 |
| Pine | 13,0728 | 3,0107 | 14,4944 | 3,2016 |

### Yarı güven, özgün çift

| Yöntem | Sapma | Renk değişimi | Y−N1 | Y−N3 | Y−X | Y−Q |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,0000 / 0,0000 | 0,0000 / 0,0000 | 7,6103 / 7,6103 | 4,0588 / 4,0588 | 14,3412 / 14,3412 | 1,8266 / 1,8266 |
| Mica | 2,6394 / 3,3570 | 2,5175 / 2,7692 | 8,8165 / 8,4427 | 4,8980 / 4,5736 | 15,9318 / 14,3113 | 3,9708 / 3,5707 |
| Jasper | 1,8429 / 2,5533 | 0,0000 / 0,0000 | 7,9059 / 8,2268 | 5,0024 / 4,0233 | 14,9387 / 14,7108 | 3,1045 / 2,7646 |
| Larch | 1,6691 / 2,6078 | 0,0000 / 0,0000 | 7,9532 / 8,3030 | 4,8196 / 3,9167 | 14,9539 / 14,7337 | 3,0563 / 2,8658 |
| Alder | 1,9531 / 2,8993 | 1,3677 / 1,4736 | 8,2945 / 8,1941 | 4,8606 / 4,1258 | 15,3973 / 14,3994 | 3,4333 / 2,9327 |
| Elm | 2,2859 / 2,6053 | 1,3509 / 1,4285 | 8,4118 / 8,2982 | 4,7293 / 4,1488 | 15,4785 / 14,4378 | 3,4792 / 3,1095 |
| Pine | 1,9541 / 2,8942 | 1,3628 / 1,4675 | 8,2983 / 8,1908 | 4,8552 / 4,1198 | 15,4017 / 14,3969 | 3,4342 / 2,9278 |

### Yarı güven, eksiltilmiş çift

Elm’in tam güvenli çıktısına göre sapması slot 0’da Larch’tan 0,5170 kod daha yüksek, slot 1’de 0,1993 kod daha düşük. V3’e göre iki slotta da sapma arttı.

| Yöntem | Sapma | Y−N1 | Y−N3 | Y−X | Y−Q | Y−Q′ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,1064 / 2,4861 | 6,6783 / 6,6149 | 5,0694 / 5,3611 | 13,7740 / 12,6114 | 1,8107 / 2,3148 | 1,6997 / 1,8301 |
| Mica | 2,8043 / 3,6321 | 8,3899 / 8,0350 | 5,2312 / 4,9619 | 15,5571 / 13,7354 | 3,8611 / 3,4918 | 3,5622 / 3,1543 |
| Jasper | 2,2504 / 3,5120 | 7,4798 / 7,2018 | 5,4936 / 5,0510 | 14,6223 / 13,1198 | 3,2298 / 2,6885 | 2,7431 / 2,4159 |
| Larch | 2,1060 / 3,4952 | 7,6122 / 7,3757 | 5,2611 / 4,9565 | 14,7281 / 13,2446 | 3,1928 / 2,8608 | 2,8523 / 2,5904 |
| Alder | 2,3516 / 3,5669 | 8,0036 / 7,5614 | 5,2803 / 4,9372 | 15,1718 / 13,3873 | 3,5552 / 3,0087 | 3,1765 / 2,7129 |
| Elm | 2,6229 / 3,2960 | 8,0538 / 7,7356 | 5,1470 / 4,9483 | 15,1932 / 13,4905 | 3,5158 / 3,2393 | 3,2367 / 2,9057 |
| Pine | 2,3473 / 3,5570 | 8,0055 / 7,5540 | 5,2739 / 4,9300 | 15,1744 / 13,3828 | 3,5516 / 2,9995 | 3,1767 / 2,7067 |

### Eksiltilmiş çiftte renk ve ayrıntı

| Yöntem | Renk değişimi | Ayrıntı değişimi | N3 renk | N3 ayrıntı | En yüksek sapma |
| --- | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,8874 / 2,3948 | 1,5390 / 1,1682 | 3,1205 / 4,2505 | 2,7442 / 3,1525 | 5,1668 / 7,4200 |
| Mica | 2,7858 / 3,0680 | 1,9443 / 2,6897 | 3,6008 / 4,3718 | 3,3256 / 3,5906 | 7,0467 / 15,0844 |
| Jasper | 1,6143 / 2,7231 | 1,9419 / 2,4914 | 3,3914 / 4,2630 | 3,4096 / 3,3633 | 8,0671 / 11,3537 |
| Larch | 1,6757 / 2,7014 | 1,8228 / 2,5858 | 3,2785 / 4,2104 | 3,3549 / 3,3982 | 6,2619 / 12,0100 |
| Alder | 2,2566 / 2,9238 | 1,8939 / 2,5988 | 3,4207 / 4,2730 | 3,3827 / 3,4367 | 6,8158 / 13,2419 |
| Elm | 2,1949 / 2,8366 | 2,1606 / 2,3706 | 3,3945 / 4,3546 | 3,3365 / 3,5346 | 8,0805 / 11,9821 |
| Pine | 2,2318 / 2,9030 | 1,8885 / 2,5915 | 3,3918 / 4,2456 | 3,3773 / 3,4306 | 6,8376 / 13,0658 |

### Eksiltilmiş çiftte bölgesel gerilemeler

| Yöntem | Larch’a göre sapma | Larch’a göre N1 | Larch’a göre N3 | Alder’a göre sapma | Alder’a göre N3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Elm | 283 / 21 | 258 / 283 | 114 / 194 | 262 / 2 | 20 / 197 |
| Pine | 278 / 217 | 262 / 279 | 225 / 197 | 80 / 71 | 84 / 142 |

### Eksiltilmiş çiftte sapmanın stillere dağılımı

| Yöntem | Eğitim · 96 | Standard · 96 | Natural · 96 | Cinematic · 96 |
| --- | ---: | ---: | ---: | ---: |
| V3 | 2,0856 / 2,4224 | 2,3816 / 2,5390 | 1,9933 / 2,2540 | 1,9145 / 2,6485 |
| Mica | 2,7462 / 3,4679 | 2,9936 / 4,1315 | 2,5493 / 3,0342 | 2,8515 / 3,6469 |
| Jasper | 2,1723 / 3,3961 | 2,7789 / 3,6983 | 1,9150 / 3,0272 | 1,9503 / 3,7630 |
| Larch | 2,0427 / 3,3820 | 2,3519 / 3,8743 | 1,8555 / 2,9881 | 2,0811 / 3,5652 |
| Alder | 2,2810 / 3,4422 | 2,5865 / 3,9435 | 2,0996 / 3,0289 | 2,3433 / 3,6665 |
| Elm | 2,5339 / 3,1866 | 2,9172 / 3,6286 | 2,2912 / 2,8297 | 2,6230 / 3,3787 |
| Pine | 2,2744 / 3,4318 | 2,5850 / 3,9318 | 2,0919 / 3,0220 | 2,3391 / 3,6557 |

### Yeni yüzey işareti açıkken değişim

Özgün girdide yeni yüzey işareti 1, eksiltilmiş girdide 0,5. Slot başına 3.359.232 piksel var.

| Girdi | Yöntem | Doğrudan fark | Renk farkı | 8 bitte değişen piksel | N1 | N3 | N3 gerileyen |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Özgün | Cedar | 2,2754 / 2,7272 | 1,6834 / 2,0514 | 2206475 / 2126735 | 7,9420 / 7,8416 | 4,9509 / 4,5046 | 272 / 228 |
| Özgün | Spruce | 1,9764 / 3,0044 | 1,6969 / 2,1148 | 2172416 / 2167729 | 7,8963 / 7,6801 | 5,0659 / 4,5271 | 275 / 210 |
| Eksiltilmiş | Cedar | 0,1646 / 0,1626 | 0,2071 / 0,1896 | 639432 / 530886 | 8,1176 / 7,7858 | 5,2193 / 5,0203 | 284 / 275 |
| Eksiltilmiş | Spruce | 0,1591 / 0,1727 | 0,2087 / 0,1943 | 621746 / 560796 | 8,0691 / 7,6076 | 5,3412 / 5,0054 | 286 / 275 |

## Deney düzeni

[Ön kayıttaki](CROWN-PLAN.md) dört aday 3,00 düzeyinde [d2490d88 sürümünün CPU hesabıyla](crownmodel.py) ölçüldü. [Katsayı seçimi](crownplan.py) Elm ve Cedar için Peak 7,46, Pine ve Spruce için Peak 7,38. İki grupta da girişten ikinci ara görüntüye net değişimin en büyük mutlak kanalı, beş parçalı renk eğrisinin hangi bölümünün kullanıldığını belirliyor. Her çiftteki ikinci aday yeni yüzey işaretini de kullanıyor.

[Ölçüm](crownenergy.py) dokuz Witcher JPEG’ini SHA-256 ile doğruluyor. Standard, Natural ve Cinematic aynı sahnenin üç stili. Sıfırdan sayılan satır i, sütun j için (2i+j) mod 4 = 0 olan 96 bölge eğitimde, diğer 288 bölge değerlendirmede. Her bölgenin içinden 108 × 108 piksel ölçüldü. Eski serilerde de kullanılan bu ayrım, yeni bir sahneye aktarımı sınamıyor.

X giriş, P ve Q sırasıyla birinci ve ikinci ara görüntü, Y son RGB sınırlamasından sonraki çıktı. N1 ve N3, iki ayrı NVIDIA referansına göre hata. Adaya yalnız giriş görüntüleri ve durum bilgisi veriliyor. Stil, hedefler ve V3 ölçümde kullanılıyor. Yöntemler geçmiş örneği olmadan FP64 ile çalışıyor. Bu ölçüm Vulkan, FP16, hareket, yük veya gecikme sonuçlarının yerini tutmuyor.

### Güven ve yeni yüzey

[Grove ile aynı beş koşulda](GROVEENERGY.md) yeni yüzey işareti n = 0. b eksik güven payıdır. Tam güven b = 0 ve özgün girdilerle ölçülür. Yarı güven b = 0,5 iken iki slot ayrı ölçülür. Her slotta önce özgün, ardından [eksiltilmiş çift](share.py) kullanılır.

- Slot 0 için a = P−X korunur. P′ = kırp(X+a) ve Q′ = kırp(P′+0,5·(Q−P)+0,3a).
- Slot 1 için d = Q−P güncel katkıdır. P′ = kırp(X+0,5a+0,3d) ve Q′ = kırp(P′+d).

Her iki slotta da kırpma sınırları 0 ve 1. Eksiltmede yalnız X, P′ ve Q′ verilir. Y−Q uzaklığı özgün görüntüye, Y−Q′ uzaklığı kullanılan ikinci ara görüntüye göredir. V3’ün sabit görüntü hesabında güven parametresi yok.

Ek dört koşulda her iki slot için n değiştirildi. **Özgün** girdide n = 1 ve b = 0, **eksiltilmiş** girdide n = b = 0,5. Böylece yeni yüzey terimi, hareket veya geçmiş eklenmeden inceleniyor. Bu işaret her piksele aynı değerde verildiği için yeni açılan yüzeylerin gerçek sıklığı hakkında çıkarım yapılamaz. Aynı girdide n değişince Elm ve Pine’ın bölge hatalarının değişmediği doğrulandı. Cedar ve Spruce sırasıyla Elm ve Pine ile karşılaştırılıyor.

### Ölçüler ve denetimler

- Sapma her adayın kendi tam güvenli özgün çıktısına göre ölçülür. Doğrudan fark eşleştirilmiş iki adayın aynı koşuldaki uzaklığıdır. En yüksek sapma tek bir bölgenin en büyük RMS değeridir.
- Renk uzaklığı R−G ve B−G üzerinden, ayrıntı uzaklığı bölge içi yatay ve dikey parlaklık farklarından hesaplanır. N3 karesel hatası ayrıca kanal ortalamasının karesi ve ortalamadan kalan renk hatasının karesine ayrılır. Bu iki terim kod² birimindedir, toplamları N3 RMS değerinin karesini verir.
- Bölgesel gerilemede ortalama kare hata artışı 10⁻⁹ kod² değerini geçmelidir. 8 bit sayımı için üç kanaldan en az birinin en yakın tamsayıya yuvarlanan değeri değişmelidir. Tam güvenli eğitim stil sayımı, her stilde N1, X ve Q için önceki göreli koşullara dayanır. Birleşik eğitimde X en az 14,03 ve Q en az 1,94 olmalı. N1 üst sınırı Elm ve Cedar için 7,46, Pine ve Spruce için 7,38.
- [Önceki kayıttan](evidence/energy_grove.json) tam güvende 45 yöntem, beş koşulda 19 yöntem korundu. V3, Reed, Willow, Larch ve Alder yeniden hesaplanıyor. V3 komşularını kullandığı için önce tam görüntüde çalışıyor. Yeni seriyle birlikte yöntem sayıları sırasıyla 49 ve 23.
- [Sayısal kayıtta](evidence/energy_crown.json) `crown_fit_delta` [eğitim kaydının](evidence/crownfit.json) son `projected` ölçüleri ile üç stilin yeniden hesaplanan N1, X, Q ve N3 değerleri arasındaki farkları içerir. `parts_crown` ortak ve renk bileşenlerini, `paired_crown` önceki beş koşuldaki farkları, `surface_crown` ek dört koşulu verir. `fit` ve `test` içindeki `styles` her stili ayrı tutar.

## Doğrulama ve tekrarlama

Üç stildeki 48 eğitim ölçüsünün kaydedilmiş katsayı hesabından en büyük mutlak farkı 3,56 × 10⁻¹⁵ kodun altında kaldı. Dört adayın N1 ve N3 değerleri ayrıca `jointaudit.pictures` ile [sabit görüntü](evidence/stills_crown.json) ve [malzeme](evidence/material_crown.json) kayıtlarına karşı sınandı. Altı sentetik test geçti. Kayıt denetçisi yedi ayrı değerin tek tek değiştirildiği bozulma denemelerinin her birini reddetti. Bu işlemler yalnız bellekte yapıldı.

Odak dizininde [sentetik testler](test_crownenergy.py), tüm ölçüm ve kaydedilmiş verinin çevrimdışı denetimi aşağıdaki sırada çalıştırılır.

```sh
source /workspace/scratch/env.sh
DATA=/workspace/scratch/data
taskset -c 0 python3 -B test_crownenergy.py
taskset -c 0 python3 -B crownenergy.py "$DATA"
taskset -c 0 python3 -B crownenergy.py
```
