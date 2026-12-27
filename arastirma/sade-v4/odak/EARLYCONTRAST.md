# Açılan yüzeyde iki katkının ayrı etkisi

**Fresh, sekiz koşulun tamamında ortalama izi Plum’a göre azalttı. Düz duvarda üç değişiklik de zamansal RMS’yi artırdı.** Dokulu zeminde Fresh iki ağda da en düşük zamansal RMS’yi verdi. Işıkta en düşük iz, renk hatası ve dalgalanma Whole’da ölçüldü. Bu iki katkıyı birlikte geri almak dokulu zeminde iki ağda da büyük yerel hatalar üretti.

## Son gösterimde ne değişti?

[Plan](EARLYCONTRAST-PLAN.md) Plum’ın geçerli geçmişteki duvar işlemini ve 3,00 gücündeki renk hesabını sabit tuttu. Erken müdahale için grup içi pikselde `!v4_valid`, `v4_gap == 0` ve `g_new > 0` aynı anda gerekiyor. Geçmişin geçersizliğiyle sıfır boşluk aynı anda görülebiliyor. [Önceki deney](WALLCONTRAST.md) yalnız geçerli duvar yolunu değiştirmişti.

P₀ ve Q₀ duvar düzeltmesinden önceki, P ve Q sonraki iki gösterim girdisi. Δ₀ = P₀ − P ve Δ₁ = Q₀ − Q − Δ₀. İlk katkıyı geri almak P₀ ve kırpılmış Q + Δ₀, ikinci katkıyı geri almak P ve kırpılmış Q + Δ₁ verir.

- **Plum** iki katkı üzerinde erken müdahale yapmaz.
- **Fresh** güncel yuvaya ait katkıyı geri alır. Yuva 0’da ilkini, yuva 1’de ikincisini değiştirir.
- **Other** güncel olmayan katkıyı geri alır. Önceki kaydın güvenilir olması gerekmez.
- **Whole** iki katkıyı birlikte P₀ ve Q₀ değerlerine getirir.

Bunlar duvar öncesi ve sonrası görüntü çiftinin farklarıdır. Ağın iki ham çıktısını doğrudan ölçmezler. Müdahalelerden önceki ağ ve durum yazımı aynıdır.

## Eşli görüntü hatası

[Orchard](ORCHARDSURFACE.md) koşullarında elips çekildikten veya iki ışık düzeyi eşitlendikten sonra altı açık yaş karşılaştırıldı. Düz 30 ve dokulu 30 için 11.172’şer merkez, düz 60 için 4.746, ışık için 77.044 merkez var. İşaretli hata olaylı RGB8 eksi aynı yöntemin olaysız eşidir.

### İz / zamansal RMS · RGB8 kodu

İz tüm yaş ve kanallarda ortalama mutlak hata. Zamansal RMS işaretli hatanın ardışık beş değişiminin kare ortalamasının karekökü. İlk açık yaştan önceki değişim ölçülmüyor. Küçük değer daha iyi.

| Ağ ve koşul | V3 | Aspen | Plum | Fresh | Other | Whole |
|---|---:|---:|---:|---:|---:|---:|
| base düz 30 | 0,12428 / 0,19408 | 0,05399 / 0,20930 | 0,05148 / 0,18822 | 0,05045 / 0,20990 | 0,08857 / 0,28835 | 0,09238 / 0,32027 |
| base düz 60 | 0,15399 / 0,13852 | 0,04455 / 0,19547 | 0,06637 / 0,16567 | 0,06458 / 0,23310 | 0,08864 / 0,25798 | 0,08637 / 0,28553 |
| base dokulu 30 | 0,89595 / 0,60980 | 0,49317 / 0,58544 | 0,47750 / 0,58204 | 0,38758 / 0,47526 | 0,39497 / 0,49148 | 0,31912 / 0,49672 |
| base ışık | 0,91545 / 1,33713 | 0,43197 / 0,90838 | 0,40006 / 0,87965 | 0,36012 / 0,76792 | 0,36870 / 0,76508 | 0,32732 / 0,67818 |
| alt düz 30 | 0,07636 / 0,25309 | 0,06805 / 0,18882 | 0,08593 / 0,24004 | 0,07207 / 0,26016 | 0,08818 / 0,28944 | 0,08938 / 0,29957 |
| alt düz 60 | 0,05667 / 0,20415 | 0,05007 / 0,16190 | 0,12007 / 0,25880 | 0,09280 / 0,29878 | 0,11685 / 0,35409 | 0,12193 / 0,37492 |
| alt dokulu 30 | 0,72260 / 0,65703 | 0,40306 / 0,60156 | 0,40499 / 0,60140 | 0,35730 / 0,58409 | 0,37280 / 0,66026 | 0,35251 / 0,73559 |
| alt ışık | 0,68943 / 1,08839 | 0,31104 / 0,72326 | 0,29937 / 0,70002 | 0,27871 / 0,67972 | 0,26682 / 0,57743 | 0,24410 / 0,56565 |

### Renk farkı hatası · RGB8 kodu

İşaretli hatanın R−G ve B−G bileşenleri üzerinden RMS.

| Ağ ve koşul | V3 | Aspen | Plum | Fresh | Other | Whole |
|---|---:|---:|---:|---:|---:|---:|
| base düz 30 | 0,43177 | 0,31148 | 0,30817 | 0,32480 | 0,44175 | 0,47657 |
| base düz 60 | 0,48119 | 0,27075 | 0,34457 | 0,38608 | 0,43331 | 0,45528 |
| base dokulu 30 | 0,82776 | 0,69257 | 0,67880 | 0,63163 | 0,65939 | 0,62457 |
| base ışık | 1,53725 | 0,84723 | 0,76536 | 0,75899 | 0,68765 | 0,67647 |
| alt düz 30 | 0,36910 | 0,35116 | 0,35641 | 0,33767 | 0,36549 | 0,37768 |
| alt düz 60 | 0,31424 | 0,33143 | 0,42322 | 0,38030 | 0,41937 | 0,44314 |
| alt dokulu 30 | 1,11362 | 0,93131 | 0,88419 | 0,90839 | 1,03204 | 1,09215 |
| alt ışık | 1,86960 | 1,04029 | 0,93025 | 0,90735 | 0,77455 | 0,75286 |

Düz 60’ta alt ağda Fresh iz değerini 0,12007’den 0,09280’e düşürdü. Bu değer V3’ün 0,05667’sinin üzerinde kaldı. Aynı koşulda renk hatası da 0,42322’den 0,38030’a gerilese bile V3’ü yakalamadı. Alt ağdaki dokulu zeminde Fresh’in izi ve dalgalanması birlikte azalırken renk hatası Plum’ın 0,88419 değerinden 0,90839’a yükseldi.

### İlk üç açık yaşta iz

Hücrelerde birinci, ikinci ve üçüncü yaşın iz değerleri var. Kalan üç yaşta erken koşul kapalı olduğu için dört yöntem aynı sonucu verdi.

| Ağ ve koşul | Plum | Fresh | Other | Whole |
|---|---:|---:|---:|---:|
| base düz 30 | 0,08056 / 0,06140 / 0,06821 | 0,10383 / 0,03198 / 0,06821 | 0,22506 / 0,13946 / 0,06821 | 0,27253 / 0,11484 / 0,06821 |
| base düz 60 | 0,11223 / 0,10275 / 0,07796 | 0,16266 / 0,05043 / 0,06911 | 0,23486 / 0,12389 / 0,06778 | 0,27335 / 0,07824 / 0,06131 |
| base dokulu 30 | 1,16646 / 0,69489 / 0,37779 | 0,83038 / 0,49147 / 0,37779 | 0,84622 / 0,51996 / 0,37779 | 0,56847 / 0,34258 / 0,37779 |
| base ışık | 1,57578 / 0,27529 / 0,21634 | 1,33611 / 0,27529 / 0,21634 | 1,38758 / 0,27529 / 0,21634 | 1,13933 / 0,27529 / 0,21634 |
| alt düz 30 | 0,19779 / 0,09309 / 0,09652 | 0,15136 / 0,05633 / 0,09652 | 0,22055 / 0,08378 / 0,09652 | 0,22831 / 0,08321 / 0,09652 |
| alt düz 60 | 0,28403 / 0,16856 / 0,13661 | 0,22412 / 0,07543 / 0,12607 | 0,28979 / 0,15782 / 0,12228 | 0,30784 / 0,17748 / 0,11504 |
| alt dokulu 30 | 0,97189 / 0,62752 / 0,30311 | 0,78187 / 0,53142 / 0,30311 | 0,89659 / 0,50973 / 0,30311 | 0,85028 / 0,43430 / 0,30311 |
| alt ışık | 1,15048 / 0,21093 / 0,17548 | 1,02650 / 0,21093 / 0,17548 | 0,95520 / 0,21093 / 0,17548 | 0,81884 / 0,21093 / 0,17548 |

Base ağdaki düz zeminde Fresh ilk yaştaki izi iki hızda da artırdı. Altı yaş ortalamasındaki kazanç sonraki yaşlardan geldi.

## Merkez güveni ve erken geçişler

[Önceki işaretler](evidence/surface_orchard.json) aynı merkez ve yaştaki koşulu belirliyor. **Z** erken koşulda merkez güveninin tam sıfır, **P** pozitif olduğu örnekler. Bunlar `now_at(...).a` değerinden geliyor. Merkez güveninin sıfır olması komşuların da boş olduğunu veya hiçbir bilginin kullanılmadığını göstermez. **W** geçerli geçmişteki duvar koşulu. Geri kalan durumlarda sıfır güven **T**, pozitif güven **O** olarak kaydedildi.

Her ağda düz 30’da 11.172 Z ve 6.744 P, düz 60’ta 4.746 Z ve 5.284 P, dokulu 30’da 11.172 Z ve 6.492 P piksel-yaş var. Bu üç koşulda ilk açık yaşın tamamı Z. Işıkta ilk yaşta 3.888 Z ve 32.194 P var. Güveni sıfır olan diğer 12.292 merkez erken koşula girmiyor.

### İz değişimi · Z / P

Her hücre **yöntem eksi Plum** için iki grupta mutlak RGB kanal hatası toplamlarının farkını verir. Artı kayıp, eksi kazanç. Farklar normalize edilmedi.

| Ağ ve koşul | Fresh | Other | Whole |
|---|---:|---:|---:|
| base düz 30 | +780 / −986 | +4.843 / +2.616 | +6.434 / +1.791 |
| base düz 60 | +718 / −871 | +1.746 / +156 | +2.294 / −586 |
| base dokulu 30 | −11.264 / −6.818 | −10.733 / −5.863 | −20.042 / −11.808 |
| base ışık | −13.083 / −42.313 | −5.864 / −37.634 | −19.216 / −81.662 |
| alt düz 30 | −1.556 / −1.232 | +763 / −312 | +1.023 / −331 |
| alt düz 60 | −853 / −1.476 | +82 / −357 | +339 / −180 |
| alt dokulu 30 | −6.369 / −3.221 | −2.524 / −3.948 | −4.076 / −6.476 |
| alt ışık | −5.242 / −23.413 | −5.859 / −39.276 | −11.048 / −65.605 |

### Zamansal kare hata değişimi · ZP / PP / ZW / PW

Kod² cinsinden **yöntem eksi Plum** farkı. İlk iki terim erken koşulun sürmesine, son iki terim geçerli duvara dönmeye aittir. Çizgi, hiç örnek bulunmadığını gösterir. Erken koşul hiçbir yerde ilk açık yaştan sonra başlamadı. Bu nedenle 01 boş. İki yaşta da erken koşul kapalıyken (00) dört seçeneğin sonuçları eşit.

| Ağ ve koşul | Fresh | Other | Whole |
|---|---:|---:|---:|
| base düz 30 | +1.234 / — / +126 / +86 | +2.391 / — / +2.728 / +2.878 | +4.086 / — / +3.675 / +3.491 |
| base düz 60 | +1.941 / +31 / +26 / −84 | +1.809 / +288 / +132 / +555 | +2.655 / +264 / +148 / +783 |
| base dokulu 30 | −6.534 / — / −6.290 / −6.096 | −4.512 / — / −5.926 / −5.853 | −7.691 / — / −5.555 / −2.178 |
| base ışık | — / — / −64.237 / −148.489 | — / — / −42.798 / −174.966 | — / — / −86.374 / −276.326 |
| alt düz 30 | +454 / — / +654 / +578 | +935 / — / +1.542 / +1.906 | +600 / — / +2.016 / +2.767 |
| alt düz 60 | +1.135 / +134 / +36 / +282 | +1.595 / +565 / +156 / +1.842 | +1.959 / +669 / +155 / +2.456 |
| alt dokulu 30 | −712 / — / −2.970 / +243 | +7.709 / — / +4.753 / −18 | +11.343 / — / +11.555 / +7.168 |
| alt ışık | — / — / +2.016 / −34.375 | — / — / −21.691 / −159.276 | — / — / −20.922 / −175.617 |

### Aynı toplamların sonraki yaşın yuvasına göre ayrımı · yuva 0 / yuva 1

Özellikle ışıkta erken koşul yalnız ilk açık yaşta, yuva 0’da gerçekleşir. Sonraki yaşın yuvası 1 olduğundan adımın tamamı ikinci sütun değerinde görünür. Bu dağılım yuvayı kare zamanından bağımsız bir neden olarak ayırmaz.

| Ağ ve koşul | Fresh | Other | Whole |
|---|---:|---:|---:|
| base düz 30 | +1.765 / −319 | +3.690 / +4.307 | +6.635 / +4.617 |
| base düz 60 | +1.654 / +260 | +913 / +1.871 | +2.107 / +1.743 |
| base dokulu 30 | −12.152 / −6.768 | −11.422 / −4.869 | −10.625 / −4.799 |
| base ışık | 0 / −212.726 | 0 / −217.764 | 0 / −362.700 |
| alt düz 30 | +1.479 / +207 | −5 / +4.388 | +1.330 / +4.053 |
| alt düz 60 | +1.229 / +358 | +2.464 / +1.694 | +2.258 / +2.981 |
| alt dokulu 30 | −6.403 / +2.964 | +6.712 / +5.732 | +13.372 / +16.694 |
| alt ışık | 0 / −32.359 | 0 / −180.967 | 0 / −196.539 |

- **Düz 60.** Fresh’in base ağda eklediği 1.914 kod² hatanın 1.941 kod²’si ZP’de, −84 kod²’si PW’de. Alt ağda toplam +1.587 kod² artışın 1.135’i ZP’de. Kayıp iki ağda da geçerli geçmişe dönüşten önce başlıyor.
- **Doku.** Fresh alt ağda yuva 0’a geçişlerde 6.403 kod² kazandı, yuva 1’e geçişlerde 2.964 kod² kaybetti. Other ve Whole iki yuvada da ek zamansal hata üretti.
- **Işık.** Alt ağda Fresh’in ZW geçişi 2.016 kod² ekledi, PW geçişi 34.375 kod² kazandırdı. Whole her iki grupta da hata toplamını düşürdü.

## Yerel kayıplar

Her hücre V3’e göre en büyük zamansal kare hata artışını **tek piksel / 5 × 5 pencere** biçiminde, kod² cinsinden verir. Pencerelerde 25 merkezin yaşı ve karesi aynı olmak zorunda. Her yöntemin tepesi ayrı aranır.

| Ağ ve koşul | Plum | Fresh | Other | Whole |
|---|---:|---:|---:|---:|
| base düz 30 | 3 / 42 | 2 / 50 | 3 / 75 | 3 / 75 |
| base düz 60 | 2 / 25 | 2 / 42 | 2 / 41 | 3 / 46 |
| base dokulu 30 | 48 / 175 | 20 / 102 | 339 / 1.022 | 333 / 1.132 |
| base ışık | 65 / 165 | 65 / 22 | 65 / 22 | 65 / 22 |
| alt düz 30 | 4 / 44 | 5 / 91 | 5 / 71 | 4 / 60 |
| alt düz 60 | 3 / 30 | 4 / 42 | 2 / 43 | 4 / 49 |
| alt dokulu 30 | 28 / 158 | 20 / 105 | 189 / 888 | 201 / 955 |
| alt ışık | 49 / 534 | 49 / 534 | 49 / 534 | 49 / 534 |

Dokulu 30’da iki ağda da Other ve Whole’un V3’e göre en kötü penceresi (106, 128) merkezinde, kare 6 ve yaş 2’de. Pencerede erken koşulu sağlayan merkez sayısı 25’ten 5’e düştü. Base ağda V3 89, Plum 176, Fresh 136, Other 1.111 ve Whole 1.221 kod² verdi. Alt ağdaki değerler aynı sırayla 47, 129, 79, 935 ve 1.002 kod². İki tek katkı arasında yerel tepe bakımından büyük fark var.

Alt ağda ışığın en kötü penceresi (371, 199) merkezinde, kare 7 ve yaş 2’de. Her iki yaşta da 25 merkezin tamamı erken koşulun dışında. Bu nedenle dört yöntem de aynı 602 kod² değerini, V3’e göre +534 kod² artışı verdi.

## İki ayrı etkinin toplamı

RGB8’de Whole + Plum − Fresh − Other farkı üç kanaldan herhangi birinde sıfırdan farklı olan piksel-yaşlar sayıldı. Bu sayı kırpma, son renk denklemi ve yuvarlama etkilerini birlikte içeriyor.

| Ağ ve koşul | Farklı piksel-yaş | Erken koşul toplamı | Tepe kanal farkı |
|---|---:|---:|---:|
| base düz 30 | 4.619 | 17.916 | 1 |
| base düz 60 | 2.073 | 10.030 | 1 |
| base dokulu 30 | 11.713 | 17.664 | 2 |
| base ışık | 24.043 | 36.082 | 1 |
| alt düz 30 | 6.075 | 17.916 | 1 |
| alt düz 60 | 4.265 | 10.030 | 1 |
| alt dokulu 30 | 11.655 | 17.664 | 3 |
| alt ışık | 20.720 | 36.082 | 1 |

## Bütünlük ve tekrar

Dört yöntem × iki ağ × dört koşul × iki eş × 12 kare = **768 yerel Vulkan karesi**. Çözünürlük 384 × 216, güç 3,00. Mesa 25.2.8 llvmpipe, LLVM 20.1.2 kullanıldı. Bunlar bilinen sahnelerde yazılımsal kalite ölçümleri. Fiziksel GPU, süre ve bağımsız ürün kabulü bu deneyin kapsamı dışında.

[Yakalama](earlycapture.py) ayrı dizindeki dört yöntemin son aşamasını üretir. [Analiz](earlycontrast.py) önceki V3, Aspen, Plum ve gözlem dizilerini Orchard dosyasından okur. Yeni sıra Plum, Fresh, Other, Whole. İki yakalamada Plum’ın seçilen 7.497.648 RGB8 baytı eşleşti. Üç değişiklik de olaysız eşte ve erken koşul dışındaki olaylı merkezlerde sıfır kanalı değiştirdi. Önceki [duvar kaydıyla](evidence/wallcontrast.json) işaretlerin özetleri, V3, Aspen ve Plum toplamları, iki kontrolün Plum ile karşılaştırmalarındaki tanık konumları doğrulandı. Her ağda 48 satır denetlendi. AROW’un yeni fark alanlarının başlangıcı Plum, eski kontrolün başlangıcı V3.

[Kayıtta](evidence/earlycontrast.json) `means` yaş başına ve toplu sonuçları, `levels` ve `paths` yaş ve yuva ayrımını, `transitions` erken koşulun iki yaşta kapalı veya açık olmasına göre dört durumu verir. `contrasts` sağ yöntem eksi sol yöntemdir. Tek piksel ve pencere artışlarında `active` erken koşul sayısıdır. `spots` tek piksel tanıklarının durumlarını ve tüm yöntemlerin işaretli hatalarını saklar. Yaş birden, kare ve koordinatlar sıfırdan başlar.

Ham dosyalar olmadan kayıt denetimi Odak dizininden yapılabilir.

```bash
taskset -c 1 python3 -B -m unittest test_earlycapture test_earlycontrast
```

Tam tekrar için Orchard koşusunun `latest` dizinini, aynı araç zincirini ve yeni bir çıktı dizinini kullanın. Son komut ölçüm kaydını yeniden üretir.

```bash
set -euo pipefail
fresh=$(mktemp -d)
taskset -c 1 python3 -B earlycapture.py "$latest" "$fresh/early"
taskset -c 1 python3 -B earlycontrast.py "$latest" "$fresh/early"
```
