# Lantern için yakalama ve puanlama

Bu araç 400×224 piksel ve 20 kare için [sabit girdi kaydını](evidence/lantern27_input.json) kullanır. Güç 3,00. Her ağda dört koşul, her koşulda bir olay ve aynı ışığı taşıyan örtücüsüz eş vardır. Yöntem başına ağ başına 160 kare ve 1.178.856 RGB8 iz baytı beklenir. İki yazılımsal ağ birlikte yöntem başına 320 kare verir.

## Sınanmış bölüm

Aşağıdaki komutlarda ölçüm, ağ çalıştırma veya C++ derleme yoktur.

```bash
source /workspace/scratch/env.sh
taskset -c 2 python3 -B -m unittest -v test_lanternrun27
taskset -c 2 python3 -B -m unittest test_phaseveilrun test_phaseveilscore test_blind26run test_scoreblind26
```

Yedi yeni ve 19 önceki test geçti. Yapay dizilerde pencere, zaman, küçük adımlar, ışık ikizleri, sıra, özet ve bozuk satır denetimleri çalıştı. Tam puanlama yolunun yapay testinde yalnız yakalama kaydı doğrulayıcısı geçici olarak taklit edilir. Bu sonuçlar herhangi bir yöntemin görüntü kalitesini veya hızını göstermez.

## Ayrı çalıştırma

Aşağıdakiler daha sonra dondurulacak yöntem dizinleri için komut şablonudur. Odak dizininde Python 3.10+, NumPy ve önceki yazılımsal Vulkan ortamını kullanın. Hazırlama için ayrıca C++20, Vulkan başlıkları, yükleyici ve eski Orchard ağacının tamamı gerekir. Değişkenler önceden seçilmiş gerçek yol ve adlarla doldurulmalıdır. `WORK` depo ve girdi dizinlerinin dışında, yeni bir dizin olmalıdır.

```bash
source /workspace/scratch/env.sh
L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES"
export LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1 NR_RDX_DIRECT_READBACK=1
mkdir "$WORK"
runner=(taskset -c 2 python3 -B lanternrun27.py)
"${runner[@]}" manifest "$WORK/methods.json" \
  V3="$V3DIR" aspen="$ASPEN" plum="$PLUM" variance="$VARIANCE" \
  bridge="$BRIDGE" witness="$WITNESS" echo="$ECHO" "$NAME=$CANDIDATE"
```

İlk dört kontrol bu sırada zorunludur. Bridge, Witness ve Echo ara kontrolleri isteğe bağlıdır. Her kontrolün kaynak ve iki SPV özeti [önceki listeyle](evidence/blind26_method.json) eşleşmelidir. Son sırada tek yeni ad bulunur. Varsayılan kaynak V3 için özgün `il.comp`, diğerleri için ilgili dizindeki `v.comp` dosyasıdır. Farklı kaynak konumu için `--source ad=dosya` kullanılabilir. İki SPV dosyası ve V3 ortak destek kümesi denetlenir. Kaynak ile ikili arasındaki bağ önceki dondurma kaydına dayanır. Araç GLSL derlemez.

Her adımın yazdığı SHA-256 değerini sırayla `MANIFEST_SHA`, `PREPARED_SHA`, `RECORD_SHA` olarak saklayın. Bir sonraki aşamada bu sabit değerleri kullanın. Hazırlama yalnız C++ koşucusunu derler ve öz sınamayı çalıştırır. Yalnız `run` iki ağı sırasıyla çalıştırır.

```bash
CAP="$WORK/capture"
"${runner[@]}" prepare "$ORCHARD" "$WORK/methods.json" "$MANIFEST_SHA" "$CAP"
"${runner[@]}" inspect "$CAP" "$PREPARED_SHA"
"${runner[@]}" run "$CAP" "$PREPARED_SHA"
"${runner[@]}" verify "$CAP" "$PREPARED_SHA"
"${runner[@]}" score "$CAP" "$PREPARED_SHA" "$RECORD_SHA" --out "$WORK/score.json"
"${runner[@]}" score "$CAP" "$PREPARED_SHA" "$RECORD_SHA" --verify "$WORK/score.json"
```

## Denetlenen sınırlar

Özgün Phaseveil işlevleri ayrı ad alanında kullanılır. Geçici `fast217_fixture.inc` metni `lantern27.fixture()` ile üretilir. Kaynak, derlenmiş koşucu, yöntemler, girişler, günlükler, iki ham dosya ve her koşulun yöntem blokları SHA-256 ile denetlenir. `verify` yakalama kaydını doğrular. `score --verify` bütün puanlamayı yeniden yapıp JSON metnini karşılaştırır.

- Satırlar koşul, yöntem, ardından `RROW`, `AAGE`, `AROW` sırasındadır. Eski sayısal tolerans 10⁻¹⁰ korunur. İlk açık kare 1–14, altı yaşın son karesi en çok 19 olabilir. Sessiz bant için 19 × 214 × 65 × 3 = 792.870 örnek gerekir. Tam kare fark sayıları ve sessiz bant RMS değeri kırpılmış izden türetilemez. Bu alanlar sabit günlük ve sınır denetimlerine dayanır.
- 30 hızında 9.101, 60 hızında 7.272 merkez bulunur. İki hız farklı açılma zamanları ve merkez kümeleri taşıdığı için yalnız aynı hızın `flare` ve `shadow` koşulları eşleştirilir. `twins` altında olay, örtücüsüz eş ve işaretli olay−eş kalıntısının değişimi ayrı saklanır. Burada örtücüsüz eşin de ışıkla değişmesi beklenir.
- `records` önceki iz, dalgalanma, renk, 5×5 pencere, haleler ve tüm yöntem çiftlerini korur. `small_steps` V3 sabitken olay çıktısındaki bütün RGB ve karşıt renk değişimlerini saklar. Bir kodu aşanlar ayrıca `jumps` altında doğrulanır. `detail` yatay ve düşey komşuları ayrı tutar. `dark` iki ucu koyu bölgedeki çiftlerdir. `line` yalnız bir ucu ince çizgideki çiftlerdir. Kenar ölçüleri yöntemin kendi örtücüsüz eşine göredir.
