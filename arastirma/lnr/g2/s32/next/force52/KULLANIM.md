# Zorlanmış doğrudan uzman • son açık tanı

**Karışım yalnız iki ek CPU çağrısında 1'e zorlandı.** Oyundaki R52, birincil CPU kodu, model dosyaları ve kabul ölçütleri olduğu gibi kaldı. Yeni ağırlık veya motor üretimi yapılmadı. Kayıt, önceki oturumun bölüm ve oyun karelerini kullanan yeni bir açık Neverball oturumudur. Aynı oturumdaki her karşılaştırma tek ve sabit X üzerindedir.

Özel çevrimdışı Xvfb üzerinde Mesa llvmpipe kullanıldı. Easy, Fence ve Maze, rota 2, oyun kareleri 18, 34 ve 52. X tek ışıkla ve N iki ışıkla 320×180. L ve T sırasıyla tek ve iki ışıkla 640×360 yeniden çizimlerin doğrusal 2×2 ortalaması. Hata doğrusal RGB bileşenlerinde mutlak farkın ortalamasıdır. Işık hatası çıktı−X ve T−L farkları arasındadır. Bölüm ve kareler eşit ağırlıklıdır. Aynı lamba düzeninde örnekleme hedefi L, ışık müdahalesinin hedefleri N ve T'dir.

## Eşli ölçümler

| Çıktı | N | T | L | Işık | İç bölge T | Etkisiz bölge T |
|---|---:|---:|---:|---:|---:|---:|
| X | 0,01700784 | 0,02021141 | 0,00480038 | 0,01686226 | 0,02561877 | 0,00319191 |
| S32 | 0,03538769 | 0,03705411 | 0,02893566 | 0,03509728 | 0,02214543 | 0,04293116 |
| G32 | 0,01679733 | 0,01952011 | 0,00856657 | 0,01661436 | 0,02323822 | 0,00447879 |
| R42 | 0,01596092 | 0,01908496 | 0,00681937 | 0,01580846 | 0,02318517 | 0,00339512 |
| R49 | 0,01596092 | 0,01908496 | 0,00681937 | 0,01580846 | 0,02318517 | 0,00339512 |
| R51 | 0,01596092 | 0,01908496 | 0,00681937 | 0,01580846 | 0,02318517 | 0,00339512 |
| R52 CPU | 0,01596092 | 0,01908496 | 0,00681937 | 0,01580846 | 0,02318517 | 0,00339512 |
| R52 canlı | 0,01596092 | 0,01908496 | 0,00681937 | 0,01580846 | 0,02318517 | 0,00339511 |
| R49 zorlanmış | 0,04020269 | 0,04184818 | 0,03164743 | 0,03993774 | 0,02390954 | 0,05136463 |
| R52 zorlanmış | 0,03832144 | 0,04001596 | 0,02925241 | 0,03807582 | 0,02494143 | 0,04637507 |

## Doğrudan uzmanların ayrımı

Her fark için eksi değer ilk çıktının küçük hataya sahip olduğunu gösterir. İki sütunda da T hedefine göre ölçüm var.

| Bölüm | Kare | R49/R52 normal kapı | Zorlanmış R52 − zorlanmış R49 | Zorlanmış R52 − normal R52 CPU |
|---|---:|---:|---:|---:|
| easy | 18 | 0,000000 | -0,00295683 | 0,02613623 |
| easy | 34 | 0,000000 | -0,00221775 | 0,02106411 |
| easy | 52 | 0,000000 | -0,00269030 | 0,02058103 |
| fence | 18 | 0,000000 | -0,00167244 | 0,02030308 |
| fence | 34 | 0,000000 | -0,00158459 | 0,01674196 |
| fence | 52 | 0,000000 | -0,00165893 | 0,01628336 |
| maze | 18 | 0,000000 | -0,00127125 | 0,02227966 |
| maze | 34 | 0,000000 | -0,00127650 | 0,02234641 |
| maze | 52 | 0,000000 | -0,00116140 | 0,02264313 |

9/9 eşte RGBA tekrarları ve alfa derinlikleri doğrulandı. Normal ölçer gözlemcisi 36/36 FP32 çıktıyı özgün CPU ile birebir eşleştirdi. İki ek CPU denetiminde 18/18 ham değer korunarak kapı 1 oldu. Canlı R52 ve CPU arasında 1.555.200 RGB8 bileşeninden 1 tanesinde bir kod farkı vardı.

Doğal karışım dokuz girdide de sıfırdı. Zorlanmış R52, zorlanmış R49'un T hatasını dokuz girdinin tamamında azalttı. Ortalama fark −0,00183222. Etkisiz bölgede hata azalırken iç bölgedeki hata büyüdü. Zorlanmış R52'nin T hatası doğal R52'den dokuz girdide de daha yüksekti. Ortalama fark +0,02093100. Bu sonuç, yeni doğrudan uzmanın önceki doğrudan uzmana göre bu hedefte ilerlediğini ve doğal geçişin yerini alamadığını gösteriyor. Yeni oynanış koşullarına genellenemez.

## Tekrar

G2 kökünde yerel SDK ve yalıtılmış Xvfb erişimiyle çalışır. Önceki light52game kodu ve kaydı değişmeden kullanılır. İlk komut yalnız kayıt ve kaynak okur. İkinci komut açık tanıyı yeni bir dosyaya tekrarlar.

```sh
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export GALLIUM_DRIVER=llvmpipe LP_NUM_THREADS=1 MESA_SHADER_CACHE_DISABLE=true
../.work/fresh/bin/python3 -B s32/next/force52/test_force52.py
../.work/fresh/bin/python3 -B s32/next/force52/force52.py .work/lumen/force52/new-forced.json
```
