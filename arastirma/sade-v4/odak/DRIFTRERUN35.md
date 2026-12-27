# Drift 35 · Geliştirme tekrarı

[Özgün koşucu](DRIFTRUN31.md) · [Plan düzeltmesi](DRIFTFIX34.md) · [İlk kayıt](evidence/drift31_record.json) · [İlk puan](evidence/drift31_score.json) · [İnceleme](evidence/drift31_review.json) · [Yeni betik](driftrerun35.py) · [Testler](test_driftrerun35.py)

**Kapsam** 3,00 gücünde iki vekil ağ × iki duruş × üç hareket vektörü durumu. Bu 12 koşul geliştirmeye açılmıştır. Önceki 52 koşul ayrı hesaplanır. İlk Drift puanı ve yeni tekrar aynı deneyin verilerini paylaşır. Bağımsız örnek sayısını artırmaz.

## Korunan ölçüm

[Plan](evidence/drift30_plan.json) ve [girdi](evidence/drift31_input.json) ilk [12 yöntemlik listeye](evidence/drift31_methods.json) bağlı kalır. Yeni listedeki ilk 12 satırın sırası, yolları, GLSL ve iki SPIR-V özetleri aynıdır. İlk 11 kontrolün ardından Pinion, sonra üç ek yöntem gelir. İlk puanlayıcıdaki Harbor planı bağlantısı için [düzeltme](driftfix34.py) ve kaynak kimlikleri doğrulanır. Yeni sonuçta `plan_sha256` yalnız Drift planından hesaplanır. İlk listeyi `previous.manifest`, yeni listeyi `manifest_sha256` verir.

- V3 ve üç ek yöntem iki ağda yeniden çalışır. Ağ başına 6 koşul × 2 kol × 24 kare × 4 yöntem, toplam **2.304 yeni kare** eder. V3'ün her pikseli olay ve örtücüsüz eşte ilk kayıtla uyuşmalıdır. Eski ve yeni `RROW`, `AAGE`, `AROW` satırları da V3 için karakter karakter eşleşir.
- Aspen, Plum, Variance, Bridge, Witness, Echo, Filament, Rivet, Tenon, Shuttle ve Pinion ilk ham veriden gelir. Her koşuldaki yöntem bloğu RGB8 ve `2 × 6 × n × 3` düzenindedir. Gerçekten yürütülen yöntemler `live`, saklananlar `cached`, yeni kare sayısı `frames` içindedir. 15 yöntem için `combined_frames` **8.640 karelik** kapsamı verir. V3 burada bir kez sayılır.
- İlk koşucunun 448×256 girişleri, 98.412 merkezlik ağ başına kapsamı, dünya adresleri ve aynı yaşta 5×5 alanları korunur. Ekran x adresi dünya x eksi kamera kaymasıdır. Ana iz aynı yöntemin olay eksi örtücüsüz eşidir. Kılavuz duyarlılığı `spill − exact` veya `missing − exact` yönünde aynı dünya adresi ile aynı zamandaki çıktılardan elde edilir. Örtücüsüz kontrolde fark varsa `unmatched_bare` listesinde kalır. İki koldaki işaretli farklar artık hata hesaplanmadan önce birbirinden çıkarılır.
- İlk hareketsiz kare erken duruşta 9, geç duruşta 15'tir. Her adım ulaştığı kareye yazılır. `post` ilk hareketsiz kareyi içeren `stop` ve sonrasındaki `after` toplamını içerir. Bu üçü yeniden toplanmaz.
- İlk kaydın yöntem sonuçları, ikizleri, zaman pencereleri ve kontrol uyarıları korunur. [Özgün denetim](driftrun31.py) ile birleştirilmiş 15 yöntemin her koşulu, 105 ikili karşılaştırması ve geçiş sayıları yeniden sınanır. İlk çekimdeki denetimli içerik değişirse ölçüm reddedilir.

## Kullanım

`odak` içinden aşağıdaki iki komut yalnız yayımlanan kayıtları ve yapay örnekleri kullanır.

```bash
source /workspace/scratch/env.sh
taskset -c 3 python3 -B -m unittest -v test_driftrerun35
taskset -c 3 python3 -B driftrerun35.py check
```

Yeni çalışma için ilk ortam, yöntem klasörleri, Orchard girdileri ve ilk ham dosyalar yerinde kalmalıdır. İlk puanın yolu `/workspace/scratch/drift31a/score.json` olmalıdır. `D1`, `D2`, `D3` değişkenlerini önceden derlenmiş yöntem dizinlerine, `AD1`, `AD2`, `AD3` değişkenlerini yöntem adlarına ayarlayın. Her dizinde `v.comp`, `renodx_il_sade.spv` ve `renodx_il_sade_ga.spv` beklenir. Kaynak farklı dizindeyse `--source "$AD1=$KAYNAK"` gibi bir seçenek eklenebilir. Koşucu mevcut ikilileri özetle doğrular. Bunların ilgili kaynaktan derlendiği ayrıca yöntem üretim kaydıyla denetlenmelidir.

```bash
source /workspace/scratch/env.sh
L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES"
export LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1 NR_RDX_DIRECT_READBACK=1
old=/workspace/scratch/drift31a/run
work=$(mktemp -d /workspace/scratch/drift35.XXXXXX)
runner=(taskset -c 2,3 python3 -B driftrerun35.py)
pin=$("${runner[@]}" manifest "$work/methods.json" "$AD1=$D1" "$AD2=$D2" "$AD3=$D3")
printf '%s\n' "$work" "$pin"
```

Yöntem listesinin kimliğini ayrıca kaydedin. Yeni bir hedef dizini seçin. `run` ilk doğrulanmış yürütülebilir dosyanın kopyasında aygıtsız öz sınama yapar, ağları birer yazılım iş parçacığıyla paralel çalıştırır ve puanı hesaplar.

```bash
"${runner[@]}" run "$old" "$work/methods.json" "$pin" "$work/run"
"${runner[@]}" verify "$old" "$work/methods.json" "$pin" "$work/run"
```

`verify` iki ağın yeni ve ilk ham dosyalarını, yöntem ve kaynak özetlerini ve iki günlük grubunu tekrar denetler. Puanı yeniden hesaplayıp `$work/run/score.json` ile bayt bayt eşler. Bu aşama ağ çalıştırmaz. Hazırlık sırasında yalnız yapay diziler ve yayımlanan ilk kayıt denetlendi. Yeni bir Vulkan çekimi, fiziksel GPU ölçümü veya aday sonucu yoktur.
