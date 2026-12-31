# P20 için eşli oyun tanısı

Üç açık geliştirme bölümünde 18, 34 ve 52. oynanış karelerine dönüldü. Bu çalışmada canlı model P17'dir. P20 ayrı işlemde aynı X üzerinde hesaplandı. P20'nin oyun içi çalışması ayrı deney gerektirir. Ölçümün özel dizininde yeniden derlenen P17 için dünya, alfa, kamera, zaman, fizik adımı, CPU farkı, sunum ve orta bölgede en az 64 değişen piksel şartları `screen` ile aynıdır. Başka oturumların ortalamaları çıkarılmadı. Dışarıya oyun görüntüsü veya zamanlama iddiası aktarılmaz.

P17, R42 ve R52 için özel C++ CPU yürütücüsü, F için dondurulmuş ağırlıklar kullanıldı. P20'de beş katsayı ve P17 gövdesi değişmeden `wide.learn.predict` çalışır. Geniş ve yerel düzeltme farkının parlaklık bileşeni yerel katsayıyla çarpılır. Bu hesabın doğrudan açılımı API ile birebir denetlenir. `mean` yalnız geniş parlaklık kapısını kare içi ortalamaya sabitler. `full` aynı kapıyı bire sabitler. Renk düzeltmesi özgün P17 yolunda kalır. `p17_py` kapıyı sıfıra sabitleyen eğitim yolu, `p17` C++ yolu, `live` oyundaki P17 çıkışıdır.

Her aday aynı sRGB8 kodlaması ve doğrusal RGB tam kare mutlak hatasıyla puanlanır. Tek lamba eksik ışık deneyi N ve yüksek örnekli T ile değerlendirilir. L tek lambada yüksek örnekli hedef, Taa ayrı normal oyunun yüksek örnekli hedefidir. Geliştirme tanısı olumlu kabul için yeterli değildir.

```sh
export PYTHONPATH="$PWD/s32/next/pixel:$PWD/s32/next:$PWD/s32:$PWD"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=1
export MESA_SHADER_CACHE_DISABLE=true GALLIUM_DRIVER=llvmpipe
PY=../.work/fresh/bin/python3
"$PY" -B -m unittest wide.test_paired_game
"$PY" -B -m wide.paired_game s32/next/pixel/wide/gate.json .work/pixel/wide/yeni.json.gz
```

## Sonuç

Tüm 18 eşleşme geçti. Canlı P17 merkezinde en az 11.499 görünür piksel ve bağımsız CPU hesabına göre en çok 1 kod farkı vardı. Tam kare sonucun eski P17 oturumuyla aynı olması beklenmez. Kamera ve fizik durumları bu yeni oturumda kaydedilmiştir.

| Yol | T | L | N | Normal Taa |
|---|---:|---:|---:|---:|
| X | 0,02286068 | 0,00550259 | 0,01880598 | 0,00537696 |
| R42 | 0,02174310 | 0,00763840 | 0,01778905 | 0,00608923 |
| R52 | 0,02227832 | 0,00807696 | 0,01843181 | 0,00608923 |
| P17 canlı | 0,02332950 | 0,01150252 | 0,01978732 | 0,01107186 |
| P17 CPU | 0,02332956 | 0,01150256 | 0,01978740 | 0,01107188 |
| P20 CPU | 0,02334298 | 0,01163034 | 0,01977497 | 0,01160098 |
| P20 ortalama | 0,02330401 | 0,01164511 | 0,01972530 | 0,01150900 |
| P20 tam | 0,02375658 | 0,01224786 | 0,02023744 | 0,01234545 |
| F | 0,02262427 | 0,00523360 | 0,01978428 | 0,00523462 |

Tek lambalı görüntülerde ek yerel karar, aynı gövdeye göre son RGB8 piksellerinin %62,82'sini değiştirdi. T hatası 5/9 karede azaldı fakat ortalamada 0,00001342 arttı. İç ışık bölgesinde P17 hatası 0,02648935'ten P20 ile 0,02640375'e geriledi. Nötr bölgede hata 0,00669852'den 0,00679701'e çıktı. Tek lambada sabit kapıya göre T hatası 4/9 karede azaldı ve ortalamada 0,00003897 arttı. Normal iki lambada aynı gövdeye göre %59,99 piksel değişti. P20, P17'ye veya sabit ortalama kapısına göre hiçbir karede Taa hatasını düşüremedi.

P20 için X'e göre T farkı +0,00048230 ile üst sınırın içinde. L farkı +0,00612775, normal Taa farkı X'e göre +0,00622401 ve F'ye göre +0,00636635. Üçü de +0,001 sınırını aştı. Sonuç **kaldı**. Veri eşleşme, kimlik, eksik kare reddi ve sıfır katsayılı müdahale kontrollerini içeren iki test geçti.
