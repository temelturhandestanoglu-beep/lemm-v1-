# 19. seri ön tanısı · Çizgide renk kodu seçimi

**Saklama değişikliği dört karşılaştırmada da olay sayısını düşürdü, ancak her birinde yeni olaylar doğdu.** V3 sabitken Flint’in eş parlaklık farkındaki aşım sayısı 46’dan 24’e, Jasper’ınki 74’ten 16’ya düştü. Boş duvarla karşılaştırmada her ikisinde de 20 aşım kaldı. Jasper’ın üç kodluk dört adımı iki koda indi. Saklama sonrasında sabit V3 maskesinde en yüksek adım tüm gruplarda iki koddur.

Yalnız **3,00 için işlemci tanısı** yapıldı. [Flint ve Jasper](LOCK-PLAN.md) aynı kaldı. `flint_cell` ve `jasper_cell` etiketleri bu iki çıktının [saklama işleminden](cell.py) geçtiğini gösterir. Bu deney yeni bir aday veya donanım sonucu değildir.

## Aynı gözlemlerde kaybolan ve yeni oluşan adımlar

| Grup | Temel | Önce | Gitti | Kaldı | Yeni | Sonra | Azaldı | Arttı |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| hue | flint | 46 | 42 | 4 | 20 | 24 | 0 | 0 |
| hue | jasper | 74 | 66 | 8 | 8 | 16 | 4 | 0 |
| empty | flint | 52 | 36 | 16 | 4 | 20 | 0 | 0 |
| empty | jasper | 56 | 44 | 12 | 8 | 20 | 0 | 0 |

Sütunlar, V3 sabitken en büyük mutlak R−G veya B−G adımı bir kodu aşan gözlemleri sayar. Gitti önceki aşımı giderenleri, kaldı her iki yolda da eşiği geçenleri, yeni yalnız saklama sonrasında eşiği geçenleri gösterir. Azaldı ve arttı yalnız iki yolda da eşiği geçen adımların büyüklüğünü karşılaştırır. Satır başına önceki sayı giden ve kalanların toplamı, sonraki sayı kalan ve yeni olanların toplamıdır.

İlk tabloda gerçek gözlem zinciri **FP16 → RGB8**. `hue` 18.432 adımda eş parlaklıktaki iki renkli çizgi arasındaki farktır. `empty` her çizginin aynı boş duvarla farkını 36.864 adımda ölçer. Bunların sırasıyla 11.932 ve 24.738’inde V3’ün yuvarlanmış renk farkı sabittir. Aynı çizgi, konum ve ardışık kare için eşleştirme yapıldı. İncelenen koordinatın üzerinden çizgi geçmez.

| Grup | Temel | Önce | Gitti | Kaldı | Yeni | Sonra | Azaldı | Arttı |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| hue | flint | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| hue | jasper | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| empty | flint | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| empty | jasper | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

İkinci tablo doğrudan ham değerleri karşılaştırır. V3’ün ham farkının sabit kaldığı 11.284 eş parlaklık ve 22.560 boş duvar adımında iki yöntemde de saklama öncesinde ve sonrasında eşiği aşan olay yoktur. Burada V3’ün ham adımı sıfır olan alt küme kullanılır. Ham ve yuvarlanmış maskeler farklıdır. İki tablonun sayıları birbirinden çıkarılmamalıdır.

## Altı eski çıktı ve yeni saklama deneyi

| Grup | Yol | Adım RMS | Kötü | Tepe | Sabit >1 | Sabit >2 | Sabit tepe | Renk RMS | Kuyruk |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| hue | V3 | 2,52642 | 0 | 19,00000 | 0 | 0 | 0,00000 | 2,88376 | 0,32114 |
| hue | shield | 2,03565 | 0 | 21,00000 | 196 | 86 | 7,00000 | 2,19192 | 0,20770 |
| hue | flint | 2,42584 | 56 | 18,00000 | 46 | 0 | 2,00000 | 2,76643 | 0,26239 |
| hue | slate | 2,42646 | 56 | 18,00000 | 48 | 0 | 2,00000 | 2,76725 | 0,25869 |
| hue | jasper | 2,69414 | 158 | 19,00000 | 74 | 4 | 3,00000 | 3,05659 | 0,31255 |
| hue | chert | 2,69577 | 158 | 19,00000 | 78 | 4 | 3,00000 | 3,05704 | 0,31294 |
| hue | flint_cell | 2,42460 | 60 | 17,00000 | 24 | 0 | 2,00000 | 2,77001 | 0,27940 |
| hue | jasper_cell | 2,64394 | 132 | 19,00000 | 16 | 0 | 2,00000 | 3,02337 | 0,30550 |
| empty | V3 | 1,55200 | 0 | 16,00000 | 0 | 0 | 0,00000 | 1,78831 | 0,23422 |
| empty | shield | 1,30451 | 0 | 18,00000 | 260 | 78 | 5,00000 | 1,39750 | 0,17907 |
| empty | flint | 1,49471 | 68 | 16,00000 | 52 | 0 | 2,00000 | 1,72142 | 0,19903 |
| empty | slate | 1,49512 | 68 | 16,00000 | 52 | 0 | 2,00000 | 1,72175 | 0,19643 |
| empty | jasper | 1,63578 | 150 | 17,00000 | 56 | 0 | 2,00000 | 1,87556 | 0,22403 |
| empty | chert | 1,63677 | 150 | 17,00000 | 56 | 0 | 2,00000 | 1,87559 | 0,22436 |
| empty | flint_cell | 1,48558 | 48 | 15,00000 | 20 | 0 | 2,00000 | 1,71151 | 0,20058 |
| empty | jasper_cell | 1,61297 | 128 | 17,00000 | 20 | 0 | 2,00000 | 1,86065 | 0,21535 |

| Grup | Yol | Adım RMS | Kötü | Tepe | Sabit >1 | Sabit >2 | Sabit tepe | Renk RMS | Kuyruk |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| hue | V3 | 2,48578 | 0 | 18,24615 | 0 | 0 | 0,00000 | 2,86375 | 0,28356 |
| hue | shield | 1,98932 | 0 | 20,86488 | 124 | 52 | 6,07173 | 2,16863 | 0,13852 |
| hue | flint | 2,40525 | 84 | 16,38694 | 0 | 0 | 0,00000 | 2,75924 | 0,23546 |
| hue | slate | 2,40539 | 84 | 16,43255 | 0 | 0 | 0,00000 | 2,75935 | 0,23472 |
| hue | jasper | 2,64421 | 168 | 18,04672 | 0 | 0 | 0,00000 | 3,03311 | 0,25732 |
| hue | chert | 2,64407 | 168 | 18,04672 | 0 | 0 | 0,00000 | 3,03300 | 0,25706 |
| hue | flint_cell | 2,41312 | 94 | 16,55404 | 0 | 0 | 0,00000 | 2,76389 | 0,24623 |
| hue | jasper_cell | 2,64334 | 156 | 18,29649 | 0 | 0 | 0,00000 | 3,03157 | 0,26435 |
| empty | V3 | 1,51256 | 0 | 15,78054 | 0 | 0 | 0,00000 | 1,75715 | 0,18131 |
| empty | shield | 1,24921 | 0 | 18,31569 | 144 | 60 | 3,97656 | 1,35672 | 0,11333 |
| empty | flint | 1,46124 | 80 | 14,90762 | 0 | 0 | 0,00000 | 1,69354 | 0,15357 |
| empty | slate | 1,46153 | 76 | 14,96756 | 0 | 0 | 0,00000 | 1,69377 | 0,15350 |
| empty | jasper | 1,59879 | 164 | 16,53629 | 0 | 0 | 0,00000 | 1,85282 | 0,16757 |
| empty | chert | 1,59868 | 164 | 16,58372 | 0 | 0 | 0,00000 | 1,85244 | 0,16722 |
| empty | flint_cell | 1,46665 | 76 | 14,83461 | 0 | 0 | 0,00000 | 1,69652 | 0,16325 |
| empty | jasper_cell | 1,60298 | 170 | 16,53629 | 0 | 0 | 0,00000 | 1,85572 | 0,17516 |

Üstte FP16 → RGB8, altta ham sonuçlar var. Adım RMS iki renk farkındaki ardışık değişimin kareli ortalamasının kareköküdür. Koşullar eşit ağırlıkla ortalanır. Kötü sütunu adım RMS’nin V3’ü geçtiği koşul sayısıdır. Tepe bütün adımların en büyüğü, sabit tepe V3 sabitken bir kodu aşanların en büyüğüdür. Renk RMS renk farkının kendisini, kuyruk ise çizgi temasından 3–6 kare sonrasını ölçer.

Flint’in eş parlaklık farkında ortalama adım RMS 2,42584’ten 2,42460’a indiği halde V3’ten kötü koşul sayısı 56’dan 60’a çıktı. Flint’in özgün haline göre 94 koşul iyileşti, 86’sı kötüleşti ve 12’si eşit kaldı. Aynı karşılaştırmada Jasper için 134 iyileşme ve 58 gerileme var. Boş duvarda Flint 120 koşulda iyileşti, 56’sında geriledi. Jasper 132 koşulda iyileşti, 58’inde geriledi.

## Yerel örnekler

Örneğin yatay `near17` çiftinde kenar, yan −1, yön −1, geniş vekil ve faz 1 ile 10. karedeki (7, 31) merkezinde Jasper’ın ilk renk ve boş duvar arasındaki adımı 0’dan 2’ye çıktı. V3’ün adımı 0, Shield’ınki 1 koddu.

| Grup | Temel | Olay | Koşul | Fark | Kare | x, y | V3 | Shield | Önce | Sonra |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| hue | flint | removed | `filament/normal/inside/-1/1/wide/0` | hue | 25 | 9, 27 | 0 | 3 | 2 | 1 |
| hue | flint | kept | `filament/normal/edge/-1/-1/fine/0` | hue | 29 | 59, 17 | 0 | 1 | 2 | 2 |
| hue | flint | introduced | `filament/normal/edge/-1/1/wide/0` | hue | 19 | 19, 21 | 0 | 1 | 1 | 2 |
| hue | flint | growth | `filament/normal/inside/-1/1/wide/0` | hue | 17 | 9, 18 | 5 | 1 | 3 | 6 |
| hue | flint | after_peak | `oblique/normal/inside/-1/1/fine/0` | hue | 10 | 12, 9 | 16 | 16 | 16 | 17 |
| hue | jasper | removed | `filament/normal/inside/-1/1/wide/0` | hue | 19 | 9, 18 | 0 | 0 | 2 | 1 |
| hue | jasper | kept | `transverse/normal/inside/-1/-1/wide/0/near17` | hue | 9 | 11, 26 | 0 | 0 | 2 | 2 |
| hue | jasper | introduced | `filament/normal/edge/-1/-1/fine/0` | hue | 29 | 59, 17 | 0 | 1 | 1 | 2 |
| hue | jasper | growth | `transverse/normal/inside/-1/-1/fine/0/bright146` | hue | 8 | 78, 26 | 15 | 12 | 15 | 18 |
| hue | jasper | after_peak | `oblique/normal/inside/-1/1/fine/0` | hue | 14 | 8, 13 | 16 | 19 | 18 | 19 |
| empty | flint | removed | `filament/normal/inside/-1/-1/wide/0` | cold | 19 | 49, 23 | 0 | 1 | 2 | 1 |
| empty | flint | kept | `filament/normal/inside/-1/1/wide/0` | cold | 11 | 9, 12 | 0 | 1 | 2 | 2 |
| empty | flint | introduced | `filament/normal/inside/-1/1/wide/0` | cold | 31 | 9, 31 | 0 | 1 | 1 | 2 |
| empty | flint | growth | `filament/normal/inside/-1/-1/wide/0` | hot | 15 | 49, 26 | 3 | 2 | 2 | 4 |
| empty | flint | after_peak | `oblique/normal/edge/-1/-1/fine/0` | hot | 14 | 35, 31 | 15 | 14 | 16 | 15 |
| empty | jasper | removed | `filament/normal/inside/-1/1/wide/0` | cold | 11 | 9, 14 | 0 | 1 | 2 | 1 |
| empty | jasper | kept | `filament/normal/inside/-1/1/wide/0` | cold | 11 | 9, 12 | 0 | 1 | 2 | 2 |
| empty | jasper | introduced | `transverse/normal/edge/-1/-1/wide/1/near17` | hot | 10 | 7, 31 | 0 | 1 | 0 | 2 |
| empty | jasper | growth | `filament/normal/inside/-1/-1/wide/0` | hot | 14 | 49, 27 | 3 | 2 | 2 | 4 |
| empty | jasper | after_peak | `oblique/normal/edge/-1/1/fine/0` | hot | 14 | 30, 13 | 15 | 15 | 17 | 17 |

İlk üç etiket giden (`removed`), kalan (`kept`) ve yeni (`introduced`) olayları ayırır. Her grup için en yüksek büyüklükteki bir örnek seçildi. Grup boşsa satır yoktur. `growth`, V3 sabitliği aranmadan en büyük artışın konumunu gösterir. `after_peak` tüm adımlarda saklama sonrasındaki tepedir. İlk eşit tepe korunur. `hot` ve `cold`, çiftin ilk ve ikinci renginin boş duvardan farkıdır. Kare, geçişin bittiği kareyi gösterir. Koordinatlar sıfırdan başlayan x, y sırasındadır.

Koşul sırası geometri, normal geçiş, iç veya kenar bölgesi, yan, hareket yönü, ağ vekili, faz ve yatay çizgide renk çifti adıdır.

| Bölge | Koşul | Hue Flint | Hue Jasper | Empty Flint | Empty Jasper |
| --- | ---: | ---: | ---: | ---: | ---: |
| filament/normal/inside | 16 | 6 → 0 | 2 → 0 | 28 → 12 | 20 → 12 |
| filament/normal/edge | 16 | 12 → 8 | 18 → 4 | 4 → 0 | 8 → 0 |
| transverse/normal/inside | 64 | 8 → 4 | 16 → 4 | 4 → 0 | 20 → 0 |
| transverse/normal/edge | 64 | 20 → 8 | 34 → 4 | 12 → 8 | 4 → 8 |
| oblique/normal/inside | 16 | 0 → 4 | 4 → 4 | 0 → 0 | 4 → 0 |
| oblique/normal/edge | 16 | 0 → 0 | 0 → 0 | 4 → 0 | 0 → 0 |

## Hesap ve doğrulama

[Betik](celllines.py) önce `lockmodel.batch(t)` ile özgün renkleri üretir. Yasal kutunun merkezi Q = kırp(t[2], 0, 1) değeridir. Her iki model için `cell.store(Q, y)` işlemi FP64 girdi alır. Sonucun FP64 renk değeri özgün [çizgi gözlemcisine](../omuz/filament.py) gider. Hedef baytlar doğrudan puanlanmaz. Her çağrıda FP64 çıkışın dışarıdan FP16 ve ardından RGB8’e çevrilmesiyle bu baytların birebir elde edildiği doğrulandı. İşlem geçmiş katkıları değiştirmez. V3 bütün adaylar döndükten sonra hesaplanır.

Dikey çizgi 32, yatay 128, çapraz 32 normal koşul içerir. Özgün sürücüler yalıtılmış izleri de içeride kurar. Bu kayıt yalnız 192 normal koşulu puanlar. [Önceki kayıt](evidence/lines_lock.json) ile altı özgün yöntemin bütün grup ve altı bölge ölçüleri iki kodlamada da eşitlik kullanılarak denetlendi. Her koşuldaki V3 ve Shield ayrıca Eksen’in önceki kayıtlarına karşı özgün 10⁻¹⁰ toleransla doğrulandı. Eşikler ve dış gözlem hattı değişmedi.

[Ham kayıt](evidence/celllines.json) her bir karşılaştırmada eşiği önce veya sonra aşan bütün FP16 → RGB8 olaylarını saklar. Her olayın `display` ve `raw` alanlarındaki iki işaretli kanal adımı sırasıyla V3, Shield, özgün çıktı ve saklama sonrası çıktıyı içerir. [Testler](test_celllines.py) olay sayılarını, ham eşleşmeleri, kareleri, koordinatları ve tabloları denetler.

```sh
taskset -c 1 python3 -B test_celllines.py
taskset -c 1 python3 -B celllines.py --check
```

İkinci komut tüm ölçümü dosyaya yazmadan tekrarlar. Yeni kayıt için `--check` kaldırılır. Kayıt SHA-256 özeti `2422b24e7e90a9c797890df1915914045168ae5d5e13a6bc41a64708ca61f168`.
