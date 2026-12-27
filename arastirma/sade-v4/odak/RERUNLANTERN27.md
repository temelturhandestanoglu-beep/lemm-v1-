# Fener'in sekiz koşulunu geliştirme verisi olarak tekrarlama

[İlk Fener kaydı](evidence/lantern27_score.json) açıldığı için bu koşullarda yapılacak ek karşılaştırmalar geliştirme ölçümüdür. [Çalıştırıcı](rerunlantern27.py) V3'ü ve ek yöntemleri yeniden çalıştırır. Aspen, Plum, Variance, Bridge, Witness, Echo ve Filament'in eski RGB8 izlerini aynı merkezlerde kullanır. Eski dosyalar değişmez.

## Komutlar

Odak dizininden, her yöntem için `v.comp`, `renodx_il_sade.spv` ve `renodx_il_sade_ga.spv` dosyalarını içeren dizinleri belirtin. Aşağıdaki örnekte üç ek yöntem var. İlk bölüm yalnız yöntem listesini kaydeder. Yeni SPIR-V derlemez ve herhangi bir görüntü üretmez.

```bash
source /workspace/scratch/env.sh
L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES" LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1 NR_RDX_DIRECT_READBACK=1
old=/workspace/scratch/lantern27a/run
work=$(mktemp -d /workspace/scratch/lantern-dev.XXXXXX)
src=/workspace/scratch/rivet27
pin=$(taskset -c 3 python3 -B rerunlantern27.py manifest "$work/list.json" \
  rivet="$src/rivet" latch="$src/latch" tenon="$src/tenon")
printf '%s\n' "$work" "$pin"
```

Yöntemler `ad=dizin` veya `--ad=dizin` biçiminde eklenir. Kaynak başka yerdeyse `--source ad=/tam/yol/dosya.comp` kullanılabilir. İlk sekiz yöntem ve sıraları korunur. Ek ad verilmezse yalnız V3 çalışır.

Yollar ve SHA-256 değeri kayda alındıktan sonra yalnız `run` komutu ağları çalıştırır. Çıktı dizini yeni olmalıdır. `verify` yakalanan dosyalardan puanları yeniden hesaplar ve çıktı JSON'unu bayt bayt doğrular.

```bash
taskset -c 3 python3 -B rerunlantern27.py run "$old" "$work/list.json" "$pin" "$work/run"
taskset -c 3 python3 -B rerunlantern27.py verify "$old" "$work/list.json" "$pin" "$work/run"
```

İki yazılımsal ağ paralel başlar. Örnekte her ikisi CPU 3 üzerinde, her süreç `LP_NUM_THREADS=1` ile çalışır. Yeni `score.json` içindeki `names` tam yöntem sırasıdır. `live` yeni çalıştırılanlar, `cached` yeniden kullanılanlardır. `files` ve `cached_files` ayrı tutulur. Yeni kare sayısı 320 × (ek yöntem sayısı + 1) olur. Örnekte 1.280 yeni kare vardır. İlk çalışmanın 2.560 karesi bu sayıya eklenmez.

## Sabit kaynaklar

| Dosya | SHA-256 |
|---|---|
| [Yöntemler](evidence/lantern27_method.json) | `a72a039c8d9bfa41018f2b9588936cb57d04a7c8d9f3b73beb096f6a90cd1f38` |
| `run/prepared.json` | `03817e196d34a122d9f4143c611170b26908b096193e093ec37f38a9a2d6dd66` |
| [Yakalama](evidence/lantern27_capture.json) | `22b566215e3168dbf7005dd94c793d861cf68bf44ea889f79fafc935d8244cd5` |
| [Puanlar](evidence/lantern27_score.json) | `3c791a0978d016e7e2ac09c63088f62b7e53a081d7b9300729b8dcc649f2d601` |

Önceki `run` dizininin bir üstündeki `score.json` da aynı özete sahip olmalıdır. [Özgün koşucu](lanternrun27.py) eski kaynakları, ağları, çalıştırılabilir dosyayı, yöntem dizinlerini, giriş ve ham iz kimliklerini denetler. Hazırlama aynı çalıştırılabilir dosyayı ve 400×224, 20 kareye uyarlanmış başlığı kopyalar. Her ağda V3'ün olay ve örtücüsüz eş için bütün RGB8 baytları ile `AROW`, `AAGE`, `RROW` satırları ilk kayda birebir eşit olmalıdır.

Güç 3,00. Aynı hızdaki parlama ve gölge eşleştirilir. 30 hızında 9.101, 60 hızında 7.272 merkez ve altı açık yaş izlenir. Yaş, 5×5 çevre, en kötü kare, çizgi ve koyu zemin çiftleri, küçük adımlar, tüm ikili karşılaştırmalar ve iki ağdaki dört ışık ikizi yeniden hesaplanır. Önceki alanların değerleri korunur. Tam kare fark sayıları ve sessiz bant RMS değeri sabit günlüklerden gelir. Satır toleransı 10⁻¹⁰ ve sessiz bant örnek sayısı 792.870 olarak kalır.

## Aygıtsız sınama

```bash
LANTERN27_ARCHIVE=/workspace/scratch/lantern27a/run taskset -c 3 python3 -B -m unittest -v test_rerunlantern27
```

[Altı test](test_rerunlantern27.py) geçti. Arşiv sınaması geçici dizinde eski V3 ve Filament verilerini ayırarak Filament'i ikinci bir adla ekledi. Sekiz koşulda özetler, ayrıntı çiftleri ve ikizler eşleşti. Bir baytın, bir V3 satırının veya eski bir ikiz değerinin değiştirilmesi reddedildi. `LANTERN27_ARCHIVE` tanımlı değilse yalnız arşiv sınaması atlanır. Sınamalar aygıt açmaz, gerçek ağ çağırmaz.
