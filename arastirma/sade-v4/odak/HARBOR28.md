# Harbor · kamera freni ve geri dönüş için ön kayıt

**Sınav henüz açılmadı.** [Plan](evidence/harbor28_plan.json) yalnız koşulların tarifini, kontrol listesini, kaynak ve derleme girdisi özetlerini içerir. Hiçbir gerçek kare, merkez listesi, ağ veya yöntem sonucu üretilmedi. [Sahne](harbor28.py), [koşucu](harbor28run.py) ve [yapay testler](test_harbor28.py) aday seçiminden önce sabitlendi.

## Dört koşul ve iki ağ

Güç 3,00. 432×240 çözünürlükte 28 karelik bir hareket, iki aydınlatma ve 24 ile 48 Hz örnekleme kullanılır. Her durumda aynı kamerayı ve aydınlatmayı izleyen örtücüsüz eş ayrıca işlenir. İki yazılımsal ağda sekiz koşul oluşur. Bunlar aynı sahne ailesinin değişimleridir. Kare hızları senaryonun örnekleme düzenini belirtir. Çalışma süresi veya fiziksel GPU hızı ölçülmez.

- Ön planda üç yarıklı bir levha, arkada dişli bir ray ters yönde gider. Örtüşmede öndeki kazanır. Zemin solda sabit koyu RGB, sağda ince ve yüksek karşıtlıklı çizgilerle kesilen dokudur. Yerel ışık düzeyi üç aralıkta değişir. `beam` açar, `shade` karartır.
- Kamera yatay hızlanır, frenler, bekler ve geri döner. Tam piksel öteleme, ara kare üretimi gerektirmez. 48 Hz dizisindeki t anına karşılık 24 Hz dizisinin t/2 anı yalnız t çiftken vardır. 24 Hz'de daha uzun duruş kuyruğu oluşur. İki hızın açılma zamanları ve adresleri farklı olabileceği için yalnız aynı hızdaki ışık çiftleri karşılaştırılır.
- Hareket vektörü önceki ekran konumundan güncel ekran konumu çıkarılarak hesaplanır. İlk karede sıfırdır. Örtücüsüz eş de kamera kaymasını taşır. Görüntü yatayda çevrimlidir. Örtücüler ve örneklenen açılma bölgeleri ekrandan sarılmaz. Kurtarılan her merkez altı yaş boyunca güvenli ekran sınırının içinde kalmalıdır.

## Aynı fiziksel adresi izleme

Dünya konumu x, kamera konumu c ve genişlik W için ekran sütunu `(x−c) mod W` olur. C++ koşucusu ancak bütün görüntü işleme bittikten sonra kaydedilen RGB ve gösterilen giriş satırlarını ters yönde tam piksele kaydırır. Böylece doğrudan dünya adreslerinde ölçüm yapılır. Ağ girdileri, önceki kare belleği ve karar yolu değişmez. Çıktıdaki kötü konumlar dünya koordinatıdır. Görüntü üstünde bulmak için bildirilen karede `harbor28.screen_x(olay, x, kare)` kullanılır.

Merkezin en son örtülmesinden sonraki ilk açık kare alınır. O kareden dizinin sonuna kadar çevresindeki 5×5 bölge açık kalmalıdır. Başlangıç kareleri 1–22 aralığındadır. Her merkezde altı ardışık yaş ve beş geçiş ölçülür. Aynı karedeki 5×5 hata pencereleri için 25 merkezin tamamı aynı anda açılmış olmalıdır. Sessiz bant dünya sütunu 330'dan başlar. 27 × 230 × 97 × 3 = 1.807.110 örnek gerekir.

[Phaseveil](phaseveilscore.py) ölçüleri ve [Fener](lanternrun27.py) ayrıntı denetimleri korunur. Mutlak RGB izi, işaretli iz değişiminin RMS değeri, R−G ve B−G renk hataları, geri dönüşler, V3 sabitken bir kodu aşan ve tüm yeni adımlar ayrı kaydedilir. Her yöntem kendisinden öncekilerin tümüyle karşılaştırılır. İki yöndeki koyu zemin ve çizgi komşulukları, en kötü piksel, 5×5 pencere ve kare de kayıt kapsamındadır. Günlük toleransı 10⁻¹⁰ olarak kalır. Tam kare fark sayıları ve sessiz bant RMS değeri kırpılmış izlerden hesaplanamadığı için günlüklerdeki değerlerin kimlik ve sınırları doğrulanır.

## Seçimden önce izin verilen denetimler

Odak dizininde çalıştırın. Kayıtlı ilk sekiz yöntem V3, Aspen, Plum, Variance, Bridge, Witness, Echo ve Filament. [Geliştirme kaydından](evidence/fener27b_score.json) Rivet ve Tenon eklenir. Latch dahil edilmez. Tek yeni yöntemin dizininde `v.comp`, `renodx_il_sade.spv` ve `renodx_il_sade_ga.spv` bulunur.

```bash
source /workspace/scratch/env.sh
export TMPDIR=/workspace/scratch/harbor28
mkdir -p "$TMPDIR"
runner=(taskset -c 3 python3 -B harbor28run.py)
"${runner[@]}" plan
taskset -c 3 python3 -B -m unittest -v test_harbor28
```

Yedi aygıtsız test geçti. Yalnız küçük yapay diziler, adres etiketleri, günlük satırları ve sabit önceki kontrol kimlikleri kullanıldı. CPU ve Vulkan C++ metinleri `g++ -std=c++20 -fsyntax-only` denetiminden geçti. Gerçek senaryodaki tam Python/C++ eşliği, maske sayıları ve yazılımsal Vulkan yürütmesi henüz sınanmadı.

## Seçim listesi

Seçim tamamlandıktan sonra `ad` ve `dizin` değişkenlerine seçilmiş yöntemin gerçek adını ve tam dizinini verin. Aşağıdaki komut yalnız dosya kimliklerini doğrular. Kaynak ayrı bir yerdeyse `--source "$ad=$kaynak"` eklenebilir.

```bash
work=$(mktemp -d "$TMPDIR/deney.XXXXXX")
manifest=$work/methods.json
pin=$("${runner[@]}" manifest "$manifest" "$ad=$dizin")
printf '%s\n' "$work" "$pin"
```

Seçimi, listedeki sırayı ve özetini sabitleyin. Yeni yöntemin tam GLSL kaynağı ile iki ikilisi arasındaki bağ önceki derleme kaydına dayanır. Koşucu GLSL derlemez.

## Yalnız liste sabitlendikten sonra

**İlk sahne üretimi `prepare` adımındadır.** Bu adım listeyi önce doğrular. Ardından CPU tarafında renk, hareket, derinlik, dünya adresi ve yaş başına ekran adresini C++ ile Python arasında karşılaştırır. Girdileri `input.json` içine kaydeder ve özetini `prepared.json` içine bağlar. Aynı zamanda C++ koşucusunu derleyip öz denetimi yürütür. Önceki Orchard dizini bütünlüğüyle gereklidir. `prepared` değeri ilk hazırlama çıktısındaki özettir.

```bash
L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES" LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1 NR_RDX_DIRECT_READBACK=1
old=/workspace/scratch/orchardsurface/tmpil6ayty9
cap=$work/run
prepared=$("${runner[@]}" prepare "$old" "$manifest" "$pin" "$cap")
printf '%s\n' "$prepared"
"${runner[@]}" inspect "$cap" "$prepared"
```

`run` ağ çağıran tek komuttur. Her iki ağda bütün on kontrol ve tek aday yeniden çalışır. Yöntem ve ağ başına 224, toplam 4.928 kare beklenir. `run` çıktısının son satırındaki SHA-256 değerini `record` olarak saklayın. `verify` aynı değeri vermelidir.

```bash
"${runner[@]}" run "$cap" "$prepared"
"${runner[@]}" verify "$cap" "$prepared"
"${runner[@]}" score "$cap" "$prepared" "$record" --out "$work/score.json"
"${runner[@]}" score "$cap" "$prepared" "$record" --verify "$work/score.json"
```

Son komut hesapları iki ham RGB8 izinden yeniden üretip JSON metnini bayt bayt karşılaştırır. Herhangi bir kimlik, adres veya eşleme hatası ölçümü durdurur. Bu senaryo gerçek oyun, fiziksel ekran kartı ya da zamanlama doğrulamasının yerini tutmaz.
