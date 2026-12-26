# Fiziksel ölçüm denetimi

Bu araç çevrimdışı olarak önceden ölçülmüş verileri inceler. Ölçüm toplayıcısı değildir. Depoda V4 için gerçek RX 9070 XT verisi yok. [Birim sınavları](test_paired.py) tamamen sayısal kontrollerdir.

`python -B paired.py run.csv` komutuna her güç, sahne ve ayar için ayrı dosya verilir.

```csv
round,leg,gpu,driver,build,scene,model,power,resolution,fg,cap,controls,frame,render_ms,present_ms,input_to_light_ms
```

- Aynı temel derlemede yalnız araştırma değişkeni açılır. V3 → V4 → V3 bir turdur. Aynı giriş dizisi, kamera yolu, sürücü, saat ayarları, ısınma süresi, model, renk profili, çözünürlük, hareket kılavuzları, gecikme ve FG ayarları korunmalı. `build` ortak tabanı ve karşılaştırılan iki yapıyı tanımlayan sabit deney kimliği. `controls` diğer kontrollerin ortak kimliği. Uygulamanın gerçekten o ayarı kullandığını bu araç doğrulayamaz.
- Bu araştırma için en az üç tur, her bölümde kaynak ve sunum için en az 1.000’er aralık, giriş gecikmesi için en az 100 ölçüm tarama alt sınırı olarak seçildi. Tur numaraları 1'den, her bölümün örnek numarası 0'dan başlar. `leg` sırasıyla v3a, v4, v3b. Güç 1.00, 2.00 veya 3.00. Isınma ve kararlı akış ayrı dosyalarda incelenir. Eksik değer yerine sıfır girilemez.
- Her sütun ilgili bölümün aynı zaman aralığında kaydedilmiş kendi örneklerini taşır. Sütunlar arasında olay eşleşmesi varsayılmaz. `render_ms` gerçek kaynak karelerin, `present_ms` görüntüye giden karelerin aralığıdır. 30 → 60 deneyi ikisini ayrı tutar. `input_to_light_ms` fiziksel girdiden ekrandaki ışık değişimine kadar ölçülen süredir. Kare zamanından, CPU beklemesinden veya FPS sayacından türetilemez. Sütunların boyu farklı olabilir. Örneğin 1.000 kaynak, 2.000 sunum ve 100 gecikme ölçümünde 2.000 satır kullanılır. Her sütun sırasıyla doldurulur ve kendi son ölçümünün altındaki hücreler boş bırakılır. Ortada boşluk kabul edilmez.
- FPS aritmetik ortalama kare aralığının tersi, %1 düşük FPS en uzun %1 aralığın ortalamasının tersidir. p95 ve p99 sıralı örneklerden alınır. Tek bir ölçüt bir turda iki V3 ölçümünden de kötüyse gerileme işaretlenir. Arada kalan değer belirsizdir. Bu tarama aynı zaman aralığının kaydedildiğini ya da istatistiksel eşdeğerliği doğrulamaz. Gerileme görülmemesi gerçek maliyetin kesinlikle sıfır olduğunu kanıtlamaz.
