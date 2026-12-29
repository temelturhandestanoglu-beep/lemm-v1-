# Standart Silver, ek Sade V3 arşivleri
[Doğrulama ve tekrar](../../../tests/lab222/silver3.py) · [Bütün bölgeler](silver3.csv) · [Kimlikler](silver3.json)

**Arşiv tekrarı.** Silver Optimized Quality, gerçek oyun, RX 9070 XT ve yeni bir ağ çalıştırması bu deneyde yok. İki doğrulanmış Actions arşivindeki standart Silver çıktıları kullanıldı. [Önceki g2 ölçümüne](silver.csv) sekiz çift daha eklendi. Böylece iki arşivdeki 20 klibin 160 karesi kapsandı. Hareketli 24 piksel genişliğinde bir şerit ve aynı zeminin şeritsiz ayrı çekimi. Her klip 320×320, sekiz kare, RGBA8. Yalnız dış Surface tekrarı için kodlar 255'e bölünüp FP16'ya çevrildi.

Aşağıdaki sayılar sekiz kare boyunca şeridin **sol ve sağ 16 piksellik dış bölgelerinde** değişen piksel-kare sayısıdır. Her iki bölge y=21…299. Her birinde 35.712 piksel-kare var. İlk sayı çifti eski DXBC Surface ile giriş farkı. A, B, C sütunları deneme çıktısının eski filtreli çıktıya göre farkı. İki kez işlenen her dizide sonuçlar eş, alfa korunmuş. Aynı girdilerdeki kaynak HLSL ve paket DXBC sonuçları arasında değişen piksel sayısı 0.

| Klip | Eski filtre, sol / sağ | A | B | C | C, hiç örtülmeyen duvar |
|---|---:|---:|---:|---:|---:|
| cool-g1 | 0 / 1 | 1394 / 1492 | 2287 / 1323 | 2383 / 307 | 1608 |
| cool-g3 | 5 / 9 | 2670 / 1952 | 3960 / 1856 | 4280 / 183 | 1520 |
| warm-f1 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 |
| warm-f2 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 |
| warm-f3 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 14 |
| warm-g1 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 |
| warm-g3 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 12 |
| warm-n3 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 12 |

Warm 3,00 kayıtlarında iki dış bölgede hiçbir dış filtre sonucu değiştirmedi. Derinlik verilmeyen n3 ile derinliği yalnız kazanç için kullanan g3 zaten filtre öncesinde sol bölgede 2.783, sağda 2.722 piksel-karede farklıydı. Bu fark bir kalite kararı sağlamaz.

Cool 3,00 kaydında sol bölgedeki çıplak duvara göre pozitif fark toplamı eski filtrede 332,80 ve B'de 308,41. Aynı bölgede eksi fark toplamı 24,71'den 24,73'e çıktı. Sağda pozitif fark 248,63 → 238,86, eksi fark 53,64 → 53,72. C sol bölgede eksi farkı 28,20'ye taşıdı. Bu karşılaştırma duvar rengini yaklaşık referans olarak kullanıyor. Şeridin kendisinde duvar geçerli hedef olamaz. Duvarın hiç örtülmeyen kısmı dahi ağın sahneye verdiği yanıttan etkilenebilir. Bu nedenle sonuçlardan kalite yüzdesi çıkarılmadı.

## Doğrulama

* 17985033994 (warm) ve 17989329368 (cool) ZIP SHA-256 değerleri, standart Silver ağırlık kimliği ve iki V3 shader özeti eski 8bb2d743 testinde sabitlenenlerle eşleştirildi. İki kayıt için de görev, güç, yöntem, çağrı ve dispatch dizisi, çıktı özeti, her karenin RGBA, alfa ve derinliği denetlendi. İlk karede iki, sonra birer ağ çağrısı, çağrı başına 153 dispatch. Arşivdeki iki kaydın kare özetleri eşleşti. Surface iki bağımsız işlemle yeniden çalıştırıldı. Ayrı bir 3,00 tekrarıyla ortak 936 satırdaki ölçümler de eşleşti.
* Sayı Sade gücünü belirtir. g yalnız güç artırımı için derinlik, f tam kılavuz, n derinlik yok. g1 ve g2'de derinlik mevcut ve bağlı değil. g3 ve f serisinde derinlik ilk karede bağlı, sonraki yedi karede kullanılmış. n3'te derinlik verisi yok. Cool arşivinde yalnız g1, g2, g3 var.
* CSV'nin her kaydı tek kare ve tek bölge. input_vs_g2 ve input_vs_g3 aynı bölgedeki işlenmemiş RenoDX çıktılarının fark sayısı. Güç değişimiyle kılavuz bağlanması birlikte değişebilir. revealed, önceki karede kapalıyken bu karede açılan yer. control, hiçbir karede örtülmeyen alan. Dış bölgelerle örtüşebilen bu bölgeler toplanamaz. wall_H ve wall_D aynı karenin şeritsiz, filtresiz çıktısına göre pozitif ve eksi luma farklarının mutlak toplamları.
* Doğrulanmış iki Actions ZIP'ini sayısal kimlikle adlandırıp aynı klasöre yerleştirin. LEMMY_222_ZIP tam 2.1.22 paketini göstermeli. Komut `python3 -B tests/lab222/silver3.py ARSIV_KLASORU evidence/2.1.23/silver`. Ortam ve Surface bağımlılıkları [köken deneyinde](../KOKEN.md) kayıtlı.
