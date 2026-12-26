# RX 9070 XT üzerinde ters sıralı tekrarların denetimi

Bu klasörde **gerçek oyun ölçümü yok**. Betik yalnız kayıt okur. Oyun, ayar, kurulum ve sürüme dokunmaz. [Mevcut yöntem](../../timing/README.md) ile aynı istatistikleri [paired.py](../../timing/paired.py) üzerinden hesaplar. Python 3.10 veya sonrası yeterlidir.

```sh
python -B -m unittest -v test_crosscheck
python -B crosscheck.py deney.json iz.csv > rapor.json
```

İlk komut yalnız yapay sayıları sınar. İkinci komut için aynı oyun, sahne, model, güç, ısınma evresi ve koşullara ait iki girdi gerekir. 1.00, 2.00 ve 3.00 ayrı dosyalarda kalır. Her bağımsız sahne ve deneyin sonucu ayrı incelenir. Olumsuz bir bölge diğerleriyle ortalanmaz.

## Ölçüm düzeni

Tek numaralı bloklarda önce V3 → V4 → V3, sonra V4 → V3 → V4 çalıştırılır. Çift numaralı bloklarda iki üçlünün yeri değişir. Her bölümde aynı kayıtlı giriş dizisini, süreyi, kamera yolunu, başlangıç durumunu, sürücüyü, saatleri, ısınmayı ve ayarları kullan. Blokları bağımsız tekrarla. Başlamadan önce blok sayısını, sahneleri ve donanım koşullarını kaydet. İstenen sonuç çıkınca deneyi kesmek güven hesabını bozar.

```csv
round,leg,gpu,driver,build,scene,model,power,resolution,fg,cap,controls,frame,render_ms,present_ms,input_to_light_ms,capture_sha256,variant_sha256,lost_events
```

- `round` 1'den başlar. Tek blokta `leg` sırası `v3a,v4,v3b,v4a,v3,v4b`, çift blokta `v4a,v3,v4b,v3a,v4,v3b`. Her bölümde `frame` sıfırdan başlar. Kaynak ve sunum için en az 1.000'er aralık, fiziksel girişten ışığa en az 100 bağımsız örnek gerekir. Her dizide yalnız sondaki hücreler boş kalabilir. FG kullanıldığında kaynak ve sunum sayıları farklı olabilir.
- Her bölümün özgün ham kayıt paketinin SHA-256 özeti `capture_sha256` olur. Aynı paketi yeniden kullanma. Çalışan yapının özeti `variant_sha256` alanına yazılır. Her ikisi de bölüm boyunca aynıdır. `lost_events` kayıt aracının bildirdiği kayıp olay sayısıdır. Bilinmeyen değer sıfır yazılamaz. Kayıp olaylı bölüm kabul edilmez.
- Kare aralığı ve render süresi fiziksel giriş gecikmesi yerine geçmez. Donanım girdisiyle ekrandaki ışık değişimini aynı zaman tabanında ölç. Ham kayıtları, kalibrasyonu, çalışma günlüklerini ve ayarları sakla. CSV sırası gerçek yakalama sırasını yansıtmalı.

## Deney kaydı

`deney.json` düz bir JSON nesnesidir. Alan isimleri aşağıda verilmiştir. Sayısal iki hata sınırı ve `settings` dışındaki alanlar dolu metindir.

| Alanlar | İçerik |
| --- | --- |
| `kind`, `adapter`, `input_method` | Oyunda sırasıyla `physical_game`, `hardware`, `physical_input_to_light`. Birim sınavlarında `synthetic_control`, `synthetic`, `synthetic`. |
| `candidate`, `v3_sha256`, `v4_sha256` | Adayın adı ve iki farklı yapının ayrı özetleri |
| `game`, `game_build`, `machine`, `meter` | Oyun, oyun sürümü, fiziksel sistem ve girişten ışığa ölçüm cihazı |
| `queue`, `vsync`, `latency_mode` | Korunan kuyruk, VSync ve gecikme ayarları |
| `settings` | CSV başlığında `gpu` ile `controls` arasındaki on alanın tamamını içeren nesne. Değerler metin olarak her satırla bire bir eşleşir. Fiziksel hedef `AMD Radeon RX 9070 XT`. |
| `frame_error_ms`, `input_error_ms` | Her bir aralık için kalibrasyonla desteklenmiş, pozitif mutlak hata üst sınırları. İlki kaynak ve sunumu birlikte kapsar. Standart sapma girilmez. |
| `trace_sha256` | Tamamlanmış CSV dosyasının baytlarından hesaplanan SHA-256. Tüm özetler küçük harfli 64 basamaklı onaltılık metin. |

`build` ortak deney tabanını, `controls` sabit kalan ayar ve tekrar yolunu tanımlar. [Sentetik üretici](test_crosscheck.py) biçim örneğidir. Örnek değerleri ölçüm olarak kullanma.

## İşaret ve belirsizlik

Her blokta her ölçüt için dört zaman farkı sırayla V4−V3a, V4−V3b, V4a−V3 ve V4b−V3'tür. Pozitif fark kötüleşmedir. FPS ve %1 düşük FPS karşılaştırmadan önce `1000 / FPS` ile milisaniyeye döner. Ham ölçütler `legs`, dört fark `differences_ms` içinde kalır. Kaynak ve sunumun en büyük ardışık aralık farkı (`jump`) ve üç akışın ayrı maksimumları tekil sıçramaları gösterir. Bu tarama mikro takılmanın tüm türlerini kapsamaz.

Her ölçütün blok içi en kötü farkı alınır. Bağımsız ve aynı dağılımlı bloklar varsayımıyla bu farkların medyanı için tek taraflı %95 eşzamanlı üst sınır hesaplanır. Bu güven düzeyi tek dosyada 16 ölçütü kapsar. Binom(n, 0.5) dağılımında en az k gelme olasılığının 0.05/16'yı geçmediği en küçük k seçilir. Sıralı dizinin k'ıncı değerine iki aralık hatası, ardışık farkta dört aralık hatası eklenir. Kayıp toleransı sıfırdır.

- `adverse_sample` tek bir fark dahi pozitif olduğunda görünür. Bu gözlem tek başına neden kanıtı değildir.
- `inconclusive` üst sınır hesaplanamadığında veya sıfırı geçtiğinde görünür. Mevcut üç blokluk taban korunur. 3–8 blokta bu güven düzeyi için yeterli sıra istatistiği yoktur.
- `no_loss_observed_in_sample` yalnız sağlanan veriyi anlatır. Her raporda `verified` yanlıştır. Girişler tutarsızsa betik hata koduyla durur.

Betik gerçek kartı, çalışan ikiliyi, ölçüm cihazını, blokların bağımsızlığını, kayıt paketlerini veya ortam ayarlarını kendi başına doğrulayamaz. CSV özeti dosyanın kayıtla eşleşmesini denetler. Oyuna geçiş kararı için gerçek kayıtlar ve görüntü incelemesi ayrıca gerekir.
