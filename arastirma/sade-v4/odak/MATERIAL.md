# 3,00 · Yerel parlaklık, ayrıntı ve renk

**NVIDIA’nın üçüncü çıktısı N3’e en yakın yöntem ölçüye göre değişiyor.** Beş yöntem arasında en düşük genel RGB ve yerel parlaklık hatasını Settle, en düşük ayrıntı ve kontrast hatasını Combined, en küçük renk yönü sapmasını Track verdi. Combined’ın ortalama ayrıntı hatası V3’e göre 1,9926’dan 1,9574 koda düştü. Buna rağmen 288 bölgenin 149’unda ayrıntı hatası arttı. Settle’da bu sayı 185.

Bunlar tek bir The Witcher 3 sahnesinin JPEG karşılaştırmalarıdır. Geçiş sayısına göre ayrı hedefler olan N3 ile N1’i [aynı bölge ayrımında](STILLS.md) ölçtük. **Doku ve yerel parlaklık, ekranda görünen malzeme ve ışık etkilerine ilişkin vekil ölçülerdir.** Görüntüler derinlik, yüzey normali, pürüzlülük, gerçek ışık şiddeti veya malzeme kimliği sağlamıyor. Kenarlar ve JPEG sıkıştırması da ayrıntı ölçüsüne giriyor. Görünen hatanın fiziksel kaynağını belirleyemiyoruz.

## N3 · Üçüncü çıktı

İlk tablo 288 bölgeyi birlikte gösteriyor. RGB, ışık, ayrıntı, kontrast, aşım ve renk genliği sütunları 8 bit kod ölçeğinde hatanın kareli ortalamasının kareköküdür. Yön sütunu ortalama mutlak açı farkıdır. Daha düşük değer hedefe daha yakındır.

| Yöntem | RGB | Işık | Ayrıntı | Kontrast | Aşım | Renk genliği | Yön (°) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 4,0588 | 2,9541 | 1,9926 | 1,0415 | 0,9073 | 2,8770 | 6,6179 |
| Shield | 3,5220 | 2,3850 | 1,9593 | 0,8827 | 0,6831 | 2,5878 | 6,4710 |
| Track | 3,5246 | 2,3073 | 2,0135 | 0,8947 | 0,6571 | 2,7016 | 6,1995 |
| Settle | 3,3539 | 2,1319 | 2,0299 | 0,8358 | 0,6187 | 2,4089 | 6,2414 |
| Combined | 3,3846 | 2,2369 | 1,9574 | 0,8151 | 0,6993 | 2,3981 | 6,4468 |

Aşağıdaki sayılar aynı bölgede V3’ten daha yüksek hata veren karşılaştırmalardır. Yön için 286, diğer sütunlar için 288 bölge karşılaştırılabildi.

| Yöntem | RGB | Işık | Ayrıntı | Kontrast | Aşım | Renk genliği | Yön |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Shield | 104 | 86 | 128 | 118 | 140 | 117 | 77 |
| Track | 132 | 127 | 144 | 137 | 124 | 159 | 55 |
| Settle | 70 | 73 | 185 | 108 | 128 | 77 | 49 |
| Combined | 84 | 91 | 149 | 82 | 163 | 96 | 74 |

### N3’te stil farkı

Combined’ın ışık hatası Standard ve Natural’da en küçük. Cinematic’te ise 2,1979 kodla Settle’ın 1,6998 kodluk hatasını aşıyor. Aynı stilde Combined’ın aşım sayısı V3’ten az olmasına rağmen aşım hatası 0,6999’dan 0,7573’e çıkıyor. En büyük yerel ışık gerilemesi Cinematic 5. bölgede görüldü. V3 5,7729, Combined 7,2882 kod verdi.

Her stilde 96 bölge var. Aşım sayısı, hedefin yerel aralığını bir koddan fazla geçen merkezlerin sayısıdır.

| Yöntem | RGB | Işık | Ayrıntı | Kontrast | Aşım | Aşım sayısı | Yön (°) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Standard · V3 | 4,6786 | 3,5325 | 2,5671 | 1,2780 | 1,2192 | 79.333 | 6,6542 |
| Standard · Shield | 4,1573 | 2,8768 | 2,5048 | 1,1287 | 0,8581 | 59.560 | 6,6677 |
| Standard · Track | 4,1614 | 2,8414 | 2,5556 | 1,1570 | 0,8339 | 52.509 | 6,1438 |
| Standard · Settle | 3,9561 | 2,6160 | 2,5667 | 1,0750 | 0,7742 | 51.175 | 6,2054 |
| Standard · Combined | 3,9057 | 2,5986 | 2,4954 | 1,0251 | 0,8024 | 59.657 | 6,4327 |
| Natural · V3 | 4,0484 | 2,8748 | 1,7866 | 0,9976 | 0,7023 | 41.606 | 6,5853 |
| Natural · Shield | 3,3694 | 2,2030 | 1,7611 | 0,7842 | 0,5217 | 36.911 | 6,4138 |
| Natural · Track | 3,3823 | 2,1526 | 1,8312 | 0,8130 | 0,5386 | 38.320 | 6,4025 |
| Natural · Settle | 3,2387 | 1,9753 | 1,8496 | 0,7482 | 0,5055 | 35.777 | 6,3659 |
| Natural · Combined | 3,1332 | 1,8512 | 1,7681 | 0,7026 | 0,4995 | 35.759 | 6,5154 |
| Cinematic · V3 | 3,3380 | 2,3318 | 1,4592 | 0,7910 | 0,6999 | 58.425 | 6,5888 |
| Cinematic · Shield | 2,9288 | 1,9837 | 1,4634 | 0,6696 | 0,6256 | 51.530 | 6,1731 |
| Cinematic · Track | 2,9174 | 1,8066 | 1,5091 | 0,6337 | 0,5565 | 44.853 | 6,0653 |
| Cinematic · Settle | 2,7578 | 1,6998 | 1,5337 | 0,6167 | 0,5417 | 43.477 | 6,1624 |
| Cinematic · Combined | 3,0487 | 2,1979 | 1,4634 | 0,6700 | 0,7573 | 54.279 | 6,3925 |

### N3’te kayıp ve fazlalık

Kontrast kaybı ve fazlası bütün merkezlerde ayrı ayrı ortalandı. Üst ve alt sütunları yerel parlaklık aralığının bir kod ötesindeki örnekleri sayıyor. Yeni, V3’te görülmeyen aşımı, giderilen ise V3’teki aşımın ortadan kalktığı merkezi gösteriyor. Tepe, aralığa en büyük uzaklıktır.

| Yöntem | Kontrast kaybı | Fazlası | Üst | Alt | Yeni | Giderilen | Tepe |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,4648 | 0,1464 | 117.467 | 61.897 | 0 | 0 | 42,3343 |
| Shield | 0,3717 | 0,1869 | 77.122 | 70.879 | 49.044 | 80.407 | 38,5770 |
| Track | 0,3779 | 0,1835 | 70.205 | 65.477 | 39.153 | 82.835 | 43,0009 |
| Settle | 0,3367 | 0,1978 | 64.253 | 66.176 | 39.761 | 88.696 | 39,9359 |
| Combined | 0,3135 | 0,2066 | 92.499 | 57.196 | 54.382 | 84.051 | 33,1654 |

Combined kontrast kaybını en çok azaltırken en fazla kontrast fazlasını üretti. V3’ün 179.364 aşımının 84.051’ini giderdi ve 54.382 başka merkezde aşım oluşturdu. Track’te aşım sayısı 135.682’ye düşerken en büyük aşım 42,3343 koddan 43,0009’a yükseldi.

## N1 · İlk çıktı

N1 ayrı bir karşılaştırma hedefidir. Beş yöntemde en düşük RGB, ışık, ayrıntı, kontrast, aşım ve renk genliği hataları V3’te görüldü. Combined’ın RGB hatası V3’ü 282 bölgede aştı. Track bu hedefte de en küçük ortalama renk yönü sapmasını verdi.

| Yöntem | RGB | Işık | Ayrıntı | Kontrast | Aşım | Renk genliği | Yön (°) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,6103 | 5,9093 | 2,1911 | 1,7586 | 3,6401 | 6,9800 | 8,2868 |
| Shield | 8,7716 | 7,0272 | 2,3233 | 2,0074 | 4,7143 | 7,7288 | 7,5994 |
| Track | 8,8909 | 7,2417 | 2,4431 | 2,1396 | 4,9901 | 7,5076 | 7,0506 |
| Settle | 9,1528 | 7,4145 | 2,5128 | 2,1851 | 5,1175 | 7,8580 | 7,8889 |
| Combined | 9,3981 | 7,6283 | 2,4487 | 2,2071 | 5,2405 | 8,0533 | 8,4380 |

Aşağıdaki sayılar aynı bölgede V3’ten daha yüksek hata veren karşılaştırmalardır. Yön için 286, diğer sütunlar için 288 bölge karşılaştırılabildi.

| Yöntem | RGB | Işık | Ayrıntı | Kontrast | Aşım | Renk genliği | Yön |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Shield | 247 | 280 | 205 | 233 | 282 | 113 | 57 |
| Track | 158 | 206 | 162 | 164 | 200 | 91 | 34 |
| Settle | 258 | 278 | 219 | 219 | 270 | 180 | 66 |
| Combined | 282 | 282 | 248 | 268 | 282 | 267 | 116 |

### N1’de stil farkı

Her stilde 96 bölge var. Aşım sayısı, hedefin yerel aralığını bir koddan fazla geçen merkezlerin sayısıdır.

| Yöntem | RGB | Işık | Ayrıntı | Kontrast | Aşım | Aşım sayısı | Yön (°) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Standard · V3 | 8,0485 | 6,6298 | 2,6597 | 1,9348 | 4,2175 | 325.390 | 7,1657 |
| Standard · Shield | 9,2769 | 7,9012 | 2,7759 | 2,1495 | 5,4573 | 371.317 | 6,7106 |
| Standard · Track | 9,4656 | 8,2037 | 2,8896 | 2,2659 | 5,8119 | 343.165 | 6,4878 |
| Standard · Settle | 9,7563 | 8,4049 | 2,9852 | 2,3340 | 5,9670 | 365.309 | 6,9405 |
| Standard · Combined | 9,8316 | 8,3432 | 2,9254 | 2,3300 | 5,8482 | 378.204 | 7,3773 |
| Natural · V3 | 7,5825 | 5,7308 | 2,1303 | 1,9209 | 3,4764 | 252.069 | 9,2130 |
| Natural · Shield | 8,7326 | 6,7288 | 2,3019 | 2,2376 | 4,4326 | 294.368 | 8,3127 |
| Natural · Track | 8,8636 | 6,9115 | 2,4392 | 2,3878 | 4,7051 | 272.551 | 7,6694 |
| Natural · Settle | 9,0774 | 7,0804 | 2,5014 | 2,4329 | 4,8219 | 290.288 | 8,5897 |
| Natural · Combined | 9,5067 | 7,5748 | 2,4460 | 2,4898 | 5,1609 | 299.972 | 9,3051 |
| Cinematic · V3 | 7,1749 | 5,2880 | 1,6707 | 1,3582 | 3,1431 | 249.814 | 8,8470 |
| Cinematic · Shield | 8,2769 | 6,3593 | 1,7860 | 1,5689 | 4,1528 | 297.346 | 8,0653 |
| Cinematic · Track | 8,3057 | 6,5005 | 1,8993 | 1,7021 | 4,3342 | 274.425 | 7,1709 |
| Cinematic · Settle | 8,5869 | 6,6445 | 1,9426 | 1,7197 | 4,4398 | 292.028 | 8,4492 |
| Cinematic · Combined | 8,8280 | 6,8982 | 1,8566 | 1,7278 | 4,6425 | 295.536 | 8,9775 |

## Ölçüm ve kapsam

[Betik](material.py) aynı dokuz JPEG’in SHA-256 özetlerini [sabit listeyle](../koruma/pins.json) doğruluyor. [Özgün okuyucunun](../koruma/settled.py) üstten 192 satır çıkardıktan sonra ayırdığı giriş ile ilk iki AMD çıktısı, adayın alabildiği tek görüntüler. NVIDIA hedefleri ve V3 adaylara aktarılmıyor. Hesap tek CPU iş parçacığında, kayan noktalı RGB değerleriyle yapıldı. Ek bir FP16 veya RGB8 yuvarlaması yok.

Her stilde 8 × 16 düzenindeki 120 × 120 bölgelerin kenarından altışar piksel çıkarıldı. Sıfırdan başlayan satır ve sütun için `(sütun + 2 × satır) mod 4 = 0` olan 32 eğitim bölgesi ölçüm dışı. Kalan üç grupta stil başına 96 bölge var. 288 adet 108 × 108 bölgedeki 3.359.232 pikselin tamamı RGB hesabına girdi. Yeni ölçüler yalnız bölge içinde tam 5 × 5 penceresi bulunan 104 × 104 merkezde, toplam 3.115.008 konumda hesaplandı. Pencereler örtüşüyor. Yöntemler bu ölçüyle yeniden eğitilmedi. Aynı sahne daha önce incelendiğinden bu çalışma yeni sahnelere genelleme kanıtı sağlamıyor.

- **Işık** için Y = 0,2126 R + 0,7152 G + 0,0722 B alındı. Pencerenin ortalama Y değeri hedef pencereyle karşılaştırıldı. Bu değer görüntü kodu ölçeğinde. İşaretli ortalama sapma da `light_bias` alanında saklandı.
- **Ayrıntı** merkez Y’den pencere ortalaması çıkarılarak elde edildi. Aday ve hedefin işaretli ayrıntı değerleri karşılaştırıldı. **Kontrast** pencerenin Y standart sapmasıdır. Kayıp, hedefin adaydan fazla olduğu miktar, fazlalık ise ters yöndeki miktardır. İkisi de diğer yönde sıfır sayıldı.
- **Aşım** adayın merkez Y değerinin hedef penceredeki en düşük ve en yüksek Y arasındaki aralığa uzaklığıdır. Aralık içindeki değerlerin hatası sıfırdır. Hataya her pozitif uzaklık, olay sayısına yalnız bir kodu aşan uzaklık girdi. Bu ölçü kanalın 0 veya 255’e kırpılmasından ayrıdır.
- **Renk yönü** R−G ile B−G düzleminde iki vektör arasındaki 0–180° açıdır. Genlik, bu vektörün uzunluğudur. Genlik hatasında tüm merkezler kullanıldı. Açının kararsızlaştığı nötr tonları sınırlamak için hedef genliği en az sekiz kod olan merkezler seçildi. N3’te 2.031.078, N1’de 2.054.893 merkez bu koşulu sağladı. Adayın genliği sıfırsa açı tanımsız kabul edildi. V3, Shield, Track, Settle ve Combined sırasında N3 için 3, 2, 1, 2 ve 16, N1 için 5, 53, 0, 6 ve 104 merkez açı ortalamasının dışında kaldı. Bu açı algısal bir renk farkı ölçeği değildir.

[Ölçüm kaydında](evidence/material.json) `targets.N3` ve `targets.N1` altında tüm sonuçlar, stil özetleri ve bölge dizileri var. Bölge kimliği satır × 16 + sütun. Her `groups` kaydında `scores` dizileri `ids` ile aynı sırada. Yön ortalaması geçerli açı sayısına göre ağırlıklı. `paired` altında karşılaştırılan bölge sayısı, gerileme sayısı ve V3’e göre en büyük işaretli fark ile yeri bulunuyor. RGB gerilemesinde önceki hesapla aynı şekilde ortalama kare hata farkı 10⁻⁹’u aşmalı. Diğer farklarda sayısal tolerans 10⁻¹⁰. Bu tanılar önceki kabul ölçülerini değiştirmiyor.

## Denetim ve tekrar

Beş yöntemin her birinde 288 N3 bölge hatası ve iki hedefin dokuzar grup hatası [önceki ölçümlerle](stills.py) 10⁻¹⁰ kod toleransıyla eşleşti. N3’ün bölge gerileme sayıları da tekrarlandı. [Sekiz test](material_test.py) tam eşleşme, bağımsız pencere hesabı, sabit parlaklık kaydırması, ayrıntı kaybı, renk yönü, geçersiz girdiler, aday ekleme ve kaydın yeniden özetlenmesini sınar.

Odak dizininde Python 3, NumPy ve Pillow ile çalıştırın. `DATA` dokuz JPEG’i içeren dizin olmalı.

```sh
python3 -B material.py "$DATA"
python3 -B -m unittest -v material_test
```

Ek modül `pic(x, p, q)` çağrısında yöntem adlarından RGB dizilerine bir sözlük döndürmeli. Birden çok modül aynı `--candidate` seçeneğine verilebilir. Dört ek yöntemin yer aldığı aşağıdaki örnek varsayılan kayıt dosyasını korur.

```sh
python3 -B material.py "$DATA" --candidate openingmodel.py --out evidence/material_opening.json
```

Bu örnekte geçmiş yaşı sıfır olduğundan Joint, Radial, Collar ve Rebuild’in her biri iki hedefte de Settle ile aynı bölge ölçülerini verdi. Açılma anındaki ek terimler bu durağan ölçümde etkinleşmiyor.
