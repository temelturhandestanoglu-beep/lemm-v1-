# İki renk farkını birlikte yuvarlama

Genişletilmiş çizgi sınavı artık bilinen bir gerileme seti. Beş aday için R−G ve B−G farklarını önce tam koda yuvarladım. Verilen iki farkı tam koruyan, [0,255] aralığına sığan yeşil değeri ya en küçük RGB kare hatasına ya da en küçük parlaklık hatasına göre seçtim. İkinci ölçümde de yeşil farklardan çıkarıldığı için karşıt renk eksenlerindeki sayılar aynı çıktı. Bu işlem yalnız bir CPU karşı deneyi. Görüntü çıkışını 8 bite indirmeyi önermiyorum.

| Yöntem | Eski renk / boş | Ortak yuvarlama renk / boş | En büyük renk sıçraması önce → sonra |
|---|---:|---:|---:|
| Arc | 72 / 126 | 44 / 78 | 5 → 4 |
| Span | 98 / 188 | 48 / 138 | 5 → 5 |
| Grad | 320 / 340 | 190 / 166 | 4 → 4 |
| Track | 288 / 292 | 134 / 82 | 3 → 3 |
| Secant | 180 / 208 | 122 / 64 | 3 → 4 |

Toplamlar azalsa bile sıfıra inmedi. Secant'ta en ağır renk olayı büyüdü. Yalıtılmış kipte yeni olay çıkmadı. Son depolama adımı tek başına yeterli değil. Bir sonraki deney aynı fazdaki iki katkının değişimini işleyecek. [Kod](quant.py) ve [ölçümler](evidence/quant.json).
