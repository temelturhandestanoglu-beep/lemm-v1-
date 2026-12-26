# Deneylerin tekrarı

## Hızlı doğrulama

Linux, Python 3.11 veya üzeri, NumPy ve Pillow kullanıldı. Python ifadelerini doğrulayan assert denetimlerini açık tut. Arşivi boş klasöre aç ve kökünden çalıştır.

```bash
sha256sum -c SHA256SUMS
cd yuvarlak
python3 -B records.py
python3 -B results.py
python3 -B verify.py
python3 -B checks.py
```

records.py ilk iki işteki 610’ar ve sonraki sekiz işteki 651’er satırı ayrıştırır. 590 satır önceki ölçüm düzeninde kaldı. 20 yeni KPART satırı, düz koyu duvarda dalgalanmayı evvelki karede iki piksellik nesne sınırında bulunanlarla diğerleri arasında böler. İki bölgedeki kanal ve mutlak hata toplamları C++’ta eski toplamlarla tam eşleşmek zorunda. Python oranları yeniden denetler. Tüm V3 kayıtları ve ilk iki turdaki Round ölçümleri önceki çalışmayla karşılaştırılır.

Son dört gruptaki JROW ve JPART satırları aynı ağırlıklı parlaklığa sahip renkli duvarı ölçer. JDONE satırı dört koşulu ve 480 kareyi doğrular. Bu kısım için önceki V3 ve Round kaydı yoktur. Aynı çalışmadaki dört V3 ölçümü birbiriyle karşılaştırılır.

verify.py bozulan 22 kayıt örneğinin reddini, hareket ve sabit görüntü sonuçlarını, V3 ve Round denetimlerini, statik shader ölçümlerini ve renk sınamalarını kontrol eder. checks.py ayrı olarak adayın V3’ten kötü sonuç verdiği koşulları listeler. Sayısal karşılaştırmalar 10⁻¹⁰ hesap toleransı kullanır. Tek başına bu testler gözle algılanabilirlik veya ürün kabulü kararı vermez. `python3 -B checks.py --require-clean` tüm adaylar en az bir kusur gösterdiğinde 1 döndürür.

## CPU deneyleri

Arşivin ayrı bir kopyasından `bash yuvarlak/repeat.sh` çalıştır. Sayısal çıktılar yeniden yazılır. Vulkan kayıtları değişmez. İşlem uzun sürebilir. Sürüm ve donanım farkları son basamaklara yansıyabilir. Git kopyasında görseller yoktur. Arşivdeki yuvarlak/data ve yuvarlak/textures dizinlerinin mutlak yolları repeat.sh dosyasına ilk iki argüman olarak verilebilir. Veri özetleri koruma/pins.json ve textures/sources.json içinde kayıtlıdır.

- Önceki 56 renk çifti ve tek kod deneyi bagimsiz/DIRECTIONAL.md belgesinde açıklanır. Ek 96 çiftin renkleri extra.py içinde kayıtlıdır. İkinci grup önceki çalışmada da kullanılmıştır.
- Önceki 36 çiftin hareket ve ışık koşulları TRANSITIONS.md içinde bulunur. Aynı geçmişe dönüldüğünde kalan iz ve üç işlemli vekil hedef ayrı ölçülür.
- Önceki 160 çiftte renk yönleri sabit parlaklıkta denenir. SPECTRUM.md yarı hassasiyet kullanımı ve sınırlamaları açıklar.
- EXPOSURE.md, ilk kez eklenen örtülme ve ışık denemesinde 96 alt koşulun oluşumunu açıklar. extremes.py dört sayısal sınır örneğini sınar. Ortak CPU denemelerinde ham güncel katkı için gösterilen katkı kullanılır. İki ham katkıyı doğrudan karşılaştıran son formüllerde bu varsayımın etkisini ayrıca extremes.py ve Vulkan ölçer. phase.py, sabit girişin yedinci ve sekizinci karesinde değişen kanalları sayar. Unguarded satırı olumsuz kontroldür.
- Girişler önceki iki Mochi aşaması ile bunların geçmiş ve komşu verileridir. Adaylar V3 ek çıkışına bağlı olmamalıdır. CPU’da bu alan sahte bir değerle değiştirilir. Ana görüntü sonucu aynı kalmalıdır.

Raporu üretmek için Pandoc ve lxml gerekir. Arşiv kökünden çalıştır.

```bash
mkdir -p build
cd yuvarlak
python3 -B deliver.py data textures ../build
```

## Vulkan ve shader denetimleri

Tekrar derlemesi için tam GitHub araştırma dalı gerekir. Kurulum dosyası üretilmez. Depo kökünde Ubuntu 24.04, C++20, libshaderc.so.1, glslang ve SPIR-V araçlarıyla geçici shader’lar hazırlanır. Donanım veya sürücü değişirse bit düzeyinde aynı sonuç garanti edilmez.

```bash
lab=arastirma/sade-v4/yuvarlak
sha256sum -c arastirma/sade-v4/v3.sha256
GEN=fifth bash "$lab/static.sh" round low25 low37 low62 spread fade bound limited ratio tracking layer comp bridge nearby window guarded signedfix
python3 -B "$lab/cost.py"
```

Yazılımsal Vulkan için .github/workflows/sade-v4.yml içindeki tests/ci_vulkan218.sh ortamını ve V3 SPIR-V derlemesini hazırla. Daha sonra aynı ölçümlerin ayrı klasördeki tekrarını kayıtlarla karşılaştır.

```bash
bash "$lab/replay.sh" "$RUNNER_TEMP/v3" "$(mktemp -d)"
```

İlk beş deney kaydında test çalıştırıcısı geçici olarak bağlandı. Toplu çalıştırma sonunda eski hali geri yüklendi. Bu nedenle bağımsız tekrarda replay.sh kullanılır. Ana dal, sürüm dosyaları ve kullanıcı kurulumuna yazılmaz.

## Kanal deneyleri

RAILS.md sayısal taramanın kapsamını açıklar. component.py, rails.py, channel_exposure.json ve channel_transitions.json ek CPU deneylerine aittir. Bu üç hesap checks.py içindeki 17 shader arasında sayılmaz. Aynı görüntü gruplarındaki hataları ve 96 pozlama alt koşulu ile 36 hareket çiftini ayrıca ölçtüm. İki CPU yöntemiyle hesaplanan ortak Guarded ve V3 değerleri doğrulamada karşılaştırılır. Arşivdeki shader denetim kayıtları Git kopyasındaki static dizini yeniden derlenmeden de incelenebilir.
