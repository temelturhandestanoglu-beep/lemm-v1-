# Boiling ve #503 maliyet karşılaştırması

İlk referans `d0cff7863364c86dece00a3cd44921d6da5492aa`. Karar öncesi sınırlar gerçek FPS kaybı için %1, en yavaş %1 FPS kaybı ve P99 artışı için %2. Tek taraflı %95 üst sınır da eşiği geçmemeli. Aynı rota, kart, sürücü, model, güç profili, NR konumu, gerçek derinlik, kılavuzlar, gerçek ve üretilen kare ayrımı şart. Her çözünürlük ve FG durumunda A/A gürültüsü ve en az beş dönüşümlü eşlenmiş tekrar gerekir. İlk tahsis ve ısınma ayrı tutulur. Kararlı geçmişten sonra 3 s beklenir ve 90 s ölçülür.

| Koşul | #503 | Boiling |
| --- | --- | --- |
| A | kapalı | 0 |
| B | açık | 0 |
| C | kapalı | 0,20 |
| D | açık | 0,20 |
| E | laboratuvarda birleşik | 0,20 |

Eski A → yeni A genel maliyeti, eski B → yeni B iyileştirmeyi, aynı sürüm B−A kalan bağımsız maliyeti ve D−C Boiling eklendiğindeki farkı ayırır. E−D ayrı bir deneydir. Bu farklar gerçek kare süresi üzerinden hesaplanır. Öncelikli ayarlar RX 9070 XT, 2560×1440 ve 3840×2160, Silver Optimized ve Sade 2,00, önce FG kapalı sonra XeFG 2×. Sentetik bilgisayar grafiği testinden FPS çıkarılmaz.

## Kayıt ve kaynak ömrü

`tests/lab222/ghost_cost.py` aynı girişte sabit SHA ve adayın gerçek C++ kayıt yollarını derler. Aygıt, kaynak tahsisi, derleme ve kuyruk yerine sayıcı kullanır. Tek bir sıcak SR karesinde, kaynaklar okunabilir durumdayken ölçülen API çağrı sayıları aşağıdadır. CPU süresi ve GPU bant genişliği ölçülmemiştir.

| Koşul | GetDesc | SRV / UAV | Bariyer çağrısı (geçiş sayısı) | Heap sorgusu | Heap bağlama | Dispatch | Sinyal |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A eski ve yeni | 0 | 0 / 0 | 0 (0) | 0 | 0 | 0 | 0 |
| B eski | 14 | 5 / 2 | 4 (4) | 3 | 1 | 1 | 1 |
| B yeni | 4 | 4 / 0 | 2 (4) | 0 | 1 | 1 | 1 |
| C eski | 17 | 7 / 4 | 8 (8) | 3 | 1 | 2 | 1 |
| C 9f14eec2 | 3 | 7 / 4 | 8 (8) | 0 | 1 | 2 | 1 |
| C yeni | 3 | 3 / 0 | 3 (8) | 0 | 1 | 2 | 1 |
| D eski | 28 | 12 / 6 | 12 (12) | 6 | 2 | 3 | 1 |
| D 9f14eec2 | 4 | 11 / 4 | 10 (12) | 0 | 2 | 3 | 1 |
| D yeni | 4 | 7 / 0 | 5 (12) | 0 | 2 | 3 | 1 |

## Boiling tek başına

C−A tek başına Boiling maliyetini, D−B ise #503 ile birlikte ek maliyeti verir. Sekiz yuvanın ilk dolumundan sonra üç dış kaynak her defasında yenilenir. İç kaynaklar yalnız boyut veya geçmiş yönü değiştiğinde yeniden bağlanır. Sekiz geçiş aynı sırada 2 + 4 + 2 olarak gönderilir. Geçerli bir boyut değişimi eski bağları temizler. İptal edilen kayıt ve araya giren yalnız #503 karesi yüzünden yönü yuva numarasından çıkarmıyoruz.

Filter aşamasında tam geçmişli 8×8 grupta değişim okumaları 1.600’den 196’ya iner. Renk ve girdi için 640’ar okuma yerine 100’er okuma yapılır. Toplam 2.880 → 396, bu üç kaynaktaki mantıksal okumaların %86,25 azalmasıdır. Aynı bölgede E dönüşümü 640 → 100. 3.168 bayt grup belleği ve bir grup içi eşzamanlama kullanılır. Ayrı GPU geçişi, kare tamponu veya CPU beklemesi eklenmez. 7×7 örnek düzeni, 3×3 sınırları, FP32 hesapları, renk ve toplam sırası korunur. Geçmiş kapalıyken ortak yükleme atlanır. Geçmiş açıkken çok az geçerli vektör bulunan gruplarda ön yükleme fazladan iş yapabilir. Bu sayılar bellek bant genişliği veya FPS ölçümü değildir.

`boil_tiles222.py` iki sabit kaynak gövdesini, kısmi grupları, dolgu alanını ve 64 şeridin buluşmasını denetler. W3 kontrolü önceki kaynağın kendi DXBC kodunu kullanır. Adayın gömülü Prepare ve Filter baytları ayrı derlemeyle doğrulanır. Çıktı, alfa ve geçmişler birebir karşılaştırılır.

## #503

Önce eski B yeni sınır kontrolünden kaldı. Düzeltmeden sonra A–D, ASan ve UBSan ile geçti. İlk sekiz yuvanın her birinde ve yeni boyutta üç özel görünüm yeniden yazılır. Yalnızca filtrenin kendi iki kılavuzu ve çıktısı saklanır. Tek başına Boiling’in ilerlettiği yuva ile kılavuz yönünün ayrılması, kuyruk değişimi, geciken teslim, sekiz bekleyen komut, başarısız sinyal ve tahsis hatasında bağımsız Boiling sınanır. Derinlik durum değişimi gerekirse iki ek geçiş aynı iki bariyer çağrısına dahildir. Present kendi mevcut tamamlanma işaretini kullanır.

Kılavuzlar ve etkin alan eş boyuttayken merkez koordinatının indeksi pikselin kendisidir. DX12 sınırı olan 1–16384 arasındaki tüm tek eksen boyutları için 134.225.920 tamsayı örneğinde hem bölme hem tersle çarpma kontrol edildi. Bu durumda üç örnek noktasına kadar UV dönüştürmesi kalkar. Ölçekli yolda önceki hesap korunur. HLSL değişikliği tersine çevrilerek önceki kaynak özeti doğrulanır. Kılavuz yükleri, tam boy çıktı yazımı ve iki R32G32_UINT ile bir RGBA16F dokunun toplamı aynı kaldı. Eş boyutta 24 bayt/piksel, 1440p’de 84,38 MiB ve 4K’da 189,84 MiB nominal tahsistir. Hareket ayrışırsa bitiş ve orta nokta, gerekirse önceki tanık okunur. Sadece yaş pozitifken özgün renk okunur.

`LemmyGhost503` sayaçları SR ve Present için ayrıdır. Devre dışı bırakınca sıfırlanır. Aynı çalışmadaki sayaçların farkını alın. Her gözlem ya geçmiş kullanır ya da kesim, engel, doğrulanmayan model, kaydedilmeyen komut, süreksizlik, güç değişimi veya yeniden kurulum sınıfına girer. Komut kaydı GPU tamamlanmasını veya değişen piksel sayısını göstermez.
