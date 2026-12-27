# Prism · Işık ve karakter izini ayırma

[Bağımsız girdi](PRISM-SCENE.md) 3f50b0b kaydında sabitlendi. [Üretici](prism_scene.py), [karşılaştırıcı](prism.py) ve [denetleyici](test_prism.py) yalnız 3,00 düzeyini kapsar.

## Bulgular

**Dört Glade adayının da ortalama RGB hatası V3’ten yüksek.** [Ölçüm kaydında](evidence/prism.json) FP16 → RGB8 ile en düşük yeni aday hatası Birch’te 3,1069. V3’te 2,9701, Cedar’da 3,1433 ve Shield’da 2,3797. Birch’in zaman hatası V3’e göre 3,5782’den 3,3905’e iniyor. Dört adayda da ortalama kenar hatası azalıyor. Aynı anda renk açıklığı kaybı artıyor. R−G, tam güvende rehberlerin farklı olduğu noktalar ve son sabit bölümün RGB hatası dört adayda da 32 koşulun tamamında V3’ten kötü.

**Karakter arkasındaki iz, ışık geçmişinden ayrı ölçüldüğünde de sürüyor.** Açık duvarda doğrudan iz, lambalı geçişte V3’te 1,6795, adaylarda 1,7575–1,7623. Karanlıkta aynı ölçü 1,6337’den 1,7614–1,7696’ya çıkıyor. Hedefteki komşu etkisi çıkarıldığında aynı açılmaların ortalama hatası her iki akışta da azalıyor. Işıkla aynı anda açılan 216 noktada ilk karenin hedef çıkarılmış RGB hatası V3’te 2,3997, Birch’te 2,0062 ve Cedar’da 1,9722. İkinci karede Birch 0,6142 ile V3’ün 0,6096 değerinin üzerinde. Lamba söndüğünde ilk karede geçmiş ışığın etkisi V3’te 2,0627, Birch’te 1,9205. Üçüncü karede V3’te sıfıra inerken Birch’te 0,0014 kalıyor.

**Kısmi güven onarımı yerel iyileşme sağlıyor.** Birch, Ash’e göre 990 merkezde RGB hatasını azaltıp 12 merkezde artırıyor. Maple ile Beech karşılaştırmasında sayılar 1.169 ve 13. Duruş sonrasındaki 32.384 sabit merkezde ise V3 renk adımı sıfırken bir kodu aşan 124–126 yeni renk olayı var. Aynı koşulda Cedar 23 olay üretiyor.

**En büyük yerel gerileme** ışığın açıldığı 12. karede, `32x24/36/wide/0/exact` koşulunun (11, 12) merkezli 5×5 penceresinde. V3 hatası 1,9794, Beech ve Maple hatası 6,0978. Doğru hareket rehberi de bu artışı engellemiyor. Açılmada en büyük doğrudan iz artışı `28x21/36/fine/1/exact` koşulunun 15. karesinde (15, 13) noktasında dört aday için de iki koddan yedi koda çıkıyor.

## Karşılaştırma

Dört akış aynı duvarı ve hareketli gölgeyi paylaşır. `event` karakter ve lambayı, `wall` yalnız lambayı, `dark` yalnız karakteri, `blank` ikisi de yokken duvarı gösterir. Her akışta 32 koşul, 768 kare ve 161.920 iç merkez vardır. Isınmadaki dört kare ve dıştaki beş piksel puana girmez. Koşullar boyut, kare/sn, ağ vekili, başlangıç fazı ve rehber sırasıyla adlandırılır. Her çözünürlük ve hızda aynı fiziksel geçiş sekiz defa kullanılır.

[Chase](chase.py), [Fern](fern.py), [Ridge](ridge.py) ve [Canopy](canopy.py) ile aynı CPU vekilini kullanıyoruz. Hedef, güncel X girdisine aynı [ağ vekilinin](../koruma/quiet/quiet.py) üç kez uygulanmasıdır. İki fazın geçmiş katkıları ayrı saklanır. Her katkı seçilen vektörle çift doğrusal örneklenir ve güvenle çarpılır. Faz 0, X'i işler. Faz 1, X ve eldeki ilk katkının sınırlandırılmış toplamını işler. Eksik katkıya 0,6 × (1 − güven) × güncel artış eklenir. Bu geçici ekleme ve gösterilen çıktı geçmişe yazılmaz.

Yöntemlere sırayla X, P, Q, boş alan, faz, karşı geçmiş, kendi geçmişi, güven, 1 − güven ve seçili vektör verilir. Geometri maskeleri, eş görüntüler, üç geçiş hedefi ve V3 çıktısı bu girdilerin dışındadır. V3 en son hesaplanır. İlk iki puanlı karede boş alana yapay veri vermenin aday çıktısını değiştirmediği sınanır. Her akışın geçmişi ve hedefi ayrı oluşturulur. Hesap süresini kısaltmak için tek koşul içindeki onlu girdilerin SHA-256 özetleri eşleştiğinde aynı gösterim sonucu yeniden kullanılabilir. Yapay veri denetimlerinde bu kısayol kapalıdır.

Tam güvende CPU vekilinde `gap` ve `age` sıfırdır. Bu merkezlerde Ash ile Birch, Beech ile Maple birebir aynı sonucu vermelidir. Daha önceki merkezin RGB farkı ayrıca verilmez. Gösterim hatasının zaman ve kenar farkları komşu merkezlerden ve önceki karelerden etkilenebilir.

## Ölçüler

Görüntü ve hedef ayrı ayrı iki şekilde değerlendirilir. Ham değerler 255 ile çarpılır. FP16 → RGB8 hattında önce FP16’ya, ardından en yakın 8 bit koda yuvarlanır. Tam ortada çift kod seçilir. Karşılaştırma payı 10⁻¹⁰ koddur. RGB, mutlak kanal hatası ortalamasıdır. RMS, kare ortalamasının kareköküdür. Zaman, işaretli hatanın doğru rehberle taşınan bir önceki hatadan farkının RMS değeridir. Renk, R−G ile B−G farklarını, Y ise 0,2126 / 0,7152 / 0,0722 ağırlıklı parlaklığı izler.

Kenar hatası sağ ve alt komşu farklarından hedef farkı çıkarılarak ölçülür. Kayıp ve ek, mutlak kenar genliğindeki azalma ve artışı ayrı toplar. Solma ve artış, merkezde en yüksek ve en düşük RGB kanalı arasındaki açıklığı hedefle karşılaştırır. Kenarlar iki ucu da iç bölgedeki komşu çiftlerine, diğer ortalamalar geçerli merkez sayısına göre ağırlıklandırılır. RMS birleştirilirken kareler ortalanır.

- **Doğrudan iz** (`trail`) aynı açık merkezde karakterli ve karaktersiz çıktıların ortalama mutlak RGB farkıdır. Hedefte komşu etkisi mümkün olduğu için `pair_error` ve `pair_colour` aynı iki hedefin farkını da çıkarır. `open0/1/2` art arda açık kalan aynı 4.000 merkezi, `reopen0/1/2` düz duvarda lamba açıldığında ortaya çıkan aynı 216 merkezi izler. İkinci grup karanlıkta da aynı zamanda ve aynı yerde ölçülür.
- **Etkileşim** her akışın çıktı eksi hedef hatası E üzerinden (E_event − E_dark) − (E_wall − E_blank) olarak hesaplanır. Böylece yalnız karakterin ve yalnız ışığın ortak olmayan etkileri çıkarılır. Önce işaretli farklar alınır, ardından RGB ve renk için mutlak değerler ortalanır.
- **Önceki ışığın etkisi** (`post`) lamba söndükten sonra karakterli iki akışta ve karaktersiz iki akışta ayrı hesaplanır. İki eşin girişleri ve üç geçişli hedefleri bu karelerde yuvarlama öncesinde bile birebir eşit olmalıdır. `fall0/1/2` söndükten sonraki ilk üç karedir. İlk karakter duruşunda gölge hâlâ hareketlidir. Son sabit bölümde hem giriş hem hareket alanı sabittir.
- **Tam güvende farklı rehber** (`full_wrong`) her iki rehberde aynı konumları seçer. Açık duvar alt grubundaki iz ayrıca ölçülür. `full_entirely_other` ise açık merkezden geçmişe örneklenen karakter kapsamının tam bir olduğu yerleri seçer. Doğru rehberde 96, bozuk rehberde 144 merkez vardır. Bu iki grubun konumları farklıdır. Tablolarda D doğru, B bozuk rehberi gösterir.
- **Yeni olay** V3 değişimi sıfırken yöntemde bir kodu aşan en büyük mutlak RGB veya renk adımıdır. Açık duvarda ardışık iki karede açık olan merkezdeki karakterli eksi karaktersiz çıktının değişimi, son sabit bölümde doğrudan çıktı değişimi izlenir. Etkileşim ve önceki ışık olayları aynı karedeki eşler üzerinden sayılır. Yeni alan için V3 izi en çok iki kodken yöntemin izi iki kodu aşmalıdır. Bu tanımlar önceki eşikleri korur.

Toplu kayıtta `event` ana gövdedir. Diğer akışlar kendi adlarıyla saklanır. Karaktersiz eşler için ortak bölgeler ve zaman maskeleri tutulur. `peaks` içinde tepe ve aynı yerde V3’e göre en büyük artış ayrı saklanır. Dizilerde sıra ölçü, V3, yöntem, koşul indisi, kare, x ve y biçimindedir. İndisler sıfırdan başlar. Kare ölçüsü seçili merkezlerin RMS hatasıdır ve konumu (−1, −1) ile gösterilir. Yerel ölçüde 5×5 iç penceredeki işaretli hataların kanal başına ortalaması alınır, ardından üç ortalamanın RMS değeri hesaplanır. Maskeyi pencerenin merkezi belirler.

Bu sentetik sahne iki küçük çözünürlük, iki hız ve iki ağ vekiliyle sınırlıdır. Tek pikselde örtüşen iki yüzeyi tek vektörle tam izlemek mümkün değildir. Gerçek model, oyun içi güven kestirimi, hareketli NVIDIA başvurusu ve donanım hızı bu sınavın kapsamı dışındadır.

## Ölçümler

İlk iki tablo dışında tüm tablolar FP16 → RGB8 sonuçlarını verir. Çubuk sütunu ince çubuk ve ucundaki süsü birlikte kapsar. İnce sütununda toplam karakter kapsamı en fazla dörtte bir olan merkezler yer alır. Doğrudan iz tablolarındaki ilk üç kare `open`, hedefi çıkarılmış hata ve etkileşim tablolarındakiler `reopen` grubudur. Tepe tablolarında Yanlış satırı iki vektörün farklı olduğu ortak merkezleri, koşul adının son kısmı ise fiilen kullanılan rehberi gösterir.

### Olay · FP16 → RGB8

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,9701 | 4,3606 | 3,5782 | 3,5698 | 1,6059 | 2,3069 |
| shield | 2,3797 | 3,3444 | 2,8861 | 3,3740 | 1,7387 | 1,4043 |
| willow | 2,8646 | 4,4308 | 3,4203 | 3,2934 | 1,4875 | 2,3267 |
| larch | 3,2777 | 4,8065 | 3,6007 | 3,8044 | 1,6077 | 2,5742 |
| elm | 3,1484 | 4,5672 | 3,3764 | 3,5309 | 1,5010 | 2,5578 |
| cedar | 3,1433 | 4,5562 | 3,3485 | 3,5170 | 1,4959 | 2,5551 |
| ash | 3,1102 | 4,5843 | 3,4069 | 3,8040 | 1,6034 | 2,4498 |
| birch | 3,1069 | 4,5753 | 3,3905 | 3,7959 | 1,6013 | 2,4484 |
| beech | 3,1209 | 4,5950 | 3,4084 | 3,7985 | 1,5759 | 2,4644 |
| maple | 3,1174 | 4,5852 | 3,3906 | 3,7899 | 1,5744 | 2,4631 |

### Olay · ham

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 3,0064 | 4,3404 | 3,5181 | 3,5281 | 1,4777 | 2,2841 |
| shield | 2,4052 | 3,3220 | 2,8348 | 3,4733 | 1,7718 | 1,4406 |
| willow | 2,8667 | 4,3957 | 3,3688 | 3,4098 | 1,3668 | 2,3216 |
| larch | 3,2886 | 4,7706 | 3,5428 | 3,8808 | 1,5137 | 2,5551 |
| elm | 3,1543 | 4,5341 | 3,3181 | 3,6478 | 1,4515 | 2,5298 |
| cedar | 3,1493 | 4,5235 | 3,2915 | 3,6343 | 1,4468 | 2,5272 |
| ash | 3,1051 | 4,5501 | 3,3509 | 3,8766 | 1,5471 | 2,3885 |
| birch | 3,1017 | 4,5408 | 3,3338 | 3,8679 | 1,5449 | 2,3873 |
| beech | 3,1207 | 4,5611 | 3,3448 | 3,8617 | 1,5364 | 2,4054 |
| maple | 3,1173 | 4,5521 | 3,3282 | 3,8532 | 1,5342 | 2,4044 |

### Karakter ışık kapalıyken

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,0375 | 3,0138 | 2,1034 | 1,6821 | 1,4331 | 1,9715 |
| shield | 1,8063 | 2,5528 | 1,7894 | 2,7205 | 1,7563 | 0,9549 |
| willow | 1,8715 | 2,5281 | 1,7849 | 1,3924 | 1,2645 | 1,6658 |
| larch | 2,2378 | 2,9421 | 1,8893 | 1,7110 | 1,3384 | 2,0230 |
| elm | 2,2147 | 2,8706 | 1,8128 | 1,6603 | 1,2907 | 2,0067 |
| cedar | 2,2137 | 2,8672 | 1,8046 | 1,6583 | 1,2892 | 2,0056 |
| ash | 2,1737 | 2,8751 | 1,8141 | 1,9234 | 1,3889 | 1,9433 |
| birch | 2,1734 | 2,8737 | 1,8116 | 1,9226 | 1,3885 | 1,9429 |
| beech | 2,1757 | 2,8762 | 1,8160 | 1,9023 | 1,3589 | 1,9553 |
| maple | 2,1753 | 2,8747 | 1,8133 | 1,9015 | 1,3584 | 1,9549 |

### Işıklı eş duvar

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,7264 | 4,0720 | 3,2360 | 3,3228 | 1,2488 | 1,9723 |
| shield | 2,1912 | 3,0672 | 2,5951 | 3,2625 | 1,4245 | 1,0615 |
| willow | 2,6576 | 4,2531 | 3,1917 | 2,9900 | 1,1044 | 2,1027 |
| larch | 3,0715 | 4,6282 | 3,3693 | 3,5204 | 1,2179 | 2,3181 |
| elm | 2,9493 | 4,3860 | 3,1456 | 3,2475 | 1,1031 | 2,3308 |
| cedar | 2,9444 | 4,3752 | 3,1157 | 3,2342 | 1,0993 | 2,3287 |
| ash | 2,9065 | 4,4052 | 3,1936 | 3,5267 | 1,2098 | 2,2193 |
| birch | 2,9031 | 4,3951 | 3,1737 | 3,5182 | 1,2078 | 2,2179 |
| beech | 2,9149 | 4,4144 | 3,1968 | 3,5208 | 1,1741 | 2,2302 |
| maple | 2,9111 | 4,4031 | 3,1744 | 3,5117 | 1,1732 | 2,2291 |

### Koyu eş duvar

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,6289 | 2,2500 | 0,7838 | 1,1401 | 1,0285 | 1,5302 |
| shield | 1,5273 | 1,9950 | 0,9321 | 2,5173 | 1,4440 | 0,5148 |
| willow | 1,5245 | 1,8211 | 0,5206 | 0,7861 | 0,8268 | 1,3192 |
| larch | 1,8872 | 2,2962 | 0,6896 | 1,1135 | 0,8834 | 1,6607 |
| elm | 1,8851 | 2,2625 | 0,6267 | 1,0924 | 0,8420 | 1,6723 |
| cedar | 1,8851 | 2,2625 | 0,6266 | 1,0924 | 0,8419 | 1,6724 |
| ash | 1,8426 | 2,2670 | 0,6504 | 1,3682 | 0,9367 | 1,6161 |
| birch | 1,8426 | 2,2670 | 0,6504 | 1,3682 | 0,9367 | 1,6161 |
| beech | 1,8393 | 2,2583 | 0,6411 | 1,3424 | 0,8974 | 1,6234 |
| maple | 1,8393 | 2,2583 | 0,6411 | 1,3424 | 0,8974 | 1,6234 |

### İnce ayrıntı ve renk

| Yöntem | Kenar | Renk | Y | Kayıp | Ek | Solma | Artış | Çubuk | İnce |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,1193 | 1,4866 | 1,0786 | 0,5208 | 0,5485 | 0,9356 | 0,8456 | 4,1390 | 2,8485 |
| shield | 0,9631 | 1,3245 | 0,8953 | 0,4502 | 0,4742 | 1,3930 | 1,2767 | 3,4404 | 2,4676 |
| willow | 0,9372 | 1,3550 | 0,8558 | 0,4330 | 0,4610 | 0,8600 | 0,8791 | 3,6370 | 2,4573 |
| larch | 1,0221 | 1,4755 | 0,9287 | 0,4655 | 0,5117 | 1,0463 | 0,9102 | 3,7303 | 2,5740 |
| elm | 0,9560 | 1,3764 | 0,8743 | 0,4545 | 0,4614 | 0,9726 | 0,8561 | 3,6161 | 2,4908 |
| cedar | 0,9548 | 1,3749 | 0,8726 | 0,4534 | 0,4617 | 0,9707 | 0,8514 | 3,6033 | 2,4843 |
| ash | 0,9636 | 1,4071 | 0,8770 | 0,4583 | 0,4647 | 1,1203 | 0,8664 | 3,6690 | 2,5048 |
| birch | 0,9632 | 1,4063 | 0,8763 | 0,4578 | 0,4648 | 1,1189 | 0,8664 | 3,6635 | 2,5026 |
| beech | 0,9641 | 1,4047 | 0,8785 | 0,4603 | 0,4632 | 1,0943 | 0,8623 | 3,6821 | 2,5123 |
| maple | 0,9635 | 1,4043 | 0,8778 | 0,4599 | 0,4631 | 1,0946 | 0,8620 | 3,6776 | 2,5097 |

### Sahne ve güven

| Yöntem | Gövde | İnce | Sınır | Gölge | Eksik | Kısmi | Tam | Farklı |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 3,4331 | 3,6602 | 4,1461 | 2,8290 | 4,1406 | 3,4696 | 2,5256 | 4,1511 |
| shield | 2,9023 | 2,9698 | 3,3367 | 2,0868 | 2,1063 | 2,3261 | 2,4520 | 3,0219 |
| willow | 3,3564 | 3,6371 | 3,8754 | 2,6198 | 2,7411 | 3,0587 | 2,7882 | 3,9191 |
| larch | 3,7334 | 4,0597 | 4,2907 | 2,9435 | 3,4552 | 3,5670 | 3,1035 | 4,3451 |
| elm | 3,5986 | 3,8920 | 4,1247 | 2,8156 | 2,8804 | 3,3373 | 3,0988 | 4,1031 |
| cedar | 3,5945 | 3,8856 | 4,1178 | 2,8109 | 2,8804 | 3,3202 | 3,0988 | 4,0955 |
| ash | 3,5892 | 3,8443 | 4,1262 | 2,7323 | 2,8412 | 3,3009 | 3,0597 | 4,0536 |
| birch | 3,5874 | 3,8401 | 4,1220 | 2,7306 | 2,8412 | 3,2900 | 3,0597 | 4,0470 |
| beech | 3,6097 | 3,8645 | 4,1457 | 2,7485 | 2,8535 | 3,3269 | 3,0626 | 4,0731 |
| maple | 3,6077 | 3,8597 | 4,1413 | 2,7469 | 2,8535 | 3,3151 | 3,0626 | 4,0673 |

### Duruş ve ışık

| Yöntem | Hareket | Duruş | Açılış | Sönüş | Sabit | Son | Zaman | Adım | Renk |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 3,5160 | 3,0345 | 6,8405 | 3,4065 | 1,6556 | 1,6742 | 0,4851 | 0 | 0 |
| shield | 2,6905 | 2,2636 | 5,5139 | 2,0970 | 1,8182 | 1,7964 | 0,5153 | 161 | 584 |
| willow | 3,3759 | 2,8073 | 6,4998 | 3,2539 | 1,7658 | 1,7843 | 0,2839 | 9 | 29 |
| larch | 3,8086 | 3,2099 | 7,2253 | 3,5280 | 2,1611 | 2,1881 | 0,3740 | 17 | 87 |
| elm | 3,6180 | 3,0864 | 6,7920 | 3,3107 | 2,1783 | 2,2059 | 0,3276 | 24 | 23 |
| cedar | 3,6113 | 3,0847 | 6,7448 | 3,2736 | 2,1783 | 2,2059 | 0,3275 | 24 | 23 |
| ash | 3,5820 | 3,0339 | 7,0560 | 2,9706 | 2,1711 | 2,2036 | 0,3430 | 16 | 126 |
| birch | 3,5770 | 3,0331 | 6,9993 | 2,9703 | 2,1711 | 2,2036 | 0,3429 | 16 | 126 |
| beech | 3,6010 | 3,0530 | 7,0578 | 2,9845 | 2,1558 | 2,1858 | 0,3373 | 23 | 124 |
| maple | 3,5955 | 3,0520 | 7,0006 | 2,9841 | 2,1558 | 2,1858 | 0,3373 | 23 | 124 |

### Lambalı duvarda doğrudan iz

| Yöntem | Açılma | Çubuk | Düz | Ardıl | İlk | İkinci | Üçüncü | Sabit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,6795 | 1,9734 | 1,6917 | 0,4652 | 1,6998 | 0,8480 | 0,4417 | 0,1701 |
| shield | 1,7216 | 1,9127 | 1,7678 | 0,3973 | 1,7024 | 0,8233 | 0,4319 | 0,1786 |
| willow | 1,7830 | 2,0139 | 1,8229 | 0,4323 | 1,7578 | 0,8634 | 0,4580 | 0,1708 |
| larch | 1,7587 | 2,0010 | 1,8068 | 0,4362 | 1,7427 | 0,8393 | 0,4475 | 0,1597 |
| elm | 1,7580 | 1,9653 | 1,7919 | 0,4267 | 1,7260 | 0,8427 | 0,4585 | 0,1622 |
| cedar | 1,7540 | 1,9591 | 1,7866 | 0,4214 | 1,7201 | 0,8346 | 0,4566 | 0,1622 |
| ash | 1,7623 | 1,9663 | 1,8076 | 0,4346 | 1,7307 | 0,8499 | 0,4460 | 0,1625 |
| birch | 1,7602 | 1,9615 | 1,8047 | 0,4342 | 1,7276 | 0,8485 | 0,4453 | 0,1625 |
| beech | 1,7593 | 1,9617 | 1,8059 | 0,4316 | 1,7280 | 0,8433 | 0,4451 | 0,1596 |
| maple | 1,7575 | 1,9571 | 1,8035 | 0,4300 | 1,7253 | 0,8407 | 0,4441 | 0,1596 |

### Lambalı duvarda hedef çıkarıldıktan sonra

| Yöntem | Açılma | Ardıl | İlk | İkinci | Üçüncü | Renk-1 | Renk-2 | Renk-3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,8355 | 0,4942 | 2,3997 | 0,6096 | 0,2593 | 3,1968 | 0,7847 | 0,3472 |
| shield | 1,5576 | 0,4297 | 2,2731 | 0,6281 | 0,2377 | 3,0556 | 0,7986 | 0,3241 |
| willow | 1,6369 | 0,4642 | 1,9861 | 0,5941 | 0,2022 | 2,9630 | 0,7662 | 0,3218 |
| larch | 1,6932 | 0,4674 | 2,0494 | 0,5926 | 0,2114 | 3,0856 | 0,7986 | 0,3056 |
| elm | 1,6241 | 0,4592 | 1,9815 | 0,5895 | 0,2423 | 2,9491 | 0,8102 | 0,3866 |
| cedar | 1,6145 | 0,4541 | 1,9722 | 0,5880 | 0,2407 | 2,9306 | 0,8079 | 0,3819 |
| ash | 1,6234 | 0,4669 | 2,0015 | 0,6142 | 0,2068 | 3,0324 | 0,7616 | 0,3079 |
| birch | 1,6207 | 0,4663 | 2,0062 | 0,6142 | 0,2068 | 3,0463 | 0,7616 | 0,3079 |
| beech | 1,6210 | 0,4641 | 2,0355 | 0,6157 | 0,2099 | 3,0532 | 0,7755 | 0,3079 |
| maple | 1,6176 | 0,4623 | 2,0231 | 0,6157 | 0,2099 | 3,0440 | 0,7755 | 0,3079 |

### Lambalı duvarda yeni olay sayıları

| Yöntem | Alan | Adım | Renk | Sabit-adım | Sabit-renk | Açılma-1 | Açılma-2 | Açılma-3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| shield | 847 | 77 | 289 | 161 | 584 | 244 | 127 | 96 |
| willow | 928 | 57 | 174 | 9 | 29 | 238 | 103 | 76 |
| larch | 894 | 53 | 246 | 17 | 87 | 258 | 103 | 65 |
| elm | 798 | 46 | 239 | 24 | 23 | 228 | 95 | 69 |
| cedar | 793 | 45 | 239 | 24 | 23 | 225 | 91 | 69 |
| ash | 838 | 43 | 230 | 16 | 126 | 228 | 86 | 63 |
| birch | 843 | 42 | 231 | 16 | 126 | 224 | 89 | 64 |
| beech | 830 | 64 | 231 | 23 | 124 | 221 | 92 | 62 |
| maple | 836 | 63 | 227 | 23 | 124 | 223 | 94 | 62 |

### Koyu duvarda doğrudan iz

| Yöntem | Açılma | Çubuk | Düz | Ardıl | İlk | İkinci | Üçüncü | Sabit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,6337 | 2,2913 | 1,3702 | 0,3731 | 1,6219 | 0,8268 | 0,4623 | 0,1701 |
| shield | 1,5372 | 1,9482 | 1,2941 | 0,2345 | 1,4223 | 0,6953 | 0,3875 | 0,1786 |
| willow | 1,7578 | 2,4044 | 1,5304 | 0,3452 | 1,7171 | 0,8707 | 0,4555 | 0,1708 |
| larch | 1,7479 | 2,4192 | 1,5056 | 0,3379 | 1,7138 | 0,8357 | 0,4398 | 0,1597 |
| elm | 1,7650 | 2,3887 | 1,5009 | 0,3294 | 1,7051 | 0,8257 | 0,4503 | 0,1622 |
| cedar | 1,7617 | 2,3802 | 1,5009 | 0,3275 | 1,7003 | 0,8232 | 0,4500 | 0,1622 |
| ash | 1,7686 | 2,3587 | 1,5224 | 0,3521 | 1,7009 | 0,8462 | 0,4612 | 0,1625 |
| birch | 1,7696 | 2,3599 | 1,5227 | 0,3521 | 1,7013 | 0,8462 | 0,4613 | 0,1625 |
| beech | 1,7614 | 2,3518 | 1,5154 | 0,3432 | 1,6936 | 0,8346 | 0,4552 | 0,1596 |
| maple | 1,7622 | 2,3528 | 1,5154 | 0,3432 | 1,6941 | 0,8346 | 0,4552 | 0,1596 |

### Koyu duvarda hedef çıkarıldıktan sonra

| Yöntem | Açılma | Ardıl | İlk | İkinci | Üçüncü | Renk-1 | Renk-2 | Renk-3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,6788 | 0,4180 | 1,6265 | 0,4861 | 0,2670 | 2,5394 | 0,8148 | 0,4931 |
| shield | 1,2718 | 0,2831 | 1,2701 | 0,3580 | 0,1698 | 1,8218 | 0,5648 | 0,2407 |
| willow | 1,5266 | 0,3934 | 1,5417 | 0,4599 | 0,2546 | 2,5023 | 0,6343 | 0,3194 |
| larch | 1,6147 | 0,3858 | 1,6235 | 0,4182 | 0,2562 | 2,5556 | 0,6412 | 0,3611 |
| elm | 1,5459 | 0,3780 | 1,5602 | 0,4043 | 0,2407 | 2,4537 | 0,6574 | 0,3866 |
| cedar | 1,5365 | 0,3762 | 1,5556 | 0,4012 | 0,2392 | 2,4398 | 0,6505 | 0,3819 |
| ash | 1,5104 | 0,3999 | 1,5278 | 0,4614 | 0,2377 | 2,4144 | 0,7060 | 0,3380 |
| birch | 1,5095 | 0,3999 | 1,5278 | 0,4614 | 0,2377 | 2,4144 | 0,7060 | 0,3380 |
| beech | 1,5114 | 0,3923 | 1,5370 | 0,4614 | 0,2299 | 2,4097 | 0,7361 | 0,3380 |
| maple | 1,5107 | 0,3923 | 1,5370 | 0,4614 | 0,2299 | 2,4097 | 0,7361 | 0,3380 |

### Koyu duvarda yeni olay sayıları

| Yöntem | Alan | Adım | Renk | Sabit-adım | Sabit-renk | Açılma-1 | Açılma-2 | Açılma-3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| shield | 542 | 102 | 197 | 161 | 584 | 140 | 52 | 28 |
| willow | 818 | 37 | 113 | 9 | 29 | 188 | 82 | 55 |
| larch | 848 | 62 | 247 | 15 | 87 | 212 | 91 | 56 |
| elm | 744 | 41 | 158 | 24 | 23 | 204 | 83 | 47 |
| cedar | 739 | 41 | 159 | 24 | 23 | 202 | 80 | 47 |
| ash | 788 | 36 | 178 | 15 | 126 | 192 | 71 | 53 |
| birch | 788 | 36 | 178 | 15 | 126 | 192 | 71 | 53 |
| beech | 777 | 41 | 179 | 23 | 124 | 197 | 71 | 49 |
| maple | 777 | 41 | 179 | 23 | 124 | 197 | 71 | 49 |

### Işık ve karakter etkileşimi

| Yöntem | İlk | İkinci | Üçüncü | Ardıl | Sönüş | Sabit | Renk | RGB-olay | Renk-olay |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,8287 | 0,7469 | 0,3688 | 0,3600 | 0,3460 | 0,0000 | 1,3056 | 0 | 0 |
| shield | 1,8735 | 0,6960 | 0,2994 | 0,3240 | 0,3119 | 0,0000 | 2,0069 | 2 | 3 |
| willow | 1,5062 | 0,6744 | 0,3302 | 0,3300 | 0,3553 | 0,0000 | 1,2523 | 3 | 3 |
| larch | 1,5494 | 0,6466 | 0,3102 | 0,3315 | 0,3678 | 0,0000 | 1,2014 | 2 | 4 |
| elm | 1,4799 | 0,6204 | 0,3318 | 0,3182 | 0,3429 | 0,0000 | 1,2315 | 3 | 2 |
| cedar | 1,4660 | 0,6157 | 0,3318 | 0,3154 | 0,3400 | 0,0000 | 1,2269 | 3 | 2 |
| ash | 1,4799 | 0,6775 | 0,3210 | 0,3281 | 0,3442 | 0,0000 | 1,3958 | 2 | 1 |
| birch | 1,4877 | 0,6775 | 0,3210 | 0,3276 | 0,3440 | 0,0000 | 1,4097 | 3 | 3 |
| beech | 1,5108 | 0,6698 | 0,3194 | 0,3245 | 0,3449 | 0,0000 | 1,4074 | 4 | 2 |
| maple | 1,5201 | 0,6698 | 0,3194 | 0,3242 | 0,3447 | 0,0000 | 1,4120 | 4 | 1 |

### Karakterli akışta önceki ışığın etkisi

| Yöntem | İlk | İkinci | Üçüncü | Sabit | Son | Renk | RGB-olay | Renk-olay |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,0627 | 0,2465 | 0,0000 | 0,0000 | 0,0000 | 0,4378 | 0 | 0 |
| shield | 1,3241 | 0,1198 | 0,0003 | 0,0000 | 0,0000 | 0,2575 | 22 | 27 |
| willow | 2,3176 | 0,2170 | 0,0013 | 0,0000 | 0,0000 | 0,4715 | 8 | 20 |
| larch | 2,4226 | 0,2136 | 0,0014 | 0,0000 | 0,0000 | 0,4992 | 8 | 15 |
| elm | 2,2279 | 0,2069 | 0,0009 | 0,0000 | 0,0000 | 0,4719 | 9 | 14 |
| cedar | 2,1747 | 0,2046 | 0,0009 | 0,0000 | 0,0000 | 0,4597 | 9 | 13 |
| ash | 1,9209 | 0,2111 | 0,0014 | 0,0000 | 0,0000 | 0,4210 | 10 | 19 |
| birch | 1,9205 | 0,2111 | 0,0014 | 0,0000 | 0,0000 | 0,4210 | 10 | 19 |
| beech | 1,9253 | 0,2091 | 0,0012 | 0,0000 | 0,0000 | 0,4205 | 10 | 23 |
| maple | 1,9226 | 0,2092 | 0,0012 | 0,0000 | 0,0000 | 0,4201 | 10 | 23 |

### Karaktersiz akışta önceki ışığın etkisi

| Yöntem | İlk | İkinci | Üçüncü | Sabit | Son | Renk | RGB-olay | Renk-olay |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,1954 | 0,2724 | 0,0000 | 0,0000 | 0,0000 | 0,4699 | 0 | 0 |
| shield | 1,3874 | 0,1206 | 0,0002 | 0,0000 | 0,0000 | 0,2708 | 4 | 8 |
| willow | 2,4805 | 0,2261 | 0,0004 | 0,0000 | 0,0000 | 0,5063 | 0 | 18 |
| larch | 2,5851 | 0,2247 | 0,0004 | 0,0000 | 0,0000 | 0,5372 | 0 | 7 |
| elm | 2,3752 | 0,2196 | 0,0002 | 0,0000 | 0,0000 | 0,5083 | 0 | 3 |
| cedar | 2,3167 | 0,2174 | 0,0002 | 0,0000 | 0,0000 | 0,4949 | 0 | 3 |
| ash | 2,0276 | 0,2212 | 0,0001 | 0,0000 | 0,0000 | 0,4482 | 0 | 2 |
| birch | 2,0275 | 0,2212 | 0,0001 | 0,0000 | 0,0000 | 0,4482 | 0 | 2 |
| beech | 2,0344 | 0,2197 | 0,0004 | 0,0000 | 0,0000 | 0,4482 | 0 | 2 |
| maple | 2,0314 | 0,2197 | 0,0004 | 0,0000 | 0,0000 | 0,4476 | 0 | 2 |

### Tam güven ve iki hareket rehberi

| Yöntem | RGB D | RGB B | İz D | İz B | Yüzey D | Yüzey B | Renk D | Renk B | Sabit D | Sabit B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 3,1414 | 3,3586 | 0,2676 | 0,3380 | 4,5243 | 4,1829 | 3,8438 | 3,9444 | 1,6556 | 1,6556 |
| shield | 2,8839 | 3,0448 | 0,2549 | 0,3279 | 3,5868 | 3,1759 | 3,3177 | 2,9444 | 1,8182 | 1,8182 |
| willow | 3,5094 | 3,6395 | 0,2816 | 0,3464 | 4,4826 | 4,2153 | 4,0156 | 3,9410 | 1,7658 | 1,7658 |
| larch | 3,7708 | 3,8772 | 0,2787 | 0,3416 | 4,7188 | 4,3727 | 4,0729 | 3,9444 | 2,1612 | 2,1610 |
| elm | 3,7532 | 3,8626 | 0,2755 | 0,3386 | 4,6493 | 4,2431 | 3,8854 | 3,8264 | 2,1783 | 2,1783 |
| cedar | 3,7532 | 3,8626 | 0,2755 | 0,3386 | 4,6493 | 4,2431 | 3,8854 | 3,8264 | 2,1783 | 2,1783 |
| ash | 3,6982 | 3,8179 | 0,2712 | 0,3400 | 4,5903 | 4,1574 | 3,8802 | 3,7465 | 2,1711 | 2,1711 |
| birch | 3,6982 | 3,8179 | 0,2712 | 0,3400 | 4,5903 | 4,1574 | 3,8802 | 3,7465 | 2,1711 | 2,1711 |
| beech | 3,7148 | 3,8280 | 0,2720 | 0,3390 | 4,6215 | 4,1667 | 3,8333 | 3,7500 | 2,1558 | 2,1558 |
| maple | 3,7148 | 3,8280 | 0,2720 | 0,3390 | 4,6215 | 4,1667 | 3,8333 | 3,7500 | 2,1558 | 2,1558 |

### V3’e göre gerileyen koşul sayısı

| Yöntem | RGB | Zaman | R−G | B−G | Kenar | Yanlış | Sabit | İz | Ardıl | İlk |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| shield | 0 | 0 | 16 | 16 | 0 | 0 | 16 | 22 | 1 | 9 |
| willow | 16 | 8 | 0 | 15 | 0 | 32 | 16 | 25 | 13 | 8 |
| larch | 32 | 9 | 16 | 16 | 0 | 32 | 32 | 27 | 8 | 9 |
| elm | 32 | 2 | 14 | 12 | 0 | 32 | 32 | 25 | 6 | 8 |
| cedar | 32 | 0 | 12 | 12 | 0 | 32 | 32 | 25 | 3 | 7 |
| ash | 21 | 8 | 32 | 16 | 0 | 32 | 32 | 25 | 10 | 7 |
| birch | 21 | 8 | 32 | 16 | 0 | 32 | 32 | 25 | 10 | 7 |
| beech | 25 | 8 | 32 | 16 | 0 | 32 | 32 | 25 | 8 | 8 |
| maple | 25 | 7 | 32 | 16 | 0 | 32 | 32 | 25 | 7 | 8 |

### Aynı noktada yöntem farkları

| Bölge | Çift | RGB | Faz 0 | Faz 1 | Renk | İyileşen | Gerileyen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Tümü | ash−elm | -0,0383 | -0,0622 | -0,0143 | 0,1878 | 46899 | 29686 |
| Tümü | birch−elm | -0,0415 | -0,0666 | -0,0165 | 0,1826 | 47287 | 29215 |
| Tümü | beech−elm | -0,0275 | -0,0525 | -0,0026 | 0,1712 | 41786 | 28230 |
| Tümü | maple−elm | -0,0311 | -0,0568 | -0,0053 | 0,1662 | 42166 | 27758 |
| Tümü | ash−cedar | -0,0331 | -0,0556 | -0,0107 | 0,1973 | 46531 | 30059 |
| Tümü | birch−cedar | -0,0364 | -0,0599 | -0,0129 | 0,1921 | 46572 | 29735 |
| Tümü | beech−cedar | -0,0224 | -0,0458 | 0,0010 | 0,1808 | 41427 | 28598 |
| Tümü | maple−cedar | -0,0259 | -0,0501 | -0,0017 | 0,1757 | 41474 | 28430 |
| Tümü | birch−ash | -0,0032 | -0,0044 | -0,0021 | -0,0051 | 990 | 12 |
| Tümü | maple−beech | -0,0035 | -0,0043 | -0,0028 | -0,0051 | 1169 | 13 |
| Kısmi | birch−ash | -0,0108 | -0,0146 | -0,0071 | -0,0171 | 990 | 12 |
| Kısmi | maple−beech | -0,0117 | -0,0142 | -0,0092 | -0,0169 | 1169 | 13 |
| Tam farklı | birch−ash | 0,0000 | 0,0000 | 0,0000 | 0,0000 | 0 | 0 |
| Tam farklı | maple−beech | 0,0000 | 0,0000 | 0,0000 | 0,0000 | 0 | 0 |
| Sabit | birch−ash | 0,0000 | 0,0000 | 0,0000 | 0,0000 | 0 | 0 |
| Sabit | maple−beech | 0,0000 | 0,0000 | 0,0000 | 0,0000 | 0 | 0 |

### En yüksek hata

| Yöntem | Ölçü | Koşul | Kare | x, y | V3 | Aday | Fark |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ash | Piksel | `32x24/24/fine/0/exact` | 9 | 17, 9 | 30,0000 | 37,0000 | 7,0000 |
| ash | Renk | `32x24/36/fine/1/exact` | 12 | 9, 14 | 46,0000 | 58,0000 | 12,0000 |
| ash | Kare | `28x21/36/fine/1/broken` | 12 | — | 11,3177 | 13,5601 | 2,2423 |
| ash | Zaman | `32x24/24/fine/0/exact` | 9 | — | 11,6417 | 12,9879 | 1,3462 |
| ash | Bölge | `32x24/36/fine/1/exact` | 12 | 21, 9 | 13,5163 | 16,7127 | 3,1964 |
| ash | Yanlış | `32x24/36/fine/1/exact` | 12 | 21, 9 | 13,5163 | 16,7127 | 3,1964 |
| ash | Açılma | `32x24/36/fine/1/broken` | 6 | 6, 9 | 19,0000 | 19,0000 | 0,0000 |
| ash | İlk | `28x21/24/fine/0/broken` | 9 | 13, 10 | 19,0000 | 18,0000 | -1,0000 |
| ash | Etkileşim | `32x24/24/fine/0/broken` | 9 | 13, 11 | 10,0000 | 11,0000 | 1,0000 |
| ash | Sönüş | `32x24/24/fine/1/broken` | 14 | 24, 9 | 12,0000 | 14,0000 | 2,0000 |
| ash | Sabit | `28x21/24/wide/0/exact` | 18 | — | 2,9919 | 3,2469 | 0,2550 |
| birch | Piksel | `32x24/24/fine/0/exact` | 9 | 17, 9 | 30,0000 | 37,0000 | 7,0000 |
| birch | Renk | `32x24/36/fine/1/exact` | 12 | 9, 14 | 46,0000 | 58,0000 | 12,0000 |
| birch | Kare | `28x21/36/fine/1/broken` | 12 | — | 11,3177 | 13,4632 | 2,1455 |
| birch | Zaman | `32x24/24/fine/0/exact` | 9 | — | 11,6417 | 12,9030 | 1,2613 |
| birch | Bölge | `32x24/36/fine/1/exact` | 12 | 21, 9 | 13,5163 | 16,6704 | 3,1541 |
| birch | Yanlış | `32x24/36/fine/1/exact` | 12 | 21, 9 | 13,5163 | 16,6704 | 3,1541 |
| birch | Açılma | `32x24/36/fine/1/broken` | 6 | 6, 9 | 19,0000 | 19,0000 | 0,0000 |
| birch | İlk | `28x21/24/fine/0/broken` | 9 | 13, 10 | 19,0000 | 18,0000 | -1,0000 |
| birch | Etkileşim | `32x24/24/fine/0/broken` | 9 | 13, 11 | 10,0000 | 11,0000 | 1,0000 |
| birch | Sönüş | `32x24/24/fine/1/broken` | 14 | 24, 9 | 12,0000 | 14,0000 | 2,0000 |
| birch | Sabit | `28x21/24/wide/0/exact` | 18 | — | 2,9919 | 3,2469 | 0,2550 |
| beech | Piksel | `28x21/24/fine/0/exact` | 9 | 17, 8 | 30,0000 | 36,0000 | 6,0000 |
| beech | Renk | `32x24/36/fine/1/exact` | 12 | 9, 14 | 46,0000 | 58,0000 | 12,0000 |
| beech | Kare | `28x21/36/fine/1/broken` | 12 | — | 11,3177 | 13,4295 | 2,1117 |
| beech | Zaman | `32x24/24/fine/0/exact` | 9 | — | 11,6417 | 12,9306 | 1,2890 |
| beech | Bölge | `32x24/36/fine/1/exact` | 12 | 21, 9 | 13,5163 | 16,6193 | 3,1030 |
| beech | Yanlış | `32x24/36/fine/1/exact` | 12 | 21, 9 | 13,5163 | 16,6193 | 3,1030 |
| beech | Açılma | `32x24/36/fine/1/broken` | 6 | 6, 9 | 19,0000 | 19,0000 | 0,0000 |
| beech | İlk | `28x21/24/fine/0/broken` | 9 | 13, 10 | 19,0000 | 18,0000 | -1,0000 |
| beech | Etkileşim | `32x24/24/fine/0/broken` | 9 | 13, 11 | 10,0000 | 11,0000 | 1,0000 |
| beech | Sönüş | `32x24/24/fine/1/broken` | 14 | 25, 10 | 11,0000 | 15,0000 | 4,0000 |
| beech | Sabit | `28x21/24/wide/1/exact` | 18 | — | 2,9919 | 3,2203 | 0,2285 |
| maple | Piksel | `28x21/24/fine/0/exact` | 9 | 17, 8 | 30,0000 | 36,0000 | 6,0000 |
| maple | Renk | `32x24/36/fine/1/exact` | 12 | 9, 14 | 46,0000 | 58,0000 | 12,0000 |
| maple | Kare | `28x21/36/fine/1/broken` | 12 | — | 11,3177 | 13,3415 | 2,0238 |
| maple | Zaman | `32x24/24/fine/0/exact` | 9 | — | 11,6417 | 12,8108 | 1,1691 |
| maple | Bölge | `32x24/36/fine/1/exact` | 12 | 21, 9 | 13,5163 | 16,5981 | 3,0818 |
| maple | Yanlış | `32x24/36/fine/1/exact` | 12 | 21, 9 | 13,5163 | 16,5981 | 3,0818 |
| maple | Açılma | `32x24/36/fine/1/broken` | 6 | 6, 9 | 19,0000 | 19,0000 | 0,0000 |
| maple | İlk | `28x21/24/fine/0/broken` | 9 | 13, 10 | 19,0000 | 18,0000 | -1,0000 |
| maple | Etkileşim | `32x24/24/fine/0/broken` | 9 | 13, 11 | 10,0000 | 11,0000 | 1,0000 |
| maple | Sönüş | `32x24/24/fine/1/broken` | 14 | 25, 10 | 11,0000 | 15,0000 | 4,0000 |
| maple | Sabit | `28x21/24/wide/1/exact` | 18 | — | 2,9919 | 3,2203 | 0,2285 |

### V3’e göre en büyük yerel artış

| Yöntem | Ölçü | Koşul | Kare | x, y | V3 | Aday | Fark |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ash | Piksel | `28x21/24/fine/0/broken` | 9 | 12, 11 | 24,0000 | 33,0000 | 9,0000 |
| ash | Renk | `32x24/36/fine/1/exact` | 12 | 9, 14 | 46,0000 | 58,0000 | 12,0000 |
| ash | Kare | `28x21/36/fine/1/broken` | 12 | — | 11,3177 | 13,5601 | 2,2423 |
| ash | Zaman | `28x21/36/fine/1/broken` | 13 | — | 6,2546 | 8,0574 | 1,8028 |
| ash | Bölge | `32x24/36/wide/0/exact` | 12 | 11, 12 | 1,9794 | 5,9653 | 3,9860 |
| ash | Yanlış | `32x24/36/wide/0/exact` | 12 | 11, 12 | 1,9794 | 5,9653 | 3,9860 |
| ash | Açılma | `28x21/36/fine/1/exact` | 15 | 15, 13 | 2,0000 | 7,0000 | 5,0000 |
| ash | İlk | `28x21/24/fine/1/exact` | 9 | 12, 9 | 1,0000 | 5,0000 | 4,0000 |
| ash | Etkileşim | `28x21/24/fine/0/broken` | 9 | 12, 9 | 1,0000 | 5,0000 | 4,0000 |
| ash | Sönüş | `28x21/36/fine/0/exact` | 19 | 18, 12 | 2,0000 | 6,0000 | 4,0000 |
| ash | Sabit | `32x24/24/fine/0/exact` | 18 | — | 1,5311 | 2,1424 | 0,6113 |
| birch | Piksel | `28x21/24/fine/0/broken` | 9 | 12, 11 | 24,0000 | 33,0000 | 9,0000 |
| birch | Renk | `32x24/36/fine/1/exact` | 12 | 9, 14 | 46,0000 | 58,0000 | 12,0000 |
| birch | Kare | `28x21/36/fine/1/broken` | 12 | — | 11,3177 | 13,4632 | 2,1455 |
| birch | Zaman | `28x21/36/fine/1/exact` | 13 | — | 6,1529 | 7,8929 | 1,7400 |
| birch | Bölge | `32x24/36/wide/0/exact` | 12 | 11, 12 | 1,9794 | 5,9653 | 3,9860 |
| birch | Yanlış | `32x24/36/wide/0/exact` | 12 | 11, 12 | 1,9794 | 5,9653 | 3,9860 |
| birch | Açılma | `28x21/36/fine/1/exact` | 15 | 15, 13 | 2,0000 | 7,0000 | 5,0000 |
| birch | İlk | `28x21/24/fine/1/exact` | 9 | 12, 9 | 1,0000 | 5,0000 | 4,0000 |
| birch | Etkileşim | `28x21/24/fine/0/broken` | 9 | 12, 9 | 1,0000 | 5,0000 | 4,0000 |
| birch | Sönüş | `28x21/36/fine/0/exact` | 19 | 18, 12 | 2,0000 | 6,0000 | 4,0000 |
| birch | Sabit | `32x24/24/fine/0/exact` | 18 | — | 1,5311 | 2,1424 | 0,6113 |
| beech | Piksel | `28x21/24/fine/0/broken` | 9 | 12, 11 | 24,0000 | 33,0000 | 9,0000 |
| beech | Renk | `32x24/36/fine/1/exact` | 12 | 9, 14 | 46,0000 | 58,0000 | 12,0000 |
| beech | Kare | `28x21/36/fine/1/broken` | 12 | — | 11,3177 | 13,4295 | 2,1117 |
| beech | Zaman | `28x21/36/fine/1/exact` | 13 | — | 6,1529 | 7,8301 | 1,6773 |
| beech | Bölge | `32x24/36/wide/0/exact` | 12 | 11, 12 | 1,9794 | 6,0978 | 4,1184 |
| beech | Yanlış | `32x24/36/wide/0/exact` | 12 | 11, 12 | 1,9794 | 6,0978 | 4,1184 |
| beech | Açılma | `28x21/36/fine/1/exact` | 15 | 15, 13 | 2,0000 | 7,0000 | 5,0000 |
| beech | İlk | `28x21/24/fine/1/exact` | 9 | 12, 9 | 1,0000 | 5,0000 | 4,0000 |
| beech | Etkileşim | `28x21/24/fine/0/broken` | 9 | 12, 9 | 1,0000 | 5,0000 | 4,0000 |
| beech | Sönüş | `28x21/36/wide/1/exact` | 19 | 6, 15 | 5,0000 | 9,0000 | 4,0000 |
| beech | Sabit | `32x24/24/fine/0/exact` | 18 | — | 1,5311 | 2,1401 | 0,6091 |
| maple | Piksel | `28x21/24/fine/0/broken` | 9 | 12, 11 | 24,0000 | 33,0000 | 9,0000 |
| maple | Renk | `32x24/36/fine/1/exact` | 12 | 9, 14 | 46,0000 | 58,0000 | 12,0000 |
| maple | Kare | `28x21/36/fine/1/broken` | 12 | — | 11,3177 | 13,3415 | 2,0238 |
| maple | Zaman | `28x21/36/fine/1/exact` | 13 | — | 6,1529 | 7,7602 | 1,6073 |
| maple | Bölge | `32x24/36/wide/0/exact` | 12 | 11, 12 | 1,9794 | 6,0978 | 4,1184 |
| maple | Yanlış | `32x24/36/wide/0/exact` | 12 | 11, 12 | 1,9794 | 6,0978 | 4,1184 |
| maple | Açılma | `28x21/36/fine/1/exact` | 15 | 15, 13 | 2,0000 | 7,0000 | 5,0000 |
| maple | İlk | `28x21/24/fine/1/exact` | 9 | 12, 9 | 1,0000 | 5,0000 | 4,0000 |
| maple | Etkileşim | `28x21/24/fine/0/broken` | 9 | 12, 9 | 1,0000 | 5,0000 | 4,0000 |
| maple | Sönüş | `28x21/36/wide/1/exact` | 19 | 6, 15 | 5,0000 | 9,0000 | 4,0000 |
| maple | Sabit | `32x24/24/fine/0/exact` | 18 | — | 1,5311 | 2,1401 | 0,6091 |

## Kayıt ve doğrulama

Adaylar ve ilk karşılaştırıcı 18f257f ile sabitlendi. İlk çağrı tek kareyi bile hesaplamadan durdu. Ortak sürücü model nesnesinde `q` ararken önbellek eklenen çağrıda bir ikili almıştı. Önbelleği model nesnesinin alanı olarak aktardık. Yapay veri testi bu kez ortak sürücüyü de çalıştırdı. Sahne, yöntemler ve ölçütler değişmedi. Düzeltme sonrasında tüm koşullar baştan ölçüldü.

| Kaynak | İlk SHA-256 | Ölçülen SHA-256 |
| --- | --- | --- |
| prism.py | `a1c28db74d5f73a211810aa81a71156f2acda10e16319ef4e788eb3d7a37f6c0` | `fb73a02cc5e45c1065dd1992838e8d1ae2adb243956cbe470c6ed2a671b42dfa` |
| test_prism.py | `de94b70c9627524982a27b1d85c17bd2294a180f95439850798eb978dec28d00` | `eab82e0587df39eedaf2a1ef3d7404d8a0268a2137796f62edb1ab04ded33371` |

Tek iş parçacığıyla CPU 1 üzerinde ana ölçüm 3 dakika 50 saniye sürdü. Dört akış toplam 2.082.816 piksel içeriyor. [Kayıt](evidence/prism.json) SHA-256 özeti `f66fe53de1bc627e0e30716a1b954fdb410fe4c27a34dcd0e6bc671a34ae795c`.

Üretici, yapay işlem ve kayıt için toplam 19 test geçti. En yüksek V3’e göre gerilemeleri içeren beş koşul ayrıca çalıştırıldı. Seçim kare, 5×5 bölge, tam güvende farklı rehberli bölge, ışık açıldığı andaki eş hata ve etkileşim ile son sabit kare grubunu kapsıyor. Dört akışta koşul kayıtları ve bu koşullara ait tepe adresleri birebir eşleşti. Tekrar 1 dakika 15 saniye sürdü. Ana ölçüm bir kez yapıldı.

```sh
source /workspace/scratch/env.sh
taskset -c 1 python3 -B -m unittest -v test_prism_scene test_prism
taskset -c 1 python3 -B test_prism.py --case 28x21/24/fine/0/broken 28x21/24/fine/1/exact 28x21/36/fine/1/broken 32x24/24/fine/0/exact 32x24/36/wide/0/exact
taskset -c 1 python3 -B prism.py --check
```

Son komut tüm ölçümü yeniden üretip mevcut kayıtla karşılaştırır. Ayrı bir kopyada yeni kayıt üretmek için `--check` çıkarılır. En yüksek 5×5 gerilemesinin koşulu ayrıca önbellek kullanılmadan tekrarlandı ve birebir eşleşti. Son sabit bölümde önceki ışık etkisi hem karakterli hem karaktersiz eşlerde iki kodlamada da tam sıfırdı.

```sh
taskset -c 1 python3 -B - <<'PY'
import json
from types import SimpleNamespace
from test_prism import c,replay
def display(t,m,check):
    m.memo.clear()
    return c.display(t,m,check)
stream = c.bind(c.stream,display=display)
case = c.bind(c.case,stream=stream)
model = SimpleNamespace(**dict(vars(c),case=case))
doc = json.loads(c.OUT.read_text())
for tag in ('event','wall'):
    for code in c.CODES:
        d = doc if tag=='event' else doc[tag]
        print(tag,code,max(max(x[code]['final']['post_rgb']) for x in d['cases'].values()))
c.bind(replay,c=model)(doc,"32x24/36/wide/0/exact")
print("Uncached replay matched.")
PY
```
