# Sade 3,00 · Renk duyarlılığı ve ışık geçişleri

**V3 kullanımda kalıyor.** Helium’un iz ve dalgalanma ortalamaları koyu düz yüzeyde V3’ten %46,85 ve %24,19 daha düşük. Aynı adayda ani ışık hatası %27,87 artıyor. İnce çizgilerde V3’ün iki renk farkı sabitken 470 yeni adım var. [Dört aday da elendi](evidence/nullspace_regressions.json). 2,00 ve 1,00 bağımsız değerlendirmeye açılmadı. [Tekrar komutları ve 28 işin kapsamı](NULL-REPLAY.md).

## Renk yönlerinin ayrılması

X giriş, P birinci ve Q ikinci ara görüntü. [Yöntem](SENSITIVITY.md) yalnız 96 eğitim bölgesinde 6.614.692 tek kodluk değişimden, kanal farklarını en az oynatan doğrultuları hesaplar. P değişirken X ve Q sabitse dört modelde de geçmişsiz, tam güvenli ve henüz sınırlanmamış çıkışın R−G ve B−G değerleri korunur. [Kod](nullmodel.py) ve [gölgelendirici](nullshader.py) aynı katsayıları kullanır. V3 ayrı karşılaştırma yolunda kalır.

## Yazılımsal Vulkan

[Ham kayıtlardan türetilen ortalamalar](evidence/nullspace_motion.json). İz ve dalgalanma ilk iki sütunda düz koyu, sonraki ikisinde dokulu koyu, son ikisinde renkli duvar içindir. Düşük değer iyi. Son sütun 18 ışık koşulunda ilk altı karenin ortalama mutlak hatasıdır. Hareketli sahnelerin hedefi aynı yöntemin nesnesiz veya olaysız eşidir.

| Yöntem | Düz iz | Dalga | Doku iz | Dalga | Renkli iz | Dalga | Işık |
|---|---:|---:|---:|---:|---:|---:|---:|
| V3 | 0,09646 | 0,07458 | 0,82018 | 0,64926 | 0,40768 | 0,43249 | 0,71453 |
| Shield | 0,10645 | 0,10023 | 0,63933 | 0,63797 | 0,34247 | 0,47808 | 0,52756 |
| Ochre | 0,06554 | 0,07224 | 0,61941 | 0,61204 | 0,33694 | 0,42569 | 0,62003 |
| Ellipse | 0,04964 | 0,05868 | 0,52098 | 0,54260 | 0,31539 | 0,40766 | 0,79133 |
| Basalt | 0,07498 | 0,09958 | 0,50256 | 0,54410 | 0,30571 | 0,39418 | 1,12031 |
| Lumen | 0,07627 | 0,06083 | 0,49211 | 0,53934 | 0,31062 | 0,39438 | 0,97939 |
| Helium | 0,05127 | 0,05654 | 0,49929 | 0,54585 | 0,32067 | 0,39964 | 0,91368 |
| Horizon | 0,08253 | 0,07065 | 0,49933 | 0,55201 | 0,32086 | 0,40885 | 0,87314 |

Helium’da düz koyu yüzeyde sekiz koşulun birinde iz, ikisinde dalgalanma arttı. Dokulu koyuda her iki ölçüde gerileme yok. Renkli duvarda sekiz koşulun üçünde dalgalanma yükseldi. Aynı adayın ışık hatası 18 koşulun 10’unda yükseldi. Koyu yüzeyde iki aydınlanma düzeldi, iki kararma ve iki parlama kötüleşti. Renkli yüzeyin altı koşulu düzeldi. Orta parlaklıktaki altı koşulun tamamı kötüleşti.

### En büyük ışık kaybı

[Dört yöntemde ortak karşı örnek](evidence/nulllight.json) ikinci ağın orta parlaklıkta iki karelik parlaması. `flash5` etiketinde sahne sıfırdan sayılan 3 ve 4. karelerde parlar, 5. karede normale döner. Aşağıdaki ilk sütun tam dönüş anı. Her yaşta aynı 77.044 piksel izlendi. Dördüncü, beşinci ve altıncı karede bütün satırlardaki hatalar sıfır. Tepe, bütün yaşlardaki en büyük mutlak kanal hatası.

| Yöntem | İlk | İkinci | Üçüncü | Altı kare | Tepe |
|---|---:|---:|---:|---:|---:|
| V3 | 5,76240 | 3,02234 | 0 | 1,46412 | 10 |
| Shield | 2,76830 | 2,86507 | 0 | 0,93889 | 7 |
| Relief | 2,30768 | 3,44189 | 1,54644 | 1,21600 | 10 |
| Ochre | 4,24007 | 2,75245 | 1,53913 | 1,42194 | 10 |
| Ellipse | 10,02109 | 1,74542 | 1,54122 | 2,21796 | 15 |
| Basalt | 15,17480 | 1,87521 | 1,53976 | 3,09830 | 21 |
| Lumen | 12,88305 | 1,95828 | 1,54631 | 2,73127 | 19 |
| Helium | 11,66683 | 2,09957 | 1,54355 | 2,55166 | 18 |
| Horizon | 10,79198 | 2,31062 | 1,54364 | 2,44104 | 17 |

## İşlemci tanıları

[Bağımsız sınav](NULLPROBE.md) 32.768 ortak merkez, altı ayrı tek kod değişimi ve üç düzen içeriyor. X ve Q sabit, tam güven ve merkez farkı sıfırken, renk farkları değişmeyen 162.196 V3 karşılaşmasında Basalt, Lumen, Helium ve Horizon sırasıyla 0, 0, 1 ve 0 yeni adım üretti. Yalnız Q değişince V3’ün renk farklarının sabit kaldığı 2.424 karşılaşmada sırasıyla 324, 458, 562 ve 446 adım çıktı. [Ortak RGB kaydırması](PROJECTION.md) P değişiminde eğitim kayıtlarındaki aşımı sıfırladı. Üç model bu kez eğitim kısıtlarını geçemedi.

[192 çizgi koşulu](evidence/nullparts.json) önceki merkez farkının bilinmediği işlemci yolunu kullanır. Güven tam ve geçmiş yaşı sıfır. İlk sayı asıl modeldeki yeni renk adımları. [Sonraki beş sayı](evidence/nullgap.json) geçmiş düzeltmesini kapatıp yalnız ışık teriminin payını 0 ile 1 arasında değiştirir. Eşik bütün sütunlarda V3 renk farkları sabitken bir kodun aşılmasıdır. Tam güvenli özgün çizgi deneyinde bu pay zaten sıfır. Geçmiş kapalı ve merkez hesabı eşitliğini ikinci bir olumlu kanıt saymıyoruz.

| Yöntem | Asıl | 0 | 0,25 | 0,50 | 0,75 | 1 | Asıl 2.304 koşul |
|---|---:|---:|---:|---:|---:|---:|---:|
| Basalt | 504 | 58 | 152 | 280 | 438 | 656 | 7.342 |
| Lumen | 484 | 34 | 132 | 308 | 476 | 656 | 7.450 |
| Helium | 470 | 40 | 144 | 304 | 414 | 656 | 7.452 |
| Horizon | 536 | 32 | 158 | 352 | 416 | 656 | 7.394 |

[48 yarı saydam akışta](NULLVEIL.md) Horizon’un geçmiş düzeltmesini kapatmak yeni renk olaylarını 246’dan 161’e indirirken zamansal RMS hatasını 1,9776’dan 2,8879’a çıkardı. Son sabit bölümde dört aday da 48 akışın tamamında V3’ün gerisinde. Örneğin Helium’un 48 × 27, 72 Hz, geniş vekil ve bozuk hareket rehberinde 26. karede (29, 14) merkezli 5 × 5 bölge hatası 0,6955’ten 6,9903’e çıktı. Büyüme, sönme ve işaret değişimi ayrı kaydedildi. Sönme büyüklüğü tek başına kayıp sayılmaz. İlk ve ikinci izin, toplam değişimin, büyümenin ve ters yöndeki geçişin eşikleri korunur.

[43.200 karede](evidence/long_nullspace.json) her biri 24 saniyelik 32 kamera koşulu tekrarlandı. Geçerli rehberle duruşta Helium’un zamansal hatası 0,70733’ten 0,46753’e düştü. RGB hatası 5,33299’dan 7,06337’ye çıktı. Dört adayda da duruşun RGB hatası 32 koşulun tamamında arttı.

## NVIDIA ve maliyet sınırları

[288 ayrı bölge](NULLENERGY.md) aynı The Witcher 3 sahnesinin üç stilinden gelir. N3 hatası V3’te 4,05875, Helium’da 4,04997. Helium 204 bölgede geriledi. N1 hatası 7,61032’den 7,69359’a yükseldi. [Materyal ölçümleri](evidence/material_nullspace.json) ile bu sabit görüntüler farklı oyunlarda hareket, gerçek derinlik ve malzeme doğruluğunu ispatlamıyor.

[Beş grupta](evidence/parity_nullspace.json) toplam 23.766.912 kanal karşılaştırmasında ham fark 0,0001 eşiğini aşmadı. FP16 ardından RGB8’te Basalt, Lumen, Helium ve Horizon için sırayla 2, 0, 4 ve 0 kanal ayrımı var. [Statik sayımda](evidence/cost-nullspace.json) Helium’un 674 okuma, 131 yazma ve 15 bariyeri değişmedi. Aritmetik komut sayısı 10.754’ten 10.973’e çıktı. Ölçülmemiş FPS, düşük yüzdelikler, kare süreleri, mikro takılma, giriş gecikmesi ve uzun süreli fiziksel kararlılık başarı sayılmıyor. Eşlenmiş NVIDIA hareket kaydı ve RX 9070 XT üzerinde gerçek oyun doğrulaması gerekiyor.
