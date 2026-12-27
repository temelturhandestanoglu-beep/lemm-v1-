# Yüzeyin renk düzeni değişince beşli düzeltmeyi sınırlamak

**Önceki beşlide doku aramak düz duvarı ayırdı, aydınlanma kazancını azalttı.** D, düz duvarlarda ek k düzeltmesini tamamen kapattı. İki ağda da Aspen'le aynı RGB8 değerlerini üretti. Alt ağda V3'e göre iz ve zamansal RMS iyileşti. Base ağındaki iki düz duvar koşulunda RMS hâlâ V3'ün üzerinde. E, dokusuz bölgelerde eski düzeltmeyi koruduğu için alt düz 30'daki kötü pencereyi gideremedi. İki tanı da önceki beşli B'ye göre ışıkta iz ve RMS kaybetti.

[Ön kayıt](EXPOSUREPAIR-PLAN.md) `a4335cc` ile sabitlendi. [Ölçüm](evidence/exposurepair.json) aynı 384 × 216 çözünürlükte, 3,00 güçte ve iki vekil ağda yerel yazılımsal Vulkan ile yapıldı. Her yöntem ayrı çalıştırıldı. Fiziksel GPU, oyun veya süre ölçümü yok.

## Giriş ve düzeltme

[B yöntemindeki](LIGHTCOHERENCE.md) kB yalnız geçersiz geçmişte, hareket 0,25 pikselden azken, merkez ile (±4, ±4) çaprazlarının giriş farkları sonlu ve her köşenin merkezle RGB iç çarpımı pozitifken etkin olabilir. Merkez farkına göre yumuşak bir eşik ve beş farkın enerjisine göre uyum çarpanı da kB'de kalır. D ve E bunun üzerine tek birer çarpan ekler. Önceki ağ katkısı veya gösterim rengi yeni kararın girdisi olmaz.

`u` önceki BasePrev girişleri, `v` aynı ekran konumlarındaki güncel renklerdir. Ortak parlaklık ve renk ötelemesini gidermek için her beşlinin kendi RGB ortalaması çıkarılır. Beş konum üzerinden alınan toplamlar aşağıda gösterilmiştir. Yöntem B ile değişken adını ayırmak için güncel enerjiye V diyoruz.

    A = Σ ‖uᵢ − ort(u)‖²
    V = Σ ‖vᵢ − ort(v)‖²
    C = Σ (uᵢ − ort(u)) · (vᵢ − ort(v))
    N = 12 (0,75/255)²
    kD = kB × kırp(maks(C, 0)² / ((A + N)(V + N)), 0, 1)
    kE = kB × kırp(1 − (A + V − 2C) / (A + V + 2N), 0, 1)

Hesapta önce iki beşlinin kendi merkezleri çıkarıldı. Örneğin xᵢ = uᵢ − u₀ için A = Σ ‖xᵢ‖² − ‖Σ xᵢ‖²/5. Çapraz terim de aynı özdeşlikle hesaplandı. Bu sayede sabit bir beşli FP32'de doğrudan sıfır verir. A ve V alttan sıfırla sınırlı. Tüm toplamlar mevcut döngüde hesaplandı. Ek çarpan sonlu değilse uygulanacak k sıfır. N bir gürültü varsayımıdır.

D için ortak renk ötelemesi ve pozitif ölçek değişiminde C pozitif kalabilir. Her iki enerji gürültü payından büyükse çarpan bire yaklaşır. E ise ölçek değişiminde küçülür. Her iki beşli tek renk olduğunda D sıfır, E bir verir.

## Hangi düzeltmeler etkin kaldı?

Sayımlar yalnız kB > 0 olan merkezlerdedir. Bu kayıtların hepsi altı açık yaşın ilkinde. D ve E sayıları yeni k değerinin FP32'de pozitif olduğu merkezlerdir. Son iki sütun, kB kümesinde ek çarpanın 255 katının bayta yuvarlanmış yüzde 5 / 50 / 95 değerleridir. Sıfıra yuvarlanan küçük pozitif değerler de etkinlik sayımına girer.

| Ağ ve koşul | B etkin | Yalnız u sabit | İkisi sabit | D etkin | E etkin | 255 × D | 255 × E |
|---|---:|---:|---:|---:|---:|---:|---:|
| base düz 30 | 2.196 | 1.038 | 1.158 | 0 | 2.196 | 0 / 0 / 0 | 201 / 255 / 255 |
| base düz 60 | 57 | 0 | 57 | 0 | 57 | 0 / 0 / 0 | 255 / 255 / 255 |
| base dokulu 30 | 2.432 | 453 | 0 | 942 | 1.408 | 0 / 0 / 52 | 0 / 2 / 105 |
| base ışık | 77.044 | 0 | 0 | 77.044 | 77.044 | 168 / 231 / 251 | 173 / 177 / 184 |
| alt düz 30 | 2.196 | 1.038 | 1.158 | 0 | 2.196 | 0 / 0 / 0 | 201 / 255 / 255 |
| alt düz 60 | 57 | 0 | 57 | 0 | 57 | 0 / 0 / 0 | 255 / 255 / 255 |
| alt dokulu 30 | 2.441 | 447 | 0 | 947 | 1.408 | 0 / 0 / 53 | 0 / 2 / 105 |
| alt ışık | 77.044 | 0 | 0 | 77.044 | 77.044 | 168 / 231 / 251 | 173 / 177 / 184 |

Düz 30'da önceki beşlinin sabit kaldığı 2.196 merkezin 1.158'inde güncel beşli de sabit. Düz 60'ta 57 merkezin tamamında ikisi de sabit. Işıkta 77.044 merkezin tamamında iki enerji ve C pozitif. D'nin ışık çarpanı ortancası E'den daha yüksek.

Koyu dokuda D, base ağında 942, alt ağda 947 merkezde pozitif kaldı. Bunların yalnız 15 ve 43'ünde Aspen'e göre en az bir RGB8 kanalı değişti. E için aynı sayılar 1.408 ve 1.408 etkin merkezde 43 ve 147 değişim.

## Ortalama iz ve zamansal RMS

Her hücre **ortalama mutlak iz / zamansal RMS** biçimindedir. İşaretli hata olaylı ve olaysız eş arasındaki RGB8 kanal farkı. İz altı yaştaki mutlak hatanın ortalaması. Zamansal RMS ardışık beş adımdaki işaretli hata farklarının kare ortalamasının kökü. Birim RGB8 kodu. Düşük değer daha iyidir.

| Ağ ve koşul | V3 | Beech | Aspen | Rowan | B | D | E |
|---|---:|---:|---:|---:|---:|---:|---:|
| base düz 30 | 0,12428 / 0,19408 | 0,06587 / 0,23136 | 0,05399 / 0,20930 | 0,05355 / 0,20843 | 0,05390 / 0,20990 | 0,05399 / 0,20930 | 0,05402 / 0,20948 |
| base düz 60 | 0,15399 / 0,13852 | 0,04564 / 0,14286 | 0,04455 / 0,19547 | 0,04191 / 0,19100 | 0,04455 / 0,19547 | 0,04455 / 0,19547 | 0,04455 / 0,19547 |
| base dokulu 30 | 0,89595 / 0,60980 | 0,64118 / 0,58530 | 0,49317 / 0,58544 | 0,49137 / 0,58104 | 0,49211 / 0,58351 | 0,49311 / 0,58537 | 0,49302 / 0,58517 |
| base ışık | 0,91545 / 1,33713 | 0,56919 / 0,97677 | 0,43197 / 0,90838 | 0,40967 / 0,82856 | 0,41234 / 0,83815 | 0,41542 / 0,84968 | 0,42043 / 0,86748 |
| alt düz 30 | 0,07636 / 0,25309 | 0,05545 / 0,21864 | 0,06805 / 0,18882 | 0,13785 / 0,38949 | 0,08429 / 0,24476 | 0,06805 / 0,18882 | 0,08387 / 0,24364 |
| alt düz 60 | 0,05667 / 0,20415 | 0,03068 / 0,16740 | 0,05007 / 0,16190 | 0,16619 / 0,48965 | 0,05162 / 0,16757 | 0,05007 / 0,16190 | 0,05162 / 0,16757 |
| alt dokulu 30 | 0,72260 / 0,65703 | 0,56375 / 0,62353 | 0,40306 / 0,60156 | 0,40727 / 0,62833 | 0,40358 / 0,60342 | 0,40306 / 0,60154 | 0,40301 / 0,60145 |
| alt ışık | 0,68943 / 1,08839 | 0,42986 / 0,81200 | 0,31104 / 0,72326 | 0,27372 / 0,56912 | 0,27861 / 0,58432 | 0,28464 / 0,60392 | 0,29350 / 0,63662 |

## B'nin Aspen'e göre kaybı ve kazancı

Her merkez ve geçiş için zamansal kare hatanın üç kanallık toplamı hesaplandı. B'nin Aspen'den fazla hatası kayıp, eksik hatası kazanç. Geri alınan kayıp eski kayıpla, korunan kazanç eski kazançla sınırlı. İki uçtan da kötü veya iyi sonuçlar ek kayıp veya ek kazanç olarak ayrı tutuldu. Birim kod². Her tanı için kalan kayıp artı ek kayıp eksi korunan ve ek kazançlar, o tanının Aspen'e göre net farkını verir.

| Ağ ve koşul | B kayıp / kazanç | D geri alınan / korunan | E geri alınan / korunan | D ek kayıp / kazanç | E ek kayıp / kazanç |
|---|---:|---:|---:|---:|---:|
| base düz 30 | 77 / 35 | 77 / 0 | 25 / 35 | 0 / 0 | 2 / 6 |
| base düz 60 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| base dokulu 30 | 161 / 540 | 156 / 20 | 148 / 65 | 0 / 0 | 0 / 1 |
| base ışık | 3.632 / 145.389 | 640 / 122.115 | 1.385 / 86.294 | 459 / 608 | 1.098 / 1.003 |
| alt düz 30 | 4.088 / 24 | 4.088 / 0 | 92 / 23 | 0 / 0 | 0 / 0 |
| alt düz 60 | 133 / 0 | 133 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| alt dokulu 30 | 1.181 / 804 | 1.158 / 17 | 1.105 / 74 | 2 / 11 | 7 / 31 |
| alt ışık | 10.624 / 220.591 | 994 / 192.956 | 2.673 / 146.278 | 1.344 / 1.067 | 4.431 / 2.266 |

D, B'nin ışık kazancının base ağında %84,0'ını ve alt ağda %87,5'ini korudu. E için oranlar %59,4 ve %66,3. Buradaki payda B'nin Aspen'e göre tüm brüt kazancı. Rowan'ın Aspen'e göre brüt kazancı payda alındığında D için %74,3 ve %80,0, E için %52,5 ve %61,1 kaldı. Kayıt iki karşılaştırmayı ayrı ayrı içerir.

Koyu dokuda D, B'nin brüt kazancının yalnız %3,7 ve %2,1'ini koruyabildi. Alt ağda 1.181 kod² kaybın 1.158'ini de geri aldı. Bu nedenle alt dokuda RMS düşerken base dokuda arttı. V3'e göre iki tanının da dokudaki RMS'si daha düşük.

## Geçişler

B, D ve E yalnız birinci yaşta açık olduğundan altı açık yaş içinde kapalıdan açığa veya açık kalmaya ait adım yok. Bu üç yöntemin Aspen'den tüm zamansal farkı kendi kapanışlarında. İlk açık yaştan önceki olaylı kare hesaba katılmadı.

Karşılaştırmayı özgün Rowan'ın k işaretine göre de ayırdık. Her hücre **açılma / kapanma / iki uçta da açık** geçişlerinde Aspen'e göre kare hata farkı, kod². Rowan'ın iki uçta da kapalı olduğu yerlerde fark sıfır.

| Ağ ve koşul | Rowan | B | D | E |
|---|---:|---:|---:|---:|
| base düz 30 | −56 / −5 / 0 | 0 / +42 / 0 | 0 / 0 / 0 | 0 / +13 / 0 |
| base düz 60 | −127 / +4 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| base dokulu 30 | −94 / −745 / −21 | 0 / −349 / −30 | 0 / −16 / +1 | 0 / −54 / +1 |
| base ışık | 0 / −160.231 / 0 | 0 / −141.757 / 0 | 0 / −119.272 / 0 | 0 / −83.952 / 0 |
| alt düz 30 | +3.786 / +15.661 / 0 | 0 / +4.064 / 0 | 0 / 0 / 0 | 0 / +3.973 / 0 |
| alt düz 60 | +5.368 / +9.834 / 0 | 0 / +133 / 0 | 0 / 0 / 0 | 0 / +133 / 0 |
| alt dokulu 30 | +3.569 / +1.525 / +424 | 0 / +371 / +6 | 0 / −4 / +1 | 0 / −23 / +1 |
| alt ışık | 0 / −230.227 / 0 | 0 / −209.967 / 0 | 0 / −183.049 / 0 | 0 / −136.162 / 0 |

Aşağıdaki her hücrede ilk sayı özgün k pozitifken bir sonraki yaşta geçerli duvar koşuluna geçen alt kümenin kare hata farkı. Bu, yukarıdaki kapanışın içindeki paydır. İkinci sayı tüm adımlarda hatanın sıfırdan uzaklaştığı kanal kodlarının toplam farkı. İşaret değişiminde yeni hatanın mutlak değeri sayılır. İki ölçüde de başvuru Aspen.

| Ağ ve koşul | Rowan | B | D | E |
|---|---:|---:|---:|---:|
| base düz 30 | −74 / −21 | +6 / +30 | 0 / 0 | −3 / +3 |
| base düz 60 | −48 / −26 | 0 / 0 | 0 / 0 | 0 / 0 |
| base dokulu 30 | −389 / +69 | −177 / +54 | −5 / +3 | −15 / +4 |
| base ışık | −159.883 / −1.675 | −141.433 / −1.420 | −118.977 / −1.113 | −83.744 / −760 |
| alt düz 30 | +10.576 / +5.543 | +1.238 / +399 | 0 / 0 | +1.232 / +396 |
| alt düz 60 | +4.748 / +5.164 | 0 / 0 | 0 / 0 | 0 / 0 |
| alt dokulu 30 | +1.332 / +1.021 | +226 / +17 | 0 / −4 | 0 / −7 |
| alt ışık | −231.940 / +1.429 | −211.575 / +1.684 | −184.448 / +1.815 | −137.312 / +1.783 |

## Yerel artışlar

V3'e göre en yüksek **tek piksel / 5 × 5 pencere** zamansal kare hata artışı, kod². Penceredeki 25 merkez aynı yaş ve karede olmalıdır. Her yöntemin en kötü konumu ayrı belirlenir.

| Ağ ve koşul | Aspen | Rowan | B | D | E |
|---|---:|---:|---:|---:|---:|
| base düz 30 | 3 / 56 | 3 / 51 | 3 / 51 | 3 / 56 | 3 / 51 |
| base düz 60 | 4 / 50 | 4 / 50 | 4 / 50 | 4 / 50 | 4 / 50 |
| base dokulu 30 | 39 / 143 | 39 / 143 | 39 / 143 | 39 / 143 | 39 / 143 |
| base ışık | 64 / 158 | 45 / 60 | 45 / 63 | 45 / 102 | 45 / 135 |
| alt düz 30 | 2 / 34 | 3 / 75 | 3 / 75 | 2 / 34 | 3 / 75 |
| alt düz 60 | 1 / 25 | 6 / 75 | 3 / 25 | 1 / 25 | 3 / 25 |
| alt dokulu 30 | 25 / 89 | 28 / 187 | 28 / 89 | 25 / 89 | 25 / 89 |
| alt ışık | 39 / 432 | 39 / 432 | 39 / 432 | 39 / 432 | 39 / 432 |

Alt düz 30'da B'nin (56, 85) merkezli penceresinde 3. karede V3, Aspen ve D'nin kare hata toplamı sıfır, Rowan, B ve E'nin 75 kod². D'nin bu koşuldaki en kötü penceresi 6. karede (110, 104) konumunda +34 kod². Base ışıkta 7. karede (107, 71) konumunda V3'e göre artış B için 63, D için 91, E için 135 kod². D'nin tepe artışı aynı karede (107, 74) konumunda 102 kod². Alt ışıkta 7. karede (371, 205) konumundaki 432 kod² artış üçünde de kaldı.

## Statik maliyet

Derlenen iki SPIR-V sürümünde ayrı sayımlar aşağıda. Eğik çizgiden önce normal sürüm, sonra `NR_STYLE_GRADE_CLOSED` sürümü var. Okuma ve yazma yalnız görüntü erişimlerini sayar.

| Yöntem | Matematik | B'ye ek | Dal | Okuma | Yazma | Bariyer |
|---|---:|---:|---:|---:|---:|---:|
| Rowan | 2.038 / 2.055 | −16 | 475 / 487 | 173 / 173 | 47 / 47 | 18 / 18 |
| B | 2.054 / 2.071 | 0 | 486 / 498 | 173 / 173 | 47 / 47 | 18 / 18 |
| D | 2.083 / 2.100 | +29 | 490 / 502 | 173 / 173 | 47 / 47 | 18 / 18 |
| E | 2.084 / 2.101 | +30 | 490 / 502 | 173 / 173 | 47 / 47 | 18 / 18 |

D ve E için B'nin üzerine dörder dal geliyor. Döngüdeki tekrarlar, yerel değişken yükleri ve yazmaları, fiziksel bellek trafiği ve GPU süresi bu tabloda ölçülmüyor. Statik sayımlar hız garantisi vermez.

## Ölçüm sınırları ve denetimler

- Mesa 25.2.8, llvmpipe LLVM 20.1.2. İki ağ × dört koşul × iki eş × 12 kare × dört yol = 768 yeni kare. Yollar V3, D, E ve işaretleri döndüren ayrı bir gözlem kopyası. Sonuncusu kalite hesabına girmiyor.
- Önceki [yüzey](BOUGHSURFACE.md) ve [beşli](LIGHTCOHERENCE.md) kayıtlarının ham çıktıları, temiz kaynakları ve ikili dosyaları SHA-256 ile eşleştirildi. V3'ün tekrarında 7.497.648 RGB8 kanalı ve 24 ölçüm satırı önceki kayıtla aynı. Beech, Aspen, Rowan ve B'nin aynı çalışmadaki eski girdileri ve hata toplamları korundu. Önceki CI kontrolleri bu yerel tanıların CI'da çalıştığı anlamına gelmez.
- Gözlem kopyası kB > 0 işaretini önceki ölçümle konum ve yaş bazında doğruladı. Geçerli geçmişte Rowan'dan, olaysız eşte veya kB kapalıyken B'den, her tanının kendi k değeri sıfırken Aspen'den fark çıkan RGB8 kanal sayısı sıfırdı. E çarpanı tam bir olduğunda da B'den fark yoktu.
- `profile` beşli kümesini iki enerjinin sıfır olmasına ve C'nin işaretine göre ayırıyor. `gate` her yöntemin kendi açılma ve kapanışlarını, `stages` ise aynı geçişleri özgün Rowan durumuyla veriyor. Burada 1 pozitif k, 2 geçerli duvar koşulu ve 0 ikisinin de yokluğu. `budget` mutlak iz, zamansal kare hata ve sıfırdan uzaklaşma için iki ayrı başvuruyu saklıyor. `contrasts` sağ yöntem eksi sol yöntem. `windows` aynı tepe konumundaki tüm yöntemleri, `spots` altı yaştaki işaretli hataları veriyor. Koordinat ve kareler sıfırdan, yaş birden başlıyor.
- Ölçülen beşli düzeni aynı malzemenin sürdüğünü kanıtlamaz. Sabit renkteki bir yüzey üzerindeki genel ışık artışının D ile bastırılması da mümkün. Tek aydınlanma deseni, iki vekil ağ ve kısa hareketlerde görülen ayrım bu olasılığı sınamadı. Yeni bir aday seçilmedi.

## Tekrar

[Denetim betiği](test_exposurepair.py) ham dosyalar olmadan çalışır. [Tam ölçüm](exposurepair.py) için Odak dizininde [yüzey](BOUGHSURFACE.md) ve [beşli](LIGHTCOHERENCE.md) kayıtlarını oluştururken kullanılan sürücü ortamı, `v3`, `result` ve `light` dizinleri gerekir. [Plan](EXPOSUREPAIR-PLAN.md) SHA-256 `d5e2e773dc923bce891abee5cda76ef6320eff05407cbc69cd23dedd17adc581`. B'nin kaynak ölçüm özeti `4a7b0539c98efab4b493faeaca3f82108fecbdba3ce99072c7792f6ff7d0924a`.

```bash
set -euo pipefail
taskset -c 3 python3 -B test_exposurepair.py
export TMPDIR=/workspace/scratch/exposurepair
mkdir -p "$TMPDIR"
log=$(mktemp)
taskset -c 3 python3 -B exposurepair.py --capture "$v3" "$result" "$light" | tee "$log"
new=$(head -1 "$log")
taskset -c 3 python3 -B exposurepair.py --collect "$new" "$result" "$light"
taskset -c 3 python3 -B test_exposurepair.py
```
