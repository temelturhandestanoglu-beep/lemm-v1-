# Kısmi örtüde ilk iki açık kare · 3,00 CPU tekrarı

**Dört adayın hepsi son sabit görüntüde 48 koşulun tamamında V3’ten yüksek hata verdi.** Genel zaman hataları ise her koşulda V3 düzeyinde veya altında kaldı. Adayların hiçbiri geçmedi.

Horizon’da iki kare üst üste açık kalan piksellerde ortalama iz ilk karede V3’ün 2,4293 kodundan 2,0005’e, ikinci karede 0,6469’dan 0,5584’e düştü. Aynı çiftlerde V3’ün renk farkları sabitken 90 yeni renk adımı oluştu. Düzeltme kapatıldığında bu sayı 57’ye indi, ilk karedeki iz 2,2105’e çıktı.

[Eski 48 koşul](VEIL.md) yeni adayların geliştirilmesinden önce görülmüştü. Bu çalışma `ffeb2d848aae3155ea30bd37735bfd457944aa6a` sürümünü aynı koşullara geri getiriyor. [Kayıt](evidence/nullveil.json) asıl yöntemlerle birlikte geçmiş düzeltmesinin kapatıldığı ek tanıyı da içeriyor. Bütün sonuçlarda giriş, hedef ve rehberler ortak.

## İlk açık kare ve sonraki kare

| Yöntem | İlk açık | Çift 1 | Çift 2 | Olay 1 | Olay 2 | 1 kötü | 2 kötü |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,5073 | 2,4293 | 0,6469 | 2,5383 | 2,3489 | 0 | 0 |
| shield | 1,9298 | 1,7573 | 0,3941 | 1,9824 | 1,6333 | 4 | 2 |
| settle | 1,9226 | 1,7601 | 0,4776 | 1,9783 | 1,6029 | 2 | 2 |
| ochre | 2,2623 | 2,1128 | 0,5479 | 2,3238 | 1,9130 | 9 | 8 |
| axial | 1,9750 | 1,8505 | 0,7473 | 2,0276 | 1,6691 | 2 | 30 |
| basalt | 2,2851 | 2,1131 | 0,5245 | 2,3476 | 1,9325 | 14 | 0 |
| lumen | 2,3833 | 2,2179 | 0,5589 | 2,4464 | 2,0262 | 9 | 7 |
| helium | 2,3574 | 2,1813 | 0,5639 | 2,4203 | 1,9992 | 14 | 0 |
| horizon | 2,1529 | 2,0005 | 0,5584 | 2,2128 | 1,8105 | 5 | 0 |
| Kapalı · basalt | 2,3883 | 2,2956 | 0,5369 | 2,4173 | 2,2429 | 19 | 6 |
| Kapalı · lumen | 2,3486 | 2,2663 | 0,5403 | 2,3798 | 2,1873 | 1 | 2 |
| Kapalı · helium | 2,3551 | 2,2712 | 0,5578 | 2,3842 | 2,2028 | 3 | 1 |
| Kapalı · horizon | 2,2809 | 2,2105 | 0,5455 | 2,3066 | 2,1541 | 1 | 0 |

Bu tablo FP16 → RGB8 sonrası boş duvar eşinden ortalama mutlak farkı gösteriyor. Her iki katmanın da alfa değerinin sıfıra indiği ilk karede ölçüme başlandı. Her piksel için aynı ekran konumu izlendi. Bu karşılaştırma kamera hareketi sırasında aynı dünya noktasını izlemiyor.

- **İlk açık** bütün 18.912 açılmayı kapsıyor. **Çift 1** ve **Çift 2** ardışık iki kare boyunca açık kalan 16.812 olayın ilk ve ikinci kareleri. 2.100 açılma bir sonraki karede tekrar örtüldüğü için yalnız ilk sütuna giriyor. Son iki sütun ilgili çift ölçüsünün V3’ü geçtiği akış sayıları.
- **Olay 1** ve **Olay 2** aynı pikselde araya yeni bir örtülme girdikten sonra ayrı ayrı başlayan açılmaları sayıyor. 16.284 ilk ve 2.484 ikinci açılma var. 144 üçüncü açılma da tüm açılma toplamında ve uygunsa çiftlerde yer alıyor.
- **Kapalı** satırlarında yalnız geçmişten türetilen düzeltme terimi sıfırlandı. Aynı iki aşama, hareket vektörü, faz geçmişi ve çıkış sınırlandırıcısı kullanıldı. Bu satırlar tanı içindir. Asıl sonuçlar ilk dokuz satırdadır.

### İlk kareden ikinciye değişim

| Yöntem | Değişim | Büyüme | Azalma | İşaret | Alan 1 | Alan 2 | RGB | Renk |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,5975 | 0,1034 | 1,8858 | 0,6083 | 0 | 0 | 0 | 0 |
| shield | 1,7116 | 0,1061 | 1,4693 | 0,1363 | 604 | 81 | 45 | 80 |
| settle | 1,7863 | 0,1147 | 1,3973 | 0,2743 | 686 | 163 | 43 | 84 |
| ochre | 2,1739 | 0,1042 | 1,6691 | 0,4005 | 699 | 356 | 37 | 86 |
| axial | 2,0657 | 0,1980 | 1,3012 | 0,5666 | 858 | 957 | 35 | 92 |
| basalt | 2,1897 | 0,1043 | 1,6929 | 0,3925 | 632 | 161 | 34 | 80 |
| lumen | 2,2704 | 0,1054 | 1,7644 | 0,4007 | 636 | 228 | 28 | 84 |
| helium | 2,2079 | 0,1015 | 1,7190 | 0,3874 | 614 | 166 | 29 | 75 |
| horizon | 2,0847 | 0,1176 | 1,5597 | 0,4074 | 605 | 231 | 36 | 90 |
| Kapalı · basalt | 2,3902 | 0,0935 | 1,8521 | 0,4446 | 247 | 141 | 14 | 65 |
| Kapalı · lumen | 2,3626 | 0,1063 | 1,8322 | 0,4241 | 377 | 195 | 13 | 55 |
| Kapalı · helium | 2,3545 | 0,1034 | 1,8167 | 0,4345 | 304 | 165 | 11 | 38 |
| Kapalı · horizon | 2,3309 | 0,1024 | 1,7674 | 0,4611 | 379 | 174 | 25 | 57 |

İşaretli boş duvar farkı bir kanalda ilk karede a ve ikincide b olsun. Değişim |b−a|. Büyüme ve azalma, |b|−|a| farkının pozitif kısmı ve negatif kısmının büyüklüğü. İşaret sütunu a ve b ters işaretliyse iki büyüklükten küçüğünün iki katı, diğer durumlarda sıfır. Bu üç parça kanal başına toplandığında değişimi veriyor.

Alan 1 ve 2, ilgili açık karede V3’ün hatası en fazla iki kodken adayın bunu aştığı noktalar. Çiftler arasında V3’ün üç kanal farkı 474 kez, R−G ve B−G farkları 603 kez sabit kaldı. Son iki sütun ilgili alt kümede adayın bir kodu aştığı olay sayısı.

| Yöntem | Ölçü | Koşul | Kare | x, y | V3 | Hata | Artış |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| basalt | İlk | `48x27/72/fine/1/dominant` | 27 | 39, 20 | 1,0000 | 14,0000 | 13,0000 |
| basalt | İkinci | `32x18/36/fine/0/late` | 22 | 20, 10 | 3,0000 | 12,0000 | 9,0000 |
| basalt | Renk adımı | `32x18/36/fine/1/broken` | 20 | 22, 11 | 6,0000 | 16,0000 | 10,0000 |
| lumen | İlk | `48x27/72/fine/1/dominant` | 27 | 39, 20 | 1,0000 | 14,0000 | 13,0000 |
| lumen | İkinci | `32x18/36/fine/0/late` | 22 | 20, 10 | 3,0000 | 13,0000 | 10,0000 |
| lumen | Renk adımı | `32x18/36/fine/1/broken` | 20 | 22, 11 | 6,0000 | 15,0000 | 9,0000 |
| helium | İlk | `48x27/72/fine/1/dominant` | 27 | 39, 20 | 1,0000 | 14,0000 | 13,0000 |
| helium | İkinci | `32x18/36/fine/0/late` | 22 | 20, 10 | 3,0000 | 13,0000 | 10,0000 |
| helium | Renk adımı | `32x18/36/fine/1/broken` | 20 | 22, 11 | 6,0000 | 16,0000 | 10,0000 |
| horizon | İlk | `48x27/72/fine/1/dominant` | 27 | 39, 20 | 1,0000 | 14,0000 | 13,0000 |
| horizon | İkinci | `32x18/36/fine/0/late` | 22 | 20, 10 | 3,0000 | 13,0000 | 10,0000 |
| horizon | Renk adımı | `32x18/36/fine/1/broken` | 20 | 22, 11 | 6,0000 | 17,0000 | 11,0000 |

İlk ve ikinci satır türlerinde üç mutlak kanal farkının en büyüğü, renk adımında ise işaretli farkların iki renk bileşenindeki en büyük değişim kullanıldı. Satırlar aynı konumda V3’e göre en büyük artışları gösteriyor.

## Görüntü ve zaman hatası

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,6235 | 3,8279 | 2,8233 | 2,6332 | 1,4036 | 2,2504 |
| shield | 2,4398 | 3,4681 | 2,3797 | 3,6046 | 1,5903 | 1,7378 |
| settle | 1,3275 | 2,0914 | 1,6402 | 1,7142 | 0,9704 | 1,0360 |
| ochre | 2,7534 | 3,8017 | 2,0340 | 3,2100 | 1,4374 | 2,2540 |
| axial | 2,3359 | 3,6712 | 2,0904 | 2,5454 | 1,3156 | 1,9631 |
| basalt | 3,5866 | 4,4621 | 2,0045 | 2,6782 | 1,4196 | 3,1365 |
| lumen | 3,2291 | 4,1646 | 2,0224 | 2,7668 | 1,4054 | 2,7932 |
| helium | 3,0462 | 3,9795 | 1,9962 | 2,7410 | 1,3909 | 2,6206 |
| horizon | 2,7621 | 3,7171 | 1,9776 | 2,7279 | 1,3744 | 2,3510 |

FP16 → RGB8 sonrası hedef, o anki bileşik görüntüye aynı vekil ağın üç kez uygulanmasıdır. RGB kanal başına ortalama mutlak hata, RMS kare ortalamasının karekökü. Zaman için önceki işaretli hata baskın katmanın gerçek vektörüyle taşındı ve güncel hatadan çıkarıldı. Renk ve parlaklık sütunları ortalama mutlak farklar. Her merkez eşit ağırlıklı, birim 8 bit kodu.

| Yöntem | RGB | Zaman | R−G | B−G | Üst üste | Açılma | Son sabit | Son zaman | Son kare |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| shield | 24 | 0 | 48 | 44 | 20 | 7 | 24 | 2 | 24 |
| settle | 0 | 0 | 0 | 0 | 0 | 3 | 0 | 3 | 0 |
| ochre | 37 | 0 | 48 | 30 | 30 | 13 | 48 | 4 | 48 |
| axial | 0 | 0 | 16 | 2 | 37 | 2 | 24 | 3 | 24 |
| basalt | 48 | 0 | 18 | 22 | 30 | 15 | 48 | 3 | 48 |
| lumen | 37 | 0 | 24 | 25 | 28 | 14 | 48 | 4 | 48 |
| helium | 31 | 0 | 24 | 24 | 28 | 18 | 48 | 3 | 48 |
| horizon | 26 | 0 | 26 | 24 | 26 | 8 | 48 | 3 | 48 |

Sütunlar 48 akışın kaçında ilgili ölçünün V3’ten yüksek çıktığını gösteriyor. Açılma ilk tamamen açık karede boş eşten farkı, diğer sütunlar güncel hedef hatasını veya zamansal RMS değerini gösteriyor.

### Hareket, örtüşme ve son duruş

| Yöntem | Hareket | İlk duruş | İkinci duruş | Fren | Üst üste | Son sabit | Duvar | Film | Son kare |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,7152 | 3,3010 | 2,2450 | 2,6922 | 4,4590 | 2,2269 | 1,6514 | 3,0848 | 2,2269 |
| shield | 2,5307 | 2,9215 | 2,1277 | 2,5029 | 4,3416 | 2,1101 | 1,7310 | 2,6753 | 2,1101 |
| settle | 1,3607 | 1,7228 | 1,1406 | 1,3791 | 2,4556 | 1,1255 | 0,6396 | 1,8500 | 1,1255 |
| ochre | 2,7082 | 3,2130 | 2,6756 | 2,7581 | 4,6925 | 2,6695 | 1,8313 | 3,9192 | 2,6695 |
| axial | 2,2899 | 2,9353 | 2,2127 | 2,3171 | 5,2777 | 2,2034 | 0,9126 | 4,1278 | 2,2034 |
| basalt | 3,5599 | 3,8768 | 3,5344 | 3,5661 | 5,9149 | 3,5296 | 2,9346 | 4,4167 | 3,5296 |
| lumen | 3,2187 | 3,6025 | 3,1221 | 3,2289 | 4,8695 | 3,1148 | 2,6419 | 3,8197 | 3,1148 |
| helium | 3,0501 | 3,4312 | 2,9114 | 3,0477 | 4,6140 | 2,9033 | 2,4688 | 3,5510 | 2,9033 |
| horizon | 2,7646 | 3,1890 | 2,6156 | 2,7625 | 4,4237 | 2,6073 | 2,0789 | 3,3949 | 2,6073 |

Ortalama mutlak RGB hatası. Fren iki ilk duruş karesini, üst üste iki katmanın aynı anda göründüğü bölgeleri kapsıyor. Son sabit bölümdeki açık duvar ve film ayrı ölçüldü.

### Eşli olaylar

| Yöntem | İlk açık | Açık | Yeni alan | RGB | Renk | Son RGB | Son renk |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,5073 | 0,2212 | 0 | 0 | 0 | 0 | 0 |
| shield | 1,9298 | 0,1978 | 2057 | 167 | 196 | 0 | 1 |
| settle | 1,9226 | 0,2093 | 3472 | 128 | 208 | 1 | 0 |
| ochre | 2,2623 | 0,2161 | 3570 | 219 | 266 | 3 | 1 |
| axial | 1,9750 | 0,2305 | 5041 | 230 | 357 | 2 | 2 |
| basalt | 2,2851 | 0,2099 | 3370 | 183 | 219 | 3 | 1 |
| lumen | 2,3833 | 0,2121 | 3068 | 200 | 273 | 3 | 2 |
| helium | 2,3574 | 0,2144 | 2850 | 173 | 240 | 5 | 1 |
| horizon | 2,1529 | 0,2050 | 2746 | 196 | 246 | 3 | 2 |

İlk iki sütun sırasıyla ilk tamamen açık karede ve bütün açık merkezlerde boş eşten fark. Yeni alan, 496.980 açık gözlemin kaçında V3 iki kodu aşmazken yöntemin bunu aştığını gösteriyor. 458.340 açık geçişte V3’te farkın sabit olduğu 414.736 RGB ve 414.992 renk gözlemi var. Son sabit bölümde 177.552 geçişte V3’ün kendisi sabit kaldı. Tabloda ilgili alt kümede bir kodu aşan RGB ve renk adımları sayıldı.

### Geçmiş düzeltmesini kapatınca

| Yöntem | RGB | Zaman | Son | Film | Yeni alan | Yeni RGB | Yeni renk | Son renk |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,6235 | 2,8233 | 2,2269 | 3,0848 | 0 | 0 | 0 | 0 |
| shield | 2,4398 | 2,3797 | 2,1101 | 2,6753 | 2057 | 167 | 196 | 1 |
| settle | 1,3275 | 1,6402 | 1,1255 | 1,8500 | 3472 | 128 | 208 | 0 |
| ochre | 2,7534 | 2,0340 | 2,6695 | 3,9192 | 3570 | 219 | 266 | 1 |
| axial | 2,3359 | 2,0904 | 2,2034 | 4,1278 | 5041 | 230 | 357 | 2 |
| basalt | 3,5866 | 2,0045 | 3,5296 | 4,4167 | 3370 | 183 | 219 | 1 |
| lumen | 3,2291 | 2,0224 | 3,1148 | 3,8197 | 3068 | 200 | 273 | 2 |
| helium | 3,0462 | 1,9962 | 2,9033 | 3,5510 | 2850 | 173 | 240 | 1 |
| horizon | 2,7621 | 1,9776 | 2,6073 | 3,3949 | 2746 | 196 | 246 | 2 |
| Kapalı · basalt | 3,8368 | 2,8780 | 3,5296 | 4,4167 | 1268 | 70 | 176 | 0 |
| Kapalı · lumen | 3,4851 | 2,8864 | 3,1148 | 3,8197 | 1242 | 84 | 188 | 0 |
| Kapalı · helium | 3,3013 | 2,8748 | 2,9033 | 3,5510 | 944 | 51 | 125 | 0 |
| Kapalı · horizon | 3,0227 | 2,8879 | 2,6073 | 3,3949 | 1070 | 84 | 161 | 0 |

Bu karşı deneyde `pic(..., usable=False)` çağrısı yapıldı. Asıl satırlarda `batch(t)` kullanıldı. İki örnek karede aynı faz geçmişi bugünkü katkıya eşitlendiğinde de kapalı çıktı aynı kaldı. Her iki gözlemde yöntemlerin ürettiği görüntüler katkı geçmişine yazılmadı. Açık ve kapalı sonuçların farkı yalnız düzeltme terimini ve ardından uygulanan ortak sınırlandırıcının tepkisini kapsıyor.

Horizon’un düzeltmesini kapatmak tüm akıştaki yeni renk adımlarını 246’dan 161’e, son sabit bölümdekileri ikiden sıfıra düşürdü. Buna karşılık zamansal RMS 1,9776’dan 2,8879’a çıktı. Son film hatası her iki gözlemde de dört ondalıkla 3,3949 koddu. V3 aynı bölgede 3,0848 verdi.

### Aynı konumda V3’e göre en büyük artışlar

| Yöntem | Ölçü | Koşul | Kare | x, y | V3 | Hata | Artış |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| basalt | Piksel | `32x18/72/fine/0/dominant` | 26 | 17, 12 | 1,0000 | 16,0000 | 15,0000 |
| basalt | Kare | `32x18/72/wide/0/broken` | 28 | — | 3,4521 | 6,4133 | 2,9613 |
| basalt | Zaman | `32x18/36/wide/1/late` | 23 | — | 0,9535 | 1,6254 | 0,6720 |
| basalt | Bölge | `48x27/72/wide/0/broken` | 26 | 29, 14 | 0,6955 | 9,1984 | 8,5029 |
| basalt | Renk | `48x27/72/fine/0/dominant` | 28 | 25, 14 | 3,0000 | 26,0000 | 23,0000 |
| basalt | Son kare | `48x27/36/wide/0/dominant` | 25 | — | 3,7035 | 5,3233 | 1,6199 |
| basalt | Son bölge | `48x27/36/wide/0/dominant` | 25 | 40, 16 | 2,7607 | 4,9221 | 2,1614 |
| basalt | Son renk | `32x18/36/fine/0/dominant` | 25 | 6, 7 | 1,0000 | 6,0000 | 5,0000 |
| lumen | Piksel | `48x27/72/fine/0/dominant` | 26 | 26, 17 | 1,0000 | 16,0000 | 15,0000 |
| lumen | Kare | `32x18/72/wide/0/broken` | 28 | — | 3,4521 | 5,5645 | 2,1125 |
| lumen | Zaman | `32x18/72/wide/0/late` | 27 | — | 2,0934 | 2,8719 | 0,7785 |
| lumen | Bölge | `48x27/72/wide/0/broken` | 26 | 29, 14 | 0,6955 | 7,6124 | 6,9169 |
| lumen | Renk | `32x18/72/fine/1/dominant` | 27 | 18, 5 | 6,0000 | 27,0000 | 21,0000 |
| lumen | Son kare | `48x27/36/wide/0/dominant` | 25 | — | 3,7035 | 4,8971 | 1,1936 |
| lumen | Son bölge | `48x27/36/wide/0/dominant` | 25 | 9, 12 | 2,7351 | 4,6983 | 1,9633 |
| lumen | Son renk | `32x18/36/fine/0/dominant` | 25 | 6, 7 | 1,0000 | 5,0000 | 4,0000 |
| helium | Piksel | `32x18/72/fine/0/dominant` | 26 | 17, 12 | 1,0000 | 15,0000 | 14,0000 |
| helium | Kare | `32x18/72/wide/0/broken` | 28 | — | 3,4521 | 5,1994 | 1,7474 |
| helium | Zaman | `32x18/36/wide/1/late` | 23 | — | 0,9535 | 1,5637 | 0,6102 |
| helium | Bölge | `48x27/72/wide/0/broken` | 26 | 29, 14 | 0,6955 | 6,9903 | 6,2948 |
| helium | Renk | `48x27/72/fine/0/dominant` | 28 | 25, 14 | 3,0000 | 24,0000 | 21,0000 |
| helium | Son kare | `48x27/36/wide/0/dominant` | 25 | — | 3,7035 | 4,6041 | 0,9007 |
| helium | Son bölge | `48x27/36/wide/0/dominant` | 25 | 40, 15 | 2,7177 | 4,3793 | 1,6616 |
| helium | Son renk | `32x18/36/fine/0/dominant` | 25 | 6, 7 | 1,0000 | 5,0000 | 4,0000 |
| horizon | Piksel | `32x18/72/fine/0/dominant` | 26 | 17, 12 | 1,0000 | 14,0000 | 13,0000 |
| horizon | Kare | `32x18/72/wide/0/broken` | 28 | — | 3,4521 | 4,8602 | 1,4081 |
| horizon | Zaman | `32x18/36/wide/1/late` | 23 | — | 0,9535 | 1,5853 | 0,6319 |
| horizon | Bölge | `48x27/72/wide/0/broken` | 26 | 29, 14 | 0,6955 | 6,6973 | 6,0018 |
| horizon | Renk | `48x27/72/fine/0/dominant` | 28 | 25, 14 | 3,0000 | 24,0000 | 21,0000 |
| horizon | Son kare | `48x27/36/fine/0/dominant` | 25 | — | 1,5951 | 2,2793 | 0,6842 |
| horizon | Son bölge | `48x27/36/fine/0/dominant` | 25 | 18, 19 | 1,4514 | 2,7614 | 1,3099 |
| horizon | Son renk | `32x18/36/fine/0/dominant` | 25 | 6, 7 | 1,0000 | 5,0000 | 4,0000 |

Koşul sırası boyut, kare/sn, vekil, faz ve vektör. Pencerede 5 × 5 işaretli kanal ortalamasının RMS değeri kullanılıyor. Son etiketli konum satırları son sabit bölümün içinde taranıyor. Kare numarası ve pencerenin merkez koordinatları sıfırdan başlıyor.

## Yuvarlama öncesi kayıtlar

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,6224 | 3,8047 | 2,7957 | 2,6315 | 1,3493 | 2,2274 |
| shield | 2,4429 | 3,4475 | 2,3481 | 3,6043 | 1,5755 | 1,7215 |
| settle | 1,3270 | 2,0528 | 1,5958 | 1,6825 | 0,9131 | 1,0020 |
| ochre | 2,7526 | 3,7785 | 1,9954 | 3,2109 | 1,4070 | 2,2331 |
| axial | 2,3357 | 3,6503 | 2,0550 | 2,5075 | 1,2071 | 1,9516 |
| basalt | 3,5856 | 4,4431 | 1,9668 | 2,6728 | 1,3740 | 3,1326 |
| lumen | 3,2300 | 4,1453 | 1,9854 | 2,7637 | 1,3651 | 2,7773 |
| helium | 3,0488 | 3,9620 | 1,9590 | 2,7423 | 1,3495 | 2,6050 |
| horizon | 2,7651 | 3,6956 | 1,9396 | 2,7233 | 1,3357 | 2,3236 |

| Yöntem | İlk açık | Çift 1 | Çift 2 | Olay 1 | Olay 2 | 1 kötü | 2 kötü |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,5067 | 2,4280 | 0,6456 | 2,5374 | 2,3496 | 0 | 0 |
| shield | 1,9307 | 1,7581 | 0,3949 | 1,9823 | 1,6393 | 4 | 0 |
| settle | 1,9319 | 1,7668 | 0,4810 | 1,9875 | 1,6148 | 2 | 4 |
| ochre | 2,2649 | 2,1140 | 0,5505 | 2,3264 | 1,9153 | 9 | 8 |
| axial | 1,9769 | 1,8532 | 0,7503 | 2,0298 | 1,6698 | 2 | 31 |
| basalt | 2,2851 | 2,1129 | 0,5301 | 2,3479 | 1,9284 | 14 | 0 |
| lumen | 2,3837 | 2,2181 | 0,5601 | 2,4453 | 2,0362 | 10 | 8 |
| helium | 2,3588 | 2,1829 | 0,5639 | 2,4204 | 2,0100 | 14 | 0 |
| horizon | 2,1519 | 2,0004 | 0,5593 | 2,2123 | 1,8055 | 5 | 0 |
| Kapalı · basalt | 2,3833 | 2,2903 | 0,5410 | 2,4136 | 2,2281 | 21 | 9 |
| Kapalı · lumen | 2,3499 | 2,2691 | 0,5443 | 2,3803 | 2,1940 | 2 | 2 |
| Kapalı · helium | 2,3618 | 2,2777 | 0,5574 | 2,3896 | 2,2204 | 2 | 1 |
| Kapalı · horizon | 2,2839 | 2,2136 | 0,5471 | 2,3091 | 2,1577 | 1 | 0 |

| Yöntem | Değişim | Büyüme | Azalma | İşaret | Alan 1 | Alan 2 | RGB | Renk |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,5822 | 0,0892 | 1,8716 | 0,6214 | 0 | 0 | 0 | 0 |
| shield | 1,6917 | 0,0784 | 1,4417 | 0,1717 | 483 | 39 | 0 | 0 |
| settle | 1,7744 | 0,0894 | 1,3752 | 0,3099 | 559 | 167 | 0 | 0 |
| ochre | 2,1608 | 0,0855 | 1,6489 | 0,4264 | 543 | 379 | 0 | 0 |
| axial | 2,0403 | 0,1726 | 1,2755 | 0,5922 | 744 | 1017 | 0 | 0 |
| basalt | 2,1754 | 0,0855 | 1,6683 | 0,4215 | 484 | 142 | 0 | 0 |
| lumen | 2,2484 | 0,0860 | 1,7440 | 0,4183 | 499 | 203 | 0 | 0 |
| helium | 2,1941 | 0,0824 | 1,7014 | 0,4102 | 491 | 156 | 0 | 0 |
| horizon | 2,0666 | 0,0937 | 1,5348 | 0,4381 | 489 | 196 | 0 | 0 |
| Kapalı · basalt | 2,3734 | 0,0788 | 1,8282 | 0,4663 | 73 | 105 | 0 | 0 |
| Kapalı · lumen | 2,3398 | 0,0888 | 1,8136 | 0,4374 | 247 | 194 | 0 | 0 |
| Kapalı · helium | 2,3437 | 0,0875 | 1,8077 | 0,4485 | 219 | 154 | 0 | 0 |
| Kapalı · horizon | 2,3149 | 0,0850 | 1,7515 | 0,4785 | 271 | 166 | 0 | 0 |

Ham çiftlerde V3 farkı 0 RGB geçişinde ve 0 renk geçişinde sabitti. Ölçüm maskeleri aynı. Ham sonuçlar da 8 bit kod birimine ölçeklendi. Ham çiftlerde V3 sabit kalmadığından yeni adım sütunlarındaki sıfırlar olumlu kanıt sayılmaz.

## Denetim ve tekrar

[Betik](nullveil.py) ilk kayıttaki 32 × 18 ve 48 × 27 görüntüleri, 36 ve 72 kare/sn hızlarını, iki fazı, iki vekil ağı ve üç hareket rehberini yeniden üretiyor. V3, Shield, Settle, Ochre, Axial için giriş, boş akış, hedef ve kontrol çıktı özetleriyle eski ölçüler her koşulda birebir eşleşmek zorunda. V3 yalnız karşılaştırmada kullanıldı. İlk dört ısınma karesi ve dıştaki beş piksel puan dışında. 2.136 karede 798.984 merkez ölçüldü. İki gözlemin tek CPU iş parçacığıyla birlikte çalıştırılması 224 saniye sürdü.

`odak` dizininde ilk komut [testleri](test_nullveil.py) çalıştırır. İkinci komut seçilen koşulu yeniden oynatır. Üçüncü komut kayıt yazmadan tamamını karşılaştırır. Yeni kayıt üretmek için son komuttaki `--check` kaldırılır.

```sh
python3 -B test_nullveil.py
python3 -B test_nullveil.py --case 48x27/72/fine/1/dominant
python3 -B nullveil.py --check
```

Ana ölçüler `cases` ve `peaks` içinde. Kapalı gözlem `off` altında aynı yapıdadır. `reveal` bütün açılmaları, `open0` ve `open1` çiftin ilk ve ikinci karelerini, `event1` ve `event2` ilk iki ayrı açılma olayını gösterir. Sentetik CPU ölçüleri gerçek oyun görüntüsü, NVIDIA karşılaştırması veya donanım süresi için kanıt oluşturmaz.
