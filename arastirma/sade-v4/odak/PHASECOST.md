# Tam SPIR-V modülünün statik maliyeti

[Sayım](phasecost.py), [önceki ölçümle](WEIGHTSTATS.md) aynı `libshaderc.so.1`, `LEMMY_SADE`, Vulkan 1.3 ve SPIR-V 1.6 ayarlarında her kaynağı yeniden derledi. `base` iyileştirme düzeyi 0, `perf` düzey 2. İki derleme de SPIR-V doğrulamasından geçti. [Kayıtta](evidence/phasecost.json) giriş ve açılmış kaynak SHA-256 değerleri, başlık dosyaları, arayüzler, derlenmiş modül özetleri ve her denetimden farklar var.

## Düzey 2 sonuçları

| Yöntem | Matematik | V3 farkı | Variance farkı | Görüntü okuma | Yazma | Bariyer | Koşullu dal |
|---|---:|---:|---:|---:|---:|---:|---:|
| V3 | 10.754 | 0 | −438 | 674 | 131 | 15 | 1.771 |
| Plum | 11.161 | +407 | −31 | 674 | 131 | 15 | 1.787 |
| Variance | 11.192 | +438 | 0 | 674 | 131 | 15 | 1.788 |
| Bridge | 11.943 | +1.189 | +751 | 674 | 131 | 15 | 1.898 |
| Constant | 11.183 | +429 | −9 | 674 | 131 | 15 | 1.788 |
| Curve | 11.940 | +1.186 | +748 | 674 | 131 | 15 | 1.896 |
| Odds | 11.946 | +1.192 | +754 | 674 | 131 | 15 | 1.896 |
| Residual | 11.188 | +434 | −4 | 674 | 131 | 15 | 1.788 |

Matematik sayacı [shadercheck.py](../koruma/shadercheck.py) içindeki FAdd, FMul, FSub, Dot, FDiv, VectorTimesScalar ve ExtInst komutlarını toplar. Her komut bir kez sayılır. Tüm aşamalar ve dallar dahil olduğu için bu sayı piksel başına yürütülen işlem, süre veya FPS vermez. Görüntü erişimi sayacı grup belleği okumalarını kapsamaz.

## Kullanım

Odak dizininde proje ortamıyla çalıştırın. Her giriş dizininde `record.json` ve yöntem başına `v.comp`, `renodx_il_sade.spv`, `renodx_il_sade_ga.spv` olmalı. Bu iki yakalama modülünün özeti kayıtla eşleştirilir. Maliyet için düz kaynak aynı başlıklarla ayrıca derlenir. Kalite kareleri okunmaz.

```bash
source /workspace/scratch/env.sh
taskset -c 1 python3 -B phasecost.py --out phasecost /workspace/scratch/weight24 /workspace/scratch/transfer25
taskset -c 1 python3 -B phasecost.py --check --out phasecost
taskset -c 1 python3 -B test_phasecost.py
```

Yeni ölçümde `--out` için farklı bir dosya adı seçin. Sonuç otomatik olarak `evidence` dizinine yazılır. Bir veya daha fazla yakalama verilebilir. En az birinde Plum bulunmalı. Variance sağlanmazsa sabit Plum’dan [aynı denklemle](pairweight.py) üretilir. V3 [ürün kaynağından](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp) salt okunur alınır. Üç denetimin iki düzeyde de modül özeti ve sayıları önceki [Orchard](evidence/cost-orchard.json) ve [gözlem ağırlığı](evidence/responsecost.json) kayıtlarına uymalıdır. Aynı adla iki farklı kaynak veya farklı içerikli mevcut çıktı kabul edilmez.

`--check` tek başına kaydedilen kaynak bağlantılarını, denetimleri, arayüz düzenini ve maliyet farklarını denetler. Aynı yakalama dizinlerini de verirseniz tüm derlemeleri yeniden yapar ve kaydın tamamını karşılaştırır.
