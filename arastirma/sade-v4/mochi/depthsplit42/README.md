# Spar 3,00 tam derinlik yolunu ayırma

**Amaç** aynı tam derinlik yolunda üç kararın çıktı üzerindeki etkisini ölçmek. Yöntem, iki SPIR-V dosyası, önceki kare durumu için kullanılan kurallar, R32F rehber, renk ve hareket girdisi sabit. Her koşul yeni Stage ile başlıyor. Tüm kolların 0. kareleri aynı olmalı. Sonraki karelerde değişen ağ girdisi ve geçmiş, müdahalenin toplam etkisine dahil.

İlk gerçek Small koşusu başlangıç denetiminde durdu. [Özgün kayıt](failed/run.json) Wave32 için tek alt grup ve ffffffff gösteriyor. Uygulama ilk derinlik yazımından sonra başarısız oldu. Genel doğrulayıcının sıfır dışı dönüş kodunu da Wave32 hata metniyle bildirmesi kök nedeni gizledi. [Derleme](failed/build.json), [çağrı](failed/launch.json) ve [çıkış kodu](failed/status) korunuyor. Bu koşudan görüntü puanı çıkarılamaz.

[Çekirdek satır 2622](../../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp#L2622) sıfırlamada eşleştirmeyi kapatır. [Satır 2668](../../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp#L2668) 131072 bitini bu karede yalnız kip 5'te kullanır. Eski gözlemci tüm adımlarda bu biti arıyordu. Yeni denetim ilk karede yalnız kip 5'te varlığını, diğer dört adımda yokluğunu, eşli yedi karede tüm adımlarda varlığını zorunlu tutar. Her gönderimin değişim öncesi kaydı ayrıca denetlenir. Bu, test başlatıcısının düzeltilmesidir. Çekirdekte, shader'da ve görüntü eşiklerinde değişiklik yok. Özel çıktı dizini depthsplit42b oldu.

## Deney

Üç hane soldan sağa M, C, D. **1** orijinal gönderim, **0** ilgili kullanım kapalı. Karşılaştırma hep tam derinlikteki Spar ile yapılır. `111` kolu baytları değiştirmeden özgün işaretçiyi gönderir.

| Hane | Adım ve bit değeri | Açıkken ölçülen yol |
|---|---|---|
| M | 0 · 256 | [3×3 en yakın yüzey](../../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L1404) hareket vektörünü belirler. Bu, Stage içinde geçmişi örneklediğimiz yeri etkiler. Ağın doğrudan hareket girdisi değişmez. |
| C | 0 · 512 | [Önceki karede 2×2 en yakın yüzey](../../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L1892) ile şimdiki yüzeyi kıyaslar. Güven ve [ham derinlikle yaş sıfırlama](../../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L1926) aynı bitin tüketicileridir. |
| D | 4 · 67108864 | [Güveni eksik piksel](../../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L1665) için hazır piramitten derinlik ağırlıklı dolgu seçer. Kapatılınca dolgu sürer, derinlik uyumu ağırlığa girmez. |

[Orijinal çekirdek](../../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp#L2531) varsayılan tam yolun kipini 1 seçiyor. `NR_IL_DEPTH=2` yalnız kıyaslama, 3 yalnız genişletme, 0 ise bağlı görüntüyü de kapatır. [Dolgu ayarını kapatmak](../../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp#L2752) piramidi hazırlayan programı da değiştirir. Bu nedenle deney çevre değişkeni kullanmıyor. Aynı piramit üretiliyor, yalnız ilgili adımın tükettiği bit kaldırılıyor. 4. adımda ayrıca bulunan 256 ve 512 bitlerine dokunulmuyor.

[Özel ana program](build_split.py) doğrulanmış [depth42](../depth42/README.md) kaynağından türetilir. Üç eski nesne yeniden kullanılmaktadır. Yalnız deney yürütücüsü bağlanırken `--wrap=vkCmdPushConstants` ile [denetleyici](route.hpp) eklenir. Sürüm, kaynak ve ürün özetleri [build.json](build.json) kaydındadır. Sistem kitaplığı değişmez. Ağ çağrıları sırasında denetleyici veriyi doğrudan iletir. Diğer gönderimlerde yalnız 96 baytlık [Interleaved parametrelerini](../../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp#L2572) tanır. Ana bilgisayar ve Python ayrı ayrı şu kontrolleri uygular.

- Sadece Spar 3,00, 320 × 320, normal derinlik, `full` ve iki yuva kabul edilir. Her blokta derinlik yolu 1, ardından yedi kere 2 olmalıdır. Eşsiz ilk karede bitler olduğu gibi kalır.
- Adım sırası sıfırlamada 5/0/1/0/1, diğer karelerde 5/0/4/2/1 olmalıdır. Her adımın öncesi ve sonrası ham bayrağı kaydedilir. Her blokta 40 kayıt beklenir. Girdide derinlik, hareket, eşli karşılaştırma, dolgu ve piramit üretimi beklenen adımlarda etkin olmalı. Bit 31 ile [yeni açılmış yüzey](../../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L1450) ve yerel destek hesapları korunur. Dolayısıyla **000 hâlâ derinlik kullanır**. Bu kolu `gain` ya da rehbersiz yolla eş sayamayız.
- [depth42 günlük ve piksel denetimleri](../depth42/depth.py) iki çalıştırmada da geçmeli. Model, özel sürücü, doğrulama katmanı, ağ çağrıları, yuvalar, geçmiş, kılavuzun birebir geri okunması, dosya kimlikleri ve bağımsız süreçlerdeki RGBA8 ve R32F baytları kontrol edilir. 111 için önceden alınmış bir Spar full kaydıyla karşılaştırma bu araca dahil değildir. Önceki Small survey kayıtlarında yöntem V3 olduğundan bunlar yalnız günlük şemasını doğrular.
- Gönderilen bit, bir pikselin o daldan sayısal olarak etkilendiğini kanıtlamaz. İki koşulun nihai RGB farkı sıfırsa yuvarlama, erken dönüş, başka bir güven testi veya aynı verici de etkili olabilir.

## CPU denetimi

Dokuz test geçti. [Sahte alıcı](dry.cpp) Vulkan kitaplığına bağlanmadan aynı parametre denetleyicisini sekiz maske, sekiz kare ve beş adımda sınadı. Hatalı sıra, kip, derinlik, eksik kayıt ve farklı tekrarlı veri reddedildi. [Girdi denetimi](test_split.py) ilk kullanımdan sonra her karede şunları doğruladı.

- Şeridin çevresindeki 26 × 281 − 24 × 279 = **610** duvar örneği hareket genişletmesiyle −8 piksel vektör alır.
- Önceki 2×2 alanda daha yakın yüzey bulan duvar pikseli sayısı genişletmesiz **2.536**, genişletmeyle **2.544**. Sağ ve aşağı uzanan 2×2 pencere yüzünden dokuz sütun × 280 satıra üst kenarda sırasıyla 16 ve 24 örnek eklenir. Şeritsiz eşte bu iki sayı ve değişen vektör sayısı sıfır.
- Bunlar doğrudan girdi geometrisine aittir. Güven birleşiminden sonraki etkiyi ve görünür izleri ölçmez.

## Kullanım

`mochi` dizininde yalnız CPU sınamaları ve plan gösterimi aşağıdaki biçimde çalışır.

```bash
source /workspace/scratch/env.sh
lab=/workspace/scratch/mochi40
export LD_LIBRARY_PATH="$lab/deps/root/usr/lib/x86_64-linux-gnu:/workspace/scratch/lavastudy/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export TMPDIR="$lab/depthsplit42"
taskset -c 0 nice -n 16 python3 -B -m unittest discover -s depthsplit42 -p test_split.py -v
python3 -B depthsplit42/split.py small drop --plan
```

Özel ikili hazır. Yalnız yeni boş derleme dizini için `python3 -B depthsplit42/build_split.py` kullanılabilir. Derlemede tepe bellek 194.800 KiB oldu. Önceki ana programın `fclose` şablon özniteliği uyarısı korundu.

**Gerçek ağ çalıştırılmak istendiğinde** ilk komut iki bağımsız süreçle yeni kayıt açar. İkincisi var olan sonuçları denetler. Her yeni kayda ısınmış özel önbelleğin kopyası alınır. Eksik kayıt üzerine yazılmaz.

```bash
python3 -B depthsplit42/split.py small drop --execute
python3 -B depthsplit42/split.py small drop
```

`small` veya `silver` seçilir. `full` yalnız 111 geçirgenlik kontrolüdür. `drop` 111/011/101/110 ile her kararı diğer ikisi açıkken tek başına çıkarır. `cube` sekiz birleşimin tamamını ve öteki iki bitin her sabit değerinde açık eksi kapalı farkını verir. Her koşul için sekiz karelik şerit ve şeritsiz karşılığı iki kez alınır. Ham kayıtlar `$lab/depthsplit42/<model>-<plan>{a,b}/`, sonuç `$lab/depthsplit42/<model>-<plan>.json` altında tutulur.

[Özgün şerit hesabı](../STRIPE.md) yaş 0 ilk açılışı ayrı raporlar. Toplam 58.104 piksel-kare ve 43.040 adımda şerit eksi aynı yöntemin şeritsiz karşılığı incelenir. `first_trail` ilk açılıştaki pozitif yönlü izdüşüm ortalamasıdır. `changed_pixels_vs_111` sekiz karede tüm adresleri sayar. Yeni sıçrama ve halo için referans da 111'dir. Açık eksi kapalı farkının işareti metrik yönünde yorumlanmalı. Aynı şeridin tekrarları bağımsız sahneler sayılamaz.
