# LNR G2 · Neverball 1.6.0 · Linux x86-64

**Denemek için** bu dizinde `python3 g2.py play --offline` çalıştırın. Yerel test kopyası ve paket hazırken yeniden derlemez. 800×600 pencerede Enter ile bölüme girin. Oklarla zemini eğin, A ve D ile kamerayı çevirin. **F3** ile G2-F'yi açıp kapatın. Başlangıçta kapalıdır. Pencere başlığında `G2-F 0c6de46b`, `loaded`, ON/OFF, son işlenen kare ve tuş görünür. Pencereyi kapatın. **Geri almak için** `python3 g2.py rollback` kullanın. İstemci açıkken kaldırmayı reddeder. Özgün oyun, mevcut ürün ve A1 ayrı tutulur.

**Ekransız deneme** için `python3 g2.py play --virtual --offline` bir sanal X11 ekranında gerçek oyun, kamera ve yön girdilerini, sunumdan sonraki görüntüyü ve üç durum değişimini sınar. Bu ortamda çalışan tek komut budur. Etkileşimli başlatıcı da aynı sanal ekran türünde gerçek tuş olaylarıyla sınandı. Fiziksel kart ve monitörde denenmedi. [Sonuç ve kısıtlar](SONUC.md).

|Gereksinim|Bu çalışmadaki durum|
|---|---|
|Oyun|[Neverball](docs/oyun-kaynak.md) revizyonu `284c53808bd5fc29bc31f4adc6a55583f58d693f`, çevrimdışı ve sessiz, ayrı kopya|
|Yerel oynanış|Debian 13 amd64, Python 3.12, NumPy, SDL2, X11, OpenGL 3.3 veya üstü uyumluluk profili ve GL_ARB_compatibility. Denenen çizici Mesa 25.0.7 llvmpipe, OpenGL 4.5, LLVM 19.1.7|
|İlk hazırlık|GCC/G++ 14.2, make, curl, dpkg-deb, sistem X11 ve Mesa kitaplıkları, JPEG 62, PNG 16, libvorbisfile, [yerel SDL2 ve SDK bağımlılıkları](docs/oyun-kaynak.md)|
|Sanal sınama|xauth, xkbcomp ve X11 klavye verileri, yerel Xvfb ve xdotool. Karşılaştırma için Pillow. Yerel X soketi ve GLX erişimi gerekir|
|Eğitim ve otomatik doğrulama|[Sabitlenmiş Python ortamı](requirements.txt), PyTorch 2.8 CPU, NumPy 2.3.5, CMake 3.31.6. [Vulkan](docs/vulkan.md) için ayrıca geliştirme başlıkları, yükleyici, glslang ve compute destekli sürücü|
|Kaynak|4 vCPU, 16 GiB bellek sınırı, 32 GiB geçici disk. Yüksek çözünürlüklü 16 bölüm koşusunun ham dosyaları tek başına yaklaşık 8 GB. Bunlar normal oyun için gerekmez|

## Başka bir temiz dizin

Komutlar `arastirma/lnr/g2/` içinden çalışır. Tek başına G2 arşivi oyun için yeterlidir. A1 gereken tam araştırma ve eski yöntem karşılaştırması için arşivi doğrulanmış araştırma dalındaki aynı konuma yerleştirin. A1 kayıtları arşivde kopyalanmaz. Deneysel ikili ve üçüncü taraf oyun verileri pakete veya Git'e eklenmez. Bu ortamda hazır istemci `.work/portable/neverball-g2`, yerel SDK ve oyun verileri `.work/game/` altındadır. İkili tek başına taşınamaz.

1. Python ve sistem kitaplıkları hazırken, bu makinenin dışındaki ilk çevrimiçi hazırlamada `python3 g2.py game-build` kullanın. Önce sabit kaynak ve paket kimliklerini sınar, ardından yalnız kendi alanına derler. Kaynak ağdan sağlanamıyorsa kendi doğrulanmış kopyanızdan `.work/game/upstream/`, `.work/game/cache/` ve `.work/game/tree.json` aktarılabilir. Yalnız bu üç girdiyle `python3 g2.py game-build --offline` temiz kurulumda sınandı. Var olan kurulu oyunun dosyalarını aramaz.
2. X11 masaüstünde `python3 g2.py play --offline` çalıştırın. İkinci bölüm ve farklı tuş için `python3 g2.py play --offline --level fence --key F2` kullanılabilir. İzinli tuşlar F1/F2/F3. Başlığı görebilmek için pencereli kullanın. Deney süresince ürüne ait hiçbir ek çizim katmanı açılmaz.
3. Test istemcisini kapatıp `python3 g2.py rollback` çalıştırın. Sahiplik, dosya adları, SHA-256, bağlantı sayısı ve kurulum dizini kimliği doğrulanır. Yalnız üç dosya ve sahiplik kaydı kaldırılır. Veri, bağımlılık önbelleği ve ölçümler korunur. `python3 g2.py stock-test` özgün yerel istemciyi yeniden açıp iki farklı oyun karesi ve G2 işaretinin yokluğunu denetler. Yeniden kurulum için `game-build --offline` yeterlidir.

## Tek araç

|İşlem|Komut|
|---|---|
|Ortam ve doğru ağırlık| `python3 g2.py doctor` |
|Teslim, kapsam ve kilit| `python3 g2.py verify` |
|A1'i yeni bir özel kopyada yeniden sına| `python3 g2.py a1 --vk` |
|Bağımsız motoru derle| `python3 g2.py build --vk` |
|CPU, Vulkan ve birim testleri| `python3 g2.py test --vk` |
|Ara değerlerden son çıktıya sayısal doğruluk| `python3 g2.py parity --model fast --vk` |
|Vulkan maliyet tanısı| `python3 g2.py profile --model fast --vk` |
|G2-S verisi oluştur| `python3 g2.py generate --split train` ve `python3 g2.py generate --split dev` |
|G2-S ve denetimleri eğit| `python3 g2.py train --out .work/study` |
|Aynı veride kesilen eğitimi sürdür| `python3 g2.py resume --out .work/study` |
|En iyi ağırlığı aktar| `python3 g2.py export --input .work/study/s32-391/last.pt --out .work/exported.g2` |
|Fiziksel T kıyası| `python3 g2.py evaluate --split dev` |
|Dondurulmuş sınavı tekrar çalıştır| `python3 g2.py evaluate --split exam` |
|Oyun tuşu, sunum, yerel yan yana APNG| `python3 g2.py toggle --offline` |
|Eksik, bozuk, uyumsuz ve sıfır denetimleri| `python3 g2.py controls --offline` |
|Yazılım çizicisi, iki çözünürlük, üç çift| `python3 g2.py performance --offline` |
|[Sınırlı bellekle](docs/bellek.md) 180 saniyelik tanı| `python3 g2.py memory-test --offline` |
|30 dakika, yeniden boyutlandırma ve yeniden açma| `python3 g2.py stability --offline` |
|[Fiziksel Linux grafik yolu](docs/yerel-kart.md), koşullar sağlanırsa| `python3 g2.py native-perf --offline` |
|R/R2 ön denetimi| `python3 g2.py reference` veya gerçek kayıtla `python3 g2.py reference --input .work/silver` |
|[Tabloları](evidence/tablolar.md) yeniden üret| `python3 g2.py report` |
|[Durumu doğrula ve sürdür](DEVAM.md)| `python3 g2.py continue` |

Yerel hazır oyun Python 3.12 ve NumPy ile çalıştı. Eğitim, `verify` ve `continue` için [araştırma ortamını](requirements.txt) etkinleştirin. Bu çalışma bilgisayarında araştırma yorumlayıcısı `../.work/fresh/bin/python3`. Araç tek başına bir dağıtımda da çalışır, ancak A1 ile ilgili işlemler için doğrulanmış araştırma deposu gerekir. `continue` çalıştığı ortamda uygun X11 ve fiziksel aygıt varsa ayrı bir performans koşusu başlatabilir.

Vulkan desteği yoksa derleme, test ve A1 denetiminden `--vk` kaldırılabilir. Yalnız CPU sonucu elde edilir. İlk çalıştırma öncesinde istenirse Python ortamını `python3 -m venv .work/venv`, `. .work/venv/bin/activate` ve `python -m pip install -r requirements.txt` komutlarıyla yalıtın. Oyunun etkin karelerinde Python veya PyTorch çıkarımı yoktur. `g2cpu` ve `g2vk` bağımsız yürütücülerinin ham veri biçimi [model ve çalışma yolu belgesinde](docs/vulkan.md).

## G2-F'yi baştan eğitmek

Hazır 184 baytlık [fast.g2](models/fast.g2) ve [kimliği](models/fast.json) kalıcıdır. Oyuna girmek için yeniden eğitim gerekmez. Aşağıdaki komutlar yeni bir eğitim çalışması oluşturur. Canlı girdilerin zamanlaması değiştiğinde görüntü ve ağırlık özeti de değişebilir. Aynı veri manifesti olmadan eski eğitime devam edilmez. Yeni eğitim kullanıcıya verilen modelin üzerine yazılmaz.

```sh
python3 g2.py capture --offline --split train --out .work/oyun/train
python3 g2.py capture --offline --split dev --out .work/oyun/dev
python3 g2.py game-train --data .work/oyun --out .work/fastStudy
python3 g2.py export --input .work/fastStudy/fast-391/last.pt --out .work/f.g2
```

Yarım kalırsa `python3 g2.py resume --game --data .work/oyun --out .work/fastStudy`. Yeni çalışmanın ölçümünü kayıtlı sınavla karıştırmayın. `game-score` dağıtımdaki donmuş modelleri ve canlı yakalamayı karşılaştırır. Kilitli oyunun tekrarında `python3 g2.py capture --offline --split exam --out .work/oyun/exam` ve `python3 g2.py game-score --split exam --data .work/oyun/exam` kullanılır. Aynı sınavın tekrarı bağımsız yeni sınav olmaz.

### Gizlilik ve geri dönüş

Oyun pikselleri, kırpmalar, yerel karşılaştırmalar, derlenen oyun, SDK, optimizer ve günlükler yalnız izlenmeyen `.work/` dizininde kalır. Bu dizini arşivlemeyin. Tanı çıktısındaki `proof` yolu altında `play/local-compare/` dizini, `toggle` komutunun X, Y ve XY görüntülerini ve kare kimliklerini taşır. Yalnız kendi sanal ekranından okuma yapılır. Normal etkileşimli başlatıcı tanı görüntüsü kaydetmez.

Bu çalışma tek oyunda Linux araştırma bağlantısıdır. Windows, diğer oyunlar, HDR, fiziksel ekran gecikmesi, Silver görünümü ve RX 9070 XT için uyumluluk veya kalite onayı vermez. Ürün kurucusu ve yayın yoktur.
