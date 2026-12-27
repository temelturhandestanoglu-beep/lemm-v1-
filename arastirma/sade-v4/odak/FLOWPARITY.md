# Flow · NumPy ve Vulkan aritmetik karşılaştırması

**Dört aday da dört bankanın iki fazında 0,0001 kodluk hata sınırının altında kaldı.** 21.407.616 kanal karşılaştırmasında en yüksek mutlak fark 0,0000607967 koddu. FP16 dönüşümünde 476 kanal farklı çıktı. Bunların 286’sında en az bir tarafta değer iki komşu FP16 sayısının tam ortasındaydı. RGB8’e dönüşümden sonra fark kalmadı.

| Aday | En yüksek hata | Sınır aşımı | FP16 farklı | Tam ortada ve farklı | RGB8 farklı |
|---|---:|---:|---:|---:|---:|
| Drift | 0,0000493973 | 0 | 98 | 46 | 0 |
| Traverse | 0,0000607967 | 0 | 140 | 82 | 0 |
| Axial | 0,0000607967 | 0 | 127 | 79 | 0 |
| Margin | 0,0000455976 | 0 | 111 | 79 | 0 |

## Kapsam ve tekrar

[Ölçüm betiği](flowparity.py) güç 3,00 için her adayın temiz kaynağından `v4_picture` hesabını ayırır. glslangValidator ile derlenen ve spirv-val ile denetlenen çekirdek, yazılım Vulkan aygıtında saklama tamponları ile çalıştırılır. Grup içi yol sabittir. Hareket geçmişi, merkez ölçümü ve güven bilgileri sentetiktir. Bu sınama oyun görüntüsünü, tam Vulkan hattını veya donanım süresini ölçmez.

8b1b199 sürümündeki model ve shader NumPy 2.3.5, glslang 15.2.0 ve llvmpipe (LLVM 19.1.7) ile sınandı. Kayıtta `shader` Flow üreticisine, `shader_parent` ortak üst kaynağa aittir. Dört bankanın SHA-256 özetleri hem [Jointfit](evidence/parity_jointfit.json) hem [Tonal](evidence/parity_tonal.json) ile aynı olmalı. `slots` önceki merkez ölçümü olmadan, `measured` merkez değişimiyle, `independent_raw` bağımsız ham katkıyla, `disabled` ise geçmiş kullanımı kapalıyken çalışır. Her bankada iki fazın her biri 222.996 RGB örneği içerir. Yöntem başına 5.351.904 kanal karşılaştırılır. Aynı örnek birden fazla bankada yer alabilir.

Merkez ölçümü iki fazda da her yöntemin sonucunu değiştirmelidir. Geçmiş kapatıldığında NumPy çıktısı, geçmiş katkısını güncel ham katkıya eşitleyen nötr hesapla birebir eşleşmelidir. Yuvarlamadan önceki mutlak kanal farkının 255 katına **0,0001 kod** sınırı uygulanır. FP16 ve ardından RGB8 dönüşümleri ayrıca sayılır.

Depo kökünde yerel Vulkan ortamıyla aşağıdaki komutları çalıştırın. Betik Linux’ta tek mantıksal işlemci kullanır. Başarılı derleme ve ölçümden sonra [sonuç dosyasını](evidence/parity_flow.json) yazar. Sınır aşımı olursa kayıt korunur ve betik hata koduyla çıkar.

```bash
source /workspace/scratch/env.sh
export LP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B arastirma/sade-v4/odak/flowparity.py
```
