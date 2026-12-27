# Ridge · Sert kesme ve delikli metal şerit

**Dört yeni aday da olay dizisinin 32 koşulunda V3’e göre genel mutlak RGB hatasını, zamansal RMS’yi ve kenar hatasını düşürdü.** FP16 → RGB8 çıkışında Willow bu üç hatayı sırasıyla %15,94, %16,62 ve %17,56 azalttı. Buna karşılık açılma izinde Reed 9, Willow 14, Larch 8, Alder 12 koşulda geriledi. Düz açık duvarın RGB hatası sırasıyla 26, 15, 30 ve 17 koşulda arttı. Dört adayda da doğrulanmış kayıplar var.

Willow kesme anında ortalama mutlak RGB hatasını 7,9797’den 5,5794’e düşürdü. Aynı karede şeridin açık duvar üzerindeki etkisi 0,8905’ten 1,0729’a yükseldi. Kesmede geçmiş sıfırlandığı için bu fark önceki çekimden gelen bir iz olarak yorumlanamaz. Şerit komşuluğu o anki hedefi de etkiliyor. Açılmadan sonra üç kare görünür kalan merkezlerde Willow ilk karede V3’ten düşük, sonraki iki karede yüksek iz verdi. Son duruş bölümünde Willow’un ortalama hatası 4,6905 ile V3’ün 4,9117 değerinin altında kalsa da V3’te sabit kalan noktalarda bir kodu aşan 2.107 yeni RGB adımı görüldü.

[Sahne](RIDGE-SCENE.md) 02b0d0f ile, [dört aday](grovemodel.py) ve [ölçüm betiği](ridge.py) afc8a369f885c72d223f74f5311c9a162978f0f8 ile sabitlendi. [Ön tasarım](GROVE-PLAN.md) ve [tam sayısal kayıt](evidence/ridge.json) yalnızca 3,00 düzeyini kapsar. Ridge örnekleri katsayı seçimine girmedi. Kabul eşikleri değişmedi.

## Kurulum

Her görüntü dizisinde iki boyut, iki hız, iki ağ vekili, iki başlangıç fazı ve iki hareket rehberi 32 koşul oluşturur. Delikli şeridin geçtiği olay ve aynı duvarın şeritsiz eşi ayrı ayrı 1.088 kare, toplam 2.263.040 pikseldir. Her dizide dört ısınma karesi ve dıştaki beş piksel elendiğinde 470.400 ölçüm kalır. Bu toplamlar dört fiziksel dizinin tekrarlarını içerir.

[Fern](FERN.md) ile aynı [CPU vekili](chase.py) kullanıldı. Güncel görüntü X için [wide veya fine hesabının](../koruma/quiet/quiet.py) üç ardışık geçişi hedeftir. Normal girdide iki eski katkı seçilen vektörle çift doğrusal örneklenir ve güvenle çarpılır. Faz 0 ağı doğrudan X üzerinde, faz 1 ağı X ve korunmuş ilk katkının kırpılmış toplamı üzerinde çalışır. Karşı katkıya eklenen 0,6 × (1 − güven) × güncel artış yalnız görüntü hesabına girer. Sonraki kareye ölçülen artış ve güvenle azaltılmış diğer katkı taşınır.

On girdinin sırası X, P, Q, boş alan, faz, karşı katkının geçmişi, kendi geçmişi, güven, 1 − güven ve seçilen vektördür. Önceki giriş RGB farkı sağlanmaz. Grove yalnız tam güvenli merkezlerde kendi fazının geçmişini kullanılabilir sayar. V3 son hesaplanır. Isınmadan sonraki ilk iki karede ve kesmede boş alana yapay değer vermenin sonuçları değiştirmediği denetlenir. Maskeler, diğer rehber, yüzey ve derinlik bilgileri, eş görüntü ve hedef yöntemlere verilmez.

Reed ile Willow sekiz, Larch ile Alder on altı terim kullanır. Willow ve Alder, onarımdan gelen ortak parlaklığa güven azaldıkça renk yönünden de katkı alır. Tam güvende her iki ikilinin çıktıları her merkezde birebir denetlenir. Bu eşitlik, kısmi güvenli bir komşuya veya önceki kareye bağlı ölçülere genişletilemez.

## Genel hata

Ölçüler 8 bit kod birimindedir. RGB ortalama mutlak kanal hatasını, RMS ortalama kare hatanın karekökünü gösterir. R−G ve B−G kanal farklarının, Y ise 0,2126 / 0,7152 / 0,0722 ağırlıklı parlaklığın mutlak hatasıdır. Zaman, hedef çıkarıldıktan sonra kalan işaretli hatanın doğru rehberle taşınan önceki hatadan farkının RMS değeridir. Her ölçümde ilgili bütün merkezler eşit ağırlıklıdır. Zaman sütunu kesme dışındaki 454.720 geçişi içerir.

### Olay, FP16 → RGB8

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,0469 | 11,0445 | 10,8281 | 7,7330 | 4,1601 | 6,6797 |
| shield | 5,6613 | 9,4455 | 9,5519 | 6,3052 | 3,6559 | 5,2063 |
| galena | 6,5365 | 9,7688 | 9,4356 | 7,1965 | 4,0254 | 5,9362 |
| mica | 6,3795 | 9,5731 | 9,1227 | 7,0855 | 3,9353 | 5,8341 |
| jasper | 6,9136 | 10,7398 | 9,7655 | 8,6841 | 4,5231 | 6,1478 |
| reed | 6,1473 | 9,3890 | 9,2723 | 7,6157 | 4,1566 | 5,3482 |
| willow | 5,9235 | 9,0830 | 9,0285 | 7,0238 | 3,9018 | 5,2596 |
| larch | 6,3974 | 9,4858 | 9,2472 | 7,5736 | 4,1420 | 5,6577 |
| alder | 6,1798 | 9,1784 | 8,9979 | 6,9739 | 3,8837 | 5,5651 |

### Olay, ham çıkış

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,0509 | 11,0383 | 10,8176 | 7,7063 | 4,1424 | 6,6799 |
| shield | 5,6537 | 9,4372 | 9,5406 | 6,2806 | 3,6385 | 5,1939 |
| galena | 6,5362 | 9,7630 | 9,4249 | 7,1763 | 4,0093 | 5,9320 |
| mica | 6,3808 | 9,5672 | 9,1113 | 7,0752 | 3,9132 | 5,8312 |
| jasper | 6,9156 | 10,7341 | 9,7551 | 8,6708 | 4,5132 | 6,1481 |
| reed | 6,1459 | 9,3827 | 9,2628 | 7,6061 | 4,1445 | 5,3447 |
| willow | 5,9212 | 9,0766 | 9,0188 | 7,0127 | 3,8909 | 5,2548 |
| larch | 6,3953 | 9,4787 | 9,2365 | 7,5602 | 4,1288 | 5,6536 |
| alder | 6,1768 | 9,1718 | 8,9880 | 6,9609 | 3,8693 | 5,5610 |

### Şeritsiz eş, FP16 → RGB8

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 5,9849 | 8,5089 | 7,1918 | 6,6590 | 3,4389 | 5,4479 |
| shield | 4,7647 | 6,9241 | 6,2532 | 5,2627 | 2,9742 | 4,2770 |
| galena | 5,8400 | 7,8503 | 6,3653 | 6,4331 | 3,4308 | 5,1125 |
| mica | 5,6077 | 7,6188 | 6,0935 | 6,3035 | 3,3568 | 4,9150 |
| jasper | 6,0983 | 8,6327 | 6,5981 | 7,7644 | 3,8532 | 5,2335 |
| reed | 5,5621 | 7,7748 | 6,3607 | 6,7067 | 3,4750 | 4,6521 |
| willow | 5,3860 | 7,4557 | 6,1367 | 6,1137 | 3,2554 | 4,6420 |
| larch | 5,8657 | 7,9116 | 6,3392 | 6,6546 | 3,4557 | 5,0121 |
| alder | 5,6912 | 7,5985 | 6,1134 | 6,0588 | 3,2262 | 4,9931 |

Aşağıdaki tablolarda hem çıktı hem hedef önce en yakın FP16 değerine, ardından RGB8’e yuvarlanır. Eşit uzaklıktaki kodlardan çift olanı alınır. Hareketle hizalama gerekiyorsa uzamsal örnekleme bu işlemden sonra yapılır. Olay dizisinin 55 ve şeritsiz eşin 47 maskesi hem ham hem kodlanmış çıkışta kaydedildi. Rehbere bağlı yüzey karışması ve şerit etkisi yalnız olay dizisinde ölçüldü.

## Malzeme ve hareket

İlk tablo ortalama mutlak RGB hatasını gösterir. İnce metal, yüzey sınırı, delikten görünen duvar, dış çerçeve, kabartma ve oluk maskeleri ayrı izlenir. Son iki sütunda şeritsiz duvarda merkez rengi dört komşusunun hepsiyle aynı kalan 44.416 açık nokta ile en az bir komşusu farklı olan 310.080 açık nokta karşılaştırılır. Maskeler örtüşebilir.

| Yöntem | İnce | Kenar | Delik | Çerçeve | Kabartma | Oluk | Düz | Dokulu |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 10,6678 | 8,7214 | 8,5413 | 18,7902 | 9,2056 | 4,7301 | 4,1342 | 7,0569 |
| shield | 8,6065 | 7,1337 | 7,3156 | 16,3276 | 7,5525 | 3,4369 | 3,5315 | 5,6744 |
| galena | 9,0274 | 7,6781 | 7,5942 | 15,7787 | 7,5746 | 4,3646 | 4,8963 | 6,5560 |
| mica | 9,2097 | 7,5883 | 7,1847 | 15,8883 | 7,2269 | 4,2843 | 4,7240 | 6,2961 |
| jasper | 10,2768 | 8,3395 | 8,1872 | 17,9086 | 8,6908 | 4,1156 | 4,6189 | 6,9309 |
| reed | 8,0466 | 7,2633 | 7,5029 | 13,4556 | 7,1655 | 4,5067 | 4,3267 | 6,3142 |
| willow | 7,7118 | 6,9797 | 7,2702 | 13,1986 | 6,8670 | 4,3280 | 4,1608 | 6,1116 |
| larch | 8,1394 | 7,4483 | 7,7788 | 13,5924 | 7,5213 | 4,6943 | 4,6217 | 6,6032 |
| alder | 7,8218 | 7,1758 | 7,5495 | 13,3095 | 7,2229 | 4,5568 | 4,4608 | 6,4027 |

Fren, hareketin ikinci yarısıdır. İlk sıfır hız karesinde lamba renk değiştirir. Duruş bu kareyi, lamba ve sabit sütunları aynı karede rengi değişen ve değişmeyen açık duvarı gösterir. Son, her iki duruşun ardından gelen sabit merkezlerdir. Son kare yalnız ikinci çekimin bitişidir.

| Yöntem | Hareket | Fren | Duruş | Lamba | Sabit | Son | Son-kare |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,7516 | 7,6695 | 7,0070 | 9,0447 | 5,0909 | 4,9117 | 4,3680 |
| shield | 6,2726 | 6,2060 | 5,7107 | 7,8408 | 3,9747 | 3,9104 | 3,6060 |
| galena | 6,9954 | 6,9349 | 6,6148 | 8,1204 | 5,4117 | 5,1885 | 4,9456 |
| mica | 6,8019 | 6,7231 | 6,4072 | 7,5704 | 5,2352 | 5,1990 | 4,9465 |
| jasper | 7,2730 | 7,2463 | 6,9621 | 8,7486 | 5,3349 | 5,8041 | 5,6407 |
| reed | 6,6348 | 6,5980 | 6,1620 | 8,3876 | 4,5659 | 4,6905 | 4,3895 |
| willow | 6,3735 | 6,3375 | 5,9114 | 8,1145 | 4,3737 | 4,6905 | 4,3895 |
| larch | 6,8612 | 6,8204 | 6,4131 | 8,5802 | 4,9271 | 5,0067 | 4,7041 |
| alder | 6,6094 | 6,5692 | 6,1657 | 8,2978 | 4,7375 | 5,0067 | 4,7041 |

### Kesme ve toparlanma

İkinci çekimin ilk karesinde güven sıfırdır. İki eski katkının sıfırlandığı ve ölçülmeyen katkının geçmişe yazılmadığı denetlenir. Bu karede tek güncel gözlem vardır. İlk başlatmadaki iki gözlem kullanılmaz. 15.680 kesme merkezi uzamsal hata ve tepe aramalarında kalır. İki ilgisiz çekim arasında zaman, renk veya iz adımı hesaplanmaz. +1 ve +2 sonraki iki karedir. İlk beş sütun ortalama mutlak RGB hatası, son üç sütun açık duvarda olay ve eş çıktılar arasındaki mutlak RGB farkıdır.

| Yöntem | Kesme | +1 | +2 | Açılma | Kapanma | Kesme-iz | +1-iz | +2-iz |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,9797 | 8,3030 | 8,1055 | 10,2755 | 11,2103 | 0,8905 | 1,5348 | 1,7841 |
| shield | 5,5918 | 6,8121 | 6,6051 | 8,5781 | 9,2383 | 1,0174 | 1,5049 | 1,7997 |
| galena | 6,6389 | 7,5130 | 7,3443 | 8,8530 | 9,3359 | 0,9812 | 1,5419 | 1,8220 |
| mica | 6,1404 | 7,3205 | 7,1837 | 8,2795 | 9,4774 | 1,0060 | 1,5311 | 1,8036 |
| jasper | 7,3955 | 7,7881 | 7,6061 | 9,0966 | 10,0623 | 0,9624 | 1,5701 | 1,8328 |
| reed | 6,5665 | 7,2447 | 7,0175 | 8,7017 | 8,7201 | 1,0137 | 1,6169 | 1,8849 |
| willow | 5,5794 | 6,9382 | 6,7253 | 8,4086 | 8,3469 | 1,0729 | 1,6330 | 1,9012 |
| larch | 6,8250 | 7,4482 | 7,2352 | 8,9115 | 8,7981 | 1,0036 | 1,5965 | 1,8528 |
| alder | 5,8281 | 7,1386 | 6,9449 | 8,6245 | 8,4407 | 1,0708 | 1,6147 | 1,8695 |

### Güven ve faz

Eksik, 58.824 sıfır güvenli merkezi kapsar. Kesmesiz sütununda kesme çıkarıldıktan sonra 43.144 merkez kalır. Kısmi, sıfır ile bir arasındaki üç düzeyin birleşimidir. İkinci tabloda faz, ölçüm anındaki ağ geçişidir.

| Yöntem | Eksik | Kesmesiz | ⅛ | ½ | ⅞ | Kısmi | Tam |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,6640 | 7,5492 | 7,4436 | 7,4819 | 7,7566 | 7,5610 | 6,6831 |
| shield | 5,3553 | 5,2693 | 5,3420 | 5,8143 | 6,5823 | 5,9138 | 5,6094 |
| galena | 6,3275 | 6,2143 | 6,3407 | 7,0342 | 8,0614 | 7,1467 | 6,3007 |
| mica | 5,8609 | 5,7594 | 5,9611 | 6,3218 | 7,3547 | 6,5470 | 6,4109 |
| jasper | 7,0203 | 6,8839 | 6,9595 | 7,1690 | 7,8068 | 7,3125 | 6,7088 |
| reed | 6,0947 | 5,9232 | 6,0234 | 6,3162 | 7,1206 | 6,4876 | 6,0026 |
| willow | 5,1604 | 5,0081 | 5,3071 | 5,9277 | 7,0558 | 6,0982 | 6,0026 |
| larch | 6,3669 | 6,2004 | 6,3003 | 6,5858 | 7,3564 | 6,7484 | 6,2432 |
| alder | 5,4529 | 5,3165 | 5,6052 | 6,2145 | 7,2930 | 6,3722 | 6,2432 |

| Yöntem | Eksik-0 | Eksik-1 | Ara-0 | Ara-1 | Tam-0 | Tam-1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,8433 | 7,4846 | 7,7300 | 7,3919 | 6,8135 | 6,5526 |
| shield | 5,3368 | 5,3738 | 5,9838 | 5,8439 | 5,8102 | 5,4086 |
| galena | 7,0098 | 5,6452 | 7,3019 | 6,9916 | 6,1526 | 6,4489 |
| mica | 5,8208 | 5,9010 | 6,4158 | 6,6781 | 6,2584 | 6,5634 |
| jasper | 6,9942 | 7,0463 | 7,1922 | 7,4327 | 6,6387 | 6,7790 |
| reed | 6,0683 | 6,1211 | 6,3631 | 6,6122 | 5,9568 | 6,0483 |
| willow | 5,1203 | 5,2005 | 5,9473 | 6,2491 | 5,9568 | 6,0483 |
| larch | 6,3394 | 6,3944 | 6,6279 | 6,8688 | 6,2088 | 6,2775 |
| alder | 5,4080 | 5,4978 | 6,2256 | 6,5188 | 6,2088 | 6,2775 |

### Yanlış yüzeyden örnek

Seçilen hareket rehberinin önceki rasterde okuduğu dört noktanın farklı yüzeye düşen toplam ağırlığı m olsun. İlk dört sütun sırasıyla m = 0, m > 0, 0 < m < 1 ve m = 1 koşullarına aittir. Diğer sütunlar m > 0 için açık duvar, ince şerit, tam ve kısmi güven alt kümeleridir. Tümü kesme dışındadır. Ağırlık seçilen konumun geometrisine aittir. Sıfır güvenli merkezde eski katkı kullanılmaz.

| Yöntem | Aynı | Farklı | Karışık | Tümü | Duvar | İnce | Tam | Kısmi |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 6,0803 | 10,3847 | 9,6022 | 12,4736 | 10,4662 | 12,5131 | 11,2279 | 9,8600 |
| shield | 4,8638 | 8,5482 | 7,8346 | 10,4533 | 8,7112 | 10,4258 | 9,6275 | 7,9178 |
| galena | 5,9054 | 8,7962 | 8,1660 | 10,4787 | 8,9721 | 10,2249 | 9,1520 | 9,0627 |
| mica | 5,7652 | 8,6330 | 8,0243 | 10,2582 | 8,3826 | 10,4338 | 9,4738 | 8,2061 |
| jasper | 6,2345 | 9,2859 | 8,7322 | 10,7643 | 9,2394 | 11,3119 | 9,5297 | 9,3401 |
| reed | 5,4905 | 8,4496 | 7,8651 | 10,0102 | 8,8503 | 9,4935 | 9,1514 | 8,1355 |
| willow | 5,3336 | 8,1055 | 7,5273 | 9,6492 | 8,5492 | 9,0737 | 9,1514 | 7,5984 |
| larch | 5,7715 | 8,5869 | 8,0185 | 10,1044 | 9,0572 | 9,5533 | 9,2350 | 8,3203 |
| alder | 5,6191 | 8,2577 | 7,6967 | 9,7557 | 8,7636 | 9,1542 | 9,2350 | 7,8088 |

D doğru, B bozuk vektördür. İlk iki çift aynı geometrik maskeleri kullanır. Son iki çiftte farklı yüzeylere düşen noktalar rehbere göre değişir.

| Yöntem | RGB D | RGB B | İz D | İz B | Farklı D | Farklı B | Kısmi D | Kısmi B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 6,9480 | 7,1458 | 6,2896 | 5,6466 | 9,8154 | 11,1824 | 9,4006 | 10,5152 |
| shield | 5,5677 | 5,7549 | 6,0876 | 5,7784 | 8,0280 | 9,2773 | 7,4976 | 8,5172 |
| galena | 6,4464 | 6,6266 | 5,8436 | 5,6706 | 8,3470 | 9,4257 | 8,6375 | 9,6693 |
| mica | 6,2980 | 6,4610 | 5,7306 | 5,6470 | 8,1684 | 9,2841 | 7,8695 | 8,6862 |
| jasper | 6,8479 | 6,9793 | 5,5338 | 5,3776 | 8,8966 | 9,8315 | 9,0127 | 9,8071 |
| reed | 6,0446 | 6,2501 | 5,8359 | 5,6571 | 7,9876 | 9,0972 | 7,8135 | 8,5949 |
| willow | 5,8224 | 6,0246 | 5,9248 | 5,7540 | 7,6586 | 8,7317 | 7,3093 | 8,0108 |
| larch | 6,2973 | 6,4976 | 5,7867 | 5,6154 | 8,1475 | 9,2027 | 8,0248 | 8,7417 |
| alder | 6,0815 | 6,2780 | 5,8699 | 5,7085 | 7,8319 | 8,8546 | 7,5422 | 8,1892 |

## Açılma ve adımlar

İz, fiziksel olarak ilk kez açılan 39.600 merkezde olay ile eş çıktının ortalama mutlak RGB farkıdır. İlk, ikinci ve üçüncü kare sütunlarında art arda üç kare görünen 20.368 nokta eşlenir. Delik ve duruş sütunları da açık merkezlerde iz ölçer. Son iki sütunda olay ile eşin hedef farkı çıkarılır. Bunlar işaretli hatalar arası ortalama mutlak RGB ve renk farkıdır. Komşu şerit üç geçişli hedefi de etkileyebilir.

| Yöntem | İz | İlk | İkinci | Üçüncü | Delik | Duruş | Hata | Renk |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 5,9681 | 6,2156 | 2,6996 | 2,3200 | 5,1670 | 1,8099 | 6,9999 | 6,4169 |
| shield | 5,9330 | 5,9269 | 2,7506 | 2,4776 | 5,5188 | 1,9268 | 6,1075 | 5,8307 |
| galena | 5,7571 | 5,8084 | 2,8036 | 2,5034 | 5,4114 | 1,8495 | 5,8144 | 6,0577 |
| mica | 5,6888 | 5,6814 | 2,7724 | 2,5012 | 5,4464 | 1,8456 | 5,4597 | 5,8105 |
| jasper | 5,4557 | 5,5266 | 2,6864 | 2,3744 | 5,0953 | 1,7763 | 5,8626 | 6,3979 |
| reed | 5,7465 | 5,8551 | 2,7694 | 2,4711 | 5,3342 | 1,8567 | 5,9168 | 6,3963 |
| willow | 5,8394 | 5,9431 | 2,8147 | 2,5030 | 5,4248 | 1,8567 | 5,7642 | 6,1152 |
| larch | 5,7010 | 5,8040 | 2,7618 | 2,4743 | 5,3071 | 1,8403 | 5,8866 | 6,3936 |
| alder | 5,7892 | 5,8842 | 2,8112 | 2,5050 | 5,3963 | 1,8403 | 5,7379 | 6,1160 |

Alan, açık duvarda V3’te iki kodu aşmayan izlerden adayda bu sınırı aşanların sayısıdır. RGB ve renk adımları art arda iki karede açık ekran noktalarının olay−eş farkı üzerinden hesaplanır. Taşınan adımlar hareket sırasında doğru vektörle örneklenen önceki giriş RGB’si değişmeyen 48.856 merkezde doğrudan olay çıktısını karşılaştırır. Son adımlar sabit bölümün ekran merkezlerine aittir. Her adımda V3’te ilgili ölçünün değişmediği ve adayda bir kodu aştığı noktalar sayılır. RGB üç kanalın, renk ise R−G ve B−G farklarının en büyük mutlak değişimidir. Zaman sütunu sabit bölümün zamansal RMS değeridir.

| Yöntem | Alan | RGB | Renk | Taşınan-RGB | Taşınan-renk | Son-RGB | Son-renk | Zaman |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2,6717 |
| shield | 3830 | 576 | 1062 | 3 | 63 | 1009 | 1255 | 2,7024 |
| galena | 3774 | 1505 | 1370 | 24 | 38 | 3845 | 1514 | 2,5970 |
| mica | 3809 | 1142 | 945 | 9 | 32 | 2393 | 238 | 2,3517 |
| jasper | 4040 | 1098 | 746 | 4 | 8 | 2253 | 123 | 2,3049 |
| reed | 4252 | 1064 | 773 | 4 | 14 | 2089 | 181 | 2,6507 |
| willow | 4396 | 1074 | 832 | 6 | 35 | 2107 | 225 | 2,5491 |
| larch | 4118 | 1099 | 854 | 4 | 13 | 2204 | 145 | 2,6144 |
| alder | 4397 | 1094 | 909 | 8 | 28 | 2216 | 180 | 2,5059 |

## Ayrıntı ve renk

Sağ ve alt komşuyla yatay ve dikey farklar hesaplanır. Her iki nokta beş piksel içeride kalır. Kenar, renk ve Y sütunları bu farkların hedefe göre mutlak hatalarıdır. Kayıp ve ek, çıktı kenar büyüklüğünün hedefin altında veya üstünde kalan kısmıdır. Solma ve artış, aynı ayrımı merkezdeki en yüksek ve en düşük kanal farkında gösterir. Son iki sütun ince şerit ve delik merkezlerindeki kenar hatasıdır.

| Yöntem | Kenar | Renk | Y | Kayıp | Ek | Solma | Artış | İnce | Delik |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 8,6382 | 8,1099 | 8,1292 | 7,0537 | 1,3029 | 5,3442 | 2,6469 | 13,7124 | 10,6067 |
| shield | 7,4269 | 7,0338 | 6,8300 | 6,0050 | 1,2120 | 4,8641 | 1,9101 | 12,0560 | 9,3639 |
| galena | 7,5516 | 7,5275 | 6,7163 | 6,3007 | 1,0321 | 5,0720 | 2,5090 | 11,7841 | 9,1926 |
| mica | 7,4412 | 7,3965 | 6,6486 | 6,3357 | 0,9057 | 4,9242 | 2,5721 | 11,6391 | 8,9309 |
| jasper | 8,4001 | 8,8341 | 7,2817 | 7,0612 | 1,1138 | 6,5285 | 2,6562 | 13,2837 | 10,1384 |
| reed | 7,3658 | 7,8966 | 6,3170 | 5,8739 | 1,2540 | 5,1575 | 2,7701 | 11,3758 | 9,0940 |
| willow | 7,1212 | 7,4974 | 6,2160 | 5,6801 | 1,2191 | 4,7846 | 2,5478 | 11,0445 | 8,8254 |
| larch | 7,4462 | 7,8721 | 6,4612 | 5,9656 | 1,2484 | 5,1146 | 2,7703 | 11,4494 | 9,1857 |
| alder | 7,2090 | 7,4646 | 6,3576 | 5,7775 | 1,2136 | 4,7287 | 2,5648 | 11,1310 | 8,9234 |

### V3’e göre gerileyen koşullar

Her sütun 32 koşul içinde ilgili hata veya izin V3’ten daha yüksek çıktığı koşul sayısını gösterir. Karşılaştırma payı önceki sınavlardaki 10⁻¹⁰ değeridir.

| Yöntem | RGB | Zaman | R−G | B−G | Kenar | Kısmi | Kesme | Farklı | Son | İz |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| shield | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 12 |
| galena | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 29 | 9 |
| mica | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 30 | 7 |
| jasper | 16 | 0 | 32 | 32 | 10 | 16 | 16 | 0 | 32 | 4 |
| reed | 0 | 0 | 0 | 8 | 0 | 0 | 0 | 0 | 0 | 9 |
| willow | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 14 |
| larch | 0 | 0 | 0 | 4 | 0 | 0 | 0 | 0 | 16 | 8 |
| alder | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 16 | 12 |

### Aynı merkezde yöntem farkları

İlk dört karşılaştırma Jasper’a göredir. Son iki karşılaştırmada terim sayısı sabitken renk taşıma eklenir. Negatif fark daha düşük hatadır. Fazlar RGB ortalama mutlak kanal hatasındaki değişimi, renk sütunu R−G ve B−G hatalarındaki ortalama değişimi gösterir. Son iki sütun RGB hatası azalan ve artan merkezlerin sayısıdır. Eksik grubu burada kesme haricidir.

| Bölge | Çift | RGB | Faz 0 | Faz 1 | Renk | İyileşen | Gerileyen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Tümü | reed−jasper | -0,7663 | -0,7529 | -0,7797 | -0,7174 | 233012 | 148978 |
| Tümü | willow−jasper | -0,9901 | -0,9856 | -0,9946 | -1,1408 | 257345 | 141235 |
| Tümü | larch−jasper | -0,5162 | -0,4949 | -0,5375 | -0,7458 | 168949 | 187450 |
| Tümü | alder−jasper | -0,7338 | -0,7219 | -0,7457 | -1,1748 | 190403 | 181750 |
| Tümü | willow−reed | -0,2238 | -0,2328 | -0,2149 | -0,4234 | 87812 | 17425 |
| Tümü | alder−larch | -0,2176 | -0,2270 | -0,2083 | -0,4290 | 82913 | 18796 |
| Kesme | reed−jasper | -0,8290 | -0,8308 | -0,8272 | -0,8787 | 8144 | 5540 |
| Kesme | willow−jasper | -1,8161 | -1,8303 | -1,8019 | -2,8739 | 10360 | 4516 |
| Kesme | larch−jasper | -0,5705 | -0,5714 | -0,5696 | -0,9284 | 5928 | 5936 |
| Kesme | alder−jasper | -1,5673 | -1,5872 | -1,5474 | -2,9605 | 8316 | 5072 |
| Kesme | willow−reed | -0,9871 | -0,9995 | -0,9747 | -1,9952 | 9140 | 2224 |
| Kesme | alder−larch | -0,9969 | -1,0158 | -0,9779 | -2,0320 | 8252 | 2004 |
| Eksik | reed−jasper | -0,9607 | -0,9605 | -0,9609 | -0,7908 | 22062 | 12493 |
| Eksik | willow−jasper | -1,8758 | -1,8898 | -1,8618 | -2,5349 | 29863 | 10116 |
| Eksik | larch−jasper | -0,6835 | -0,6851 | -0,6819 | -0,8237 | 15993 | 16912 |
| Eksik | alder−jasper | -1,5674 | -1,5859 | -1,5489 | -2,5956 | 22258 | 15529 |
| Eksik | willow−reed | -0,9151 | -0,9293 | -0,9010 | -1,7441 | 25376 | 4812 |
| Eksik | alder−larch | -0,8839 | -0,9008 | -0,8670 | -1,7719 | 23163 | 5500 |
| Kısmi | reed−jasper | -0,8248 | -0,8291 | -0,8205 | -0,6782 | 65789 | 39030 |
| Kısmi | willow−jasper | -1,2142 | -1,2449 | -1,1836 | -1,3949 | 80105 | 34688 |
| Kısmi | larch−jasper | -0,5641 | -0,5643 | -0,5640 | -0,7084 | 47010 | 50831 |
| Kısmi | alder−jasper | -0,9403 | -0,9666 | -0,9139 | -1,4317 | 59811 | 47378 |
| Kısmi | willow−reed | -0,3894 | -0,4157 | -0,3631 | -0,7167 | 53296 | 10389 |
| Kısmi | alder−larch | -0,3761 | -0,4023 | -0,3500 | -0,7234 | 51498 | 11292 |
| Tam | reed−jasper | -0,7063 | -0,6819 | -0,7307 | -0,7152 | 137017 | 91915 |
| Tam | willow−jasper | -0,7063 | -0,6819 | -0,7307 | -0,7152 | 137017 | 91915 |
| Tam | larch−jasper | -0,4657 | -0,4298 | -0,5015 | -0,7409 | 100018 | 113771 |
| Tam | alder−jasper | -0,4657 | -0,4298 | -0,5015 | -0,7409 | 100018 | 113771 |
| Tam | willow−reed | 0,0000 | 0,0000 | 0,0000 | 0,0000 | 0 | 0 |
| Tam | alder−larch | 0,0000 | 0,0000 | 0,0000 | 0,0000 | 0 | 0 |
| Kısmi-farklı | reed−jasper | -1,2046 | -1,2212 | -1,1880 | -0,6866 | 19168 | 9050 |
| Kısmi-farklı | willow−jasper | -1,7417 | -1,8120 | -1,6714 | -1,5117 | 25543 | 7267 |
| Kısmi-farklı | larch−jasper | -1,0199 | -1,0256 | -1,0141 | -0,7049 | 15766 | 11176 |
| Kısmi-farklı | alder−jasper | -1,5313 | -1,5944 | -1,4682 | -1,5478 | 21817 | 9625 |
| Kısmi-farklı | willow−reed | -0,5371 | -0,5908 | -0,4834 | -0,8251 | 18795 | 2673 |
| Kısmi-farklı | alder−larch | -0,5114 | -0,5688 | -0,4541 | -0,8430 | 17998 | 2907 |

## Tepe noktaları

Koşul anahtarında boyut, kare/s, ağ, başlangıç fazı ve hareket rehberi yer alır. Bütün adresler sıfırdan başlar. Kare ölçüsü o karedeki seçili merkezlerin RGB RMS hatasıdır. Zaman ölçüsü aynı şekilde hareketle hizalanmış hata değişimini kullanır. Piksel ve iz en büyük mutlak kanalı, renk en büyük kanal farkı hatasını gösterir. Alan, kesme, kısmi güvenle farklı yüzey, ince metal ve delik için 5 × 5 pencerede işaretli hatanın kanal başına ortalaması alınır, üç ortalamanın RMS değeri hesaplanır. Seçim merkezi maskeye bağlıdır. Pencere iç sınırda kalır. Açılma satırı tek merkezdeki iz tepesini, son satırı duruş sonrası en kötü kareyi gösterir. Bir yöntemde hiç yeni adım yoksa JSON’daki sıfır değerli adım tepesinin koordinatı bir olaya karşılık gelmez.

### En yüksek mutlak hata

| Yöntem | Ölçü | Koşul | Kare | x, y | V3 | Aday | Fark |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| reed | Piksel | `48x30/48/fine/1/exact` | 26 | 17, 13 | 84,0000 | 92,0000 | 8,0000 |
| reed | Renk | `48x30/48/fine/0/broken` | 35 | 42, 20 | 128,0000 | 134,0000 | 6,0000 |
| reed | Kare | `32x20/48/fine/1/broken` | 4 | — | 21,9369 | 18,5658 | -3,3712 |
| reed | Zaman | `32x20/32/fine/0/exact` | 11 | — | 22,3836 | 19,3118 | -3,0718 |
| reed | Alan | `48x30/32/fine/1/exact` | 12 | 40, 8 | 15,8344 | 17,6618 | 1,8273 |
| reed | Kesme | `48x30/32/fine/0/exact` | 16 | 32, 10 | 13,5668 | 15,1405 | 1,5737 |
| reed | Açılma | `48x30/48/fine/1/broken` | 28 | 20, 11 | 48,0000 | 59,0000 | 11,0000 |
| reed | Kısmi | `48x30/32/fine/1/exact` | 20 | 15, 16 | 12,1675 | 13,7520 | 1,5845 |
| reed | İnce | `32x20/48/fine/0/broken` | 13 | 8, 7 | 15,1752 | 12,7651 | -2,4101 |
| reed | Delik | `32x20/48/fine/1/broken` | 4 | 17, 12 | 15,5326 | 13,0769 | -2,4557 |
| reed | Son | `32x20/32/fine/1/broken` | 13 | — | 11,2140 | 9,3708 | -1,8432 |
| willow | Piksel | `48x30/48/fine/1/exact` | 26 | 17, 13 | 84,0000 | 91,0000 | 7,0000 |
| willow | Renk | `48x30/48/fine/0/broken` | 35 | 42, 20 | 128,0000 | 134,0000 | 6,0000 |
| willow | Kare | `32x20/48/fine/1/broken` | 4 | — | 21,9369 | 18,3024 | -3,6345 |
| willow | Zaman | `32x20/32/fine/0/exact` | 11 | — | 22,3836 | 18,9403 | -3,4434 |
| willow | Alan | `48x30/32/fine/1/exact` | 12 | 40, 8 | 15,8344 | 17,5562 | 1,7218 |
| willow | Kesme | `48x30/32/fine/0/exact` | 16 | 32, 10 | 13,5668 | 11,1445 | -2,4223 |
| willow | Açılma | `48x30/48/fine/1/broken` | 28 | 20, 11 | 48,0000 | 59,0000 | 11,0000 |
| willow | Kısmi | `48x30/32/fine/1/broken` | 21 | 16, 10 | 12,1355 | 12,8137 | 0,6782 |
| willow | İnce | `32x20/48/fine/0/broken` | 13 | 8, 7 | 15,1752 | 12,5058 | -2,6694 |
| willow | Delik | `32x20/48/fine/1/broken` | 4 | 17, 12 | 15,5326 | 12,7854 | -2,7471 |
| willow | Son | `32x20/32/fine/1/broken` | 13 | — | 11,2140 | 9,3708 | -1,8432 |
| larch | Piksel | `48x30/48/fine/1/exact` | 26 | 17, 13 | 84,0000 | 89,0000 | 5,0000 |
| larch | Renk | `48x30/48/fine/0/broken` | 35 | 42, 20 | 128,0000 | 135,0000 | 7,0000 |
| larch | Kare | `32x20/48/fine/1/broken` | 4 | — | 21,9369 | 18,5135 | -3,4235 |
| larch | Zaman | `32x20/32/fine/0/exact` | 11 | — | 22,3836 | 19,2121 | -3,1715 |
| larch | Alan | `48x30/32/fine/1/broken` | 12 | 40, 8 | 15,8344 | 16,8301 | 0,9956 |
| larch | Kesme | `48x30/32/fine/0/exact` | 16 | 32, 10 | 13,5668 | 14,6827 | 1,1159 |
| larch | Açılma | `48x30/48/fine/1/broken` | 28 | 20, 11 | 48,0000 | 55,0000 | 7,0000 |
| larch | Kısmi | `48x30/32/fine/1/exact` | 20 | 15, 16 | 12,1675 | 12,8635 | 0,6960 |
| larch | İnce | `32x20/48/fine/0/broken` | 13 | 8, 7 | 15,1752 | 12,7077 | -2,4675 |
| larch | Delik | `32x20/48/fine/1/broken` | 4 | 17, 12 | 15,5326 | 12,9497 | -2,5828 |
| larch | Son | `32x20/32/fine/1/broken` | 13 | — | 11,2140 | 9,5267 | -1,6874 |
| alder | Piksel | `48x30/48/fine/1/exact` | 26 | 17, 13 | 84,0000 | 88,0000 | 4,0000 |
| alder | Renk | `48x30/48/fine/0/broken` | 35 | 42, 20 | 128,0000 | 135,0000 | 7,0000 |
| alder | Kare | `32x20/48/fine/1/broken` | 4 | — | 21,9369 | 18,2709 | -3,6660 |
| alder | Zaman | `32x20/32/fine/0/exact` | 11 | — | 22,3836 | 18,8550 | -3,5286 |
| alder | Alan | `48x30/32/fine/1/broken` | 12 | 40, 8 | 15,8344 | 16,7575 | 0,9230 |
| alder | Kesme | `48x30/32/fine/0/exact` | 16 | 32, 10 | 13,5668 | 10,4326 | -3,1342 |
| alder | Açılma | `48x30/48/fine/1/broken` | 28 | 20, 11 | 48,0000 | 55,0000 | 7,0000 |
| alder | Kısmi | `32x20/48/fine/0/broken` | 13 | 8, 7 | 15,1752 | 12,4909 | -2,6843 |
| alder | İnce | `32x20/48/fine/0/broken` | 13 | 8, 7 | 15,1752 | 12,4909 | -2,6843 |
| alder | Delik | `32x20/48/fine/1/broken` | 4 | 17, 12 | 15,5326 | 12,6516 | -2,8809 |
| alder | Son | `32x20/32/fine/1/broken` | 13 | — | 11,2140 | 9,5267 | -1,6874 |

### V3’e göre en büyük artış

| Yöntem | Ölçü | Koşul | Kare | x, y | V3 | Aday | Fark |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| reed | Piksel | `32x20/48/fine/1/exact` | 14 | 6, 8 | 34,0000 | 50,0000 | 16,0000 |
| reed | Renk | `32x20/48/fine/0/exact` | 23 | 12, 11 | 56,0000 | 64,0000 | 8,0000 |
| reed | Kare | `48x30/48/wide/0/exact` | 36 | — | 4,4199 | 4,6353 | 0,2155 |
| reed | Zaman | `48x30/32/fine/0/broken` | 14 | — | 0,0000 | 0,9482 | 0,9482 |
| reed | Alan | `48x30/32/fine/1/broken` | 23 | 19, 12 | 0,5567 | 4,8323 | 4,2757 |
| reed | Kesme | `48x30/32/fine/1/exact` | 16 | 27, 11 | 11,5769 | 13,6447 | 2,0679 |
| reed | Açılma | `48x30/48/fine/1/broken` | 31 | 21, 12 | 4,0000 | 28,0000 | 24,0000 |
| reed | Kısmi | `48x30/48/fine/1/broken` | 28 | 22, 12 | 1,1468 | 4,0368 | 2,8899 |
| reed | İnce | `48x30/48/wide/1/exact` | 13 | 17, 10 | 1,4724 | 3,9830 | 2,5106 |
| reed | Delik | `48x30/48/fine/0/broken` | 32 | 37, 20 | 0,9592 | 4,7298 | 3,7707 |
| reed | Son | `48x30/48/wide/0/exact` | 36 | — | 4,4199 | 4,6353 | 0,2155 |
| willow | Piksel | `32x20/48/fine/1/exact` | 14 | 6, 8 | 34,0000 | 50,0000 | 16,0000 |
| willow | Renk | `48x30/48/fine/0/exact` | 33 | 27, 16 | 1,0000 | 11,0000 | 10,0000 |
| willow | Kare | `48x30/48/wide/0/exact` | 36 | — | 4,4199 | 4,6353 | 0,2155 |
| willow | Zaman | `48x30/32/fine/0/broken` | 14 | — | 0,0000 | 0,9482 | 0,9482 |
| willow | Alan | `48x30/32/fine/1/broken` | 23 | 19, 12 | 0,5567 | 4,7889 | 4,2323 |
| willow | Kesme | `48x30/32/fine/1/exact` | 16 | 33, 19 | 1,7139 | 2,2402 | 0,5263 |
| willow | Açılma | `48x30/48/fine/1/broken` | 31 | 21, 12 | 4,0000 | 28,0000 | 24,0000 |
| willow | Kısmi | `48x30/48/fine/0/broken` | 29 | 19, 20 | 0,8821 | 3,7055 | 2,8234 |
| willow | İnce | `48x30/48/wide/1/broken` | 13 | 17, 12 | 1,9027 | 4,3823 | 2,4796 |
| willow | Delik | `48x30/48/fine/0/broken` | 32 | 37, 20 | 0,9592 | 4,5898 | 3,6306 |
| willow | Son | `48x30/48/wide/0/exact` | 36 | — | 4,4199 | 4,6353 | 0,2155 |
| larch | Piksel | `32x20/48/fine/0/exact` | 14 | 6, 8 | 35,0000 | 49,0000 | 14,0000 |
| larch | Renk | `32x20/48/fine/0/exact` | 23 | 12, 11 | 56,0000 | 65,0000 | 9,0000 |
| larch | Kare | `48x30/48/wide/0/exact` | 36 | — | 4,4199 | 5,1195 | 0,6996 |
| larch | Zaman | `32x20/32/fine/0/exact` | 14 | — | 0,0000 | 0,9816 | 0,9816 |
| larch | Alan | `48x30/48/wide/0/exact` | 30 | 7, 17 | 0,5001 | 5,3245 | 4,8244 |
| larch | Kesme | `48x30/32/fine/1/exact` | 16 | 27, 11 | 11,5769 | 13,0585 | 1,4816 |
| larch | Açılma | `48x30/32/fine/0/broken` | 4 | 31, 23 | 18,0000 | 41,0000 | 23,0000 |
| larch | Kısmi | `48x30/32/wide/1/exact` | 7 | 20, 11 | 1,1839 | 4,0500 | 2,8661 |
| larch | İnce | `48x30/48/wide/1/broken` | 15 | 9, 7 | 1,2598 | 4,0838 | 2,8239 |
| larch | Delik | `48x30/48/wide/0/broken` | 4 | 36, 16 | 0,5122 | 4,1263 | 3,6141 |
| larch | Son | `48x30/48/wide/0/exact` | 36 | — | 4,4199 | 5,1195 | 0,6996 |
| alder | Piksel | `32x20/48/fine/0/exact` | 14 | 6, 8 | 35,0000 | 49,0000 | 14,0000 |
| alder | Renk | `48x30/48/fine/0/exact` | 33 | 27, 16 | 1,0000 | 12,0000 | 11,0000 |
| alder | Kare | `48x30/48/wide/0/exact` | 36 | — | 4,4199 | 5,1195 | 0,6996 |
| alder | Zaman | `32x20/32/fine/0/exact` | 14 | — | 0,0000 | 0,9816 | 0,9816 |
| alder | Alan | `48x30/48/wide/0/exact` | 30 | 7, 17 | 0,5001 | 5,3164 | 4,8163 |
| alder | Kesme | `48x30/32/wide/1/exact` | 16 | 32, 8 | 1,2348 | 1,8539 | 0,6190 |
| alder | Açılma | `48x30/32/fine/0/broken` | 4 | 31, 23 | 18,0000 | 41,0000 | 23,0000 |
| alder | Kısmi | `48x30/32/wide/1/exact` | 7 | 20, 11 | 1,1839 | 4,0386 | 2,8547 |
| alder | İnce | `48x30/48/wide/1/exact` | 13 | 17, 10 | 1,4724 | 4,2479 | 2,7755 |
| alder | Delik | `48x30/48/wide/0/broken` | 4 | 36, 16 | 0,5122 | 4,0794 | 3,5672 |
| alder | Son | `48x30/48/wide/0/exact` | 36 | — | 4,4199 | 5,1195 | 0,6996 |

Willow’un en büyük bölge gerilemesi 48 × 30, 32 kare/s, ince ağ, faz 1 ve bozuk vektörlerle 23. karenin (19, 12) merkezinde görüldü. V3’te 0,5567 olan hata 4,7889’a çıktı. Dört yeni adayın da en büyük kare gerilemesi 48 × 30, 48 kare/s, geniş ağ, faz 0 ve doğru vektörlerde 36. karedeydi. Bu kare ikinci duruşun hemen ardındadır.

## Tekrar

On test geçti. Dört yeni adayın en yüksek 5 × 5 gerilemelerini içeren iki koşul yeniden çalıştırıldı. Her iki görüntü dizisi için kayıtlar ve ilgili tepe adresleri birebir eşleşti. Tam kayıt 32 koşulun ilk koşusundan gelir. Tek CPU çekirdeğini başka deneylerin de kullandığı ortamda bu koşu 13 dakika 8 saniye sürdü. Bu süreye bütün yöntemler, maskeler ve ölçümler dahildir.

[Doğrulayıcı](test_ridge.py) kesme sınırındaki yapay sıçramanın zamana katılmadığını, girdi ve çıktı özetlerini, maske sayılarını, tepe adreslerini, ortalamaları ve bu rapordaki tabloları denetler. Aşağıdaki komutlar `odak` dizininde çalışır. Yeni kayıt için son komuttaki `--check` kaldırılır.

~~~sh
source /workspace/scratch/env.sh
taskset -c 1 python3 -B test_ridge.py
taskset -c 1 python3 -B test_ridge.py --case 48x30/32/fine/1/broken 48x30/48/wide/0/exact
taskset -c 1 python3 -B ridge.py --check
~~~

Bu sentetik deneyde hareket ve güven önceden tanımlıdır. Gerçek oyundaki güven kestirimi, ağ, stil işlemleri, fiziksel GPU süreleri veya hareketli NVIDIA görüntüleri ölçülmedi.
