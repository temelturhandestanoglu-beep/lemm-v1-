# Açılan duvar ve ışığı giriş renkleriyle ayırma

[Önceki tanıda](PAIRSUPPORT.md) düz duvar hatası azalırken aydınlanmada Rowan'ın kazancının çoğu kayboldu. Bu kez [önceden sabitlenen iki koşulu](LIGHTCOHERENCE-PLAN.md) yalnız Rowan'ın k katsayısına uyguladık. Aspen, aynı renk ve parlaklık hesabında ek k düzeltmesi bulunmayan üye.

**A, tek merkez** güncel ve önceki giriş arasındaki en büyük mutlak RGB kanal farkını C koduyla ölçer. C en fazla 0,75 iken k sıfır, en az 2,5 iken özgün k korunur. Arada smoothstep kullanılır.

**B, beş konum** merkez ve dört çaprazda (±4,±4) güncel girişten aynı ekran koordinatındaki önceki girişi çıkarır. Merkez değişiminin her köşe değişimiyle RGB iç çarpımı pozitif olmalıdır. Bu koşul sağlanmazsa k sıfırdır. Sağlanırsa A'daki katsayı ayrıca h ile çarpılır.

    T = Σ Δᵢ
    E = Σ ‖Δᵢ‖²
    h = kırp((‖T‖² − E) / (4 (E + 15 (0,75/255)²)), 0, 1)

İki tanı da geçersiz geçmişte, 0,25 pikselden düşük harekette ve gerekli karşılaştırmalar sonluysa çalışır. Diğer durumlarda ek k sıfırdır. Geçerli geçmişte özgün k zaten sıfır. Kopyalar `joined` içinde hazır `before` dizisini ve o konumların güncel giriş rengini kullanır. Yeni kararda önceki ağ artışları, çıkış RGB'si veya taşınmış geçmiş katkıları kullanılmaz. BasePrev yalnız fotometrik değişim ölçümüne girer. Bu işlem önceki RGB'yi gösterime taşımaz.

## Hangi merkezlerde işlem açık kaldı?

İlk sütun k > 0 olan merkezlerin ilk üç yaşını gösterir. Sonraki üç yaşta k pozitif değil. A ve B sütunları her tanının **yeni** katsayısının pozitif kaldığı üç yaşı gösterir. Bu işaretler FP32 karşılaştırmasından gelir. Son iki sütunda özgün k'nın ilk yaşta pozitif olduğu merkezlerde ölçülen C ve 255h baytlarının yüzde 5 / 50 / 95 değerleri bulunur. C yalnız karşılaştırması bilinen merkezlerden, h ise yalnız dört köşenin de merkezle aynı yönde değiştiği merkezlerden alınır. Bu küme boşsa çizgi kullanıldı.

| Ağ ve koşul | Rowan | A | B | C kodu | 255h |
|---|---:|---:|---:|---:|---:|
| base düz 30 | 5.586 / 3.230 / 0 | 5.586 / 0 / 0 | 2.196 / 0 / 0 | 206 / 208 / 209 | 255 / 255 / 255 |
| base düz 60 | 2.373 / 2.164 / 432 | 2.373 / 0 / 0 | 57 / 0 / 0 | 208 / 209 / 209 | 255 / 255 / 255 |
| base dokulu 30 | 5.650 / 3.163 / 0 | 5.650 / 0 / 0 | 2.432 / 0 / 0 | 194 / 218 / 228 | 190 / 254 / 255 |
| base ışık | 77.044 / 0 / 0 | 77.044 / 0 / 0 | 77.044 / 0 / 0 | 12 / 18 / 33 | 209 / 240 / 251 |
| alt düz 30 | 5.586 / 3.230 / 0 | 5.586 / 0 / 0 | 2.196 / 0 / 0 | 206 / 208 / 209 | 255 / 255 / 255 |
| alt düz 60 | 2.373 / 2.164 / 432 | 2.373 / 0 / 0 | 57 / 0 / 0 | 208 / 209 / 209 | 255 / 255 / 255 |
| alt dokulu 30 | 5.708 / 3.165 / 0 | 5.708 / 0 / 0 | 2.441 / 0 / 0 | 195,35 / 219 / 229 | 190 / 254 / 255 |
| alt ışık | 77.044 / 0 / 0 | 77.044 / 0 / 0 | 77.044 / 0 / 0 | 12 / 18 / 33 | 209 / 240 / 251 |

## Ortalama iz ve zamansal RMS

Her hücre **ortalama mutlak iz / zamansal RMS** biçimindedir. İşaretli hata olaylı ve olaysız eş arasındaki RGB8 kanal farkı. İz altı yaştaki mutlak hatanın ortalaması. Zamansal RMS ardışık beş adımdaki işaretli hata farklarının kare ortalamasının kökü. Birim RGB8 kodu. Düşük değer daha iyidir.

| Ağ ve koşul | V3 | Beech | Aspen | Rowan | A | B |
|---|---:|---:|---:|---:|---:|---:|
| base düz 30 | 0,12428 / 0,19408 | 0,06587 / 0,23136 | 0,05399 / 0,20930 | 0,05355 / 0,20843 | 0,05389 / 0,21017 | 0,05390 / 0,20990 |
| base düz 60 | 0,15399 / 0,13852 | 0,04564 / 0,14286 | 0,04455 / 0,19547 | 0,04191 / 0,19100 | 0,04372 / 0,19758 | 0,04455 / 0,19547 |
| base dokulu 30 | 0,89595 / 0,60980 | 0,64118 / 0,58530 | 0,49317 / 0,58544 | 0,49137 / 0,58104 | 0,49122 / 0,58132 | 0,49211 / 0,58351 |
| base ışık | 0,91545 / 1,33713 | 0,56919 / 0,97677 | 0,43197 / 0,90838 | 0,40967 / 0,82856 | 0,40967 / 0,82856 | 0,41234 / 0,83815 |
| alt düz 30 | 0,07636 / 0,25309 | 0,05545 / 0,21864 | 0,06805 / 0,18882 | 0,13785 / 0,38949 | 0,10950 / 0,30411 | 0,08429 / 0,24476 |
| alt düz 60 | 0,05667 / 0,20415 | 0,03068 / 0,16740 | 0,05007 / 0,16190 | 0,16619 / 0,48965 | 0,10450 / 0,29620 | 0,05162 / 0,16757 |
| alt dokulu 30 | 0,72260 / 0,65703 | 0,56375 / 0,62353 | 0,40306 / 0,60156 | 0,40727 / 0,62833 | 0,40538 / 0,60681 | 0,40358 / 0,60342 |
| alt ışık | 0,68943 / 1,08839 | 0,42986 / 0,81200 | 0,31104 / 0,72326 | 0,27372 / 0,56912 | 0,27372 / 0,56912 | 0,27861 / 0,58432 |

## Kayıp ve kazanç nerede kaldı?

Her merkezde tek geçişin üç kanallı kare hata toplamı alınır. Rowan'ın Aspen'den fazla kare hatası kayıp, eksik olanı kazançtır. Her tanının geri aldığı kayıp o geçişteki eski kayıpla sınırlanır. Korunan kazanç da eski kazancı aşamaz. İki eski uçtan da kötü veya iyi sonuçlar ayrı ek kayıp ve ek kazançtır. Aşağıdaki sayılar kod² toplamıdır.

| Ağ ve koşul | Rowan kayıp / kazanç | A geri alınan / korunan | B geri alınan / korunan | A ek kayıp / ek kazanç | B ek kayıp / ek kazanç |
|---|---:|---:|---:|---:|---:|
| base düz 30 | 183 / 244 | 39 / 83 | 106 / 35 | 0 / 0 | 0 / 0 |
| base düz 60 | 141 / 264 | 66 / 16 | 141 / 0 | 0 / 0 | 0 / 0 |
| base dokulu 30 | 518 / 1.378 | 209 / 1.110 | 357 / 535 | 0 / 5 | 0 / 5 |
| base ışık | 3.597 / 163.828 | 0 / 163.828 | 403 / 144.900 | 0 / 0 | 438 / 489 |
| alt düz 30 | 19.792 / 345 | 10.142 / 127 | 15.704 / 24 | 0 / 0 | 0 / 0 |
| alt düz 60 | 15.204 / 2 | 10.822 / 2 | 15.071 / 0 | 0 / 0 | 0 / 0 |
| alt dokulu 30 | 9.617 / 4.099 | 6.658 / 1.891 | 8.438 / 792 | 0 / 4 | 2 / 12 |
| alt ışık | 10.317 / 240.544 | 0 / 240.544 | 640 / 219.771 | 0 / 0 | 947 / 820 |

Tanı ile Aspen arasındaki net fark, geri alınamayan kayıp artı ek kayıp eksi korunan kazanç eksi ek kazançtır. Bütün satırlarda bu eşitlik ayrı ayrı doğrulandı. Aynı hesap mutlak iz ve sıfırdan uzaklaşma için de kayıtta var.

## Açılma, kapanma ve sıfırdan uzaklaşma

Her hücrede **özgün k açılışı / k kapanışı / her iki uçta k pozitif** geçişlerinin Aspen'e göre zamansal kare hata farkı verilir. Birim kod². Maskeler özgün Rowan'ın k > 0 işaretinden gelir. Yeni k işaretleri ayrıca ölçülmüş olup tabloda ortak karşılaştırma için özgün maske kullanıldı. İki uçta da k sıfırsa fark yoktur.

| Ağ ve koşul | Rowan | A | B |
|---|---:|---:|---:|
| base düz 30 | −56 / −5 / 0 | 0 / +61 / 0 | 0 / +42 / 0 |
| base düz 60 | −127 / +4 / 0 | 0 / +59 / 0 | 0 / 0 / 0 |
| base dokulu 30 | −94 / −745 / −21 | 0 / −777 / −29 | 0 / −349 / −30 |
| base ışık | 0 / −160.231 / 0 | 0 / −160.231 / 0 | 0 / −141.757 / 0 |
| alt düz 30 | +3.786 / +15.661 / 0 | 0 / +9.523 / 0 | 0 / +4.064 / 0 |
| alt düz 60 | +5.368 / +9.834 / 0 | 0 / +4.380 / 0 | 0 / +133 / 0 |
| alt dokulu 30 | +3.569 / +1.525 / +424 | 0 / +1.010 / +54 | 0 / +371 / +6 |
| alt ışık | 0 / −230.227 / 0 | 0 / −230.227 / 0 | 0 / −209.967 / 0 |

Her hücrede **duvara geçişte kare hata farkı / tüm geçişlerde sıfırdan uzaklaşma farkı** bulunur. Birinci sayı k pozitifken sonraki yaşta geçerli duvar koşulunun sağlandığı alt kümedir. Bu, yukarıdaki kapanışın içindeki paydır. İkinci sayı önceki hatanın mutlak değerinden uzaklaşan kanal hareketini toplar. İşaret değişiminde yeni hatanın mutlak değeri sayılır. Birimler sırasıyla kod² ve kanal kodudur. Her iki sayı da Aspen'e göredir.

| Ağ ve koşul | Rowan | A | B |
|---|---:|---:|---:|
| base düz 30 | −74 / −21 | −8 / +40 | +6 / +30 |
| base düz 60 | −48 / −26 | +20 / +65 | 0 / 0 |
| base dokulu 30 | −389 / +69 | −421 / +71 | −177 / +54 |
| base ışık | −159.883 / −1.675 | −159.883 / −1.675 | −141.433 / −1.420 |
| alt düz 30 | +10.576 / +5.543 | +4.438 / +594 | +1.238 / +399 |
| alt düz 60 | +4.748 / +5.164 | +302 / −135 | 0 / 0 |
| alt dokulu 30 | +1.332 / +1.021 | +817 / +27 | +226 / +17 |
| alt ışık | −231.940 / +1.429 | −231.940 / +1.429 | −211.575 / +1.684 |

## Yerel artışlar

V3'e göre en yüksek **tek piksel / 5 × 5 pencere** zamansal kare hata artışı, kod². Penceredeki 25 merkez aynı yaş ve karede olmalıdır. Her yöntemin en kötü konumu ayrı belirlenir.

| Ağ ve koşul | Aspen | Rowan | A | B |
|---|---:|---:|---:|---:|
| base düz 30 | 3 / 56 | 3 / 51 | 3 / 51 | 3 / 51 |
| base düz 60 | 4 / 50 | 4 / 50 | 4 / 50 | 4 / 50 |
| base dokulu 30 | 39 / 143 | 39 / 143 | 39 / 143 | 39 / 143 |
| base ışık | 64 / 158 | 45 / 60 | 45 / 60 | 45 / 63 |
| alt düz 30 | 2 / 34 | 3 / 75 | 3 / 75 | 3 / 75 |
| alt düz 60 | 1 / 25 | 6 / 75 | 3 / 75 | 3 / 25 |
| alt dokulu 30 | 25 / 89 | 28 / 187 | 28 / 89 | 28 / 89 |
| alt ışık | 39 / 432 | 39 / 432 | 39 / 432 | 39 / 432 |

## Sonuç

- **Işık.** Her iki ağda ilk yaştaki 77.044 etkin merkezin hepsi A ve B koşulunu geçti. A'nın çıktısı Rowan'la aynı kaldı. B, Rowan'ın Aspen'e göre brüt kazanımının base ağında %88,4'ünü, alt ağında %91,4'ünü korudu. Alt ağda buna rağmen sıfırdan uzaklaşma Aspen'e göre 1.684 kanal kodu arttı.
- **Düz duvar.** B, alt ağda 30 ve 60 hızlarında brüt kaybın sırasıyla %79,3'ünü ve %99,1'ini geri aldı. Bu iki satırda RMS, V3'ün altına indi. Ancak alt düz 30'da ortalama iz V3'ün üstünde kaldı. Kare 3'te (56,85) konumundaki 5 × 5 pencerede V3 ve Aspen'in kare hata toplamı sıfırken Rowan, A ve B'nin her birinde 75 kod² ölçüldü. Base düz 30 ve 60'ta A ve B'nin RMS'si V3'ten yüksek kaldı.
- **Doku.** B iki ağda da V3'ün ortalama iz ve RMS değerlerinin altında kaldı. Alt ağda V3'e göre en kötü pencere 187'den 89 kod²'ye geriledi. Tek piksel tepesi 28 kod²'de kaldı.

Beşli karşılaştırma, düz 30 ve 60'ta etkin merkezlerin çoğunu dışarıda bıraktı. Ancak birlikte açılan yüzeyler yön denetimini geçebiliyor. Geçenlerde 255h ortancası düz duvarda 255, ışıkta 240. Bu nedenle yüksek uyum tek başına ışık kanıtı sağlamıyor. Merkez değişiminin ortancası ise duvarda 208 veya 209 kod, ışıkta 18 kod. Bu dar örneklem üzerinde yeni bir eşik seçilmedi.

Özgün k pozitifken ilk yaşta A'nın çarpanı her zaman bir, sonrasında sıfırdı. Ölçülen geçersiz merkezler arasında 0 ile 1 arasında kalan A çarpanı yoktu. Gürültü payının gerçek küçük değişimlere uygunluğu ve yüksek kamera hızındaki davranış bu deneyle belirlenemez. Koşul adındaki 30 ve 60, merkezde hesaplanan hız eşiğini temsil etmez. İki tanıda da olaysız eşte ve özgün k kapalıyken Rowan'dan, yeni k kapalıyken Aspen'den farklı RGB8 kanalı sayısı sıfırdı.

## Kayıt ve sınırlar

[Ön kayıt](LIGHTCOHERENCE-PLAN.md) SHA-256 `d4804596ea9e84b9f22aaa2766f9af9d06b33bd2f7fbf341970829299ef6776c`, dal kaydı `97a1700`. [Betik](lightcoherence.py), [ölçümler](evidence/lightcoherence.json) ve [testler](test_lightcoherence.py) bu tanıma bağlıdır. Yerel Mesa 25.2.8 ve llvmpipe LLVM 20.1.2. Fiziksel GPU, gerçek oyun ve süre ölçümü yapılmadı. Bu iki tanı kalıcı aday veya yeni bir kabul koşulu değildir.

İki ağ × dört koşul × iki eş × dört yol × 12 kare = **768 yeni kare**. Çözünürlük 384 × 216, güç 3,00. V3 ve iki tanı yanında yalnız işaretleri okumak için bir kopya çalıştı. Bu kopya kalite hesabına katılmadı. [Bough yüzey kaydının](BOUGHSURFACE.md) V3, Beech, Aspen, Rowan ham ölçümleri SHA-256 ve hata toplamlarıyla bağlandı. Önceki CI denetimleri ve tekrarlanan V3'ün 7.497.648 kanalı ile 24 satırı doğrulandı. İki tanının yeni sonuçları yalnız yereldir.

Çalışan SPIR-V'de Rowan, A ve B için matematik komutu sayıları sırasıyla 2.038, 2.042 ve 2.054. Üçünde de 173 görüntü okuma, 47 yazma ve 18 bariyer var. Kapalı stil sürümünde de okuma, yazma ve bariyer sayıları değişmedi. Statik komut sayıları döngüdeki çalışma sayısını veya fiziksel hızı vermez.

`profile` her yaşta geçersiz geçmişi ve özgün k pozitif merkezleri ayırır. `zero` ve `gap` özgün etkin kümenin sıfır ve pozitif boşluk kesitleridir. `ready` merkez karşılaştırmasını, `five` beş girdinin birlikte karşılaştırılabildiğini, `same` dört iç çarpımın da pozitif olduğunu belirtir. `centre` ve `coherent` A ve B'nin gerçek FP32 katsayılarının pozitifliğini sayar. C kodu 0–255 aralığına kırpılır. C ve 255h en yakın bayta yuvarlanır. Bu baytlar açılma kararına girmemiştir.

`gate` her tanının kendi açılma ve kapanma adımlarını verir. `stages` ise ortak karşılaştırma için özgün Rowan'da 0 iki koşul kapalı, 1 k pozitif, 2 geçerli duvar koşulu olarak kaydedilir. `budget` her yaşta kayıp ve kazancı ayırır. `contrasts` sağ yöntem eksi sol yöntemdir. `windows` aynı tepe penceresindeki tüm yöntemleri, `spots` merkezdeki altı işaretli hatayı, fazı ve işaretleri verir. Kare ve konum sıfırdan, yaş birden başlar.

## Tekrar

Odak dizininde ilk komut geçici dosyalar olmadan kaydı doğrular. Tam tekrar için [Bough yüzey deneyindeki](BOUGHSURFACE.md) yerel sürücü ortamı ile aynı `v3` ve `result` klasörlerini kullanın. `result` önceki dosya özetleriyle eşleşen ham .bin dosyalarını ve temiz çekirdekleri içerir.

```bash
taskset -c 3 python3 -B test_lightcoherence.py
export TMPDIR=/workspace/scratch/lightcoherence
mkdir -p "$TMPDIR"
log=$(mktemp)
taskset -c 3 python3 -B lightcoherence.py --capture "$v3" "$result" | tee "$log"
light=$(head -1 "$log")
taskset -c 3 python3 -B lightcoherence.py --collect "$light" "$result"
taskset -c 3 python3 -B test_lightcoherence.py
```
