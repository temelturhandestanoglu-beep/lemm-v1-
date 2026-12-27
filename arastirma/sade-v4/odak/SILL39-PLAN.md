# 39. seri · Parlaklık ve karşıt renk için ayrı hata hesabı

[Önceki tanı](NEUTRAL39.md) · [Gövde](KEEL38-PLAN.md) · [Kamera](BRAKE37.md)

**Soru** — Aynı programın kendi yüzey tahmini, merkezdeki geçerli iki artımı birden kaydırdığında bu kaymanın renkten bağımsız kısmını geri alabilir miyiz? Önceki iki programla yapılan CPU karşılaştırması bunu tek başına kanıtlamıyor.

Güç 3,00 ve Keel38 gövdesi. [Geçerli hareket koşulu](RUDDER34-PLAN.md) aynı kalır. V3, kendi önceki gösterimi, temiz eş, başka program veya sonraki kare hesapta kullanılmaz. Örtülü veya yeni görünmüş merkezde geçersiz geçmiş varken uygulanmaz. Ayrıntı, efekt, ton, stil ve geçmiş yazımı değişmez. Yalnız son gösterimden önce iki ölçüm arasındaki ortak ışık bileşenini tahmin et. Üç adayda da karşıt renk farkını korumanın yeni sıçramayı önlemesi bekleniyor. Eski sıçramayı çözdüğü iddia edilemez.

İlk ve ikinci merkez ölçümleri P,Q, yüzey sonrasındaki karşılıkları A,B. Normalize değerler birim aralığa kırpılır. S(z) üç kanalın aritmetik ortalaması. Bir RGB vektörünün eşit kanallı doğruya dik izdüşümü her kanala S verir. Hız ve yön eşiği eklenmez.

1. **Sill**. İkinci ölçümün ortak hatası S(Q−B). İki artım toplamı güvenilir olduğunda en küçük kareler tahmini.
2. **Lintel**. Her artımın aynı ortak düzeltmeye gerek duyduğunu kabul et. Birinci ve ikinci birikmiş hatayı a ve 2a ile açıkla. ||P−A−a||² + ||Q−B−2a||² en küçük olsun. Son konumda 2a = (2S(P−A)+4S(Q−B))/5.
3. **Jamb**. İki ölçümün desteklediği ortak sapma yönünü koru. Birinci ölçümün iki katı ve son ölçüm aynı işaretli ise daha küçük mutlak sapmayı seç. Zıt işaretlerde birikmiş ortak hata desteği yoktur.

## Saklama ve doğrulama

Tam V4 gösterim dönüşümünü bir kere uygula. Ton ve karşıt renk formülü olduğu gibi kalır. Ortak düzeltmeyi RGB8 biriminde en yakın tam sayıya yuvarla, uçları aşmayacak ortak aralığa kırp. Kaydırma öncesinde veya sonrasında FP16 saklamasının bir kanalda farklı tam sayıya götürebildiği yerde işlemi yapma. Kanal başına RGB8 biriminde yarım kod sınırına en küçük mesafe, iki değerin büyüğünün 1/1024'ü artı 1/32768 kodu kesin aşmalı. İlk terim bir tam FP16 aralığı için, ikinci terim alt normal ve küçük aritmetik farklar için pay. Saklama biçimi hakkında tek başına garanti değildir. FP16'ya en yakına ve sıfıra doğru dönüşüm mikro sınamaları, sonra RGB8 eşlik denetimi gerekir.

İlk sekiz alan denetimi sonrası Harbor'a öncelik ver. Koyu frende V3 ve Keel38 ile aynı adreste enerjiyi ölç. Ana ölçülerde yeni kayıp, temiz çıktı değişimi ve renk kayması aranır. Kodlanmış karşıt renk eşliğini her iki akışta ayrıca ölç. 44, 52 ve ayrı Drift tekrarında aynı üç derlemeyi kullan. Önceki programların sonuçlarını bu satırlara aktarma. PRISM37 seçiminde bu seri yoktur. 2,00 ve 1,00 bekliyor.
