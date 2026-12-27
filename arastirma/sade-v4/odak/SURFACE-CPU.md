# Benzer renk, değişen yüzey · CPU sonuçları

**Adayların hiçbiri geçmedi.** On girdili koşuda Relief genel RGB hatasını V3’ün 2,9382 kodundan 2,9001’e indirdi. Yine de 176 akışın 90’ında ortalama hata arttı. Benzer renkli malzeme geçen merkezde dört adayın da hedef hatası V3’ü aştı.

Önceki ham merkez bilgisiyle Facet’in yeni RGB adımı sayısı 2.784’ten 24’e düştü. Karşılığında ilk açık kareden sonraki iz 0,9367’den 1,6065’e yükseldi. V3 aynı ölçüde 1,4557 kod verdi. Rivet ve Relief de bu karede V3’ü aştı. Merkez farkını kullanmayan Plane’in akış başına merkez ölçüleri iki koşuda birebir eşleşti.

[Önceden yazılan sınav](SURFACE.md) için [kontroller](evidence/surface_controls.json), [on girdili sonuçlar](evidence/surface_jointfit.json) ve [önceki merkezle karşı deney](evidence/surface_change.json) ayrı kaydedildi. Algoritma sürümü `6cad77a`. İkinci deney ek bilginin değerini sınar. Bu bilginin gerçek gölgelendiricide aynı biçimde mevcut olduğu veya maliyetsiz elde edileceği gösterilmedi.

## Görüntü ve geçişler

Aşağıdaki sayılar FP16 depolama ve RGB8 yuvarlaması sonrası 8 bit kod birimindedir. Her gözlem eşit ağırlıklı. On girdili olağan deney **10**, önceki merkez karşı deneyi **Merkez** etiketi taşır. Kontroller ikisinde de aynı sonuçları verdi.

| Yöntem | RGB | Değişim | Duruş | Açılma | Yeni alan | Yeni adım | Yeni renk |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,9382 | 1,0952 | 0,0897 | 4,5022 | 0 | 0 | 0 |
| shield | 3,0335 | 0,9932 | 0,0820 | 4,0316 | 5483 | 652 | 1395 |
| track | 2,2850 | 1,0883 | 0,1020 | 4,9951 | 7343 | 2 | 2211 |
| settle | 1,8108 | 0,5482 | 0,0509 | 3,0807 | 7446 | 2088 | 7323 |
| combined | 2,3387 | 1,1003 | 0,1018 | 5,2317 | 8291 | 0 | 2389 |
| 10 · plane | 3,0795 | 0,5729 | 0,0491 | 2,7291 | 9116 | 2808 | 9771 |
| 10 · facet | 2,9426 | 0,6021 | 0,0594 | 3,6212 | 10071 | 2784 | 7744 |
| 10 · rivet | 3,1217 | 0,6789 | 0,0602 | 3,7610 | 9202 | 2104 | 5801 |
| 10 · relief | 2,9001 | 0,6730 | 0,0591 | 3,6454 | 9819 | 2159 | 5610 |
| Merkez · plane | 3,0795 | 0,5729 | 0,0491 | 2,7291 | 9116 | 2808 | 9771 |
| Merkez · facet | 3,0267 | 0,7471 | 0,0604 | 3,6087 | 6384 | 24 | 1185 |
| Merkez · rivet | 3,2018 | 0,8007 | 0,0645 | 3,7521 | 6538 | 17 | 2771 |
| Merkez · relief | 2,9829 | 0,7963 | 0,0627 | 3,6376 | 6541 | 16 | 2286 |

RGB, o anki girdiye aynı vekil ağın art arda üç kez uygulanmasıyla elde edilen hedefe göre kanal başına ortalama mutlak hata. Değişim, iki ardışık kare arasında aynı pikseldeki **işaretli** hedef hatasının değişiminin ortalama mutlak değeri. Duruş bu son ölçünün tam beklemedeki değeri. Açılma, nesne veya ışık çekildiği anda görüntülü ve boş akışın farkının ortalama mutlak değeri. Açılan pikselde çevrenin gerçek etkisi de sürebilir. Hedef hatasını bu nedenle ayrıca verdik.

Son üç sütunda boş akıştan farkı ölçtük. 2.062.720 açık merkezde V3 en fazla iki kod fark verirken yöntemin en az bir kanalda iki kodu aştığı durumlar yeni alan sayıldı. İki karede de açık 1.964.800 geçişte V3 farkı 1.741.722 kez RGB’de, 1.753.605 kez R−G ve B−G’de sabit kaldı. İlgili alt kümede bir kodu aşan yeni değişimler sırasıyla yeni adım ve yeni renk sütunlarında. Aynı olay iki sütuna girebilir.

## Kaç akışta hata arttı?

| Yöntem | RGB | Değişim | Duruş RGB | Duruş değişimi | Merkez | Açılma |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 0 |
| shield | 88 | 58 | 88 | 54 | 88 | 29 |
| track | 0 | 99 | 0 | 138 | 0 | 151 |
| settle | 0 | 41 | 0 | 44 | 0 | 69 |
| combined | 71 | 79 | 56 | 140 | 80 | 176 |
| 10 · plane | 112 | 43 | 176 | 24 | 121 | 51 |
| 10 · facet | 85 | 45 | 138 | 31 | 85 | 50 |
| 10 · rivet | 132 | 33 | 144 | 38 | 134 | 54 |
| 10 · relief | 90 | 49 | 120 | 45 | 99 | 69 |
| Merkez · plane | 112 | 43 | 176 | 24 | 121 | 51 |
| Merkez · facet | 120 | 41 | 138 | 21 | 126 | 50 |
| Merkez · rivet | 138 | 31 | 144 | 35 | 150 | 53 |
| Merkez · relief | 120 | 47 | 120 | 45 | 138 | 68 |

Sütunlar 176 ayrı akışta V3’ten yüksek hatalı koşul sayıları. Duruş RGB ile duruş değişimi birbirinden ayrı. Merkez her şeritteki tek sabit koordinatın hedef hatası. Yalnız açılma için eşli boş akış kullanıldı. Bir koşuldaki iyileşme başka bir koşuldaki gerilemeyi silmiyor.

## Renk ve keskin kenar

| Yöntem | R−G | B−G | Y | Renk kaybı | İç aşım | Dış aşım | Kenar kaybı |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 3,3073 | 1,0112 | 2,2549 | 1,6570 | 0,8459 | 0,8935 | 6,0946 |
| shield | 4,2487 | 1,3971 | 1,9189 | 2,4275 | 0,8618 | 0,9246 | 5,1652 |
| track | 3,0168 | 1,1305 | 1,5268 | 1,6845 | 0,6938 | 0,6813 | 5,1460 |
| settle | 2,4083 | 0,9238 | 1,2271 | 1,3094 | 0,5587 | 0,5519 | 3,0493 |
| combined | 3,3885 | 1,1712 | 1,4810 | 1,7969 | 0,6476 | 0,7763 | 5,4777 |
| 10 · plane | 3,8633 | 1,0884 | 2,0713 | 2,0299 | 1,0203 | 0,9887 | 3,7714 |
| 10 · facet | 3,7891 | 0,9906 | 2,0230 | 1,9926 | 0,8201 | 1,0231 | 3,8702 |
| 10 · rivet | 3,9638 | 1,0654 | 2,1899 | 2,0864 | 0,8900 | 1,0984 | 4,1881 |
| 10 · relief | 3,5651 | 1,0957 | 2,0664 | 1,9419 | 0,7953 | 1,0294 | 4,1916 |
| Merkez · plane | 3,8633 | 1,0884 | 2,0713 | 2,0299 | 1,0203 | 0,9887 | 3,7714 |
| Merkez · facet | 3,9439 | 1,0172 | 2,0949 | 2,0441 | 0,8593 | 1,0476 | 4,5381 |
| Merkez · rivet | 4,0977 | 1,0945 | 2,2625 | 2,1332 | 0,9184 | 1,1145 | 4,8459 |
| Merkez · relief | 3,7142 | 1,1278 | 2,1378 | 1,9961 | 0,8271 | 1,0382 | 4,8680 |

İlk üç sütun hedefe göre mutlak renk farkı hatalarını ve parlaklık hatasını gösteriyor. Y için katsayılar 0,2126 / 0,7152 / 0,0722. Renk kaybı, R−G ve B−G genliklerinin hedefe göre yalnız eksilen kısımlarının ortalaması. 200.544 yatay veya düşey komşu çiftinin her biri hareketli sınırı kesiyor. İki hedef pikselinin belirlediği kanal aralığından dışarı taşma, nesne veya ışık bandı tarafında iç aşım, arka plan tarafında dış aşım. Kenar kaybı, iki komşu arasındaki kanal farkının hedefe göre yalnız eksilen kısmı. Renk ve kenar denetimleri tek başına gerçek görüntüde keskinliğin korunduğunu kanıtlamaz.

## Geçiş yönü ve açılıştan sonraki kareler

| Yöntem | İlk temas | Gidiş | Hareket | Duruş | Dönüş | Tümü |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,9570 | 3,2617 | 3,2717 | 2,6269 | 3,2817 | 2,9382 |
| shield | 3,1340 | 3,3134 | 3,3174 | 2,7355 | 3,3213 | 3,0335 |
| track | 2,3907 | 2,6525 | 2,6644 | 1,8919 | 2,6764 | 2,2850 |
| settle | 1,8040 | 1,9416 | 1,9412 | 1,7014 | 1,9408 | 1,8108 |
| combined | 2,3940 | 2,7025 | 2,7139 | 1,9694 | 2,7253 | 2,3387 |
| 10 · plane | 3,0234 | 3,1569 | 3,1553 | 3,0434 | 3,1537 | 3,0795 |
| 10 · facet | 2,9878 | 3,0286 | 3,0223 | 2,8551 | 3,0160 | 2,9426 |
| 10 · rivet | 3,1799 | 3,2268 | 3,2209 | 3,0105 | 3,2150 | 3,1217 |
| 10 · relief | 2,9511 | 3,0160 | 3,0107 | 2,7807 | 3,0053 | 2,9001 |
| Merkez · plane | 3,0234 | 3,1569 | 3,1553 | 3,0434 | 3,1537 | 3,0795 |
| Merkez · facet | 3,1061 | 3,1912 | 3,1837 | 2,8570 | 3,1762 | 3,0267 |
| Merkez · rivet | 3,2874 | 3,3803 | 3,3738 | 3,0132 | 3,3673 | 3,2018 |
| Merkez · relief | 3,0618 | 3,1748 | 3,1687 | 2,7838 | 3,1626 | 2,9829 |

İlk temas, hareketli şeklin ölçüm alanına ilk girdiği kare. Gidiş ve dönüş iki yönü ayrı, hareket ikisini birlikte kapsıyor. Duruş burada bekleme sırasındaki RGB hatası. Tümü son altı boş kareyi de içeriyor. Örtüşen sütunlar toplanmamalı.

| Yöntem | Açılma | +1 | +2 | +3 | +4 | +5 | +6 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 4,5022 | 1,4557 | 0,2790 | 0,1550 | 0,1470 | 0,1470 | 0,1470 |
| shield | 4,0316 | 1,3262 | 0,2421 | 0,1590 | 0,1520 | 0,1520 | 0,1520 |
| track | 4,9951 | 1,6165 | 0,2941 | 0,1692 | 0,1613 | 0,1613 | 0,1613 |
| settle | 3,0807 | 0,8601 | 0,3283 | 0,1787 | 0,1620 | 0,1618 | 0,1618 |
| combined | 5,2317 | 1,5885 | 0,2870 | 0,1688 | 0,1622 | 0,1622 | 0,1622 |
| 10 · plane | 2,7291 | 0,8217 | 0,3206 | 0,1576 | 0,1442 | 0,1442 | 0,1442 |
| 10 · facet | 3,6212 | 0,9367 | 0,3337 | 0,1782 | 0,1671 | 0,1671 | 0,1671 |
| 10 · rivet | 3,7610 | 1,0423 | 0,3054 | 0,1731 | 0,1672 | 0,1672 | 0,1672 |
| 10 · relief | 3,6454 | 1,0388 | 0,2992 | 0,1690 | 0,1607 | 0,1607 | 0,1607 |
| Merkez · plane | 2,7291 | 0,8217 | 0,3206 | 0,1576 | 0,1442 | 0,1442 | 0,1442 |
| Merkez · facet | 3,6087 | 1,6065 | 0,2776 | 0,1741 | 0,1671 | 0,1671 | 0,1671 |
| Merkez · rivet | 3,7521 | 1,5935 | 0,2670 | 0,1729 | 0,1672 | 0,1672 | 0,1672 |
| Merkez · relief | 3,6376 | 1,5342 | 0,2629 | 0,1666 | 0,1607 | 0,1607 | 0,1607 |

Boş akışa göre her yaşta 97.920 örnek var. Açılma ilk tam açık piksel. Sonrasında tekrar kapanmadan geçen altı kare ölçüldü. Eşli değişim için iki karenin de açık olması gerektiğinden ilk açık karede önceki kapalı kareye göre adım hesaplanmadı. Güncel hedefe karşı değişim ölçüsünde böyle bir kısıt yok.

## Aynı merkez, farklı olay

| Yöntem | Yaprak | Benzer | Farklı | Işık | Gölge |
| --- | ---: | ---: | ---: | ---: | ---: |
| V3 | 3,0656 | 2,4254 | 3,1569 | 3,5212 | 2,6084 |
| shield | 2,9640 | 2,5849 | 3,2335 | 3,6904 | 2,7872 |
| track | 2,4540 | 1,9248 | 2,5723 | 2,9231 | 2,1706 |
| settle | 1,8562 | 1,5997 | 1,8646 | 2,0271 | 1,6648 |
| combined | 2,4877 | 1,9140 | 2,6160 | 2,9265 | 2,1960 |
| 10 · plane | 3,1217 | 2,9257 | 3,1209 | 3,4569 | 2,9294 |
| 10 · facet | 2,9960 | 2,8154 | 2,8695 | 3,2062 | 2,8127 |
| 10 · rivet | 3,2509 | 3,0866 | 3,1646 | 3,4326 | 3,0870 |
| 10 · relief | 3,0373 | 2,7931 | 2,9168 | 3,2354 | 2,8551 |
| Merkez · plane | 3,1217 | 2,9257 | 3,1209 | 3,4569 | 2,9294 |
| Merkez · facet | 3,2693 | 2,8153 | 2,9884 | 3,2717 | 2,8265 |
| Merkez · rivet | 3,5254 | 3,0868 | 3,2718 | 3,4976 | 3,1145 |
| Merkez · relief | 3,3145 | 2,7929 | 3,0227 | 3,3129 | 2,8807 |

Her şeritte tek sabit koordinattaki ortalama hedef hatası. Yaprakta renk girdisi hep aynı kalırken iki komşu değişti. Benzer ve farklı nesneler aynı konumu örttü. Işık ve gölgede aynı yüzey aydınlandı veya karardı. Her sahnenin geçerli vektör türleri bir arada.

## Yüzey ve katkı denetimi

| Vektör | Yüzey | Gözlem | Hatalı vektör | Yeni | Aynı faz | Diğer faz |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| true | same | 680448 | 0 | 0,0154 | 0,3346 | 0,1537 |
| true | changed | 29472 | 0 | 0,3016 | 3,2595 | 3,5867 |
| late | same | 677312 | 61632 | 0,0166 | 0,2720 | 0,1558 |
| late | changed | 32608 | 31264 | 0,2971 | 3,4802 | 3,5889 |
| missing | same | 669216 | 19712 | 0,0191 | 0,3704 | 0,1757 |
| missing | changed | 40704 | 14464 | 0,3270 | 3,6758 | 3,7577 |

Üç hareketli malzeme sahnesinde, verilen vektörle önceki karede bulunan en yakın pikselin malzeme kimliğini güncel kimlikle karşılaştırdık. `same` aynı sınıfı, `changed` değişen sınıfı gösterir. Bu etiketler aynı doku noktasının kusursuz eşlendiği anlamına gelmez. Hatalı vektör sayısı, verilen vektörün analitik hareketten farklı olduğu gözlemleri gösteriyor. Gölge ile ışıkta malzeme ve gerçek vektör değişmediği için bu tabloya girmediler.

Yeni, aynı faz ve diğer faz sütunlarında tam güncel ilk iki ağ geçişinden hesaplanan katkılara göre ortalama mutlak hata var. Yeni, bu karede ölçülen katkı. Diğer ikisi saklanan iki katkının hareketle taşınmış hali. İkinci fazdaki güncel ölçüm eski ilk fazdan etkilenebildiği için yeni ölçümü mutlak doğru varsaymadık. Hiçbir yüzey etiketi veya tam güncel referans adaya verilmedi.

## En büyük yerel gerilemeler

| Yöntem | Pencere | Koşul | Kare | x, y | V3 | Yöntem hatası | Artış |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| shield | 1 × 1 | `far/30/fine/1/late` | 9 | 15, 6 | 4,0000 | 11,0000 | 7,0000 |
| shield | 5 × 5 | `far/90/fine/1/late` | 15 | 5, 19 | 0,1424 | 4,8855 | 4,7432 |
| track | 1 × 1 | `light/30/wide/0/true` | 8 | 9, 32 | 27,0000 | 36,0000 | 9,0000 |
| track | 5 × 5 | `light/30/wide/0/true` | 18 | 20, 32 | 17,6454 | 25,1549 | 7,5094 |
| settle | 1 × 1 | `light/30/wide/0/true` | 8 | 11, 31 | 17,0000 | 24,0000 | 7,0000 |
| settle | 5 × 5 | `far/30/fine/0/true` | 6 | 4, 19 | 0,6963 | 4,7340 | 4,0377 |
| combined | 1 × 1 | `light/30/wide/0/true` | 9 | 13, 43 | 23,0000 | 30,0000 | 7,0000 |
| combined | 5 × 5 | `light/30/wide/0/true` | 9 | 14, 45 | 15,3388 | 20,9285 | 5,5896 |
| 10 · plane | 1 × 1 | `leaves/90/fine/0/true` | 22 | 16, 17 | 4,0000 | 10,0000 | 6,0000 |
| 10 · plane | 5 × 5 | `far/30/fine/0/true` | 6 | 4, 4 | 0,6796 | 5,9854 | 5,3058 |
| 10 · facet | 1 × 1 | `light/30/wide/0/true` | 8 | 11, 31 | 17,0000 | 24,0000 | 7,0000 |
| 10 · facet | 5 × 5 | `far/30/fine/0/true` | 6 | 4, 4 | 0,6796 | 5,7408 | 5,0612 |
| 10 · rivet | 1 × 1 | `leaves/30/wide/0/missing` | 7 | 9, 33 | 2,0000 | 9,0000 | 7,0000 |
| 10 · rivet | 5 × 5 | `far/30/fine/0/true` | 6 | 4, 19 | 0,6963 | 5,5890 | 4,8928 |
| 10 · relief | 1 × 1 | `leaves/30/wide/0/true` | 21 | 7, 4 | 2,0000 | 8,0000 | 6,0000 |
| 10 · relief | 5 × 5 | `far/30/fine/0/true` | 6 | 4, 19 | 0,6963 | 5,5630 | 4,8667 |
| Merkez · plane | 1 × 1 | `leaves/90/fine/0/true` | 22 | 16, 17 | 4,0000 | 10,0000 | 6,0000 |
| Merkez · plane | 5 × 5 | `far/30/fine/0/true` | 6 | 4, 4 | 0,6796 | 5,9854 | 5,3058 |
| Merkez · facet | 1 × 1 | `leaves/30/wide/0/late` | 18 | 18, 8 | 7,0000 | 14,0000 | 7,0000 |
| Merkez · facet | 5 × 5 | `far/30/fine/1/true` | 21 | 7, 4 | 0,7554 | 5,8800 | 5,1245 |
| Merkez · rivet | 1 × 1 | `leaves/45/wide/0/true` | 11 | 14, 34 | 2,0000 | 9,0000 | 7,0000 |
| Merkez · rivet | 5 × 5 | `far/30/fine/1/true` | 21 | 7, 4 | 0,7554 | 5,6706 | 4,9151 |
| Merkez · relief | 1 × 1 | `leaves/30/wide/1/missing` | 18 | 18, 8 | 5,0000 | 12,0000 | 7,0000 |
| Merkez · relief | 5 × 5 | `far/30/fine/0/true` | 6 | 4, 19 | 0,6963 | 5,5630 | 4,8667 |

Aynı pikselde veya 5 × 5 pencerede yöntem hatasından V3 hatasını çıkarıp en büyük artışı seçtik. Piksel ölçüsü en büyük mutlak kanal farkı. Pencerede üç işaretli kanal ortalamasının RMS değeri kullanıldı. Sıfırdan sayılan x, y pencerenin **merkezidir**. Kare de sıfırdan sayılıyor. Koşul sırası sahne, kare/sn, vekil, başlangıç fazı ve rehber. Bütün 2.603.040 hedef noktası ve pencere tarandı. Boş akışla eşli sonuçlarda pencerenin tamamı açık olmalı. Bu ek ölçümün 1.725.920 geçerli penceresi var.

## Sahne ve hareket

- 25 × 52 piksel plakada her biri 13 satırlık dört renk ve doku örneği. Ortak dört merkez x=12 ve y=6, 19, 32, 45. Her merkez çevresinde 17 × 5 ölçüm noktası. İki ana renk (33,26,24) ve (94,81,92). Benzer nesnenin kırmızı ve mavi farkları (+3,−4) ile (−6,+5). Yeşil kanal aynı Y değerini koruyor. İki dokunun biri eğik sinüs, diğeri çapraz çarpılmış kosinüs. İkisinin de renk değişimi sıfır parlaklık farkı veriyor.
- `leaves` üstteki yaprağı ve alttaki renkli yansımayı merkez satırın dışında oynatıyor. `near` aynı parlaklıktaki diğer renk ve dokuyu, `far` belirgin farklı bir rengi kullanıyor. `light` yerel ışığı 1,65 ile, `shadow` kısa gölgeyi 0,53 ile çarpıyor. Gölgenin gidişteki ön kenarı nesneyle aynı konum ve hızda. Tüm şekiller piksel merkezlerinde analitik olarak örneklendi.
- 30, 45, 60, 90 kare/sn, `wide` ve `fine` vekilleri, iki faz. Dört ısınma karesi, x=−4’ten x=19’a 1/5 s hareket, 4/15 s tam duruş, aynı sürede ters hareket ve altı son kare. Isınma dışındaki gözlemler puanlandı. 240 koşuldan 64’ü özdeş rehberli ışık ve gölge tekrarları. Bunlar kayıtta `alias` ile asıl akışa bağlı. Ayrı sayılan 176 akışta 8.360 kare üretildi.
- `true` hareketli malzemenin güncel pikselinden önceki konumuna giden yatay vektör, diğer yerlerde sıfır. Yeni açılan arka planda vektör sıfır olsa da önceki merkez kapalı olabilir. `late` aynı ekran konumundaki bir önceki kare vektörü. `missing` şeklin sınırına dört yönlü komşu olan piksellerde sıfır, diğerlerinde doğru vektör. Işık ve gölge duran yüzeyin hareketini değiştirmiyor.

## Aday girdisi ve doğrulama

[Akış kodu](surface.py) her yöntem için aynı salt okunur dizileri kullanıyor. `batch(t)` girdisi sırasıyla `(x, p, q, None, slot, other, past, trust, age, mv)`. `x` 0–1 aralığında RGB girişi, `p` ve `q` ilk iki aşamanın o karedeki değerleri. `slot` yenilenen faz. `other` diğer fazın, `past` aynı fazın önceki ham katkısı. Yatay taşıma doğrusal örnekleme ve sınırda kırpma kullanıyor. `trust` bir, `age` sıfır, `mv` ekran pikseli cinsinden iki bileşen. Bu değerler kusurlu vektörü önceden haber vermiyor.

İlk karede iki katkı da hesaplanıyor. Sonrasında faz 0’da ilk geçiş yenilenip ikinci katkı geçmişten ekleniyor. Faz 1’de taşınmış ilk katkı girişe eklenip ikinci geçiş yenileniyor. Boş duvarın aynı fazdaki girdileri birebir eşleştiğinde çıktısı tekrar kullanılıyor. Her akışta ham girdilerle rehberlerin, kontrol çıktılarının ve hedefin özetleri aynı olmak zorunda. V3 çıktısı en son hesaplanıyor. Dördüncü alana denetim sırasında farklı bir dizi verildiğinde adayların sonucunun değişmediği de sınanıyor.

[Merkez karşı deneyi](surface_change.py) on girdiye ek olarak yalnız tanı için önceki ham RGB örneğini kullanıyor. Verilen vektörle önceki giriş taşınıyor. `change` güncel pikselden en büyük mutlak kanal farkı, 0–1 aralığında. Önceki kare yoksa veya konum dışarıdaysa `change=-1` ve `usable=False`. Kalan konumlarda `usable=True`. Sıfırlanmış ve gecikmiş vektörler için de aynı kural geçerli. Merkez örneği, modelin `pic` çağrısı öncesinde hazırlanıyor.

[Ölçülerde](surface_metrics.py) kayıt anahtarı kodlama / sahne / rehber. Ham 8 bit birim ve FP16 → RGB8 ayrı tutuldu. `target` tam güncel hedefi, `paired` boş akışı kullanıyor. `centre_age*` tüm sahnelerde ortak yedi piksellik bandın takvimini, `age*` görünen gerçek şeklin çekilişini izliyor. Geçerli kenar çifti veya pencere kalmadığında ilgili tepe ölçüsü kayıtta yer almıyor. Tepe satırları ölçü, aynı yerde V3, aday, koşul sıra numarası, kare, x ve y içeriyor. `_growth` son ekli satırlarda ilk alan artış. Koşul sırası JSON’daki `cases` eklenme sırası.

## Tekrar

`odak` dizininde Python ve NumPy ile tek işlemci iş parçacığı kullanıldı. [Kayıt denetimi](surface_check.py) kaynak özetlerini, beş ortak yöntemin sonuçlarını, örnek sayılarını, tepe konumlarını ve bu belgedeki sayısal tabloları doğruluyor. İlk üç komut kayıtları tekrar üretir. Yalnız hazır sonuçları denetlemek için son komut yeterli.

```sh
python3 -B surface.py
python3 -B surface.py --candidate jointmodel.py --dependency jointfit.py echomodel.py evidence/jointweights.json evidence/weights.json evidence/gradweights.json --out evidence/surface_jointfit.json
python3 -B surface_change.py
python3 -B surface_check.py
```

Birden çok farklı `batch(t)` modülü `--candidate bir.py iki.py` biçiminde verilebilir. Çıktı adları benzersiz olmalı. Aday koşularında ayrı bir `--out` yolu gerekir. Ek kaynak dosyaları `--dependency` ile kayda girer. Bu CPU deneyi önceki sınavların yerine geçmez. Gerçek oyun görüntüsü, NVIDIA karşılaştırması veya donanım süresi ölçülmedi.
