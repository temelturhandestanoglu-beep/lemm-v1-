# 3,00 · Flow’un son çıkıştaki etkisi

**Dört yöntemin de toplam etkisi ve üçüncü aşama katkısı üç stilde ayrı ayrı V3’ten yüksek.** Drift ve Axial genel N3 hatasını azaltırken N1 hatasını artırdı. Margin’de bunun tersi görüldü. Traverse iki hedefte de geriledi.

[Önceki etki ölçümüyle](ENERGY.md) aynı 288 değerlendirme bölgesinde X giriş, Q ikinci geçiş, Y ise son sınırlamadan çıkan kayan noktalı RGB’dir. İlk dört sütun 8 bit kod ölçeğinde RMS uzaklığı. Son üç sütun aynı bölgede V3’e göre azalan toplam etkiyi, azalan ek etkiyi ve artan N3 hatasını sayıyor.

| Yöntem | Y−X | Y−Q | Y−N3 | Y−N1 | X azalan | Q azalan | N3 gerileyen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 14,341154 | 1,826603 | 4,058750 | 7,610320 | 0 | 0 | 0 |
| Drift | 14,492541 | 2,008777 | 4,035528 | 7,660152 | 118 | 89 | 223 |
| Traverse | 14,477588 | 1,988750 | 4,088299 | 7,641501 | 117 | 83 | 233 |
| Axial | 14,487431 | 2,000417 | 4,047082 | 7,653321 | 118 | 87 | 229 |
| Margin | 14,495339 | 2,007669 | 4,215154 | 7,561385 | 113 | 74 | 240 |

Natural’da dört yöntemin de N3 hatası düştü ve N1 hatası arttı. Standard ve Cinematic’te dördünde de N3 hatası arttı ve N1 hatası düştü. Örneğin Drift’in genel N3 kazancı 0,023222 kod olsa da 223 bölgede hata arttı. Bu sonuçlar tek bir sahnenin sabit görüntülerine ait.

Eğitimde 96 bölge üzerinden ölçülen son çıkışlarda dört aday X ≥ 14,03 ve Q ≥ 1,94 koşullarını sağladı. N1 üst sınırı Drift, Traverse ve Axial için 7,46, Margin için 7,36 koddu. Dördü de kendi sınırını korudu. [Kayıttaki](evidence/energy_flow.json) `flow_bounds` bu ayrımı gösteriyor. `training_bounds` önceki serilerle ortak 7,46 eşiğini kullanıyor.

[Betik](flowenergy.py) `8b1b199` kaydındaki dört yönteme yalnız X, P ve Q verdi. [Önceki 13 yöntemin](evidence/energy_tonal.json) özetleri korundu. V3 ve dört karşılaştırma görüntüsünün uzaklıkları her bölgede yeniden hesaplanıp eski kayıtlarla birebir eşleştirildi. Flow’un N3 bölge değerleri de [sabit görüntü kaydıyla](evidence/stills_flow.json) eşleşti. Odak dizininde `DATA` dokuz JPEG’in dizini olmak üzere tam ölçüm ve kayıt denetimi şu şekilde yapılır.

```sh
OPENBLAS_NUM_THREADS=1 python3 -B flowenergy.py "$DATA"
python3 -B flowenergy.py
```
