# 22. seri · Açılan duvar ve aydınlanmada iki katkının ayrılması

**Alt ağdaki düz duvarda ek düzeltme tek fazda açılıp bir sonraki fazda kapanıyor.** İki hızda da Holly ve Rowan'ın zamansal RMS değerleri V3'ü aşarken aynı ek düzeltmeyi kullanmayan Aspen, V3'ün altında kaldı. Aynı yöntemin aydınlanma ve dokulu duvar davranışını ayrı değerlendirmek gerekiyor.

[Plan](BOUGH-PLAN.md) uyarınca Hazel ile Holly kısa parlaklık hesabını, Aspen ile Rowan geniş hesabı kullanır. İkinci üyelerde geçersiz geçmiş için ek düzeltme k vardır. Dördünde de geçerli geçmişte duvar öncesi iki değere birlikte yaklaşma koşulu aynı. Eşler arasındaki fark k'nın etkisini ayırır. V3 veya Beech ile fark hem renk ve parlaklık hesabını hem de duvar işlemini kapsar. Duvar adımının tek başına etkisi bu karşılaştırmadan çıkmaz.

## Altı yaşın izi ve beş adımın zamansal hatası

Her hücre **ortalama mutlak iz / zamansal RMS** değerini verir. Birim RGB8 kodu. İşaretli hata, aynı yöntemin olaylı ve olaysız eşi arasındaki kanal farkıdır. RMS ardışık işaretli hata farklarının kare ortalamasının kökü. Düşük değer daha iyidir. Farklı sayıda merkez içeren koşullar ayrı tutuldu.

| Ağ ve koşul | V3 | Beech | Hazel | Holly | Aspen | Rowan |
|---|---:|---:|---:|---:|---:|---:|
| base düz 30 | 0,12428 / 0,19408 | 0,06587 / 0,23136 | 0,07325 / 0,18613 | 0,07258 / 0,19785 | 0,05399 / 0,20930 | 0,05355 / 0,20843 |
| base düz 60 | 0,15399 / 0,13852 | 0,04564 / 0,14286 | 0,03958 / 0,12260 | 0,04916 / 0,17841 | 0,04455 / 0,19547 | 0,04191 / 0,19100 |
| base dokulu 30 | 0,89595 / 0,60980 | 0,64118 / 0,58530 | 0,51910 / 0,59104 | 0,51796 / 0,58772 | 0,49317 / 0,58544 | 0,49137 / 0,58104 |
| base ışık | 0,91545 / 1,33713 | 0,56919 / 0,97677 | 0,44942 / 0,93536 | 0,42236 / 0,83713 | 0,43197 / 0,90838 | 0,40967 / 0,82856 |
| alt düz 30 | 0,07636 / 0,25309 | 0,05545 / 0,21864 | 0,05342 / 0,24521 | 0,08401 / 0,33245 | 0,06805 / 0,18882 | 0,13785 / 0,38949 |
| alt düz 60 | 0,05667 / 0,20415 | 0,03068 / 0,16740 | 0,08044 / 0,29599 | 0,10172 / 0,41178 | 0,05007 / 0,16190 | 0,16619 / 0,48965 |
| alt dokulu 30 | 0,72260 / 0,65703 | 0,56375 / 0,62353 | 0,42696 / 0,61299 | 0,43033 / 0,64115 | 0,40306 / 0,60156 | 0,40727 / 0,62833 |
| alt ışık | 0,68943 / 1,08839 | 0,42986 / 0,81200 | 0,32119 / 0,73865 | 0,28241 / 0,58852 | 0,31104 / 0,72326 | 0,27372 / 0,56912 |

## İlk katkı ve duvar işlemi

Kullanılabilir geçmişte ek düzeltme k = 0. Geçersiz geçmişte f güncel, r diğer katkı, b boşluk, n açılma işareti, V faza bağlı pozitif varyans.

    e = (r − 0,6 b f) − (1−b) f
    k = kırp(n,0,1) (1−b) maks(0,−f·e) / (‖f‖² + ‖e‖² + V)

İşaretli iç çarpım negatifse güncel katkı yönündeki eksik kısım düzeltilir. n > 0 ve b < 1 de gereklidir. Aynı karede duvar taşıması yalnız geçerli geçmişte, b = 0, n > 0, hareket 0,25 piksel altında ve v4_change = 0 iken mümkündür. Bu iki etkinlik birbirini dışlar. Duvar koşulunun sağlanması son RGB'nin değişeceğini göstermez.

İlk sütunda ilk üç yaşın k > 0 merkez sayıları bulunur. Sonraki üç yaşta tümü sıfır. Faz sayımları altı yaş toplamıdır. Son sütunlar ikinci ve üçüncü yaşta duvar koşulunun sağlandığı merkezlerdir.

| Ağ ve koşul | Etkin, yaş 1 / 2 / 3 | Faz 0 / 1 | Sonradan etkin | Duvar, yaş 2 / 3 |
|---|---:|---:|---:|---:|
| base düz 30 | 5.586 / 3.230 / 0 | 8.816 / 0 | 3.230 | 4.428 / 11.172 |
| base düz 60 | 2.373 / 2.164 / 432 | 4.969 / 0 | 2.164 | 348 / 3.860 |
| base dokulu 30 | 5.650 / 3.163 / 0 | 8.746 / 67 | 3.124 | 4.680 / 11.172 |
| base ışık | 77.044 / 0 / 0 | 77.044 / 0 | 0 | 63.813 / 57.051 |
| alt düz 30 | 5.586 / 3.230 / 0 | 8.816 / 0 | 3.230 | 4.428 / 11.172 |
| alt düz 60 | 2.373 / 2.164 / 432 | 4.969 / 0 | 2.164 | 348 / 3.860 |
| alt dokulu 30 | 5.708 / 3.165 / 0 | 8.750 / 123 | 3.085 | 4.680 / 11.172 |
| alt ışık | 77.044 / 0 / 0 | 77.044 / 0 | 0 | 63.813 / 57.051 |

## Ek düzeltmenin payı

Aşağıdaki farklar aynı renk ve parlaklık hesabını paylaşan iki üye arasındadır. Her hücre **mutlak iz toplamı farkı / zamansal kare hata farkı / sıfırdan uzaklaşma farkı** sırasındadır. İlk ve son değer kanal kodu, ortadaki kod². Negatif sayı azalmayı gösterir. İşaret değişiminde sıfırdan uzaklaşan parça, yeni işaretli hatanın mutlak büyüklüğüdür.

| Ağ ve koşul | Holly − Hazel | Rowan − Aspen |
|---|---:|---:|
| base düz 30 | −135 / +754 / +321 | −89 / −61 / −21 |
| base düz 60 | +819 / +1.196 / +456 | −226 / −123 / −26 |
| base dokulu 30 | −228 / −657 / +93 | −362 / −860 / +69 |
| base ışık | −37.523 / −201.223 / −2.085 | −30.923 / −160.231 / −1.675 |
| alt düz 30 | +6.152 / +8.446 / +2.196 | +14.037 / +19.447 / +5.543 |
| alt düz 60 | +1.818 / +5.834 / +2.740 | +9.920 / +15.202 / +5.164 |
| alt dokulu 30 | +679 / +5.917 / +1.021 | +847 / +5.518 / +1.021 |
| alt ışık | −53.781 / −230.265 / +2.967 | −51.751 / −230.227 / +1.429 |

Her hücrede aynı zamansal kare hata farkı üçe ayrılır. **Açılma / kapanma / iki uçta etkin**. Açılma, önceki yaşta k = 0 iken yeni yaşta k > 0 olmasıdır. Kapanma bunun tersidir. İki uç da kapalıyken çift içinde fark yoktur. Sağdaki sütunlar, kapanmanın hemen ardından duvar koşulunun sağlandığı geçişlerin kapanış farkı içindeki payını verir. Birim kod².

| Ağ ve koşul | Holly − Hazel | Rowan − Aspen | Holly duvara geçiş | Rowan duvara geçiş |
|---|---:|---:|---:|---:|
| base düz 30 | −373 / +1.127 / 0 | −56 / −5 / 0 | +906 | −74 |
| base düz 60 | +379 / +817 / 0 | −127 / +4 / 0 | +506 | −48 |
| base dokulu 30 | −294 / −315 / −48 | −94 / −745 / −21 | −168 | −389 |
| base ışık | 0 / −201.223 / 0 | 0 / −160.231 / 0 | −201.026 | −159.883 |
| alt düz 30 | +1.758 / +6.688 / 0 | +3.786 / +15.661 / 0 | +4.879 | +10.576 |
| alt düz 60 | +3.086 / +2.748 / 0 | +5.368 / +9.834 / 0 | +1.400 | +4.748 |
| alt dokulu 30 | +2.868 / +2.633 / +416 | +3.569 / +1.525 / +424 | +2.222 | +1.332 |
| alt ışık | 0 / −230.265 / 0 | 0 / −230.227 / 0 | −232.568 | −231.940 |

## En kötü pencereler

V3'e göre en yüksek **tek piksel / 5 × 5 pencere** zamansal kare hata artışları, kod². Pencerenin tüm merkezleri aynı yaşta ve aynı karededir. Tepe konumları yöntemden yönteme değişebilir.

| Ağ ve koşul | Hazel | Holly | Aspen | Rowan |
|---|---:|---:|---:|---:|
| base düz 30 | 2 / 25 | 1 / 25 | 3 / 56 | 3 / 51 |
| base düz 60 | 2 / 25 | 2 / 25 | 4 / 50 | 4 / 50 |
| base dokulu 30 | 48 / 172 | 48 / 167 | 39 / 143 | 39 / 143 |
| base ışık | 59 / 227 | 42 / 96 | 64 / 158 | 45 / 60 |
| alt düz 30 | 4 / 50 | 4 / 74 | 2 / 34 | 3 / 75 |
| alt düz 60 | 3 / 50 | 6 / 71 | 1 / 25 | 6 / 75 |
| alt dokulu 30 | 23 / 119 | 26 / 138 | 25 / 89 | 28 / 187 |
| alt ışık | 49 / 549 | 49 / 549 | 39 / 432 | 39 / 432 |

## İşaretin tek fazda açılması neyi değiştiriyor?

**Alt düz 60.** İlk yaşta iki fazın her birinde 2.373 merkez var. Sıfır boşlukta karşıtlık ölçüsü f·(f−r) için medyanlar faz 0'da +46,90 ve faz 1'de −23,72 kod². İki fazda katkı genliklerinin sırası değişiyor. Birinci yaşın tüm faz 0 merkezlerinde k pozitif, tüm faz 1 merkezlerinde sıfır. İlk üç yaşın etkin k medyanları yaklaşık 73/255. Aynı üç yaşta Rowan'ın Aspen'den ayrıldığı merkez sayıları 2.346, 2.164 ve 432. Aynı koşulun base ağındaki medyanlar 36/255, 36/255 ve 36,5/255. Orada yalnız 91, 109 ve 48 merkez ayrıldı.

Alt ağın (41,67) penceresinde 2. karede duvar koşulu iki uçta da kapalı. İlk yaşta 25 merkezde de k sıfır. İkinci yaşta hepsinde pozitif. V3 ve Beech için geçişin kare hata toplamı sıfır, Aspen'de 8 ve Rowan'da 75 kod². Ek maliyetin bir bölümü geçerli geçmişe ulaşmadan doğuyor. (69,97) pikselinde ilk yaşın (−1,1,1) hatası V3 ve Aspen'de ikinci yaşta sıfıra, Rowan'da (0,−1,−1) değerine gidiyor. Faz 0'ın açılmasında Rowan'ın hatası yön değiştiriyor. V3'e göre +6 kod² artış burada oluşuyor.

**Alt düz 30.** Aspen ile Rowan arasında ek 19.447 kod²'nin 10.576'sı k pozitifken bir sonraki yaşta duvar işleminin koşulu sağlandığında görülüyor. (67,50) merkezinde Aspen'in sıfır hatası Rowan'da ikinci yaşta (−1,−1,−1), üçüncü yaşta yeniden sıfır. İlk üç yaşta k baytı 0, 73 ve 0. Duvar koşulu yalnız üçüncü yaşta açılıyor. Bu pikselin iki adımında da ek maliyet 3 kod².

**Doku ve ışık.** Alt dokuda Rowan'ın en kötü penceresi (129,56), 6. kare. Önceki yaşta iki, sonrakinde 25 merkezde k etkin. V3'ün 488 kod² değeri Aspen'de 531, Rowan'da 675 oldu. Alt ışıkta ise en kötü pencere (371,205), 7. kare. V3'te 130, Aspen ve Rowan'da 562 kod². Bu pencerede k, 25 merkezin tamamında kapanıyor. Aynı ışık koşulunun genelinde k düzeltmesi iki çiftte de ortalama izi ve zamansal RMS'yi azalttı. Buna rağmen sıfırdan uzaklaşma Holly'de 2.967 ve Rowan'da 1.429 kod arttı. Sadece ilk hatanın azalması, sonraki adımın her konumda başarılı olduğunu göstermez.

## Nelerin doğrulandığı

[Betik](boughsurface.py) ve [kayıt](evidence/surface_bough.json) yerel Mesa 25.2.8, llvmpipe LLVM 20.1.2 ve 384 × 216 çözünürlük kullanır. İki ağ × dört koşul × iki eş × yedi yol × 12 kare = **1.344 kare**. V3 ve Beech bağımsız denetimdir. Dört Bough kaynağının temiz özetleri [parite kaydı](evidence/parity_bough.json) ile eşleşti. Yedinci yol, Holly'nin yalnız işaret okumak için gösterim dönüşü değiştirilmiş kopyası. Bu kopya kaliteye katılmadı.

[Glade düzeni](GLADESURFACE.md) korundu. Düz ve dokulu 30 için yatay hareket kare başına 18 piksel, düz 60 için 9 piksel. Elips geçtikten sonra iki piksel silüet payı dışında kalan ve altı açık yaşı tamamlayan merkezler seçildi. Her ağda düz 30 ve dokulu 30 için ayrı ayrı 11.172, düz 60 için 4.746 merkez. Koyu ışıkta 77.044 merkez var. İlk altı karede olaysız eşin 2/5 yoğunluğu, sonraki altı karede eşle aynı giriş verildi.

* İki ağ toplamında 144 ayrı AROW, AAGE ve RROW satırı CI ile birebir eşleşti. [Glade base](evidence/glade-base.txt) ve [alt](evidence/glade-alt.txt) içinde iki denetimin 48 satırı, [Bough base](evidence/bough-base.txt) ve [alt](evidence/bough-alt.txt) içinde V3 ve dört adayın 120 satırı kontrol edildi. V3'ün 24 satırı ortaktır.
* Denetimlerin tüm örneklenmiş RGB8 çıktılarının SHA-256 özetleri ve hata toplamları [Pairage](evidence/pairage.json) ile eşleşti. Her yaşta geçerli duvar koşulu sayıları önceki işaretlerin geçerlilik kesişimiyle karşılaştırıldı. İşlem koşulu, P ve Q değerlerinin ne kadar değiştiğini ölçmez.
* n > 0, n = 1, b = 0, geçerlilik, merkez güveninin sıfır olması ve faz işaretleri iki eşte [Onsettrace](evidence/onsettrace.json) ile konum konum eşleşti. Önceki 1/64 kodluk f ve r ölçümleri yalnız n > 0, b = 0 ve geçersiz geçmişte iç çarpım kontrolüne girdi. Bu alt kümede geçerli duvar taşıması uygulanmaz. θ = f·(f−r) için ε = 1/128 + 0,0001 kod ve ε(‖f−r‖₁ + 2‖f‖₁) + 6ε² + 0,01 kod² kontrol payı kullanıldı. Sınır çevresinde iki işaretin de mümkün olduğu merkezler `boundary` alanındadır. Karar her zaman gerçek FP32 işaretidir.
* `energy` yaşa göre pozitif k ve faz sayılarını, `tiny` ağırlığı pozitifken 255k yuvarlanınca sıfır çıkanları saklar. `scores` içinde on/off ilk yaşın işareti, later ise ilk yaşta kapalıyken sonra açılan merkezlerdir. `contrasts` sağ yöntem eksi sol yöntemdir. `transitions` içinde 0 iki koşul da kapalı, 1 pozitif k, 2 geçerli duvar koşulu. `windows` her en kötü penceredeki altı yöntem için aynı konumun kare hata toplamlarını ve etkinlik sayılarını verir. `witnesses` en kötü tek piksellerin altı işaretli RGB hatasını içerir. `fixed` yardımcı denetim yapılan yaşlardaki eski f,r değerleridir. Koordinat ve kareler sıfırdan, yaş birden başlar.

## Tekrar

[Kayıt testi](test_boughsurface.py) ham geçici dosyalar olmadan çalışır. Tam tekrar için [yerel sürücü](LAVASTUDY.md) ve [dondurulmuş V3](CROWN-REPLAY.md) gerekir. Var olan Onsettrace geçici dosyalarının özetleri kayıtla aynıysa `first` ve `second` için bu klasörler kullanılabilir. Komutlar depo kökünden çalışır.

```bash
set -euo pipefail
source /workspace/scratch/env.sh
export L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES"
export LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1 NR_RDX_DIRECT_READBACK=1
export TMPDIR=/workspace/scratch/boughsurface
mkdir -p "$TMPDIR"
d=arastirma/sade-v4/odak
taskset -c 3 python3 -B "$d/test_boughsurface.py"
out=$(mktemp -d)
taskset -c 3 python3 -B "$d/crownshader.py" "$out/init20"
taskset -c 3 python3 -B "$d/gladeshader.py" "$out/init21"
taskset -c 3 python3 -B "$d/boughshader.py" "$out/init22"
cd "$d"
v3=/workspace/scratch/v3
taskset -c 3 python3 -B onsettrace_capture.py "$v3" "$out/init20/cedar_clean.comp" | tee "$out/start.log"
first=$(head -1 "$out/start.log")
taskset -c 3 python3 -B onsettrace_flat.py "$first" | tee "$out/flat.log"
second=$(head -1 "$out/flat.log")
taskset -c 3 python3 -B boughsurface.py --capture "$v3" "$out/init22" | tee "$out/run.log"
result=$(head -1 "$out/run.log")
taskset -c 3 python3 -B boughsurface.py --collect "$result" "$first" "$second"
taskset -c 3 python3 -B test_boughsurface.py
```
