# 18. seri · Renk yönünü koruyarak 3,00 için katsayı öğrenme

**İki katsayı takımı da yedi aşamanın tamamında 7,38 hedefini sağladı. Daha sıkı N1 hedefinin bedeli N3 hatasında artış oldu.** Eğitimde, ek yuvarlama payı olmadan ve FP16'ya geçmeden önce birleşik çözümün N3 hatası 3,860042'den 4,025104'e, stil başına orantılı çözümünki 3,985935'ten 4,140638'e çıktı. [Ayrı değerlendirmede](LOCKENERGY.md) dört aday da V3'ün N3 hatasını aştı.

## Hangi karar ne zaman verildi?

[Plan](LOCK-PLAN.md) `8dfa277` sürümünde hedefleri, dört karşılaştırmayı ve seçim kuralını belirledi. [Eğitim kaydı](evidence/lockfit.json) `1fdd0d0` ile, [dört aday](lockmodel.py) `fe265d4cfa594413fa765174ea7760bb07844675` ile sabitlendi. [Katsayıları yükleyen kod](lockplan.py) eğitim kaydının SHA-256 özetini, iki seçimi ve ağırlıkların 1/8192'nin katları olduğunu doğruluyor.

Eğitim, aynı Witcher görüntüsünün üç stilinde faz 0'a ayrılmış 32'şer bölgeyle sınırlı. Sıfırdan başlayan satır ve sütun için (2i + j) mod 4 = 0. Her 120 × 120 bölgenin 108 × 108 iç kısmı kullanılıyor. Toplam 96 bölge ve 1.119.744 merkez var. Ayrılan 288 bölge ve hareket sınavları katsayı hesabına girmiyor.

X giriş, P ve Q ardışık iki ara görüntü, Y tahmin edilen çıkış. N1 ve N3, NVIDIA'nın bir ve üç geçişli eğitim hedefleri. Tablolardaki her uzaklık, RGB kanalları ve pikseller üzerinden 0–255 biriminde hesaplanan RMS. N1 ve N3 hatalarında düşük değer istenir. X ve Q uzaklıklarına alt sınır konması, etkisi zayıflayan bir çıktının yalnızca referansa yaklaşarak sınavı geçmesini önlemeyi amaçlar.

## İki eğitim kuralı

[Çözücü](lockfit.py) her iki durumda da tüm eğitim bölgelerindeki ham N3 kare hatasını küçültüyor. [Birleşik çözüm](tonalbound.py) üç kısıtı tüm bölgeler üzerinde denetliyor. [Orantılı çözüm](stylejoint.py) aynı katsayılarla her stilin üç kısıtını ayrı ayrı denetliyor. Çalışma sırasında stil seçimi yok.

[Stil ölçekleri](stylebound.py) eğitim görüntülerinden geliyor. Bir stilin N1 üst sınırı, o stildeki RMS(N1−Q) değerinin birleşik RMS(N1−Q) değerine oranıyla çarpılıyor. X ve Q alt sınırları için aynı işlem RMS(X−Q) ile yapılıyor. Stil büyüklükleri eşit olduğundan birleşik RMS, üç stilin RMS değerlerinin kareleri ortalamasının kareköküdür.

| Denetim | N1 üst sınırı, ilk hedef | N1 üst sınırı, sıkı hedef | X alt sınırı | Q alt sınırı |
|---|---:|---:|---:|---:|
| Birleşik | 7,460000 | 7,380000 | 14,030000 | 1,940000 |
| Orantılı · standard | 7,689935 | 7,607469 | 14,044249 | 1,941970 |
| Orantılı · natural | 7,654390 | 7,572305 | 14,089497 | 1,948227 |
| Orantılı · cinematic | 7,016411 | 6,941168 | 13,955925 | 1,929757 |

Her denemede katsayılar en yakın 1/8192 adımına yuvarlanıyor. Yedi aşamadan herhangi birinde açık varsa o koşulun çözücüye verilen sınırı en büyük açık ve 0,002 ek pay kadar sıkılaştırılıyor. Geçme ölçütü ilk hedef olarak kalıyor. Her koşu ilk başarıda veya en geç 12. denemede sona eriyor. İki hedef de geçerse plan gereği 7,38 seçiliyor.

| Kural | N1 hedefi | Deneme | En dar son pay | İzdüşüm sonrası N1 | İzdüşüm sonrası N3 |
|---|---:|---:|---:|---:|---:|
| Birleşik | 7,46 | 3 | 0,000974 | 7,447852 | 3,860042 |
| **Birleşik** | **7,38** | **3** | **0,001121** | **7,373654** | **4,025104** |
| Orantılı | 7,46 | 6 | 0,001089 | 7,449814 | 3,985935 |
| **Orantılı** | **7,38** | **5** | **0,001018** | **7,372407** | **4,140638** |

Son iki sütun her iki çözüm için de birleşik RMS. En dar pay, geçerli tüm kısıtlar ve aşamalardaki en küçük güvenlik payı. Orantılı çözümün 7,38 koşusunda bu pay standard stilinde, korumalı RGB8 çıkışında N1 için kaldı. Çözücüdeki ikil alt sınır denetimi sürekli katsayılarla ham kare hata için geçerli. Yedi aşamanın ortak optimumuna ilişkin bir kanıt yok.

## Renk ve yuvarlama

[Özellikler](bandbasis.py) s = Q−X ve t = (Q−P)−(P−X) üzerinden kuruluyor. [32 sütunlu seçimde](nullplan.py) yalnız X ve s'ye bağlı 10 vektör hem RGB hem üç kanala ortak ortalama olarak kullanılabiliyor. Kalan 12 vektörün yalnız ortalaması giriyor. Böylece X ve Q sabitken P'nin etkisi ham düzeltmede üç kanalda eşit. Kısmi güvende [Mica'nın onarımı](supportmodel.py) ile oluşan istekten yalnız ortalama farkı alınıyor. Hareket düzeltmesi de ortak bir kayma. Eğitimde tam güven ve durağan merkez kullanıldı.

[RGB izdüşümü](rgbprojection.py) Q çevresinde her kanal için en çok 14 kod, iki uca olan mesafe ve hareket yönünde 0,60 kod iç payla sınırlı bir düzeltme aralığı kuruyor. Üç kanala aynı kaymayı eklemek mümkünse sıfıra en yakın uygun kayma seçiliyor. Ortak aralık boşsa en uç iki sınırın orta noktası her aralığa kırpılıyor. Bu üç değerin ortalaması kayma olarak eklenip sonuç kanal başına sınırlanıyor. Bu durumda istenen renk farklarını tam korumak her zaman mümkün değil.

Flint ile Slate birleşik katsayıları, Jasper ile Chert orantılı katsayıları paylaşır. Slate ve Chert ayrıca [yuvarlama payı](lockops.py) uygular. Çıkışın kod değeri z için en yakın k tamsayısı seçilir, yarımda üst koda gidilir. z, k ± 7/16 aralığına doğru çekilir. Çekme ağırlığı, en büyük mutlak kanal düzeltmesinin kod cinsinden 16 katının 1 ile sınırlanmış halidir. Sonuç yeniden özgün RGB aralığına kırpılır.

Bu müdahale kanal başına en çok 1/16 koddur. Ağırlık 1 olduğunda ve son kırpma değeri koridor dışına çıkarmadığında, en yakına FP16 dönüşümünde 7/16 + 255/4096 < 1/2 olduğu için RGB8 sonucu k olur. Ağırlık daha küçükse veya son kırpma engelliyorsa aynı güvence yok. Kanal başına farklı müdahale, önceden ortak olan kaymanın renk etkisini de değiştirebilir.

## Seçilen 7,38 çözümlerinin yedi aşaması

`raw` sınırsız Y, `projected` izdüşümlü Y, `guarded` ek paylı Y. Sonraki iki satır izdüşümlü ve ek paylı çıkışların FP16'ya en yakın yuvarlanmış karşılıklarıdır. Son iki satırda FP16 sonucu FP64'e genişletilir, 255 ile çarpılır ve en yakın tamsayıya yuvarlanır. Bu son adım eşit uzaklıkta çift sayıyı seçer. Tüm satırlar aynı katsayı takımından ve aynı eğitim merkezlerinden gelir.

| Kural | Aşama | N1 | X | Q | N3 |
|---|---|---:|---:|---:|---:|
| Birleşik | raw | 7,362100 | 14,033617 | 1,962993 | 4,036815 |
| Birleşik | projected | 7,373654 | 14,039599 | 1,943162 | 4,025104 |
| Birleşik | guarded | 7,373672 | 14,039612 | 1,943207 | 4,025110 |
| Birleşik | half | 7,373672 | 14,039615 | 1,943186 | 4,025099 |
| Birleşik | half_guarded | 7,373688 | 14,039626 | 1,943231 | 4,025107 |
| Birleşik | stored | 7,378737 | 14,042230 | 1,962854 | 4,033897 |
| Birleşik | stored_guarded | 7,378879 | 14,042381 | 1,962957 | 4,033683 |
| Orantılı | raw | 7,347927 | 14,042437 | 1,967979 | 4,149626 |
| Orantılı | projected | 7,372407 | 14,060105 | 1,972880 | 4,140638 |
| Orantılı | guarded | 7,372417 | 14,060105 | 1,972919 | 4,140656 |
| Orantılı | half | 7,372420 | 14,060116 | 1,972900 | 4,140634 |
| Orantılı | half_guarded | 7,372430 | 14,060115 | 1,972942 | 4,140657 |
| Orantılı | stored | 7,378047 | 14,063204 | 1,993242 | 4,149638 |
| Orantılı | stored_guarded | 7,378087 | 14,063216 | 1,993310 | 4,149601 |

Bu tabloda da her satır üç stilin birleşik RMS değerlerini gösteriyor. Yedi aşamanın tamamının stil bazlı sayıları [kayıtta](evidence/lockfit.json) `history → yöntem → hedef → deneme → measures` altında. N1 ve N3 hedeflerinin kendileri çalışma zamanında kullanılmıyor. Eğitimdeki FP64 işlem sırası ile shader'ın FP32 aritmetiği ayrı sınanıyor. [Parite kaydı](LOCKPARITY.md) yalnız gruptaki piksel aritmetiğine ilişkin. Bu verilerden sürücüye özgü depolama davranışı, donanım süresi ve başka görüntülere genelleme sonucu çıkarılamaz.

## Denetim ve tekrar

[Üç birim testi](test_lockfit.py) ve kayıt doğrulaması geçti. `lockfit.verify` ham ölçüleri Gram matrislerinden yeniden kuruyor, kalan altı aşama için kayıttaki değerler üzerinden sınırları ve payları doğruluyor. Ek olarak 17 denemenin tamamında saklanan ağırlıklarla eğitim piksellerinden yedi aşamayı yeniden hesapladım. Üç stil ve dört ölçüdeki 1.428 değerin tamamı kayıtla birebir eşleşti.

Aşağıdaki komutlar `odak` dizininde çalışır. Son blok katsayıları yeniden çözmeden ve kaydı değiştirmeden tüm aşamaları piksellerden doğrular. NumPy, SciPy, Pillow ve [özetleri sabit](../koruma/pins.json) dokuz JPEG gerekir.

```bash
source /workspace/scratch/env.sh
DATA=/workspace/scratch/data
taskset -c 4 python3 -B -m unittest test_lockfit
taskset -c 4 python3 -B lockfit.py
taskset -c 4 python3 -B - "$DATA" <<'PY'
import sys
from pathlib import Path
import numpy as np
import lockfit as fit

rows = fit.bank(Path(sys.argv[1]))
doc = fit.read('lockfit')
for budgets in doc['history'].values():
    for trials in budgets.values():
        for trial in trials:
            scores = fit.measure(rows, np.asarray(trial['weights']))
            for stage in fit.STAGES:
                np.testing.assert_array_equal(scores[stage], trial['measures'][stage])
PY
```

Tam eğitimi yeniden çalıştırmak için `taskset -c 4 python3 -B lockfit.py "$DATA"` kullanılır. Bu komut `evidence/lockfit.json` dosyasını yeniden yazar. Çözücü veya kütüphane sürümü değişirse aynı dosya özeti garanti edilmez. Dondurulmuş [lockplan.py](lockplan.py) yalnızca `4f9dd5596002058708d7da8a24fb0b37c3c2fcc43bbb2c6f9f317cb789f15538` özetini kabul eder.
