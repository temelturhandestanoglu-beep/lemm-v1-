# Önceden bulunan iki katkı farkı ile k düzeltmesini sınırlama

**İki sınır da alt ağda düz duvar kaybının çoğunu giderdi. Aynı anda aydınlanmadaki kazancın çoğunu sildi.** Base ağın düz duvarlarında iki hızda da zamansal RMS, V3'ün üzerinde kaldı. Bu bulgu, ek k düzeltmesinin tek başına tüm düz duvar sorunlarını açıklamadığını gösteriyor.

[A ve B'nin önceden belirlenmiş hesabında](PAIRSUPPORT-PLAN.md) d güncel fazın katkısı eksi diğer fazın katkısı, v bu farkın tahmini. h = kırp(1−‖d−v‖²/maks(‖d‖², 10⁻¹²), 0, 1).

* **A, duvar öncesi çift** (`preserved`). Duvar öncesi ve sonrası katkı farklarını post işleminden geçmiş hâlleriyle karşılaştırır. Aynı farkı duvar öncesi çift de taşıyorsa k azalır. Yeni katsayı k(1−h).
* **B, yerleşmiş çevre** (`settled`). Duvar işleminden sonra, post öncesinde eldeki iki katkıyı aynı ölçekteki wall.own ve wall.its ile karşılaştırır. Yeni katsayı k(1−s h), s kırpılmış wall.known değeridir. Çevre desteği sıfırsa k korunur.

İki tanıda da yalnız bu katsayı değişti. Aspen aynı gösterim hesabında ek k düzeltmesi olmayan üye, Rowan düzeltmeyi uygulayan üyedir. Buradaki v, önceki karenin aynı konumdaki gerçek çıktısı değildir.

## Ortalama iz ve zamansal RMS

Her hücre **ortalama mutlak iz / zamansal RMS** biçimindedir. İşaretli hata olaylı ve olaysız eş arasındaki RGB8 kanal farkı. İz altı yaştaki mutlak hatanın ortalaması. Zamansal RMS ardışık beş adımdaki işaretli hata farklarının kare ortalamasının kökü. Birim RGB8 kodu. Düşük değer daha iyidir.

| Ağ ve koşul | V3 | Beech | Aspen | Rowan | A | B |
|---|---:|---:|---:|---:|---:|---:|
| base düz 30 | 0,12428 / 0,19408 | 0,06587 / 0,23136 | 0,05399 / 0,20930 | 0,05355 / 0,20843 | 0,05399 / 0,20928 | 0,05399 / 0,20930 |
| base düz 60 | 0,15399 / 0,13852 | 0,04564 / 0,14286 | 0,04455 / 0,19547 | 0,04191 / 0,19100 | 0,04454 / 0,19547 | 0,04455 / 0,19547 |
| base dokulu 30 | 0,89595 / 0,60980 | 0,64118 / 0,58530 | 0,49317 / 0,58544 | 0,49137 / 0,58104 | 0,49270 / 0,58409 | 0,49201 / 0,58265 |
| base ışık | 0,91545 / 1,33713 | 0,56919 / 0,97677 | 0,43197 / 0,90838 | 0,40967 / 0,82856 | 0,43172 / 0,90707 | 0,42609 / 0,89153 |
| alt düz 30 | 0,07636 / 0,25309 | 0,05545 / 0,21864 | 0,06805 / 0,18882 | 0,13785 / 0,38949 | 0,06862 / 0,19173 | 0,06819 / 0,18922 |
| alt düz 60 | 0,05667 / 0,20415 | 0,03068 / 0,16740 | 0,05007 / 0,16190 | 0,16619 / 0,48965 | 0,05042 / 0,16147 | 0,05008 / 0,16186 |
| alt dokulu 30 | 0,72260 / 0,65703 | 0,56375 / 0,62353 | 0,40306 / 0,60156 | 0,40727 / 0,62833 | 0,40261 / 0,60053 | 0,40290 / 0,60406 |
| alt ışık | 0,68943 / 1,08839 | 0,42986 / 0,81200 | 0,31104 / 0,72326 | 0,27372 / 0,56912 | 0,31136 / 0,72159 | 0,30428 / 0,69764 |

## Kayıp ve kazanç nerede kaldı?

Her merkezde tek geçişin üç kanallı kare hata toplamı alınır. Rowan'ın Aspen'den fazla kare hatası kayıp, eksik olanı kazançtır. Her tanının geri aldığı kayıp o geçişteki eski kayıpla sınırlanır. Korunan kazanç da eski kazancı aşamaz. İki eski uçtan da kötü veya iyi sonuçlar ayrı ek kayıp ve ek kazançtır. Aşağıdaki sayılar kod² toplamıdır.

| Ağ ve koşul | Rowan kayıp / kazanç | A geri alınan / korunan | B geri alınan / korunan | A ek kayıp / ek kazanç | B ek kayıp / ek kazanç |
|---|---:|---:|---:|---:|---:|
| base düz 30 | 183 / 244 | 180 / 4 | 183 / 0 | 0 / 0 | 0 / 0 |
| base düz 60 | 141 / 264 | 140 / 1 | 141 / 0 | 0 / 0 | 0 / 0 |
| base dokulu 30 | 518 / 1.378 | 475 / 305 | 347 / 715 | 4 / 8 | 3 / 5 |
| base ışık | 3.597 / 163.828 | 3.354 / 3.402 | 2.406 / 36.345 | 572 / 167 | 441 / 348 |
| alt düz 30 | 19.792 / 345 | 19.602 / 15 | 19.761 / 8 | 19 / 9 | 4 / 2 |
| alt düz 60 | 15.204 / 2 | 15.192 / 1 | 15.204 / 1 | 0 / 21 | 0 / 0 |
| alt dokulu 30 | 9.617 / 4.099 | 9.440 / 332 | 8.146 / 910 | 20 / 72 | 81 / 137 |
| alt ışık | 10.317 / 240.544 | 9.049 / 8.105 | 3.158 / 53.983 | 4.489 / 454 | 5.364 / 619 |

Tanı ile Aspen arasındaki net fark, geri alınamayan kayıp artı ek kayıp eksi korunan kazanç eksi ek kazançtır. Bütün satırlarda bu eşitlik ayrı ayrı doğrulandı. Aynı hesap mutlak iz ve sıfırdan uzaklaşma için de kayıtta var.

## Açılma, kapanma ve sıfırdan uzaklaşma

Her hücrede **k açılışı / k kapanışı / her iki uçta k pozitif** geçişlerinin Aspen'e göre zamansal kare hata farkı verilir. Birim kod². Maskeler özgün Rowan'ın k > 0 işaretinden gelir. Yeni k değeri ayrıca okunmadı. İki uçta da k sıfırsa fark yoktur.

| Ağ ve koşul | Rowan | A | B |
|---|---:|---:|---:|
| base düz 30 | −56 / −5 / 0 | 0 / −1 / 0 | 0 / 0 / 0 |
| base düz 60 | −127 / +4 / 0 | −1 / +1 / 0 | 0 / 0 / 0 |
| base dokulu 30 | −94 / −745 / −21 | +5 / −259 / −12 | +8 / −546 / −8 |
| base ışık | 0 / −160.231 / 0 | 0 / −2.754 / 0 | 0 / −35.061 / 0 |
| alt düz 30 | +3.786 / +15.661 / 0 | +26 / +159 / 0 | −3 / +28 / 0 |
| alt düz 60 | +5.368 / +9.834 / 0 | +2 / −12 / 0 | 0 / −1 / 0 |
| alt dokulu 30 | +3.569 / +1.525 / +424 | +9 / −231 / +15 | +487 / −75 / +93 |
| alt ışık | 0 / −230.227 / 0 | 0 / −2.802 / 0 | 0 / −42.079 / 0 |

Her hücrede **duvara geçişte kare hata farkı / tüm geçişlerde sıfırdan uzaklaşma farkı** bulunur. Birinci sayı k pozitifken sonraki yaşta geçerli duvar koşulunun sağlandığı alt kümedir. Bu, yukarıdaki kapanışın içindeki paydır. İkinci sayı önceki hatanın mutlak değerinden uzaklaşan kanal hareketini toplar. İşaret değişiminde yeni hatanın mutlak değeri sayılır. Birimler sırasıyla kod² ve kanal kodudur. Her iki sayı da Aspen'e göredir.

| Ağ ve koşul | Rowan | A | B |
|---|---:|---:|---:|
| base düz 30 | −74 / −21 | −2 / −1 | 0 / 0 |
| base düz 60 | −48 / −26 | 0 / 0 | 0 / 0 |
| base dokulu 30 | −389 / +69 | −106 / +2 | −315 / +24 |
| base ışık | −159.883 / −1.675 | −2.754 / −70 | −34.717 / −310 |
| alt düz 30 | +10.576 / +5.543 | +146 / +62 | +28 / +8 |
| alt düz 60 | +4.748 / +5.164 | +3 / −18 | 0 / −1 |
| alt dokulu 30 | +1.332 / +1.021 | −28 / −16 | +40 / +81 |
| alt ışık | −231.940 / +1.429 | −2.802 / +84 | −43.789 / +740 |

## Yerel artışlar

V3'e göre en yüksek **tek piksel / 5 × 5 pencere** zamansal kare hata artışı, kod². Penceredeki 25 merkez aynı yaş ve karede olmalıdır. Her yöntemin en kötü konumu ayrı belirlenir.

| Ağ ve koşul | Aspen | Rowan | A | B |
|---|---:|---:|---:|---:|
| base düz 30 | 3 / 56 | 3 / 51 | 3 / 55 | 3 / 56 |
| base düz 60 | 4 / 50 | 4 / 50 | 4 / 50 | 4 / 50 |
| base dokulu 30 | 39 / 143 | 39 / 143 | 39 / 143 | 39 / 143 |
| base ışık | 64 / 158 | 45 / 60 | 45 / 152 | 56 / 132 |
| alt düz 30 | 2 / 34 | 3 / 75 | 2 / 34 | 2 / 34 |
| alt düz 60 | 1 / 25 | 6 / 75 | 1 / 25 | 1 / 25 |
| alt dokulu 30 | 25 / 89 | 28 / 187 | 25 / 89 | 28 / 89 |
| alt ışık | 39 / 432 | 39 / 432 | 39 / 432 | 39 / 432 |

### Aynı konumdaki farklar

* Alt düz 60'ta (41,67) penceresi, 2. kare. V3 ve Beech'te sıfır, Aspen'de 8 ve Rowan'da 75 kod² olan hata, A'da 9 ve B'de 8 oldu. İlk uçta k sıfır. İkinci uçta Rowan'da 25 merkezin tamamında k pozitif. İki uçta da geçerli duvar koşulu kapalı. Tüm kesitte B, altı yaş boyunca Aspen'den yalnız bir merkezde ayrıldı.
* Alt dokuda Rowan'ın en kötü (129,56) penceresinde 6. karede V3'e göre ek 187 kod², A'da 43 ve B'de 51'e indi. İki tanının yeni tepesi aynı karede (109,74) konumunda +89 kod². Bu konumda iki yaşın tamamında k kapalı. Alt dokuda A'nın toplam zamansal kare hatası Aspen'e göre 207 kod² daha az, B'ninki 505 kod² daha fazla. Tepe değerlerinin eşleşmesi aynı toplamı vermiyor.
* Base aydınlanmada Rowan'ın V3'e göre en büyük pencere artışı +60 kod² iken A +152 ve B +132 oldu. Alt ışıkta (371,205) ve 7. karede +432 kod² tepe dördünde de kaldı. İki ışık satırında B, A'dan daha fazla Rowan kazancı korudu. Buna rağmen B'nin koruduğu brüt kazanç her iki ağda da dörtte birin altında.
* Base düz 60'ta (68,100) penceresinde V3 ve Beech'in hatası sıfır. Aspen, Rowan ve iki tanının hatası 50 kod². İki tanının da bu konumu düzeltememesi, k miktarını tek başına sınırlamanın sınırını gösteriyor.

## Kaynaklar ve sınırlar

[Ölçüm öncesi tanım](PAIRSUPPORT-PLAN.md) SHA-256 `4d1fd2ac6d74dc8f6ed191771186a74a9717bcf4ec94aa6ddad48d8de3997a00`. [Betik](pairsupport.py), [ham toplamlar](evidence/pairsupport.json) ve [denetim](test_pairsupport.py) aynı tanıma bağlı. İki kopya da Rowan'da yalnız k miktarını değiştirir. Üretim yoluna veya adaylara eklenmedi. Yerel yazılımsal Vulkan testi fiziksel GPU, oyun kalitesi veya süre sonucu vermez.

Yerel Mesa 25.2.8 ve llvmpipe LLVM 20.1.2. Güç 3,00, 384 × 216, iki ağ × dört koşul × iki eş × üç yol × 12 kare = **576 yeni kare**. Yollar V3 ile A ve B. V3, Beech, Aspen ve Rowan dondurulmuş [yüzey kaydından](BOUGHSURFACE.md) ham çıktılarıyla alındı. Tekrarlanan V3'ün örneklenmiş 7.497.648 kanalı ve 24 satırı birebir eşleşti. Önceki kontrol ve aday satırlarının CI ile eşleşmesi yeniden denetlendi. Yeni iki tanı yalnız yerelde çalıştı. Olaysız eşlerde ve özgün k sıfırken Rowan'dan ayrılan RGB8 kanalı yoktu.

Normal Vulkan SPIR-V'sinde Rowan, A ve B sırasıyla 2.038, 2.053 ve 2.051 matematik komutu içeriyor. Üçünde de 173 görüntü okuma, 47 görüntü yazma ve 18 bariyer var. Kapalı stil derlemesinde de aynı görüntü ve bariyer sayıları doğrulandı. Bu sayılar derlenmiş kodun statik incelemesinden gelir.

`budget` kayıp ve kazançları yaşa göre ayırır. `stages` içinde 0 iki koşul da kapalı, 1 özgün k pozitif, 2 geçerli duvar koşulu. `contrasts` sağ yöntem eksi sol yöntemdir. Buradaki 00, 01, 10, 11 yalnız k işaretini kullanır. `windows` tepe penceresindeki tüm yöntemleri aynı merkezlerde karşılaştırır. `spots` merkezdeki altı işaretli hatayı, fazı ve özgün k baytını verir. Kayıt orijinal k'yı ve değişikliklerin sonuçlarını ölçer. h ile değiştirilmiş k'nın piksel başına büyüklüğü için ayrıca bir ölçüm yapılmadı.

## Tekrar

Odak dizininde kayıt için ilk komut yeterlidir. Tam ölçümde [Bough yüzey ölçümünün](BOUGHSURFACE.md) yerel sürücü ortamını ve aynı `v3`, `result` dizinlerini kullanın. `result` önceki kayıttaki dosya özetleriyle eşleşen ham .bin dosyaları ve temiz çekirdekleri içerir.

```bash
taskset -c 3 python3 -B test_pairsupport.py
export TMPDIR=/workspace/scratch/pairsupport
mkdir -p "$TMPDIR"
log=$(mktemp)
taskset -c 3 python3 -B pairsupport.py --capture "$v3" "$result" | tee "$log"
support=$(head -1 "$log")
taskset -c 3 python3 -B pairsupport.py --collect "$support" "$result"
taskset -c 3 python3 -B test_pairsupport.py
```
