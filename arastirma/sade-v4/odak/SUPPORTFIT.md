# 17. seri · Karşı katkı tahmini

[Ön tasarımdaki](SUPPORT-PLAN.md) iki tahmin için yalnız 96 eğitim bölgesinde X, P, Q okundu. A fazında P−X ile Q−P, B fazında Q−P ile P−X kestirildi. Bu ölçümde kırpma sonrası ekran çıktısı veya hareket yok. Hedef iki basamak arasındaki katkıdır.

| Faz ve hesap | Standard | Natural | Cinematic | Tümü | f’nin gerisinde / 96 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Katkıyı eşit varsay | 4,58088 | 3,89979 | 4,29202 | 4,26670 | 0 |
| A · Üç stil | 3,62426 | 3,11856 | 3,06683 | 3,27954 | 10 |
| A · Dışarıda bırak | 3,69404 | 3,24997 | 3,19959 | 3,38849 | 12 |
| B · Üç stil | 4,31038 | 3,60873 | 4,07560 | 4,00886 | 13 |
| B · Dışarıda bırak | 4,42474 | 3,65659 | 4,13593 | 4,08473 | 17 |

Düşük RMS hata iyi. Her dışarıda bırakma sütununda kalan iki stilden öğrenilen katsayılar kullanılır. Bu denetim yalnız aynı sahne içindeki stil aktarımıdır. Uygulamada her fazın üç stille öğrenilen tek katsayı takımı var. Ayrı bir stil seçicisi yok.

Katsayılar 1/8192 adımla yuvarlandı. Modeldeki sekiz terim, 15. serinin tek katkı tabanıyla aynıdır. Önceki hedef son görüntünün telafi artışıydı. Bu kez karşı geçişin kendisi öğrenildi. Hata karesinin koşullu tahmini sıfır katkıda bile pozitif kaldı. Sabit katsayı A fazında 7,02986, B fazında 10,71026 kod kare. Bu nedenle çok küçük katkılarda bileşenlere oran vermek yerine ortak bir varyans tabanı var. [Kayıt](evidence/supportfit.json) her pikseli eşit ağırlıkla sayar, her stil için ayrı moment ve bölge değerlerini saklar.

~~~sh
OPENBLAS_NUM_THREADS=1 python3 -B supportfit.py "$DATA"
OPENBLAS_NUM_THREADS=1 python3 -B supportfit.py
python3 -B -m unittest test_supportfit
~~~
