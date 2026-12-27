# Yarı saydam katmanlar ve kamera duruşları · 3,00 CPU sınavı

## Ölçümden önce sabitlenen içerik

[Analitik sahne](veil_scene.py) önceki görüntülerden ayrı üretildi. Girdiler, rehberler ve ölçüm maskelerinin SHA-256 özeti `b85cb57907ca44ce495be5c4bc07e9d04fa77699d0fc8fe2c37014b7c48b146f`. Sahne dosyasının özeti `0c846f267eefa11a5ca9bea2a0a1665e988455980a3cb43c6ae3f0a00a73b504`. `python3 -B veil_scene.py` yalnız geometrinin denetimlerini çalıştırır. Bu bölüm yazılırken aday sonuçlarına bakılmadı.

Koyu dokulu duvarın önünde bir yönde delikli bakır renkli örtü, diğer yönde yüzeyi çizgili mavi film hareket eder. İki katmanın da geçirgenliği konuma göre değişir. Arkadan öne doğru alfa bileşimi uygulanır. Kamera 1/6 saniye çapraz hareket eder, 1/12 saniye durur, 1/4 saniye ters yönde ilerler ve tekrar durur. Mavi film bu anda durur. Bakır örtü 7/12 saniyede çıkar. Son 1/6 saniyede kamera, kalan film ve duvar sabittir. Hareketli kayıt, aynı kamera yolunu izleyen iki katmansız duvar kaydıyla eşlenir.

32 × 18 ve 48 × 27 piksel, 36 ve 72 kare/sn, iki vekil ağ, iki faz ve üç hareket rehberi toplam 48 koşul verir. Her akışta dört başlangıç karesi ve 3/4 saniyelik olay var. Görüntülü kayıtlarda 2.136 kare ve 1.999.296 piksel, boş eşleriyle birlikte 3.998.592 piksel işlenir.

- `dominant` için en yüksek etkin alfa ağırlığına sahip yüzeyin önceki kareye giden gerçek vektörü kullanılır. Bu tek vektör aynı pikseldeki bütün katmanların hareketini açıklayamaz.
- `late` aynı ekran konumundaki bir önceki kare rehberini kullanır.
- `broken` baskın vektörü en yakın tam piksele yuvarlar. Baskın katmanın değiştiği kenarlarda ve seçili 5 × 3 karolarda vektör sıfırdır. Aynı kural boş duvara da uygulanır.

## Önceden belirlenen ölçüler

V3, Shield, Settle, Ochre, Axial ve dört yeni aday aynı on alanlı akış girdisiyle karşılaştırılacak. V3 çıktısı yalnız ölçüme girer. Hedef o karedeki birleşik görüntüye aynı vekilin art arda üç kez uygulanmasıdır. Ham 8 bit birim ile FP16 → RGB8 ayrı tutulacak. Önceki sınavların eşikleri korunacak.

İlk dört kare ile dıştaki beş piksel hariç 798.984 gözlem var. RGB ortalama mutlak hata ve RMS, işaretli hatanın baskın hareketle taşınmış önceki hatadan farkı, R−G ve B−G hataları ve parlaklık ölçülecek. Tek pikselin en yüksek mutlak kanal hatası, kare RMS, 5 × 5 penceredeki işaretli kanal ortalamalarının RMS değeri ve en yüksek renk farkı hatası taranacak. Yöntemin kendi tepesi ile aynı konumda V3’e göre en büyük artış ayrı kaydedilecek.

İki katmanın aynı anda görüldüğü 24.912 nokta, ilk tamamen açık 18.912 nokta, iki frenleme anı ve son sabit 177.552 nokta ayrıca incelenecek. Son sabit bölümde film ile açık duvar ayrılacak. Tamamen açık alanlarda eşli iz, V3 en çok iki kod verirken iki kodu aşan yeni alanlar ve iki karede de açık noktalarda V3’ün renk adımı sıfırken bir kodu aşan yeni renk adımları sayılacak. Son sabit görüntüde çıkışın renk değişimi ayrıca denetlenecek.

Bu sentetik test yalnız doğruluk tanısı içindir. Gerçek donanım performansı, NVIDIA görüntüsü veya oyun kalitesi hakkında tek başına karar verdirmez.

## Sonuç

**Yeni yöntemlerin hiçbiri geçmedi.** Dördünde de akışın tamamındaki zaman hatası 48 koşulun hiçbirinde V3’ü aşmadı. Buna karşılık son sabit görüntünün RGB hatası Sector ve Canal’da 48, Ellipse ve Quartz’ta 36 koşulda yükseldi.

Quartz’ın tüm akıştaki ortalama RGB hatası 2,4640 koddu. Son sabit bölümde açık duvar hatası V3’ün 1,6514 kodundan 1,5200’e düştü. Filmin altındaki hata ise 3,0848’den 3,4283’e çıktı. En büyük 5 × 5 artışı 48 × 27, 72 kare/sn, `wide`, faz 0 ve kusurlu vektörlerle 26. karede (29, 14) merkezinde görüldü. V3 0,6955 ve Quartz 7,1217 kod verdi.

[Ham ölçüm kaydı](evidence/veil.json) bütün yöntemleri ve koşulları içeriyor. Yeni adaylar `8b0e8a86d326323adbda22205acf3a4b2f613249` sürümünde donduruldu. Bu sonuçlar yukarıdaki tanıma eklendi.

### Güncel hedefe göre hata

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,6235 | 3,8279 | 2,8233 | 2,6332 | 1,4036 | 2,2504 |
| shield | 2,4398 | 3,4681 | 2,3797 | 3,6046 | 1,5903 | 1,7378 |
| settle | 1,3275 | 2,0914 | 1,6402 | 1,7142 | 0,9704 | 1,0360 |
| ochre | 2,7534 | 3,8017 | 2,0340 | 3,2100 | 1,4374 | 2,2540 |
| axial | 2,3359 | 3,6712 | 2,0904 | 2,5454 | 1,3156 | 1,9631 |
| sector | 2,6205 | 3,5807 | 1,9938 | 2,5818 | 1,3245 | 2,2434 |
| canal | 2,6687 | 3,6603 | 2,0286 | 2,5937 | 1,3516 | 2,2922 |
| ellipse | 2,5459 | 3,5405 | 2,0152 | 2,5686 | 1,3315 | 2,1570 |
| quartz | 2,4640 | 3,5660 | 2,0446 | 2,3675 | 1,3004 | 2,1441 |

İlk tabloda görüntü ve hedef ayrı ayrı FP16’ya, ardından RGB8’e yuvarlandı. Aşağıda aynı sonuçlar yuvarlanmamış 8 bit kod biriminde. Gözlemler eşit ağırlıklı. RGB, kanal başına ortalama mutlak hata. RMS, aynı hatanın kare ortalamasının karekökü. Zaman, önceki işaretli hatayı baskın yüzeyin hareketiyle taşıyıp güncel hatadan çıkardıktan sonra kalan farkın RMS değeri. Değerlendirme sırasında kusurlu rehberli deneylerde de aynı baskın hareket kullanıldı. Son üç sütun mutlak R−G, B−G ve parlaklık hataları. Parlaklık katsayıları 0,2126 / 0,7152 / 0,0722.

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,6224 | 3,8047 | 2,7957 | 2,6315 | 1,3493 | 2,2274 |
| shield | 2,4429 | 3,4475 | 2,3481 | 3,6043 | 1,5755 | 1,7215 |
| settle | 1,3270 | 2,0528 | 1,5958 | 1,6825 | 0,9131 | 1,0020 |
| ochre | 2,7526 | 3,7785 | 1,9954 | 3,2109 | 1,4070 | 2,2331 |
| axial | 2,3357 | 3,6503 | 2,0550 | 2,5075 | 1,2071 | 1,9516 |
| sector | 2,6225 | 3,5587 | 1,9559 | 2,5782 | 1,2767 | 2,2170 |
| canal | 2,6717 | 3,6399 | 1,9930 | 2,5915 | 1,3004 | 2,2679 |
| ellipse | 2,5452 | 3,5169 | 1,9778 | 2,5670 | 1,2780 | 2,1307 |
| quartz | 2,4660 | 3,5428 | 2,0078 | 2,3533 | 1,2382 | 2,1194 |

### Hareket ve duruş

| Yöntem | Hareket | İlk duruş | İkinci duruş | Fren | Üst üste | Son sabit | Duvar | Film | Son kare |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,7152 | 3,3010 | 2,2450 | 2,6922 | 4,4590 | 2,2269 | 1,6514 | 3,0848 | 2,2269 |
| shield | 2,5307 | 2,9215 | 2,1277 | 2,5029 | 4,3416 | 2,1101 | 1,7310 | 2,6753 | 2,1101 |
| settle | 1,3607 | 1,7228 | 1,1406 | 1,3791 | 2,4556 | 1,1255 | 0,6396 | 1,8500 | 1,1255 |
| ochre | 2,7082 | 3,2130 | 2,6756 | 2,7581 | 4,6925 | 2,6695 | 1,8313 | 3,9192 | 2,6695 |
| axial | 2,2899 | 2,9353 | 2,2127 | 2,3171 | 5,2777 | 2,2034 | 0,9126 | 4,1278 | 2,2034 |
| sector | 2,6210 | 3,1144 | 2,4551 | 2,6377 | 4,1379 | 2,4465 | 1,8825 | 3,2874 | 2,4465 |
| canal | 2,6643 | 3,1752 | 2,5074 | 2,6860 | 4,2910 | 2,4988 | 1,8977 | 3,3949 | 2,4988 |
| ellipse | 2,5274 | 3,0378 | 2,4129 | 2,5556 | 4,2537 | 2,4045 | 1,6944 | 3,4631 | 2,4045 |
| quartz | 2,4519 | 3,0329 | 2,2947 | 2,4711 | 4,4046 | 2,2861 | 1,5200 | 3,4283 | 2,2861 |

Bundan sonraki tablolar FP16 → RGB8 ölçümünü gösteriyor. Hata güncel hedefe göre ortalama mutlak RGB farkı. Fren sütunu iki ilk hareketsiz kareyi, üst üste sütunu iki örtünün görünür olduğu noktaları kapsar. İkinci kamera duruşunda bakır örtü hareket etmeye devam edebilir. Son sabit bölümde bütün katmanlar durmuştur. Duvar ve film sütunları bu son bölümün iki ayrı bölgesidir.

### V3’e göre akış başına gerilemeler

| Yöntem | RGB | Zaman | R−G | B−G | Üst üste | Açılma | Son sabit | Son zaman | Son kare |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| shield | 24 | 0 | 48 | 44 | 20 | 7 | 24 | 2 | 24 |
| settle | 0 | 0 | 0 | 0 | 0 | 3 | 0 | 3 | 0 |
| ochre | 37 | 0 | 48 | 30 | 30 | 13 | 48 | 4 | 48 |
| axial | 0 | 0 | 16 | 2 | 37 | 2 | 24 | 3 | 24 |
| sector | 24 | 0 | 12 | 22 | 24 | 8 | 48 | 4 | 48 |
| canal | 24 | 0 | 16 | 23 | 24 | 9 | 48 | 4 | 48 |
| ellipse | 3 | 0 | 8 | 13 | 25 | 10 | 36 | 3 | 36 |
| quartz | 8 | 0 | 4 | 22 | 24 | 8 | 36 | 3 | 36 |

48 koşuldan kaçının V3’ü aştığı gösteriliyor. Zaman ve son zaman sütunlarında taşınmış hata farkının RMS değeri var. Açılma sütununda ilk açık kare ile boş duvar karşılaştırılıyor.

### Eşli iz ve yeni adımlar

| Yöntem | İlk açık | Açık | Yeni alan | RGB | Renk | Son RGB | Son renk |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,5073 | 0,2212 | 0 | 0 | 0 | 0 | 0 |
| shield | 1,9298 | 0,1978 | 2057 | 167 | 196 | 0 | 1 |
| settle | 1,9226 | 0,2093 | 3472 | 128 | 208 | 1 | 0 |
| ochre | 2,2623 | 0,2161 | 3570 | 219 | 266 | 3 | 1 |
| axial | 1,9750 | 0,2305 | 5041 | 230 | 357 | 2 | 2 |
| sector | 2,1087 | 0,2036 | 3000 | 225 | 273 | 4 | 1 |
| canal | 2,1622 | 0,2054 | 3124 | 226 | 262 | 3 | 2 |
| ellipse | 2,1118 | 0,2093 | 2971 | 187 | 202 | 4 | 2 |
| quartz | 2,1201 | 0,2119 | 3084 | 196 | 303 | 4 | 1 |

İlk iki sayı boş kayıttan ilk tamamen açık karede ve tüm açık noktalarda ortalama mutlak RGB farkıdır. Örtüye yakın yerlerde komşu etkisi ve rehber değişimi bu farka girebilir. Yeni alan 496.980 açık noktanın kaçında V3 en çok iki kod verirken yöntemin iki kodu aştığını sayar.

RGB ve renk adımı sütunlarında iki açık kare arasındaki işaretli eşli farkın değişimi ölçüldü. 458.340 gözlemde V3’ün RGB farkı 414.736, renk farkları 414.992 kez sabit kaldı. Son iki sütunda ise sabit bölümde boş duvar çıkarılmadan doğrudan çıktı değişimi ölçüldü. V3 177.552 gözlemde RGB’de 177.552 ve iki renk farkında 177.552 kez sabitti. İlgili alt kümede bir kodu aşan yeni olaylar sayıldı.

Açık merkezlerde en büyük yeni renk adımı dört yöntemde de `48x27/72/fine/0/late` koşulunda, 39. karede (30, 20) noktasında çıktı. Sector, Canal ve Ellipse için 10, Quartz için 9 koddu. Son sabit bölümde V3 tüm noktalarda aynı kaldı. Dört adayda da iki kodluk yeni renk adımı görüldü.

### En büyük yerel artışlar

| Yöntem | Ölçü | Koşul | Kare | x, y | V3 | Hata | Artış |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| sector | Piksel | `48x27/36/fine/1/dominant` | 15 | 25, 18 | 0,0000 | 14,0000 | 14,0000 |
| sector | Kare | `32x18/72/wide/0/broken` | 28 | — | 3,4521 | 4,6566 | 1,2045 |
| sector | Zaman | `48x27/36/wide/1/late` | 23 | — | 1,0245 | 1,6528 | 0,6283 |
| sector | Bölge | `48x27/72/wide/0/broken` | 26 | 29, 14 | 0,6955 | 6,4569 | 5,7614 |
| sector | Renk | `48x27/72/fine/0/dominant` | 28 | 25, 14 | 3,0000 | 24,0000 | 21,0000 |
| sector | Son kare | `48x27/36/fine/0/dominant` | 25 | — | 1,5951 | 1,9925 | 0,3974 |
| sector | Son bölge | `48x27/36/fine/0/dominant` | 25 | 26, 14 | 1,2481 | 2,1477 | 0,8996 |
| sector | Son renk | `32x18/36/fine/0/dominant` | 25 | 6, 7 | 1,0000 | 4,0000 | 3,0000 |
| canal | Piksel | `48x27/36/fine/1/dominant` | 15 | 25, 18 | 0,0000 | 15,0000 | 15,0000 |
| canal | Kare | `32x18/72/wide/0/broken` | 28 | — | 3,4521 | 4,8391 | 1,3870 |
| canal | Zaman | `32x18/72/wide/0/broken` | 27 | — | 2,1969 | 2,9198 | 0,7229 |
| canal | Bölge | `48x27/72/wide/0/broken` | 26 | 29, 14 | 0,6955 | 6,8729 | 6,1774 |
| canal | Renk | `48x27/72/fine/0/dominant` | 28 | 25, 14 | 3,0000 | 24,0000 | 21,0000 |
| canal | Son kare | `48x27/36/wide/0/dominant` | 25 | — | 3,7035 | 4,1691 | 0,4656 |
| canal | Son bölge | `48x27/36/fine/0/dominant` | 25 | 22, 19 | 1,4990 | 2,3833 | 0,8843 |
| canal | Son renk | `32x18/36/fine/0/dominant` | 25 | 6, 7 | 1,0000 | 4,0000 | 3,0000 |
| ellipse | Piksel | `48x27/36/fine/1/dominant` | 15 | 25, 18 | 0,0000 | 15,0000 | 15,0000 |
| ellipse | Kare | `32x18/36/wide/1/late` | 15 | — | 3,8086 | 4,8212 | 1,0126 |
| ellipse | Zaman | `32x18/36/wide/1/late` | 23 | — | 0,9535 | 1,5667 | 0,6132 |
| ellipse | Bölge | `48x27/72/fine/1/broken` | 27 | 26, 10 | 1,0626 | 6,8770 | 5,8144 |
| ellipse | Renk | `48x27/72/fine/0/dominant` | 28 | 25, 14 | 3,0000 | 25,0000 | 22,0000 |
| ellipse | Son kare | `48x27/36/fine/0/dominant` | 25 | — | 1,5951 | 2,2161 | 0,6210 |
| ellipse | Son bölge | `48x27/36/fine/0/dominant` | 25 | 22, 19 | 1,4990 | 2,7590 | 1,2601 |
| ellipse | Son renk | `32x18/36/fine/0/dominant` | 25 | 6, 7 | 1,0000 | 5,0000 | 4,0000 |
| quartz | Piksel | `48x27/36/fine/1/dominant` | 15 | 25, 18 | 0,0000 | 15,0000 | 15,0000 |
| quartz | Kare | `32x18/36/wide/1/late` | 15 | — | 3,8086 | 5,1887 | 1,3800 |
| quartz | Zaman | `32x18/72/wide/0/late` | 27 | — | 2,0934 | 2,8589 | 0,7655 |
| quartz | Bölge | `48x27/72/wide/0/broken` | 26 | 29, 14 | 0,6955 | 7,1217 | 6,4262 |
| quartz | Renk | `48x27/72/fine/0/dominant` | 28 | 25, 14 | 3,0000 | 25,0000 | 22,0000 |
| quartz | Son kare | `48x27/36/wide/0/dominant` | 25 | — | 3,7035 | 4,0369 | 0,3334 |
| quartz | Son bölge | `48x27/36/wide/0/dominant` | 25 | 17, 19 | 4,6951 | 5,6185 | 0,9234 |
| quartz | Son renk | `32x18/36/wide/0/dominant` | 25 | 17, 10 | 3,0000 | 5,0000 | 2,0000 |

Piksel ölçüsü en yüksek mutlak RGB kanal hatası, renk ölçüsü en yüksek mutlak R−G veya B−G hatası. Kare ve zaman için tüm ölçüm alanında RMS kullanıldı. Bölge işaretli kanal ortalamalarının RMS değeri. Pencerenin tamamı iç alanda kalıyor. Bu tablodaki “Son kare” satırı son sabit bölümün en fazla gerileyen karesidir. “Son bölge” ve “Son renk” de aynı bölümde tarandı. En büyük artış, yöntemle V3 aynı kare ve konumda karşılaştırılarak seçildi. Koşul sırası çözünürlük, hız, vekil ağ, faz ve rehber. Kare ile pencere merkezi x, y sıfırdan sayılıyor.

### Tekrar

[Betik](veil.py) katmanlı görüntüyle boş eşini bağımsız iki katkı geçmişiyle oynatır. Her karede salt okunur `(x, p, q, None, slot, other, past, trust, age, mv)` kullanılır. İlk alanlar girdi ve iki aşama, ardından boş yer tutucu, yenilenen faz, taşınmış diğer ve aynı faz katkıları, güven, yaş ve iki bileşenli vektördür. İlk karede iki katkı hazırlanır. Sonra sırayla yalnız bir faz yenilenir. Güven bir ve yaş sıfırdır. Ekran çıktıları geçmişe yazılmaz. Önceki ham merkez verilmedi.

İlk koşuda iki ikili özet JSON’a yazılamadı. Bunları onaltılık metne çevirdikten sonra 48 koşulun tamamı yeniden çalıştırıldı. Tek CPU iş parçacığıyla tekrar 107 saniye sürdü. Ölçü ve eşikler değişmedi.

Kayıttaki `cases` her koşulun gözlem sayılarını, ölçülerini ve dizi özetlerini saklar. `peaks` içinde her bölge için yöntemin kendi tepesi ile V3’e göre en büyük artış (`_growth`) ayrı. Satır alanları ölçü, aynı noktada V3, yöntem, koşul sıra numarası, kare, x ve y. Kare ortalamalarında x ve y −1. Zaman ve son duruş pencereleri dahil tüm alanlar kayıttadır.

`odak` dizininde ilk komut [birim testlerini ve kayıt denetimlerini](test_veil.py) çalıştırır. İkinci komut verilen akışı tekrarlar. Üçüncü komut tüm akışları yeniden oynatıp kayda dokunmadan karşılaştırır. Yeni kayıt üretmek için son komuttaki `--check` kaldırılır.

```sh
python3 -B test_veil.py
python3 -B test_veil.py --case 48x27/72/wide/0/broken
python3 -B veil.py --check
```
