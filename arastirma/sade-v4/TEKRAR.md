# Bağımsız tekrar

Tüm komutlar dalın kökünden başlar. Temel kaynak `08e6440e1a0250d5216ef05683cd36f4d92cb896`. Araştırma betikleri, özgün kaynak ve test dosyalarını salt okunur açıp geçici klasörlerde varyant üretir. Yeni üretim ikili dosyaları, oyun, NVIDIA veya AMD model dosyaları bu dizinde yoktur.

## Sayısal kontroller

Python 3.11 veya üstü, NumPy ve Pillow ile çalışır. Kaydedilmiş Vulkan ölçümlerinin denetimi Python standart kütüphanesiyle de yapılabilir.

```bash
set -euo pipefail
lab=arastirma/sade-v4
sha256sum -c "$lab/v3.sha256"
(cd "$lab" && python3 -B -m unittest -v test_grade)
(cd "$lab/reference" && python3 -B -m unittest -v)
(cd "$lab/timing" && python3 -B -m unittest -v)
python3 -B "$lab/grade.py"
python3 -B "$lab/effects/recovery.py" | cmp - "$lab/effects/results.json"
```

[PNG ve hareketli veri](reference/README.md), [tek geçiş kalibrasyonu](projection/README.md), [piksel kuralları](local/README.md) ve [model kimliği](MODEL.md) için aynı sayfalardaki giriş dosyaları gerekir.

## Vulkan deneyi

[İş akışının](../../.github/workflows/sade-v4.yml) derleme bölümü, varsayılan ve derecelendirmeli özgün RenoDX programlarını oluşturur. Linux ortamında C++20, Vulkan başlıkları, doğrulama katmanı, Vulkan 1.3, glslangValidator ve SPIR-V Tools gerekir. Test ağları için `EDIT=base` veya `EDIT=alt` seçilir. `v3` adlı klasör ilk derlemenin tüm SPIR-V dosyalarını içermelidir.

```bash
set -euo pipefail
lab=arastirma/sade-v4
for series in lab one flash check tone input pulse area confirm; do
  for edit in base alt; do
    EDIT="$edit" bash "$lab/$series/run.sh" "$RUNNER_TEMP/v3"
  done
done
```

Yalnız C++ derlemesi için son bağımsız değişken `--compile-only` olur. Derleme tek başına çalıştırma sayılmaz. Her programın başındaki sahne üreticisi aynı eski testlerin kopyalarını kullanır. Şablonun yeri veya kaynak özeti değiştiğinde denemeler yeniden incelenir. [Eğitimli ağ kontrolü](real/REAL.md) bağımsızdır. Varsayılan test ağlarından sonuç aktarılamaz.

## Kayıtlar

| Deney | Kaynak sürümü | GitHub Actions | İki işlevin toplam işlenmiş karesi |
|---|---|---|---:|
| V3 eski testleri | 91df13ff | [51976243749](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51976243749) | Toplamın dışında |
| 1,00 koruma hatası | 8b77286b | [51976749108](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51976749108) | Toplamın dışında |
| A, B | d1fc706b | [51977395435](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51977395435) | 9.120 |
| Doğrudan tek geçiş | b93eca0f | [51977819645](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51977819645) | 6.432 |
| C, D | b3e32eca | [51978213831](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51978213831) | 12.768 |
| C, E | ae7ead4c | [51978922045](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51978922045) | 3.840 |
| F, G | 036373ba | [51979092792](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51979092792) | 12.768 |
| H, I | f2cdc81c | [51979391245](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51979391245) | 5.376 |
| Işık açıkken F, G | dcaab97d | [51979912446](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51979912446) | 8.640 |
| J, K | ecc65c00 | [51980135841](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51980135841) | 6.912 |
| J bağımsız doğrulama | 76308f2b | [51980992566](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51980992566) | 3.072 |
| Toplam | | | **68.928** |

V3'ün ilk bağımsız taraması yaklaşık 14 dakika sürdü. 704 × 400 ve 1472 × 480 dahil mevcut kontroller geçti. B'nin ilk denemesi korunması gereken 1,00'ı değiştirdiği için durdu. B'nin koşulu düzeltildi, kilit gevşetilmedi. Diğer işler araştırma denemeleridir. Başarılı çalışmaları adayın kabul edildiğini göstermez. [Sayısal kayıtların tanımları](evidence/README.md) ölçüm kısıtlarını belgeler.

Dal üzerindeki ayrı deneme iş akışları tekrar için tek bir seçimli akışta birleştirildi. Yalnız bu araştırma dalında ve ilgili deney dosyaları değişince çalışır. Eğitimli ağın yetenek denetimi ayrıdır. İlk sekiz seri ayrı çalıştı. J'nin bağımsız doğrulaması birleştirilmiş akışla çalıştırıldı. Birleştirilmiş akışın YAML, kabuk sözdizimi ve 512 bağımlılık birleşimi yerelde denetlendi.
