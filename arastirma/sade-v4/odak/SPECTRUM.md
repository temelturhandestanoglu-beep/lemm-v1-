# 16. seri · Kanal kontrastı ve eksik geçmiş

**Dört aday da reddedildi.** Iris, 18 ışık geçişinin 16’sında V3’e göre daha az iz bıraktı. En büyük gerileme, ikinci vekil ağda koyu duvardaki iki karelik parlamanın sonunda oldu. Düz koyu duvar dalgalanması da ortalamada %6,58 arttı. Yeni yöntemlerin tamamı üç stilli N3 karşılaştırmasında V3’ün gerisinde kaldı. V3 kullanımda kalıyor.

[Ön tasarım](SPECTRUM-PLAN.md) · [Katsayılar](SPECTRUMFIT.md) · [Sabit görüntü](SPECTRUMENERGY.md) · [Renk adımları](SPECTRUMROUND.md) · [Bağımsız sınav](CHASE.md) · [Parite](SPECTRUMPARITY.md) · [Tekrar](SPECTRUM-REPLAY.md)

## Yazılımsal Vulkan

İki vekil ağ, düz ve renkli duvarda 30, 45, 60 ve 90 Hz giriş. İz ve dalgalanmada düşük değer iyi. Işık, olay bitiminden sonra altı karenin hatası. [Ölçümler](evidence/spectrum_motion.json) ve [karelere göre ışık](evidence/spectrumlight.json).

| Yöntem | Düz iz | Dalga | Doku iz | Dalga | Renkli iz | Dalga | Işık |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,09646 | 0,07458 | 0,82018 | 0,64926 | 0,40768 | 0,43249 | 0,71453 |
| Shield | 0,10645 | 0,10023 | 0,63933 | 0,63797 | 0,34247 | 0,47808 | 0,52756 |
| Galena | 0,05127 | 0,05654 | 0,49929 | 0,54583 | 0,32067 | 0,39964 | 0,70599 |
| Prizm | 0,08559 | 0,07949 | 0,58480 | 0,64681 | 0,38369 | 0,44948 | 0,39004 |
| Amber | 0,08914 | 0,09409 | 0,56484 | 0,62342 | 0,39403 | 0,49542 | 0,40376 |
| Iris | 0,08559 | 0,07949 | 0,58480 | 0,64681 | 0,38369 | 0,44948 | 0,38823 |
| Topaz | 0,08914 | 0,09409 | 0,56484 | 0,62342 | 0,39403 | 0,49542 | 0,40376 |

Iris’in V3’e göre ortalama izi düz duvarda %11,27, dokuda %28,70 ve renkli duvarda %5,88 azaldı. Düz duvarda sekiz koşuldan ikisinde iz, altısında dalgalanma kötüleşti. Renkli duvarda dalgalanma %3,93 arttı. Koyu doku dalgalanması yalnız %0,38 azaldı. Galena’nın bu altı ölçümdeki ortalamaları da daha iyi.

[15. seride](GAP.md) eksik katkı için bağımsız ikinci bir çıkış hesaplanıyordu. Bu kez P ve Q, gözlenebilen f katkısına göre güncellenip renk hesabı yalnız bir defa yapıldı. Işıkta ilk kare ortalaması Galena’da 3,56206, Iris’te 1,58065, V3’te 3,45956 koddu. Merkez modeli de değiştiği için Galena ile fark tek başına doldurmaya bağlanamaz.

Iris ışık ortalamasında %45,67 iyileşti. İkinci ağda koyu duvar karardığında altı kare ortalaması 0,09221’den 0,39896’ya, iki karelik parlama sona erdiğinde 0,34018’den 0,81489’a çıktı. Son durumda ilk iki kare V3’te 0,68892 ve 1,35216, Iris’te 2,39376 ve 2,45764. Tepe kanal hatası 8’den 11’e çıktı.

## Renk, ayrıntı ve sabit referans

Tek bir Witcher 3 sahnesinin üç stili. 96 bölge eğitimde, 288 bölge katsayı hesabının dışında. Bu ikinci grup geçmiş serilerde de görüldü. Bağımsız bir ikinci oyun veya hareketli NVIDIA kaydı yok.

| Yöntem | N1 | N3 | N3 kayıp / 288 | Renk 192 | Renk 2.304 | Boş 2.304 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,61032 | 4,05875 | 0 | 0 | 0 | 0 |
| Shield | 8,77165 | 3,52203 | 104 | 196 | 2.862 | 4.644 |
| Galena | 7,69359 | 4,04997 | 204 | 256 | 4.382 | 6.454 |
| Prizm | 7,72507 | 4,13123 | 209 | 266 | 4.976 | 7.636 |
| Amber | 7,57032 | 4,48575 | 248 | 266 | 4.926 | 7.702 |
| Iris | 7,72507 | 4,13123 | 209 | 70 | 552 | 470 |
| Topaz | 7,57032 | 4,48575 | 248 | 68 | 670 | 822 |

Prizm ve Iris’in durağan çıkışları birbirinin aynısı. Amber ve Topaz da aynı şekilde eşleşiyor. Korunan ortak hareket düzeltmesi Prizm’den Iris’e geçerken 192 çizgi koşulunda 266 olayı 70’e, Amber’den Topaz’a geçerken 266 olayı 68’e indirdi. Kalan olaylar sıfır şartını karşılamıyor. [32.768 merkezde](evidence/spectrumprobe.json) tam güvende yalnız P değişince dört adayda da yeni adım görülmedi. Yalnız Q değişince Prizm ve Iris’te 301, Amber ve Topaz’da 517 olay oluştu. Son renk sınırı ve ara basamaklar birlikte incelenmeli.

## İki işlemci sahnesinin farklı sonuçları

Önceki [saç ve parlama sahnesinde](evidence/glint_spectrum.json) Iris ilk açılma izini 1,3259’dan 1,1492’ye indirdi. RGB hatası 1,7454’ten 2,3418’e çıktı ve 32 koşulun tamamında arttı. Yeni [sürgü ve hareketli gölgede](CHASE.md) ilk açılma izi 3,7991’den 4,0941’e çıktı. İki sahnede de son duruştaki RGB hatası dört aday için 32 koşulun tamamında arttı.

Yeni sahnede Iris’in en büyük 5 × 5 alan kaybı 36 × 24, 60 Hz, ince vekil, faz 0 ve doğru vektörlerle 22. karede (14, 7) merkezinde oluştu. RMS hatası 5,80303’ten 16,16650’ye çıktı. En büyük tam kare artışı 48 × 32, 36 Hz’de 24. karede 5,30441’den 10,22422’ye çıktı. En yüksek tek piksel artışı 36 × 24, 36 Hz, 22. kare (24, 17) noktasında 18’den 38’e çıktı. İndisler sıfırdan başlıyor.

[43.200 karelik kamera tekrarında](evidence/long_spectrum.json) Iris duruştaki zamansal hatayı doğru vektörlerle 0,70733’ten 0,53059’a, bozuk vektörlerle 1,13909’dan 0,86030’a indirdi. İki grupta da bu ölçünün gerilediği koşul yoktu. Buna karşılık RGB hatası doğru vektörlerle 5,33299’dan 7,18179’a, bozuk vektörlerle 5,45264’ten 7,21688’e çıktı. Dört yöntem de her iki duruş grubunda 32 koşulun tamamında daha yüksek RGB hatası verdi.

## Maliyet ve sonraki soru

[Statik aritmetik sayımı](evidence/cost-spectrum.json) V3’te 10.754, Prizm’de 10.966, Amber’da 11.055, Iris’te 10.983 ve Topaz’da 11.072. Okuma, yazma ve bariyerler 674, 131 ve 15 olarak kaldı. Aritmetik sayımındaki artışın fiziksel GPU süresine etkisi bilinmiyor. Gerçek RX 9070 XT oyun ölçümü, düşük yüzdelikler, kare süreleri, giriş gecikmesi, mikro takılma ve uzun süreli donanım kararlılığı eksik.

Sonraki deneyde eksik gözlemin gerçekte hangi ağırlıkla hesaba katıldığını ayır. Tüm P ve Q çiftini tekrar karıştırmanın kısmi güvende eldeki katkıyı iki defa azaltıp azaltmadığını sınamak gerekiyor. N1 ve N3 arasındaki zorunlu maliyeti [ideal alt sınırla](ORACLEBOUND.md) karşılaştır. Yalnız eğitim bölgelerinde öğren. Önceki hiçbir zayıflık kendiliğinden kapatılmıyor.
