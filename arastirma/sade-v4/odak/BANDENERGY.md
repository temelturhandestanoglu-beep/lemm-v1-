# 3,00 · Bant adaylarının son çıkıştaki etkisi

**288 değerlendirme bölgesinde dört aday da V3’e göre toplam N3 hatasını azalttı ve N1 hatasını artırdı.** En büyük N3 kazancı Sector’da 0,105880 kod. Aynı adayın N3 hatası 216 bölgede arttı. Toplu RMSE, az sayıdaki büyük farklara daha fazla ağırlık veriyor.

X giriş, Q ikinci geçiş, Y son sınırlamadan çıkan kayan noktalı RGB. İlk dört sütun 8 bit kod ölçeğinde RMS uzaklıkları gösteriyor. Son üç sütun V3’e göre toplam etkinin azaldığı, üçüncü aşamanın etkisinin azaldığı ve N3 hatasının arttığı bölge sayıları.

| Yöntem | Y−X | Y−Q | Y−N3 | Y−N1 | X azalan | Q azalan | N3 gerileyen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 14,341154 | 1,826603 | 4,058750 | 7,610320 | 0 | 0 | 0 |
| Sector | 14,513182 | 2,045565 | 3,952870 | 7,687415 | 193 | 126 | 216 |
| Canal | 14,517784 | 2,044771 | 4,045248 | 7,633407 | 185 | 109 | 225 |
| Ellipse | 14,501124 | 2,041810 | 3,975462 | 7,678302 | 188 | 116 | 215 |
| Quartz | 14,519261 | 2,050158 | 4,054113 | 7,633066 | 175 | 107 | 224 |

Üç stilin her birinde dört aday da V3’ten daha yüksek toplam etki ve üçüncü aşama etkisi verdi. Natural’da hepsinin N3 hatası azaldı ve N1 hatası arttı. Cinematic’te hepsinde tersi görüldü. Standard’da iki hata birlikte yalnız Ellipse’te azaldı.

96 eğitim bölgesinde son çıkışlar X ≥ 14,03 ve Q ≥ 1,94 koşullarını sağladı. Sector ve Ellipse’in N1 üst sınırı 7,46 idi. Canal 7,396755 ve Quartz 7,394900 ile kendi 7,40 sınırını korudu. [Ölçüm kaydında](evidence/energy_band.json) `band_bounds` adayın kendi sınırlarını, `training_bounds` önceki serilerle ortak sınırları kullanıyor. Bunlar eğitim koşulları.

[Betik](bandenergy.py) `8b0e8a8` kaydındaki dört adayı yalnız X, P ve Q ile çalıştırdı. [Önceki 17 yöntemin](evidence/energy_flow.json) ölçüleri korundu. V3, X, Q, N1 ve N3 karşılaştırmaları 384 bölgede yeniden hesaplanıp önceki değerlerle birebir eşleştirildi. Dört adayın bölgesel N3 ve grup N1 ölçüleri [sabit görüntü denetimiyle](evidence/stills_band.json) doğrulandı. Kapsam tek sahnenin sabit JPEG’leriyle sınırlı.

Odak dizininde ilk komut dokuz JPEG’in bulunduğu dizinden ölçümü yeniler. İkinci komut kayıtları denetler.

```sh
OPENBLAS_NUM_THREADS=1 python3 -B bandenergy.py "$DATA"
python3 -B bandenergy.py
```
