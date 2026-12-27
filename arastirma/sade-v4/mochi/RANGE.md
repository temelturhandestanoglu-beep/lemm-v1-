# Özel lavapipe sürücüsünde tampon ve paylaşımlı bellek denetimi

Bu bağımsız kontrol, sürücünün ilan ettiği sınırları aşmadan gerçek Vulkan hesaplama komutlarının hangi adresleri okuyup yazabildiğini sınar. [Ana program](range_probe.cpp) yalnız `wavecheck.environment` tarafından oluşturulan özel ICD kaydını, tek aygıtı ve CPU türünde Mesa llvmpipe sürücüsünü kabul eder. Sistem sürücüsünü ayarlamaz. Khronos doğrulama katmanı ve eşzamanlama denetimi programın içinde açıkça istenir.

## Ölçüm

Her tampon sıfır tanımlayıcı ofseti ve `VK_WHOLE_SIZE` ile bağlanır. [Hesaplama kodu](range_probe.comp) çalışma anındaki `word.length()` değeri beklenenden farklıysa hiçbir sonuç yazmaz. Her iki uçta tamponun dışında en az 65.536 baytlık koruma alanı vardır. Tampondan önceki baytlar `a5`, sonrakiler `5a` olmalıdır.

| Bayt | 32 bit sözcük | İş grupları | İşlem |
|---:|---:|---:|---|
| 307.555.232 | 76.888.808 | 1.024 × 587 | Her sözcüğü oku, değiştir, geri yaz |
| 233.112.480 | 58.278.120 | 1.024 × 445 | Aynı tam tarama |
| 524.288 | 131.072 | 8 × 1 | Her grupta 64 KiB paylaşımlı bellek |

Ana program `i` konumuna `(i × 0x9e3779b1 + 0x23142abd) mod 2³¹` yazar. Tek çarpan bu aralıkta birebir bir eşleme verir. Doğrudan tarama her değere `0xd5a6c3b9` ile XOR uygular. Sonucun en yüksek biti daima birdir. Hiç yazılmamış bir sözcük, beklenen değerle eşleşemez. Fazla çağrılar sınır testiyle elenir. İlk ve son sözcükle 128 ve 256 MiB sınırlarının önceki, tam ve sonraki sözcükleri ayrıca yazdırılır. İkinci tampon 256 MiB sınırına ulaşmaz.

Ayrı işlem hattında 128 iş parçacığı 16.384 adet 32 bit sözcüğün tamamını grup belleğine yükler. Grup bariyerinden sonra her hedef kendi grubunda 129 konum ilerideki değeri dairesel olarak alır ve `0xf13579bd` ile XOR yapar. Bu hareket bir satır ve bir şerit ilerler, tüm sözcükleri başka bir iş parçacığına taşır. Her grup farklı başlangıç verisi alır. Ana program iki taramayı ve paylaşımlı bellek sonucunu tüm sözcüklerde hesaplar.

## Derleme

Bu dizinden, Bash ve Vulkan SDK ortamıyla yalnız depo dışındaki özel klasöre yazılır. SPIR-V 1.5, Vulkan 1.3 ana programıyla kullanılabilir.

```bash
set -eu
umask 077
source /workspace/scratch/env.sh
D=/workspace/scratch/mochi40/range
mkdir -p "$D"
export TMPDIR="$D"
for k in direct shared; do
    opts=()
    if [ "$k" = shared ]; then opts=(-DSHARED_PROBE=1); fi
    taskset -c 0 glslangValidator --target-env vulkan1.2 "${opts[@]}" --vn "probe_$k" -o "$D/$k.h" range_probe.comp
    taskset -c 0 glslangValidator --target-env vulkan1.2 "${opts[@]}" -o "$D/$k.spv" range_probe.comp
    taskset -c 0 spirv-val --target-env vulkan1.2 "$D/$k.spv"
done
taskset -c 0 g++ -std=c++20 -O2 -Wall -Wextra -Werror -Wno-missing-field-initializers \
    -I"$D" range_probe.cpp -l:libvulkan.so.1 -o "$D/range_probe"
sha256sum "$D/"{direct.spv,shared.spv,range_probe}
```

## Sonuç ve yeniden yürütme

[İki koşunun ortak çıktısı](evidence/range40.txt) 135.298.000 sözcüğün tamamında eşleşme ve sağlam koruma alanları gösterdi. Çıkışlar sıfır ve iki metin bayt düzeyinde aynı. [Özel sürücü](evidence/wave40b.json) ile eşzamanlama doğrulaması açık. Yürütülebilir denetleyici SHA-256 özeti `1b7be3869ec049f7317f3d5b3d2f665b86748e698c3e019d646d0cd10cdadbcf`.

Özel kitaplık SHA-256 değerini derleme kaydından bağımsız olarak alın. Aşağıdaki örnek boş bir kayıt dizini kullanır. İki çevre değişkeniyle yinelenen katman seçimi kaldırılır. Program doğrulama katmanını ve eşzamanlama özelliğini Vulkan oluşturma çağrısında etkinleştirir.

```bash
taskset -c 0 python3 -B - <<'PY'
import os, subprocess
from pathlib import Path
import wavecheck as w
lab = Path('/workspace/scratch/mochi40')
so = lab / 'large' / w.DRIVER
pin = os.environ['PRIVATE_LVP_SHA256']
w.require(w.sha(so) == pin, 'wrong private driver')
out = lab / 'range' / ('run-' + pin[:16])
out.mkdir(mode=0o700)
env = w.environment(lab, so, out)
for key in ('VK_INSTANCE_LAYERS', 'VK_LAYER_ENABLES'):
    env.pop(key, None)
env.update(TMPDIR=str(out), XDG_RUNTIME_DIR=str(out), LP_NUM_THREADS='2')
with (out / 'probe.log').open('xb') as log:
    p = subprocess.run([lab/'range/range_probe'], env=env, stdout=log, stderr=subprocess.STDOUT)
text = (out / 'probe.log').read_text()
print(text)
w.require(p.returncode == 0 and text.splitlines()[-1] ==
          'PASS range_probe validation_errors=0 validation_warnings=0', 'probe failed')
w.require(w.sha(so) == pin, 'driver changed')
PY
```

Üç satırda da `mismatch=0 guard_bad=0`, sıfır çıkış kodu ve doğrulama hatası veya doğrulama uyarısı bulunmayan son satır gerekir. İstenen sınır sürücüde ilan edilmemişse desteklenmeyen işlem çalıştırılmaz ve kontrol başarısız olur. Başarılı bir ölçüm yalnız bu üç düzeni kapsar. Tüm 512 MiB aralığı, Mochizuki ağının doğruluğu ve fiziksel GPU performansı bu deneyin kapsamı dışındadır.
