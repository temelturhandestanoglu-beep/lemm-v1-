# Çevrimdışı donanım ölçümü

Aşağıdaki komutlar araştırma klasöründen çalıştırılır. Model yolu seçilen LNR ağırlık dosyasıdır.

```bash
python lnr.py benchmark --mode 2 --model model/A4.lnm
python lnr.py benchmark --vk --precision fp32 --mode 2 --model model/A4.lnm
python lnr.py benchmark --vk --precision fp32 --mode 2 --model model/A4.lnm --full --input .work/sequence.lnr
```

İlk iki komut **ön incelemedir**. 65×47, 1920×1080, 2560×1440 ve 3840×2160 boyutlarında bağımsız oturumlar açar. Her birinde tek sentetik renk deseni üç kez okunur. İlk kare hazırlıkta, sonraki ikisi özette görünür. Her tekrar aynı başlangıç durumundadır. Bu koşuyla geçmişin kararlı maliyeti, sızıntı, takılma sıklığı, uzun süreli VRAM kullanımı veya oyun FPS'si hakkında karar verilmez. Bellek ve zaman gereksinimi çözünürlükle artar. Dört girdi dosyası toplam yaklaşık 393 MB yer kaplar.

Üçüncü komut izinli bir kaydın ardışık 1120 gerçek karesini gerektirir. FG kapalı olmalı ve aynı işleme noktasından alınmalıdır. Yalnızca yerel LNR akışı kullanılır. Başlık ve veri özeti bir kaydın gerçekliğini veya kullanım iznini kanıtlamaz. Görüntü başına 48 bayt başlık ve piksel başına yedi FP32 değer nedeniyle 1440p dizisi yaklaşık 116 GB yer kaplar. Kayıt yerelde tutulmalıdır. `_inspect` başlık, boyut, bayrak, pozlama, artan zaman, ardışık kimlik, kanal aralığı, sonluluk ve uzunluğu denetler. Dizi SHA-256 özeti, etkin bayraklar ve boyut geçişleri raporlanır. `--full` olmadan `--input` verilirse tek geçişte tüm kareler ilk kare dahil raporlanır.

Her eşin iki tarafında aynı ağırlık ve aynı gerçek kareler kullanılır. A, mod 0 tek kare yoludur. B, istenen geçmişli moddur. Çalıştırma sırası AB, BA, AB olur. Her geçişin 120 hazırlık ve 1000 ölçüm karesi ayrılır. Eşli fark B eksi A olarak saklanır. Bu test Silver ile A/B kabulü sağlamaz. `--precision fp16` yalnız Vulkan tarafında ve sayısal uyum kontrolünden sonra ayrı koşulmalıdır.

## Çıktıyı okuma

- Koşu dizinindeki `case-*.json` dosyaları ham oyuncu kayıtlarıdır. `benchmark.json` giriş, çıkış, gerçek piksel sayısı, tam ağ ve her yönde yukarı yuvarlanan dörtte bir bağlam boyutu ile birlikte aşamaları özetler. Yüzdelikler doğrusal enterpolasyonla hesaplanır. Takılma eşiği kesin olarak 16,667 ms üstüdür. `consecutive` en az iki karelik seri sayısı, `longest_streak` en uzun serinin kare sayısıdır.
- CPU için `total_ms` çekirdek süresidir. Vulkan için yüklemeden son bileşime GPU zaman damgası farkıdır. `model_ms` bunun içindedir. CPU hazırlama, gönderim, bekleme ve disk sütunları ayrıca incelenir. Paralel süreler toplanmaz. Ölçüm modunda çıktı dosyası ve GPU görüntü geri okuması yoktur. `offline_hz` süreç açılışı, ısınma ve disk dahil duvar saatine göre oynatma hızıdır. Ekrana gecikme ölçülmez.
- `peak_alloc_bytes` motorun izlediği ayırmaları gösterir. Vulkan heap alanları aygıt yerel bellek bütçesi tahminidir. Negatif veya null değer ölçüm yok anlamındadır. CPU ve yazılımsal Vulkan sonucu fiziksel VRAM olarak yorumlanmaz. `type`, `device` ve `driver` birlikte denetlenmelidir. Linux AMD sensörleri erişilebilirse geçiş başı ve sonunda mili°C ve µW kaydedilir. Diğer yükler, sıcaklık denge süresi ve oyun koşulları otomatik doğrulanmaz.
- Dinamik boyut geçişleri için gerçek boyutları değişen bir akış verilir. Uzun süreli dayanıklılık için ayrı bir sürekli akış gerekir. İki kısa ölçümden kaynak sızıntısı kararı verilmez.
