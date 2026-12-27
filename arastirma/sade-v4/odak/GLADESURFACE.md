# 21. seri · Bir ışık değişimi ile açılan duvarın ayrıldığı yer

**Alt ağın düz 60 koşulunda ilk enerji düzeltmesi, iki çiftin de zamansal hatasını V3 düzeyinin üstüne taşıyor.** Base ağın iki düz duvarında ise bu düzeltme hiç çalışmıyor. Orada V3’ten yüksek zamansal hata eşlerin ortak işleyişinde kalıyor. Koyu aydınlanmada aynı ek işlem iki ağda da izi ve zamansal RMS’yi azaltıyor. Bu sonuçlar önceki hareket sınavının dört koşulunu açıklıyor. Aday sıralaması veya yeni bir geçiş ölçütü getirmiyor.

## Aynı merkezlerde altı kare

[Plan](GLADE-PLAN.md) uyarınca Ash ve Birch aynı Joint eğrisini, Beech ve Maple aynı Balance eğrisini kullanıyor. Her çiftin ikinci üyesi ilk enerji kuralını ekliyor. V3 ve önceki Elm bağımsız denetimler. Hiçbir adayın girişine bu ikisinin yanıtı verilmedi.

Her hücrede **altı yaşta ortalama mutlak iz / beş geçişte zamansal RMS** var. Birim RGB8 kodu. Aynı yöntemin olaylı ve olaysız eşinin işaretli kanal farkı e, iz ortalama |e|, zamansal RMS ise ardışık e farklarının kare ortalamasının kökü. Düşük değer daha iyi. Maskeler koşullar arasında değiştiği için satırlar birleştirilmedi.

| Ağ ve koşul | V3 | Elm | Ash | Birch | Beech | Maple |
|---|---:|---:|---:|---:|---:|---:|
| base düz 30 | 0,1243 / 0,1941 | 0,0352 / 0,1776 | 0,0936 / 0,2641 | 0,0936 / 0,2641 | 0,0659 / 0,2314 | 0,0659 / 0,2314 |
| base düz 60 | 0,1540 / 0,1385 | 0,0484 / 0,1839 | 0,0552 / 0,1485 | 0,0552 / 0,1485 | 0,0456 / 0,1429 | 0,0456 / 0,1429 |
| base dokulu 30 | 0,8960 / 0,6098 | 0,6471 / 0,5919 | 0,6515 / 0,5895 | 0,6515 / 0,5895 | 0,6412 / 0,5853 | 0,6412 / 0,5853 |
| base aydınlanma | 0,9154 / 1,3371 | 0,5639 / 0,9503 | 0,5759 / 0,9861 | 0,5578 / 0,9147 | 0,5692 / 0,9768 | 0,5515 / 0,9065 |
| alt düz 30 | 0,0764 / 0,2531 | 0,1010 / 0,2700 | 0,0573 / 0,2228 | 0,0640 / 0,2466 | 0,0555 / 0,2186 | 0,0642 / 0,2484 |
| alt düz 60 | 0,0567 / 0,2041 | 0,1009 / 0,2278 | 0,0292 / 0,1755 | 0,0433 / 0,2338 | 0,0307 / 0,1674 | 0,0486 / 0,2458 |
| alt dokulu 30 | 0,7226 / 0,6570 | 0,5603 / 0,6278 | 0,5608 / 0,6260 | 0,5595 / 0,6275 | 0,5637 / 0,6235 | 0,5624 / 0,6246 |
| alt aydınlanma | 0,6894 / 1,0884 | 0,4144 / 0,7631 | 0,4302 / 0,8200 | 0,3695 / 0,5934 | 0,4299 / 0,8120 | 0,3702 / 0,5899 |

Alt düz 30’da ek düzeltme iki çiftin izini ve zamansal RMS’sini artırıyor, ikisi de V3’ün altında kalıyor. Alt düz 60’ta iz V3’ün altında kalsa da zamansal RMS, Birch ve Maple için hem V3’ü hem Elm’i aşıyor. Dokulu duvarda yalnız dört basamaklı gösterime bakmak yanıltabilir. Base’de Beech’ten Maple’a bir pikselin ilk yaşındaki iz toplamı bir kod azaldı, sonraki geçişte kare hata toplamı üç kod² arttı.

## Enerji koşulu

[Önceki ölçümdeki](ONSETTRACE.md) f güncel fazın, r karşı fazın katkısı. Kanal başına 0–255 aralığında F = ‖f‖², R = ‖r‖². Güven boşluğu b, yeni yüzey işareti n. Geçmiş geçerliyse k = 0. Diğer durumda etkin miktar

    k = kırp(n,0,1) (1−b) max(F−2R−c,0) / (F+R+c+dF)

c, d faza bağlı. Kod² cinsinden c ilk fazda yaklaşık 21,35 ve ikinci fazda 37,08. Kural karşı faz katkısını güncel katkıya yaklaştırıyor. [Kaynakta](gladeshader.py) renk bileşeninin ağırlığı b+k. Ortak kanal değişimi, b+k pozitif olduğunda yeni hesabın ortak kaymasını alıyor. Son pikselin değişimi ayrıca sınırlara, hareket korumasına ve yuvarlamaya bağlı.

**Düz 60, alt ağ.** İlk yaşta faz 0’daki 2.373 merkezin tamamında F−2R−c pozitif. Faz 1'deki 2.373 merkezde tamamı negatif. Yaklaşık medyanlar sırasıyla +22,27 ve −202,25 kod². Aynı sırada F medyanları 99,00 ve 26,38, R medyanları 27,69 ve 95,85. Faz değiştiğinde güçlü ve zayıf katkının rolü yer değiştiriyor. İlk yaşta her iki fazda da b = 0. İlk fazdaki k medyanı 34/255.

İlk üç yaşta k > 0 olan merkez sayısı sırasıyla **2.373, 2.164, 432**. Üçünde de etkin faz 0. Dördüncü yaştan başlayarak etkin merkez kalmıyor. Başlangıçta kapalı olan 2.373 merkezin 2.164'ü sonradan açıldı. İlk yaş seçimi tek başına ek hatanın çoğunu kaçırıyor.

| Alt düz 60 · zamansal kare hata farkı, kod² | 0 → 0 | 0 → açık | Açık → 0 | Toplam | İlk yaşta kapalı olanların payı |
|---|---:|---:|---:|---:|---:|
| Birch eksi Ash | 0 | +504 | +1.195 | +1.699 | +996 |
| Maple eksi Beech | 0 | +814 | +1.491 | +2.305 | +1.600 |
| Birch eksi V3 | +45 | +227 | +653 | +925 | +398 |
| Maple eksi V3 | −127 | +490 | +970 | +1.333 | +873 |

Ardışık iki açık yaş yok. Son sütun aynı toplamın başka bir ayrımıdır. Her satırdaki toplam 4.746 × 5 × 3 kanal geçişi üzerindedir. Birch ve Maple'daki ek 1.699 ve 2.305 kod² artışın ortak RGB doğrultusunda kalan bölümleri sırasıyla 571,67 ve 779 kod². Geri kalanı kanal ortalaması çıkarıldıktan sonraki değişim. Bu son ayrım RGB8 çıkışında yapıldı. Doğrudan gölgelendiricideki renk terimine atfedilemez.

Aynı çiftler içinde tek pikselde en yüksek ek geçiş hatası +1 kod², tam 5 × 5 pencerede +25 kod². Örneğin Birch'te (50,67) merkezli pencerede 3 numaralı kare ve Maple'da (34,81) merkezli pencerede 2 numaralı kare. İkisi de ikinci yaşta. V3'e kıyasla iki yöntemde de en büyük tek piksel artışı (70,99) konumunda 6 numaralı karede +3 kod².

**Düz 30, alt ağ.** k ilk iki yaşta sırasıyla 5.586 ve 3.230 ayrı merkezde açılıyor. İkisinde de yine faz 0. Birch ile Ash'in zamansal kare hata farkı açılışta −45, kapanışta +1.914 kod². Maple ile Beech için +103 ve +2.230 kod². İki hızda da ek maliyetin büyük bölümü işaret kapanırken geliyor.

**Dokulu 30.** Base ağda yalnız ilk yaşta iki merkezde k pozitif. Alt ağda ilk iki yaşta 3.063 ve 1.956 merkezde etkin. Alt ağda zamansal kare hata artışı bu kez açılırken, +695 ve +645 kod². Kapanış −390 ve −421 kod² getirerek artışı kısmen telafi ediyor. İki üye de V3'ün altında. Düz duvarın kapanış bulgusunu her yüzeye yayamayız.

**Koyu aydınlanma.** 77.044 merkezden base ağda 77.004, alt ağda 76.224 tanesinde k ilk yaşta açılıyor. Daha sonra hiç açılmıyor. İlk yaş burada yalnız faz 0. Aynı ağlarda ilk karede pozitif k işaretine rağmen bir baytla gösterilen k değeri 2.418 ve 1.238 merkezde sıfır. Katkıların enerjisi yeniden hesaplandığında eşik çevresinde belirsiz 2 ve 44 merkez var. İki çiftte de bütün koşullar boyunca k = 0 olan yaşlarda ve olaysız eşlerde tek bir kanalın RGB8 sonucu değişmedi.

| Aydınlanma · ek işlem | İlk yaşta RGB'si değişen merkez | İlk yaşta izi büyüyen / küçülen merkez | İz farkı b = 0 / b > 0, kod toplamı | Zamansal fark, kod² toplamı |
|---|---:|---:|---:|---:|
| base Birch eksi Ash | 27.420 | 2.141 / 23.818 | −18.146 / −6.877 | −156.787 |
| base Maple eksi Beech | 26.885 | 2.051 / 23.427 | −17.870 / −6.726 | −152.906 |
| alt Birch eksi Ash | 51.797 | 5.149 / 43.584 | −62.799 / −21.416 | −370.129 |
| alt Maple eksi Beech | 51.609 | 5.091 / 43.528 | −61.695 / −21.097 | −359.794 |

Bir merkezde kanalların mutlak hata toplamı sabitken RGB değişebiliyor. Işıktaki net kazancın büyük kısmı sıfır boşluk grubundan geliyor. İlk hatanın küçülmesi sonraki eşe yaklaşmanın kesintisiz olmasını sağlamıyor. Alt ağda sıfırdan uzaklaşan ortalama hareket Ash 0,02948 → Birch 0,03239, Beech 0,02987 → Maple 0,03235. Bu ölçüde Elm 0,02843 ve V3 0,03720.

## Kayıt ve sınırlar

[Deney](gladesurface.py) Denge'nin dondurulmuş düzeninde, 384 × 216 piksel ve güç 3,00 ile yerel yazılımsal Vulkan kullandı. Mesa 25.2.8, llvmpipe LLVM 20.1.2, 256 bit. İki ağ × dört olay × iki eş × yedi yol × 12 kare = **1.344 kare**. Yollar V3, Elm, dört temiz Glade ve tek işaret kopyası. Yalnız işaret kopyasında Birch'in gösterim dönüşü değiştirildi. Bu yedinci yol kalite hesabına katılmadı. Duruş, kamera kayması, eksik hareket vektörü, önceki tüm yüzey tasarımı, gerçek oyun ve fiziksel ekran kartı burada sınanmadı. Süre ölçülmedi.

Her hareketli durumda elipsin son geçişini izleyen ilk tamamen açık merkezden itibaren altı kare izlendi. İki piksellik silüet payı ile altı yaşın tamamını vermeyen merkezler dışarıda. Düz 30 ve dokulu 30’da kare başına 18, düz 60’ta 9 piksel yatay hareket var. Işık olayında ilk altı giriş hedefin 2/5 yoğunluğunda. Diğer altı karede giriş olaysız eşle aynı. Ağ girişleri, kaynak maskeleri ve eşlerin aynı merkezde aynı RGB’yi gösterdiği çalışma sırasında doğrulandı.

[Kaydın](evidence/gladesurface.json) her iki ağdaki 144 ayrı AROW, AAGE ve RROW satırı karşılaştırıldı. [Crown base](evidence/crown-base.txt) ve [alt](evidence/crown-alt.txt) içinde V3 ve Elm için 48, [Glade base](evidence/glade-base.txt) ve [alt](evidence/glade-alt.txt) içinde V3 ve dört aday için 120 satır tam eşleşti. V3'ün 24 satırı iki karşılaştırmada ortaktır. [Freshgate](evidence/freshgate.json) de 48 kontrol satırını doğruladı. İşaret kopyası yalnız yerel deneyde var.

Kopya her pikselde k > 0 işaretini FP32 karşılaştırmasından, k büyüklüğünü ise 255 katsayısıyla yuvarlanmış bir bayttan alıyor. Pozitif ama baytta sıfıra düşenler `tiny` sayımında. Her iki ağda da olayın ve eşinin altı yaşındaki n > 0, n = 1, b = 0, geçerlilik, merkez güveninin sıfır oluşu ve faz işaretleri önceki [ONSETTRACE](evidence/onsettrace.json) ile piksel piksel eşleşti. Aynı kayıttaki f ve r bileşenleri 1/64 kod adımlı. n > 0, b = 0 ve geçmiş geçersizken F−2R−c işareti, bileşen başına ±(1/128 + 0,0001) kod ve kare toplamının farkında ±0,01 kod² payla tekrar denetlendi. Bu yardımcı sayısal kontrolde iki işaretin de mümkün kaldığı örnekler `boundary` alanında. Bu paylar etkinliği belirlemiyor. Farklı derlemeler arasında FP32'nin bit düzeyinde özdeşliği varsayılmadı.

* `records` içinde `scores` yaşa göre tamsayı toplamlarını verir. `on/off` ilk yaşın k işaretiyle seçilen aynı pikselleri izler. `open` ilk b = 0, `gap` ilk b > 0, `later` ilk yaşta kapalıyken sonra açılan, `never` hep kapalı merkezlerdir.
* `contrasts` her adayı V3 ve Elm'le, ek düzeltmeli üyeleri kendi eşleriyle karşılaştırır. `current_on` o yaştaki k, `10` ise pozitif k'den sıfıra geçiştir. Her yöntem için aynı maske alınır. Anahtar sağdaki yöntemin eksi soldakinin değerini gösterir. `positive` artış, `negative` azalış miktarı, `worse` ve `better` merkez sayılarıdır. Sıfır farklar iki sayıma da girmez.
* `chroma` iki işaretli kanal farkının (R−G, B−G) kare toplamı. `movement` ardışık işaretli hata değişiminin RGB kare toplamı. `common3` aynı değişimin üç kanal toplamının karesidir. Üçe bölünce ortak parlaklık doğrultusundaki pay bulunur. `away` ise önceki [geri dönüş tanımıyla](../denge/reversal.inc) sıfırdan uzaklaşan kanal hareketi.
* `worst` mutlak iz, `worst_step` zamansal kare hata artışının en yüksek piksel ve 5 × 5 toplamını verir. Tüm 25 merkez aynı gerçek kare ve yaşta olmalı. x, y, kare sıfırdan, yaş birden başlar. Geçişte bitiş karesi kullanılır. Piksel ve pencere sayıları, eş koşullardaki iki yöntemin hata toplamlarının farkıdır.

## Tekrar

Depodaki [test](test_gladesurface.py) geçici dosyalar olmadan sayımları, kaynak özetlerini, kayıtların çapraz eşleşmesini ve tüm grupların fark toplamlarını doğrular. Ham pikselleri yeniden çıkarmak için önce [yerel sürücüyü](LAVASTUDY.md) ve [dondurulmuş V3 derlemesini](CROWN-REPLAY.md) hazırlayın. Aşağıdaki komutlar depo kökünden çalışır. Önceki ONSETTRACE kopyalarının ham ikilileri duruyorsa `first` ve `second` için bu dizinler kullanılabilir. Komutlar önceki deney kayıtlarını yeniden yazmaz.

```bash
set -euo pipefail
source /workspace/scratch/env.sh
export L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES"
export LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1 NR_RDX_DIRECT_READBACK=1
export TMPDIR=/workspace/scratch/gladesurface
mkdir -p "$TMPDIR"
d=arastirma/sade-v4/odak
taskset -c 3 python3 -B "$d/test_gladesurface.py"
out=$(mktemp -d)
taskset -c 3 python3 -B "$d/crownshader.py" "$out/init20"
taskset -c 3 python3 -B "$d/gladeshader.py" "$out/init21"
cd "$d"
v3=/workspace/scratch/v3
taskset -c 3 python3 -B onsettrace_capture.py "$v3" "$out/init20/cedar_clean.comp" | tee "$out/start.log"
first=$(head -1 "$out/start.log")
taskset -c 3 python3 -B onsettrace_flat.py "$first" | tee "$out/flat.log"
second=$(head -1 "$out/flat.log")
taskset -c 3 python3 -B gladesurface.py --capture "$v3" "$out/init21" | tee "$out/run.log"
result=$(head -1 "$out/run.log")
taskset -c 3 python3 -B gladesurface.py --collect "$result" "$first" "$second"
taskset -c 3 python3 -B test_gladesurface.py
```
