# 2.1.17 • Ekrana gelen karelerle kaynak aralıklarını karşılaştırma

[display217.py](../../tools/display217.py), PresentMon'un ekran kaydı ile aynı oturumun `LemmyHitch217` olaylarını karşılaştırır. Araç yalnızca belirtilen dosyaları okur. Oyuna kod yüklemez, giriş gecikmesi, VSync, kuyruk ve kare çarpanı ayarlarını değiştirmez. Harici yakalama aracı kendi ölçüm yükünü oluşturabilir.

## Kayıt

Desteklenen biçim [PresentMon 2.3.1 konsol uygulamasının v2 CSV çıktısıdır](https://github.com/GameTechDev/PresentMon/blob/v2.3.1/README-ConsoleApplication.md). Süreç ve uygulama isimleri kayıtta bulunabileceğinden ham CSV'yi yerelde tutmak uygundur. Modun kaynak olayları isteniyorsa oyunu başlatmadan önce oyuna aktarılacak ortamda `LEMMY_217_TRACE=1` ayarlanır. Mevcut oturumda bu ayar yoksa ekran kaydı yine incelenebilir.

Windows PowerShell örneğinde 1234 yerine ekrana sunan sürecin PID'si girilir. DX9 köprüsünde bu genellikle 64 bit host sürecidir. Eski bir CSV'nin üzerine yazmamak için yeni bir dosya adı seçilir.

```powershell
$gameProcess = 1234
$frequency = [System.Diagnostics.Stopwatch]::Frequency
& .\PresentMon-2.3.1-x64.exe --process_id $gameProcess --v2_metrics --qpc_time --track_frame_type --timed 120 --terminate_after_timed --output_file .\ekran-217.csv
python -I -B .\tools\display217.py .\ekran-217.csv --pid $gameProcess --hz $frequency --opti .\OptiScaler.log
```

`--opti` kullanılmazsa yalnız ekran süreleri raporlanır. `--from-end 1` son günlük oturumunu seçer, 2 bir önceki oturumu seçer. CSV ve günlük aynı bilgisayarda aynı çalıştırmadan alınmalıdır. `--hz` yakalama makinesinin QPC sayaç frekansıdır. Geçerli bir kaynak olayından frekans okunabiliyorsa bu seçenek atlanabilir. Birden çok PID ya da uyumsuz frekans içeren kaynak oturumları reddedilir. Varsayılan 50 ms eşiğini değiştirmek için örneğin `--threshold-ms 33.33` kullanılabilir.

## Rapor nasıl okunur?

- Araç her süreç ve görüntü zincirini ayrı tutar. CSV içeriyorsa ekran kaynağı ve katman da gruplamaya katılır. Rapordaki `chain` geçici bir sıra numarasıdır. Ham adresler ve uygulama adı yazılmaz.
- `displayed_ms` her karenin ekranda kaldığı `DisplayedTime` sütununun p50, p95, p99 ve en yüksek değeridir. Yüzdelik değerler sıralı örneklerden yukarı yuvarlanarak seçilir. `long_frames` eşiği kesin olarak geçen karelerin sayısıdır. Kesintisiz komşu uzun kareler tek `long_clusters` grubuna girer. Arada ölçüm yoksa boşluk yapay bir uzun kareye dönüştürülmez.
- `reported_type` yalnız bildirilen kare türünü kullanır. Örneğin Intel XeSS-FG olarak etiketlenenler `generated` içinde yer alır. Uygulama veya sürücü tarafından tür bilgisi sağlanmadığında bütün üretilmiş kareler ayırt edilemeyebilir. Çarpandan türetilmiş tahmin yoktur. Görüntülenmediği için iki ekran alanı da NA olan satırlar `not_displayed` içinde sayılır. Eksik veya geçersiz ölçümler `invalid` sayacına gider.
- Ekrana geliş QPC anı, `CPUStartQPC` üzerine `DisplayLatency` eklenerek bulunur. Karelerin ekranda kaldığı sürelerle [kaynak zaman aralıkları](olcum.md) aynı PID ve saat üzerinden karşılaştırılır. Kalibrasyon belirsizliği 100 mikrosaniyeyi aşan olaylar elenir. Yuvarlama sınırındaki temaslar eşleşme sayılmaz. Örtüşen ve birbiriyle çelişen ekran kayıtları aynı grupta reddedilir.
- `time_overlap_count` bir veya daha fazla kaynak olayı ile zaman bakımından kesişen uzun ekran aralıklarını sayar. Aynı ekranda hem NR hem XeFG olayı varsa bir kez sayılır. `time_overlap_by_series` ayrı serileri verir. `largest_long_frames` en uzun on olayın başlangıç QPC değerini ve hangi serilerle kesiştiğini gösterir. Kaynak izi yoksa karşılaştırmalar `null` kalır.
- `source_trace.dropped_total`, `lost_events` veya `invalid` pozitifse kaynak izinde boşluk olabilir. Kaynak izleyicisi yalnızca 50 ms üstü olayları kaydeder. Ekran eşiğinin düşürülmesi geçmişe dönük yeni kaynak olayı üretmez.

Örneğin bir ekran karesi 55 ms kaldığında, o süredeki bir XeFG giriş aralığıyla çakışması tek başına takılmanın nedenini göstermez. PresentMon ve oyun izinde birebir doğrulanmış ortak kare kimliği bulunmadığından `display_to_game_frame` ve `cause` bilinmiyor kalır. Araç sunum olaylarını ölçer. Ekran panelinin fiziksel tepkisi veya giriş gecikmesi ölçülmez.

## Doğrulama

`python3 -I -B tests/lemmylevni2/display217.py` sentetik CSV ve kaynak günlükleriyle 100.000 satırı, 2⁵³ üstünde sayaçları, görünmeyen ve üretilen kareleri, yanlış PID'yi, çoklu oturumları, ekran katmanlarını, belirsiz saatleri ve eşik değerlerini kontrol eder. Gerçek bir ekran ölçümü için aynı oturumda kaydedilmiş PresentMon CSV'si gerekir.
