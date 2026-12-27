# GitHub ile yerel Vulkan arasındaki 57 satırın kaynağı

**Aynı işlemcide aynı yürütülebilir dosya ve aynı SPIR-V ile Mesa 25.2.8 ve LLVM 20.1.2 birlikte kullanıldığında GitHub ile 192 satırın tamamı eşleşti.** Önceki Mesa 25.0.7 ve LLVM 19.1.7 ile iki yerel koşu kendi aralarında aynıydı. Bunların GitHub ile karşılaştırmasında 57 satır farklıydı. Yeni karşılaştırma eşiği değiştirmiyor. [İlk ret](FITRETURN.md) ve [57 farkın tamamı](evidence/returnaudit.json) korunuyor.

| Ağ | Eski yerel ↔ GitHub | Birinci ↔ ikinci yerel | Ek koşu ↔ GitHub | İlk  farkların V3 / Larch dağılımı |
|---|---:|---:|---:|---:|
| base | 24 / 96 | 0 / 96 | 0 / 96 | 8 / 16 |
| alt | 33 / 96 | 0 / 96 | 0 / 96 | 12 / 21 |

## Ayrım nasıl yapıldı?

1. [GitHub koşusunun](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52055451425) [base](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52055451425/job/160956092645) ve [alt](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52055451425/job/160956092899) işlerinden ortam ve paket satırları ile rapor dosyalarının SHA-256 özetleri alındı. [Kayıttaki](evidence/lavastudy.json) `github` alanı ilgili günlük satırlarını zamanlarıyla korur. İki ayrı [ölçüm](evidence/grove-base.txt) [dosyasının](evidence/grove-alt.txt) özetleri GitHub ile aynı.
2. [İkinci yerel koşunun](returnreplay.py) arşiv okuyucusu 176 AAGE ve AROW satırı almıştı. Aynı koşunun ham günlüklerinde düz ve renkli yüzey için 16 RROW satırı da var. İkinci koşunun bu satırları da ilk yerel kayıtla birebir eşleşti. Bu adım yeni bir ölçüm gerektirmedi. Önceki 57 farkın üçü bu RROW satırlarında.
3. GitHub’daki [iş akışını](../../../.github/workflows/sade-v4-odak.yml) izleyerek aynı kaynakları geçici alanda Ubuntu glslang ve sabit Slang ile yeniden derledik. 42 V3, 2 Larch ve 2 vekil ağ modülünün tamamı SPIR-V doğrulamasından geçti ve önceki yerel ikililerle SHA-256 düzeyinde eşleşti. GitHub’daki iş kendi SPIR-V özetlerini yayımlamadı. Bu 46 eşleşme iki **yerel derleme** arasındadır.
4. İkinci yerel koşunun daha önce derlenmiş `repeat` programını ve ilk yerel çalışmanın V3, Larch ve iki ağ SPIR-V dosyalarını değiştirmeden kullandık. Yalnız bu sürece geçici Ubuntu lavapipe sürücüsünü ve onun bağımlı olduğu LLVM’yi verdik. Aynı yerel Vulkan yükleyicisi ve doğrulama katmanı kaldı. İki ağ × 22 koşul × 2 yöntem × olay ve eş × 12 kare = **2.112 ek yerel kare**. Ağ girdileri, sıfırlamalar, oyun rengi ve sürüm denetimleri açıktı.
5. Her satır türü, yüzey, olay ve yöntem ile eşlendi. Sayısal alanlar metin olarak birebir karşılaştırıldı. Ölçüm başlıkları, hız günlükleri ve sıra bu 192 sayısına dahil edilmedi. Önceki 57 farklı satırın tamamı GitHub’daki değerleri aldı, eşleşen 135 satırın hiçbiri bozulmadı.

## Ortamlar

| Bileşen | GitHub günlükleri | Eski yerel ortam | Yeni yerel çalıştırma |
|---|---|---|---|
| İşletim sistemi | Ubuntu 24.04, imaj 20261129.29.1 | Debian 13 | Debian 13 |
| Vulkan cihazı | llvmpipe, Vulkan 1.4, 256 bit | aynı | aynı |
| Mesa | 25.2.8-0ubuntu0.24.04.5 | 25.0.7-2+deb13u1 | 25.2.8-0ubuntu0.24.04.5 |
| LLVM cihaz satırı | 20.1.2 | 19.1.7 | 20.1.2 |
| libvulkan1 | 1.3.275.0-1build1 | 1.4.309.0-1 | 1.4.309.0-1 |
| Doğrulama katmanı | 1.3.275.0-1 | 1.4.309.0-1 | 1.4.309.0-1 |
| glslang-tools paketi | 15.1.0-2~ubuntu0.24.04.2 | 15.1.0+1.4.309.0-1 | Önceki SPIR-V |
| spirv-tools | 2025.1~rc1-1~ubuntu0.24.04.2 | 2025.1~rc1-1 | Önceki SPIR-V |

Yerel glslang kendi sürümünü 15.2.0, Ubuntu aracı 15.1.0 olarak bildiriyor. Slang 2026.19 arşiv özeti [CI betiğiyle](../../../tests/ci_vulkan218.sh) aynı. Yerel işlemci Intel Xeon Platinum 8573C. SSE4.1, AVX2, F16C, FMA, AVX-512F ve AVX-512 FP16 görünür durumdaydı. GitHub günlüğü işlemci modelini ve komut kümesini bildirmiyor. Cihaz adındaki 256 bit derleyicinin vektör genişliğini bildirir. İşlemcilerin aynı olduğu anlamına gelmez.

Bu karşı deney, bu veri ve çalıştırmada yerel lavapipe ile LLVM ikilisinin değiştirilmesinin eşleşme için yeterli olduğunu gösteriyor. Ayrı ayrı Mesa veya LLVM sürümüne, belirli bir kayan nokta komutuna ya da tek bir görüntüleme geçişine neden atamıyor. Diğer 19. seri satırları, 20. seri müdahaleleri ve fiziksel GPU bu karşılaştırmanın dışında.

## Tekrar

Salt kayıt denetimi için Odak dizininde çalıştırın.

```sh
python3 -B lavastudy.py
python3 -B test_lavastudy.py
```

Ek koşu için bu çalışma alanında saklanan ilk ve ikinci geçici çalışma dizinleri, V3 ikilileri ve yerel Vulkan araçları gerekir. [Betikte](lavastudy.py) yolları `FIRST`, `SECOND`, `BASE` ve `WORK` gösterir. Ubuntu ikilileri resmi Noble Updates dizinindeki `main` ve `universe` amd64 Packages indekslerinden alındı. Dosyalar SHA-256 ile doğrulanıp kullanıcının çalışma alanına açıldı. Sistem paketi kurulmadı. Aşağıdaki ilk blok yalnız çalışma alanındaki geçici kopyalar eksikse gerekir.

```bash
source /workspace/scratch/env.sh
taskset -c 3 python3 -B - <<'PY'
import subprocess
from lavastudy import PACKAGES,WORK,Path,sha
WORK.mkdir(exist_ok=True)
for relative,digest in PACKAGES.items():
    dest=WORK/Path(relative).name
    if not dest.exists():
        subprocess.run(['curl','-fsSL','https://archive.ubuntu.com/ubuntu/'+relative,'-o',dest],check=True)
    assert sha(dest)==digest
    subprocess.run(['dpkg-deb','--extract',dest,WORK/'root'],check=True)
PY
```

`--rerun` önce yeniden derlemeyi karşılaştırmak üzere hazırlar. Vulkan çalıştırması kilitli yerel ikilileri kullanır. Çıktı geçici günlükleri ve yalnız bu ek tanının JSON dosyasını yeniler. `--collect` ölçümü çalıştırmadan mevcut geçici günlüklerden kaydı tekrar oluşturur.

```bash
source /workspace/scratch/env.sh
taskset -c 3 python3 -B lavastudy.py --rerun
taskset -c 3 python3 -B test_lavastudy.py
```
