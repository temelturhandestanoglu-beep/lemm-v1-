# İki geçici değişiklik · Düz duvardaki geçiş ve kaybedilen ışık tepkisi

**Alt ağın düz 60 koşulunda iki değişiklik de zamansal RMS'yi V3 düzeyinin altına indirdi.** Base düz duvarda ilk enerji katsayısı zaten sıfır kaldığından iki hızdaki kayıp sürdü. Koyu aydınlanmada Maple'ın Beech'e göre iz kazancının önemli bir kısmı geri verildi. Bu ölçümler [önceki incelemeyi](GLADESURFACE.md) açıklayan yerel tanılardır. Eğitim, aday seçimi ve sürüm kararını değiştirmez.

## Tek müdahale

Maple'ın ilk enerji katsayısı k, güncel katkı f ve karşı fazın katkısı r üzerinden hesaplanıyor. F = ‖f‖², R = ‖r‖². Koşul, katsayılar, olağan boşluk onarımı, hareket koruması ve 3,00 etki gücü aynı kaldı. [Betik](energycurve.py) aynı temiz kaynağın iki geçici kopyasında k hesaplandıktan hemen sonra aşağıdaki işlemlerden birini uyguladı.

* **kρ²** için ρ = max(0, 1 − √(R / max(F, 10⁻¹²))). F ve R normalize RGB'de ölçülür. Pozitif k zaten F'nin faza bağlı gürültü payından büyük olmasını gerektiriyor. Küçük alt sınır yalnız bölmeyi güvenli kılar.
* **k²** için k kendisiyle bir kez çarpılır. Yeni bir bölme veya karekök yok.

İki işlem de k'nin açık olduğu bölgeyi gerçek sayı hesabında koruyor. k > 0 iken F > 2R + c ve c > 0 olduğundan ρ pozitiftir. Mevcut k sıfır ile bir arasında. Yalnız çarpanı küçültmek, son RGB8 hatasının daima küçüleceği anlamına gelmiyor. Aşağıdaki sınıflar önceki FP32 k işaretine göre seçildi.

## Sekiz koşul

Her hücre altı yaşta **ortalama mutlak iz / beş geçişte zamansal RMS** verir. İz, her yöntemin olayı ile aynı yöntemin olay içermeyen eşinin RGB8 farkına dayanır. Zamansal RMS ardışık işaretli farkların değişimini ölçer. Birim kod, düşük değer daha iyi.

| Ağ ve koşul | V3 | Beech | Maple | kρ² | k² |
|---|---:|---:|---:|---:|---:|
| base düz 30 | 0,12428 / 0,19408 | 0,06587 / 0,23136 | 0,06587 / 0,23136 | 0,06587 / 0,23136 | 0,06587 / 0,23136 |
| base düz 60 | 0,15399 / 0,13852 | 0,04564 / 0,14286 | 0,04564 / 0,14286 | 0,04564 / 0,14286 | 0,04564 / 0,14286 |
| base dokulu 30 | 0,89595 / 0,60980 | 0,64118 / 0,58530 | 0,64118 / 0,58532 | 0,64118 / 0,58530 | 0,64118 / 0,58530 |
| base ışık | 0,91545 / 1,33713 | 0,56919 / 0,97677 | 0,55145 / 0,90652 | 0,56453 / 0,95777 | 0,56703 / 0,96756 |
| alt düz 30 | 0,07636 / 0,25309 | 0,05545 / 0,21864 | 0,06415 / 0,24845 | 0,05570 / 0,22023 | 0,05557 / 0,21959 |
| alt düz 60 | 0,05667 / 0,20415 | 0,03068 / 0,16740 | 0,04865 / 0,24577 | 0,03191 / 0,16982 | 0,03125 / 0,16795 |
| alt dokulu 30 | 0,72260 / 0,65703 | 0,56375 / 0,62353 | 0,56240 / 0,62460 | 0,56334 / 0,62357 | 0,56355 / 0,62353 |
| alt ışık | 0,68943 / 1,08839 | 0,42986 / 0,81200 | 0,37016 / 0,58993 | 0,41098 / 0,71764 | 0,41559 / 0,73474 |

## Kapanış nerede değişti?

Aşağıdaki değerler Beech'e göre toplam zamansal kare hata farkı. Her hücrede sırasıyla k açılırken ve kapanırken oluşan farklar var. Birim kod², pozitif değer kayıp. Bir pikselin ilgili iki yaşında da k = 0 ise fark sıfır. Ardışık iki etkin yaş gözlenmedi. Satırların örnek sayıları değişiyor.

| Ağ ve koşul | Merkez | Maple | kρ² | k² |
|---|---:|---:|---:|---:|
| base düz 30 | 11.172 | 0 / 0 | 0 / 0 | 0 / 0 |
| base düz 60 | 4.746 | 0 / 0 | 0 / 0 | 0 / 0 |
| base dokulu 30 | 11.172 | 0 / +3 | 0 / 0 | 0 / 0 |
| base ışık | 77.044 | 0 / −152.906 | 0 / −42.476 | 0 / −20.709 |
| alt düz 30 | 11.172 | +103 / +2.230 | −79 / +196 | −40 / +110 |
| alt düz 60 | 4.746 | +814 / +1.491 | −25 / +83 | −18 / +31 |
| alt dokulu 30 | 11.172 | +645 / −421 | +138 / −130 | +48 / −48 |
| alt ışık | 77.044 | 0 / −359.794 | 0 / −166.809 | 0 / −138.112 |

Alt düz 60'ta Beech'e göre toplam fazladan kare hata Maple'da 2.305, kρ² ile 58 ve k² ile 13 kod². Geriye hâlâ yerel kayıplar kalıyor. Maple'a göre kρ²'de toplam artış 83, azalış 2.330 kod². k²'de artış 120, azalış 2.412 kod². En kötü 5 × 5 geçiş penceresi iki tanıda da (80,82) merkezinde 7 numaralı karede ikinci yaşta, sırasıyla +4 ve +6 kod². Aynı satırda sıfırdan uzaklaşan ortalama hareket V3 0,00514, Beech 0,00701, Maple 0,01934, kρ² 0,00709 ve k² 0,00697. Bu ayrı ölçüde iki tanı da V3'ü aşmaya devam ediyor.

Dokulu 30'da base ağın bir merkezinde Maple ile sağlanan tek kodluk mutlak iz kazancı her iki tanıda kayboldu. Alt ağda Beech'e göre iz azalması Maple'da 271, kρ²'de 82 ve k²'de 40 kod toplamı. k²'nin net zamansal farkı sıfır görünmesine rağmen işaret açılırken ve kapanırken karşıt yönde 48'er kod² var. Hiçbir ortalama tüm merkezlerin düzeldiğini göstermiyor.

## Aydınlanmadaki bedel

İki ağda da aydınlanma yalnız faz 0'da başlıyor. Ek katsayı ilk yaşta etkin olabildi, sonraki beş yaşta sıfırdı. Bu yüzden iz farkı ilk yaştan, zamansal değişim de ilk geçişten geliyor. Korunan pay, Beech'ten tanıya iz azalmasının Beech'ten Maple'a iz azalmasına oranı. Son sütun aynı ağın Maple sonucuna göre mutlak RGB hata toplamı artan ve azalan ilk yaş merkezlerini sayıyor.

| Ağ ve tanı | İlk yaş iz | Beech'e göre iz azalması, toplam kod | Korunan pay | İz artan / azalan merkez |
|---|---:|---:|---:|---:|
| base kρ² | 1,76615 | 6.466 | %26,3 | 18.189 / 1.548 |
| base k² | 1,78119 | 2.989 | %12,2 | 21.183 / 1.790 |
| alt kρ² | 1,25074 | 26.187 | %31,6 | 40.200 / 4.179 |
| alt k² | 1,27840 | 19.794 | %23,9 | 42.303 / 4.863 |

Örneğin alt ağın 7 numaralı karesinde ikinci yaşta, (188,100) merkezli 5 × 5 pencerede Maple'a göre zamansal kare hata kρ² ile 358 ve k² ile 366 kod² arttı. Renk farklarının RMS’si (R−G ve B−G) aynı koşul genelinde Maple 0,88306, kρ² 1,10704 ve k² 1,13301. Base ağda bunlar 0,91296, 0,96247 ve 0,96961. Duvardaki kapanış etkisinin azaltılması ışıkta yararlı olan ilk tepkiyi de zayıflattı.

## Doğrulama ve kapsam

[Ham toplamlar ve işaret ayrımları](evidence/energycurve.json) önceki [Glade kaydının](evidence/gladesurface.json) görüntüleri ve k işaretleriyle eşleştirildi. Aynı 384 × 216 düzeninde 2 ağ × 4 olay × 2 eş × 12 kare × 3 yol = **576 yeni kare**. Burada V3 ve iki geçici tanı yeniden çalıştı. Dondurulmuş Beech ile Maple'ın önceki çıktıları SHA-256 denetimiyle kullanıldı. V3'ün olay ve eşlerinde altı yaşın 7.497.648 RGB8 kanalının hepsi önceki çalışmayla özdeş. Önceki Beech, Maple ve V3 ölçüleri 72 satırda Glade CI kaydıyla eşleşti. Yerel V3 tekrarındaki 24 satır da aynı. İki geçici yöntem yalnız yerel olarak ölçüldü.

İki tanı da k = 0 merkezlerinde ve olaysız eşlerde Maple ve Beech ile birebir aynı RGB8 çıktısını verdi. Bu sonuç seçilmiş altı yaşın maskesiyle sınırlı. `scores` önceki tanıdaki yaş ve bölge toplamlarını, `changes` çıktı değişimlerini, `contrasts` V3, Beech ve Maple'a göre artan ve azalan miktarları ayrı tutuyor. `01` ve `10` işaretin açılması ve kapanması. Piksel ve 5 × 5 konumları sıfırdan başlayan ekran ve kare koordinatlarıyla, yaşlar birden başlayarak kaydedildi.

Çalışan Vulkan SPIR-V'de 173 görüntü okuma, 47 yazma ve 18 bariyer sayıldı. [Aynı statik denetimin](cost.py) ayrı shaderc optimizasyonunda 674, 131 ve 15 çıktı. İki derlemede de Maple'a göre bu üç sayı değişmedi. Optimize matematik komutu sayısı Maple 11.198, kρ² 11.205 ve k² 11.199. Komut sayımı kare süresini vermez. Yerel Mesa 25.2.8 ve llvmpipe LLVM 20.1.2 kullanıldı. Fiziksel donanım, oyun, yeni ağ ve hız değerlendirilmedi.

## Tekrar

[Denetim](test_energycurve.py) depodaki kayıtla tek başına çalışır. Tam tekrar için [Glade ölçümünün](GLADESURFACE.md) geçici klasörünü, Mesa ortamını ve V3 dizinini koruyun. Odak dizininde `result` önceki Glade çalışmasının `record.json`, `base.bin`, `alt.bin` ile kaynakları içeren klasörüdür. Statik denetim için `libshaderc.so.1` ve `spirv-dis` gerekir.

```bash
taskset -c 3 python3 -B test_energycurve.py
export TMPDIR=/workspace/scratch/energycurve
mkdir -p "$TMPDIR"
log=$(mktemp)
taskset -c 3 python3 -B energycurve.py --capture "$v3" "$result" | tee "$log"
new=$(head -1 "$log")
taskset -c 3 python3 -B energycurve.py --collect "$new" "$result"
taskset -c 3 python3 -B test_energycurve.py
```
