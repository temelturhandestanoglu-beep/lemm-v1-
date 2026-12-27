# Glint · Hareketli siluet ve renkli ışık

**Dört aday da V3’ün gerisinde kaldı.** Parlamalı sahnede her aday ilk açılma izini ve zamansal RMS’yi ortalamada düşürdü. Ancak 32 koşulun tamamında RGB hatası, iki renk farkının hatası ve son duruşun RGB hatası arttı. En düşük zamansal RMS’yi veren Opal bile yedi koşulda bu ölçüde geriledi. Boş duvarda Opal’ın zamansal RMS’si 0,3508’den 0,3817’ye çıktı. Yerel artışlar da belirgin. Opal için 45 × 30 çözünürlükte, 64 kare/s, ince ağ, faz 1 ve baskın vektörlerle 27. karenin (22, 13) noktasında renk hatası 0’dan 22 koda çıktı.

[Önceden sabitlenen sahne](GLINT-SCENE.md) ve `0f8b89acd9f7e5b55c6773e0221afbf055e0c6b0` sürümündeki modeller kullanıldı. [Tam kayıt](evidence/glint.json) dört girişin her birini, iki kodlamayı, koşul puanlarını ve uç örnekleri içeriyor. Önceki kabul eşikleri korundu. Bu CPU deneyi gerçek oyun görüntüsü, NVIDIA karşılaştırması veya donanım maliyeti ölçmüyor.

## Gözlemin sınırı

[Veil](veil.py) akışında güven bir ve yaş sıfırdır. Kusurlu vektörler bu durumu değiştirmiyor. Bu nedenle `gap = 1 − trust` sıfır ve eksik katkı için öğrenilen kestirimler devreye girmiyor. Dört aday da ayrı ayrı çağrıldı. **Zircon ile Helium, Opal ile Horizon** dört girişte de her karenin ham çıktısında birebir eşleşti. Bu çiftler için gözlem, eksik katkı kestiriminin başarısı hakkında sonuç vermiyor. Galena ve Umber’da üç kanalın ortak düzeltmesi gözlenebiliyor.

## Olay görüntüsü

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,7454 | 2,2891 | 1,2261 | 1,2717 | 0,6009 | 1,5985 |
| shield | 2,1633 | 2,7694 | 1,1568 | 3,9183 | 1,3207 | 1,2212 |
| ellipse | 2,2450 | 2,8360 | 0,9781 | 2,0780 | 0,7880 | 1,8724 |
| helium | 2,9676 | 3,6907 | 0,9943 | 2,4177 | 0,8943 | 2,5277 |
| horizon | 2,6259 | 3,2852 | 0,9812 | 2,2961 | 0,8863 | 2,1821 |
| zircon | 2,9676 | 3,6907 | 0,9943 | 2,4177 | 0,8943 | 2,5277 |
| opal | 2,6259 | 3,2852 | 0,9812 | 2,2961 | 0,8863 | 2,1821 |
| galena | 2,9861 | 3,7178 | 1,0799 | 2,4696 | 0,9077 | 2,5353 |
| umber | 2,6448 | 3,3152 | 1,0648 | 2,3487 | 0,8997 | 2,1905 |

Üstte FP16 depolama ve RGB8 yuvarlaması, altta yuvarlanmamış 8 bit kod birimleri var. Hedef, o karedeki aynı girişe seçilen vekilin üç kez uygulanması. RGB, kanal başına ortalama mutlak hata. RMS, kare ortalamasının karekökü. Zaman, önceki işaretli hatanın baskın yüzey vektörüyle taşınıp güncel hatadan çıkarılmasıyla bulunan RMS. Rehber bozulsa da puanlama için baskın hareket kullanıldı. Renk ve parlaklık sütunları ortalama mutlak farklar. Y ağırlıkları 0,2126 / 0,7152 / 0,0722.

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,7369 | 2,2528 | 1,1641 | 1,2194 | 0,5408 | 1,5645 |
| shield | 2,1575 | 2,7361 | 1,0875 | 3,8910 | 1,3074 | 1,1851 |
| ellipse | 2,2444 | 2,8058 | 0,8933 | 2,0443 | 0,7529 | 1,8402 |
| helium | 2,9769 | 3,6686 | 0,9111 | 2,3640 | 0,8676 | 2,5145 |
| horizon | 2,6267 | 3,2609 | 0,8961 | 2,2884 | 0,8427 | 2,1573 |
| zircon | 2,9769 | 3,6686 | 0,9111 | 2,3640 | 0,8676 | 2,5145 |
| opal | 2,6267 | 3,2609 | 0,8961 | 2,2884 | 0,8427 | 2,1573 |
| galena | 2,9953 | 3,6958 | 1,0030 | 2,4163 | 0,8813 | 2,5220 |
| umber | 2,6457 | 3,2912 | 0,9878 | 2,3413 | 0,8566 | 2,1657 |

### Hareket ve duruş

| Yöntem | Hareket | Fren | İlk duruş | Geçiş | Işıklı saç | Örtüşme | Son | Duvar | Karakter |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,8351 | 2,0140 | 1,8707 | 1,6896 | 3,4947 | 2,6215 | 1,5939 | 1,6455 | 1,5084 |
| shield | 2,2877 | 2,3054 | 2,1063 | 2,0236 | 3,2664 | 2,4256 | 1,9842 | 2,2746 | 1,5036 |
| ellipse | 2,4021 | 2,3422 | 2,1862 | 2,0970 | 3,4692 | 2,5179 | 2,0049 | 2,3603 | 1,4166 |
| helium | 3,1268 | 3,0336 | 2,8198 | 2,7833 | 4,1055 | 3,1152 | 2,7415 | 3,1621 | 2,0453 |
| horizon | 2,7882 | 2,7025 | 2,5050 | 2,4484 | 3,7768 | 2,7964 | 2,3902 | 2,8038 | 1,7057 |
| zircon | 3,1268 | 3,0336 | 2,8198 | 2,7833 | 4,1055 | 3,1152 | 2,7415 | 3,1621 | 2,0453 |
| opal | 2,7882 | 2,7025 | 2,5050 | 2,4484 | 3,7768 | 2,7964 | 2,3902 | 2,8038 | 1,7057 |
| galena | 3,1558 | 3,0887 | 2,8628 | 2,7962 | 4,3008 | 3,2318 | 2,7415 | 3,1621 | 2,0453 |
| umber | 2,8179 | 2,7601 | 2,5487 | 2,4616 | 3,9869 | 2,9216 | 2,3902 | 2,8038 | 1,7057 |

Bundan sonraki tablolar FP16 → RGB8 ölçüleri. Her örnek eşit ağırlıklı. İlk duruş kamera hareketinin sıfıra indiği ilk kare. Geçiş sırasında kamera sabit, karakter hâlâ hareketli. Işıklı saç sütununda 12.800 noktada aynı pikselde hem saç hem de bir kodu aşan iletilmiş ışık var. Örtüşme, parlama ile siluetin aynı konuma geldiği 27.920 örneği içeriyor. Son bölümde kamera, ışık ve karakter değişmiyor. Duvar ile karakter sütunları son bölümün iki alt kümesi.

### V3’e göre gerilemeler

| Yöntem | RGB | Zaman | R−G | B−G | Işıklı saç | Örtüşme | Açılma | Son | Son zaman |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| shield | 16 | 16 | 32 | 32 | 8 | 9 | 18 | 16 | 14 |
| ellipse | 32 | 6 | 32 | 32 | 16 | 16 | 6 | 32 | 18 |
| helium | 32 | 6 | 32 | 32 | 16 | 18 | 4 | 32 | 12 |
| horizon | 32 | 7 | 32 | 32 | 16 | 16 | 5 | 32 | 15 |
| zircon | 32 | 6 | 32 | 32 | 16 | 18 | 4 | 32 | 12 |
| opal | 32 | 7 | 32 | 32 | 16 | 16 | 5 | 32 | 15 |
| galena | 32 | 7 | 32 | 32 | 19 | 24 | 5 | 32 | 13 |
| umber | 32 | 9 | 32 | 32 | 17 | 18 | 7 | 32 | 15 |

Her sayı 32 koşulun kaçında hata arttığını gösteriyor. Zaman ve son zaman sütunları zamansal RMS. Açılma ilk tam açık karede karaktersiz eşten fark. R−G ve B−G sütunlarında ilgili kanal farkının hedefe göre hatası var. Diğerlerinde ortalama mutlak RGB hatası kullanıldı.

## Karakter çekilince kalan iz

### Parlamalı görüntü ve yalnız ışık

| Yöntem | Açık | Açılma | Yeni alan | Yeni RGB | Yeni renk | Son RGB | Son renk |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,0883 | 1,3259 | 0 | 0 | 0 | 0 | 0 |
| shield | 0,0878 | 1,2889 | 608 | 93 | 317 | 0 | 12 |
| ellipse | 0,0734 | 1,0440 | 536 | 138 | 440 | 2 | 11 |
| helium | 0,0695 | 0,9987 | 509 | 138 | 397 | 4 | 8 |
| horizon | 0,0720 | 1,0215 | 547 | 114 | 349 | 2 | 11 |
| zircon | 0,0695 | 0,9987 | 509 | 138 | 397 | 4 | 8 |
| opal | 0,0720 | 1,0215 | 547 | 114 | 349 | 2 | 11 |
| galena | 0,0705 | 1,0416 | 418 | 89 | 271 | 0 | 6 |
| umber | 0,0729 | 1,0582 | 447 | 81 | 231 | 2 | 9 |

### Karanlık karakter ve boş duvar

| Yöntem | Açık | Açılma | Yeni alan | Yeni RGB | Yeni renk | Son RGB | Son renk |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,0682 | 0,8969 | 0 | 0 | 0 | 0 | 0 |
| shield | 0,0672 | 0,8700 | 448 | 57 | 164 | 0 | 8 |
| ellipse | 0,0528 | 0,6242 | 107 | 24 | 175 | 0 | 3 |
| helium | 0,0485 | 0,5748 | 77 | 45 | 159 | 0 | 4 |
| horizon | 0,0509 | 0,6008 | 80 | 15 | 106 | 0 | 9 |
| zircon | 0,0485 | 0,5748 | 77 | 45 | 159 | 0 | 4 |
| opal | 0,0509 | 0,6008 | 80 | 15 | 106 | 0 | 9 |
| galena | 0,0492 | 0,6024 | 99 | 46 | 170 | 0 | 4 |
| umber | 0,0515 | 0,6230 | 123 | 13 | 108 | 0 | 9 |

İlk iki sütun karaktersiz eşten ortalama mutlak farkı, tüm açık merkezlerde ve ilk açık karede gösteriyor. Eşler aynı kamera yolu, ağ, faz, ışık ve rehber kuralını izler. Karakter örtülmesi nedeniyle vektörün kendisi bir süre farklı olabilir. Yakındaki saç tellerinin gerçek etkisi de eşli farka girebilir.

Yeni alan 473.408 açık gözlemde V3’ün üç kanalının farkı en çok iki kodken yöntemin bu sınırı aştığı olaylar. İki karede de açık 446.752 geçişte V3’ün eşli RGB farkı ışıklı kayıtta 424.245, karanlık kayıtta 427.004 kez sabit kaldı. İki renk farkı için sayılar 426.226 ve 428.908. Yeni RGB ve renk sütunlarında ilgili alt kümede bir kodu aşan yeni adımlar sayılıyor. Son iki sütunda son sabit görüntünün kendisindeki yeni değişimler var. V3’ün sabit kaldığı son RGB ve renk geçişlerinin sayısı ışıklı kayıtta 184.885 ve 184.906, karanlık kayıtta 185.871 ve 185.886.

### Kesintisiz üç açık kare

| Yöntem | Işık 1 | Işık 2 | Işık 3 | Koyu 1 | Koyu 2 | Koyu 3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,0679 | 0,4630 | 0,2886 | 0,8001 | 0,3263 | 0,2030 |
| shield | 1,0247 | 0,4641 | 0,2826 | 0,7625 | 0,3160 | 0,1929 |
| ellipse | 0,7631 | 0,3897 | 0,2172 | 0,5360 | 0,2477 | 0,1502 |
| helium | 0,7237 | 0,3842 | 0,2211 | 0,4950 | 0,2414 | 0,1485 |
| horizon | 0,7408 | 0,3995 | 0,2231 | 0,5167 | 0,2534 | 0,1507 |
| zircon | 0,7237 | 0,3842 | 0,2211 | 0,4950 | 0,2414 | 0,1485 |
| opal | 0,7408 | 0,3995 | 0,2231 | 0,5167 | 0,2534 | 0,1507 |
| galena | 0,7641 | 0,3831 | 0,2216 | 0,5261 | 0,2402 | 0,1485 |
| umber | 0,7768 | 0,3993 | 0,2223 | 0,5426 | 0,2528 | 0,1507 |

12.256 açılmanın 9.528’inde aynı ekran noktası üç kare açık kaldı. İlk üç sütun parlamalı ve son üç sütun karanlık eşlerin aynı 9.528 noktadaki sonuçlarıdır. Sıra numaraları ilk, ikinci ve üçüncü kareyi ifade eder. Kamera hareketliyken bu üçlüler aynı dünya noktasını izlemiyor.

| Yöntem | Işık 1 | Işık 2 | Işık 3 | Koyu 1 | Koyu 2 | Koyu 3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,3692 | 0,6765 | 0,4317 | 0,6715 | 0,3172 | 0,2102 |
| shield | 1,3631 | 0,7061 | 0,4323 | 0,6924 | 0,3191 | 0,2047 |
| ellipse | 1,0745 | 0,6094 | 0,3270 | 0,4899 | 0,2481 | 0,1576 |
| helium | 1,0520 | 0,6119 | 0,3383 | 0,4686 | 0,2431 | 0,1517 |
| horizon | 1,0535 | 0,6299 | 0,3418 | 0,4764 | 0,2524 | 0,1545 |
| zircon | 1,0520 | 0,6119 | 0,3383 | 0,4686 | 0,2431 | 0,1517 |
| opal | 1,0535 | 0,6299 | 0,3418 | 0,4764 | 0,2524 | 0,1545 |
| galena | 1,0914 | 0,6115 | 0,3398 | 0,4822 | 0,2424 | 0,1517 |
| umber | 1,0913 | 0,6313 | 0,3398 | 0,4858 | 0,2522 | 0,1545 |

Burada ilk açık karede duvar ışığı bir kodu aşan 3.656 üçlü seçildi. Karanlık eşler de aynı koordinat ve karelerde ölçüldü. İkinci veya üçüncü karede ışık sönse bile örnek korunuyor.

## Işığın sönüşü

| Yöntem | Ön 1 | Ön 2 | Ön 3 | Boş 1 | Boş 2 | Boş 3 | İkisi yok |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,0731 | 0,0227 | 0,0082 | 0,0776 | 0,0262 | 0,0089 | 0,0639 |
| shield | 0,0765 | 0,0234 | 0,0089 | 0,0797 | 0,0270 | 0,0097 | 0,0626 |
| ellipse | 0,0718 | 0,0214 | 0,0073 | 0,0756 | 0,0226 | 0,0081 | 0,0503 |
| helium | 0,0661 | 0,0197 | 0,0074 | 0,0686 | 0,0207 | 0,0072 | 0,0457 |
| horizon | 0,0739 | 0,0180 | 0,0077 | 0,0796 | 0,0217 | 0,0082 | 0,0485 |
| zircon | 0,0661 | 0,0197 | 0,0074 | 0,0686 | 0,0207 | 0,0072 | 0,0457 |
| opal | 0,0739 | 0,0180 | 0,0077 | 0,0796 | 0,0217 | 0,0082 | 0,0485 |
| galena | 0,0660 | 0,0198 | 0,0072 | 0,0679 | 0,0207 | 0,0072 | 0,0464 |
| umber | 0,0752 | 0,0181 | 0,0076 | 0,0806 | 0,0217 | 0,0082 | 0,0490 |

Bu ek tanıda duvara gelen ışık katkısının pozitif değerden tam sıfıra indiği 10.568 noktanın ilk üç karanlık karesi kullanıldı. Ön sütunları karakter varken olay ile karanlık karakteri, boş sütunları karakter yokken ışıkla boş duvarı karşılaştırıyor. Son sütunda hem ışığın hem karakterin bulunmadığı 377.592 noktada olay ile tamamen boş duvarın farkı var. Bu ek ölçüm sabitlenen açılma maskelerini değiştirmiyor.

## Dört girdinin ayrı hedefleri

Olay iki etkiyi birlikte, ışık yalnız parlamayı, karakter yalnız silueti, duvar yalnız arka planı içeriyor. Her girişin kendi üç geçişli hedefi ve bağımsız geçmişi var. Son bölüm hem hareketin hem ışığın bittiği son çeyrek saniye.

| Yöntem | Olay RGB | Işık RGB | Karakter RGB | Duvar RGB | Olay zaman | Işık zaman | Karakter zaman | Duvar zaman |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,7454 | 1,7567 | 1,6549 | 1,6765 | 1,2261 | 0,7285 | 0,6208 | 0,3508 |
| shield | 2,1633 | 2,3355 | 2,0821 | 2,2581 | 1,1568 | 0,7499 | 0,6369 | 0,3787 |
| ellipse | 2,2450 | 2,5179 | 2,1072 | 2,3580 | 0,9781 | 0,6860 | 0,5981 | 0,3816 |
| helium | 2,9676 | 3,2960 | 2,8548 | 3,1651 | 0,9943 | 0,7091 | 0,6026 | 0,3813 |
| horizon | 2,6259 | 2,9394 | 2,5054 | 2,7993 | 0,9812 | 0,6901 | 0,6091 | 0,3817 |
| zircon | 2,9676 | 3,2960 | 2,8548 | 3,1651 | 0,9943 | 0,7091 | 0,6026 | 0,3813 |
| opal | 2,6259 | 2,9394 | 2,5054 | 2,7993 | 0,9812 | 0,6901 | 0,6091 | 0,3817 |
| galena | 2,9861 | 3,3006 | 2,8623 | 3,1651 | 1,0799 | 0,7218 | 0,6363 | 0,3813 |
| umber | 2,6448 | 2,9439 | 2,5131 | 2,7993 | 1,0648 | 0,7026 | 0,6421 | 0,3817 |

| Yöntem | Olay R−G | Işık R−G | Karakter R−G | Duvar R−G | Olay B−G | Işık B−G | Karakter B−G | Duvar B−G |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,2717 | 1,1802 | 1,1262 | 1,0419 | 0,6009 | 0,5352 | 0,5685 | 0,5017 |
| shield | 3,9183 | 4,2878 | 3,8787 | 4,2827 | 1,3207 | 1,2808 | 1,3207 | 1,2857 |
| ellipse | 2,0780 | 2,3085 | 1,8930 | 2,0798 | 0,7880 | 0,7728 | 0,7569 | 0,7423 |
| helium | 2,4177 | 2,7032 | 2,2481 | 2,4856 | 0,8943 | 0,8865 | 0,8665 | 0,8578 |
| horizon | 2,2961 | 2,6163 | 2,1273 | 2,4022 | 0,8863 | 0,8523 | 0,8586 | 0,8239 |
| zircon | 2,4177 | 2,7032 | 2,2481 | 2,4856 | 0,8943 | 0,8865 | 0,8665 | 0,8578 |
| opal | 2,2961 | 2,6163 | 2,1273 | 2,4022 | 0,8863 | 0,8523 | 0,8586 | 0,8239 |
| galena | 2,4696 | 2,7161 | 2,2685 | 2,4856 | 0,9077 | 0,8965 | 0,8693 | 0,8578 |
| umber | 2,3487 | 2,6295 | 2,1474 | 2,4022 | 0,8997 | 0,8621 | 0,8614 | 0,8239 |

| Yöntem | Olay son | Işık son | Karakter son | Duvar son | Olay son zaman | Işık son zaman | Karakter son zaman | Duvar son zaman |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,5939 | 1,6659 | 1,5937 | 1,6657 | 0,0751 | 0,0525 | 0,0539 | 0,0000 |
| shield | 1,9842 | 2,2445 | 1,9839 | 2,2443 | 0,0742 | 0,0539 | 0,0510 | 0,0000 |
| ellipse | 2,0049 | 2,3468 | 2,0047 | 2,3467 | 0,0752 | 0,0556 | 0,0511 | 0,0000 |
| helium | 2,7415 | 3,1553 | 2,7413 | 3,1552 | 0,0740 | 0,0582 | 0,0465 | 0,0000 |
| horizon | 2,3902 | 2,7881 | 2,3901 | 2,7880 | 0,0738 | 0,0558 | 0,0485 | 0,0000 |
| zircon | 2,7415 | 3,1553 | 2,7413 | 3,1552 | 0,0740 | 0,0582 | 0,0465 | 0,0000 |
| opal | 2,3902 | 2,7881 | 2,3901 | 2,7880 | 0,0738 | 0,0558 | 0,0485 | 0,0000 |
| galena | 2,7415 | 3,1553 | 2,7413 | 3,1552 | 0,0717 | 0,0551 | 0,0465 | 0,0000 |
| umber | 2,3902 | 2,7881 | 2,3901 | 2,7880 | 0,0732 | 0,0550 | 0,0484 | 0,0000 |

## En büyük yerel artışlar

| Yöntem | Ölçü | Koşul | Kare | x, y | V3 | Hata | Artış |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| zircon | Piksel | `45x30/64/fine/0/broken` | 26 | 20, 14 | 1,0000 | 18,0000 | 17,0000 |
| zircon | Renk | `45x30/64/fine/1/dominant` | 27 | 22, 13 | 0,0000 | 22,0000 | 22,0000 |
| zircon | Kare | `30x20/40/wide/1/broken` | 27 | — | 2,4671 | 4,8871 | 2,4199 |
| zircon | Zaman | `30x20/40/wide/1/broken` | 28 | — | 0,6334 | 1,1303 | 0,4969 |
| zircon | Bölge | `45x30/40/fine/0/broken` | 18 | 24, 14 | 0,6524 | 6,5055 | 5,8531 |
| zircon | Işıklı saç | `45x30/40/wide/0/dominant` | 26 | 20, 15 | 1,9395 | 6,4917 | 4,5522 |
| zircon | Açılma | `45x30/40/wide/0/broken` | 20 | 17, 14 | 11,0000 | 27,0000 | 16,0000 |
| zircon | Son kare | `45x30/64/wide/0/broken` | 44 | — | 2,6519 | 4,4632 | 1,8114 |
| zircon | Son bölge | `45x30/40/wide/0/dominant` | 29 | 13, 22 | 2,7997 | 5,2686 | 2,4689 |
| opal | Piksel | `45x30/64/fine/0/broken` | 26 | 20, 14 | 1,0000 | 18,0000 | 17,0000 |
| opal | Renk | `45x30/64/fine/1/dominant` | 27 | 22, 13 | 0,0000 | 22,0000 | 22,0000 |
| opal | Kare | `30x20/40/wide/1/broken` | 27 | — | 2,4671 | 4,3269 | 1,8597 |
| opal | Zaman | `30x20/40/wide/1/broken` | 28 | — | 0,6334 | 1,2138 | 0,5804 |
| opal | Bölge | `45x30/40/fine/0/broken` | 18 | 24, 14 | 0,6524 | 6,2396 | 5,5872 |
| opal | Işıklı saç | `45x30/40/wide/0/dominant` | 26 | 19, 16 | 1,7903 | 5,8571 | 4,0667 |
| opal | Açılma | `45x30/40/wide/0/broken` | 20 | 17, 14 | 11,0000 | 27,0000 | 16,0000 |
| opal | Son kare | `45x30/64/wide/0/dominant` | 44 | — | 2,6519 | 3,8957 | 1,2438 |
| opal | Son bölge | `45x30/40/wide/0/dominant` | 29 | 13, 22 | 2,7997 | 4,6535 | 1,8538 |
| galena | Piksel | `45x30/64/fine/0/dominant` | 28 | 23, 16 | 1,0000 | 10,0000 | 9,0000 |
| galena | Renk | `30x20/64/fine/0/dominant` | 29 | 10, 9 | 3,0000 | 16,0000 | 13,0000 |
| galena | Kare | `30x20/64/wide/1/dominant` | 14 | — | 2,8243 | 5,1643 | 2,3400 |
| galena | Zaman | `30x20/40/wide/1/broken` | 14 | — | 0,7457 | 1,1798 | 0,4341 |
| galena | Bölge | `45x30/40/wide/1/dominant` | 27 | 12, 14 | 1,4963 | 6,6531 | 5,1568 |
| galena | Işıklı saç | `45x30/40/wide/0/dominant` | 26 | 19, 16 | 1,7903 | 6,1025 | 4,3122 |
| galena | Açılma | `45x30/40/wide/0/broken` | 20 | 17, 14 | 11,0000 | 26,0000 | 15,0000 |
| galena | Son kare | `45x30/64/wide/0/broken` | 44 | — | 2,6519 | 4,4632 | 1,8114 |
| galena | Son bölge | `45x30/40/wide/0/dominant` | 29 | 13, 22 | 2,7997 | 5,2686 | 2,4689 |
| umber | Piksel | `30x20/64/fine/1/dominant` | 27 | 16, 7 | 1,0000 | 9,0000 | 8,0000 |
| umber | Renk | `30x20/64/fine/0/dominant` | 28 | 16, 8 | 1,0000 | 13,0000 | 12,0000 |
| umber | Kare | `30x20/40/wide/1/broken` | 27 | — | 2,4671 | 4,2491 | 1,7820 |
| umber | Zaman | `30x20/40/wide/1/broken` | 14 | — | 0,7457 | 1,2253 | 0,4795 |
| umber | Bölge | `45x30/40/wide/1/dominant` | 27 | 12, 14 | 1,4963 | 6,1584 | 4,6621 |
| umber | Işıklı saç | `45x30/40/wide/0/dominant` | 26 | 19, 16 | 1,7903 | 5,6151 | 3,8248 |
| umber | Açılma | `45x30/40/wide/0/broken` | 20 | 17, 14 | 11,0000 | 27,0000 | 16,0000 |
| umber | Son kare | `45x30/64/wide/0/dominant` | 44 | — | 2,6519 | 3,8957 | 1,2438 |
| umber | Son bölge | `45x30/40/wide/0/dominant` | 29 | 13, 22 | 2,7997 | 4,6535 | 1,8538 |

Aynı kare ve konumda yöntem hatasından V3 hatasını çıkardık. Piksel en büyük mutlak kanal hatası, renk en büyük mutlak R−G veya B−G hatasıdır. Karede RGB, zamanda ardışık hata farkının RMS değeri kullanıldı. Bölge ve ışıklı saç ölçülerinde 5 × 5 işaretli kanal ortalamalarının RMS değerini kullandık. Işıklı saçta bu koşul pencerenin merkezine uygulanır. Açılma ilk tam açık karede karaktersiz eşten en büyük mutlak kanal farkı. Son satırlar son sabit bölümdeki en kötü kare ve bölgeyi gösterir.

Koşul sırası boyut, hız, ağ, faz ve rehber. Kare ve pencere merkezi x, y sıfırdan başlar. Kayıtta en büyük değerler ve V3’e göre en büyük artışlar ayrı tutuluyor.

## Tekrar ve kayıt düzeni

[Betik](glint.py) tek CPU iş parçacığıyla dört bağımsız akışta toplam 6.177.600 piksel işledi. Ölçüm yaklaşık 199 saniye sürdü. Her akış türü 32 koşulda 1.584 kare üretiyor. İlk dört kare ve dıştaki beş piksel hariç her akış türünde 655.200 merkez ölçüldü. V3 en son hesaplandı. Hiçbir ekran çıktısı katkı geçmişine yazılmadı. [Eski akıştaki](veil.py) on girdinin dördüncü alanı boştur. Denetim karelerinde oraya sahte veri verildiğinde aday çıktıları değişmedi.

JSON’un kökündeki `cases` ve `peaks` olaya aittir. `light`, `character` ve `blank` altında aynı yapı kullanıldı. `raw` ve `fp16_rgb8` ayrı. Her bölgede hedef ve renk ölçüleri bulunur. Karaktersiz iki görüntüde bölge maskeleri aynı konumları örnekler. Karakter izi yalnız karakterli görüntüler için hesaplanır. `off0`, `off1`, `off2` ışığın söndüğü ilk üç kareyi, `open0`, `open1`, `open2` karakter çekilince ilk üç açık kareyi gösterir. `lit_open` öneki ilk karede parlaması olan alt kümeyi belirtir.

Kayıttaki her tepe satırı sırasıyla ölçü, aynı konumda V3, yöntem değeri, koşul sıra numarası, kare, x ve y içerir. `_growth` son eki en büyük artışı gösterir. Kare ortalamaları için konum −1. [Denetim dosyası](test_glint.py) tabloları ve seçilen akışları yeniden üretir. `odak` dizininde ilk komut testleri, ikinci komut üç koşulu, üçüncü komut dosyaya yazmadan tüm koşulları denetler. Yeni kayıt üretmek için son komuttaki `--check` kaldırılır.

```sh
python3 -B test_glint.py
python3 -B test_glint.py --case 30x20/64/fine/0/dominant 45x30/40/wide/1/dominant 45x30/40/wide/0/broken
python3 -B glint.py --check
```

`evidence/glint.json` SHA-256 özeti `66ba6dc3e6e89617c493b5e39e8b95aee5a5aaa803e3d54f702508f953e45ba4`.
