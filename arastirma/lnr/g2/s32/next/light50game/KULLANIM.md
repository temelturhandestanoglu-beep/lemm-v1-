# R50 ve lamba müdahalesi

Bu açık geliştirme deneyi aynı kamera ve fizik anında üç farklı ölçerin çıktısını karşılaştırır. Kurulu özgün kaynaklardan geçici, sessiz ve çevrimdışı Neverball derlendi. R50 özel Xvfb üzerinde Mesa llvmpipe ile canlı çalıştı. Linux yazılım çizim yolu kullanıldı. İlk denemede kısıtlı ortam özel Xvfb açamadı. Veri alınmadan sonlandı. Aynı betik özel ekran izniyle yeniden çalıştırıldı. Ortak ölçüm kilidi kullanıldı. Mevcut oyun profili ve önbellekler değiştirilmedi.

GL_LIGHT1 kapalı durumdaki 320×180 X girdi olarak alındı. N aynı boyutta iki lambalı hedef. L tek, T iki lambayla 640×360 yeniden çizilip doğrusal RGB'de 2×2 ortalama alınan görüntülerdir. Rota 2 sırasında easy, fence ve maze bölümlerinin 18, 34 ve 52. oyun kareleri eşlendi. Bağımsız CPU denetiminde R42, R49, R50, S32 ve G32 aynı X'i aldı. İkinci CPU kopyasında 32×32 noktanın renksel özetini kullanan ölçerin ham ve sınırlanmış çıktısı okundu. Sıfır film kolunu, bir doğrudan kolu seçer. Ara değerler iki kolu karıştırır.

## Ölçer kararları

| Bölüm | Kare | R42 ham | R49 ham | R50 ham | R50 sınırlı | R50 CPU − R42 T hatası |
|---|---:|---:|---:|---:|---:|---:|
| easy | 18 | -1,708144 | -1,435872 | -1,073146 | 0,000000 | 0,00000000 |
| easy | 34 | -1,134754 | -0,841986 | -0,483459 | 0,000000 | 0,00000000 |
| easy | 52 | -1,271317 | -0,963653 | -0,548929 | 0,000000 | 0,00000000 |
| fence | 18 | -1,156956 | -0,881380 | -0,535075 | 0,000000 | 0,00000000 |
| fence | 34 | -0,511644 | -0,211149 | 0,227132 | 0,227132 | 0,00360371 |
| fence | 52 | -0,373520 | -0,054374 | 0,376201 | 0,376201 | 0,00635191 |
| maze | 18 | -1,339670 | -1,584824 | -1,157472 | 0,000000 | 0,00000000 |
| maze | 34 | -1,120250 | -1,304257 | -0,853147 | 0,000000 | 0,00000000 |
| maze | 52 | -1,235744 | -1,455268 | -1,090812 | 0,000000 | 0,00000000 |

## Doğrusal RGB ortalama mutlak hataları

| Çıktı | N | T | L | Işık değişimi | İç bölge T | Etkisiz bölge T |
|---|---:|---:|---:|---:|---:|---:|
| X | 0,01727706 | 0,02067395 | 0,00510862 | 0,01731782 | 0,02709444 | 0,00321561 |
| S32 | 0,03551363 | 0,03733386 | 0,02911027 | 0,03542000 | 0,02363085 | 0,04247265 |
| G32 | 0,01707626 | 0,01997782 | 0,00863067 | 0,01707867 | 0,02474294 | 0,00443939 |
| R42 | 0,01623490 | 0,01955477 | 0,00708628 | 0,01626792 | 0,02465587 | 0,00341921 |
| R49 | 0,01623490 | 0,01955477 | 0,00708628 | 0,01626792 | 0,02465587 | 0,00341921 |
| R50 CPU | 0,01756042 | 0,02066095 | 0,00818160 | 0,01756599 | 0,02479597 | 0,00630003 |
| R50 canlı | 0,01756045 | 0,02066098 | 0,00818162 | 0,01756601 | 0,02479597 | 0,00630011 |

R42 ile R49 her girdide yalnız ortak film uzmanını kullandı. FP32 ve RGB8 CPU çıktıları 9/9 aynı. R50 iki Fence anında doğrudan uzmanı kısmen karışıma aldı. Bu iki müdahalede T hatası sırasıyla 0,003604 ve 0,006352 arttı. Kalan yedi girdide üç CPU çıktısı aynı. İki uzman için de ağırlık özetleri üç modelde eşleşti. Etkisiz bölgedeki T hatası R42'ye göre belirgin arttı. Canlı R50'de T ile X arasındaki hata farkı yalnız −0,000013. N ve L için X'in hatası daha düşük. Bu örnekler R50'yi oyunda ilerletmek için gerekçe sunmuyor.

Işık değişimi hatası çıktı−X ile T−L arasındaki ortalama mutlak farktır. İç bölgede en büyük kanal farkıyla |T−L| ≥ 0,01, |L−X| ≤ 0,01 ve |T−N| ≤ 0,01 koşulları birlikte aranır. Etkisiz bölgede X=N ve T=L. Her bölümün üç karesi ve üç bölüm eşit ağırlık taşır. Dokuz anda X/D/E/B ile T/U tam RGBA eşliği sağlandı. Gözlem eklenen ve eklenmeyen C++ uygulamaları 27 karşılaştırmanın tamamında FP32 çıktıda bayt eşliği verdi. R50 CPU ve canlı arasında 1.555.200 RGB8 bileşeninin dokuzunda bir kod fark bulundu.

## Tekrarlama

G2 kökünde, önceden hazırlanmış yerel çevrimdışı SDK ve Xvfb çalıştırabilen Linux ortamında aşağıdaki komutlar kullanılır. Ağırlıklar `s32/next/models/` içindedir. S32 ve G32 için önceki sabit CPU denetimleri kullanılır. Betik geçici derleme ve görüntü dosyalarını çalışma sonunda temizler. Sayısal kayıt yalnız yeni bir ada yazılır.

```sh
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export GALLIUM_DRIVER=llvmpipe LP_NUM_THREADS=1 MESA_SHADER_CACHE_DISABLE=true
../.work/fresh/bin/python3 s32/next/light50game/test_compare50.py
../.work/fresh/bin/python3 s32/next/light50game/compare50.py .work/lumen/light50game/new-light50.json
```

Dokuz test, depodaki açık gözlem ile eksik ya da tutarsız eşlerin reddini denetler. Ayrı oyun oturumlarında zamanlama değişebileceğinden birebir karşılaştırma aynı anın sabit girdisine aittir. Ölçüm hız veya kör kabul kanıtı sağlamaz.
