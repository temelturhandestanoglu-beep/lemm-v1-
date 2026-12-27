# Bandfield · Temiz üç geçişte yansıma karşılaştırması

## İlk çalışmadan önce belirlenen plan

686189c ile sabitlenen `zero` ve `low` son ağırlıkları, [Heldfield](HELDFIELD-PLAN.md) yöntemleriyle tam güvende, faz 0’da ve hareket olmadan karşılaştırılacak. Daha önceki 72 koşulun 10 yönteminin tamamı kayıtla birebir doğrulanacak. Yeni 72 hibrit koşul ayrı raporlanacak. Hiçbir iki küme birleştirilmeyecek. Katsayı, eşik veya koşul seçimi ve ölçüm kabulü yapılmayacak.

Yeni görüntüler üç desenden oluşacak. Koyu taşta ince kıvrımlı derzler (`slate`), renkli eğri dokuma şeritleri (`loom`) ve parlak yüzeyde koyu dairesel oyma ile dar yansımalar (`enamel`). Her dönüşüm ailesinde altı parametre kümesi, her kümede üç ayrı başlangıç görüntüsü olacak.

| Aile | PCG64 tabanı | Aynı işlemde birleşen etkiler |
| --- | ---: | --- |
| split | 112037000 | Eğik yumuşak ışık sınırı, sıcak ve soğuk renk dengesi, parlaklığa bağlı pozlama |
| film | 126341000 | Diğer kanallara bağlı renkli soğurma ve doğrusal olmayan geçirgenlik |
| engrave | 143819000 | Köşegen komşuların alt ve üst değerlerinden yerel kabartma ve renk karşıtlığı |
| scatter | 157633000 | En aydınlık köşegen komşudan renkli ışık ve yüzeyin seçici soğurması |

Dönüşüm tohumu taban + i, görüntü tohumu taban + 500 + 5i + j olacak. i = 0,…,5 ve j sırasıyla taş, dokuma ve oyma için 0, 1, 2. Her X görüntüsü 64×64 RGB ve FP64. Aynı T, değişmeyen parametrelerle üç defa uygulanacak. P = T(X), Q = T(P), R = T(Q). Komşular her geçişte yeniden hesaplanacak. Ara nicemleme veya gürültü uygulanmayacak. Adaylar yalnız X, P, Q kullanacak.

`orbitband.design` düzleştirilmiş X, P ve Q alacak. `orbitband.output` ile elde edilen RGB düzeltmesi `rgbprojection.protect` sonrası Q’ya eklenecek. Ağırlıklar `evidence/orbitband.json` son satırlarından alınacak. Dosyanın SHA-256 özeti `933de7dfd6ef270664c31943d371a0ce7941700acce1b7da6adad5fe12edacbe`. Eski kayıt özeti `7a22685cfb7f75d3434f704fa8297a0304843639d30200514da5b0206a01e231`.

İki kümede de aynı 56×56 iç alanda ve aynı [ölçümle](fieldscore.py) sürekli değer, FP16 ve FP16 → RGB8 ayrı değerlendirilecek. Y, R ve Q aynı biçime dönüştürülecek. RGB RMS, mutlak hata ortalaması, parlaklık hatasının yatay ve dikey fark RMS’i, en kötü koşul, kanal tepesi ve konumu saklanacak. Y−Q ile R−Q arasındaki yön iki norm da 10⁻⁹ kodu aşınca tanımlı. Ters, tanımlı, sıfır hedef ve etkin hedefte sıfır çıktı sayılarıyla ortalama kosinüs raporlanacak. V3, Olive, Plum, guard.turn ve zero karşısında koşul başına gerilemeler 10⁻¹⁰ karşılaştırma payıyla sayılacak. Koşullar eşit ağırlıklı. RMS için karelerin ortalaması kullanılacak. Bunlar sentetik temiz çift ölçüleridir. Cihaz hızını veya hareketli görüntüdeki kaliteyi belirlemez.

## Ölçümler

[Betik](bandfield.py) ve [denetimler](test_bandfield.py) aynı 72 eski koşulu ve ayrı 72 yeni koşulu kullanır. [Kayıtta](evidence/bandfield.json) `heldfield` ve `hybrid` altında tüm koşulların girdileri, sonuçları ve grup özetleri vardır. Eski 72 koşulun dört ham kare özeti ile on yöntemin üç saklama biçimindeki 2.160 sonuç satırı birebir eşleşti.

**Her iki kümede de toplam RGB RMS değeri V3’e göre düştü. Koşulların çoğunda ise yükseldi.** Önceki 72 koşulun 30’unda iki yöntem de V3’ü iyileştirdi, 40’ında geriledi, ikisinde eşit kaldı. `ambient/2/edges` koşulunda V3’ün 15,0920 kodluk RMS hatası zero ile 9,1073’e, low ile 9,0836’ya indi. `bounce/5/edges` koşulunda ikisi de 1,8784’ten 3,3240’a çıktı.

**Yeni hibrit sahnelerde** zero ve low sırasıyla 45 ve 46 koşulda V3’ten daha yüksek RGB RMS hatası verdi. En büyük düzelme `scatter/3/enamel` koşulunda 8,2493’ten 3,8825 ve 3,8753’e, en büyük gerileme `engrave/5/loom` koşulunda 6,0694’ten 7,8722 ve 7,9857’ye gerçekleşti. İki yöntem de parlak oyma grubunda daha düşük, taş ve dokuma gruplarında daha yüksek RMS verdi. Toplam mutlak hata ortalaması V3’ün üzerinde kaldı.

**Yön karşılaştırmasında** yeni kümede V3 160.878 tanımlı noktada 15 ters yön üretirken zero 174.797 noktada 12.390, low 173.762 noktada 12.303 ters yön üretti. V3 etkin hedefte 44.329 kez sıfır çıktı verdi. Aynı sayı zero için 30.410, low için 31.445. Bu yüzden tanımlı toplam, sessiz noktalar ve ters yön sayısı birlikte okunmalı.

**Low ile zero karşılaştırması** önceki kümede 31 düşük, 22 yüksek ve 19 eşit RMS koşulu, yeni kümede 31 düşük, 32 yüksek ve 9 eşit RMS koşulu verdi. Her iki kümenin toplam RMS’i low ile biraz daha yüksek. Her iki çözümün katsayıları ayrı öğrenildiği için farkı yalnız tek bir yansıma katsayısına yüklemek mümkün değildir. Bu sonuçlar yöntem seçimi veya kabul oluşturmaz.

### Tekrar

```sh
source /workspace/scratch/env.sh
taskset -c 3 python3 -B bandfield.py --check
taskset -c 3 python3 -B test_bandfield.py -v
taskset -c 3 python3 -B test_bandfield.py --report
```

`--rerun` kaydı yeniden yazar. `--check` yeniden ölçüp dosyayla birebir karşılaştırır. İlk üretim 14,0 saniye sürdü. Deney öncesindeki plan SHA-256 değeri `7dcd50c844ff6f9d800e4c1cbaf6a68c250f6f3d0dd5c4fdf75acb562a241186`, kayıt özeti `eafa59ef805fa1803efced86197bc957e7fd2fa5e17e76a752e8401b282aed3f`.

İlk iki RMS sütunu dışındaki değerler FP16 → RGB8 hattına aittir. Her kümede ikinci tablo, satırdaki yöntemin karşılaştırma yönteminden kötü olduğu koşul sayısını, üçüncü tablo ise grup RMS’ini verir. Tepe adresinde satır ve sütun kırpılmış 56×56 alanın içindedir. İlk satır, ilk sütun ve kırmızı kanal sıfırdır. Tam görüntü koordinatı için satıra ve sütuna dörder eklenir.

### Önceki Heldfield

| Yöntem | Sürekli RMS | FP16 RMS | RGB8 RMS | MAE | Ayrıntı | Ters | Tanımlı | Sessiz | Kosinüs | Tepe |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 4,6570 | 4,6576 | 4,6620 | 2,3749 | 2,9767 | 79 | 121243 | 48551 | 0,9427 | 39,0000 |
| olive | 4,6581 | 4,6586 | 4,6712 | 2,5905 | 2,1787 | 18608 | 148369 | 21425 | 0,5768 | 38,0000 |
| plum | 4,6593 | 4,6601 | 4,6718 | 2,5582 | 2,2212 | 21909 | 142790 | 27004 | 0,5278 | 43,0000 |
| guard.turn | 4,3746 | 4,3750 | 4,3814 | 2,4603 | 2,4082 | 9711 | 143957 | 25837 | 0,7075 | 33,0000 |
| zero | 4,0892 | 4,0898 | 4,1028 | 2,3338 | 2,2587 | 4248 | 137297 | 32497 | 0,7547 | 29,0000 |
| low | 4,0912 | 4,0914 | 4,1061 | 2,3258 | 2,2300 | 3887 | 137393 | 32401 | 0,7591 | 29,0000 |

| Yöntem | Karşılaştırma | RMS | MAE | Ayrıntı | Ters |
| --- | --- | ---: | ---: | ---: | ---: |
| zero | V3 | 40 | 48 | 32 | 29 |
| zero | olive | 24 | 25 | 33 | 7 |
| zero | plum | 23 | 25 | 30 | 4 |
| zero | guard.turn | 24 | 34 | 24 | 15 |
| low | V3 | 40 | 47 | 30 | 30 |
| low | olive | 24 | 25 | 31 | 7 |
| low | plum | 23 | 24 | 29 | 4 |
| low | guard.turn | 24 | 32 | 23 | 15 |
| low | zero | 22 | 19 | 18 | 3 |

| Grup | V3 | olive | plum | guard.turn | zero | low |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ambient | 7,4465 | 7,2098 | 7,3509 | 6,7290 | 6,4507 | 6,4577 |
| focus | 3,6418 | 3,0234 | 3,0468 | 3,1535 | 3,0059 | 2,9992 |
| flare | 4,0320 | 3,9947 | 3,8745 | 4,1324 | 3,5875 | 3,5877 |
| bounce | 1,4025 | 3,1938 | 2,9952 | 2,1178 | 1,9530 | 1,9675 |
| dark | 3,3479 | 3,7458 | 3,7068 | 3,6458 | 3,2312 | 3,2474 |
| edges | 5,7927 | 6,1728 | 6,1328 | 5,4604 | 5,2564 | 5,2673 |
| dots | 4,5210 | 3,6505 | 3,7583 | 3,8055 | 3,5255 | 3,5058 |

| Yöntem | En kötü RMS koşulu | RMS | Tepe koşulu | Satır, sütun, kanal | Kod |
| --- | --- | ---: | --- | --- | ---: |
| V3 | `ambient/2/edges` | 15,0920 | `ambient/2/dots` | 55, 54, 2 | 39,0000 |
| olive | `ambient/4/edges` | 13,0052 | `ambient/1/dots` | 2, 1, 1 | 38,0000 |
| plum | `ambient/1/edges` | 14,0431 | `ambient/1/dots` | 2, 1, 1 | 43,0000 |
| guard.turn | `ambient/1/edges` | 11,3450 | `ambient/1/dots` | 2, 1, 1 | 33,0000 |
| zero | `ambient/1/edges` | 11,5960 | `ambient/1/dots` | 2, 1, 1 | 29,0000 |
| low | `ambient/1/edges` | 11,6797 | `ambient/1/dots` | 2, 1, 1 | 29,0000 |

### Yeni hibrit görüntüler

| Yöntem | Sürekli RMS | FP16 RMS | RGB8 RMS | MAE | Ayrıntı | Ters | Tanımlı | Sessiz | Kosinüs | Tepe |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 6,0857 | 6,0855 | 6,1134 | 3,5046 | 3,6552 | 15 | 160878 | 44329 | 0,9634 | 46,0000 |
| olive | 6,7150 | 6,7151 | 6,7428 | 4,1480 | 2,9292 | 37951 | 182880 | 22327 | 0,4147 | 52,0000 |
| plum | 6,7979 | 6,7980 | 6,8119 | 4,1292 | 3,1340 | 42537 | 177635 | 27572 | 0,3843 | 52,0000 |
| guard.turn | 5,8895 | 5,8900 | 5,9260 | 3,6778 | 2,8855 | 14362 | 180358 | 24849 | 0,6038 | 44,0000 |
| zero | 5,7466 | 5,7464 | 5,7804 | 3,5751 | 2,8163 | 12390 | 174797 | 30410 | 0,7005 | 42,0000 |
| low | 5,7857 | 5,7858 | 5,8181 | 3,5881 | 2,8142 | 12303 | 173762 | 31445 | 0,6950 | 42,0000 |

| Yöntem | Karşılaştırma | RMS | MAE | Ayrıntı | Ters |
| --- | --- | ---: | ---: | ---: | ---: |
| zero | V3 | 45 | 49 | 26 | 41 |
| zero | olive | 9 | 10 | 24 | 12 |
| zero | plum | 10 | 10 | 24 | 0 |
| zero | guard.turn | 23 | 23 | 23 | 18 |
| low | V3 | 46 | 50 | 26 | 42 |
| low | olive | 9 | 10 | 24 | 11 |
| low | plum | 10 | 10 | 24 | 0 |
| low | guard.turn | 24 | 24 | 24 | 18 |
| low | zero | 32 | 27 | 28 | 10 |

| Grup | V3 | olive | plum | guard.turn | zero | low |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| split | 9,6241 | 10,3258 | 10,6205 | 9,0635 | 8,9286 | 9,0176 |
| film | 3,8028 | 4,6434 | 4,3669 | 3,9749 | 3,8638 | 3,8283 |
| engrave | 4,6454 | 5,3159 | 5,4770 | 4,8856 | 4,9822 | 5,0171 |
| scatter | 4,5642 | 5,0415 | 4,8730 | 4,3192 | 3,7661 | 3,7761 |
| slate | 3,7008 | 4,0746 | 4,2178 | 3,7668 | 3,7640 | 3,7896 |
| loom | 6,6286 | 8,2945 | 8,2338 | 6,9891 | 6,8461 | 6,9112 |
| enamel | 7,3816 | 7,1410 | 7,3227 | 6,5051 | 6,2613 | 6,2791 |

| Yöntem | En kötü RMS koşulu | RMS | Tepe koşulu | Satır, sütun, kanal | Kod |
| --- | --- | ---: | --- | --- | ---: |
| V3 | `split/4/enamel` | 18,2570 | `split/4/enamel` | 50, 37, 2 | 46,0000 |
| olive | `split/4/enamel` | 16,6922 | `split/4/enamel` | 55, 42, 2 | 52,0000 |
| plum | `split/4/enamel` | 16,9514 | `split/4/enamel` | 54, 38, 2 | 52,0000 |
| guard.turn | `split/4/enamel` | 14,7785 | `split/4/enamel` | 54, 38, 2 | 44,0000 |
| zero | `split/4/enamel` | 14,1814 | `split/4/enamel` | 54, 38, 2 | 42,0000 |
| low | `split/4/enamel` | 14,3334 | `split/4/enamel` | 50, 37, 2 | 42,0000 |
