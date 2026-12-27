# Fern · Aynı renkte farklı yüzeyler ve ışık değişimi

**Dört aday da bitkili sahnede Mica’nın ortalama RGB hatasını düşürdü.** En düşük yeni değer Jasper’da 2,9638 koddu. V3 aynı ölçümde 2,5585, Mica 3,3599 verdi. Jasper’ın kimlik değişirken aynı renkte kalan merkezlerdeki hatası V3’ten yüksek, aynı yüzeyde ışık değiştiğinde ise daha düşüktü. Tüm adaylarda ortalama zamansal RMS V3’ten düşük kaldı. Ancak R−G ve son duruş RGB hatası 32 koşulun tamamında V3’ü geçti.

[Önceden sabitlenen sahne](FERN-SCENE.md) ve `fe265d4cfa594413fa765174ea7760bb07844675` sürümündeki dört aday kullanıldı. [Ölçüm betiği](fern.py) ve [tam kayıt](evidence/fern.json) yalnız 3,00 düzeyini kapsıyor. İki görüntü dizisinde de tüm koşullar, ham ve FP16 → RGB8 değerler, en büyük hatalar ve en büyük artışlar kaydedildi. Kabul ölçütleri aynı kaldı.

## Sınavın kapsamı

Koyu duvarın önünden birbirini örten iki ince dal geçiyor. Duvara düşen renkli ışığın hareketi dallardan bağımsız. Kamera 0,3 saniyede duruyor. Dallar ve ışık 0,4 saniyede duruyor. Bitkisiz eş aynı duvar ve ışık dizisini izliyor. Olay görüntüsünde duvarın görünür olduğu bütün merkezlerde bu iki girişin renkleri birebir aynı.

Her dizide 30 × 22 ve 45 × 33 piksel, 30 ve 50 kare/s, doğru ve bozuk hareket vektörü, iki ağ vekili ve iki başlangıç fazı kullanıldı. Bu birleşimler 32 koşul, 896 kare ve 960.960 piksel tutar. Dört ısınma karesi ve dıştaki beş piksel ölçülmez. Her dizide 401.280 merkez kalır. Tüm koşul ortalamalarında her gözlem eşit ağırlıklıdır. Sayımlar fiziksel sahnenin bu tekrarlarını içerir.

A ve B fazları [Driftwall](DRIFTWALL.md) ile aynı [CPU akışını](chase.py) kullanır. Karşı katkı önce taşınır, sonra güven c ile çarpılır. A fazında ağ X’i, B fazında X ile bu azaltılmış katkının kırpılmış toplamını işler. Ölçülen artış F olunca karşı katkıya 0,6(1−c)F eklenir. Bu geçici doldurma ve ekran çıktısı saklanmaz. Geçmiş yalnız ölçülen artış ile taşınıp azaltılan diğer gözlemden oluşur.

Model girdisi X, P, Q, boş alan, faz, diğer geçmiş, aynı fazın geçmişi, güven, 1−güven ve seçili vektördür. V3 en son hesaplandı. Denetim karelerinde boş alana sahte veri vermek dört adayı da değiştirmedi. **Önceki RGB yalnız ölçümde kullanıldı.** Adaylar diğer rehberi, bitkisiz eşi, geometrik maskeleri veya hedefi almaz. Bu CPU vekili gerçek güven kestirimini, piramitten doldurmayı, açılma sonrası duvar düzeltmesini ve stil işlemlerini içermiyor. Gerçek oyun kalitesi ve GPU maliyeti bu sınavla belirlenemez.

## Olay görüntüsü

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,5585 | 3,3621 | 3,1516 | 2,4868 | 1,8239 | 2,3699 |
| shield | 2,2194 | 2,7874 | 2,3280 | 3,3297 | 1,8570 | 1,5820 |
| galena | 3,4255 | 4,1791 | 2,9607 | 3,2165 | 2,0832 | 3,1136 |
| iris | 2,6914 | 3,4301 | 2,9372 | 3,2903 | 2,0976 | 2,2575 |
| mica | 3,3599 | 4,0983 | 2,8504 | 3,0799 | 2,0288 | 3,0896 |
| flint | 3,1653 | 3,9005 | 2,9527 | 3,1469 | 2,0893 | 2,8662 |
| slate | 3,1656 | 3,9006 | 2,9529 | 3,1463 | 2,0892 | 2,8667 |
| jasper | 2,9638 | 3,6724 | 2,9397 | 3,5598 | 2,1211 | 2,5018 |
| chert | 2,9643 | 3,6730 | 2,9401 | 3,5605 | 2,1243 | 2,5019 |

Üst tablo FP16 saklama ile RGB8 yuvarlamasını, alt tablo ham değerleri gösterir. Her ikisi de 8 bit kod birimindedir. Hedef güncel görüntüye aynı ağ vekilinin üç kez uygulanmasıdır. RGB ortalama mutlak kanal hatası, RMS kareli hataların ortalamasının kareköküdür. Zaman, önceki işaretli hata doğru yüzey vektörüyle taşındığında kalan değişimin RMS değeridir. R−G ile B−G kanal farklarının, Y ise 0,2126 / 0,7152 / 0,0722 ağırlıklı parlaklığın hedefe göre mutlak hatalarıdır.

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,5440 | 3,3325 | 3,1236 | 2,5036 | 1,8213 | 2,3441 |
| shield | 2,2193 | 2,7612 | 2,2944 | 3,3568 | 1,9009 | 1,5529 |
| galena | 3,4057 | 4,1461 | 2,9346 | 3,2245 | 2,0901 | 3,0806 |
| iris | 2,6835 | 3,4026 | 2,9130 | 3,2937 | 2,0587 | 2,2451 |
| mica | 3,3422 | 4,0667 | 2,8226 | 3,0884 | 2,0345 | 3,0587 |
| flint | 3,1479 | 3,8702 | 2,9268 | 3,2031 | 2,0823 | 2,8352 |
| slate | 3,1479 | 3,8702 | 2,9269 | 3,2032 | 2,0821 | 2,8353 |
| jasper | 2,9612 | 3,6447 | 2,9130 | 3,5751 | 2,1587 | 2,4709 |
| chert | 2,9611 | 3,6448 | 2,9131 | 3,5754 | 2,1584 | 2,4709 |

Bundan sonraki tablolar FP16 → RGB8 ölçülerini verir.

### Aynı merkez rengi ve değişen aydınlatma

| Yöntem | Kimlik | Eş renk | Komşu farklı | Komşular aynı | Işık | Sabit duvar | Tam eş | Tam ışık |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 3,2751 | 2,3041 | 2,4769 | 1,8988 | 4,5204 | 2,3475 | 2,1313 | 4,6486 |
| shield | 2,5288 | 2,0299 | 2,0800 | 1,9122 | 3,1942 | 2,2000 | 2,3078 | 3,3945 |
| galena | 3,7071 | 3,0532 | 3,1855 | 2,7429 | 4,7372 | 3,4098 | 3,1195 | 4,8257 |
| iris | 3,0131 | 2,3269 | 2,4054 | 2,1429 | 3,9951 | 2,5455 | 2,3760 | 4,4150 |
| mica | 3,5929 | 3,0518 | 3,1861 | 2,7366 | 4,5058 | 3,3630 | 3,1207 | 4,8373 |
| flint | 3,4858 | 2,7980 | 2,9294 | 2,4897 | 4,6050 | 3,1273 | 2,8083 | 4,7610 |
| slate | 3,4860 | 2,7980 | 2,9294 | 2,4898 | 4,6050 | 3,1272 | 2,8087 | 4,7614 |
| jasper | 3,3136 | 2,5413 | 2,6547 | 2,2754 | 4,3305 | 2,8421 | 2,5671 | 4,4678 |
| chert | 3,3142 | 2,5420 | 2,6557 | 2,2753 | 4,3302 | 2,8431 | 2,5676 | 4,4674 |

Kimlik sütununda doğru vektörle bulunan önceki yüzeyin farklı olduğu 40.544 gözlem var. Eş renk, bu gözlemlerden RGB değeri aynı kalan 12.392 merkezi kapsar. Bunların 8.688’inde dört komşudan en az biri değişmiş, 3.704’ünde komşuların tümü aynı kalmıştır. Işık sütununda aynı duvar noktası görünürken yalnız aydınlatması değişen 29.288 merkez var. Sabit duvar grubunda aynı noktanın ışığı da sabit kalır. Son iki sütun tam güvenli eş renk ve ışık kümeleridir. Her sütun ortalama mutlak RGB hatasıdır.

### Seçilen rehberin gerçekten okuduğu yüzey

| Yöntem | Farklı yüzey | Eş renk | Farklı renk | Aynı ve eş | Aynı ve farklı | Tam eş | Gerçek ışık |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 3,1114 | 2,2381 | 3,4966 | 2,1869 | 3,9551 | 2,0475 | 4,5459 |
| shield | 2,3791 | 2,0083 | 2,5427 | 2,0755 | 2,8371 | 2,3016 | 3,1959 |
| galena | 3,5929 | 3,0061 | 3,8517 | 3,2368 | 4,2944 | 3,0689 | 4,7530 |
| iris | 2,8852 | 2,2941 | 3,1459 | 2,4965 | 3,5598 | 2,3459 | 4,0114 |
| mica | 3,4937 | 3,0049 | 3,7093 | 3,1985 | 4,1165 | 3,0695 | 4,5207 |
| flint | 3,3741 | 2,7435 | 3,6522 | 2,9508 | 4,1274 | 2,7456 | 4,6269 |
| slate | 3,3744 | 2,7437 | 3,6526 | 2,9511 | 4,1274 | 2,7458 | 4,6271 |
| jasper | 3,1955 | 2,4988 | 3,5028 | 2,7512 | 3,8820 | 2,5223 | 4,3420 |
| chert | 3,1959 | 2,4992 | 3,5031 | 2,7519 | 3,8820 | 2,5227 | 4,3415 |

Bir önceki tablo her iki rehberde aynı fiziksel örnekleri izler. Bu tabloda sınıfı seçili rehberin gösterdiği önceki yüzey belirler. Farklı yüzey, bu örneklerin kimliği güncel merkezden farklı olan tümüdür. Eş ve farklı renk sütunları bu kümenin iki parçasıdır. Sonraki iki sütun aynı kimlikte renk eşitliğini ve değişimini ayırır. Bozuk rehber bir duvarın başka pikseline de gidebilir. Gerçek ışık sütununda hem seçili rehberin aynı kimlikte farklı rengi gördüğü hem de doğru duvar noktasında ışığın değiştiği gözlemler vardır.

Doğru rehberde farklı kimlik ve aynı renk sayısı 6.196, bozuk rehberde 14.732’dir. Farklı kimlik ve farklı renk sayıları sırasıyla 14.076 ve 33.376’dır. Güven sıfırsa karşı geçmiş görüntüye girmez. Geometrik sayımlar bu merkezleri de kapsar. Tam eş sütununda yalnız tam güvende farklı kimlik ve aynı renge sahip örnekler kullanıldı.

| Yöntem | Eş D | Eş B | Dört D | Dört B | Işık D | Işık B | Açılma D | Açılma B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,2277 | 2,3805 | 1,8143 | 1,9834 | 4,5135 | 4,5273 | 3,4862 | 3,4175 |
| shield | 2,0202 | 2,0395 | 1,8940 | 1,9303 | 3,1683 | 3,2201 | 2,6682 | 2,6283 |
| galena | 3,0259 | 3,0805 | 2,6998 | 2,7860 | 4,7185 | 4,7559 | 3,8474 | 3,8280 |
| iris | 2,3178 | 2,3361 | 2,1168 | 2,1690 | 3,9772 | 4,0131 | 3,1373 | 3,1289 |
| mica | 3,0240 | 3,0795 | 2,6917 | 2,7815 | 4,4890 | 4,5226 | 3,7163 | 3,7010 |
| flint | 2,7642 | 2,8318 | 2,4442 | 2,5353 | 4,5901 | 4,6199 | 3,6295 | 3,6127 |
| slate | 2,7642 | 2,8319 | 2,4440 | 2,5356 | 4,5899 | 4,6202 | 3,6297 | 3,6130 |
| jasper | 2,5141 | 2,5685 | 2,2295 | 2,3213 | 4,3099 | 4,3511 | 3,4602 | 3,4460 |
| chert | 2,5148 | 2,5692 | 2,2286 | 2,3220 | 4,3097 | 4,3507 | 3,4606 | 3,4463 |

D doğru, B bozuk rehberdir. Eş aynı merkez renginde farklı yüzeyi, Dört ayrıca dört komşunun eşleşmesini belirtir. Bu tablo aynı noktaları iki rehberle karşılaştırır. Fark, önceki karelerdeki hatalı vektörlerin etkisini de içerir.

### İnce yapı, örtülme ve duruş

| Yöntem | Sap | Uç | Örtüşme | Sınır | Kamera | Geçiş | Duruş | Son | Son kare |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,0925 | 2,3060 | 2,2276 | 2,5327 | 2,6103 | 2,8783 | 2,2904 | 1,9444 | 1,9560 |
| shield | 1,7717 | 1,9348 | 2,0410 | 2,1804 | 2,1872 | 2,3233 | 2,0782 | 2,1056 | 2,0947 |
| galena | 3,0414 | 3,2991 | 3,1726 | 3,3658 | 3,3978 | 3,5440 | 3,2485 | 3,2809 | 3,2923 |
| iris | 2,7820 | 3,0503 | 2,5335 | 2,6772 | 2,5431 | 2,8341 | 2,3932 | 2,5252 | 2,5413 |
| mica | 2,8875 | 3,1328 | 3,1100 | 3,3025 | 3,3068 | 3,4381 | 3,1671 | 3,2810 | 3,2923 |
| flint | 2,8476 | 3,0640 | 2,8826 | 3,1046 | 3,1464 | 3,3107 | 2,9960 | 2,9586 | 2,9663 |
| slate | 2,8473 | 3,0661 | 2,8841 | 3,1049 | 3,1466 | 3,3110 | 2,9957 | 2,9590 | 2,9668 |
| jasper | 3,0439 | 3,3340 | 2,8204 | 2,9425 | 2,8822 | 3,1115 | 2,7219 | 2,7742 | 2,7874 |
| chert | 3,0436 | 3,3342 | 2,8190 | 2,9428 | 2,8830 | 3,1118 | 2,7222 | 2,7754 | 2,7887 |

Saplar ve sivri yaprak uçları, iki dalın örtüştüğü merkezler ve yüzey sınırları ayrı tutuldu. Kamera sütunu ilk kamera duruşu, geçiş kameranın sabit kaldığı hareketli bölüm, duruş tüm sahnenin durduğu ilk karedir. Son iki sütundan ilki bu kareden sonraki 117.040 sabit merkezi, ikincisi yalnız son kareyi gösterir.

| Yöntem | Eksik | Ara | Tam | Açılma | Kapanma | Açık duvar | Bitki |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 3,3426 | 2,9704 | 2,3644 | 3,4518 | 2,5857 | 2,7936 | 2,2567 |
| shield | 1,7182 | 2,0496 | 2,3210 | 2,6482 | 2,0735 | 2,3956 | 1,9933 |
| galena | 3,3658 | 3,5181 | 3,4104 | 3,8377 | 3,3205 | 3,6457 | 3,1429 |
| iris | 2,0996 | 2,8634 | 2,7215 | 3,1331 | 2,6700 | 2,8209 | 2,5252 |
| mica | 2,9889 | 3,3235 | 3,4135 | 3,7086 | 3,2403 | 3,5627 | 3,0996 |
| flint | 3,1498 | 3,2892 | 3,1373 | 3,6211 | 3,0888 | 3,3925 | 2,8738 |
| slate | 3,1496 | 3,2894 | 3,1377 | 3,6214 | 3,0890 | 3,3924 | 2,8744 |
| jasper | 2,8552 | 3,0869 | 2,9473 | 3,4531 | 2,9571 | 3,1261 | 2,7556 |
| chert | 2,8556 | 3,0871 | 2,9479 | 3,4534 | 2,9572 | 3,1268 | 2,7558 |

Eksik, ara ve tam güven gruplarında sırasıyla 35.608, 71.024 ve 294.648 gözlem vardır. Açılma ve kapanma aynı duvar noktasının art arda iki karedeki görünürlüğüne göre belirlenir.

## Açılma izi ve yeni adımlar

| Yöntem | İz | Eş renk | Işık | İlk | İkinci | Üçüncü | Hata farkı | Renk farkı |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,7407 | 0,9088 | 2,3374 | 1,6381 | 1,1433 | 1,0448 | 1,7942 | 2,4470 |
| shield | 1,5212 | 0,7582 | 2,1600 | 1,4020 | 1,0211 | 0,9676 | 1,2995 | 1,7453 |
| galena | 1,5854 | 0,7985 | 2,2394 | 1,4695 | 1,0396 | 0,9363 | 1,6503 | 2,3725 |
| iris | 1,6772 | 0,8458 | 2,3830 | 1,5506 | 1,1120 | 1,0160 | 1,6208 | 2,3546 |
| mica | 1,5860 | 0,7850 | 2,2466 | 1,4677 | 1,0386 | 0,9394 | 1,6023 | 2,3102 |
| flint | 1,5965 | 0,8045 | 2,2211 | 1,4826 | 1,0438 | 0,9470 | 1,6771 | 2,4175 |
| slate | 1,5960 | 0,8043 | 2,2201 | 1,4823 | 1,0434 | 0,9455 | 1,6773 | 2,4174 |
| jasper | 1,6268 | 0,8029 | 2,2698 | 1,5093 | 1,0628 | 0,9631 | 1,6910 | 2,4551 |
| chert | 1,6253 | 0,8011 | 2,2683 | 1,5081 | 1,0622 | 0,9626 | 1,6914 | 2,4560 |

İz, bitkili ve bitkisiz görüntülerin 33.480 ilk açılma merkezindeki mutlak RGB farkıdır. Eş renk ve ışık sütunları kimlik değişirken merkez renginin aynı kaldığı 9.040 ve açılma sırasında ışığın da değiştiği 9.376 gözlemi kapsar. Art arda üç kare görünür kalan 15.320 açılmada aynı duvar noktası izlenir. Komşu bitki pikseli üç geçişli hedefi de etkileyebilir. Son iki sütun ilk açılmada her iki görüntünün kendi hedefini çıkararak kalan RGB ve iki renk farkı hatalarını karşılaştırır.

| Yöntem | Yeni alan | Yeni RGB | Yeni renk | Son RGB | Son renk | Son zaman |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 0,5029 |
| shield | 4883 | 575 | 1439 | 179 | 569 | 0,4250 |
| galena | 3657 | 344 | 1144 | 70 | 101 | 0,3634 |
| iris | 4695 | 384 | 1359 | 8 | 188 | 0,3728 |
| mica | 3695 | 318 | 1141 | 16 | 105 | 0,3221 |
| flint | 3372 | 274 | 1057 | 15 | 108 | 0,3582 |
| slate | 3370 | 276 | 1059 | 19 | 102 | 0,3585 |
| jasper | 4198 | 333 | 1244 | 36 | 123 | 0,3811 |
| chert | 4197 | 336 | 1242 | 32 | 124 | 0,3805 |

Yeni alan, 225.536 açık merkezde V3’ün en büyük mutlak kanal izi iki kodu geçmezken yöntemin geçtiği sayıdır. Yeni adımlar, ardışık karelerde aynı ekran konumu açıkken V3’ün eşli farkı sabit kaldığı halde yöntemin bir kodu aştığı olaylardır. Son duruşta görüntünün kendisindeki değişimler sayılır. Açık 181.032 geçişte V3’ün eşli farkı RGB’de 113.512, renkte 114.343 kez sabitti. Son duruşta bu sayılar 101.814 ve 103.150.

### Hareketle hizalanmış merkezler

| Yöntem | Eş RGB | Eş renk | Dört RGB | Dört renk | Seçili RGB | Seçili renk | Duvar RGB | Duvar renk |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| shield | 66 | 363 | 28 | 124 | 126 | 688 | 682 | 3250 |
| galena | 38 | 73 | 17 | 26 | 80 | 157 | 274 | 571 |
| iris | 29 | 112 | 13 | 39 | 79 | 235 | 319 | 917 |
| mica | 13 | 57 | 0 | 13 | 34 | 123 | 140 | 538 |
| flint | 7 | 31 | 1 | 7 | 18 | 71 | 77 | 424 |
| slate | 8 | 32 | 1 | 7 | 19 | 72 | 80 | 409 |
| jasper | 12 | 77 | 1 | 23 | 24 | 157 | 103 | 554 |
| chert | 12 | 77 | 1 | 23 | 24 | 157 | 98 | 568 |

Bu ek tanı önceki ekran konumunu vektörle bulur. Karşılaştırılan iki ham merkez rengi mutlaka birebir eşittir. Eş grubunda doğru rehberle kimlik farklıdır. Dört grubunda ayrıca dört komşu değişmemiştir. Seçili grupta kullanılan rehber hangi yüzeyi gösteriyorsa o yüzeyin kimliği farklıdır. Duvar grubunda doğru duvar noktası ve ışığı değişmemiştir. Her sütun V3’ün ilgili RGB veya renk adımı sıfırken yöntemin en büyük mutlak adımının bir kodu geçtiği sayıdır. V3’ün sabit kaldığı RGB ve renk sayıları gruplara göre şöyle dağıldı. Eş renk 1.023 / 1.395, dört komşu 570 / 693, seçili rehber 2.025 / 2.749, sabit duvar 67.521 / 72.472. Komşuluk etkisi nedeniyle merkez aynı olsa da hedef değişebilir. Bu ek tanı kabul eşiğini değiştirmez.

### Ayrıntı ve renk

| Yöntem | Kenar | Renk kenarı | Y kenarı | Kayıp | Ek | Renk kaybı | Renk artışı | Eş | Işık |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,9000 | 2,5959 | 1,7530 | 1,2112 | 0,5847 | 1,5807 | 0,9974 | 1,6306 | 3,3687 |
| shield | 1,7045 | 2,3720 | 1,4132 | 1,0687 | 0,5710 | 2,4262 | 0,8136 | 1,4455 | 2,4928 |
| galena | 1,9858 | 2,8603 | 1,7728 | 1,3221 | 0,5748 | 2,1735 | 1,0356 | 1,5413 | 3,3152 |
| iris | 2,0540 | 3,0463 | 1,8519 | 1,4008 | 0,5646 | 2,5167 | 0,8896 | 1,5746 | 3,4098 |
| mica | 1,9463 | 2,8015 | 1,7483 | 1,3390 | 0,5247 | 2,0795 | 1,0004 | 1,4745 | 3,2488 |
| flint | 1,9646 | 2,8867 | 1,7381 | 1,3284 | 0,5490 | 2,1249 | 1,0500 | 1,5142 | 3,2839 |
| slate | 1,9650 | 2,8874 | 1,7389 | 1,3287 | 0,5491 | 2,1252 | 1,0497 | 1,5142 | 3,2837 |
| jasper | 2,0317 | 3,0891 | 1,8067 | 1,3817 | 0,5676 | 2,7989 | 0,9492 | 1,5795 | 3,3041 |
| chert | 2,0320 | 3,0914 | 1,8070 | 1,3826 | 0,5672 | 2,8010 | 0,9491 | 1,5801 | 3,3047 |

İç merkezler ve iç alandaki sağ ve alt komşularından 768.000 kenar elde edildi. Kenar, renk kenarı ve Y kenarı, hedefin işaretli komşu farklarına göre ortalama mutlak hatadır. Kayıp ve ek, mutlak RGB kenar büyüklüğünün hedeften eksik ve fazla kısımlarıdır. Renk kaybı ve artışı, pikseldeki en büyük ve en küçük kanal arasındaki açıklığın hedefe göre eksik ve fazla paylarını gösterir. Son iki sütunda eş renk ve değişen ışık gruplarının RGB kenar hatası yer alır.

### V3’e göre daha kötü koşul sayısı

| Yöntem | RGB | Zaman | R−G | B−G | Eş | Dört | Işık | Farklı yüzey | İz | Son | Kenar |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| shield | 14 | 0 | 32 | 20 | 16 | 16 | 0 | 0 | 1 | 16 | 1 |
| galena | 32 | 0 | 32 | 32 | 32 | 32 | 25 | 26 | 0 | 32 | 16 |
| iris | 16 | 0 | 16 | 16 | 15 | 16 | 16 | 16 | 8 | 24 | 16 |
| mica | 32 | 0 | 32 | 32 | 26 | 32 | 14 | 16 | 0 | 32 | 16 |
| flint | 32 | 0 | 32 | 32 | 28 | 32 | 16 | 28 | 0 | 32 | 16 |
| slate | 32 | 0 | 32 | 32 | 28 | 32 | 16 | 28 | 0 | 32 | 16 |
| jasper | 30 | 0 | 32 | 21 | 16 | 31 | 16 | 16 | 1 | 32 | 16 |
| chert | 30 | 0 | 32 | 21 | 16 | 31 | 16 | 16 | 1 | 32 | 16 |

Her sütun 32 koşul üzerinden sayıldı. Farklı yüzey sütununda seçili rehber kullanıldı. İz ilk açılmadaki eşli RGB farkıdır.

### Bitkisiz kontrol

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y | Ara | Son |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,7033 | 3,5724 | 3,5305 | 2,7102 | 1,5384 | 2,2142 | 3,1340 | 2,0597 |
| shield | 2,3561 | 2,9705 | 2,4984 | 3,4122 | 1,6339 | 1,5147 | 2,1913 | 2,2387 |
| galena | 3,6469 | 4,4862 | 3,4391 | 3,7145 | 1,7818 | 2,8984 | 3,7062 | 3,5524 |
| iris | 2,8066 | 3,5297 | 3,2322 | 3,5048 | 1,6617 | 1,9597 | 2,9511 | 2,6004 |
| mica | 3,5685 | 4,3768 | 3,2976 | 3,5760 | 1,7295 | 2,8637 | 3,4649 | 3,5526 |
| flint | 3,3918 | 4,2093 | 3,4317 | 3,6317 | 1,7576 | 2,6832 | 3,5002 | 3,2087 |
| slate | 3,3917 | 4,2094 | 3,4314 | 3,6323 | 1,7573 | 2,6830 | 3,5005 | 3,2083 |
| jasper | 3,0817 | 3,8156 | 3,2436 | 3,7519 | 1,7069 | 2,2500 | 3,1921 | 2,8888 |
| chert | 3,0828 | 3,8165 | 3,2434 | 3,7558 | 1,7122 | 2,2501 | 3,1922 | 2,8920 |

## Mica ve yuvarlama payı

| Bölge | Çift | RGB | A | B | Renk | Daha iyi | Daha kötü |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Tümü | flint−mica | -0,1945 | -0,1949 | -0,1942 | 0,0638 | 214466 | 55862 |
| Tümü | slate−mica | -0,1943 | -0,1948 | -0,1938 | 0,0634 | 214522 | 55967 |
| Tümü | jasper−mica | -0,3961 | -0,4105 | -0,3817 | 0,2862 | 237138 | 132902 |
| Tümü | chert−mica | -0,3956 | -0,4098 | -0,3813 | 0,2881 | 237249 | 132994 |
| Tümü | slate−flint | 0,0002 | 0,0001 | 0,0004 | -0,0004 | 1638 | 1928 |
| Tümü | chert−jasper | 0,0005 | 0,0006 | 0,0004 | 0,0019 | 1868 | 2456 |
| Eş | flint−mica | -0,2538 | -0,2409 | -0,2666 | 0,0461 | 7204 | 1605 |
| Eş | slate−mica | -0,2537 | -0,2411 | -0,2663 | 0,0454 | 7210 | 1612 |
| Eş | jasper−mica | -0,5104 | -0,5239 | -0,4969 | 0,1989 | 6599 | 5052 |
| Eş | chert−mica | -0,5097 | -0,5233 | -0,4962 | 0,1994 | 6595 | 5051 |
| Eş | slate−flint | 0,0001 | -0,0002 | 0,0003 | -0,0007 | 41 | 43 |
| Eş | chert−jasper | 0,0007 | 0,0006 | 0,0008 | 0,0005 | 37 | 62 |
| Dört | flint−mica | -0,2469 | -0,2527 | -0,2410 | 0,0336 | 2149 | 435 |
| Dört | slate−mica | -0,2468 | -0,2529 | -0,2406 | 0,0329 | 2149 | 436 |
| Dört | jasper−mica | -0,4612 | -0,4879 | -0,4345 | 0,3361 | 1891 | 1684 |
| Dört | chert−mica | -0,4613 | -0,4881 | -0,4345 | 0,3361 | 1890 | 1684 |
| Dört | slate−flint | 0,0001 | -0,0002 | 0,0004 | -0,0007 | 4 | 5 |
| Dört | chert−jasper | -0,0001 | -0,0002 | 0,0000 | 0,0000 | 14 | 13 |
| Işık | flint−mica | 0,0992 | 0,0910 | 0,1074 | 0,3865 | 9705 | 9406 |
| Işık | slate−mica | 0,0992 | 0,0911 | 0,1073 | 0,3861 | 9707 | 9402 |
| Işık | jasper−mica | -0,1753 | -0,1910 | -0,1597 | 0,3124 | 16907 | 8453 |
| Işık | chert−mica | -0,1756 | -0,1910 | -0,1602 | 0,3120 | 16903 | 8444 |
| Işık | slate−flint | 0,0000 | 0,0001 | -0,0000 | -0,0004 | 197 | 201 |
| Işık | chert−jasper | -0,0003 | -0,0001 | -0,0005 | -0,0004 | 203 | 178 |
| Farklı yüzey | flint−mica | -0,1196 | -0,1227 | -0,1165 | 0,1914 | 32529 | 14225 |
| Farklı yüzey | slate−mica | -0,1193 | -0,1226 | -0,1161 | 0,1915 | 32527 | 14247 |
| Farklı yüzey | jasper−mica | -0,2982 | -0,3151 | -0,2813 | 0,4127 | 37233 | 24443 |
| Farklı yüzey | chert−mica | -0,2978 | -0,3147 | -0,2810 | 0,4132 | 37236 | 24454 |
| Farklı yüzey | slate−flint | 0,0003 | 0,0001 | 0,0005 | 0,0000 | 276 | 336 |
| Farklı yüzey | chert−jasper | 0,0004 | 0,0004 | 0,0003 | 0,0005 | 267 | 339 |
| Son | flint−mica | -0,3224 | -0,3201 | -0,3247 | -0,1724 | 71608 | 4235 |
| Son | slate−mica | -0,3219 | -0,3197 | -0,3242 | -0,1736 | 71624 | 4290 |
| Son | jasper−mica | -0,5068 | -0,5091 | -0,5044 | 0,0619 | 74603 | 35108 |
| Son | chert−mica | -0,5056 | -0,5081 | -0,5031 | 0,0669 | 74710 | 35204 |
| Son | slate−flint | 0,0004 | 0,0004 | 0,0005 | -0,0011 | 485 | 636 |
| Son | chert−jasper | 0,0012 | 0,0011 | 0,0012 | 0,0051 | 693 | 1049 |

Aynı pikselde birinci yöntemin hatasından ikinci yöntemin hatası çıkarıldı. Eksi değer iyileşmedir. A ve B ilgili gözlem fazlarının RGB farkı, renk ise iki kanal farkının ortalama mutlak hata değişimidir. Son iki sütunda RGB hatasının düştüğü ve arttığı örnekler sayılır. Eşitlikler sayılmaz. Slate ile Flint, Chert ile Jasper kendi içlerinde aynı katsayıları paylaşır. Bu eşler FP16 koruma payını ayırır. Koruma payı ortalama RGB hatasını iki çiftte de az miktarda artırdı. Slate için 1.638 noktada hata düşerken 1.928 noktada arttı. Chert için sayılar 1.868 ve 2.456. Renk farkı hatası Slate’te ortalama 0,0004 kod azaldı, Chert’te 0,0019 kod arttı.

## En büyük yerel artışlar

| Yöntem | Ölçü | Koşul | Kare | x, y | V3 | Hata | Artış |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| flint | Piksel | `30x22/30/wide/0/exact` | 4 | 9, 12 | 3,0000 | 10,0000 | 7,0000 |
| flint | Renk | `45x33/50/fine/0/broken` | 19 | 37, 25 | 2,0000 | 11,0000 | 9,0000 |
| flint | Kare | `45x33/50/wide/1/broken` | 25 | — | 2,6019 | 4,0938 | 1,4919 |
| flint | Zaman | `45x33/50/fine/0/exact` | 21 | — | 4,5903 | 5,0841 | 0,4937 |
| flint | Bölge | `45x33/30/wide/0/exact` | 4 | 27, 8 | 2,4219 | 4,8713 | 2,4494 |
| flint | Eş | `45x33/50/wide/1/broken` | 11 | 14, 12 | 3,0000 | 9,0000 | 6,0000 |
| flint | Dört | `45x33/30/fine/1/exact` | 8 | 16, 11 | 2,0000 | 6,0000 | 4,0000 |
| flint | Işık | `45x33/30/wide/0/exact` | 4 | 27, 8 | 2,4219 | 4,8713 | 2,4494 |
| flint | Farklı yüzey | `45x33/30/wide/0/broken` | 4 | 27, 9 | 2,7436 | 4,9403 | 2,1967 |
| flint | Açılma | `45x33/30/fine/0/broken` | 10 | 19, 26 | 2,0000 | 12,0000 | 10,0000 |
| flint | Son | `45x33/50/wide/1/broken` | 25 | — | 2,6019 | 4,0938 | 1,4919 |
| slate | Piksel | `30x22/30/wide/0/exact` | 4 | 9, 12 | 3,0000 | 10,0000 | 7,0000 |
| slate | Renk | `45x33/50/fine/0/broken` | 19 | 37, 25 | 2,0000 | 11,0000 | 9,0000 |
| slate | Kare | `45x33/50/wide/1/broken` | 25 | — | 2,6019 | 4,0933 | 1,4914 |
| slate | Zaman | `45x33/50/fine/0/exact` | 21 | — | 4,5903 | 5,0859 | 0,4956 |
| slate | Bölge | `45x33/30/wide/0/exact` | 4 | 27, 8 | 2,4219 | 4,8713 | 2,4494 |
| slate | Eş | `45x33/50/wide/1/broken` | 11 | 14, 12 | 3,0000 | 9,0000 | 6,0000 |
| slate | Dört | `45x33/30/fine/1/exact` | 8 | 16, 11 | 2,0000 | 6,0000 | 4,0000 |
| slate | Işık | `45x33/30/wide/0/exact` | 4 | 27, 8 | 2,4219 | 4,8713 | 2,4494 |
| slate | Farklı yüzey | `45x33/30/wide/0/broken` | 4 | 27, 9 | 2,7436 | 4,9403 | 2,1967 |
| slate | Açılma | `45x33/30/fine/0/broken` | 10 | 19, 26 | 2,0000 | 12,0000 | 10,0000 |
| slate | Son | `45x33/50/wide/1/broken` | 25 | — | 2,6019 | 4,0933 | 1,4914 |
| jasper | Piksel | `30x22/50/fine/1/exact` | 14 | 12, 13 | 13,0000 | 22,0000 | 9,0000 |
| jasper | Renk | `30x22/30/fine/0/exact` | 15 | 21, 6 | 4,0000 | 17,0000 | 13,0000 |
| jasper | Kare | `30x22/30/fine/0/exact` | 18 | — | 1,7464 | 3,2024 | 1,4560 |
| jasper | Zaman | `30x22/50/fine/1/exact` | 6 | — | 4,9482 | 5,5415 | 0,5933 |
| jasper | Bölge | `45x33/50/fine/1/broken` | 8 | 20, 13 | 2,6683 | 4,7776 | 2,1092 |
| jasper | Eş | `45x33/30/fine/1/exact` | 13 | 20, 12 | 1,0000 | 6,0000 | 5,0000 |
| jasper | Dört | `45x33/30/fine/1/exact` | 8 | 16, 11 | 2,0000 | 8,0000 | 6,0000 |
| jasper | Işık | `45x33/50/fine/1/broken` | 8 | 20, 13 | 2,6683 | 4,7776 | 2,1092 |
| jasper | Farklı yüzey | `45x33/50/fine/1/broken` | 8 | 20, 13 | 2,6683 | 4,7776 | 2,1092 |
| jasper | Açılma | `45x33/50/fine/0/exact` | 16 | 17, 6 | 5,0000 | 15,0000 | 10,0000 |
| jasper | Son | `30x22/30/fine/0/exact` | 18 | — | 1,7464 | 3,2024 | 1,4560 |
| chert | Piksel | `30x22/50/fine/1/exact` | 14 | 12, 13 | 13,0000 | 22,0000 | 9,0000 |
| chert | Renk | `30x22/30/fine/0/exact` | 15 | 21, 6 | 4,0000 | 17,0000 | 13,0000 |
| chert | Kare | `30x22/30/fine/0/exact` | 18 | — | 1,7464 | 3,2044 | 1,4580 |
| chert | Zaman | `30x22/50/fine/1/exact` | 6 | — | 4,9482 | 5,5415 | 0,5933 |
| chert | Bölge | `45x33/50/fine/1/broken` | 8 | 20, 13 | 2,6683 | 4,7776 | 2,1092 |
| chert | Eş | `45x33/30/fine/1/exact` | 13 | 20, 12 | 1,0000 | 6,0000 | 5,0000 |
| chert | Dört | `45x33/30/fine/1/exact` | 8 | 16, 11 | 2,0000 | 8,0000 | 6,0000 |
| chert | Işık | `45x33/50/fine/1/broken` | 8 | 20, 13 | 2,6683 | 4,7776 | 2,1092 |
| chert | Farklı yüzey | `45x33/50/fine/1/broken` | 8 | 20, 13 | 2,6683 | 4,7776 | 2,1092 |
| chert | Açılma | `45x33/50/fine/0/exact` | 16 | 17, 6 | 5,0000 | 15,0000 | 10,0000 |
| chert | Son | `30x22/30/fine/0/exact` | 18 | — | 1,7464 | 3,2044 | 1,4580 |

Chert’te 45 × 33 çözünürlükte 30 kare/s, ince ağ, faz 1 ve doğru rehberle 8. karenin (16, 11) merkezinde hem merkez hem dört komşu rengini koruduğu halde renk hatası 2’den 8 koda çıktı. 45 × 33, 50 kare/s, ince ağ, faz 1 ve bozuk rehberle 8. karenin (20, 13) noktasında aynı duvarın ışığı değişirken rehber de farklı bir yüzey gösterdi. Bu merkezdeki 5 × 5 bölge hatası 2,6683’ten 4,7776’ya yükseldi.

V3 ve aday aynı konumda karşılaştırıldı. Piksel ve Eş satırları en büyük mutlak kanal hatası, Renk ve Dört satırları en büyük mutlak R−G veya B−G hatasıdır. Kare ve Zaman ilgili hata RMS değerleridir. Bölge, Işık ve Farklı yüzey satırlarında 5 × 5 pencere içindeki işaretli kanal ortalamalarının RMS değeri kullanıldı. Bölge sınıfı pencerenin merkezine uygulanır. Açılma ilk açık karede iki görüntünün en büyük kanal farkı, Son ise sabit bölümün en kötü kare RMS artışıdır. Konum sırası x, y. Kare ve konumlar sıfırdan başlar.

## Yeniden üretim

[Denetimler](test_fern.py) girdi özetlerini, bölgeleri, aynı konumda yapılan karşılaştırmaları, tepe adreslerini ve rapor tablolarını doğrular. JSON kökündeki `cases` ve `peaks` olaya, `wall` altındaki aynı alanlar bitkisiz eşe aittir. `contrast` eşleri kökte sıralanır. Uç örnekler ölçü, aynı konumdaki karşılaştırma değeri, yöntem değeri, koşul sırası, kare, x ve y içerir. `_growth` son eki en büyük artışı gösterir. Her yöntemin mutlak tepe değeri de saklandı. Koşul anahtarları boyut, hız, ağ, faz ve rehberden oluşur.

`odak` dizininde ilk iki komut testleri, üçüncü komut seçili koşulları, son komut ise dosyayı değiştirmeden tüm koşulları doğrular. Son komuttan `--check` çıkarılırsa kayıt yeniden oluşturulur.

```sh
taskset -c 1 python3 -B test_fern_scene.py
taskset -c 1 python3 -B test_fern.py
taskset -c 1 python3 -B test_fern.py --case 30x22/30/fine/0/exact 45x33/30/fine/1/exact 45x33/50/fine/1/broken
taskset -c 1 python3 -B fern.py --check
```

Tek iş parçacığındaki ilk ölçüm yaklaşık 338 saniye sürdü. `evidence/fern.json` SHA-256 özeti `ab4d598244a4c21ba094c9e8e89d3f147b18c9c4f5136e20029890ac55264557`.
