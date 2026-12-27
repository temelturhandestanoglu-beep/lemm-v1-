# Odak 3,00 deneylerini tekrarlama

Dört seride 15 aday var. V3 her seride kontrol olarak çalışır. Önceki Eksen deneyinin Shield yöntemi ilk seride ayrıca çalışır. [Kabul koşulları](../ON-KAYIT.md) geçerlidir. **Dört seride de V3 korunur.**

| Seri | NumPy | GLSL üreticisi | Adaylar |
| --- | --- | --- | --- |
| `centre` | `model.py` | `shader.py` | solo, union, secant |
| `fit` | `fitmodel.py` | `fitshader.py` | plain, level, ratio, localfit |
| `grad` | `gradmodel.py` | `gradshader.py` | grad, track, tangent, firm |
| `mix` | `mixmodel.py` | `mixshader.py` | arc, bow, span, impulse |

## 1. Kayıtları doğrulama

Yalnız arşivdeki ölçüleri ve kararları doğrulamak için bu bölüm yeterli. Linux, Bash, Git, GNU araçları ve Python 3.12 kullanın. Bu bölüm JPEG, Vulkan veya ağ bağlantısı gerektirmez. Python’un `assert` denetimleri açık olmalı.

Komutları depo kökünde, aynı Bash oturumunda çalıştırın. İlk iki Git nesnesi yerelde yoksa önce bu dalın tam geçmişini edinin. Bazı betikler sonuçlarını doğrudan `evidence/` altına yazar. Bu yüzden kaynak depoyu koruyup dört serinin sabit sürümünde ayrı bir yerel kopya açıyoruz. Üst dizine yazma izni gerekir.

```bash
set -euo pipefail
unset PYTHONOPTIMIZE
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
src=$(git rev-parse --show-toplevel)
odak=arastirma/sade-v4/odak
ev=$odak/evidence
rev=4d3c7c109d8769a5c95c7ebd9323af7f1ab6e935
prior=c8218a699fdf9bb989bb3fd869f29621757d1f08
git cat-file -e "$rev^{commit}"
git cat-file -e "$prior^{commit}"
work=$(mktemp -d "$(dirname "$src")/odak.XXXXXXXX")
export TMPDIR="$work"
git clone --quiet --local --no-checkout "$src" "$work/repo"
cd "$work/repo"
git checkout --quiet --detach "$rev"
sha256sum -c arastirma/sade-v4/v3.sha256
python3 -B "$odak/replay.py"
python3 -B "$odak/summary.py"
git diff --exit-code -- "$ev/motion.json" "$ev/summary.json" "$ev/regressions.json"
python3 -B "$odak/report.py" "$work/Sade-V4-Odak.html"
printf '%s\n' "$work/Sade-V4-Odak.html"
```

- Sekiz V3 kaynağının özetleri eşleşmeli. [Okuyucu](replay.py) sekiz CI kaydında dosya başına 691 satır bekler. Omuz ve Eksen kontrolleriyle karşılaştırma yapar. V3’ün ölçüleri ve hareket bileşenleri tüm serilerde kayıtlı değerlerle tam uyuşmalıdır. İlk seride Shield için de aynı koşul aranır. Dosya başına dokuz bozuk örneğin reddi sınanır. `motion.json` içinde sekiz dosyanın SHA-256 özetleri ve toplam 72 olumsuz sınamanın sayıları bulunur.
- [Özetleyici](summary.py) hareket kayıtlarını yeniden okur. Yöntem adlarını, kaynak özetlerini, örnek sayılarını, karşılaştırma ölçülerini ve merkez hesabının hata sınırını doğrular. `summary.json` iki kontrol ve 15 aday içerir. [Gerileme kaydında](evidence/regressions.json) 15 adayın her birinde ihlal vardır. `summary.py --require-clean` bu durumda hata koduyla çıkar. Fiziksel donanım ve oyun doğrulaması da eksiktir.
- [Yerel kayıt denetimi](LOCAL.md) dört serinin kaydından sonra eklendi. Bu nedenle kaynak kopyadaki betiği kullanın. `python3 -B "$src/$odak/localcheck.py"` iki CI kaydını kabul etmeli, yerel iki kaydı V3 uyuşmazlığından reddetmeli ve ayrıca Shield uyuşmazlığını yakalamalı. Genel bir çözümleme hatası beklenen ret sayılmaz.

## 2. CPU deneyleri

Ölçümde Python 3.12.14, NumPy 2.3.5 ve Pillow 13.0.0 kullanıldı. [Dokuz JPEG’i](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/tree/e9c63bd1e93a9e92fbd46ebcec8c29b88d7a5432/docs/ngx-verification/310.9.16/renodx-style-stack) tek dizinde özgün dosya adlarıyla tutun. `JPEG_DIR` bu dizinin mutlak yolu olmalı. Aşağıdaki varsayılan yol çalışma ortamındaki kopyaya aittir.

```bash
data=${JPEG_DIR:-/workspace/scratch/data}
python3 -B - "$data" <<'PY'
import hashlib, json, sys
from pathlib import Path
pins = json.loads(Path("arastirma/sade-v4/koruma/pins.json").read_text())
files = [name for name in pins if name.endswith(".jpg")]
assert len(files) == 9
for name in files:
    assert hashlib.sha256((Path(sys.argv[1])/name).read_bytes()).hexdigest() == pins[name], name
PY
python3 -B "$odak/test_model.py"
python3 -B "$odak/train.py" "$data"
python3 -B "$odak/gradtrain.py" "$data"
git diff --exit-code -- "$ev/weights.json" "$ev/gradweights.json" "$ev/gradstats.json"
```

Sekiz birim sınaması değer aralığını, sabit görüntüyü, iki yuvayı ve merkez hesabını kontrol eder. Katsayı hesabına yalnız 0. gruptaki 96 bölge girer. Türevli eğitim ayrıca dikey ve yatay çizgileri kullanır. [Sabit görüntüde](STILLS.md) diğer 288 bölge aynı Witcher 3 sahnesinin üç stilinden gelir. Katsayıları yeniden hesaplamadan kayıtlı değerlerle çalışmak için iki eğitim komutunu atlayabilirsiniz.

```bash
for phase in centre fit grad mix; do
    prefix=$phase
    suffix=_$phase
    if [[ $phase == centre ]]; then
        prefix=''
        suffix=''
    fi
    model="$odak/${prefix}model.py"
    python3 -B "$odak/stills.py" "$data" --candidate "$model" --out "$ev/stills$suffix.json"
    python3 -B "$odak/lines.py" --candidate "$model" --out "$ev/lines$suffix.json"
done
python3 -B "$odak/probe.py"
python3 -B "$odak/impulse.py"
python3 -B "$odak/blind.py" --out "$work/blind-controls.json"
cmp "$ev/blind-controls.json" "$work/blind-controls.json"
python3 -B "$odak/blind.py" --candidate "$odak/model.py" "$odak/fitmodel.py" \
    "$odak/gradmodel.py" "$odak/mixmodel.py" --out "$ev/blind.json"
python3 -B "$odak/transfer.py" --out "$ev/transfer.json"
python3 -B "$odak/quant.py"
git diff --exit-code -- "$ev"
```

- [Çizgi deneyinde](LINES.md) 192 koşul hem normal hem yalıtılmış akışta çalışır. `probe.py` ve `impulse.py` aynı geliştirme örneklerinde 378 ve 1.008 bileşimi tarar. Bu iki tarama katsayı seçimini incelemek içindir.
- [Çapraz açılma deneyinde](BLIND.md) 48 koşulun V3 ve Shield kayıtları önce ayrı üretilir. Aday koşusunda denetim için arşivdeki değişmemiş `blind-controls.json` kullanılır.
- [Geniş çizgi deneyi](TRANSFER.md) `git show` ile yukarıdaki `prior` kaydından sabitlenmiş dosyaları okur. Her akışta 2.304 koşul, renk için 221.184 ve boş yüzey için 442.368 geçiş vardır. 2.398 kontrol değeri doğrulanır. [Yuvarlama deneyi](QUANT.md) beş adayda bu kaydı kullanır.

## 3. Statik SPIR-V ve merkez hesabı

`cost.py` için `libshaderc.so.1` ve bu kitaplıkta SPIR-V doğrulama işlevleri gerekir. Yerel kayıt Debian 13’te shaderc 2025.2 ile alındı. İlk seride okuma sayısı değiştiğinden denetim **beklendiği gibi başarısız** olmalıdır. Beklenen hata metnini, süreç kodunu ve kayıtlı ölçüleri ayrı doğrulayın.

```bash
status=0
python3 -B "$odak/cost.py" centre >"$work/cost-centre.log" 2>&1 || status=$?
test "$status" -eq 1
grep -Fx 'Static gate failed. See the recorded comparisons.' "$work/cost-centre.log"
for phase in fit grad mix; do
    python3 -B "$odak/cost.py" "$phase"
done
git diff --exit-code -- "$ev"/cost-*.json
```

İlk üç adayda eniyileme kapalıyken 173 yerine 171, eniyilenmiş kodda 674 yerine 666 görüntü okuması var. Hem temiz hem hatalı geçmiş sürümü denetlenir. Komut sayımları GPU süresi vermez. `git diff` fark bildirirse kayıtlı ve yeniden üretilmiş dosyaları inceleyin. Özellikle derleyici ile kitaplık sürümlerini karşılaştırın.

Vulkan bölümleri için Linux x86-64, C++20 destekli `g++`, Vulkan-Hpp içeren başlıklar, `libvulkan.so.1`, Vulkan 1.3 ve `maintenance4` destekli Mesa lavapipe, Khronos doğrulama katmanı, `glslangValidator` ve `spirv-val` gerekir. Tam kare tekrarı ayrıca Linux `slangc` 2026.19 kullanır. [CI kurulumunda](../../../tests/ci_vulkan218.sh) başlık sürümü `69adb3b9f65bd88e3b1794dc04dd3a9de660f13b` ve Slang arşivinin SHA-256 özeti sabittir. CI kurulum betiği sistem paketleri de kurar. Araçlar hazırsa aşağıdaki ortam ayarları yeterlidir.

```bash
export LEMMYLEVNI_VULKAN_HEADERS=${LEMMYLEVNI_VULKAN_HEADERS:-/usr/include}
export VK_DRIVER_FILES=${VK_DRIVER_FILES:-$(find /usr/share/vulkan/icd.d -name 'lvp*.json' -print -quit)}
test -f "$LEMMYLEVNI_VULKAN_HEADERS/vulkan/vulkan.hpp"
test -f "$VK_DRIVER_FILES"
export VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation
export VK_LAYER_ENABLES=VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT
command -v glslangValidator spirv-val g++
python3 -B "$odak/parity.py" --out "$ev/parity.json"
for phase in fit grad mix; do
    case "$phase" in
        fit) names=(plain level ratio localfit) ;;
        grad) names=(grad track tangent firm) ;;
        mix) names=(arc bow span impulse) ;;
    esac
    python3 -B "$odak/parity.py" --candidate "$odak/${phase}model.py" \
        --shader "$odak/${phase}shader.py" --names "${names[@]}" --out "$ev/parity_$phase.json"
done
git diff --exit-code -- "$ev"/parity*.json
```

[Merkez hesabında](PARITY.md) her aday için 1.337.976 kanal karşılaştırılır. Yuvarlama öncesi en büyük mutlak fark 0,0001 RGB8 kodunu aşmamalıdır. Toplam 20.069.640 kanalda FP16 ve ardından RGB8’e yuvarlama sonunda iki fark görülür. Bunlardan biri Plain, diğeri Firm’dedir. Yalnız grup içi hesap sınanır. Sürücü ve derleyici sürümleri de kayıtlı olduğu için farklı ortamlarda dosya farkını ayrıca inceleyin.

## 4. Sekiz Vulkan koşusunu yerelde üretme

Bu adımda ağ için iki vekil kullanılır. Ürün dosyaları değiştirilmeden Linux Slang derleyicisi seçilir. Yeni V3 gölgelendiricileri ve yerel günlükler ayrı dizinlere yazılır. İşlem GitHub Actions başlatmaz.

```bash
sha256sum -c arastirma/sade-v4/v3.sha256
export NR_RDX_DIRECT_READBACK=1
command -v slangc
python3 -I -B - "$(command -v slangc)" "$(command -v glslangValidator)" "$work" <<'PY'
import importlib.util, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location("engine", "tools/build-mochizuki-renodx.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)
build.slangc = lambda _: Path(sys.argv[1])
build.main("third_party/mochizuki", sys.argv[3]+"/v3", sys.argv[3]+"/scratch", sys.argv[2])
PY
mkdir -p "$work/local"
for phase in centre fit grad mix; do
    for edit in base alt; do
        EDIT=$edit OUT="$work/local" bash "$odak/run.sh" "$work/v3" "$phase" \
            >"$work/$phase-$edit.log" 2>&1
        test "$(wc -l < "$work/local/$phase-$edit.txt")" -eq 691
    done
done
sha256sum -c arastirma/sade-v4/v3.sha256
```

Her koşuda 240 hata enjeksiyonu, 1.056 kaydırma, 3.600 izleme, 2.880 ışık ve hareket sonrası, 480 renkli yüzey karesi kaydedilir. Toplam 8 × 8.256 = 66.048 kareye tekrarlanan kontroller dahildir. Bir komut durursa ilgili `$work/seri-vekil.log` dosyasını inceleyin. `run.sh` var olan hedefi üzerine yazmadan karşılaştırır.

Son denetimi ayrı çalıştırın. Sekiz yerel kayıt karşılık gelen CI dosyalarıyla birebir karşılaştırılır. Tek bir fark bile çıkış kodunu başarısız yapar.

```bash
(
    failed=0
    for phase in centre fit grad mix; do
        for edit in base alt; do
            file=$phase-$edit.txt
            cmp "$ev/$file" "$work/local/$file" || failed=1
        done
    done
    exit "$failed"
)
```

Arşivdeki [yerel merkez kayıtları](LOCAL.md) V3 kontrolünde uyuşmadı. Yerel değerlerle CI sonuçlarını birleştirmeyin. Ayrı [eğitilmiş ağ sorgusu](evidence/probe.txt) bu yazılımsal sürücüde gerekli özellikler bulunmadığından 77 döndürdü. Vekil ölçümleri fiziksel RX 9070 XT, gerçek NVIDIA oyun kaydı, FPS veya giriş gecikmesi için kanıt sağlamaz.
