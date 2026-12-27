# Üç gücün ayrı değerlendirilmesi

Güncel öncelik 3,00 ve 2,00 için çok yüksek, 1,00 için yüksek. Bu sayfadaki protokol daha önceki 3,00 önceliğini genişletir. Mevcut koşular ve ilk deney programları korunur. Yeni matris, her gücü aynı giriş ve aynı modelde **kendi V3 kaydıyla** karşılaştırır. Başka güçteki ya da adayın başka sürümündeki ölçüm bir kaybı kapatamaz.

## Yürütme ve eşik

* [Model ve shader kimliği](GRAPH.md), ayrı şeritli ve şeritsiz koşular, Wave32, Vulkan hata denetimi, tam ağ çağrıları, geçmiş, alfa, canlı görüntü ve ayrı süreçlerde bayt eşliği zorunludur. Her yöntem için açılma ve zamansal adım örnekleri birer kez sayılır. İlk sekiz kare yalnız kısa sınavdır.
* [Sahne programının yeni sürümü](SCENE-HOST.md) üç ana ve altı ara değeri destekler. [Girdi kayıtları](evidence/scene_host41.json) ve [eski program](evidence/scene_host40.json) ayrı. Sabit güçte çıkış ile aynı karede değişen gücün çıkışı karşılaştırılır. Her klibin ilk karesi dışında beklenmeyen fazladan çağrı veya sıfırlama reddedilir. Görüntü farkı ayrıca ölçülmelidir. Giriş veya anahtar testinin geçmesi, gerçek ağda geçişin temiz olduğunu göstermez.
* [Sahne ölçümü](SCENE-SCORE.md) aynı hareket ve girdi maskesini kullanır. Derinlik, örtücüsüz karşılık veya gerçek hedef olmayan sahnelerde referans doğruluğu iddiası kurulmaz. Kaynak kareleriyle FG kareleri birleştirilmez.
* [Özel sürücü sorgusu](evidence/optimized41.txt) CPU llvmpipe ve `VK_KHR_pipeline_binary=0` verdi. [Ürün seçimi](../../../third_party/mochizuki/windows/src/core/nr_runtime.cpp#L2501) iki OPTIMIZED modelde de RDNA4, ACO, uygun ağırlık ve ağ dizini istiyor. Başka ağ seçildiğini bildiren `network_note` reddedilir. OPTIMIZED için iki model × üç gücün tümü burada ölçülmemiştir.
* Fiziksel RX 9070 XT, XeMFG, FPS ve alt yüzdelikler, kare süresi, gecikme, mikro takılma ve uzun kullanım hâlâ bağımsız kabul koşullarıdır. Yazılım derleme ve yürütme süresi bu hücrelere aktarılmaz. Hiçbir yöntemin ürün onayı yoktur.

## Yeniden üretim

[Özel ortamı](README.md) ve [sahne dosyalarını](SCENE-HOST.md) hazırladıktan sonra [graph.py](graph.py) ile tek bir hücre seçilir. Aynı etiket ikinci defa yalnız `--verify` ile okunur. `power` ve `powerrep` ayrı süreçte iki 8 karelik V3 kaydıdır. 3,00 için [çift protokolü](GRAPH.md) yürürlüktedir. Örnekler yeni çalışma dizinleri içindir.

```bash
python3 -B graph.py "$lab" small v3 stripe power 8 --strength 1
python3 -B graph.py "$lab" silver v3 stripe power 8 --strength 2
python3 -B graph.py "$lab" silver v3 S0 first 30 --strength 2.5
python3 -B graph.py "$lab" small v3 S0 change 30 --strength switch
```

Ondalıklı değerler ve geçiş yalnız S0/S1 programında kabul edilir. Her güç ayrı çalışma kökünde aynı sabit ağırlıkları ve ortak shader dosyalarını kullanır. Başlamadan ve sonrasında gerçek dosya özeti doğrulanır. 320×320 ve 640×384 aynı deneme olarak birleştirilmez.

## Mühendislik karşılaştırması

| Yaklaşım | Ayırıcı ölçüm |
|---|---|
| Ortak tahmin, farklı görüntü hesabı | Aynı ağ çağrısı ve girdide son aşamanın yerel kaybı |
| Güce özgü kural | 1,00 tek değerlendirme, 2,00 iki gerçek katkı ve 3,00 güçlü yanıt için ayrı hata ve maliyet |
| Yüzey, hareket ve güvene bağlı sürekli tepki | Eşik çevresinde yerel sıçrama, frenleme ve ara değer eğrisi |
| İlk ve ikinci geçişten öğrenilen ilişki | Ayrı gerçek geçiş çıktıları, eğitimden bağımsız sahnede hata |
| Parlaklık, renk ve ayrıntıyı ayırma | Siyah, gölge ve doku korunumu, yerel kontrast, renk ve etki RMS |
| Yerel ağ yanıtıyla eksik geçiş kestirimi | Yeni açılan merkezde ilk kare, yönlü ve ters iz, önceki katkının yaşı |

Bu satırlar hipotezdir. Bir yöntem başka yöntemden iyi sonuç ödünç alamaz. Öğrenilmiş veya kestirilmiş geçişler gerçek ağ çağrısı olarak sayılamaz.

## NVIDIA eşleme sınırı

[Önceki dokuz panelin incelemesi](../odak/REFSCOPE30.md) tek Witcher 3 görüntüsündeki üç stili ve bir, iki, üç gerçek geçişi ayırır. JPEG paneller, bu hareketli 320×320 desenin veya 640×384 yapay dizilerin eşlenmiş hedefleri değildir. Kesirli örnek konumunun ayrıntı sıralamasını değiştirebildiği biliniyor. Model ailesi, değerlendirme adedi, çözünürlük ve aşama eşleşmeden yüzde üstünlük verilemez. Üç Sade gücü resmî NVIDIA ayarı olarak kullanılamaz.

## Ayrı güçler için derleme bağları

[Deney çiftleri](pairs41.json) tek tek sabitlenir. [1,00 Chime, Swell ve Lilt](one/README.md), [2,00 Aralık ve Rota](two/README.md) ile [3,00 Pergel ve Simetri](three/PLAN.md) sadece kendi sabit güçlerinde denenebilir. Ara değerler ve güç geçişleri bu özel adaylar için doğrulanmadı. Adayları tek görüntü yöntemi gibi birleştirmiyoruz. [Eşlenik okuyucu](matched.py) sekiz karelik her kaydı ve tekrarını dosyadan yeniden denetler. Kaynağı yeniden kurup değişen piksel sayısının yürütme günlüğüyle eşleşmesini de zorunlu tutar.

`wall` şeridin hiçbir karede uğramadığı merkezlerdir. Renk sıçraması, aynı model ve güçte V3'ün (R−G, B−G) adımı tam sıfırken adayın en az bir bileşende bir kodu aşmasıdır. Duvar ve açılan bölgedeki olaylar farklı paydalara aittir. Renk adımı iki kod olsa da iki kanalın zıt yönde birer kod değişimi buna yol açabilir. Bu sayılar görünen hatalı kare veya insan tarafından fark edilen olay sayısı değildir. Kaynak ile çıktı arasındaki RMS farkı yalnız etki büyüklüğünün bir göstergesidir. Daha küçük olması kaliteyi kanıtlamaz.
