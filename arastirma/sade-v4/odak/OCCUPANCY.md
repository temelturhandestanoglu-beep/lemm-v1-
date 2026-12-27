# 20. seri öncesi · Renk bilgisinin kullanıldığı kareler

Güç 3,00 için yazılımsal Vulkan aygıtında, 19. serinin [Larch kaynağından](groveshader.py) üretilmiş geçici kopyalar ölçüldü. Amaç, [sabit merkezde elle değiştirilen güvenin](SUMSHIFT.md) gerçek gösterim hesabında hangi koşullarda değiştiğini ve hangi renk bilgisinin o anda kullanılabildiğini görmek. [Kayıt](evidence/occupancy.json) ayrı bir yerel tanıdır. Aday, oyun testi veya fiziksel GPU süresi içermez.

## Sonuç

**Geçmişin geçersiz olduğu ilk karede boşluk, ışık deneylerinin çoğunda yükseldi. Hareketli şeklin açtığı duvarda ise altı kare boyunca sıfır kaldı.** İki durumda da katkının kendisi renk bilgisi taşıyor. Sadece boşlukla çarpılan bir renk terimi bu duvarların açılmasında çalışamaz. İlk karede geçerli bir geçmişi zorunlu tutmak da her iki durumu eler.

[Önceki ışık deneyinin](GAPTRACE.md) 18 olay ve 18 eşinde, altı karedeki boşluk uçları ve kullanılabilirlik sayıları tek tek eşleşti. Ölçümler llvmpipe LLVM 19.1.7 ile yapıldı. Her ışık satırında 1.386.792, açılma satırında 95.508 merkez var. Geçmiş farkı güncel ve taşınan katkılar arasındaki renk farkını, açık sütunu geçerli geçmiş, yaş < 1 ve merkez çarpanı > 0 koşullarının birleşimini gösterir. Etkin sütununda Jasper’ın ortak düzeltmesinin sıfırdan farklı olduğu merkezler sayılır.

| Olay | Kare | Geçerli geçmiş | Boşluk > 0 | Geçmiş farkı > 1 kod | Açık | Etkin |
|---|---:|---:|---:|---:|---:|---:|
| Işık | 1 | 0 | 1.314.628 | 1.386.573 | 0 | 0 |
| Işık | 2 | 1.386.792 | 0 | 1.383.502 | 98 | 66 |
| Işık | 3 | 1.386.792 | 0 | 429.976 | 1.327.771 | 339.711 |
| Işık | 4–6, her biri | 1.386.792 | 0 | 0 | 1.386.792 | 0 |
| Açılma | 1 | 0 | 0 | 94.168 | 0 | 0 |
| Açılma | 2 | 33.988 | 0 | 91.710 | 153 | 82 |
| Açılma | 3 | 91.726 | 0 | 20.521 | 46.962 | 11.374 |
| Açılma | 4 | 95.508 | 0 | 0 | 93.894 | 0 |
| Açılma | 5–6, her biri | 95.508 | 0 | 0 | 95.508 | 0 |

* **İlk ışık karesi.** Boşluk 1.232.704 yerde tam bir, 81.924 yerde arada, 72.164 yerde sıfırdı. X ve Q için varsayılan tam renk eki, koruma öncesinde 1.275.982 yerde bir kodu aşardı. İkinci kareye geçerken aynı merkezlerin tümü sıfır boşluğa döndü. Gerçek geçişte P ve Q da değiştiğinden bu sayım, sabit P ve Q ile ölçülen adım sayılarını doğrulamaz.
* **İkinci ışık karesi.** Geçmiş tekrar kullanılabiliyor. Ancak merkez farkı 1.386.694 konumda ölçülmüş sıfır. Kalan 98 konumda ölçüm yapılmamış. Taşınan geçmişin renk farkı büyük olsa da mevcut hareket çarpanına bağlı bir renk terimi burada çok az yeri etkiler.
* **Üçüncü ışık karesi.** Etkin 339.711 merkezin tamamı iki karelik parlama `flash5` koşulunda. Bu parlama slot 1’de sona erdi. Slot 0’da sona eren aydınlanma ve kararmada sayı sıfırdı. Ek kontrolde aynı iki karelik parlama bir kare ötelenince (`flash6`, 462.264 merkez) ikinci karede 8, üçüncüde 0 etkin merkez kaldı. Öteleme hem fazı hem önceki karelerin sırasını değiştirir. Sadece slotun neden olduğu sonucu çıkarılamaz.
* **Açılan duvar.** İlk karede 95.508 merkezin tamamında merkez Trust sıfır. Buna rağmen geniş çevre desteğiyle boşluk da sıfır. İkinci karede Trust her yerde bir, fakat çevre koşulunu geçen 33.988 merkezden yalnız 2.710’unda yaş birin altına indi. Üçüncü karede 6.349 merkezde hem geçmiş renk farkı bir kodu aştı hem Jasper etkin oldu.
* **Bütün etkin noktalar** bu düzenekte merkez farkının ölçülmediği −1 dalındaydı. Bu gözlem −1 değerinin tek başına yeterli olduğunu göstermez. Sabit eşlerde bütün yaşlarda geçmiş geçerli, ortak hareket terimi sıfır ve geçmiş renk farkı bir kodun altında veya eşit kaldı.

### Üç koşulda katkının büyüklüğü

Her hücre medyanı kod cinsinden verir. Son sütunda ilk üç kare sıralıdır. Eski ölçümün ilk karede geçersiz kaldığı dikkate alınmalıdır. Ek ölçümde en yüksek sınıf 251 olduğu için 255 sınırında doygunluk görülmedi.

| Ağ | Yüzey ve olay | İlk ham tepe | İlk ham renk | Geçmiş renk farkı 1 / 2 / 3 |
|---|---|---:|---:|---:|
| base | Koyu, yürüyüş 30 | 7,25 | 6,25 | 2,25 / 2 / 0 |
| alt | Koyu, yürüyüş 30 | 8,50 | 9,75 | 4 / 3,25 / 0 |
| base | Koyu, aydınlanma | 8,75 | 7,75 | 4,75 / 3,25 / 0 |
| alt | Koyu, aydınlanma | 11,25 | 13 | 7,75 / 5 / 0 |
| base | Renkli, kararma | 14 | 22,50 | 22,50 / 22,75 / 0 |
| alt | Renkli, kararma | 14 | 21,25 | 21,25 / 16,75 / 0 |

## Gözlemlerin anlamı

[il.comp içindeki joined](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L743) ve [V4’ün eklediği kayıtlar](jointshader.py) aynı anda birkaç farklı bilgi taşır.

* `usable` veya `v4_valid` için merkez Trust ≥ 0,999 ve üçüncü düzeydeki çevre desteği > 0,998 gerekir. `gap` ayrı bir değişkendir. Uzaktaki destekten gelen `wide` ve yakındaki ağırlıklı `used` üzerinden 1 − mix(wide, 1, used) hesaplanır. Tam çevre desteği, geçmişi kullanılamayan merkeze de sıfır boşluk verebilir. Erken çıkışta boşluk başlangıç değeri olan sıfırda kalır.
* `age` V4’ün `g_new` ağırlığıdır. Beş konumdaki açılma bilgisinin ortalaması `g_late` ile başlar, çevre desteğine göre yükseltilebilir. [Gösterim adımında](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L2063) çizgi bilgisi yoksa sıfırlanabilir. Bu değer takvimde geçen kare sayısı değildir.
* Kaynakta `aux` adlı alan yok. Burada `aux` ile gösterilen yardımcı gözlem `v4_change`, yani sabit ekran konumundaki güncel ve önceki girişin en yüksek mutlak kanal farkıdır. Yalnız erken dönüş olmadığında ve hız 0,25’in altında ölçülür. Ölçülmeyen durumda −1 kalır. [Hareket çarpanı](jointshader.py) −1 için 1, ölçülmüş sıfır için 0’dır. `aux` alanından erken dönüş ile yüksek hız tek başına ayırt edilemez.
* `raw` ağ cevabından o geçişin girişi çıkarıldıktan sonra çalışma grubunun FP16 belleğinde tutulan `now_at(ix).rgb` katkısıdır. Ölçüm en yüksek mutlak kanalı verir. `colour` ham katkının, `colour_delta` aynı geçişin taşınan eski katkısıyla farkının max(|R−G|, |B−G|) değeridir. Geçersiz geçmişte bu farkın büyüklüğü güvenilir eşleşme göstermez.
* `motion` mevcut Jasper düzeltmesinin RGB’ye ortak eklediği ortalamanın sıfırdan farklı olmasıdır. Bu terim yalnız geçerli geçmişte, boşluk birden küçükken, yaş ve merkez çarpanları izin verirse ve vektör koşulları da sağlanırsa çalışır. Son RGB koruması ve yuvarlama etkisini bu sayı göstermez.
* `sum_colour`, [tam ek](sumshift.py) varsayımında **koruma öncesi** ek renk büyüklüğünün bir kodu aşmasıdır. Ölçülen X, sınırlı Q ve g = gap için 1,1220703125 × [2 / (2 − 0,4g) − 1] × max(|R−G|, |B−G|) kullanılır. Kanal farkları Q−X üzerindedir. Tanı bu eklentiyi görüntüye veya geçmişe yazmaz. Sonuç ardışık kareler arasındaki sıçrama ya da görsel kazanım sayısı olarak okunamaz.

## Kurulum ve kayıt

[Önceki ışık düzeneğinin](../isik/after.cpp) 384 × 216 görüntülerinde üç yüzey ve iki vekil ağ kullanıldı. Işıkta önceki dokuz koşula ek olarak bir kare ötelenmiş parlama (`flash6`) var. Açılmada iki hız için derinlik ve hareket girdileri var. Maske, şeklin geçtiği bir merkezde ilk tam açık kareyi ve onu izleyen beş kareyi alır. Aynı ekran konumundaki altı gözlem üst üste konur. Hareketle izlenen dünya noktaları ölçülmez. İlk açık kare, klibin ilk karesiyle karıştırılmamalı.

[Ana ölçüm](occupancy_capture.py) ağ başına 18 koşulun her birinde hem olay hem olaysız eş için temiz Larch ve tanı kopyasını 12 kare çalıştırır. Toplam 1.728 kare. [Ek ölçüm](occupancy_fine.py) koyu yüzeyde hızlı yürüyüş ve aydınlanma ile renkli yüzeyde kararma için 288 kare daha çalıştırır. Her iki yolda ağ girdileri, sıfırlamalar, çağrı sayısı, sürüm ve oyunun RGB girdileri kontrol edilir. Tanı yalnız `v4_picture` dönüşünü değiştirir. Merkezler dışında kalan ilk satırda 256 değerlik üç bağımsız rampa, başlangıç karesi hariç her tanı karesinde kayıpsız okunmalıdır. Bu yöntem FP16 ve RGB8 yazma yolundaki kod aktarımını da denetler.

[Okuyucu](occupancy.py) 24 bite sığdırılmış sınıfları çözer. `cases` her koşul, olay/eş ve kare için ortak dağılımı [kod, adet] çiftleriyle tutar. Sınıf sırası ve tabanları `bins` alanındadır. En son alan en düşük basamaktadır.

| Alan | Artan sırada sınıflar |
|---|---|
| gap, age | 0, (0, ¼], (¼, ½], (½, ¾], (¾, 1), 1 |
| usable, slot, motion, sum_colour | 0, 1 |
| aux | ölçülmedi, 0, (0, 0,5], (0,5, 1], (1, 3), ≥ 3 kod |
| raw, colour, colour_delta | 0, (0, 0,5], (0,5, 1], (1, 3], > 3 kod |
| trust, used, late | ≤ 0, (0, 1), ≥ 1 |

`fine_cases` son üç genliği çeyrek kod çözünürlükle, eşit uzaklıkta çift tamsayıya yuvarlayarak ayrı ayrı verir. En büyük sınıf 255’te doyar. `transitions` satırları önceki, sütunları sonraki aynı konumu sayar. Durumlar sırasıyla geçerli geçmiş, geçmiş geçersiz ve boşluk sıfır, ara boşluk, tam boşluktur.

## Tekrar

[Derleme ortamında](NULL-REPLAY.md) depo kökünden çalıştırılır. İlk iki ölçüm betiği geçici klasör yolunu ilk satırda bildirir. Yerel kurulumda hazır temiz Larch dosyası da kullanılabilir. SHA-256 özeti `a67e3df91a111a95dbec12d83771458dea52d31274fc6317a59c053d4882da27` olmalıdır.

```bash
source /workspace/scratch/env.sh
export TMPDIR=/workspace/scratch/occupancy LP_NUM_THREADS=1
export MESA_SHADER_CACHE_DIR="$TMPDIR/cache"
mkdir -p "$TMPDIR"
odak=arastirma/sade-v4/odak
taskset -c 3 python3 -B "$odak/groveshader.py" "$TMPDIR/source"
clean="$TMPDIR/source/larch_clean.comp"
cd "$odak"
taskset -c 3 python3 -B occupancy_capture.py /workspace/scratch/v3 "$clean" | tee "$TMPDIR/main.log"
taskset -c 3 python3 -B occupancy_fine.py /workspace/scratch/v3 "$clean" | tee "$TMPDIR/fine.log"
taskset -c 3 python3 -B occupancy.py "$(head -1 "$TMPDIR/main.log")" "$(head -1 "$TMPDIR/fine.log")"
taskset -c 3 python3 -B test_occupancy.py --source "$clean"
```

`python3 -B occupancy.py` arşivi yeniden ölçmeden denetler. İki ek yol verilirse yalnız bu ölçümün JSON kaydı yenilenir.
