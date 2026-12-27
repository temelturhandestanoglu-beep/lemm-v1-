# 21. seri · İki katkıyı ayrı öğrenme

**7,38’lik N1 sınırında 3,82848 N3 hedefi bu dört deneyde sağlanmadı.** Yedi aşamadan geçen en düşük sürekli N3 hatası 3,93718. Aynı N1 sınırındaki Crown Peak’e göre 0,07323 kod daha düşük. Gevşek 7,46 sınırıyla eğitilen Crown Peak’in ise 0,10870 kod üzerinde.

[Ölçüm](forkfit.py) yalnız sıfırıncı fazdaki 96 eğitim bölgesini kullanır. [Kırpma yordamı](calibration.py) dokuz JPEG’in özetini denetler, üç stilin her birinde yalnız (2i+j) mod 4 = 0 konumlarındaki 32 iç bölgeyi döndürür. Toplam 1.119.744 piksel. Tüm ayarlar tek sahneye ve 3,00 düzeyine aittir. Dışarıda bırakılan bölgelere ve hareket verisine bakılmadı. Katsayılar aday seçimi veya yayın kararı oluşturmuyor.

## Özellikler

İki geçişin ayrı katkıları a = P−X ve b = Q−P. Hesaplar 8 bit kod ölçeğinde. Artımların kanal ortalamaları ortak parlaklığı, bu ortalamalar çıkarılınca kalan u ve v vektörleri renk bileşenlerini temsil ediyor. Formül Y = Q + g·(1,1,1) + h. g skaler, h’nin kanal toplamı sıfır. X = P = Q iken tüm terimler sıfır. İki farklı katkı birbirini götürüp X = Q olduğunda ise hesap P’den bilgi alabiliyor.

Önceki sabit 16 terim yerine 96 parlaklık ifadesi tarandı. Bunlar adım başına kanal tepkileri, parlaklık ve renkteki bağıl güçler, adımların eş yönlü kısmı, zıtlığı ve aralarındaki oranları içeriyor. İlk iki terim a ve b’nin kanal ortalaması. Kalan 22 terimin her seçiminde mevcut uzaya dik kalıntısının ikil hedefe göre hata azaltma tahmini en yüksek olan ifade eklendi. Bu seçim açgözlüdür. Tüm 24’lü alt kümeleri eniyilediği iddia edilmiyor.

Renk için dört ailede toplam 52 ifade kullanıldı. p ve r, a ve b’nin en büyük mutlak kanal değerleri. Eşik eğrisi H(z,k) = 1 − k / maks(k,z). Eşik altındaki tepkisi sıfır.

- **Steps** ailesinde u ve v sırasıyla H(p,3) ve H(r,3) ile ağırlıklandırılır. Her biri için yalın doğrultu, kendi renk enerjisiyle ve iki katkının normalize iç çarpımıyla çarpılmış doğrultular ayrı öğrenilir.
- **Axes** aynı hesabı birbirine dik kırmızı−mavi ve yeşil−mor bileşenlerinde ayrı yapar.
- **Both** ilk ailenin iki adımında da H(min(p,r),2) kullanır.
- **Gate** iki karşıt eksene H(min(p,r),3) uygular. Her eksende diğer adımla uyuşmazlık, girişin kanal yayılımı ve iki adımın enerji dengesi de ağırlık olarak kullanılır.

## Sonuçlar

Y−N1, Y−X, Y−Q ve Y−N3 uzaklıkları [RGB sınırlamasından](rgbprojection.py) sonraki sürekli RMS kod değerleridir. RGB8 N3, FP16 üzerinden en yakın koda yuvarlanan çıktının hatasıdır. Son iki sütun sürekli çıktıda ‖(R−G, B−G)‖ uzunluğunun Q’ya göre 10⁻⁹ koddan fazla azaldığı pikselleri sayar. Son sütunda yalnız Q ile N3’ün üç kanalının da baştan eşit olduğu 76.719 piksel yer alır. Bu ölçü algısal doygunluğu göstermez.

| Yöntem | Y−N1 | Y−X | Y−Q | Y−N3 | RGB8 N3 | Renk azalan | Q = N3 iken azalan |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Crown Peak 7,46 | 7,45526 | 14,03410 | 1,94046 | 3,82848 | 3,83792 | 531.622 | 15.090 |
| Crown Peak 7,38 | 7,37235 | 14,04437 | 1,94009 | 4,01042 | 4,01876 | 531.261 | 15.080 |
| Steps | 7,37467 | 14,03694 | 1,94085 | 3,94052 | 3,94901 | 497.133 | 9.966 |
| Axes | 7,37461 | 14,04193 | 1,94143 | 3,93718 | 3,94533 | 507.482 | 10.519 |
| Both | 7,37370 | 14,03880 | 1,94170 | 3,94582 | 3,95405 | 440.836 | 6.176 |
| Gate | 7,37319 | 14,04249 | 1,94099 | 3,94819 | 3,95650 | 369.595 | 2.560 |

Gate, Axes’e göre 0,01101 kod daha yüksek N3 karşılığında Q zaten doğruyken renk uzunluğu azalan piksel sayısını 7.959 düşürdü. Yalnız azalan pikseller sayıldığı için bu fark renk hatasının tamamını ölçmüyor. [Crown karşılaştırmaları](evidence/crownfit.json) aynı eğitim bölgelerinde kaydedilmiş son denemeden alındı.

## Ham alt sınır ve gerçek ölçüm arasındaki fark

Önce [Gram matrisi ve ikil çözüm](tonalbound.py) ile N1 ≤ 7,38, X ≥ 14,03 ve Q ≥ 1,94 koşullarında ham doğrusal çıktı için en düşük N3 hesaplandı. Burada X ve Q koşulları çıktının bu görüntülere RMS uzaklığıdır. Ardından 24 parlaklık terimli çözümlerde ağırlıkları 1/8192 adımına yuvarladık. [Yedi aşama](lockfit.py) ham, RGB kutusuna yansıtılmış, yuvarlamaya karşı korunmuş, her iki yolun FP16 ve FP16 üzerinden RGB8 sonuçlarıdır. İlk denemelerdeki ihlaller kayıtta tutuldu. Herhangi bir aşama başarısızsa yalnız iç çözüm sınırları sıkılaştırıldı. Tablonun son üç sütunu yedi aşama boyunca asıl koşullara kalan en küçük uzaklığı gösteriyor.

| Aile | Tüm parlaklık terimleriyle ham N3 | 24 terimle ham N3 | Deneme | N1 payı | X payı | Q payı |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Steps | 3,89992 | 3,90887 | 2 | 0,000481 | 0,002213 | 0,000851 |
| Axes | 3,89025 | 3,89891 | 2 | 0,000226 | 0,002118 | 0,001426 |
| Both | 3,90004 | 3,90884 | 3 | 0,001726 | 0,002877 | 0,001700 |
| Gate | 3,89452 | 3,90350 | 3 | 0,001930 | 0,000469 | 0,000990 |

Dört ailenin tümünü birlikte kullanmaya izin verildiğinde 148 tanımdan sayısal olarak bağımsız 128 sütun kalıyor. Tüm sütunların bu uzaya izdüşümünden kalan Gram matrisi elemanları mutlak değerce 2,21 × 10⁻¹³ kod² altında. [İkil sınır](frontier.py) ile bulunan noktanın hata kareleri arasındaki fark 7,3 × 10⁻¹⁴ kod² altında. Bu birleşik uzayın **ham N3 alt sınırı 3,87728**. Sınır eğitim verisi ve seçilen doğrusal uzay için sayısaldır. Yansıtma, kodlama, farklı özellikler veya farklı sahneler için 3,82848’in olanaksızlığını kanıtlamaz.

## Tekrarlama

[Beş sentetik test](test_forkfit.py) özdeş girişleri, karşıt eksenlerin dikliğini, sıfır net değişim durumunu, doğrudan matrisle moment eşitliğini ve renk sayımını sınar. [Sayısal kayıt](evidence/forkfit.json) stil matrisleri, katsayılar, tüm denemeler ve kaynak özetlerini içerir. Son komut JPEG açmadan kaydı denetler.

```sh
source /workspace/scratch/env.sh
DATA=/workspace/scratch/data
taskset -c 0 python3 -B test_forkfit.py
taskset -c 0 python3 -B forkfit.py "$DATA"
taskset -c 0 python3 -B forkfit.py
```
