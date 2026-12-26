# Sade V4 · İzlek

**Karar V3’te kalmak.** Karşılaştırma noktası Eksen/Shield. V4 araştırma shader’ı yalnız 3.00 görüntüsüne uygulandı. V3 çıktılarına erişmiyor. Gerçek RX 9070 XT ve oyun ölçümleri yok.

## İnce çizgide yerel renk sıçraması

Renk, aynı parlaklıktaki iki farklı çizginin farkı. Boş, her birinin çizgisiz yüzeye göre farkı. V3 ve adayların aynı karelerine bakılır. Yeni olay için V3 iki renk ekseninde de sabitken adayda bir kod aşılmalı. Sayılar FP16 depolama ve RGB8 yuvarlaması sonrasında. Bilinen renk ve boş testleri 18.432 ve 36.864 geçiş, ayrılan set 221.184 ve 442.368 geçiş içeriyor. Tepe ve kötü koşul sütunları yeni renk çiftlerine ait. Dönüş ayrı bir deneyde beş sahnenin iki farklı fotoğrafında 320 kez aynı kamera konumuna dönüş sırasında V3 sabitken oluşan en az iki kodluk RGB değişimlerini sayar.

| Yöntem | Eski renk | Eski boş | Yeni renk | Yeni boş | Tepe | Kötü / 2.304 | Dönüş / 251.702 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| shield | 196 | 260 | 2862 | 4644 | 8 | 130 | 283 |
| anchor | 22 | 8 | 146 | 194 | 4 | 32 | 71 |
| vector | 144 | 170 | 1988 | 2706 | 8 | 112 | 66 |
| common | 158 | 206 | 1558 | 2206 | 5 | 66 | 189 |
| tether | 0 | 0 | 94 | 118 | 3 | 28 | 155 |
| elastic | 0 | 0 | 80 | 108 | 5 | 24 | 151 |
| orbit | 0 | 0 | 94 | 118 | 3 | 28 | 328 |
| sail | 26 | 32 | 178 | 218 | 5 | 370 | 315 |
| photo | 386 | 564 | 3888 | 6588 | 13 | 1298 | 323 |
| slopefit | 414 | 642 | 4442 | 7298 | 13 | 1374 | 360 |
| tempo | 442 | 630 | 4230 | 6980 | 12 | 1314 | 313 |
| weft | 260 | 326 | 3262 | 4988 | 9 | 160 | 313 |
| pulse | 32 | 56 | 563 | 731 | 6 | 40 | 328 |
| ripple | 90 | 124 | 910 | 1104 | 8 | 532 | 313 |
| bank | 84 | 111 | 869 | 1229 | 9 | 513 | 317 |
| wake | 90 | 124 | 910 | 1104 | 8 | 532 | 313 |

Tether, Elastic ve Orbit eski çizgi sınavında iki sayıyı da sıfırladı. Yeni zeminlerde üçü de hata üretti. [Aşama testi](stage.md) ve [yeni örneklerin ayrımı](unseen.md) sorunun nerede oluştuğunu gösteriyor.

## Sabit NVIDIA örneği ve uzun CPU benzetimi

Dokuz JPEG, tek bir The Witcher 3 sahnesinde üç stil ve üç geçişi gösteriyor. İlk 96 bölge katsayı hesabı için ayrıldı. Tabloda kalan 288 bölge var. N3 üçüncü geçişe RGB uzaklığıdır. Koyu, renk ve yatay fark aynı örneğin koyu bölgelerdeki ölçümleridir. Fren sütunu ayrı dört adet 4.096 adımlık akıştan gelir. Bu ölçülerde küçük değer daha iyi.

| Yöntem | N3 | Koyu | Koyu renk | Yatay fark | Kötü / 288 | Fren |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 4,05875 | 2,63045 | 1,98958 | 2,49906 | 0 | 0,21047 |
| shield | 3,52203 | 2,59635 | 2,05308 | 2,44783 | 104 | 0,24737 |
| anchor | 3,52203 | 2,59635 | 2,05308 | 2,44783 | 104 | 0,24371 |
| vector | 3,52203 | 2,59635 | 2,05308 | 2,44783 | 104 | 0,24709 |
| common | 3,52203 | 2,59635 | 2,05308 | 2,44783 | 104 | 0,24663 |
| tether | 3,57805 | 2,66936 | 2,09021 | 2,47042 | 130 | 0,29316 |
| elastic | 3,60492 | 2,70135 | 2,10583 | 2,48390 | 139 | 0,29579 |
| orbit | 3,57805 | 2,66936 | 2,09021 | 2,47042 | 130 | 0,29272 |
| sail | 3,55285 | 2,62027 | 2,02856 | 2,50510 | 121 | 0,28224 |
| photo | 3,46309 | 2,50972 | 1,91860 | 2,49076 | 82 | 0,20866 |
| slopefit | 3,51394 | 2,56203 | 1,96353 | 2,49267 | 98 | 0,21033 |
| tempo | 3,49386 | 2,53590 | 1,92371 | 2,47705 | 89 | 0,20916 |
| weft | 3,52599 | 2,59945 | 2,03116 | 2,45500 | 107 | 0,23347 |
| pulse | 3,57805 | 2,66936 | 2,09021 | 2,47042 | 130 | 0,29701 |
| ripple | 3,49386 | 2,53590 | 1,92371 | 2,47705 | 89 | 0,20895 |
| bank | 3,58314 | 2,66139 | 2,06180 | 2,53673 | 135 | 0,25825 |
| wake | 3,49386 | 2,53590 | 1,92371 | 2,47705 | 89 | 0,20903 |

Photo, sabit N3 ortalamasında ve uzun akışın frenleme bölümünde V3’ü geçti. Tekil renk sıçramaları arttı. İnce çizgide iyi sonuç veren Tether ise hem frenlemede hem koyu renk hatasında kaybetti. Kriterler tek aday üzerinde birlikte uygulanmalı.

## Yazılımsal Vulkan

384 × 216 çözünürlükte iki vekil ağ. Her tam grupta kontroller dahil 16.512 kare. Aynı sahneler tekrarlandı. 1.00 ve 2.00 için örneklenmiş görüntü ve girdi kilitleri korunmalı. Tüm sütunlarda küçük değer daha iyi. Kötü sayısı, düz koyu yüzeyde dalgalanmanın V3’ü aştığı koşulları gösterir.

İki kaydı da doğrulanan gruplar trace, link, rate.

| Yöntem | Düz iz | Düz değişim | Renkli iz | Renkli değişim | Doku iz | Doku değişim | Işık | Kötü / 8 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,09646 | 0,07458 | 0,40768 | 0,43249 | 0,82018 | 0,64926 | 0,71453 | 0 |
| shield | 0,10645 | 0,10023 | 0,34247 | 0,47808 | 0,63933 | 0,63797 | 0,52756 | 7 |
| anchor | 0,10645 | 0,10011 | 0,34247 | 0,47791 | 0,63952 | 0,63849 | 0,53419 | 7 |
| vector | 0,10645 | 0,10022 | 0,34247 | 0,47805 | 0,63953 | 0,63853 | 0,53452 | 7 |
| common | 0,10645 | 0,10018 | 0,34247 | 0,47801 | 0,63947 | 0,63821 | 0,53791 | 7 |
| tether | 0,10790 | 0,09965 | 0,34613 | 0,48124 | 0,62137 | 0,62297 | 0,52086 | 6 |
| elastic | 0,10231 | 0,09899 | 0,33692 | 0,47507 | 0,62235 | 0,62015 | 0,52012 | 6 |
| orbit | 0,10790 | 0,09965 | 0,34613 | 0,48124 | 0,62137 | 0,62297 | 0,52086 | 6 |
| sail | 0,07033 | 0,08325 | 0,37429 | 0,47935 | 0,64524 | 0,65745 | 0,40718 | 6 |
| photo | 0,11593 | 0,11051 | 0,39436 | 0,49631 | 0,71080 | 0,69193 | 0,42032 | 8 |
| slopefit | 0,08419 | 0,08995 | 0,33797 | 0,46053 | 0,69081 | 0,67558 | 0,41011 | 6 |
| tempo | 0,17535 | 0,11465 | 0,39427 | 0,48832 | 0,70333 | 0,68689 | 0,41791 | 8 |
| weft | 0,13378 | 0,11371 | 0,36340 | 0,49257 | 0,69469 | 0,65173 | 0,53053 | 6 |

Orbit ile Sail arasında tek fark koyu bölgede uygulanan ortak renk katsayısı. Katsayı çıkarılınca düz iz iyileşti. Sekiz koşulun altısında V3’ten yüksek olan dalgalanma devam etti. Doku değişimi de iki koşulda yükseldi. Sonuçlar, izi ve dalgalanmayı ayrı değerlendirme gereğini gösteriyor.

## Devam

Dört uzak komşunun ortalaması, tek bir güçlü değişimi de geniş bir alan değişimi gibi gösterebilir. Sıradaki deneyde aynı beş ölçümün kareler ortalaması ile ortalamanın karesini karşılaştır. Sabit ortalama altında bir noktaya yoğunlaşan değişimi dört noktaya yayılan değişimden ayır. Aynı renk ve ayrıntı sınırlarını koru. Önceden görülen örnekler yanında yeni bir kontrol ayır.

[Tekrar komutları](HOW.md) · [Donanım denetimi](donanim/KARSILASTIRMA.md) · [Dönüş testi](RETURN.md)
