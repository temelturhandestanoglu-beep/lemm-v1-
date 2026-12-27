# Orchard · Durağan NVIDIA karşılaştırması ve eksik katkı

**Plum ve Quince, 288 değerlendirme bölgesinde N3 hatasını V3’e göre 0,02844 kod düşürdü, N1 hatasını 0,01043 kod yükseltti.** Olive ve Cherry’de N3 düşüşü 0,02430 ve N1 artışı 0,01432 kod. İki çiftin de birleşik N3 uzaklığı düşse de N3 hatası ilk çiftte 195, ikinci çiftte 188 bölgede arttı.

Kutu sonrası en kötü 72 bölge ve hedef çiftindeki ortalama göreli kayıp Olive’de 0,31898, Plum’da 0,24640 oldu. Tek en kötü kayıp 1,17823’ten 0,58712’ye düştü. N3 ayrıntı hatası Olive’de 2,71289 kod, Plum’da 2,66869 kod. Renk hatası Olive’de 2,75356 iken Plum’da 2,87971 kod oldu. İkisinin de koyu bölgelerdeki N3 hatası V3’ün üzerinde kaldı.

## Bölgesel hata

Bir bölge ve hedef için r = (MSE(Y) − MSE(V3))/(1 + MSE(V3)). Hatalar RGB kanal başına 0–255 ölçeğinde kod kareleri. N1 ve N3 için her bölge ayrı ayrı hesaplanıyor. Eğitimde 192 karşılaştırmanın en kötü 24’ünün, değerlendirmede 576 karşılaştırmanın en kötü 72’sinin r ortalaması veriliyor. Büyük değer daha fazla göreli kayıp anlamına gelir. Eğitim ve değerlendirme bölgeleri birbirine karıştırılmadı.

### Eğitim · 24 / 192

| Yöntem | Kutu | RGB8 | RGB8 en kötü r | RGB8 N1 gerileyen | RGB8 N3 gerileyen | İkisi de RGB8 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,00000 | 0,01513 | 0,03453 | 23 | 73 | 0,00000 |
| Hazel | 0,31555 | 0,32270 | 1,23064 | 27 | 62 | 0,31544 |
| Aspen | 0,29015 | 0,29784 | 0,74314 | 28 | 68 | 0,28858 |
| Olive | 0,32434 | 0,33344 | 1,32185 | 27 | 65 | 0,32107 |
| Plum | 0,24116 | 0,24939 | 0,69920 | 27 | 62 | 0,23817 |

### Değerlendirme · 72 / 576

| Yöntem | Kutu | RGB8 | RGB8 en kötü r | RGB8 N1 gerileyen | RGB8 N3 gerileyen | İkisi de RGB8 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,00000 | 0,01792 | 0,05987 | 80 | 234 | 0,00000 |
| Hazel | 0,32145 | 0,32861 | 1,13729 | 98 | 197 | 0,31912 |
| Aspen | 0,28876 | 0,29893 | 0,65637 | 83 | 202 | 0,28749 |
| Olive | 0,31898 | 0,32846 | 1,19953 | 92 | 201 | 0,31658 |
| Plum | 0,24640 | 0,25482 | 0,58650 | 84 | 199 | 0,24263 |

Kutu sütununda iki yöntem de sürekli çıktıda. RGB8 sütunu eğitimdeki [Regiontail](REGIONTAIL-PLAN.md) tanımını izliyor. Y önce FP16’ya, sonra en yakın 8 bit koda yuvarlanıyor, karşılaştırmadaki V3 sürekli kalıyor. Bu yüzden V3 satırında da saklama hatası var. Son sütunda V3 aynı biçimde saklanıyor. RGB8 gerileme sayımı r > 10⁻¹⁰ kullanıyor. RMS tablosundaki gerilemeler doğrudan karesel farkla sayılıyor.

En kötü sekizde birdeki iyileşme saklamadan sonra da görülüyor. Eğitimde ortalama göreli hata Olive’de 0,33344 ve Plum’da 0,24939. Değerlendirmede bu değerler 0,32846 ve 0,25482. En kötü saklanmış tek ölçüm Olive için Natural 97’de N3, Plum için Cinematic 113’te N1. Yöntemler aynı bölgelerde farklı hedefleri etkileyebiliyor.

**İlk karede ek onarım iki slotta da N3 hatasını düşürdü.** En büyük kazanç slot 1’de Cherry için 0,13282 ve Quince için 0,11798 kod. N1 hatası ise her iki slotta en az 283 bölgede arttı. Eksiltilmiş çiftte ek onarımın N1 hatası iki slotta da 288 bölgenin tamamında yükseldi.

## Karşılaştırma

Birim, 0–255 kod ölçeğinde RMS uzaklığı. Y son RGB kutusu uygulandıktan sonraki çıktı. X giriş, P ve Q ilk iki geçiş, N1 ve N3 NVIDIA referansları. N1 ve N3 hata, X ve Q etkidir. Ana beş koşulda ek onarım etkinleşmedi. İki çiftin üyeleri eğitim ve değerlendirme bölgelerindeki her ana koşulda bit düzeyinde özdeş çıktı verdi. Tablolarda her çiftin ilk üyesi gösteriliyor. İkili değerler slot 0 / slot 1 sırasını izliyor.

### Eğitim · 96 bölge · tam güven

| Yöntem | Y−N1 | Y−N3 | Y−X | Y−P | Y−Q | N3 renk | N3 ayrıntı | Stil |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,47343 | 3,88520 | 13,95407 | 7,48159 | 1,80335 | 2,72583 | 2,74509 | 2/9 |
| Hazel | 7,44065 | 3,87396 | 14,03084 | 7,39379 | 1,94312 | 2,73797 | 2,73481 | 3/9 |
| Aspen | 7,45240 | 3,87359 | 14,03594 | 7,40749 | 1,95087 | 2,77686 | 2,73385 | 3/9 |
| Olive | 7,44381 | 3,86681 | 14,03201 | 7,39578 | 1,95626 | 2,69575 | 2,75236 | 3/9 |
| Plum | 7,43387 | 3,86807 | 14,03068 | 7,37941 | 1,95534 | 2,83592 | 2,71089 | 3/9 |

### Değerlendirme · 288 bölge · tam güven

| Yöntem | Y−N1 | Y−N3 | Y−X | Y−P | Y−Q | N3 renk | N3 ayrıntı | Stil |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,61032 | 4,05875 | 14,34115 | 7,62192 | 1,82660 | 2,78257 | 2,70465 | 3/9 |
| Hazel | 7,62818 | 4,05286 | 14,46805 | 7,58417 | 2,00412 | 2,81110 | 2,69528 | 6/9 |
| Aspen | 7,55611 | 4,07855 | 14,37307 | 7,51270 | 1,95029 | 2,86762 | 2,70043 | 4/9 |
| Olive | 7,62464 | 4,03445 | 14,45972 | 7,58008 | 2,00301 | 2,75356 | 2,71289 | 5/9 |
| Plum | 7,62075 | 4,03031 | 14,46728 | 7,56851 | 2,01300 | 2,87971 | 2,66869 | 6/9 |

Stil sütunu önceki dokuz göreli N1, X ve Q sınırından sağlananların sayısıdır. Eğitimdeki no_loss düzeninde ise her stilde ayrı ayrı V3’e göre N1 ve N3 azalmalı, X ve Q artmalı. Ayrıca birleşik N1 ≤ 7,46, X ≥ 14,03 ve Q ≥ 1,94 olmalı. İki merkez de eğitimde bu 15 koşulu sağladı.

### V3’e göre stil farkları · değerlendirme

| Yöntem | Stil | ΔN1 | ΔN3 | ΔX | ΔQ |
| --- | ---: | ---: | ---: | ---: | ---: |
| Olive | Standard | +0,05166 | −0,05155 | +0,18333 | +0,16696 |
| Olive | Natural | −0,00400 | −0,00668 | +0,06854 | +0,18654 |
| Olive | Cinematic | −0,00830 | −0,00842 | +0,10062 | +0,17593 |
| Plum | Standard | +0,05048 | −0,05946 | +0,18106 | +0,18450 |
| Plum | Natural | −0,02913 | +0,00689 | +0,07274 | +0,16165 |
| Plum | Cinematic | +0,00713 | −0,02907 | +0,12167 | +0,21440 |

### V3’e göre gerileyen bölge sayısı · değerlendirme

| Yöntem | N1 arttı | N3 arttı | X azaldı | Q azaldı | N3 ve Q azaldı |
| --- | ---: | ---: | ---: | ---: | ---: |
| Olive | 90 | 195 | 164 | 96 | 11 |
| Plum | 82 | 188 | 167 | 93 | 12 |

### Renk vektörü büyürken N3 yönüne göre sapma · değerlendirme

| Yöntem | Açı tanımlı ve norm arttı | Açı kötüleşti | 1° üzeri kötüleşti | Q=N3 ve norm arttı, açı tanımlı | Q=N3 ve açı kötüleşti |
| --- | ---: | ---: | ---: | ---: | ---: |
| V3 | 927.934 | 636.298 | 331.790 | 67.067 | 65.768 |
| Hazel | 1.023.666 | 601.830 | 393.367 | 104.448 | 99.747 |
| Aspen | 983.017 | 585.538 | 402.884 | 104.677 | 99.922 |
| Olive | 1.024.144 | 603.293 | 404.455 | 104.437 | 99.736 |
| Plum | 1.073.221 | 641.944 | 528.154 | 107.229 | 104.441 |

### Renk normunda azalma ve N3 karesel hatası · değerlendirme

| Yöntem | Azalan | Azalan ve Q=N3 | RGB8 azalan | RGB8 azalan ve Q=N3 | Ortak kod² | Renk kod² |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Hazel | 1.965.538 | 81.530 | 1.610.859 | 46.400 | 12,68914 | 3,73651 |
| Aspen | 1.875.782 | 81.087 | 1.562.750 | 48.980 | 12,73408 | 3,90047 |
| Olive | 1.965.065 | 81.541 | 1.636.720 | 46.392 | 12,73984 | 3,53697 |
| Plum | 2.124.345 | 110.269 | 1.838.207 | 76.865 | 12,39669 | 3,84667 |

Değerlendirmede 3.359.232 merkez var. Q ve N3’ün üç RGB kanalında baştan eşit olduğu 256.654 merkez bu sayının içinde. Renk vektörü (R−G, B−G). Norm karşılaştırmasında tolerans 10⁻⁹ kod. Q, Y veya N3 normu bu düzeyde ya da daha düşükse açı tanımsız. Yön hatası N3 ile yapılan küçük açı, artış toleransı 10⁻⁸ derece. Vektörün büyümesi tek başına yönün korunduğunu göstermez. Renk normunun RGB8 karşılaştırmasında önce FP16, sonra en yakın tam koda yuvarlandı. Ortak hata, piksel başına ortalama kanal hatasının karesinin ortalaması. Geri kalan renk hata karesiyle toplamı N3 RMS değerinin karesine eşit.

### Özgün çift · yarı güven · değerlendirme

| Yöntem | Sapma | Renk değişimi | Ayrıntı değişimi | Y−N1 | Y−N3 | Y−X | Y−Q | Y−Q′ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,00000 / 0,00000 | 0,00000 / 0,00000 | 0,00000 / 0,00000 | 7,61032 / 7,61032 | 4,05875 / 4,05875 | 14,34115 / 14,34115 | 1,82660 / 1,82660 | 1,82660 / 1,82660 |
| Hazel | 2,42348 / 2,56281 | 1,22602 / 1,53172 | 1,99809 / 2,25283 | 8,43141 / 8,18217 | 4,78594 / 4,16639 | 15,51825 / 14,36237 | 3,51550 / 2,96928 | 3,51550 / 2,96928 |
| Aspen | 2,45971 / 2,45309 | 1,23101 / 1,53327 | 2,09021 / 2,15733 | 8,31522 / 8,15030 | 4,81564 / 4,19710 | 15,40312 / 14,32572 | 3,42961 / 2,96500 | 3,42961 / 2,96500 |
| Olive | 2,48298 / 2,52330 | 1,21930 / 1,55223 | 2,07823 / 2,18708 | 8,42882 / 8,16236 | 4,76975 / 4,16534 | 15,51980 / 14,34325 | 3,50932 / 2,95708 | 3,50932 / 2,95708 |
| Plum | 2,51027 / 2,48096 | 1,03294 / 1,68680 | 2,15516 / 2,07714 | 8,39819 / 8,15317 | 4,83550 / 4,15618 | 15,49478 / 14,35062 | 3,54360 / 2,94726 | 3,54360 / 2,94726 |

### Eksiltilmiş çift · yarı güven · değerlendirme

| Yöntem | Sapma | Renk değişimi | Ayrıntı değişimi | Y−N1 | Y−N3 | Y−X | Y−Q | Y−Q′ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,10638 / 2,48610 | 1,88742 / 2,39485 | 1,53898 / 1,16822 | 6,67832 / 6,61488 | 5,06942 / 5,36114 | 13,77399 / 12,61142 | 1,81072 / 2,31475 | 1,69967 / 1,83011 |
| Hazel | 2,69936 / 3,31390 | 2,00074 / 3,01609 | 2,18130 / 2,33463 | 8,05740 / 7,59672 | 5,22374 / 4,97675 | 15,21466 / 13,38758 | 3,55347 / 3,10139 | 3,23537 / 2,76906 |
| Aspen | 2,76148 / 3,19753 | 2,01347 / 3,00329 | 2,28691 / 2,23747 | 7,99677 / 7,56996 | 5,23335 / 4,99482 | 15,14947 / 13,36034 | 3,51258 / 3,09452 | 3,18110 / 2,75660 |
| Olive | 2,75811 / 3,30131 | 1,99701 / 3,05856 | 2,27412 / 2,26626 | 8,06319 / 7,58039 | 5,21260 / 4,97942 | 15,22351 / 13,36628 | 3,55841 / 3,09941 | 3,23470 / 2,75316 |
| Plum | 2,74746 / 3,32057 | 1,63790 / 3,28438 | 2,32601 / 2,16857 | 8,05106 / 7,54587 | 5,25556 / 4,97120 | 15,20863 / 13,34407 | 3,59146 / 3,06473 | 3,23858 / 2,73803 |

### Eksiltilmiş çift · bölgelere göre değerlendirme

| Yöntem | En büyük sapma | Hazel’e göre sapma arttı | Hazel’e göre N3 arttı | Aspen’e göre sapma arttı | Aspen’e göre N3 arttı |
| --- | ---: | ---: | ---: | ---: | ---: |
| Olive | 9,23708 / 11,65326 | 215 / 111 | 157 / 143 | 142 / 176 | 176 / 176 |
| Plum | 9,47088 / 11,33085 | 148 / 160 | 167 / 94 | 144 / 192 | 174 / 104 |

### Eksiltilmiş çiftte sapma · stil karşılaştırması

| Yöntem | Eğitim | Standard | Natural | Cinematic |
| --- | ---: | ---: | ---: | ---: |
| V3 | 2,08565 / 2,42241 | 2,38157 / 2,53902 | 1,99330 / 2,25405 | 1,91452 / 2,64853 |
| Hazel | 2,63350 / 3,18585 | 3,06712 / 3,55406 | 2,26876 / 2,88637 | 2,70280 / 3,46171 |
| Aspen | 2,65535 / 3,10427 | 3,17181 / 3,43271 | 2,29464 / 2,81863 | 2,74800 / 3,30823 |
| Olive | 2,67771 / 3,18230 | 3,14761 / 3,53991 | 2,30220 / 2,87515 | 2,75934 / 3,44941 |
| Plum | 2,67973 / 3,20130 | 3,19487 / 3,52153 | 2,24021 / 2,94154 | 2,72394 / 3,46765 |

Sapma, her yöntemin kendi tam güvenli özgün çıktısına göre ölçülüyor. En büyük sapma tek bir bölgenin en büyük RMS değeri. Boşluk b = 0,5 ve açılma ağırlığı n = 0. Eksiltilmiş girişlerde a = P−X ve d = Q−P alındı. Slot 0 için P′ = kırp(X+a), Q′ = kırp(P′+0,5d+0,3a). Slot 1 için P′ = kırp(X+0,5a+0,3d), Q′ = kırp(P′+d). Q′ gözlenen, Q özgün ara görüntü. Geçmiş geçersiz ve model yalnız gözlenen çifti alıyor.

### Açılma ağırlığı etkin · değerlendirme

| Girdi | Yöntem | Çift farkı | Renk farkı | 8 bit değişen piksel | Y−N1 | Y−N3 | N1 gerileyen | N3 gerileyen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Geçerli geçmiş | Cherry | 0,00000 / 0,00000 | 0,00000 / 0,00000 | 0 / 0 | 7,62464 / 7,62464 | 4,03445 / 4,03445 | 0 / 0 | 0 / 0 |
| Geçerli geçmiş | Quince | 0,00000 / 0,00000 | 0,00000 / 0,00000 | 0 / 0 | 7,62075 / 7,62075 | 4,03031 / 4,03031 | 0 / 0 | 0 / 0 |
| İlk kare | Cherry | 0,76633 / 0,48530 | 0,28903 / 0,11744 | 1.152.609 / 482.198 | 7,93351 / 7,80617 | 4,01842 / 3,90164 | 286 / 283 | 129 / 4 |
| İlk kare | Quince | 0,78477 / 0,45265 | 0,26751 / 0,14406 | 1.203.507 / 516.846 | 7,92730 / 7,79598 | 4,02101 / 3,91232 | 286 / 286 | 121 / 8 |
| Eksiltilmiş | Cherry | 0,08268 / 0,04442 | 0,10100 / 0,05530 | 338.934 / 121.922 | 8,11087 / 7,60080 | 5,23186 / 4,98135 | 288 / 288 | 264 / 210 |
| Eksiltilmiş | Quince | 0,07878 / 0,05030 | 0,09074 / 0,06510 | 318.371 / 133.858 | 8,09830 / 7,56741 | 5,27397 / 4,97273 | 288 / 288 | 270 / 205 |

Geçerli geçmişte önceki katkı gözlenen katkıya eşit. İlk karede özgün çift korunuyor, geçmiş geçersiz. Bu iki durumda n = 1 ve b = 0. Eksiltilmiş çiftte n = b = 0,5, geçmiş geçersiz. Çift farkı ve bölgesel gerilemeler aynı durumda Cherry için Olive’e, Quince için Plum’a göre. 8 bit fark sayımında üç kanaldan herhangi birinin doğrudan en yakın koda yuvarlanmış değeri değişmeli. N1 ve N3 bölgesel gerilemelerinde hata karesi artışı 10⁻⁹ kod² değerini aşmalı.

## Yöntem ve denetimler

[Ön kayıt](ORCHARD-PLAN.md), [CPU modeli](orchardmodel.py) ve [seçilen katsayılar](orchardplan.py) 3caa5ab sürümünde sabitlendi. Olive ve Cherry [single/0](evidence/regiontail.json), Plum ve Quince [fork/1](evidence/regiontail.json) kullanıyor. Ortak 16 parlaklık terimine ilk çiftte F(P−X), ikinci çiftte F(P−X)−K(P+Q−2X) renk düzeltmesi ekleniyor. Önce düzeltmenin üç kanaldaki ortalaması çıkarılıyor. F ve K’nın altışar eğimi var. İkinci çiftin eğitiminde bölgesel hatanın en kötü sekizde biri de cezalandırıldı. İki değişiklik birlikte yapıldığından etkileri bu karşılaştırmada ayrılamıyor. Cherry ve Quince yalnız geçersiz geçmiş ve pozitif açılma ağırlığında eksik katkıya ek düzeltme yapabiliyor. Artığın güncel katkı yönündeki bileşeni taşınıyor ve renk payı değişiyor. CPU ölçümü Vulkan hattındaki duvar düzeltmesini ve hareketli görüntü davranışını kapsamıyor.

Önceki [Bough](BOUGHENERGY.md) ile aynı dokuz Witcher JPEG’inin SHA-256 özetleri doğrulandı. Üç stil aynı sahneye ait. Sıfırdan başlayan satır i ve sütun j için (2i+j) mod 4 = 0 eğitim, kalan fazlar değerlendirme. Her bölgenin içteki 108 × 108 pikseli kullanıldı. V3 komşulara erişebilmesi için tam görüntüde yeniden hesaplandı. V3 çıktısı ve NVIDIA hedefleri adaylara verilmedi. Aynı bölgeler önceki serilerde de ölçüldüğünden bu karşılaştırma başka sahnelere aktarımı göstermiyor.

[Sayısal kayıt](evidence/energy_orchard.json) tam güvende önceki 57 yöntemi, ana beş koşulda önceki 31 yöntemi aynen korudu. V3, Hazel, Holly, Aspen ve Rowan yeniden hesaplandı. Üç stildeki 48 eğitim karşılaştırmasında en büyük mutlak fark 1,78 × 10⁻¹⁵ kod. Her iki çift için saklanan Q=N3 renk azalışı sayıları, bölge hata kareleri ve en kötü 24 kaybın ortalaması eğitim kaydıyla karşılaştırıldı. Yeni alanlar orchard_fit_delta, paired_orchard, parts_orchard, colour_orchard, angle_orchard, surface_orchard ve tail_orchard. Önceki serilerin aynı tür alanları korunuyor.

On iki sentetik test geçti. Bozulma denetiminde doğrulayıcı bellekte tek tek değiştirilen 14 kaydı reddetti. [Sabit görüntü](evidence/stills_orchard.json) ve [malzeme](evidence/material_orchard.json) sonuçlarıyla ortak N1 ve N3 değerleri jointaudit.pictures ile doğrulandı. Dört yöntemin 288 değerlendirme bölgesinde N1 ve N3 için toplam 2.304 bölgesel RMS değeri malzeme kaydıyla karşılaştırıldı.

Odak dizinindeki [sentetik testler](test_orchardenergy.py), [ölçüm](orchardenergy.py) ve çevrimdışı kayıt denetimi sırasıyla aşağıdaki komutlarla çalıştırılır.

```bash
source /workspace/scratch/env.sh
taskset -c 1 python3 -B test_orchardenergy.py
taskset -c 1 python3 -B orchardenergy.py /workspace/scratch/data
taskset -c 1 python3 -B orchardenergy.py
```
