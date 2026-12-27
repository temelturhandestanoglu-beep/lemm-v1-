# 3,00 · Sıfır uzayı adaylarının son çıkıştaki etkisi

**288 değerlendirme bölgesinde dört adayın da N1 hatası V3’ten yüksek.** N3 hatası Helium ve Horizon’da azaldı, Basalt ve Lumen’de arttı. En büyük toplam N3 kazancı Horizon’da 0,045426 kod. Aynı adayda 223 bölgenin N3 hatası arttı. Toplu RMSE, az sayıdaki büyük farklara daha fazla ağırlık veriyor.

X giriş, Q ikinci geçiş, Y son sınırlamadan çıkan kayan noktalı RGB. İlk dört ölçü 8 bit kod ölçeğinde RMS uzaklıkları. Son üç sütun V3’e göre toplam etkisi azalan, üçüncü aşama etkisi azalan ve N3 hatası artan bölge sayılarını gösteriyor.

| Yöntem | Y−X | Y−Q | Y−N3 | Y−N1 | X azalan | Q azalan | N3 gerileyen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 14,341154 | 1,826603 | 4,058750 | 7,610320 | 0 | 0 | 0 |
| Basalt | 14,546344 | 2,063678 | 4,097254 | 7,710802 | 219 | 165 | 222 |
| Lumen | 14,557092 | 2,090357 | 4,061401 | 7,718052 | 214 | 167 | 205 |
| Helium | 14,532086 | 2,069363 | 4,049968 | 7,693594 | 206 | 153 | 204 |
| Horizon | 14,525634 | 2,058328 | 4,013324 | 7,693102 | 192 | 120 | 223 |

Üç stilde de dört adayın toplam etkisi V3’ün üzerinde. Üçüncü aşamanın etkisi 12 stil ve aday eşleşmesinin 11’inde arttı. Tek istisna Standard’da Lumen’in 0,00315 kodluk düşüşü. Dört adayın da N3 hatası yalnız Natural’da azaldı. Horizon’un Standard, Natural ve Cinematic’teki N3 hata değişimleri sırasıyla +0,02622, −0,26172 ve +0,10392 kod.

## Eğitim ve doğrulama

96 eğitim bölgesinde son çıkışların tümü N1 ≤ 7,46, X ≥ 14,03 ve Q ≥ 1,94 koşullarını sağladı. [Boyutlar ve ağırlıklar](nullplan.py) `ffeb2d8` kaydındaki [duyarlılık ölçümünden](evidence/sensitivity.json) geliyor. Sıfır renk duyarlılığı, geçmiş yokken X ve Q sabit tutulduğunda P değişiminin sınırlama öncesi kanal farklarına etkisini anlatıyor.

| Yöntem | Boyut | N1 | X | Q |
| --- | ---: | ---: | ---: | ---: |
| Basalt | 20 | 7,447847 | 14,031433 | 1,940861 |
| Lumen | 24 | 7,447023 | 14,031416 | 1,940779 |
| Helium | 28 | 7,449323 | 14,031497 | 1,940499 |
| Horizon | 32 | 7,449427 | 14,032992 | 1,942896 |

[Betik](nullenergy.py) dört adaya yalnız X, P ve Q verdi. [Önceki 21 yöntemin](evidence/energy_band.json) ölçülerini korudu ve 384 bölgede X, Q, N1, N3 ve V3 kontrollerini yeniden hesaplayıp birebir doğruladı. [Kayıttaki](evidence/energy_nullspace.json) bölgesel N3 ve grup N1 değerleri [sabit görüntü ölçümleriyle](evidence/stills_nullspace.json) karşılaştırıldı. Kapsam tek sahnenin sabit JPEG’leriyle sınırlı.

Odak dizininde ilk komut dokuz JPEG’in bulunduğu dizinden ölçümü yeniler. İkinci komut kayıtları denetler.

```sh
OPENBLAS_NUM_THREADS=1 python3 -B nullenergy.py "$DATA"
python3 -B nullenergy.py
```
