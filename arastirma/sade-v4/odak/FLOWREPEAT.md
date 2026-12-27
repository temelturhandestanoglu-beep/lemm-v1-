# Flow · Kısmi açılma ve eşzamanlı katkıların tekrarı

**Dört Flow adayı da 120 akışın tamamında genel RGB ve değişim ölçülerinde V3’ü aşmadı. Yine de hiçbiri geçmedi.** İlk iki ölçü ortalama mutlak hata. Tam duruşta 54–66 akışta hata arttı. Dört yöntem de V3’te görülmeyen renk adımları üretti. Önceki ham merkez bilgisi Drift’te yeni renk adımlarını 956’dan 553’e düşürdü. Bu kez genel RGB hatası beş akışta V3’ü aştı.

Drift, Axial ve Margin için duruş gerilemelerinin tamamı `fine` vekilinde hareketli malzeme bulunan 54 koşulda ortaya çıktı. Traverse için 52 koşul aynı kümede, 14 koşul ise farklı merkezli örtü ve `wide` vekilindeydi.

[Önceki 120 akış](UNSEEN.md) ve [eşzamanlı tanı](SYNCED.md) bu seriden önce incelenmişti. Bu nedenle sonuçlar bir tekrar deneyi. Modeller `8b1b199` sürümünde sabitlendi. [Yeni kayıt](evidence/flowrepeat.json) V3 ile dört yeni yöntemi, ayrıca eski merkezin verildiği dört ek gözlemi saklıyor. Eski yöntemler için yeniden doğrulanmış [görüntü](evidence/unseen.json) ve [tanı](evidence/synced.json) kayıtlarını kullandık.

## Güncel hedef ve renk

| Yöntem | RGB | Değişim | R−G | B−G | Y | Renk kaybı |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,1292 | 0,8519 | 2,0879 | 0,9078 | 1,9058 | 0,8471 |
| shield | 2,0225 | 0,6669 | 3,4720 | 1,1168 | 1,3956 | 1,7967 |
| track | 1,4547 | 0,8197 | 2,3658 | 0,8653 | 1,1676 | 1,1037 |
| settle | 0,9701 | 0,4315 | 1,3638 | 0,6594 | 0,8008 | 0,5951 |
| combined | 1,7071 | 0,8333 | 1,9837 | 0,8570 | 1,4464 | 0,7962 |
| relief | 2,4653 | 0,5116 | 2,3581 | 0,9389 | 2,1261 | 1,1100 |
| timbre | 2,4369 | 0,5775 | 2,6803 | 1,0741 | 2,0103 | 1,2325 |
| ochre | 2,3161 | 0,5634 | 2,6658 | 1,0990 | 1,9161 | 1,2013 |
| vellum | 2,6977 | 0,5671 | 2,6874 | 1,0366 | 2,3052 | 1,2490 |
| agate | 2,2295 | 0,5640 | 2,6158 | 1,0161 | 1,7826 | 1,1642 |
| drift | 1,5349 | 0,6142 | 1,7669 | 0,9056 | 1,2313 | 0,5168 |
| traverse | 1,6386 | 0,6159 | 1,6287 | 0,8972 | 1,3750 | 0,5489 |
| axial | 1,6581 | 0,6103 | 1,6864 | 0,9089 | 1,3932 | 0,5893 |
| margin | 1,5372 | 0,6305 | 1,7496 | 0,9355 | 1,2240 | 0,4951 |
| Merkez · drift | 1,5582 | 0,6520 | 1,7986 | 0,9210 | 1,2584 | 0,5268 |
| Merkez · traverse | 1,6623 | 0,6536 | 1,6592 | 0,9117 | 1,4024 | 0,5588 |
| Merkez · axial | 1,6809 | 0,6478 | 1,7181 | 0,9249 | 1,4199 | 0,5994 |
| Merkez · margin | 1,5600 | 0,6677 | 1,7812 | 0,9507 | 1,2503 | 0,5052 |

Bu bölümde ve aşağıdaki hareket, merkez, açılma ve konum tablolarında birim FP16 → RGB8 dönüşümü sonrası 8 bit kodudur. RGB, güncel kareye aynı vekilin art arda üç kez uygulanmasıyla alınan hedefe göre kanal başına ortalama mutlak hata. Değişim, aynı pikselde ardışık işaretli hatalar arasındaki ortalama mutlak fark. R−G, B−G ve parlaklık hataları ile hedefe göre yalnız eksilen renk genliği ayrıca ölçüldü. 725.040 nokta eşit ağırlıklı.

Etiketsiz satırlarda `batch(t)` eski on girdiyi aldı. **Merkez** satırlarında verilen vektörle önceki ham RGB taşındı. Güncel merkezden en büyük mutlak kanal farkı `pic` çağrısına verildi. Önceki örnek alınamadığında `change=-1` ve `usable=False`. Bu ek bilgi ve işlem maliyeti gerçek üründe doğrulanmadı.

## Akış başına gerilemeler ve yeni olaylar

| Yöntem | RGB | Değişim | Duruş | Merkez | Açılma | Yeni alan | Yeni adım | Yeni renk |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| shield | 60 | 4 | 60 | 60 | 6 | 1671 | 179 | 272 |
| track | 6 | 23 | 6 | 60 | 78 | 3898 | 1 | 252 |
| settle | 0 | 0 | 0 | 0 | 2 | 3485 | 183 | 604 |
| combined | 60 | 38 | 6 | 17 | 119 | 3374 | 4 | 222 |
| relief | 120 | 0 | 66 | 120 | 26 | 4797 | 283 | 559 |
| timbre | 112 | 0 | 117 | 118 | 4 | 2298 | 462 | 600 |
| ochre | 96 | 0 | 117 | 114 | 3 | 2609 | 410 | 603 |
| vellum | 120 | 0 | 114 | 120 | 26 | 4797 | 283 | 559 |
| agate | 66 | 0 | 66 | 115 | 6 | 2270 | 361 | 563 |
| drift | 0 | 0 | 54 | 17 | 2 | 3622 | 433 | 956 |
| traverse | 0 | 0 | 66 | 17 | 12 | 4989 | 548 | 1014 |
| axial | 0 | 0 | 54 | 12 | 11 | 4247 | 504 | 1005 |
| margin | 0 | 0 | 54 | 17 | 2 | 3831 | 426 | 893 |
| Merkez · drift | 5 | 0 | 54 | 42 | 2 | 2864 | 70 | 553 |
| Merkez · traverse | 0 | 0 | 68 | 18 | 13 | 5291 | 199 | 663 |
| Merkez · axial | 0 | 0 | 54 | 14 | 11 | 3768 | 163 | 604 |
| Merkez · margin | 2 | 1 | 54 | 43 | 2 | 3060 | 68 | 515 |

İlk beş sütun 120 akışta V3’ün aşıldığı koşul sayısı. İlk dört ölçüm güncel hedefe, açılma ise ilk tam açık karede boş duvara göre hesaplandı. Son üç sütunda aynı fazdaki boş duvarla farkı izledik. 590.304 açık noktada V3 en fazla iki kod fark verirken iki kodu aşan noktaları yeni alan saydık. İki karede de açık 570.468 geçişte V3’ün RGB farkı 518.346 kez, iki renk farkı 520.005 kez sabit kaldı. Bu alt kümelerde bir kodu aşan yeni değişimler son iki sütunda.

## Tam güncel katkı ve geçmiş etkisi

Olağan çıktının hedefe göre hatası **E**. İki katkının da bugünkü x girişinden hesaplandığı ve kendi faz geçmişinin taze katkıya eşitlendiği karşı deneyin hatası **S**. İki çıktı farkı **H = E − S**. Bütün yöntemlerde aynı hedef kullanıldı. Önceki ham merkezin verildiği ek gözlemler bu tanıya girmedi.

**E² = S² + H² + 2SH**. Her sütun kod² cinsinden ortalama. Çapraz terimin pozitif ve negatif bölümleri aynı örnek sayısına bölünüyor. **Net = E² − S²** geçmişle çalışmanın toplam etkisi. Son üç sütun ilgili kare hata V3’ü aşınca sayılan akışlar. H² farkın büyüklüğünü gösterir, yönü için net etkiye bakılır.

### Ham görüntü

| Yöntem | E² | S² | H² | 2SH (+) | 2SH (−) | 2SH | Net | E² / 120 | S² / 120 | H² / 120 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 10,0186 | 6,0821 | 2,4205 | 1,7977 | -0,2817 | 1,5160 | 3,9365 | 0 | 0 | 0 |
| shield | 8,3188 | 5,6508 | 1,5296 | 1,3619 | -0,2235 | 1,1384 | 2,6680 | 16 | 60 | 1 |
| track | 6,3627 | 2,2872 | 2,9714 | 1,3154 | -0,2112 | 1,1042 | 4,0755 | 6 | 6 | 109 |
| settle | 2,4153 | 1,5744 | 0,4621 | 0,4926 | -0,1138 | 0,3788 | 0,8409 | 0 | 0 | 0 |
| combined | 7,4078 | 3,3094 | 2,9805 | 1,4073 | -0,2893 | 1,1180 | 4,0984 | 6 | 6 | 118 |
| relief | 8,7361 | 8,0256 | 0,6858 | 0,5065 | -0,4818 | 0,0246 | 0,7104 | 34 | 120 | 0 |
| timbre | 10,8797 | 10,4687 | 0,4221 | 0,5297 | -0,5409 | -0,0111 | 0,4109 | 76 | 120 | 0 |
| ochre | 9,8751 | 9,3729 | 0,4336 | 0,5471 | -0,4786 | 0,0685 | 0,5022 | 58 | 120 | 0 |
| vellum | 11,6190 | 11,1305 | 0,5493 | 0,5522 | -0,6129 | -0,0608 | 0,4885 | 87 | 120 | 0 |
| agate | 9,1760 | 8,6693 | 0,6850 | 0,4669 | -0,6453 | -0,1783 | 0,5067 | 51 | 66 | 0 |
| drift | 8,1133 | 7,5032 | 0,4106 | 0,5649 | -0,3654 | 0,1995 | 0,6101 | 28 | 54 | 6 |
| traverse | 8,3397 | 7,7032 | 0,4392 | 0,5789 | -0,3817 | 0,1972 | 0,6365 | 20 | 66 | 12 |
| axial | 8,3318 | 7,7224 | 0,4256 | 0,5767 | -0,3929 | 0,1838 | 0,6094 | 26 | 54 | 12 |
| margin | 8,3664 | 7,6933 | 0,4599 | 0,6096 | -0,3964 | 0,2131 | 0,6730 | 28 | 54 | 6 |

### FP16 → RGB8 görüntü

| Yöntem | E² | S² | H² | 2SH (+) | 2SH (−) | 2SH | Net | E² / 120 | S² / 120 | H² / 120 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 10,2024 | 6,2684 | 2,4405 | 1,7888 | -0,2953 | 1,4935 | 3,9339 | 0 | 0 | 0 |
| shield | 8,5166 | 5,8432 | 1,5581 | 1,3547 | -0,2394 | 1,1153 | 2,6734 | 16 | 60 | 1 |
| track | 6,5462 | 2,4696 | 2,9919 | 1,3070 | -0,2224 | 1,0847 | 4,0766 | 6 | 6 | 110 |
| settle | 2,5794 | 1,7420 | 0,4854 | 0,4785 | -0,1266 | 0,3519 | 0,8373 | 0 | 0 | 0 |
| combined | 7,5165 | 3,4114 | 2,9958 | 1,4022 | -0,2930 | 1,1092 | 4,1051 | 6 | 6 | 117 |
| relief | 8,9053 | 8,1936 | 0,7140 | 0,4957 | -0,4981 | -0,0023 | 0,7117 | 34 | 120 | 0 |
| timbre | 11,0528 | 10,6354 | 0,4492 | 0,5181 | -0,5500 | -0,0319 | 0,4173 | 76 | 120 | 0 |
| ochre | 10,0051 | 9,4972 | 0,4602 | 0,5318 | -0,4841 | 0,0477 | 0,5079 | 58 | 120 | 0 |
| vellum | 11,7217 | 11,2199 | 0,5750 | 0,5481 | -0,6213 | -0,0732 | 0,5018 | 89 | 120 | 0 |
| agate | 9,3738 | 8,8764 | 0,7116 | 0,4497 | -0,6639 | -0,2142 | 0,4974 | 51 | 66 | 0 |
| drift | 8,2817 | 7,6813 | 0,4361 | 0,5384 | -0,3740 | 0,1643 | 0,6004 | 28 | 54 | 6 |
| traverse | 8,5203 | 7,9045 | 0,4668 | 0,5599 | -0,4109 | 0,1490 | 0,6158 | 20 | 66 | 12 |
| axial | 8,5148 | 7,9126 | 0,4502 | 0,5572 | -0,4052 | 0,1520 | 0,6022 | 25 | 54 | 12 |
| margin | 8,5037 | 7,8328 | 0,4851 | 0,5943 | -0,4086 | 0,1858 | 0,6708 | 27 | 54 | 5 |

### Ham işaretli hata değişimi

Bu tabloda E, S ve H aynı ekran koordinatındaki ardışık hata farklarını gösteriyor.

| Yöntem | E² | S² | H² | 2SH (+) | 2SH (−) | 2SH | Net | E² / 120 | S² / 120 | H² / 120 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 10,3681 | 1,5881 | 5,4303 | 3,6115 | -0,2618 | 3,3496 | 8,7799 | 0 | 0 | 0 |
| shield | 6,6673 | 1,3651 | 3,2844 | 2,2728 | -0,2549 | 2,0178 | 5,3023 | 6 | 60 | 1 |
| track | 9,7372 | 0,6529 | 6,6650 | 2,5960 | -0,1767 | 2,4193 | 9,0843 | 39 | 6 | 110 |
| settle | 2,4083 | 0,6345 | 1,0410 | 0,8645 | -0,1317 | 0,7328 | 1,7738 | 0 | 0 | 0 |
| combined | 10,0847 | 0,8364 | 6,6953 | 2,8054 | -0,2525 | 2,5530 | 9,2482 | 39 | 4 | 118 |
| relief | 3,5055 | 1,3139 | 1,4931 | 1,0344 | -0,3358 | 0,6986 | 2,1917 | 0 | 12 | 0 |
| timbre | 4,5487 | 2,9765 | 0,9011 | 1,1551 | -0,4839 | 0,6711 | 1,5722 | 0 | 114 | 0 |
| ochre | 4,2790 | 2,5846 | 0,9310 | 1,1857 | -0,4223 | 0,7633 | 1,6944 | 0 | 114 | 0 |
| vellum | 4,5392 | 2,7323 | 1,1803 | 1,1357 | -0,5090 | 0,6267 | 1,8069 | 0 | 72 | 0 |
| agate | 4,3770 | 2,3850 | 1,4296 | 1,1281 | -0,5657 | 0,5624 | 1,9920 | 0 | 66 | 0 |
| drift | 4,9060 | 3,2481 | 0,9049 | 1,2544 | -0,5013 | 0,7530 | 1,6580 | 0 | 108 | 5 |
| traverse | 4,8640 | 3,0466 | 0,9926 | 1,2992 | -0,4744 | 0,8248 | 1,8174 | 0 | 108 | 11 |
| axial | 4,8368 | 3,1046 | 0,9517 | 1,2781 | -0,4976 | 0,7805 | 1,7322 | 2 | 108 | 12 |
| margin | 5,1852 | 3,3706 | 1,0038 | 1,3590 | -0,5482 | 0,8108 | 1,8146 | 0 | 108 | 4 |

### Durağan duvar ve olaylar

| Yöntem | Son kare S² | Hareket | Duruş | Kısmi duruş | Açılma | +1 | +2 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 3,3056 | 6,0403 | 0,8459 | 2,9165 | 27,5917 | 1,8052 | 0,2247 |
| shield | 3,7478 | 4,0108 | 0,8224 | 2,8493 | 3,4432 | 1,0946 | 0,1166 |
| track | 1,4476 | 6,2493 | 0,8885 | 3,0288 | 27,0456 | 2,0874 | 0,1878 |
| settle | 0,4727 | 1,2725 | 0,2339 | 1,0397 | 3,9332 | 0,9994 | 0,0921 |
| combined | 1,9237 | 6,3041 | 0,8346 | 2,6909 | 32,4565 | 1,9562 | 0,1973 |
| relief | 7,0101 | 1,0800 | 0,1829 | 0,7507 | 0,8886 | 0,9922 | 0,2509 |
| timbre | 4,4609 | 0,6435 | 0,0496 | 0,4226 | 2,8185 | 1,1019 | 0,1267 |
| ochre | 4,1079 | 0,7795 | 0,0811 | 0,5254 | 3,1844 | 1,1415 | 0,1216 |
| vellum | 7,0101 | 0,7545 | 0,0903 | 0,3770 | 0,8886 | 0,9922 | 0,2509 |
| agate | 4,0204 | 0,7879 | 0,0775 | 0,3503 | 3,5154 | 1,3130 | 0,1669 |
| drift | 0,5597 | 0,9522 | 0,0830 | 0,5204 | 6,2042 | 1,9978 | 0,1094 |
| traverse | 1,0176 | 0,9891 | 0,0992 | 0,5630 | 6,0145 | 2,4021 | 0,2148 |
| axial | 0,9683 | 0,9488 | 0,0901 | 0,5247 | 5,8599 | 2,2381 | 0,2199 |
| margin | 0,5310 | 1,0513 | 0,0890 | 0,5373 | 6,7828 | 1,9194 | 0,0999 |

İlk sütunda son boş duvar karesinin ham S² değeri var. Kalan sütunlar hareket, tam duruş, kısmen örtülü noktaların duruşu ve açıldıktan sonraki ilk üç kare için ham net etki.

### Duruşta tam güncel katkıların hatası

| Yöntem | Yarık | Aynı merkez | Farklı merkez | Gölge |
| --- | ---: | ---: | ---: | ---: |
| V3 | 9,5963 | 9,7042 | 10,1261 | 2,4544 |
| drift | 15,4736 | 15,6684 | 17,5258 | 0,3992 |
| traverse | 15,4239 | 15,6167 | 17,3235 | 0,6993 |
| axial | 15,5165 | 15,7003 | 17,4770 | 0,6699 |
| margin | 15,9561 | 16,1480 | 17,9567 | 0,3802 |

İki katkı güncelken duruşun ham S² değeri gölgede her yöntemde düşüyor. Örtülü üç sahnenin her birinde artıyor. Tüm akış için V3’e göre en büyük S² artışı dört adayda da `different/88/fine/0/true` koşulunda görüldü. V3 5,4344 kod², Drift 11,5281, Traverse 10,4878, Axial 11,1539 ve Margin 11,2455 kod² verdi.

## Hareket ve merkez

| Yöntem | Hareket | Durma anı | Duruş | Kısmi duruş | Yeniden hareket |
| --- | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,2290 | 2,6181 | 2,3255 | 3,3097 | 3,2146 |
| shield | 2,0860 | 2,4851 | 2,1837 | 3,2235 | 2,6531 |
| track | 1,5957 | 1,7612 | 1,4131 | 2,4392 | 2,5426 |
| settle | 1,0097 | 1,3011 | 1,1619 | 2,0219 | 1,4476 |
| combined | 1,8381 | 2,0425 | 1,7141 | 2,5317 | 2,8209 |
| relief | 2,4821 | 2,6065 | 2,5197 | 3,1811 | 2,5378 |
| timbre | 2,4101 | 3,0305 | 3,0181 | 4,2561 | 2,9066 |
| ochre | 2,2974 | 2,8781 | 2,8421 | 4,1067 | 2,7820 |
| vellum | 2,6907 | 3,0622 | 3,0140 | 4,0141 | 2,9172 |
| agate | 2,2158 | 2,7123 | 2,6677 | 3,8610 | 2,6266 |
| drift | 1,5168 | 2,3873 | 2,3423 | 4,3234 | 2,3641 |
| traverse | 1,6241 | 2,4666 | 2,4097 | 4,3525 | 2,4226 |
| axial | 1,6404 | 2,4848 | 2,4340 | 4,2927 | 2,4309 |
| margin | 1,5206 | 2,4004 | 2,3542 | 4,4323 | 2,3980 |
| Merkez · drift | 1,5508 | 2,4394 | 2,3529 | 4,3440 | 2,4282 |
| Merkez · traverse | 1,6586 | 2,5205 | 2,4204 | 4,3761 | 2,4947 |
| Merkez · axial | 1,6735 | 2,5364 | 2,4442 | 4,3164 | 2,4955 |
| Merkez · margin | 1,5537 | 2,4531 | 2,3648 | 4,4564 | 2,4610 |

Hareket ve bekleme sırasında tüm ölçüm alanının RGB hatası. Kısmi duruşta yalnız kısmen örtülü merkezler kullanıldı. Durma anı ilk hareketsiz kare, yeniden hareket ilk devam karesi.

| Yöntem | Yarık | Aynı merkez | Farklı merkez | Gölge |
| --- | ---: | ---: | ---: | ---: |
| V3 | 1,8649 | 2,0063 | 3,3447 | 1,1553 |
| shield | 2,0152 | 1,8371 | 3,0732 | 1,5000 |
| track | 1,3611 | 1,3359 | 3,8346 | 0,8258 |
| settle | 0,8611 | 0,8295 | 2,6944 | 0,3295 |
| combined | 1,5025 | 1,3472 | 3,1843 | 0,9659 |
| relief | 2,5391 | 2,6679 | 4,6098 | 2,1439 |
| timbre | 2,4912 | 2,1957 | 4,4394 | 1,4773 |
| ochre | 2,1995 | 2,1944 | 4,2740 | 1,3333 |
| vellum | 2,5391 | 2,6679 | 4,6490 | 2,1439 |
| agate | 2,2008 | 2,1970 | 4,8258 | 1,3220 |
| drift | 1,1919 | 1,3371 | 4,8030 | 0,0114 |
| traverse | 1,3826 | 1,5152 | 5,0821 | 0,3258 |
| axial | 1,3813 | 1,3712 | 4,7955 | 0,3220 |
| margin | 1,1932 | 1,3359 | 5,0972 | 0,0114 |
| Merkez · drift | 1,1970 | 1,3472 | 4,8396 | 0,0114 |
| Merkez · traverse | 1,3952 | 1,5354 | 5,1351 | 0,3258 |
| Merkez · axial | 1,3737 | 1,3725 | 4,8333 | 0,3220 |
| Merkez · margin | 1,1970 | 1,3447 | 5,1414 | 0,0114 |

Tam duruşta yalnız (14, 8) merkezinin ortalama hedef hatası. Yarık merkez satırı açık bırakıyor. Aynı merkezde örtü duvarla aynı renk, farklı merkezde ayrı renk taşıyor. Gölge yüzeyi hareket ettirmiyor. Yarık dışındaki deneylerde duruşta merkez %25 örtülü.

## Açılma

| Yöntem | Açılma | +1 | +2 | +3 | +4 | +5 | +6 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 3,1856 | 0,8333 | 0,2305 | 0,1460 | 0,1438 | 0,1213 | 0,1000 |
| shield | 2,0098 | 0,5384 | 0,2012 | 0,1612 | 0,1589 | 0,1218 | 0,1074 |
| track | 3,2650 | 0,8666 | 0,2370 | 0,1642 | 0,1615 | 0,1334 | 0,1108 |
| settle | 2,0416 | 0,5747 | 0,2382 | 0,1665 | 0,1611 | 0,1234 | 0,1103 |
| combined | 3,5369 | 0,8958 | 0,2421 | 0,1632 | 0,1619 | 0,1355 | 0,1132 |
| relief | 2,6246 | 0,7333 | 0,2214 | 0,1567 | 0,1548 | 0,1187 | 0,1060 |
| timbre | 2,4977 | 0,6929 | 0,1961 | 0,1407 | 0,1387 | 0,1085 | 0,0959 |
| ochre | 2,4547 | 0,6902 | 0,2004 | 0,1453 | 0,1429 | 0,1117 | 0,0981 |
| vellum | 2,6246 | 0,7333 | 0,2214 | 0,1567 | 0,1548 | 0,1187 | 0,1060 |
| agate | 2,4544 | 0,7161 | 0,2021 | 0,1398 | 0,1377 | 0,1081 | 0,0955 |
| drift | 2,1125 | 0,9107 | 0,2690 | 0,1503 | 0,1457 | 0,1154 | 0,1023 |
| traverse | 2,1901 | 0,9561 | 0,2873 | 0,1572 | 0,1515 | 0,1183 | 0,1076 |
| axial | 2,1768 | 0,9203 | 0,2672 | 0,1528 | 0,1483 | 0,1174 | 0,1050 |
| margin | 2,1409 | 0,8936 | 0,2693 | 0,1531 | 0,1483 | 0,1180 | 0,1042 |
| Merkez · drift | 2,1147 | 0,9631 | 0,2785 | 0,1503 | 0,1457 | 0,1232 | 0,1038 |
| Merkez · traverse | 2,1995 | 1,0338 | 0,2984 | 0,1572 | 0,1515 | 0,1289 | 0,1093 |
| Merkez · axial | 2,1854 | 0,9919 | 0,2754 | 0,1527 | 0,1483 | 0,1261 | 0,1061 |
| Merkez · margin | 2,1431 | 0,9491 | 0,2769 | 0,1531 | 0,1483 | 0,1260 | 0,1057 |

İlk tam açık kareden sonra aynı pikselde altı kare daha ölçüldü. Her sütunda 19.836 noktanın boş duvar kaydından ortalama mutlak farkı var.

## En büyük yerel artış

| Yöntem | Pencere | Koşul | Kare | x, y | V3 | Hata | Artış |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| drift | 1 × 1 | `different/32/fine/0/missing` | 8 | 5, 7 | 4,0000 | 12,0000 | 8,0000 |
| drift | 5 × 5 | `different/56/fine/0/missing` | 12 | 8, 11 | 0,9699 | 6,2770 | 5,3071 |
| traverse | 1 × 1 | `slit/88/fine/1/missing` | 19 | 9, 12 | 3,0000 | 10,0000 | 7,0000 |
| traverse | 5 × 5 | `different/88/fine/0/missing` | 38 | 20, 11 | 0,9269 | 5,8293 | 4,9024 |
| axial | 1 × 1 | `different/32/fine/1/missing` | 9 | 8, 7 | 3,0000 | 11,0000 | 8,0000 |
| axial | 5 × 5 | `matched/56/fine/1/missing` | 11 | 6, 11 | 0,5680 | 5,7393 | 5,1713 |
| margin | 1 × 1 | `slit/56/fine/1/true` | 15 | 11, 9 | 3,0000 | 11,0000 | 8,0000 |
| margin | 5 × 5 | `matched/56/fine/1/missing` | 11 | 6, 11 | 0,5680 | 5,7316 | 5,1635 |
| Merkez · drift | 1 × 1 | `different/32/fine/0/missing` | 8 | 5, 7 | 4,0000 | 12,0000 | 8,0000 |
| Merkez · drift | 5 × 5 | `different/56/fine/0/missing` | 12 | 8, 11 | 0,9699 | 6,5891 | 5,6192 |
| Merkez · traverse | 1 × 1 | `slit/88/fine/1/missing` | 19 | 9, 12 | 3,0000 | 10,0000 | 7,0000 |
| Merkez · traverse | 5 × 5 | `matched/56/fine/1/missing` | 11 | 6, 11 | 0,5680 | 5,8110 | 5,2429 |
| Merkez · axial | 1 × 1 | `different/32/fine/1/missing` | 9 | 8, 7 | 3,0000 | 11,0000 | 8,0000 |
| Merkez · axial | 5 × 5 | `matched/56/fine/1/missing` | 11 | 6, 11 | 0,5680 | 6,1004 | 5,5324 |
| Merkez · margin | 1 × 1 | `slit/56/fine/1/true` | 15 | 11, 9 | 3,0000 | 11,0000 | 8,0000 |
| Merkez · margin | 5 × 5 | `matched/56/fine/1/missing` | 11 | 6, 11 | 0,5680 | 6,0814 | 5,5134 |

Aynı konum ve karede yöntem hatasından V3 hatasını çıkardık. Tek piksel için en büyük mutlak kanal farkını, pencere için üç işaretli kanal ortalamasının RMS değerini kullandık. Koşul sırası sahne, kare/sn, vekil, faz ve vektör. Kare ve pencere merkezi x, y sıfırdan başlıyor.

## Tekrar ve denetim

[Betik](flowrepeat.py) 32, 56 ve 88 kare/sn hızlarını, iki vekil ağı, iki fazı, ilk üç sahnede baskın yüzeyin gerçek vektörünü, bir önceki kare vektörünü ve kenarda sıfırlanmış vektörü, gölgede sıfır vektörü tekrar kullandı. 4.720 kare yeniden oynatıldı. Her karede V3 çıktısı diğer yöntemlerden sonra hesaplandı. Girdi ve geçmiş ortak, salt okunur ve ekran çıktılarından bağımsız.

Eski kayıttaki 15 çıktının girdi, kontrol ile hedef ve ham çıktı özetleri, koşul düzeyindeki puanlar ve 20 görüntü grubu birebir eşleşti. Eşzamanlı tanıda on yöntemin her koşulu ve 88 grup da birebir eşleşti. İki işçinin ara toplamları eski koşunun sırasıyla toplandı. Flow ayrımında en büyük sayısal eşitlik farkı yaklaşık 1,3643 × 10⁻¹² kod². İki katkının aynı anda hazır olması yalnız CPU tanısı için varsayıldı. Bu tekrar ürün maliyeti veya gerçek GPU görüntüsü hakkında kanıt sunmuyor.

`odak` dizininde aşağıdaki komutla kayıt yeniden üretilebilir. İki işçi birer CPU iş parçacığıyla 134 saniyede tamamladı.

```sh
python3 -B flowrepeat.py --jobs 2
```

Kayıt SHA-256 özeti `7d7932a72962ccb16ea94e0eb9ba25d82c039ec4149c3a7978a55dc86b2f12a6`.
