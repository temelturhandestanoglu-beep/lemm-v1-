# Çapraz açılma deneyi • 15 adayın sonucu

**Hiçbir aday bütün koşulları karşılamadı.** Firm, hem ham hem yuvarlanmış ölçümde 48 koşulun her birinde izi ve toplam değişimi V3'ün altına indiren tek yeni adaydı. FP16 → RGB8'de ortalama iz %20,55, toplam değişim %20,82 azaldı. Buna karşılık 15 koşulda tepe hatası arttı. En büyük artış 45 Hz'de, sert dokuda, `fine` vekilinin 0. başlangıç fazında görüldü. V3'ün 19 kodluk tepe hatası Firm'de 24 koda çıktı.

[Ön kayıt ve kontrol ölçümleri](BLIND.md) ile dört aday grubunun kaynakları `b06c126` sürümünde sabitlendi. Üç sabit duvar, iki vekil model, iki başlangıç fazı ve dört hızla aday başına 48, toplam 720 karşılaştırma yapıldı. V3 ve Shield her koşulda [kontrol kaydıyla](evidence/blind-controls.json) eşleşti. [Ayrıntılı sonuçlar](evidence/blind.json) her yöntemin her koşuldaki ölçülerini, örnek sayılarını ve kaynak özetlerini içeriyor.

## İz ve zamansal değişim

İz, duvarın açılmasından sonraki ilk üç karede nesneli ve boş akışların ortalama mutlak RGB farkı. Değişim bu hatanın ardışık karelerdeki mutlak değişimi. Koşulların ağırlığı eşit. Birim 8 bit kod. RGB8 sütunlarında önce FP16'ya dönüştürme, ardından 8 bite yuvarlama var. Parantezdeki sayı, 48 koşuldan kaçında ilgili ölçünün V3'ü aştığını gösteriyor.

| Yöntem | Ham iz | Ham değişim | RGB8 iz | RGB8 değişim |
| --- | ---: | ---: | ---: | ---: |
| V3 | 0,90127 (0) | 2,48117 (0) | 0,90058 (0) | 2,48075 (0) |
| Shield | 0,42235 (2) | 1,09870 (0) | 0,42038 (0) | 1,09282 (0) |
| Solo | 0,90758 (23) | 2,58188 (43) | 0,90620 (26) | 2,57924 (43) |
| Union | 0,89145 (18) | 2,55808 (41) | 0,88883 (17) | 2,55197 (40) |
| Secant | 0,84930 (12) | 2,46748 (25) | 0,84675 (13) | 2,46163 (25) |
| Plain | 1,05046 (48) | 2,86111 (48) | 1,04223 (48) | 2,84137 (48) |
| Level | 1,02339 (48) | 2,80086 (48) | 1,01477 (48) | 2,78023 (48) |
| Ratio | 1,02966 (48) | 2,79335 (48) | 1,02127 (48) | 2,77203 (48) |
| LocalFit | 0,99867 (47) | 2,73081 (43) | 0,99268 (47) | 2,71837 (43) |
| Grad | 0,93547 (24) | 2,59506 (24) | 0,93200 (25) | 2,58782 (24) |
| Track | 0,91648 (24) | 2,54488 (24) | 0,91480 (23) | 2,54249 (24) |
| Tangent | 0,84097 (12) | 2,32644 (18) | 0,84048 (12) | 2,32549 (18) |
| Firm | 0,71784 (0) | 1,96578 (0) | 0,71552 (0) | 1,96423 (0) |
| Arc | 0,76664 (7) | 2,21567 (14) | 0,76609 (7) | 2,21224 (12) |
| Bow | 0,75064 (5) | 2,19083 (10) | 0,75085 (5) | 2,18849 (10) |
| Span | 0,73485 (5) | 2,16636 (7) | 0,73476 (3) | 2,16296 (7) |
| Impulse | 0,82072 (8) | 2,33536 (9) | 0,81996 (10) | 2,33638 (13) |

## Gerilemeler ve yeni olaylar

İlk yedi sayısal sütun FP16 → RGB8'de V3'ü aşan koşul sayısıdır. Alan, en az bir kanaldaki hatanın iki kodu geçtiği örnek oranıdır. Kontrol hiç örtülmemiş merkezlerdeki farkı, kalıntı 4–6. kareleri gösterir. İşaret sütunu, hata yön değiştirdiğinde toplam değişime eklenen payın arttığı koşulları sayar.

Son iki sütun tekil olayları sayar. Yeni alan için 87.744 iz örneğinde V3 iki kodu aşmazken adayın bu eşiği aştığı konumlara bakılır. Yeni adım için 73.296 geçişte V3'ün üç RGB ekseninde de sabit kaldığı 15.440 örnekten kaçında adayın adımının bir kodu aştığına bakılır. Aynı koşulda birden çok ölçü gerileyebilir.

| Yöntem | Alan | Tepe | Renk | Kontrol | Kalıntı | Büyüme | İşaret | Yeni alan | Yeni adım |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Shield | 0 | 1 | 0 | 13 | 4 | 17 | 0 | 217 | 19 |
| Solo | 2 | 33 | 26 | 23 | 7 | 0 | 22 | 959 | 0 |
| Union | 0 | 33 | 28 | 22 | 6 | 0 | 11 | 962 | 0 |
| Secant | 12 | 24 | 15 | 1 | 2 | 0 | 0 | 1421 | 23 |
| Plain | 48 | 46 | 48 | 46 | 8 | 48 | 32 | 2554 | 34 |
| Level | 41 | 37 | 44 | 46 | 10 | 48 | 31 | 2077 | 18 |
| Ratio | 48 | 34 | 29 | 48 | 11 | 48 | 33 | 3213 | 39 |
| LocalFit | 48 | 26 | 28 | 46 | 8 | 45 | 33 | 2506 | 14 |
| Grad | 29 | 16 | 24 | 31 | 7 | 22 | 24 | 1723 | 0 |
| Track | 24 | 8 | 0 | 20 | 5 | 17 | 24 | 1199 | 0 |
| Tangent | 2 | 7 | 0 | 2 | 5 | 8 | 24 | 531 | 0 |
| Firm | 0 | 15 | 0 | 1 | 4 | 11 | 0 | 599 | 26 |
| Arc | 0 | 6 | 0 | 1 | 1 | 1 | 0 | 1257 | 0 |
| Bow | 0 | 6 | 0 | 1 | 0 | 1 | 0 | 1390 | 1 |
| Span | 0 | 7 | 0 | 0 | 0 | 1 | 0 | 1531 | 0 |
| Impulse | 12 | 3 | 1 | 2 | 2 | 0 | 0 | 942 | 0 |

## Span'da değişim neden arttı?

Span'ın toplam değişiminin arttığı yedi koşulun tümü `wide` vekilinde, beşi 30 Hz'de görüldü. Yedisinde de hata büyümesi ve işaret değişimi azaldı. Artışı hata sönmesindeki fark oluşturdu. En büyük örnek düz duvarda, 30 Hz'de, 0. başlangıç fazındaydı.

| Ölçü | Span eksi V3, kod |
| --- | ---: |
| Büyüme | −0,011628 |
| Sönme | +0,354005 |
| İşaret değişimi | −0,221361 |
| Toplam | +0,121016 |

Hatanın hızlı sönmesi bu yedi koşuldaki toplam artışı açıklıyor. Span'ın ayrıca üç düz duvar koşulunda izi arttı. Şeritli zeminde `wide` vekili, 1. başlangıç fazı ve 30 Hz ile tepe hatası 10 koddan 14'e çıktı. Toplam alan oranı hiçbir koşulda artmasa da V3'ün eşiği aşmadığı 1.531 örnekte Span iki kodu aştı.

Bu deney yeni bir sentetik sahnede CPU davranışını sınadı. Aynı geometrinin farklı koşullarını ayrı oyun kayıtları gibi değerlendirmemek gerekir. Bu sonuçlarla ayarlanacak sonraki adaylar için yeni, görülmemiş örnekler gerekir.
