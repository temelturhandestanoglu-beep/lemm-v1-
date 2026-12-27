# Kısmi açılmada ani duruş · 3,00 CPU sınavı

**Dört Tonal adayı da bu sınavda elendi.** Hiçbiri 120 akışın herhangi birinde V3’e göre ortalama zamansal değişimi artırmadı. Buna rağmen RGB hatası Timbre’de 112, Ochre’de 96, Vellum’da 120 ve Agate’te 66 akışta arttı. Dördü de tam duruşta ölçülen kısmen örtülü noktalarda V3’ten yüksek ortalama hata verdi.

Önceki ham merkezi eklemek Agate’in yeni RGB adımı sayısını 361’den 11’e, yeni renk adımı sayısını 563’ten 141’e indirdi. Aynı sırada hedef RGB hatası 2,2295’ten 2,2511’e çıktı. V3’ün hatası 2,1292 koddu. En düşük genel RGB hatasını 0,9701 ile Settle verdi. Settle da 604 yeni renk adımı üretti.

## Yeni örnekler

Bu 120 akış [önceki 176 akışlık sınava](SURFACE-CPU.md) ek olarak tasarlandı. Önceki sonuçlar bu toplamlara katılmadı. [Sahne](unseen_scene.py), hareket vektörleri ve ölçümler yeni adayları çalıştırmadan önce sabitlendi. Test girdilerinin özeti `1ff22a92f3dccca38956df97b01e7d40fcf1669e709bdefd4769668ddf2f5e7b`. Tonal modelleri `c32b5a17656081300eb66307333fd354a7e65fb1` sürümüne ait. Bu akışlar yalnız doğrulama için kullanıldı.

29 × 17 piksel koyu duvarın doku tohumu 460681. Her satırda yatay piksel alanının ne kadarını kapladığı analitik olarak hesaplanan 6,5 piksel genişliğinde eğik bir örtü kullanıldı. Başlangıçta dört boş kare var. Örtü 1/4 saniyede ilerliyor, 1/8 saniye tam duruyor ve 1/8 saniyede çıkıyor. Sonda altı açık kare var. Merkez (14, 8). Duruşta yarık dışında merkezde örtülme oranı %25.

- **Yarık** deneyinde merkez satır sürekli açık kalıyor.
- **Aynı merkez** deneyinde bu satırdaki malzemenin rengi merkezdeki duvarla aynı. Merkez girdisi yarık deneyindekiyle her karede birebir eşleşiyor.
- **Farklı merkez** deneyinde yalnız orta satırın malzeme rengi değişiyor. Diğer satırlar önceki deneyle özdeş.
- **Gölge** aynı yörüngede duvar ışığını tam kapalı noktada %43’e indiriyor. Yüzey hareket etmiyor.

32, 56 ve 88 kare/sn, `wide` ve `fine` vekilleri, iki başlangıç fazı. İlk üç sahnede `true` örtülme en az %50 ise ön malzemenin güncel konumundan önceki konumuna işaret eden vektörü, diğer noktalarda sıfırı kullanıyor. Kısmi pikselin iki yüzeyi için tek vektörün tam karşılığı yok. `late` aynı ekran koordinatındaki bir önceki vektörü kullanıyor. `missing` kısmi kaplı piksellerde ve sınırda vektörü sıfırlıyor. Gölgenin altındaki yüzey sabit olduğundan yalnız sıfır vektör sayıldı.

## Güncel hedef ve renk

| Yöntem | RGB | Değişim | R−G | B−G | Y | Renk kaybı |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,1292 | 0,8519 | 2,0879 | 0,9078 | 1,9058 | 0,8471 |
| shield | 2,0225 | 0,6669 | 3,4720 | 1,1168 | 1,3956 | 1,7967 |
| track | 1,4547 | 0,8197 | 2,3658 | 0,8653 | 1,1676 | 1,1037 |
| settle | 0,9701 | 0,4315 | 1,3638 | 0,6594 | 0,8008 | 0,5951 |
| combined | 1,7071 | 0,8333 | 1,9837 | 0,8570 | 1,4464 | 0,7962 |
| relief | 2,4653 | 0,5116 | 2,3581 | 0,9389 | 2,1261 | 1,1100 |
| timbre | 2,4369 | 0,5775 | 2,6803 | 1,0741 | 2,0103 | 1,2325 |
| ochre | 2,3161 | 0,5634 | 2,6658 | 1,0990 | 1,9161 | 1,2013 |
| vellum | 2,6977 | 0,5671 | 2,6874 | 1,0366 | 2,3052 | 1,2490 |
| agate | 2,2295 | 0,5640 | 2,6158 | 1,0161 | 1,7826 | 1,1642 |
| Merkez · relief | 2,4863 | 0,5491 | 2,3871 | 0,9540 | 2,1503 | 1,1207 |
| Merkez · timbre | 2,4591 | 0,6128 | 2,7092 | 1,0870 | 2,0360 | 1,2425 |
| Merkez · ochre | 2,3388 | 0,5990 | 2,6947 | 1,1111 | 1,9425 | 1,2109 |
| Merkez · vellum | 2,7191 | 0,6036 | 2,7156 | 1,0496 | 2,3298 | 1,2591 |
| Merkez · agate | 2,2511 | 0,6006 | 2,6452 | 1,0288 | 1,8077 | 1,1744 |

[Ana kayıt](evidence/unseen.json) ham ve FP16 → RGB8 değerlerini içeriyor. Tablolar ikincisini gösteriyor. Her örnek eşit ağırlıklı. 4.720 kareden her akışın başındaki dört ısınma karesini çıkardık. x=5…23, y=4…12 alanında 725.040 piksel ve aynı sayıda 5 × 5 pencere puanlandı.

Hedef, aynı girdiye o karede üç kez uygulanan vekil ağ. RGB, hedefe göre kanal başına ortalama mutlak hata. Değişim, aynı konumdaki ardışık işaretli hedef hataları arasındaki ortalama mutlak fark. Son dört sütun R−G, B−G, parlaklık ve yalnız eksilen renk genliği hatasını gösteriyor. Parlaklık ağırlıkları 0,2126 / 0,7152 / 0,0722. Renk kaybında iki renk farkının mutlak büyüklükleri kullanıldı. Birim 8 bit kodu.

## Hareket ve tam duruş

| Yöntem | Hareket | Durma anı | Duruş | Kısmi duruş | Yeniden hareket |
| --- | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,2290 | 2,6181 | 2,3255 | 3,3097 | 3,2146 |
| shield | 2,0860 | 2,4851 | 2,1837 | 3,2235 | 2,6531 |
| track | 1,5957 | 1,7612 | 1,4131 | 2,4392 | 2,5426 |
| settle | 1,0097 | 1,3011 | 1,1619 | 2,0219 | 1,4476 |
| combined | 1,8381 | 2,0425 | 1,7141 | 2,5317 | 2,8209 |
| relief | 2,4821 | 2,6065 | 2,5197 | 3,1811 | 2,5378 |
| timbre | 2,4101 | 3,0305 | 3,0181 | 4,2561 | 2,9066 |
| ochre | 2,2974 | 2,8781 | 2,8421 | 4,1067 | 2,7820 |
| vellum | 2,6907 | 3,0622 | 3,0140 | 4,0141 | 2,9172 |
| agate | 2,2158 | 2,7123 | 2,6677 | 3,8610 | 2,6266 |
| Merkez · relief | 2,5122 | 2,6612 | 2,5304 | 3,2053 | 2,5872 |
| Merkez · timbre | 2,4420 | 3,0852 | 3,0294 | 4,2794 | 2,9584 |
| Merkez · ochre | 2,3303 | 2,9300 | 2,8526 | 4,1278 | 2,8377 |
| Merkez · vellum | 2,7213 | 3,1157 | 3,0248 | 4,0374 | 2,9649 |
| Merkez · agate | 2,2470 | 2,7658 | 2,6779 | 3,8813 | 2,6810 |

Sütunlarda RGB hatası ölçüldü. Durma anı ilk sabit kare. Duruş 150.480 örneği kapsıyor. Kısmi duruş sütununda bunların içinden yalnız kısmen örtülmüş 13.552 nokta kaldı. Yeniden hareket ilk devam karesi.

| Yöntem | Yarık | Aynı merkez | Farklı merkez | Gölge |
| --- | ---: | ---: | ---: | ---: |
| V3 | 1,8649 | 2,0063 | 3,3447 | 1,1553 |
| shield | 2,0152 | 1,8371 | 3,0732 | 1,5000 |
| track | 1,3611 | 1,3359 | 3,8346 | 0,8258 |
| settle | 0,8611 | 0,8295 | 2,6944 | 0,3295 |
| combined | 1,5025 | 1,3472 | 3,1843 | 0,9659 |
| relief | 2,5391 | 2,6679 | 4,6098 | 2,1439 |
| timbre | 2,4912 | 2,1957 | 4,4394 | 1,4773 |
| ochre | 2,1995 | 2,1944 | 4,2740 | 1,3333 |
| vellum | 2,5391 | 2,6679 | 4,6490 | 2,1439 |
| agate | 2,2008 | 2,1970 | 4,8258 | 1,3220 |
| Merkez · relief | 2,5240 | 2,6604 | 4,6604 | 2,1439 |
| Merkez · timbre | 2,4924 | 2,1806 | 4,4874 | 1,4886 |
| Merkez · ochre | 2,1818 | 2,1705 | 4,3207 | 1,3333 |
| Merkez · vellum | 2,5240 | 2,6604 | 4,6869 | 2,1439 |
| Merkez · agate | 2,1717 | 2,1705 | 4,8561 | 1,3220 |

Yalnız (14, 8) noktasının tam duruş boyunca ortalama hedef hatası. Aynı pikselde aynı giriş renginin görülmesi önceki katkıların veya komşu dokunun aynı olduğu anlamına gelmez.

## Açıldıktan sonra

| Yöntem | Açılma | +1 | +2 | +3 | +4 | +5 | +6 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 3,1856 | 0,8333 | 0,2305 | 0,1460 | 0,1438 | 0,1213 | 0,1000 |
| shield | 2,0098 | 0,5384 | 0,2012 | 0,1612 | 0,1589 | 0,1218 | 0,1074 |
| track | 3,2650 | 0,8666 | 0,2370 | 0,1642 | 0,1615 | 0,1334 | 0,1108 |
| settle | 2,0416 | 0,5747 | 0,2382 | 0,1665 | 0,1611 | 0,1234 | 0,1103 |
| combined | 3,5369 | 0,8958 | 0,2421 | 0,1632 | 0,1619 | 0,1355 | 0,1132 |
| relief | 2,6246 | 0,7333 | 0,2214 | 0,1567 | 0,1548 | 0,1187 | 0,1060 |
| timbre | 2,4977 | 0,6929 | 0,1961 | 0,1407 | 0,1387 | 0,1085 | 0,0959 |
| ochre | 2,4547 | 0,6902 | 0,2004 | 0,1453 | 0,1429 | 0,1117 | 0,0981 |
| vellum | 2,6246 | 0,7333 | 0,2214 | 0,1567 | 0,1548 | 0,1187 | 0,1060 |
| agate | 2,4544 | 0,7161 | 0,2021 | 0,1398 | 0,1377 | 0,1081 | 0,0955 |
| Merkez · relief | 2,6319 | 0,7862 | 0,2195 | 0,1567 | 0,1548 | 0,1276 | 0,1065 |
| Merkez · timbre | 2,5044 | 0,7474 | 0,1939 | 0,1406 | 0,1387 | 0,1165 | 0,0959 |
| Merkez · ochre | 2,4620 | 0,7466 | 0,1981 | 0,1453 | 0,1429 | 0,1192 | 0,0981 |
| Merkez · vellum | 2,6319 | 0,7862 | 0,2195 | 0,1567 | 0,1548 | 0,1276 | 0,1065 |
| Merkez · agate | 2,4609 | 0,7716 | 0,1977 | 0,1397 | 0,1377 | 0,1155 | 0,0949 |

Her yaşta 19.836 örnek var. İlk tam açık kareden altı kare sonrasına kadar hareketli sahne ile aynı yöntem ve fazdaki boş duvarın farkı ölçüldü. Alanın çevresi örtülü kalabildiğinden bu fark komşu etkilerini de içerebilir.

## V3’ten kötü koşul ve yeni olay sayıları

| Yöntem | RGB | Değişim | Duruş | Merkez | Açılma | Yeni alan | Yeni adım | Yeni renk |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| shield | 60 | 4 | 60 | 60 | 6 | 1671 | 179 | 272 |
| track | 6 | 23 | 6 | 60 | 78 | 3898 | 1 | 252 |
| settle | 0 | 0 | 0 | 0 | 2 | 3485 | 183 | 604 |
| combined | 60 | 38 | 6 | 17 | 119 | 3374 | 4 | 222 |
| relief | 120 | 0 | 66 | 120 | 26 | 4797 | 283 | 559 |
| timbre | 112 | 0 | 117 | 118 | 4 | 2298 | 462 | 600 |
| ochre | 96 | 0 | 117 | 114 | 3 | 2609 | 410 | 603 |
| vellum | 120 | 0 | 114 | 120 | 26 | 4797 | 283 | 559 |
| agate | 66 | 0 | 66 | 115 | 6 | 2270 | 361 | 563 |
| Merkez · relief | 120 | 0 | 66 | 120 | 27 | 3948 | 11 | 248 |
| Merkez · timbre | 114 | 0 | 117 | 120 | 6 | 1419 | 13 | 148 |
| Merkez · ochre | 96 | 0 | 117 | 119 | 3 | 1770 | 11 | 164 |
| Merkez · vellum | 120 | 0 | 117 | 120 | 27 | 3948 | 11 | 248 |
| Merkez · agate | 66 | 0 | 66 | 120 | 7 | 1514 | 11 | 141 |

İlk beş sütun 120 akışın kaçında V3’ten yüksek hata çıktığını gösteriyor. RGB, değişim, duruş ve merkez sütunları güncel hedefe, açılma ise ilk tam açık karede boş duvara göre.

Son üç sütunda boş akışa göre yeni olaylar sayıldı. 590.304 açık noktada V3 farkı en çok iki kodken yöntemin iki kodu aştığı olaylar yeni alan sayıldı. Ardışık iki karede açık 570.468 geçişte V3’ün RGB farkı 518.346 kez, R−G ve B−G farkları 520.005 kez sabit kaldı. Bu alt kümelerde bir kodu aşan yeni değişimler yeni adım ve yeni renk sütunlarına girdi. Eşikler [önceki ölçülerdeki](surface_metrics.py) gibi korundu.

## Aynı konumdaki en büyük hata artışları

| Yöntem | Pencere | Koşul | Kare | x, y | V3 | Hata | Artış |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| relief | 1 × 1 | `slit/88/fine/0/late` | 24 | 13, 10 | 4,0000 | 10,0000 | 6,0000 |
| relief | 5 × 5 | `matched/32/fine/0/missing` | 16 | 21, 11 | 0,6951 | 2,8820 | 2,1869 |
| timbre | 1 × 1 | `different/32/fine/0/true` | 8 | 11, 9 | 12,0000 | 20,0000 | 8,0000 |
| timbre | 5 × 5 | `different/56/fine/0/missing` | 12 | 8, 11 | 0,9699 | 6,4855 | 5,5155 |
| ochre | 1 × 1 | `different/32/fine/0/missing` | 8 | 5, 7 | 4,0000 | 11,0000 | 7,0000 |
| ochre | 5 × 5 | `different/88/fine/0/missing` | 18 | 9, 11 | 1,1618 | 5,6156 | 4,4538 |
| vellum | 1 × 1 | `different/32/fine/0/true` | 8 | 11, 9 | 12,0000 | 22,0000 | 10,0000 |
| vellum | 5 × 5 | `different/88/fine/0/missing` | 38 | 20, 11 | 0,9269 | 6,2071 | 5,2802 |
| agate | 1 × 1 | `different/32/fine/1/missing` | 9 | 8, 7 | 3,0000 | 12,0000 | 9,0000 |
| agate | 5 × 5 | `different/88/fine/0/missing` | 18 | 9, 11 | 1,1618 | 6,1321 | 4,9703 |
| Merkez · relief | 1 × 1 | `slit/32/wide/1/late` | 12 | 21, 12 | 2,0000 | 8,0000 | 6,0000 |
| Merkez · relief | 5 × 5 | `matched/88/fine/1/late` | 37 | 18, 11 | 0,7069 | 3,1835 | 2,4765 |
| Merkez · timbre | 1 × 1 | `different/32/fine/0/true` | 6 | 5, 9 | 15,0000 | 23,0000 | 8,0000 |
| Merkez · timbre | 5 × 5 | `different/56/fine/0/missing` | 16 | 15, 11 | 1,2481 | 7,1360 | 5,8879 |
| Merkez · ochre | 1 × 1 | `different/32/fine/0/missing` | 8 | 5, 7 | 4,0000 | 11,0000 | 7,0000 |
| Merkez · ochre | 5 × 5 | `matched/88/fine/1/late` | 37 | 18, 11 | 0,7069 | 5,4643 | 4,7574 |
| Merkez · vellum | 1 × 1 | `different/32/fine/0/true` | 8 | 11, 9 | 12,0000 | 22,0000 | 10,0000 |
| Merkez · vellum | 5 × 5 | `different/56/fine/0/missing` | 12 | 8, 11 | 0,9699 | 6,5547 | 5,5847 |
| Merkez · agate | 1 × 1 | `different/32/fine/1/missing` | 9 | 8, 7 | 3,0000 | 12,0000 | 9,0000 |
| Merkez · agate | 5 × 5 | `different/88/fine/1/missing` | 19 | 10, 11 | 1,0377 | 6,3105 | 5,2728 |

Pikselde üç mutlak kanal hatasının en büyüğü, 5 × 5 pencerede işaretli kanal ortalamalarının RMS değeri kullanıldı. Her yöntem için aynı konum ve karede V3’e göre en büyük artış seçildi. Koşul anahtarı sahne, kare/sn, vekil, faz ve vektör türünü içeriyor. Kare, x ve y sıfırdan sayılıyor. Konum pencerenin merkezidir.

## Bağımsızlık ve tekrar

[Koşu kodu](unseen.py) her yöntem için aynı salt okunur `(x, p, q, None, slot, other, past, trust, age, mv)` verisini veriyor. İlk üç alan giriş rengiyle iki ara aşamayı içeriyor. Dördüncü alan boş. Sonraki üç alan yenilenen fazı, taşınmış diğer faz katkısını ve aynı fazın eski katkısını gösteriyor. Güven bir, yaş sıfır ve hareket vektörü piksel biriminde. V3 yalnız karşılaştırmada, bütün modellerin ardından hesaplandı. Hiçbir ekran çıktısı geçmişe yazılmadı. Bir adayın girdileri değiştirmesi veya dördüncü alana konulan sahte dizinin denetimde sonucu değiştirmesi koşuyu geçersiz kılar.

Etiketsiz satırlarda `batch(t)` çalıştı. Relief ve Tonal için `change=-1` varsayımı korundu. **Merkez** satırlarında ikinci bir gözlem için önceki ham RGB aynı hareket vektörüyle taşındı. Güncel merkezden en büyük mutlak kanal farkı 0–1 aralığında `pic` çağrısına verildi. Önceki kare veya geçerli konum yoksa `change=-1` ve `usable=False`. Kusurlu vektörlerle aynı işlem yapıldı. Bu karşı deney gerçek donanımda söz konusu verinin hazır bulunduğunu veya maliyetini göstermiyor.

Tam koşu tek iş parçacığında 142 saniye CPU zamanı kullandı ve 152 saniye sürdü. `odak` dizininde ilk komut yalnız girdileri doğrular. İkinci komut [kaydı](evidence/unseen.json) yeniden üretir. [Son komut](unseen_report.py) kaynakları, örnek sayımlarını, koşul ortalamalarını ve tabloları denetler. `--case` ile verilen akışın ham çıktı özetlerini de yeniden hesaplar.

```sh
python3 -B unseen_scene.py
python3 -B unseen.py
python3 -B unseen_report.py --case different/88/fine/0/missing
```

Bu sentetik doğruluk sınavı oyun çekimi veya GPU süresi içermiyor. Eski sınavların geçiş koşulları değişmedi.
