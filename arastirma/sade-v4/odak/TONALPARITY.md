# Tonal · Grup içi aritmetik doğrulaması

**İlk ölçümde Vellum 57, Agate 8 kanal karşılaştırmasında 0,0001 RGB8 kodu sınırını aştı.** Timbre ve Ochre bu aritmetik sınamayı geçti. [İlk ret kaydı](evidence/parity_tonal.json) ve aday modelleri korundu.

[Betik](tonalparity.py), güç 3,00 için geçici shader’ın `v4_picture` işlevini [Jointfit sınamasının](jointparity.py) aynı ayıklayıcısıyla çıkarır. glslangValidator ile Vulkan 1.3 için derler, spirv-val ile doğrular ve [saklama tamponlu çalıştırıcıyı](parity.cpp) kullanır. Dört geçici kaynak [maliyet kaydındaki](evidence/cost-tonal.json) temiz kaynaklarla aynı SHA-256 özetine sahip. Gözlemler llvmpipe (LLVM 19.1.7) yazılım aygıtına aittir. Karmaşıklık, görüntü kalitesi, zamanlama ve fiziksel GPU davranışı değerlendirilmez.

Grup içi yol sabit, güven bilgileri ve merkez ölçümü sentetik girdidir. Tam hareket geçmişi veya grup dışı yol bu sınavda çalışmaz. [Jointfit kaydındaki](evidence/parity_jointfit.json) dört bankanın dosya özetleri birebir eşleşti. Her bankada iki fazın her biri 222.996 RGB örneği içerir. Yöntem başına 5.351.904 kanal karşılaştırması yapılır. Aynı girişler birden fazla koşulda tekrarlandığından ihlal toplamı benzersiz piksel sayısı değildir.

| Banka | Girdi |
|---|---|
| `slots` | Önceki merkez ölçümü yok. Ham katkı gerçekleşen faz farkından gelir. |
| `measured` | Merkez değişimi 0–4 kod arasında örneklenir. Ayrıca 0, 0,5, 1, 3 ve 255 kod denenir. |
| `independent_raw` | Ham katkı gerçekleşen faz farkından bağımsız, FP16’dan alınır. |
| `disabled` | Aynı girdilerle geçmiş katkısının kullanımı kapatılır. |

Merkez ölçümü her iki fazda dört yöntemin de çıktısını değiştirmeli. Geçmiş kapalıyken geçmişi ham katkıya eşitleyen nötr yol ile NumPy sonuçları birebir aynı olmalı. Eşik, yuvarlama öncesi mutlak kanal farkının 255 katına uygulanır. Sonraki FP16 ve RGB8 ayrımları ayrı tanıdır.

| Yöntem | En yüksek hata | İhlal | FP16 farklı | En az bir tarafta tam yarıda | FP16 → RGB8 farklı |
|---|---:|---:|---:|---:|---:|
| Timbre | 0,0000721961 | 0 | 163 | 82 | 0 |
| Ochre | 0,0000607967 | 0 | 107 | 44 | 0 |
| Vellum | 0,0001215935 | 57 | 172 | 69 | 8 |
| Agate | 0,0001063943 | 8 | 214 | 116 | 0 |

Vellum için banka sırasıyla 15, 14, 14 ve 14 ihlal, Agate için her bankada 2 ihlal var. Vellum’da FP16 üzerinden RGB8’e çevrilen sekiz farklı kanalın her birinde fark bir kod. Yuvarlama sonrası fark ve ilk sınır aşımı birbirinden bağımsız sayıldı.

## Hata nereden geliyor?

İki en yüksek fark, geçmiş kapalıyken de görülüyor. `disabled` bankasının sıfırıncı fazında `gap=0` iken Vellum’un 36.442 numaralı örneğinin kırmızı kanalında X beyaz, P siyah ve Q her kanalda 241/255. NumPy 0,913509070873, Vulkan 0,913509547710 üretti. Agate’in 14.914 numaralı örneğinin yeşil kanalında NumPy 0,146277606487, Vulkan 0,146277189255 üretti. İndeksler sıfırdan başlar. Tüm aşan kanal indeksleri `failed_channels` alanındadır.

NumPy üç kanalı topladıktan sonra 3’e bölüyor. GLSL’de `dot(v,vec3(1./3.))` her kanalı yuvarlanmış 1/3 ile çarpıyor. Ayrıca Relief tabanında GLSL renk ve ortalama terimlerini ikili topluyor. NumPy bunları ayrı ayrı biriken değere ekliyor. İki tepe örneğinde NumPy tarafında GLSL aritmetik sırasını taklit etmek, yukarıdaki Vulkan sonuçlarını birebir üretti. Genel etkiyi aşağıdaki ayrı karşı deney ölçer.

## İşlem sırası karşı deneyi

[Ayrı betik](tonalarithmetic.py) geçici shader’ı üç kez derledi. İlk yolda özgün SPIR-V, tepe girdileri, bütün ihlal konumları ve ölçüler ilk kayıtla birebir eşleşti. İkinci yolda yalnız Tonal terimlerinin ortalaması `((v.r+v.g)+v.b)/3.` olarak yazıldı. Üçüncü yolda bu değişime ek olarak Vellum ve Agate’in Relief tabanındaki altı terim NumPy sırasına alındı. Her terime varsa gün ışığı çarpanı önce uygulandı, ortalama sonra hesaplandı ve iki katkı sırayla eklendi. Timbre ve Ochre’nin son iki yoldaki SPIR-V özetleri aynı.

| İşlem sırası | Timbre ihlal | Ochre ihlal | Vellum ihlal | Agate ihlal | NumPy ile RGB8 farkı | Özgün Vulkan ile RGB8 farkı |
|---|---:|---:|---:|---:|---:|---:|
| Özgün | 0 | 0 | 57 | 8 | 8 | 0 |
| Yalnız ortalama | 0 | 0 | 0 | 1 | 1 | 9 |
| Ortalama ve Relief | 0 | 0 | 0 | 2 | 1 | 9 |

Son iki sütun dört adayda FP16 → RGB8 sonrası farklı kanal sayısının toplamıdır. Düzenlenen iki yolda NumPy ile kalan tek RGB8 farkı Timbre’nin bağımsız ham katkı bankasının ilk fazında görüldü. Özgün Vulkan’dan farklı dokuz kanalın sekizi Vellum’da, biri Timbre’de.

Vellum’un en yüksek hatası ortalama değişikliğiyle 0,0000911951, iki değişiklikle 0,0000759959 kod oldu. Agate’te ilk aşım örnekleri kayboldu fakat `independent_raw` bankasının sıfırıncı fazında 36.614 numaralı örneğin mavi kanalında yeni aşım oluştu. İkinci değişiklik sonrasında 6.820 numaralı örneğin mavi kanalı da sınırı aştı. Her iki karşı deneyde en büyük hata 0,0001215935 koddu. İki farklı işlem sırası da tüm sınamaları geçemedi. [Tanı kaydı](evidence/tonalarithmetic.json) yeni model kabulü için kullanılmadı.

## Tekrar

Depo kökünde aynı yerel Vulkan ortamı, Python ve NumPy ile çalıştırın. İlk komut dizisi kaydı yazdıktan sonra sınır ihlali nedeniyle sıfırdan farklı durum koduyla çıkar. İkinci betik özgün kaydın SHA-256 özetini denetler. Sonucu yalnız ayrı tanı dosyasına yazar.

```bash
source /workspace/scratch/env.sh
export LP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B arastirma/sade-v4/odak/tonalparity.py
```

```bash
python3 -B arastirma/sade-v4/odak/tonalarithmetic.py
```
