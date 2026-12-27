# Bant serisi · Grup içi aritmetik sınaması

## Sabit girdiler

[Betik](bandparity.py) [Jointfit](evidence/parity_jointfit.json), [Tonal](evidence/parity_tonal.json) ve [Flow](evidence/parity_flow.json) kayıtlarındaki dört bankanın her birinin SHA-256 özetini doğrular. Her bankada faz başına 222.996 örnek bulunur. `slots` önceki merkez ölçümü olmadan, `measured` merkez değişimiyle, `independent_raw` bağımsız ham katkıyla, `disabled` geçmişin kullanımı kapalıyken çalışır.

Beşinci banka `dark_motion` aday karşılaştırmasından önce sabitlendi. Tohum 1243709, SHA-256 özeti `4233c09b5c5fb82dc6d2e9512291a9b4fe333f8530b67d4b1a2b7ea873ea2c63`. Başlangıç RGB değerleri 0–48 kod arasında, en büyük ve en küçük kanal arasındaki fark en az sekiz kod. (R + 2G + B) / 4 değeri 255 üzerinden 0,105’i geçmez. A = P − X ve B = Q − P iki ardışık RGB değişimidir. Her ikisinin Öklid uzunluğu en fazla altı koddur. Renk aralığından taşan girdiler baştan elendi.

8.192 ortak başlangıç ve ilk adım için üç ayrı ikinci adım üretildi. İlkinde yön bağımsız seçildi. İkincisi aynı yönde, ilk adımın 1/16 ile 15/16’sı uzunluğundadır. Üçüncüsü 100°, 120°, 150° veya 180° döner. Her yol dört kez ölçülür. Sıra nötr geçmiş, üç kodluk merkez değişimi, 1,5 kodluk kısmi değişim ve geçmişin kapatılmasıdır. Son durumda `gap` 0, 0,25, 0,5 veya 1’dir. Faz başına 98.304 örnek eklenir. Sonuç dosyasındaki `direction` ve `history` aynı örneklerin iki ayrı dökümüdür. Bu iki sayım birbirine eklenmez.

## Sınır ve tekrar

Güç 3,00 için [shader](bandshader.py) geçici dizinde üretilir. Grup içi `v4_picture` işlevi Vulkan 1.3 için derlenir, spirv-val denetiminden geçer ve [yazılım Vulkan aygıtında](parity.cpp) iki fazda çalışır. Her RGB kanalı için NumPy ve shader arasındaki mutlak farkın 255 katı **0,0001 kodu** aşmamalıdır. FP16 ve RGB8 yuvarlama farkları ayrı tutulur. Ölçüm sentetik geçmiş girdileri kullanır. Hareketli oyun görüntüsü, gerçek güven üretimi ve donanım süresi kapsam dışıdır.

Depo kökünde tek işlemciyle yeniden ölçmek için aşağıdaki komutlar kullanılabilir. [Kayıt](evidence/parity_band.json) sınır aşımı durumunda da yazılır ve betik hata koduyla çıkar. `failed_channels` dizisi sıfırdan başlayan örnek ve kanal numaralarını tutar.

```bash
source /workspace/scratch/env.sh
export LP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B arastirma/sade-v4/odak/bandparity.py
```
