# Aynı değişim bir duvarın açılması da ışığın sönmesi de olabilir

[Ön kayıt](PRELIGHT-PLAN.md) · [CPU deneyi](prelight.py) · [Dört test](test_prelight.py) · [Kayıt](evidence/prelight.json)

**Beş konumun iki andaki RGB değerleri olayın türünü her zaman belirlemiyor.** Geçmişteki u görüntüsünden güncel v görüntüsüne giden aynı beşli iki kez verildi. Birinde nesne çekildi ve gerideki yüzey göründü. Diğerinde görüntüyü ışık değiştirdi. Ek katsayı için sentetik hedefler sırasıyla 0 ve 1. Bunun her durumda en iyi oyun çıkışı olduğu varsayılmıyor. Deney, olayların girdiden ayrılıp ayrılamayacağını sınar.

Sadece u ve v'yi kullanan her belirlenimci yöntem iki gözleme aynı w ∈ [0,1] değerini verir. Çiftin ortalama mutlak hatası (w+1−w)/2 = 1/2, ortalama karesel hatası (w−1/2)²+1/4 olur. Bu sonuç yalnız iki etikete aynı ağırlığı veren özdeş girdi çiftleri içindir. Ek geometri, yüzey kimliği veya başka bilgiler kullanan bir yönteme genellenemez.

## Bir kare daha eklenirse

İlave t gözlemi, tek yönlü ışık değişiminde u'ya, kapanıp açılmada v'ye eşit. Gürültü yalnız bu ilave gözleme eklendi. Son satırdaki yanlış konum deneyi aynı gruptaki başka bir merkezin t değerini kullandı. Giriş kodu cinsinden d = u−t, e = v−u. Beş konumun 15 kanalını aynı vektörde ele aldık.

    r = kırp(−2 d·e / (‖d‖² + ‖e‖² + 30 × 0,75²), 0, 1)
    w = B × (1−r)

B, [beş konumlu önceki tanı](LIGHTCOHERENCE.md). Geri dönen bir hareket d ≈ −e olduğunda r büyür. Duvarın tekrar görünmesi ve **gerçek bir parlamanın sona ermesi** birlikte v, u, v dizisini verebilir. Bu durumda t de iki etiketi ayırmaya yetmez. Hata hesabına üçüncü olay olarak eklenen parlama, duvara dönüşle aynı girdileri alır ve hedefi 1'dir.

## Sonuçlar

Dört dağılımda 4.096'şar merkez. Aşağıdaki her hücrede önce eşit ağırlıklı tek yönlü ışık ve açılma çiftinin ortalama mutlak hatası, ardından ayrı tutulan geçici parlama için ortalama yanlış bastırma var. Düşük daha iyi. Bunlar boyutsuz katsayı hataları. RGB8 görüntü hatalarıyla karşılaştırılamaz.

| Gözlem | Düz | Mikro doku | Kazanç | Renkli ışık |
|---|---:|---:|---:|---:|
| B | 0,50000 / 0,00101 | 0,50000 / 0,00131 | 0,50000 / 0,00426 | 0,50000 / 0,00052 |
| D | 0,50000 / 1,00000 | 0,50000 / 0,14988 | 0,50000 / 0,10853 | 0,50000 / 0,14887 |
| E | 0,50000 / 0,00101 | 0,50000 / 0,01150 | 0,50000 / 0,14374 | 0,50000 / 0,01060 |
| t doğru | 0,00101 / 0,99900 | 0,00116 / 0,99900 | 0,00253 / 0,99920 | 0,00046 / 0,99960 |
| t + 1 kod gürültü | 0,00502 / 0,99803 | 0,00523 / 0,99803 | 0,00635 / 0,99844 | 0,00326 / 0,99921 |
| t + 4 kod gürültü | 0,02072 / 0,98540 | 0,02084 / 0,98543 | 0,02053 / 0,98821 | 0,01314 / 0,99397 |
| t + 16 kod gürültü | 0,10296 / 0,86455 | 0,10319 / 0,86490 | 0,09892 / 0,87850 | 0,07198 / 0,92379 |
| t yanlış konum | 0,49774 / 0,44029 | 0,49768 / 0,43845 | 0,50163 / 0,38717 | 0,50066 / 0,46004 |

Hatasız t ile ilk iki tür kolay ayrılıyor. Geçici ışık için bastırma 0,999 veya daha yüksek. Yalnız ilk iki olaya bakıp bu yaklaşımı başarılı saymak ışık cevabındaki kaybı gizlerdi. Konum yanlışsa ortalama hata yeniden yaklaşık 0,5 oluyor. Sonuç iki kareden eski bir renk tamponu eklemeyi gerekçelendirmiyor. Geçerli hareket ve görünürlük bilgisine ihtiyaç var. Bu CPU deneyiyle V4'e ek okuma veya geçmiş durumu eklenmedi.
