# Harbor geliştirme tekrarı

[Koşucu](harborrun29.py) ilk Harbor sınavının kaydı ve puanı sabitlendikten sonra aynı sekiz koşulu geliştirme verisi olarak yeniden kullanır. V3 ile ek yöntemler yeniden çalışır. Aspen, Plum, Variance, Bridge, Witness, Echo, Filament, Rivet, Tenon ve Shuttle ilk kaydın aynı adreslerdeki RGB8 çiftlerinden gelir. Bu tekrardan bağımsız sınav sonucu çıkarılamaz.

## İlk kayıt tamamlanmadan

Odak dizininde kaynakları ve yapay verileri denetlemek için aşağıdaki komutlar yeterlidir. İlk çalışmanın ham verisi gerekmez. Denetim ilk yöntemlerin dizinlerinde kaynak ve SPIR-V dosyalarını arar.

```bash
source /workspace/scratch/env.sh
export TMPDIR=/workspace/scratch/harborrun29
mkdir -p "$TMPDIR"
taskset -c 3 nice -n 15 python3 -B harborrun29.py check
taskset -c 3 nice -n 15 python3 -B -m unittest -v test_harborrun29
```

Ek yöntemin `name` adını ve `candidate` dizinini belirleyin. Dizinde `v.comp`, `renodx_il_sade.spv` ve `renodx_il_sade_ga.spv` bulunmalıdır. Birden çok `ad=dizin` çifti eklenebilir. Kaynağı ayrı vermek için `--source ad=/tam/yol/dosya.comp` kullanılabilir. Ek yöntem verilmezse yalnız V3 yeniden çalışır.

```bash
work=$(mktemp -d "$TMPDIR/batch.XXXXXX")
pin=$(taskset -c 3 python3 -B harborrun29.py manifest "$work/list.json" "$name=$candidate")
printf '%s\n' "$work" "$pin"
```

Bu hazırlık eski sınav listesini değiştirmez. [Yöntemler](evidence/harbor28_methods.json), [plan](evidence/harbor28_plan.json), [girdiler](evidence/harbor28_input.json) ve [hazırlık kaydı](evidence/harbor28_prepared.json) SHA-256 ile sabittir. İlk 11 yöntem aynı sırada ve aynı dosya kimlikleriyle yeni listenin başında kalır.

## İlk sonuçlar sabitlendikten sonra

İlk çalışmanın doğrulanmış `record.json` ve `score.json` SHA-256 değerlerini sırasıyla `old_record_sha` ve `old_score_sha` değişkenlerine verin. Bu değerleri ilk sonuçların sabitlendiği kayıttan alın. Betik iki kimliği de ham izleri açmadan önce denetler. İlk puan dosyası eski çalışmanın bir üst dizininde `score.json` olarak aranır. Başka konum için iki komuta da `--old-score-file DOSYA` eklenebilir.

```bash
L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES" LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1 NR_RDX_DIRECT_READBACK=1
old=/workspace/scratch/harbor28a/run
args=("$old" "$work/list.json" "$pin" "$work/run"
      --old-record-sha "$old_record_sha" --old-score-sha "$old_score_sha")
taskset -c 3 python3 -B harborrun29.py run "${args[@]}"
taskset -c 3 python3 -B harborrun29.py verify "${args[@]}"
```

Yalnız `run` ağları çalıştırır. Çıktı dizini önceden var olmamalıdır. Aynı çalıştırılabilir dosya ve başlıklar yeni dizine kopyalanır. Her ağ için bir iş parçacığı kullanılır. Örnekte iki süreç CPU 3'ü paylaşır. `verify` ham izlerden tekrar hesaplanan `score.json` ile kayıtlı dosyayı bayt bayt karşılaştırır.

## Denetimler ve sınırlar

- [Harbor düzeltmesi](harbor28fix.py) ilk kaydın kaynak, yöntem, aygıt, günlük ve ham iz kimliklerini denetler. Yeni çalışmada V3'ün her iki eşteki tüm baytları ile `AROW`, `AAGE` ve `RROW` satırları aynen tekrarlanmalıdır.
- Güç 3,00. 432×240 çözünürlükte 28 kare boyunca dünya adresleri izlenir. Her ağda 24 ve 48 FPS için sırasıyla 16.890 ve 14.463 merkez kullanılır. Aynı hızdaki ışık ve gölge eşleştirilir. Altı açık yaş, beş geçiş, aynı yaşta 5×5 pencereler, çizgi ve koyu yüzey ayrıntıları, en kötü konumlar ve küçük renk adımları korunur.
- Tüm ikili karşılaştırmalar yeniden hesaplanır. Eski metrikler ve ışık eşleri değişirse işlem durur. Kırpılmış izlerden çıkmayan tam kare fark sayıları ve sessiz bant RMS değeri günlükten gelir. Satır toleransı 10⁻¹⁰, sessiz bant örnek sayısı 1.807.110'dur.
- `names` tam listedir. `live` yeniden çalışanları, `cached` önceki izlerden gelenleri belirtir. `files` ve `cached_files` ayrı tutulur. `frames` yalnız yeni 448 × (ek yöntem sayısı + 1) kareyi sayar.

[Sekiz aygıtsız sınama](test_harborrun29.py) geçti. Yapay 5×5 alanlarda iki ağın sekiz koşulu için 11 eski ve bir ek yöntemin birleştirilmesi, 66 ikili karşılaştırma ve değiştirilmiş eski sonuçların reddi doğrulandı. Bu aşamada ilk ham arşiv açılmadı ve gerçek Vulkan ölçümü yapılmadı.
