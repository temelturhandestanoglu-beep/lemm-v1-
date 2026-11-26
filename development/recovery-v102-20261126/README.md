# Lemmylevni 1.02 özel kaynak kurtarma kontrolü

Bu kontrol, 26 Kasım 2026 tarihinde teslim edilmiş gerçek 1.0 ürününü
(`caadef6a691b1e7758b3612127760f76db24d363`) rapor odaklı 1.02 kaynağına
(`11e61de0e013d894f4ff7e43965a00a2bd48b2df`) ilerletir. Eski tarihsel
1.0 kaynağı kullanılmaz; önceki özellik ve kullanıcı ayarı çizgisi korunur.

Yeni kontrol dizini `development/recovery-v102-20261126`, planlanan özel dal
`checkpoint/lemmylevni-1.02-20261126-11e61de` altındadır. Ürün commit'i,
kontrol dosyalarını saklayan GitHub commit'inden farklıdır. Bu kayıt tek
başına bir derleme, oyun, fiziksel GPU veya FPS başarı beyanı değildir.

## Önkoşul: değiştirilmemiş 1.0 kaynağı ve tam geçmiş

Önceki kontrol commit'i **`2b11a144e4fb93d1cc354600b9c4c936eb713c0e`**,
korunmuş dalı **`checkpoint/lemmylevni-1.0-20261126-caadef6`** olarak sabittir.
Bu commit'in kendi kurtarma adımlarını kullanarak 1.0 ürününü ve tam Git
geçmişini geri kurun. Önceki kontrol gerektiğinde daha eski 2.3.8.2 kontrolü
`29ee8821483b6e8553e17c11ecb14e7f021746cd` ve onun tam kaynak zincirine başvurur.
Bu 1.02 deltası tek başına bütün önceki geçmişi içermez.

`source.json`, önceki ve hedef ürünün commit, Git ağacı, bütün izlenen
dosyaların kanonik SHA-256 envanteri, byte toplamı ve ulaşılabilir commit
sayısını sabitler. Önceki 1.0 kaynak 9.420 dosya/267 commit; hedef 1.02
kaynak 9.454 dosya/270 commit içerir. İkisinin de geçmişi tam olmalıdır.

## Deltayı uygulama

Bu dizindeki dosyaları ve `parts/` altındaki **17** parçayı birlikte alın.
Ardından kaynak ağacının dışında yeni bir makbuz yolu belirleyin:

```sh
python3 -B apply_delta.py --repo /absolute/recovered-source \
  --receipt /absolute/new-source-recovery-receipt.json
```

Araç yalnız temiz ve kimliği eşleşen önceki ürünü veya zaten doğrulanmış
hedef ürünü kabul eder. Parçaların kodlu ve çözülmüş byte/SHA-256 değerlerini,
135.746 byte bundle'ın toplam hash'ini, ilan edilen tek HEAD'i, Git bundle
önkoşullarını ve hedef ağacı doğrular. Deltayı uyguladığında hedefi detached
HEAD olarak açar; önceki dal işaretçisini değiştirmez. Sonrasında bütün
dosyaları, dosya kiplerini, tam geçmişi ve commit sayısını yeniden kontrol eder.

Kirli kaynak, başka ürün, sığ geçmiş, değiştirilmiş veya eksik parça, mevcut
makbuz dosyası ve kaynak içine yazılan makbuz reddedilir. Aynı hedefte tekrar
çalıştırma da parçaları yeniden doğrular. Makbuz atomik olarak ve mevcut
dosyanın üzerine yazılmadan yayımlanır.

```sh
python3 -B -m unittest discover -s tests -p 'test_*.py' -v
```

Sekiz gerçek Git kontrol testi; normal/tekrar uygulama, bozuk/eksik bundle,
geçmiş sayısı, sığ geçmiş, kirli kaynak, makbuz yolu ve eşzamanlı makbuz
yazımını kapsar. `tests/results.log` bu kontrol sürümünün test kaydıdır.

`common.py`, 1.0 kontrolündeki genel Git/hash/kimlik yardımcılarının byte
düzeyinde aynı kopyasıdır. İçindeki tarihsel `validate_spec` ve uzaktan build
bağlam sabitleri bu delta aracı tarafından çağrılmaz. 1.02 sürüm doğrulaması
`apply_delta.py` içindedir; tam geçmiş ayrı olarak zorunlu kılınır.

## Bağımsız geri yükleme kanıtı

`source-recovery-receipt.json` gerçek delta uygulamasının makbuzudur.
`independent-restore-receipt.json`, orijinal 1.0 deposundan `--no-local`
ile oluşturulan bağımsız kopyada hedef commit'in uygulamadan önce bulunmadığını,
alternatif nesne deposu kullanılmadığını, önceki dal işaretçilerinin değişmediğini
ve hedef kimliğin bütünüyle doğrulandığını kaydeder. Orijinal 1.0 deposu
değiştirilmemiştir. Kaynak kurtarma işlemi ürün build'i çalıştırmaz.

## Dondurulmuş derleme girişi

`build-spec.json`, root tarafından dondurulan gerçek 1.02 build spec'inin
değiştirilmemiş kopyasıdır. `run_local_v102.py` de kullanılan sürücünün
değiştirilmemiş kopyasıdır; yedi Windows hedefli bileşen ve mevcut **43** CPU
iş akışı grubunu bu spec'e bağlar.

Yerel sürücü için `--controls`, 2.3.8.2 kurtarma kontrolündeki genel
`common.py`, `advance.py`, `pipeline.py`, `source.json`, `package_sources.ps1`
dosyalarını birlikte içeren dizindir. Bu 1.02 dizininde eski build motorunun
ikinci bir kopyası üretilmemiştir. Sürüm girdisi her zaman buradaki yeni spec'tir:

```sh
python3 -B run_local_v102.py \
  --source /absolute/recovered-source \
  --controls /absolute/recovery-v2382 \
  --support /absolute/pinned-build-support \
  --software-icd /absolute/software-vulkan/lavapipe.json \
  --vulkan-libdir /absolute/software-vulkan/runtime/usr/lib/x86_64-linux-gnu \
  --spec /absolute/recovery-v102-20261126/build-spec.json \
  --out /absolute/new-build-output
```

Tam kurulum paketi için ürünün kendi `packaging/v102/package-product.sh`
girişi kullanılmalıdır. Build, yazılımsal Vulkan/CPU, PowerShell kurucu,
GitHub kontrol geri okuma ve fiziksel oyun/GPU kabulü ayrı kanıtlardır.
Bu kontrol oluşturulurken Windows ETW veya fiziksel oyun/GPU çalıştırılmadı.

Uzak GitHub kontrolü geri okunup tekrar uygulandığında yeni makbuz ayrı tutulur.
`remote-source-recovery-receipt.json` varsa, bu ilk yükleme manifestinin bir
üyesi değildir; geri okunan kontrolle yapılan sonraki gerçek geri yüklemenin
yerel kanıtıdır. İlk `source-recovery-receipt.json` üzerine yazılmaz.
