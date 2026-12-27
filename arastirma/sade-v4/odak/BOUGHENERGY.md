# Bough · Durağan NVIDIA karşılaştırması ve eksik katkı

**3,00 tam güvende iki çiftin de eğitimdeki N1 ve N3 kazançları birlikte korunmadı.** 288 değerlendirme bölgesinde Hazel ve Holly, V3’e göre N3 hatasını 0,00589 kod azalttı, N1 hatasını 0,01786 kod artırdı. Aspen ve Rowan, N1 hatasını 0,05421 kod azalttı, N3 hatasını 0,01980 kod artırdı. N3 hatası ilk çiftte 187, ikinci çiftte 199 bölgede arttı.

Önceki Ash’in aynı bölgelerdeki N3 hatası 4,01383 koddu. Her iki yeni merkez de bu değerin üzerinde. İki çiftte de koyu bölgelerin N3 hatası dokuz değerlendirme grubunun tamamında V3’ü geçti. Koyu komşu pikseller arasındaki yatay RGB farkı hatası için aynı dokuz grubun hiçbirinde artış yok. [Sabit görüntü kaydı](evidence/stills_bough.json) bu iki alt ölçümü ayrı gösteriyor.

**İlk kare onarımının etkisi slota bağlı.** Slot 1’de Holly ve Rowan’ın N3 hatası kendi çiftlerinin ilk üyesine göre sırasıyla 0,18927 ve 0,17598 kod azaldı. Slot 0’da N3 hatası, her iki slotta da N1 hatası arttı. Eksiltilmiş çiftle onarım açıldığında her iki slotta ve her iki yöntemde de N1 hatası 288 bölgenin tamamında arttı.

**Renk normu ve yönü de ayrı bir risk gösterdi.** Q ve N3’ün aynı olduğu pikseller içinde renk vektörü büyüyüp yönü bozulanların sayısı Ash’te 3.360, Hazel’de 99.747 ve Aspen’de 99.922 oldu. Aynı alt kümede renk vektörü küçülenlerin sayısı da arttı.

## Karşılaştırma

Birim, 0–255 kod ölçeğinde RMS uzaklığı. Y son RGB kutusu uygulandıktan sonraki çıktı. X giriş, P ve Q ilk iki geçiş, N1 ve N3 NVIDIA referansları. N1 ve N3 hata, X ve Q etkidir. Ana beş koşulda ek onarım etkinleşmedi. İki çiftin üyeleri eğitim ve değerlendirme bölgelerindeki her ana koşulda bit düzeyinde özdeş çıktı verdi. Tablolarda her çiftin ilk üyesi gösteriliyor. İkili değerler slot 0 / slot 1 sırasını izliyor.

### Eğitim · 96 bölge · tam güven

| Yöntem | Y−N1 | Y−N3 | Y−X | Y−P | Y−Q | N3 renk | N3 ayrıntı | Stil |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,47343 | 3,88520 | 13,95407 | 7,48159 | 1,80335 | 2,72583 | 2,74509 | 2/9 |
| Ash | 7,45246 | 3,82370 | 14,03767 | 7,40845 | 1,94129 | 2,79942 | 2,69649 | 4/9 |
| Beech | 7,42412 | 3,86819 | 14,03572 | 7,37288 | 1,94069 | 2,81021 | 2,69383 | 4/9 |
| Hazel | 7,44065 | 3,87396 | 14,03084 | 7,39379 | 1,94312 | 2,73797 | 2,73481 | 3/9 |
| Aspen | 7,45240 | 3,87359 | 14,03594 | 7,40749 | 1,95087 | 2,77686 | 2,73385 | 3/9 |

### Değerlendirme · 288 bölge · tam güven

| Yöntem | Y−N1 | Y−N3 | Y−X | Y−P | Y−Q | N3 renk | N3 ayrıntı | Stil |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,61032 | 4,05875 | 14,34115 | 7,62192 | 1,82660 | 2,78257 | 2,70465 | 3/9 |
| Ash | 7,60461 | 4,01383 | 14,43453 | 7,56206 | 1,96859 | 2,86078 | 2,65491 | 4/9 |
| Beech | 7,57433 | 4,06218 | 14,43228 | 7,52423 | 1,96741 | 2,87735 | 2,65114 | 4/9 |
| Hazel | 7,62818 | 4,05286 | 14,46805 | 7,58417 | 2,00412 | 2,81110 | 2,69528 | 6/9 |
| Aspen | 7,55611 | 4,07855 | 14,37307 | 7,51270 | 1,95029 | 2,86762 | 2,70043 | 4/9 |

Stil sütunu önceki dokuz göreli N1, X ve Q sınırından sağlananların sayısıdır. Eğitimdeki no_loss düzeninde ise her stilde ayrı ayrı V3’e göre N1 ve N3 azalmalı, X ve Q artmalı. Ayrıca birleşik N1 ≤ 7,46, X ≥ 14,03 ve Q ≥ 1,94 olmalı. İki merkez de eğitimde bu 15 koşulu sağladı.

### V3’e göre stil farkları · değerlendirme

| Yöntem | Stil | ΔN1 | ΔN3 | ΔX | ΔQ |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hazel | Standard | +0,02717 | −0,02074 | +0,16699 | +0,13879 |
| Hazel | Natural | +0,02636 | −0,00815 | +0,09833 | +0,21667 |
| Hazel | Cinematic | −0,00152 | +0,01735 | +0,11352 | +0,17681 |
| Aspen | Standard | +0,01319 | −0,02488 | +0,13563 | +0,13875 |
| Aspen | Natural | −0,13198 | +0,08513 | −0,06487 | +0,06908 |
| Aspen | Cinematic | −0,04860 | +0,00284 | +0,01907 | +0,16424 |

### V3’e göre gerileyen bölge sayısı · değerlendirme

| Yöntem | N1 arttı | N3 arttı | X azaldı | Q azaldı | N3 ve Q azaldı |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hazel | 95 | 187 | 161 | 113 | 13 |
| Aspen | 78 | 199 | 169 | 112 | 10 |

### Renk vektörü büyürken N3 yönüne göre sapma · değerlendirme

| Yöntem | Açı tanımlı ve norm arttı | Açı kötüleşti | 1° üzeri kötüleşti | Q=N3 ve norm arttı, açı tanımlı | Q=N3 ve açı kötüleşti |
| --- | ---: | ---: | ---: | ---: | ---: |
| V3 | 927.934 | 636.298 | 331.790 | 67.067 | 65.768 |
| Ash | 260.668 | 137.938 | 73.105 | 3.376 | 3.360 |
| Beech | 268.004 | 143.644 | 90.033 | 3.408 | 3.392 |
| Hazel | 1.023.666 | 601.830 | 393.367 | 104.448 | 99.747 |
| Aspen | 983.017 | 585.538 | 402.884 | 104.677 | 99.922 |

### Renk normunda azalma ve N3 karesel hatası · değerlendirme

| Yöntem | Azalan | Azalan ve Q=N3 | RGB8 azalan | RGB8 azalan ve Q=N3 | Ortak kod² | Renk kod² |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Ash | 1.226.258 | 8.459 | 1.068.636 | 5.221 | 12,21910 | 3,89173 |
| Beech | 1.218.897 | 8.427 | 1.087.198 | 5.710 | 12,59568 | 3,90566 |
| Hazel | 1.965.538 | 81.530 | 1.610.859 | 46.400 | 12,68914 | 3,73651 |
| Aspen | 1.875.782 | 81.087 | 1.562.750 | 48.980 | 12,73408 | 3,90047 |

Değerlendirmede 3.359.232 merkez var. Q ve N3’ün üç RGB kanalında baştan eşit olduğu 256.654 merkez bu sayının içinde. Renk vektörü (R−G, B−G). Norm karşılaştırmasında tolerans 10⁻⁹ kod. Q, Y veya N3 normu bu düzeyde ya da daha düşükse açı tanımsız. Yön hatası N3 ile yapılan küçük açı, artış toleransı 10⁻⁸ derece. Vektörün büyümesi tek başına yönün korunduğunu göstermez. Renk normunun RGB8 karşılaştırmasında önce FP16, sonra en yakın tam koda yuvarlandı. Ortak hata, piksel başına ortalama kanal hatasının karesinin ortalaması. Geri kalan renk hata karesiyle toplamı N3 RMS değerinin karesine eşit.

### Özgün çift · yarı güven · değerlendirme

| Yöntem | Sapma | Renk değişimi | Ayrıntı değişimi | Y−N1 | Y−N3 | Y−X | Y−Q | Y−Q′ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,00000 / 0,00000 | 0,00000 / 0,00000 | 0,00000 / 0,00000 | 7,61032 / 7,61032 | 4,05875 / 4,05875 | 14,34115 / 14,34115 | 1,82660 / 1,82660 | 1,82660 / 1,82660 |
| Ash | 2,33412 / 2,56917 | 1,20843 / 1,57310 | 2,01193 / 2,21411 | 8,39962 / 8,26581 | 4,73769 / 4,15569 | 15,47160 / 14,41328 | 3,48062 / 3,08561 | 3,48062 / 3,08561 |
| Beech | 2,24256 / 2,64333 | 1,17434 / 1,61284 | 1,93246 / 2,27619 | 8,36352 / 8,22913 | 4,77384 / 4,15104 | 15,44423 / 14,39462 | 3,47189 / 3,03859 | 3,47189 / 3,03859 |
| Hazel | 2,42348 / 2,56281 | 1,22602 / 1,53172 | 1,99809 / 2,25283 | 8,43141 / 8,18217 | 4,78594 / 4,16639 | 15,51825 / 14,36237 | 3,51550 / 2,96928 | 3,51550 / 2,96928 |
| Aspen | 2,45971 / 2,45309 | 1,23101 / 1,53327 | 2,09021 / 2,15733 | 8,31522 / 8,15030 | 4,81564 / 4,19710 | 15,40312 / 14,32572 | 3,42961 / 2,96500 | 3,42961 / 2,96500 |

### Eksiltilmiş çift · yarı güven · değerlendirme

| Yöntem | Sapma | Renk değişimi | Ayrıntı değişimi | Y−N1 | Y−N3 | Y−X | Y−Q | Y−Q′ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,10638 / 2,48610 | 1,88742 / 2,39485 | 1,53898 / 1,16822 | 6,67832 / 6,61488 | 5,06942 / 5,36114 | 13,77399 / 12,61142 | 1,81072 / 2,31475 | 1,69967 / 1,83011 |
| Ash | 2,60006 / 3,35554 | 1,88023 / 3,08830 | 2,19678 / 2,31108 | 8,02511 / 7,70367 | 5,14337 / 4,98236 | 15,16437 / 13,44368 | 3,48693 / 3,24675 | 3,20532 / 2,87870 |
| Beech | 2,50312 / 3,42757 | 1,79718 / 3,15609 | 2,12061 / 2,37194 | 7,98441 / 7,65769 | 5,18249 / 4,96832 | 15,12626 / 13,41884 | 3,48292 / 3,18323 | 3,17072 / 2,83215 |
| Hazel | 2,69936 / 3,31390 | 2,00074 / 3,01609 | 2,18130 / 2,33463 | 8,05740 / 7,59672 | 5,22374 / 4,97675 | 15,21466 / 13,38758 | 3,55347 / 3,10139 | 3,23537 / 2,76906 |
| Aspen | 2,76148 / 3,19753 | 2,01347 / 3,00329 | 2,28691 / 2,23747 | 7,99677 / 7,56996 | 5,23335 / 4,99482 | 15,14947 / 13,36034 | 3,51258 / 3,09452 | 3,18110 / 2,75660 |

### Eksiltilmiş çift · bölgelere göre değerlendirme

| Yöntem | En büyük sapma | Ash’e göre sapma arttı | Ash’e göre N3 arttı | Beech’e göre sapma arttı | Beech’e göre N3 arttı |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hazel | 8,90330 / 11,74856 | 131 / 189 | 204 / 119 | 172 / 146 | 191 / 130 |
| Aspen | 9,27167 / 11,30261 | 152 / 153 | 204 / 119 | 184 / 117 | 188 / 124 |

### Eksiltilmiş çiftte sapma · stil karşılaştırması

| Yöntem | Eğitim | Standard | Natural | Cinematic |
| --- | ---: | ---: | ---: | ---: |
| V3 | 2,08565 / 2,42241 | 2,38157 / 2,53902 | 1,99330 / 2,25405 | 1,91452 / 2,64853 |
| Ash | 2,51189 / 3,23983 | 2,92907 / 3,66934 | 2,24251 / 2,87541 | 2,58317 / 3,47086 |
| Beech | 2,42235 / 3,30816 | 2,81842 / 3,75456 | 2,16168 / 2,93620 | 2,48606 / 3,53930 |
| Hazel | 2,63350 / 3,18585 | 3,06712 / 3,55406 | 2,26876 / 2,88637 | 2,70280 / 3,46171 |
| Aspen | 2,65535 / 3,10427 | 3,17181 / 3,43271 | 2,29464 / 2,81863 | 2,74800 / 3,30823 |

Sapma, her yöntemin kendi tam güvenli özgün çıktısına göre ölçülüyor. En büyük sapma tek bir bölgenin en büyük RMS değeri. Boşluk b = 0,5 ve açılma ağırlığı n = 0. Eksiltilmiş girişlerde a = P−X ve d = Q−P alındı. Slot 0 için P′ = kırp(X+a), Q′ = kırp(P′+0,5d+0,3a). Slot 1 için P′ = kırp(X+0,5a+0,3d), Q′ = kırp(P′+d). Q′ gözlenen, Q özgün ara görüntü. Geçmiş geçersiz ve model yalnız gözlenen çifti alıyor.

### Açılma ağırlığı etkin · değerlendirme

| Girdi | Yöntem | Çift farkı | Renk farkı | 8 bit değişen piksel | Y−N1 | Y−N3 | N1 gerileyen | N3 gerileyen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Geçerli geçmiş | Holly | 0,00000 / 0,00000 | 0,00000 / 0,00000 | 0 / 0 | 7,62818 / 7,62818 | 4,05286 / 4,05286 | 0 / 0 | 0 / 0 |
| Geçerli geçmiş | Rowan | 0,00000 / 0,00000 | 0,00000 / 0,00000 | 0 / 0 | 7,55611 / 7,55611 | 4,07855 / 4,07855 | 0 / 0 | 0 / 0 |
| İlk kare | Holly | 1,01968 / 0,73938 | 0,40430 / 0,21527 | 1.545.283 / 861.663 | 7,93794 / 7,88420 | 4,15691 / 3,86358 | 272 / 285 | 201 / 10 |
| İlk kare | Rowan | 1,08421 / 0,68147 | 0,41033 / 0,21674 | 1.523.362 / 851.363 | 7,86183 / 7,79633 | 4,17625 / 3,90257 | 269 / 284 | 194 / 6 |
| Eksiltilmiş | Holly | 0,09543 / 0,05738 | 0,11262 / 0,06568 | 421.252 / 185.930 | 8,10956 / 7,62415 | 5,25460 / 4,98278 | 288 / 288 | 282 / 252 |
| Eksiltilmiş | Rowan | 0,09570 / 0,05860 | 0,11437 / 0,06604 | 423.526 / 193.195 | 8,04884 / 7,59869 | 5,26380 / 5,00047 | 288 / 288 | 281 / 249 |

Geçerli geçmişte önceki katkı gözlenen katkıya eşit. İlk karede özgün çift korunuyor, geçmiş geçersiz. Bu iki durumda n = 1 ve b = 0. Eksiltilmiş çiftte n = b = 0,5, geçmiş geçersiz. Çift farkı ve bölgesel gerilemeler aynı durumda Holly için Hazel’e, Rowan için Aspen’e göre. 8 bit fark sayımında üç kanaldan herhangi birinin doğrudan en yakın koda yuvarlanmış değeri değişmeli. N1 ve N3 bölgesel gerilemelerinde hata karesi artışı 10⁻⁹ kod² değerini aşmalı.

## Yöntem ve denetimler

[Ön kayıt](BOUGH-PLAN.md), [CPU modeli](boughmodel.py) ve [seçilen katsayılar](boughplan.py) 634448d sürümünde sabitlendi. Hazel ve Holly [slope/12](evidence/boughfit.json), Aspen ve Rowan [broad](BRANCHFIT.md) kullanıyor. P−X artışının her kanalına altı parçalı eğri uygulanıyor, ortalama çıkarılıp ortak parlaklık ekleniyor. Holly ve Rowan yalnız geçersiz geçmiş ve pozitif açılma ağırlığında eksik katkıya ek düzeltme yapabiliyor. CPU ölçümü Vulkan hattındaki duvar düzeltmesini ve hareketli görüntü davranışını kapsamıyor.

Önceki [Glade](GLADEENERGY.md) ile aynı dokuz Witcher JPEG’inin SHA-256 özetleri doğrulandı. Üç stil aynı sahneye ait. Sıfırdan başlayan satır i ve sütun j için (2i+j) mod 4 = 0 eğitim, kalan fazlar değerlendirme. Her bölgenin içteki 108 × 108 pikseli kullanıldı. V3 komşulara erişebilmesi için tam görüntüde yeniden hesaplandı. V3 çıktısı ve NVIDIA hedefleri adaylara verilmedi. Aynı bölgeler önceki serilerde de ölçüldüğünden bu karşılaştırma başka sahnelere aktarımı göstermiyor.

[Sayısal kayıt](evidence/energy_bough.json) tam güvende önceki 53 yöntemi, ana beş koşulda önceki 27 yöntemi aynen korudu. V3, Ash, Birch, Beech ve Maple yeniden hesaplandı. Üç stildeki 48 eğitim karşılaştırmasında en büyük mutlak fark 1,78 × 10⁻¹⁵ kod. Aspen ve Rowan için Q=N3 renk azalışı sayıları hem sürekli hem saklanan çıktıda eğitim kaydıyla birebir eşleşti. Yeni alanlar bough_fit_delta, paired_bough, parts_bough, colour_bough, angle_bough ve surface_bough. Önceki serilerin aynı tür alanları korunuyor.

Dokuz sentetik test geçti. Çevrimdışı doğrulayıcı bellekte tek tek bozulan 12 değeri reddetti. `jointaudit.pictures` ile [sabit görüntü](evidence/stills_bough.json) ve [malzeme](evidence/material_bough.json) ölçümlerinde kullanılan N1 ve N3 uzaklıklarının tutarlılığı doğrulandı.

Odak dizinindeki [sentetik testler](test_boughenergy.py), [ölçüm](boughenergy.py) ve çevrimdışı kayıt denetimi sırasıyla aşağıdaki komutlarla çalıştırılır.

```bash
source /workspace/scratch/env.sh
taskset -c 1 python3 -B test_boughenergy.py
taskset -c 1 python3 -B boughenergy.py /workspace/scratch/data
taskset -c 1 python3 -B boughenergy.py
```
