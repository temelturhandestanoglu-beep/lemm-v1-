# 19. seri · Ortak parlaklık ve eksik katkıda renk taşıma

**Tam güvenli çıkışta iki çift de V3’e göre N1 hatasını düşürdü ve N3 hatasını artırdı.** Ayrılan 288 bölgede sekiz terimden on altıya geçince N3 hatası yalnız 0,00036 kod azaldı. N1 hatası ise 7,54512’den 7,52626’ya düştü. Jasper’ın N3 hatası 4,25986, V3’ün 4,05875 koddu. Bu iki karşılaştırma, N3 sonuçlarındaki kazanımın yalnız Jasper’a göre geçerli olduğunu gösteriyor.

## Bulgular

Tablolarda uzaklıklar 8 bit kod cinsinden RMS. İlk tablo 96 eğitim bölgesine, aksi belirtilmedikçe diğer tablolar ayrılan 288 bölgeye ait. İkili değerlerde sıra slot 0 / slot 1. V3 bağımsız referans, Talus ve Mica [17. seriden](SUPPORTENERGY.md), Jasper [18. seriden](LOCKENERGY.md).

### Eğitimde tam güven

| Yöntem | Y−N1 | Y−N3 | Y−X | Y−Q | Stil koşulları |
| --- | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,4734 | 3,8852 | 13,9541 | 1,8034 | 2/9 |
| Talus | 7,4493 | 3,8754 | 14,0315 | 1,9405 | 4/9 |
| Mica | 7,4493 | 3,8754 | 14,0315 | 1,9405 | 4/9 |
| Jasper | 7,3724 | 4,1406 | 14,0601 | 1,9729 | 9/9 |
| Reed | 7,3704 | 4,0218 | 14,0334 | 1,9401 | 4/9 |
| Willow | 7,3704 | 4,0218 | 14,0334 | 1,9401 | 4/9 |
| Larch | 7,3751 | 4,0124 | 14,0469 | 1,9426 | 4/9 |
| Alder | 7,3751 | 4,0124 | 14,0469 | 1,9426 | 4/9 |

Dört aday da birleşik N1 ≤ 7,38, X ≥ 14,03 ve Q ≥ 1,94 eğitim koşullarını karşıladı. Sekiz terim için Q uzaklığı 1,940059 kod. Alt sınırın yalnız 0,000059 kod üzerinde. Son sütun, [stil başına üç orantılı koşuldan](STYLEBOUND.md) kaçının sağlandığını gösteriyor. Üç stilde toplam dokuz koşul var. Tam güvenli değerlendirmede yeni yöntemler bu koşulların dördünü veya beşini karşıladı.

### Değerlendirmede tam güven

| Yöntem | Y−N1 | Y−N3 | Y−X | Y−P | Y−Q | N3 renk | N3 ayrıntı | N3 gerileyen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,6103 | 4,0588 | 14,3412 | 7,6219 | 1,8266 | 2,7826 | 2,7047 | 0 |
| Talus | 7,6936 | 4,0500 | 14,5321 | 7,6580 | 2,0694 | 2,7106 | 2,6661 | 204 |
| Mica | 7,6936 | 4,0500 | 14,5321 | 7,6580 | 2,0694 | 2,7106 | 2,6661 | 204 |
| Jasper | 7,6375 | 4,2599 | 14,5743 | 7,5867 | 2,0906 | 2,7912 | 2,7177 | 247 |
| Reed | 7,5451 | 4,2122 | 14,4626 | 7,4913 | 1,9815 | 2,6977 | 2,7458 | 229 |
| Willow | 7,5451 | 4,2122 | 14,4626 | 7,4913 | 1,9815 | 2,6977 | 2,7458 | 229 |
| Larch | 7,5263 | 4,2118 | 14,4491 | 7,4703 | 1,9658 | 2,6773 | 2,7191 | 220 |
| Alder | 7,5263 | 4,2118 | 14,4491 | 7,4703 | 1,9658 | 2,6773 | 2,7191 | 220 |

Son sütun V3’e göre N3 hatası artan bölge sayısı. Aynı karşılaştırmayı Jasper’a göre yaptığımızda N3 hatası sekiz terimde 86, on altı terimde 78 bölgede arttı. Her iki çiftte N3 renk hatası V3’ten düşük, ayrıntı hatası ise yüksek. X uzaklığının toplamı V3’ten yüksek olmasına rağmen her iki çiftte 163 bölgenin X uzaklığı azaldı.

Tam güvende 384 bölgedeki 13.436.928 kanalın tamamında Reed ve Willow bit düzeyinde eşleşti. Larch ile Alder için de aynı sonuç elde edildi.

### Yarı güven, özgün çift

| Yöntem | Sapma | Renk değişimi | Y−N1 | Y−N3 | Y−X | Y−Q |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,0000 / 0,0000 | 0,0000 / 0,0000 | 7,6103 / 7,6103 | 4,0588 / 4,0588 | 14,3412 / 14,3412 | 1,8266 / 1,8266 |
| Talus | 0,6771 / 1,3921 | 0,4255 / 1,4870 | 8,0670 / 8,8680 | 3,9667 / 3,5974 | 14,8738 / 15,7087 | 2,5320 / 3,1623 |
| Mica | 2,6394 / 3,3570 | 2,5175 / 2,7692 | 8,8165 / 8,4427 | 4,8980 / 4,5736 | 15,9318 / 14,3113 | 3,9708 / 3,5707 |
| Jasper | 1,8429 / 2,5533 | 0,0000 / 0,0000 | 7,9059 / 8,2268 | 5,0024 / 4,0233 | 14,9387 / 14,7108 | 3,1045 / 2,7646 |
| Reed | 1,7457 / 2,5906 | 0,0000 / 0,0000 | 8,0366 / 8,3184 | 4,7983 / 3,9121 | 15,0316 / 14,7450 | 3,1237 / 2,8711 |
| Willow | 2,0268 / 2,8867 | 1,3589 / 1,4651 | 8,3877 / 8,2279 | 4,8338 / 4,1194 | 15,4871 / 14,4306 | 3,4998 / 2,9544 |
| Larch | 1,6691 / 2,6078 | 0,0000 / 0,0000 | 7,9532 / 8,3030 | 4,8196 / 3,9167 | 14,9539 / 14,7337 | 3,0563 / 2,8658 |
| Alder | 1,9531 / 2,8993 | 1,3677 / 1,4736 | 8,2945 / 8,1941 | 4,8606 / 4,1258 | 15,3973 / 14,3994 | 3,4333 / 2,9327 |

Reed ve Larch’ın renk değişimi her iki slotta da 3,3 × 10⁻¹⁵ kodun altında kaldı. Willow ve Alder renk taşıdığında aynı ölçü 1,3589–1,4736 kod aralığına çıktı.

### Yarı güven, eksiltilmiş çift

| Yöntem | Sapma | Y−N1 | Y−N3 | Y−X | Y−Q | Y−Q′ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,1064 / 2,4861 | 6,6783 / 6,6149 | 5,0694 / 5,3611 | 13,7740 / 12,6114 | 1,8107 / 2,3148 | 1,6997 / 1,8301 |
| Talus | 1,6921 / 2,5075 | 7,1565 / 7,6743 | 4,9717 / 4,4653 | 14,2076 / 13,8406 | 2,4304 / 2,5835 | 2,3734 / 3,0518 |
| Mica | 2,8043 / 3,6321 | 8,3899 / 8,0350 | 5,2312 / 4,9619 | 15,5571 / 13,7354 | 3,8611 / 3,4918 | 3,5622 / 3,1543 |
| Jasper | 2,2504 / 3,5120 | 7,4798 / 7,2018 | 5,4936 / 5,0510 | 14,6223 / 13,1198 | 3,2298 / 2,6885 | 2,7431 / 2,4159 |
| Reed | 2,1653 / 3,4877 | 7,6463 / 7,3961 | 5,2516 / 4,9538 | 14,7633 / 13,2643 | 3,2101 / 2,8716 | 2,8810 / 2,6069 |
| Willow | 2,4053 / 3,5564 | 8,0399 / 7,5935 | 5,2652 / 4,9257 | 15,2108 / 13,4206 | 3,5685 / 3,0216 | 3,2013 / 2,7393 |
| Larch | 2,1060 / 3,4952 | 7,6122 / 7,3757 | 5,2611 / 4,9565 | 14,7281 / 13,2446 | 3,1928 / 2,8608 | 2,8523 / 2,5904 |
| Alder | 2,3516 / 3,5669 | 8,0036 / 7,5614 | 5,2803 / 4,9372 | 15,1718 / 13,3873 | 3,5552 / 3,0087 | 3,1765 / 2,7129 |

Reed ve Larch kendi tam çıkışlarına iki slotta da Jasper’dan daha yakın kaldı. Dört yeni adayın da N3 hatası Jasper’a göre azalırken N1 hatası arttı. Talus, iki slotta da yeni adayların tamamından daha düşük sapma ve N3 hatası verdi.

### Eksiltilmiş çiftte renk ve ayrıntı

| Yöntem | Renk değişimi | Ayrıntı değişimi | N3 renk | N3 ayrıntı | En yüksek sapma |
| --- | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,8874 / 2,3948 | 1,5390 / 1,1682 | 3,1205 / 4,2505 | 2,7442 / 3,1525 | 5,1668 / 7,4200 |
| Talus | 1,5080 / 2,1465 | 1,2291 / 1,8455 | 3,2643 / 3,5793 | 2,8884 / 3,0806 | 3,8022 / 8,6396 |
| Mica | 2,7858 / 3,0680 | 1,9443 / 2,6897 | 3,6008 / 4,3718 | 3,3256 / 3,5906 | 7,0467 / 15,0844 |
| Jasper | 1,6143 / 2,7231 | 1,9419 / 2,4914 | 3,3914 / 4,2630 | 3,4096 / 3,3633 | 8,0671 / 11,3537 |
| Reed | 1,6673 / 2,6877 | 1,9065 / 2,5454 | 3,2927 / 4,2417 | 3,3443 / 3,4208 | 5,9927 / 12,1411 |
| Willow | 2,2400 / 2,9082 | 1,9825 / 2,5582 | 3,4228 / 4,3032 | 3,3710 / 3,4655 | 6,6978 / 13,3364 |
| Larch | 1,6757 / 2,7014 | 1,8228 / 2,5858 | 3,2785 / 4,2104 | 3,3549 / 3,3982 | 6,2619 / 12,0100 |
| Alder | 2,2566 / 2,9238 | 1,8939 / 2,5988 | 3,4207 / 4,2730 | 3,3827 / 3,4367 | 6,8158 / 13,2419 |

### Eksiltilmiş çiftte bölgesel gerilemeler

| Yöntem | Jasper’a göre sapma | Jasper’a göre N1 | Jasper’a göre N3 | Talus’a göre sapma | Talus’a göre N3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Reed | 153 / 132 | 225 / 230 | 36 / 79 | 271 / 287 | 194 / 185 |
| Willow | 229 / 176 | 279 / 260 | 94 / 102 | 278 / 287 | 198 / 199 |
| Larch | 122 / 121 | 217 / 216 | 36 / 85 | 265 / 286 | 193 / 185 |
| Alder | 227 / 171 | 264 / 248 | 81 / 110 | 275 / 287 | 201 / 205 |

Sütunlar, belirtilen yönteme göre ilgili uzaklığın arttığı bölge sayısı. Örneğin Reed için ilk slotta genel sapma Jasper’dan düşük, buna karşılık 288 bölgenin 153’ünde sapma arttı.

### Renk taşımanın doğrudan etkisi

Willow, Reed ile karşılaştırıldı. Alder için karşılaştırma Larch. İlk üç sütun bu adayların çıkışları arasındaki farkı gösteriyor. Son üç sütun eksiltilmiş çiftteki 288 bölgenin kaçında ilgili ölçünün arttığını veriyor.

| Yöntem | Özgün çiftte fark | Eksiltilmiş çiftte fark | Eksiltilmiş çiftte renk farkı | Sapması artan | N1 artan | N3 artan |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Willow | 0,9797 / 1,1014 | 0,7349 / 0,4798 | 0,9454 / 0,6370 | 278 / 238 | 288 / 288 | 217 / 191 |
| Alder | 0,9767 / 1,1097 | 0,7352 / 0,4706 | 0,9570 / 0,6380 | 278 / 239 | 288 / 288 | 221 / 195 |

**Renk taşıma iki slotta ve her iki aday çiftinde 288 bölgenin tamamında N1 hatasını artırdı.** Slot 1’de N3 toplam RMS’i Willow için 4,9538’den 4,9257’ye, Alder için 4,9565’ten 4,9372’ye indi. Buna rağmen sırasıyla 191 ve 195 bölgede N3 hatası yükseldi. Az sayıdaki büyük iyileşme toplam kare hatayı düşürebiliyor.

### Eksiltilmiş çiftte sapmanın stillere dağılımı

| Yöntem | Eğitim · 96 | Standard · 96 | Natural · 96 | Cinematic · 96 |
| --- | ---: | ---: | ---: | ---: |
| V3 | 2,0856 / 2,4224 | 2,3816 / 2,5390 | 1,9933 / 2,2540 | 1,9145 / 2,6485 |
| Talus | 1,6631 / 2,4010 | 1,8267 / 2,8054 | 1,6218 / 2,1815 | 1,6195 / 2,4966 |
| Mica | 2,7462 / 3,4679 | 2,9936 / 4,1315 | 2,5493 / 3,0342 | 2,8515 / 3,6469 |
| Jasper | 2,1723 / 3,3961 | 2,7789 / 3,6983 | 1,9150 / 3,0272 | 1,9503 / 3,7630 |
| Reed | 2,1092 / 3,3748 | 2,3452 / 3,9004 | 1,9518 / 2,9594 | 2,1809 / 3,5385 |
| Willow | 2,3394 / 3,4335 | 2,5833 / 3,9647 | 2,1875 / 2,9971 | 2,4285 / 3,6389 |
| Larch | 2,0427 / 3,3820 | 2,3519 / 3,8743 | 1,8555 / 2,9881 | 2,0811 / 3,5652 |
| Alder | 2,2810 / 3,4422 | 2,5865 / 3,9435 | 2,0996 / 3,0289 | 2,3433 / 3,6665 |

## Yöntem ve kontroller

[Önceden belirlenen tasarımda](GROVE-PLAN.md) Reed ile Willow sekiz, Larch ile Alder on altı ortak parlaklık terimi kullanıyor. [Eğitimde](evidence/sparsegrey.json) seçilmiş renk katsayısı α ilk çiftte 1,1163330078125 ve ikinci çiftte 1,1220703125. Her çifte, birleşik N1 üst sınırı 7,38 için seçilmiş aynı katsayı takımı uygulandı. Önceki sınır 7,46 ayrıca kayıtta kontrol ediliyor. Stil etiketi veya NVIDIA hedefleri adaya iletilmiyor.

[afc8a369 sürümündeki CPU hesabı](grovemodel.py) dört adayda da eksik katkıyı Mica’daki gibi onarıyor. Reed ve Larch, onarımın yalnız üç kanala ortak parlaklık bileşenini kullanıyor. Willow ve Alder ayrıca eksik güven payı kadar renk farkını taşıyor. Böylece yarı güvende her çift içinde yalnız bu ilave terimin etkisi karşılaştırılabiliyor. Güven tamken onarım devre dışı.

[Ölçüm](groveenergy.py) önce dokuz Witcher JPEG’inin özetlerini doğruluyor. Üç stil aynı sahneden. Sıfırdan başlayan satır ve sütunlar için (2i + j) mod 4 = 0 eğitimde, kalan konumlar değerlendirmede kullanıldı. Her bölgenin 108 × 108 iç pikseli ölçüldü. CPU’da son RGB sınırlamasından sonra, geçmiş kapalı ve FP64 duyarlıkta çalışıldı. Bu düzen hareketli yüzeyleri, FP16 saklamayı veya donanım maliyetini ölçmüyor.

X giriş, P ve Q ardışık iki ara görüntü, Y son çıktı. [Önceki deneyde](LOCKENERGY.md) olduğu gibi tam güvende X, P ve Q özgün. Yarı güven için iki koşul var.

- **Özgün çift** deneyinde X, P ve Q değişmiyor. Yalnız güven 0,5. V3’ün bu sabit görüntü hesabında güven parametresi yok.
- **Eksiltilmiş çift** için a = P−X, b = Q−P. [Pay hesabı](share.py) slot 0’da P′ = kırp(X+a), Q′ = kırp(P′+0,5b+0,3a) üretiyor. Slot 1’de P′ = kırp(X+0,5a+0,3b), Q′ = kırp(P′+b). Adaya yalnız X, P′ ve Q′ veriliyor. Bu durumda da güven 0,5. Y−Q uzaklığı özgün ikinci ara görüntüye, Y−Q′ uzaklığı gerçekten verilen ikinci ara görüntüye göre.

**Sapma**, yöntemin özgün tam güvenli kendi Y değerinden uzaklığı. N1 ve N3, iki farklı NVIDIA görüntüsüne karşı hata. Renk ölçüsü R−G ile B−G bileşenlerini, ayrıntı ölçüsü parlaklığın bölge içi yatay ve dikey komşu farklarını kullanır. En yüksek sapma tek bir bölgenin en büyük RMS değeri. Bölgesel gerileme sayacı, aynı bölgede ortalama karesel hata artışı 10⁻⁹ kod² üzerindeyse artar.

[Önceki kayıt](evidence/energy_lock.json) korunarak 41 yöntemin tam güvenli sonuçlarına ve 15 yöntemin beş koşuldaki sonuçlarına dört aday eklendi. V3, Talus, Mica ve Jasper yeniden hesaplandı. V3 komşu kullandığından önce tam görüntüde çalıştırıldı. [Birim testleri](test_groveenergy.py) eski modellerin yalnız gerekli yöntemleri döndüren kopyalarını orijinalleriyle karşılaştırıyor. Yeni model ve gerçek skorlar yüklenmeden ayrı süreçte `jointaudit.pictures` arayüzü de sınanıyor.

[Sayısal kayıtta](evidence/energy_grove.json) `grove_fit_delta` her stilin 32 eğitim bölgesindeki N1, X, Q ve N3 ile seçilmiş eğitim sonucunun `projected` aşaması arasındaki fark. `paired_grove` aynı terim sayısındaki aday çiftlerinin karşılaştırmalarını içeriyor. `fit` ve `test` kayıtlarında birleşik sonuçlarla birlikte her stil ayrı yer alıyor.

Önceki dört kontrolün ölçüleri her koşulda kayıtla birebir aynı çıktı. Eğitimdeki aşama ile aday hesabının en büyük mutlak farkı 1,78 × 10⁻¹⁵ kodun altında. `jointaudit.pictures` dört yöntemin de [sabit görüntü](evidence/stills_grove.json) ve [malzeme](evidence/material_grove.json) sonuçlarıyla N1 ve N3 uyumunu doğruladı. Bellekte değiştirilen yarı güven ölçüsü, eksiltilmiş çiftteki bölge değeri, V3 karşılaştırma sayacı, eğitim farkı ve eş adayların tam güven bit sayısı ayrı ayrı reddedildi.

## Tekrarlama

Odak dizininde aşağıdaki son üç komut sırasıyla testleri, bütün görüntülerin ölçümünü ve mevcut kaydın denetimini çalıştırır.

```sh
source /workspace/scratch/env.sh
DATA=/workspace/scratch/data
taskset -c 0 python3 -B test_groveenergy.py
taskset -c 0 python3 -B groveenergy.py "$DATA"
taskset -c 0 python3 -B groveenergy.py
```
