# Kararlılık araştırmasını tekrarlama

Bu dizin 3.00 için deney kaynakları ve sayısal kayıtlardır. Oyuna dosya kopyalama adımı yoktur. Deneyler, V3’ün çıktı hesabına eklenen ekran düzeltmesini karşılaştırır. GPU yolu girdileri, geçmişi ve ağ sırasını değiştirmez. Kod yalnız geçici klasörlerde shader üretir.

## Arşivle hızlı kontrol

Linux, Python 3.11 veya üzeri ve NumPy ile arşivin kökünde çalıştırılır. Hesap doğrulaması Python assert ifadelerini kullanır. Optimizasyon modu kapalı olmalı.

```bash
sha256sum -c SHA256SUMS
cd kararli
python3 -B red.py
python3 -B records.py
python3 -B results.py
python3 -B compare.py
python3 -B verify.py
```

`red.py` önceki Balance kusurlarını tekrar üretir. `red.py --require-clean` bu kusurların varlığında bilerek hata verir. `records.py` her işteki 590 satırı inceler. V3 ve Balance kayıtları önceki çalışmadaki sayılarla aynı olmalıdır. Her grupta bu iki kontrol için 252 satır bulunur. Altı grupta 1.512 geçmiş karşılaştırması yapılır. 1.260 tekrar çıkarılır. Kalan 20 yöntemde 280 enjeksiyon, 320 kayma, 1.040 duvar ve 880 eşlenmiş olay kaydı vardır. 20 yöntem, 18 aday ve iki denetim anlamına gelir. `verify.py` ayrıca 15 kasıtlı bozuk veri denemesinin reddedildiğini kontrol eder.

`compare.py` tek bir başarı puanı üretmez. `failed` herhangi bir koşulda denetim değerini geçen inceleme başlıklarının sayısıdır. Büyük bir gerileme ile küçük bir gerilemenin aynı sayılması nedeniyle sıralama için kullanılmamalıdır. Hiçbir koşulda sıfır kayıp kabulünü sayısal toleransla yumuşatmadım. Kayıt farkı için kullanılan 1e−10, hesap yuvarlaması içindir.

## CPU ve belge

NumPy ve Pillow gerekir. Hesapların tekrar üretilmesi için arşivi ayrı dizine açıp kökten aşağıdaki komutu kullan. Ham Vulkan günlükleri değişmez. Hesaplanan JSON’lar yeniden yazılır. `repeat.sh` uzun akışlar için dört işçi kullanır. Ortam farkları son basamakları değiştirebilir.

```bash
bash kararli/repeat.sh
```

`denge`, `isik`, `bkontrol` ve `koruma` önceki deneylerden kullanılan dosyalardır. `kararli/data` içindeki dokuz JPEG’in özeti `koruma/pins.json` ile doğrulanır. Beş ek ham görüntünün kaydı `kararli/textures/sources.json` içindedir. Git kopyasında görüntüler yer almaz. Arşivdeki girdilerin mutlak yollarını `repeat.sh` için ilk iki argüman olarak verebilirsin.

Belge üretimi ayrıca Pandoc ve lxml kullanır. Çıktı klasörüne hem rapor hem yeni arşiv yazılır. Komutu arşivden açılmış `kararli` altında çalıştır.

```bash
mkdir -p ../build
python3 -B deliver.py data textures ../build
```

## Vulkan ve shader doğrulaması

Vulkan tekrarı tam araştırma dalındaki C++ kaynaklarını, V3 shader’larını ve derleme araçlarını kullanır. Dağıtılan araştırma arşivi bir ürün derlemesi içermez. Depo kökünden `.github/workflows/sade-v4.yml` içindeki Ubuntu 24.04 hazırlığı ve V3 derleme adımı takip edilir. `tests/ci_vulkan218.sh` ortamı ile `$RUNNER_TEMP/v3` oluştuktan sonra şu komutlar çalışır.

```bash
lab=arastirma/sade-v4/kararli
sha256sum -c arastirma/sade-v4/v3.sha256
bash "$lab/replay.sh" "$RUNNER_TEMP/v3" "$(mktemp -d)"
```

Farklı sürücü veya shader derleyicisiyle bit düzeyinde eşitlik beklenmez. `replay.sh` aynı ortamdaki farkları görünür kılmak için her işi ayrı dosyaya yazar ve `cmp` ile karşılaştırır. Sayısal yöntemi değiştirmeden farklı ortamları değerlendirmek için temiz kopyalar kullan.

`libshaderc.so.1` ve SPIR-V araçlarıyla yerel denetim de tam depoda yapılır.

```bash
lab=arastirma/sade-v4/kararli
GEN=make bash "$lab/static.sh" ramp wide constant
GEN=texture bash "$lab/static.sh" grain tone limited
GEN=light bash "$lab/static.sh" pulse beam arc
GEN=stable bash "$lab/static.sh" lead span pivot
GEN=soft bash "$lab/static.sh" soft shade slope
GEN=guard bash "$lab/static.sh" guard plain fence
python3 -B "$lab/cost.py"
```

`perf` optimize edilmiş SPIR-V sayımıdır. Süre ve donanım komut sayısı ölçülmedi. `clean` normal araştırma shader’ını, `fault` ise B katkısına denetimli renk hatası verebilen sınama sürümünü belirtir.
