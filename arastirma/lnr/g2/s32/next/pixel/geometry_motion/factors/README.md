# D16 girdilerini ayıran 24 açık çift

`result.json` D16’nın hangi değişime yanıt verdiğini gösterir. Hedef resim yoktur. Sayılardan iyileşme, kalite veya kabul çıkarılamaz. Çiftler bir çizelgenin türevleridir ve bağımsız aile sayılmaz.

40×32 çerçevede üst sol başlangıçlı merkezler kullanıldı. Dikey iki yarı düzlemin kamera uzaklıkları 6 ve 6 ya da 6 ve 11 birimdir. İki tarafta aynalanan doku, sınır boyunca karşılıklı aynı RGB değerini sağlar. Gerektiğinde yalnız sağdaki pigment değişir. V her merkezde önceki ışın izdüşümünden güncel konum çıkarılarak hesaplanır. Hız karşılaştırmalarında kamera sabittir. Görüş alanı değişirken güncel yatay açı 75° kalır. Ayrı bir denemede kamera yatayda 0,24 birim ötelenir.

Aşağıdaki sayılar merkezdeki 352 pikselden kaçı değişti sorusunu yanıtlar. FP32 için doğrusal RGB kanallarından en az birinde fark >10⁻⁶, sRGB8 için giriş ve çıkış kodlanıp çözüldükten sonra bir kod farkı aranır. `core` merkez, `seam` bunun sınırı kesen 64 piksellik alt bölümüdür. `x`, `y` ve `correction` sırasıyla girdi, çıktı ve Y−X değişiminin ortalama mutlak değeridir. Son sütun X de değiştiğinde özellikle önemlidir.

| Değişen etken | FP32 | sRGB8 | Düzeltme farkı FP32 |
|---|---:|---:|---:|
| Aynı RGB’de derinlik basamağı | 32 | 22 | 0,000255 |
| Tek derinlikte pigment | 345 | 299 | 0,005615 |
| Eş derinlikte iki yüzeyden birinin yönü | 192 | 85 | 0,000375 |
| Farklı derinlikte iki yüzeyden birinin yönü | 192 | 94 | 0,000430 |
| Geçerli sıfır hız yerine eksik V ve beklenen Z | 352 | 223 | 0,001365 |
| Yalnız önceki derinlik eksik | 352 | 129 | 0,000872 |
| Duran duvarda gölge sınırı altı piksel kaydı | 324 | 162 | 0,002307 |
| Duvarda yanlışlıkla gölgenin hızını kullanma | 352 | 331 | 0,003977 |
| Önceki görüş alanı 52° | 352 | 193 | 0,001563 |
| Önceki görüş alanı 105° | 352 | 140 | 0,000762 |
| Yatay kamera hareketi | 352 | 97 | 0,000500 |

Gölge hareketi yalnız X’i değiştirir. Yanlış akış denemesinde ise aynı gölgeli X korunur. Duran duvarın tamamına −6 yatay akış vermek, yanlış vektörün etkisini ölçen kasıtlı bir bozulmadır.

**İki sınır bulundu.** Geçmiş yüzey tam eşleştiğinde tüm Z değerlerini 0,01 ya da 100 ile çarpmak merkezi değiştirmedi. Önceki yüzey %0,76 daha yakındayken 0,01 ölçeği geçerlilik kararını değiştirdi. Eşik 10⁻⁵ + 0,0075 Z olduğundan yakın yarıdaki 176 pikselde FP32 ve 36 pikselde sRGB8 değişti. İkinci sınır hız özelliğinin doymasıdır. Ekran içinde aynı düzlemde kalan 4 ve 8 piksel/kare hareketler merkezde özdeş çıktı verdi. Dikey bileşende doyma başlangıcı geometri şeridinde 32, 1080 ve 1440 satır için sırasıyla 4, 24 ve 32 piksel/kare ölçüldü. Ham V ile geçmiş örnekleme ayrı yürüdüğünden ekran dışı ve örtülme kararları değişebilir. Büyük boylarda yalnız geometri özellikleri karşılaştırıldı.

`g2` dizininde aynı CPU ortamında yeniden hesaplamak için

```sh
export PYTHONPATH="$PWD/s32/next/pixel/geometry_motion:$PWD/s32/next/pixel:$PWD/s32/next:$PWD/s32:$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -B -m unittest discover -s s32/next/pixel/geometry_motion/factors -v
python3 -B -m factors.probe
```
