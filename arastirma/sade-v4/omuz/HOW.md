# Shoulder deneylerini tekrar çalıştırma

## Kayıtları kontrol etme

Arşivi boş bir dizine aç. Komutları arşiv kökünden, Python doğrulama ifadeleri açıkken çalıştır. Linux, Python 3.11 ve üzeri, NumPy ile Pillow yeterlidir. Arşivde yayıma veya kurulum işlemine ait dosya yoktur.

```bash
sha256sum -c SHA256SUMS
cd omuz
python3 -B records.py
python3 -B results.py
python3 -B moves.py
python3 -B verify.py
python3 -B checks.py
```

records.py her Vulkan işindeki 691 satırı doğrular. Beş ortak ölçüm tablosu, 20 KPART ve 20 JPART konum kaydı ile 20 KPATH ve 20 JPATH ayrıştırma kaydı okunur. İlk grupta önceki Guarded ve bütün gruplarda V3 kontrol edilir. results.py sahne başına hesapları, moves.py değişimin ayrışımını yeniden oluşturur. verify.py ayrıca 26 kasıtlı kayıt bozukluğunu reddeder ve önceki CPU denetimlerini karşılaştırır. Bütünlük kontrolü ile ürüne geçme koşulu ayrıdır. checks.py ölçülen gerilemeleri sıralar. `python3 -B checks.py --require-clean` en az bir gerilemesi olan yöntemler tüm kümeyi kapsıyorsa 1 döndürür. Sayısal hesap toleransı 10⁻¹⁰ düzeyindedir. Bu eşik gözle fark edilebilirlik eşiği değildir.

## CPU tekrarları

Arşivin ayrı bir kopyasında `bash omuz/repeat.sh` çalıştır. Ölçüm dosyaları yeniden oluşturulur. Derlenmiş Vulkan ölçümleri değişmez. Depo kopyasında görseller bulunmaz. Arşivdeki omuz/data ve omuz/textures yolları mutlak yol olarak repeat.sh dosyasına ilk iki argümanla verilebilir. NumPy sürümüne ve işlemciye bağlı olarak son basamaklar değişebilir.

- FILAMENT.md ve TRANSVERSE.md dikey ve yatay ince çizgi düzenlerini açıklar. leak.py bilerek renk taşıyan pozitif kontroldür. Eş parlaklıklı renk değişimini yakalaması gerekir.
- EXPOSURE.md içinde nesne açılışı ile pozlama, TRANSITIONS.md içinde hareket ve ışık, SPECTRUM.md içinde renk ve parlaklık çiftleri anlatılır. bagimsiz/DIRECTIONAL.md önceki yön ölçümünü belgeler.
- candidates.py ve taps.py V3’ün ek görüntü katkısını almaz. Girdi dizisindeki dördüncü alan sahte bir değerle değiştirilerek bağımsızlık sınanır. taps.py içindeki yedi ek fikir yalnız CPU denemesidir. Ortak Glide denetimi ve V3 ölçümleri karşılaştırılır.
- CPU vekili güven ve ham katkıyı yaklaşık hesaplar. Kenar komşularında NumPy sarma kullanır. Sabit görüntüde kesimden önce komşular okunur ve altı piksellik kenarlar atılır. Hareketli testler merkez bölgeleri izler. Asıl shader kodu görüntü sınırlarını ve paylaşılan veriyi farklı işler.

## Statik denetim ve Vulkan

Tam GitHub araştırma dalı ve depoda tanımlanan araçlar gerekir. Ubuntu 24.04, C++20, libshaderc.so.1, glslang, SPIR-V araçları ve yazılımsal Vulkan sürücüsü kullanıldı. Depo kökünde aşağıdaki komutları çalıştır. Kullanıcı kurulumuna dokunulmaz.

```bash
lab=arastirma/sade-v4/omuz
sha256sum -c arastirma/sade-v4/v3.sha256
GEN=adaptive bash "$lab/static.sh" guarded channel aligned shoulder nodetail editonly inputonly support bothwin bonly bstrong bscale bwide glide bandpass linked broad taper woven slope relative closer gentle gentlenear
python3 -B "$lab/cost.py"
```

V3 SPIR-V dizini için .github/workflows/sade-v4.yml ile tests/ci_vulkan218.sh içindeki hazırlığı kullan. Ardından `bash "$lab/replay.sh" "$RUNNER_TEMP/v3" "$(mktemp -d)"` her çıktıyı yeni bir klasöre kaydeder ve kayıtla karşılaştırır. Farklı sürücü veya derleyici tam eşitlik sağlayamayabilir. Altı tur boyunca geçici bağlantı kullanılan confirm/run.sh ilk hâline döndürüldü.

## HTML ve arşiv oluşturma

Pandoc ve lxml kurulu olmalıdır. Arşiv kökünden çalıştır.

```bash
mkdir -p build
cd omuz
python3 -B deliver.py data textures ../build
```

Arşiv içindeki SHA256SUMS tüm içeriklerin bütünlüğünü kontrol eder. Oluşturulma zamanları farklı ZIP dosyaları aynı içeriği taşıyabilir.
