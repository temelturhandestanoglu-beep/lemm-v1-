# Bant serisi · Grup içi aritmetik sınaması

**Ellipse 12 kanal karşılaştırmasında 0,0001 kodluk sınırı aştı.** Dört ortak bankada aynı gri girdi üç kanalda da hata verdi. Diğer üç aday bu sınırın içinde kaldı. Koyu renkli ek bankada dört aday için de sınır aşımı ve RGB8 farkı sıfırdı. Bu sonuç ilk dört bankadaki aşımı kaldırmaz.

Her aday için dört ortak bankada 5.351.904, yeni bankada 589.824 kanal karşılaştırıldı. Aşağıdaki FP16 ve RGB8 sütunları beş bankanın toplamıdır.

| Yöntem | Ortak en yüksek hata | Ek en yüksek hata | İhlal | FP16 farkı | FP16 → RGB8 farkı |
|---|---:|---:|---:|---:|---:|
| Sector | 0,0000607967 | 0,0000037998 | 0 | 99 | 1 |
| Canal | 0,0000455976 | 0,0000037998 | 0 | 115 | 0 |
| Ellipse | 0,0001215935 | 0,0000037998 | 12 | 124 | 4 |
| Quartz | 0,0000759959 | 0,0000037998 | 0 | 170 | 2 |

Ellipse için ihlaller ikinci fazdaki 72.558 numaralı örnekte oluştu. Her kanalda X, P ve Q sırasıyla 60, 18 ve 241 kod, `gap=0,25`. Geçmiş kapalıyken de NumPy 0,950434207916 ve Vulkan 0,950433731079 üretti. Aynı örneğin dört kez ölçülmesi nedeniyle 12 ihlal tek bir RGB üçlüsüne aittir. RGB8 farklarının en büyüğü bir koddur. Yuvarlama farkı ve ham eşik aşımı ayrı sayaçlardır.

Kaynaklar 8b0e8a86 sürümüyle, dört temiz shader [maliyet kaydındaki](evidence/cost-band.json) özetlerle eşleşti. NumPy 2.3.5 ve llvmpipe (LLVM 19.1.7) kullanıldı.

## Ellipse aşımının yeri

[Ek tanı](bandprecision.py) yalnız ikinci fazın `disabled` bankasındaki aynı gri örneği inceler. Girdilerin FP32 değerleri korunur. Aynı katsayılarla FP64, NumPy FP32 ve iki farklı FP32 toplama düzeni hesaplanır. Geçici Vulkan çekirdeğinde 24 çağrı aynı girdiyi işler. Her biri 22 terim çiftinden birini veya son aşamalardan birini ayrıca yazar. 24 çıkışın da üç kanalı ilk ret kaydındaki shader değerine birebir eşit çıktı. [Ara değerler](evidence/precision_band.json) her terim için sinyali, kanal ortalamasını ve biriken tonu verir.

| Hesap | Son ton | Çıkış Y | FP64’e göre fark, kod |
|---|---:|---:|---:|
| FP64 | −0,099469545 | 0,950433876839 | 0 |
| NumPy FP32 | −0,099469073 | 0,950434207916 | +0,000084425 |
| 44 birleşik çarpma ve toplama, FP32 | −0,099469073 | 0,950434207916 | +0,000084425 |
| Terimler ikişer toplanınca, FP32 | −0,099469528 | 0,950433850288 | −0,000006770 |
| Geçici Vulkan ölçümü | −0,099469706 | 0,950433731079 | −0,000037169 |

S = Q − X, T = (Q − P) − (P − X). İlk iki çiftten sonra NumPy ve Vulkan’ın birikimleri eşit. İlk ayrışma `bend*S` çiftinde görülüyor. Burada `bend`, S ve T’nin iç çarpımının iki vektörün kare uzunlukları toplamına küçük bir sabit eklenerek bölünmesiyle bulunur. NumPy eksi Vulkan farkı 2,38419 × 10⁻⁷’ye çıkıyor. Aynı paydada T’nin kare uzunluğunu kullanan `noise*S` ve `noise*T` çiftleri sonunda fark 5,96046 × 10⁻⁷’ye, tüm çiftlerden sonra 6,33299 × 10⁻⁷’ye ulaşıyor. Bu ara kayıt, derleyicinin hangi tekil makine komutunu kullandığını göstermez.

**Çıkış sınırlayıcısı devreye girmedi.** Geçmiş kapalı. `gap=0,25` ile karıştırılan açık ton katkısı iki FP32 yolunda da 0,31725490. Sınırlama öncesi ve sonrası artış NumPy’de 0,0053361803 ve Vulkan’da 0,0053357035 olarak aynı kaldı. İkisi de kullanılabilir 0,0525490 payının altında. Y sonrasında kalan fark 0,0001215935 kod.

Sonraki deneyde her sinyalin ağırlıklı RGB ve ağırlıklı ortalama katkılarını önce kendi içinde toplayıp 22 sonucu aynı sırada biriktirmek sınanabilir. Burada yalnız NumPy tarafında bu işlem sırası denendi. Her terimi tek yuvarlamalı `fmaf` ile biriktirmek tek başına son çıktıyı değiştirmedi. Bu tek noktadan genelleme yapılamaz. Asıl yöntem ve ret kaydı değişmedi.

## Sabit girdiler

[Betik](bandparity.py) [Jointfit](evidence/parity_jointfit.json), [Tonal](evidence/parity_tonal.json) ve [Flow](evidence/parity_flow.json) kayıtlarındaki dört bankanın her birinin SHA-256 özetini doğrular. Her bankada faz başına 222.996 örnek bulunur. `slots` önceki merkez ölçümü olmadan, `measured` merkez değişimiyle, `independent_raw` bağımsız ham katkıyla, `disabled` geçmişin kullanımı kapalıyken çalışır.

Beşinci banka `dark_motion` aday karşılaştırmasından önce sabitlendi. Tohum 1243709, SHA-256 özeti `4233c09b5c5fb82dc6d2e9512291a9b4fe333f8530b67d4b1a2b7ea873ea2c63`. Başlangıç RGB değerleri 0–48 kod arasında, en büyük ve en küçük kanal arasındaki fark en az sekiz kod. (R + 2G + B) / (4 × 255) değeri 0,105’i geçmez. A = P − X ve B = Q − P iki ardışık RGB değişimidir. Her ikisinin Öklid uzunluğu en fazla altı koddur. Renk aralığından taşan girdiler baştan elendi.

8.192 ortak başlangıç ve ilk adım için üç ayrı ikinci adım üretildi. İlkinde yön bağımsız seçildi. İkincisi aynı yönde, ilk adımın 1/16 ile 15/16’sı uzunluğundadır. Üçüncüsü 100°, 120°, 150° veya 180° döner. Her yol dört kez ölçülür. Sıra nötr geçmiş, üç kodluk merkez değişimi, 1,5 kodluk kısmi değişim ve geçmişin kapatılmasıdır. Son durumda `gap` 0, 0,25, 0,5 veya 1’dir. Faz başına 98.304 örnek eklenir. Sonuç dosyasındaki `direction` ve `history` aynı örneklerin iki ayrı dökümüdür. Bu iki sayım birbirine eklenmez.

## Sınır ve tekrar

Güç 3,00 için [shader](bandshader.py) geçici dizinde üretilir. Grup içi `v4_picture` işlevi Vulkan 1.3 için derlenir, spirv-val denetiminden geçer ve [yazılım Vulkan aygıtında](parity.cpp) iki fazda çalışır. Her RGB kanalı için NumPy ve shader arasındaki mutlak farkın 255 katı **0,0001 kodu** aşmamalıdır. FP16 ve RGB8 yuvarlama farkları ayrı tutulur. Ölçüm sentetik geçmiş girdileri kullanır. Hareketli oyun görüntüsü, gerçek güven üretimi ve donanım süresi kapsam dışıdır.

Depo kökünde tek işlemciyle yeniden ölçmek için aşağıdaki komutlar kullanılabilir. [Kayıt](evidence/parity_band.json) sınır aşımı durumunda da yazılır ve betik hata koduyla çıkar. `failed_channels` dizisi sıfırdan başlayan örnek ve kanal numaralarını tutar.

```bash
source /workspace/scratch/env.sh
export LP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B arastirma/sade-v4/odak/bandparity.py
```

Ek tanıyı ilk komuttan ayrı çalıştırın. İlk ölçümün kayıtlı dosya özeti korunmalıdır.

```bash
source /workspace/scratch/env.sh
python3 -B arastirma/sade-v4/odak/bandprecision.py
```
