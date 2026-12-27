# 23. seri · Orchard yüzey deneyi

**Ek düzeltme ışıkta iki ağda da işe yaradı. Alt ağdaki düz duvarda özellikle kapanış geçişlerinde hata arttı.** Düz 60 koşulunda hiçbir aday V3’ün zamansal RMS değerini yakalayamadı.

[Aday planındaki](ORCHARD-PLAN.md) dört yöntem, [V3 ve Aspen](BOUGHSURFACE.md) ile aynı girdilerde karşılaştırıldı. Burada ağın iki geçişi, duvar düzeltmesi, gösterim hesabı ve RGB8 çıkışı birlikte çalışır. Önceki [aritmetik denetim](ORCHARDPARITY.md) yalnız duvar işleminden sonraki gösterim işlevini karşılaştırır.

## Hangi etkiler ayrılabilir?

Olive ve Cherry için tek işaretli renk eğrisi, Plum ve Quince için iki eğrinin farkı kullanılır. İki çiftin parlaklık katsayıları ve eğitim amaçları da farklıdır. Bu nedenle Plum ile Olive farkı ikinci eğrinin tek başına etkisini vermez.

Geçerli geçmişte duvar koşulu tam boşluksuz, açılma ağırlığı n pozitif, hareket 0,25 pikselin altında ve v4_change sıfır olduğunda sağlanır. v4_change erken dönüşte ölçülmeden sıfır olabilir. P ile Q duvar düzeltmesi öncesindeki çifte birlikte yaklaşır. D önceki ve sonraki çiftin en büyük kanal farkının kod karşılığı iken w = min(0,5, n/D). D sıfırken değişim yoktur. Bu sınır son gösterimdeki RGB8 adımını kapsamaz. Dört adayın bu koşulu ve taşıması aynıdır. Aspen aynı koşulda eski yumuşak ağırlığı kullanır. Aspen'le fark hem duvar taşımasını hem renk ve parlaklık hesabını içerir.

Geçmiş geçersizken Cherry ve Quince'in ek düzeltmesi devreye girebilir. f güncel, r diğer katkı, b boşluk, V faza bağlı pozitif varyans, d₀ iki üyede de kullanılan temel adımdır.

    e = (r − 0,6 b f) − (1−b) f
    k = kırp(n, 0, 1) (1−b) maks(0, −f·e) / (‖f‖² + ‖e‖² + V)
    d = d₀ + (k f) (f·((f−r)−d₀)) / (‖f‖² + V)

Geçerli geçmişte k sıfırdır. [Bough](BOUGH-PLAN.md) ile k hesabı aynı kaldı. Değişen işlem, ek vektörün yalnız f yönündeki düzenlileştirilmiş bileşenini uyguluyor. Renk ağırlığı b+k olmaya devam eder. Cherry − Olive ve Quince − Plum farkları bu ek taşıma ve renk payının birlikte etkisini verir. k işareti, son rengin değiştiğini tek başına göstermez.

## Ölçüm

İki vekil ağda dört koşul, her koşulda olaylı ve olaysız eş, her eşte 12 kare kullanıldı. Her ağda düz 30 ile dokulu 30 için ayrı ayrı 11.172 merkez ve kare başına 18 piksel hareket var. Düz 60 için 4.746 merkez ve kare başına 9 piksel hareket var. Elips geçtikten sonra iki piksel silüet payı dışında kalan, altı açık yaşı tamamlayan merkezler ölçüldü. Işık koşulunda 77.044 merkezde ilk altı kare olaysız eşin 2/5 yoğunluğu, sonraki altı kare eşle aynı giriş kullanıldı.

Her yöntemin işaretli hatası olaylı eksi olaysız RGB8 kanal değeridir. **İz** altı açık yaşta ortalama mutlak hata, **zamansal RMS** ardışık beş işaretli hata farkının kare ortalamasının karekökü. Birim RGB8 kodu ve düşük değer daha iyi. Açılma öncesinden ilk açık yaşa geçiş bu beş adımın dışında kalır.

### Ortalama mutlak iz / zamansal RMS

| Ağ ve koşul | V3 | Aspen | Olive | Cherry | Plum | Quince |
|---|---:|---:|---:|---:|---:|---:|
| base düz 30 | 0,12428 / 0,19408 | 0,05399 / 0,20930 | 0,05693 / 0,20836 | 0,05294 / 0,20498 | 0,05148 / 0,18822 | 0,05327 / 0,19351 |
| base düz 60 | 0,15399 / 0,13852 | 0,04455 / 0,19547 | 0,09576 / 0,26104 | 0,08716 / 0,26050 | 0,06637 / 0,16567 | 0,06629 / 0,16920 |
| base dokulu 30 | 0,89595 / 0,60980 | 0,49317 / 0,58544 | 0,46624 / 0,59051 | 0,46582 / 0,58969 | 0,47750 / 0,58204 | 0,47690 / 0,58134 |
| base ışık | 0,91545 / 1,33713 | 0,43197 / 0,90838 | 0,41194 / 0,91926 | 0,39373 / 0,85341 | 0,40006 / 0,87965 | 0,38174 / 0,81246 |
| alt düz 30 | 0,07636 / 0,25309 | 0,06805 / 0,18882 | 0,10262 / 0,24401 | 0,12378 / 0,32624 | 0,08593 / 0,24004 | 0,08682 / 0,29765 |
| alt düz 60 | 0,05667 / 0,20415 | 0,05007 / 0,16190 | 0,15476 / 0,23015 | 0,13315 / 0,29509 | 0,12007 / 0,25880 | 0,10526 / 0,35767 |
| alt dokulu 30 | 0,72260 / 0,65703 | 0,40306 / 0,60156 | 0,39991 / 0,61046 | 0,40405 / 0,63015 | 0,40499 / 0,60140 | 0,40632 / 0,61777 |
| alt ışık | 0,68943 / 1,08839 | 0,31104 / 0,72326 | 0,31056 / 0,74099 | 0,28085 / 0,61408 | 0,29937 / 0,70002 | 0,27189 / 0,58411 |

### Ek düzeltmenin açıldığı ve çıkışın değiştiği merkezler

Her hücrede ilk üç yaş var. Sonraki üç yaşta k pozitif değildi. İlk sütun k > 0 sayısı, sonraki iki sütun ilgili çift içinde RGB8 değerinin en az bir kanalda değiştiği merkez sayısıdır. Son sütun geçerli duvar koşuludur. Aynı yaşta iki koşul birbirini dışlar.

| Ağ ve koşul | k etkin | Cherry | Quince | Duvar |
|---|---:|---:|---:|---:|
| base düz 30 | 5.586 / 3.230 / 0 | 612 / 219 / 0 | 482 / 198 / 0 | 0 / 4.428 / 11.172 |
| base düz 60 | 2.373 / 2.164 / 432 | 260 / 463 / 58 | 154 / 112 / 31 | 0 / 348 / 3.860 |
| base dokulu 30 | 5.650 / 3.163 / 0 | 627 / 324 / 0 | 747 / 377 / 0 | 0 / 4.680 / 11.172 |
| base ışık | 77.044 / 0 / 0 | 28.962 / 0 / 0 | 29.943 / 0 / 0 | 0 / 63.813 / 57.051 |
| alt düz 30 | 5.586 / 3.230 / 0 | 3.424 / 1.799 / 0 | 3.475 / 1.873 / 0 | 0 / 4.428 / 11.172 |
| alt düz 60 | 2.373 / 2.164 / 432 | 1.091 / 945 / 265 | 1.669 / 1.446 / 192 | 0 / 348 / 3.860 |
| alt dokulu 30 | 5.708 / 3.165 / 0 | 2.580 / 1.387 / 0 | 2.645 / 1.369 / 0 | 0 / 4.680 / 11.172 |
| alt ışık | 77.044 / 0 / 0 | 48.588 / 0 / 0 | 48.153 / 0 / 0 | 0 / 63.813 / 57.051 |

### Çift içi etki

Her hücrede **mutlak iz toplamı farkı / zamansal kare hata farkı / sıfırdan uzaklaşma farkı** var. İlk ve son sayı kanal kodu, ortadaki kod². İşaret değişiminde yeni hatanın mutlak büyüklüğü sıfırdan uzaklaşmadır. Artı işareti ilgili toplamın arttığını gösterir.

| Ağ ve koşul | Cherry − Olive | Quince − Plum |
|---|---:|---:|
| base düz 30 | −803 / −234 / +175 | +361 / +338 / +33 |
| base düz 60 | −735 / −20 / +115 | −7 / +84 / +6 |
| base dokulu 30 | −84 / −162 / +71 | −120 / −137 / +75 |
| base ışık | −25.248 / −134.902 / −1.025 | −25.412 / −131.378 / −1.210 |
| alt düz 30 | +4.255 / +7.858 / +2.354 | +179 / +5.191 / +2.533 |
| alt düz 60 | −1.846 / +2.428 / +1.687 | −1.265 / +4.339 / +2.583 |
| alt dokulu 30 | +832 / +4.094 / +682 | +269 / +3.344 / +687 |
| alt ışık | −41.204 / −198.752 / +2.345 | −38.108 / −172.000 / +2.939 |

### Geçişlerin payı

Her çift için aynı zamansal kare hata farkı **k açılışı / kapanışı / iki uçta da etkin** biçiminde ayrıldı. İki uçta da kapalıyken fark sıfır. Son iki sütun kapanış farkı içinde k pozitifken sonraki yaşta geçerli duvar koşuluna geçen alt kümenin payıdır. Birim kod².

| Ağ ve koşul | Cherry − Olive | Quince − Plum | Cherry duvara geçiş | Quince duvara geçiş |
|---|---:|---:|---:|---:|
| base düz 30 | −163 / −71 / 0 | +93 / +245 / 0 | −254 | −9 |
| base düz 60 | −273 / +253 / 0 | +37 / +47 / 0 | −9 | −74 |
| base dokulu 30 | −140 / −27 / +5 | −166 / +27 / +2 | −35 | −7 |
| base ışık | 0 / −134.902 / 0 | 0 / −131.378 / 0 | −134.685 | −131.252 |
| alt düz 30 | +1.311 / +6.547 / 0 | +1.100 / +4.091 / 0 | +3.271 | +2.939 |
| alt düz 60 | +186 / +2.242 / 0 | +1.928 / +2.411 / 0 | +1.067 | +1.181 |
| alt dokulu 30 | +1.570 / +2.434 / +90 | +1.643 / +1.616 / +85 | +2.001 | +1.624 |
| alt ışık | 0 / −198.752 / 0 | 0 / −172.000 / 0 | −200.309 | −173.541 |

### Yerel hata artışları

V3'e göre en büyük **tek piksel / 5 × 5 pencere** zamansal kare hata artışları, kod². Her yöntemin kendi en yüksek konumu kullanıldı. Pencerenin 25 merkezi aynı yaşta ve aynı karededir.

| Ağ ve koşul | Olive | Cherry | Plum | Quince |
|---|---:|---:|---:|---:|
| base düz 30 | 2 / 25 | 2 / 25 | 3 / 42 | 3 / 48 |
| base düz 60 | 2 / 25 | 2 / 25 | 2 / 25 | 2 / 25 |
| base dokulu 30 | 76 / 196 | 76 / 196 | 48 / 175 | 51 / 174 |
| base ışık | 58 / 219 | 47 / 126 | 65 / 165 | 49 / 84 |
| alt düz 30 | 2 / 35 | 2 / 50 | 4 / 44 | 2 / 50 |
| alt düz 60 | 3 / 25 | 2 / 25 | 3 / 30 | 3 / 50 |
| alt dokulu 30 | 33 / 162 | 25 / 152 | 28 / 158 | 28 / 158 |
| alt ışık | 36 / 410 | 36 / 410 | 49 / 534 | 49 / 534 |

## Bulgular

- **Düz duvar.** Base düz 30'da Plum ve Quince, V3'ün 0,19408 zamansal RMS'sinin altına indi. Düz 60'ta iki ağda da dört aday V3'ün üstünde. Alt düz 30'da ilk üyeler V3'ten düşük RMS verse de dört adayın ortalama izi V3'ten yüksek. Ek düzeltmenin Cherry'deki 7.858 kod² ve Quince'teki 5.191 kod² fazladan zamansal hatasının sırasıyla 6.547 ve 4.091 kod²'si k kapanışında oluştu. Duvar koşuluna geçen alt kümenin payı 3.271 ve 2.939 kod². Böylece kaybın bir bölümü duvar koşulu olmadan da görülüyor.
- **Doku.** Dört yöntem de iki ağda V3'e göre hem izi hem RMS'yi azalttı. Buna rağmen alt ağda ek düzeltme Cherry'de 4.094, Quince'te 3.344 kod² zamansal hata ekledi. Base ağında ise aynı karşılaştırma sırasıyla 162 ve 137 kod² azalma verdi. Base dokunun en kötü 5 × 5 penceresindeki artış yönteme göre 174 ile 196 kod² arasında.
- **Işık.** Ek düzeltme iki ağ ve iki çiftte de ortalama izi ve zamansal RMS'yi azalttı. Alt ağda sıfırdan uzaklaşma Cherry'de 2.345, Quince'te 2.939 kanal kodu arttı. Quince'in alt ışıkta ortalama izi 0,27189, RMS'si 0,58411 iken en kötü pencere V3'e göre 534 kod² fazlaydı. Aynı pencere tepe değeri Plum'da da görüldü. Bu yüzden ortalama kazançla yerel tepe ayrı tutuldu.

## Kapsam ve doğrulama

Yerel Mesa 25.2.8 ve llvmpipe LLVM 20.1.2 kullanıldı. İki ağ × dört koşul × iki eş × 12 kare × yedi yol = **1.344 kare**. Çözünürlük 384 × 216 ve güç 3,00. V3, Aspen ve dört aday dışında yalnız işaret okumak için bir Cherry kopyası çalıştı. Gözlem kopyası kalite hesabına girmedi. Fiziksel GPU, süre veya gerçek oyun sınaması yapılmadı.

- [Girdi denetimleri](test_orchardsurface.py) ve [ölçüm](orchardsurface.py) dört adayın temiz kaynaklarını [eşlik kaydı](evidence/parity_orchard.json) ile eşleştirdi. Cherry ve Quince k ile izdüşüm hesabını, dört aday da geçerli duvar adımını aynı kodla uyguladı. Gözlem kopyasında dönüş öncesi gerçek FP32 k > 0 işareti okundu. `tiny` alanında bu işaret açıkken 255k en yakın bayta yuvarlandığında sıfır çıkanlar var.
- [Önceki yüzey kaydındaki](evidence/surface_bough.json) V3 ve Aspen çıktıları ile gözlem kopyasının işaretleri örneklenen her iki eşte konum ve yaş temelinde karşılaştırıldı. Eski işaretlerde duvar koşulu, k etkinliği, boşluk, yaş, kullanılabilirlik, merkez güveninin sıfır oluşu, faz ve bayta yuvarlanan k aynı kaldı. Duvar koşulu P ve Q'nun ne kadar hareket ettiğini göstermez.
- [Onsettrace ölçümlerinden](ONSETTRACE.md) yalnız geçmiş geçersiz, b=0 ve n>0 olduğunda f ve r değerleri alındı. Bu kesitte θ=f·(f−r) işaretinin bağımsız kontrolünde 1/64 kod çözünürlüğü, ε=1/128+0,0001 kod ve ε(‖f−r‖₁+2‖f‖₁)+6ε²+0,01 kod² hata payı kullanıldı. İşaretin iki yönde de mümkün olduğu merkezler `boundary` sayımında. Karar her durumda FP32 işaretine dayanır.
- [GitHub koşusunda](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52076094567) iki ağ için elde edilen Orchard satırlarını ve önceki denetimleri karşılaştırdık. [Bough base](evidence/bough-base.txt) ve [alt](evidence/bough-alt.txt) kayıtlarında V3 ve Aspen için 48 satır, [Orchard base](evidence/orchard-base.txt) ve [alt](evidence/orchard-alt.txt) kayıtlarında V3 ve yeni dört aday için 120 satır birebir eşleşti. V3'ün 24 satırı ortak. AROW, AAGE ve RROW türlerindeki toplam 144 farklı satır kontrol edildi.
- [Kayıtta](evidence/surface_orchard.json) `scores` içindeki on/off ilk yaşın işaretini, later ilk yaşta kapalıyken sonraki yaşta açılanları gösterir. `transitions` içinde 1 pozitif k, 2 duvar koşulu, 0 ikisinin de yokluğu. `contrasts` sağ yöntem eksi sol yöntemdir. `windows` aynı tepe konumunda altı yöntemin kare hata toplamlarını, `witnesses` en kötü tek pikseldeki altı işaretli hatayı verir. Koordinat ve kareler sıfırdan, yaş birden başlar.

## Tekrar

Kayıt testi geçici dosyalar olmadan çalışır. Tam tekrar için [Bough yüzey koşusunu](BOUGHSURFACE.md) aynı yerel sürücüyle tamamlayıp `out`, `v3`, `first`, `second` ve `result` değişkenlerini koruyun. `result` önceki iki ağın ham V3, Aspen ve işaretlerini içeren Bough çıktısıdır. Odak dizininden çalıştırın.

```bash
set -euo pipefail
taskset -c 3 python3 -B test_orchardsurface.py
export TMPDIR=/workspace/scratch/orchardsurface
mkdir -p "$TMPDIR"
(cd ../../.. && taskset -c 3 python3 -B arastirma/sade-v4/odak/orchardshader.py "$out/init23")
taskset -c 3 python3 -B orchardsurface.py --capture "$v3" "$out/init23" | tee "$out/orchard.log"
latest=$(head -1 "$out/orchard.log")
taskset -c 3 python3 -B orchardsurface.py --collect "$latest" "$first" "$second" "$result"
taskset -c 3 python3 -B test_orchardsurface.py
```
