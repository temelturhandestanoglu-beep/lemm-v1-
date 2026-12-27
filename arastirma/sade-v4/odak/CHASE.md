# Chase · Kısmi güven, sürgü ve hızlı ışık değişimleri

**Dört aday da son duruşta 32 koşulun tamamında V3’ün gerisinde kaldı.** Eksik ve kısmi katkıda ortalama RGB hatası azaldı. Tam güvende bu kazanç tersine döndü. Amber ve Topaz eksik katkıda hiçbir koşulda gerilemediği halde tüm görüntüde 32 koşulun her birinde daha yüksek RGB hatası verdi. Prizm ve Iris 16 koşulda geriledi. Dört adayda da ortalama RGB kenar hatası ve hedefe göre renk kaybı arttı.

[Üreteç](chase_scene.py) ve [geometri testleri](test_chase_scene.py) adaylardan önce sabitlendi. Girdilerin SHA-256 özeti `e8d497800fbb0780184a2a282d8cfdba34d5784b8ed5d5f30fd1b44f5e2ef4bb`. [Ölçüm](chase.py) `e9016dda4ef342170a84d38bcf12e4da17439bed` sürümünde dondurulan dört adayı ayrı ayrı çalıştırır. [Tam kayıt](evidence/chase.json) iki görüntü dizisinin bütün koşullarını ve en kötü örneklerini içerir. Adaylar aynı merkezde V3, Shield ve Galena ile karşılaştırılır. Bu sınavda yeni kabul ölçütü veya ayar seçimi yoktur.

## Sahne ve eş

Delikli metal sürgü, koyu oyuklar ve renkli ince yollar taşıyan bir panonun önünden geçer. Panodaki ışık dizisi saniyede 24 kez değişir. Ters yönde ilerleyen bir gölgelik panel ışığını ve malzeme rengini birlikte %18,75’e indirir. Sürgü keskin kenarlı ve opaktır. Her piksel bir yüzeye aittir. Sürgüsüz eş aynı panoyu, lambaları, gölgeyi ve kamera yolunu taşır. Açık konumlarda iki girdinin RGB değerleri birebir aynıdır.

Kamera 1/3 saniyede durur. İlk yarım saniyenin sonunda sürgü durur ve ışıklar söner. İlk dört kare ısınmadır. Ardından 2/3 saniye kaydedilir. Son duruşa yalnız bir önceki kareyle de eşleşen sabit girişler alınır. 36 × 24 ve 48 × 32 çözünürlükte, 36 ve 60 kare/s ile dört geometrik dizi vardır. Bunlar iki ağ vekili (`wide`, `fine`), iki başlangıç fazı ve iki hareket rehberiyle 32 koşul verir. Diziler farklı çözünürlüklerde ayrı piksel desenleri taşır. Olay ve sürgüsüz eşin **her birinde** 1.152 kare, 1.382.400 piksel ve iç alanda 614.400 ölçüm merkezi vardır. Dıştaki beş piksel ölçülmez.

`exact` güncel yüzeyden önceki konumuna gider. Kamera ve sürgü tamsayı adımlarla hareket ettiği için örnek iki yüzeyi karıştırmaz. `late` aynı ekran konumundaki bir kare eski vektörü kullanır. Lambalar etkin olduğu sırada 5 × 4 piksellik karo gruplarının beşte birinde bu vektör sıfırlanır. Değerlendirme iki rehberde de gerçek hareketi kullanır. Açılma, ışık geçişi ve gölge maskeleri ekrandaki aynı piksel yerine **panodaki aynı noktanın** önceki görünümüne göre oluşturulur.

## Güven ve eksik katkı

Önceki kareye seçilen rehberle gidilir. Konum dışarıdaysa veya sürgü ve pano arasında yüzey değişmişse güven sıfırdır. Diğer konumlarda en büyük mutlak RGB farkı, 8 bit kod cinsinden 6, 18, 42 ve 80 sınırlarını geçtikçe güven 1’den başlayarak her eşikte ¼ azalır. Eşik eşitliği düşük güven grubundadır. Bağımsız bir kesinti de etkin bölümde görüntüyü tarar. 5 × 5 iç alanda katkı tümüyle silinir, dışına doğru üç halkada üst sınır ¼, ½ ve ¾ olur. Uygulanan güven, iki kaynağın verdiği en küçük değerdir. Bozuk vektör benzer renkte yanlış bir yüzeye gidebilir. Bu yüzden, gecikmiş rehber tüm açılmaları algılayamaz.

| Güven | Eksik pay | Olay | Sürgüsüz |
| ---: | ---: | ---: | ---: |
| 0 | 1 | 153.324 | 146.836 |
| ¼ | ¾ | 63.496 | 75.800 |
| ½ | ½ | 28.912 | 31.904 |
| ¾ | ¼ | 60.404 | 70.320 |
| 1 | 0 | 308.264 | 289.540 |

Başlangıç fazı değiştiği için her satırın tam yarısı A, yarısı B gözlemidir. 16.040 merkez kesintinin çekirdeğindedir. Bu sayı tüm eksik merkezlere dahildir. Olayda güvenin 0 ile 1 arasında kaldığı 152.812 merkez vardır. Doğru rehberde 7.596 açılmanın tamamında güven sıfırdır. Gecikmiş rehberde aynı noktalardan 5.436’sında güven sıfır, 1.520’sinde ara, 640’ında tamdır.

Güven c olsun. İki geçmiş katkı önce taşınır, sonra her ikisi c ile çarpılır. A fazında ağın girdisi X, B fazında X ile azaltılmış A’nın kırpılmış toplamıdır. Ağın bu girdi üzerinde verdiği artış f olsun. Ölçülmeyen pay, taşınıp azaltılan diğer katkıya **0,6 × (1−c) × f** eklenerek hesaplanır. Faz sırasına göre A ve B katkıları X’e uygulanırken ara P ve son Q ayrı ayrı 0–1 aralığına kırpılır. Geçmişe yalnız ölçülen f ve azaltılmış diğer gözlem gider. Geçici doldurma ya da görüntü çıktısı saklanmaz.

- Sıfır güvende iki eski katkı da sıfırdır. A fazı (f, 0,6f), B fazı (0,6f, f) kullanır. Önceki katkıların silindiğini testte farklı geçmişlerle doğruladık.
- Her karede tam güven varsa akış [Veil](veil.py) ile birebir eşleşir. Önceki kayıp durumu sonraki tam güvenli kareleri etkileyebilir.
- On alanlı girdi sırasıyla X, P, Q, boş alan, faz, diğer geçmiş, aynı fazın geçmişi, güven, 1−güven ve harekettir. Önceki merkez farkı taşınmaz. Güven ve yaş ayrı ölçülmez. V3 en son hesaplanır. Her adaya aynı salt okunur giriş verilir. Denetim karelerinde boş alana farklı veri koymak hiçbir adayı değiştirmedi.

Yüzey kimliği üreteçten gelir. Güven basamakları, kesinti ve ara doldurma bu sınama için tanımlandı. Gerçek uygulamadaki güven kestirimi, komşu doldurma piramidi, geçerlilik ve yaş hesabı burada çalışmıyor. Tek CPU iş parçacığında alınan bu ölçüm gerçek oyun kalitesi, eğitilmiş ağın başarısı veya GPU maliyeti hakkında tek başına sonuç vermez.

## Olayın hedef hatası

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 5,2258 | 7,4778 | 6,8634 | 5,3522 | 2,7599 | 4,7365 |
| shield | 3,9039 | 5,5376 | 5,1549 | 4,2220 | 2,4635 | 3,3637 |
| galena | 5,5493 | 7,2835 | 6,0092 | 5,3679 | 2,7543 | 4,9591 |
| prizm | 5,6027 | 8,7542 | 6,5115 | 6,5254 | 2,8243 | 5,1629 |
| amber | 5,7906 | 7,8665 | 6,2059 | 5,3496 | 2,4411 | 5,3199 |
| iris | 5,6186 | 8,7626 | 6,5534 | 6,5507 | 2,8331 | 5,1806 |
| topaz | 5,8095 | 7,8870 | 6,2463 | 5,3772 | 2,4493 | 5,3421 |

Üst tablo FP16 saklama ve RGB8 yuvarlaması, alt tablo ham çıkış içindir. İkisinde de birim 8 bit renk kodudur. Hedef, o anki görüntüye seçili ağ vekilinin üç kez uygulanmasıdır. RGB kanal başına ortalama mutlak hatayı, RMS hata karelerinin ortalamasının karekökünü gösterir. Zaman, önceki işaretli hatayı yüzey hareketiyle taşıdıktan sonra kalan değişimin RMS değeridir. Tam açılmada bir önceki eşleşme engelin üzerinde kalabildiğinden bu ölçü görünürlük değişimini de içerir. R−G, B−G ve Y ilgili farkların ve parlaklığın hedefe göre ortalama mutlak hatasıdır. Y ağırlıkları 0,2126, 0,7152 ve 0,0722’dir.

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 5,2265 | 7,4692 | 6,8504 | 5,3433 | 2,7239 | 4,7316 |
| shield | 3,8954 | 5,5236 | 5,1395 | 4,2120 | 2,4325 | 3,3443 |
| galena | 5,5493 | 7,2741 | 5,9943 | 5,3584 | 2,7248 | 4,9551 |
| prizm | 5,5972 | 8,7472 | 6,4975 | 6,5164 | 2,7967 | 5,1540 |
| amber | 5,7844 | 7,8586 | 6,1947 | 5,3454 | 2,4033 | 5,3073 |
| iris | 5,6135 | 8,7555 | 6,5393 | 6,5427 | 2,8059 | 5,1720 |
| topaz | 5,8038 | 7,8793 | 6,2352 | 5,3737 | 2,4120 | 5,3300 |

Bundan sonraki tablolar FP16 → RGB8 sonuçlarıdır. Ortalamalarda her örnek eşit ağırlıklı. Koşul sayıları ise her koşulu bir kez sayar.

### Güven ve faz

| Yöntem | Eksik | ¼ | ½ | ¾ | Ara | Tam | Kesinti | Duruş |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,3634 | 7,0369 | 4,2118 | 3,0550 | 4,9284 | 4,3101 | 6,2635 | 3,9088 |
| shield | 4,7467 | 4,8828 | 3,0316 | 2,1951 | 3,4701 | 3,6997 | 3,9221 | 3,3994 |
| galena | 6,1863 | 6,4867 | 4,4088 | 3,3476 | 4,8527 | 5,5778 | 5,3653 | 5,8995 |
| prizm | 6,4276 | 6,2120 | 4,0109 | 3,0129 | 4,5310 | 5,7237 | 5,2986 | 5,7030 |
| amber | 6,5009 | 6,7204 | 4,2972 | 3,0516 | 4,8117 | 5,9226 | 5,4547 | 6,0610 |
| iris | 6,4276 | 6,2120 | 4,0109 | 3,0129 | 4,5310 | 5,7553 | 5,2986 | 5,7088 |
| topaz | 6,5009 | 6,7204 | 4,2972 | 3,0516 | 4,8117 | 5,9603 | 5,4547 | 6,0683 |

| Yöntem | A eksik | B eksik | A ara | B ara | A tam | B tam |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,5934 | 7,1334 | 5,0927 | 4,7640 | 4,3934 | 4,2269 |
| shield | 4,7242 | 4,7693 | 3,4684 | 3,4718 | 3,8460 | 3,5533 |
| galena | 6,8505 | 5,5220 | 5,1706 | 4,5349 | 5,6559 | 5,4996 |
| prizm | 6,4159 | 6,4393 | 4,4896 | 4,5723 | 5,8005 | 5,6469 |
| amber | 6,4703 | 6,5314 | 4,6570 | 4,9664 | 5,9696 | 5,8757 |
| iris | 6,4159 | 6,4393 | 4,4896 | 4,5723 | 5,8216 | 5,6891 |
| topaz | 6,4703 | 6,5314 | 4,6570 | 4,9664 | 5,9966 | 5,9240 |

Tam güven dışındaki merkezlerde geçmiş düzeltmesi devreye girmez. Prizm ile Iris, Amber ile Topaz aynı renk hesabını kullandıkları için bu alt grupların tek merkez hataları aynıdır. Komşu veya önceki karede tam güven bulunabildiğinden aynı sonuç zamansal ve mekânsal ölçülere genellenemez.

### Işık geçişleri ve sert sınırlar

| Yöntem | Aydınlanma | Kararma | Gölge | Çıkış | Sınır | İnce çizgi | Açılma | Hızlı açılma |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 8,4114 | 4,3243 | 2,9196 | 8,0504 | 6,1471 | 7,1485 | 6,2536 | 7,0247 |
| shield | 5,7082 | 2,6111 | 1,6562 | 5,6003 | 4,5974 | 5,2999 | 4,1975 | 4,7313 |
| galena | 7,0149 | 3,9728 | 2,7313 | 7,1654 | 6,7182 | 5,7415 | 5,3870 | 5,8848 |
| prizm | 8,4631 | 3,1135 | 1,8526 | 7,1092 | 7,1436 | 7,0931 | 5,0171 | 6,3251 |
| amber | 7,8725 | 3,5033 | 1,9629 | 7,3443 | 7,2438 | 6,3904 | 5,2701 | 6,1248 |
| iris | 8,4630 | 3,1150 | 1,8552 | 7,1094 | 7,1682 | 7,0988 | 5,0222 | 6,3251 |
| topaz | 7,8728 | 3,5050 | 1,9656 | 7,3447 | 7,2720 | 6,4110 | 5,2769 | 6,1248 |

Aydınlanma ve kararma, pano parlaklığının en az 32 kod değiştiği 43.312 ve 42.784 açık konumu gösterir. Gölgeye giren 33.152, çıkan 31.456 konum vardır. Sınır, dört komşudan en az birinin diğer yüzeyde olduğu 119.016 merkezi içerir. İnce çizgiler panel üzerindeki yolların örtülmediği 45.064 konumu kapsar. 15.192 açılmanın 3.320’sinde pano aynı anda en az 32 kod aydınlanır veya kararır. Alt kümeler çakışabilir.

### Sürgü arkasındaki iz

| Yöntem | Açılma | Hızlı açılma | İlk | İkinci | Üçüncü | Hata farkı | Renk farkı |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 3,7991 | 3,3289 | 3,8402 | 2,0874 | 1,2929 | 3,4448 | 3,2789 |
| shield | 4,1226 | 3,9800 | 4,1496 | 2,0680 | 1,3884 | 2,6081 | 2,6769 |
| galena | 3,9859 | 3,7143 | 4,0233 | 2,0267 | 1,3393 | 2,8943 | 2,9555 |
| prizm | 4,0839 | 3,7829 | 4,1059 | 2,0423 | 1,4214 | 2,6552 | 2,9319 |
| amber | 3,8881 | 3,6167 | 3,9173 | 1,9796 | 1,3468 | 2,7300 | 2,7712 |
| iris | 4,0941 | 3,7829 | 4,1186 | 2,0479 | 1,4070 | 2,6745 | 2,9505 |
| topaz | 3,8972 | 3,6167 | 3,9283 | 1,9910 | 1,3327 | 2,7487 | 2,7902 |

İlk beş sütun olay ile sürgüsüz eşin mutlak RGB farkıdır. İlk iki sütun tüm açılmaları ve hızlı ışık değişimindeki açılmaları gösterir. Sonraki üçü panodaki aynı noktayı art arda üç kare görünür kaldığı 12.576 açılmada izler. Komşu sürgü pikseli üç geçişli hedefi fiziksel olarak değiştirebilir. Bu yüzden son iki sütunda her iki görüntünün kendi hedefini çıkardık. İlk açık karede işaretli hataların farkını RGB’de, ardından R−G ve B−G’de ölçtük.

| Yöntem | Yeni alan | RGB adımı | Renk adımı | Son RGB | Son renk | Son zaman |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 1,1120 |
| shield | 2930 | 287 | 660 | 390 | 686 | 0,9026 |
| galena | 2336 | 687 | 709 | 1494 | 554 | 0,9201 |
| prizm | 3744 | 753 | 868 | 1520 | 824 | 0,7442 |
| amber | 3742 | 707 | 830 | 1483 | 742 | 0,7464 |
| iris | 3651 | 469 | 569 | 760 | 136 | 0,6811 |
| topaz | 3664 | 479 | 560 | 888 | 155 | 0,6880 |

Yeni alan 501.992 açık noktada V3’ün en büyük mutlak kanal izi iki kodu geçmezken yöntemin iki kodu geçtiği sayıdır. Ardışık açık karelerin adımları [Veil](VEIL.md) ile aynı ekran koordinatında ölçülür. Bu adım sayımları yukarıdaki dünya koordinatında takipten ayrıdır. 467.624 açık geçişte V3’ün eşli izi 425.288 kez RGB’de, 426.480 kez iki renk farkında sabittir. Bu alt kümelerde bir kodu aşan yeni adımları saydık. Son duruşta 134.400 geçişte V3’ün sabit kaldığı sayılar sırasıyla 109.039 ve 111.174. Son iki adım sütunu son duruşta çıktının kendisine uygulanır.

İlk açılmada dört adayın da eşli izi V3’ten büyük. Hedeflerin farkını çıkarınca dört adayın da RGB hata farkı V3’ten küçük. Bu nedenle açık merkezdeki tüm farkı geçmişten kalmış bir iz olarak yorumlamak yanıltıcı olabilir.

### Renk ve ayrıntı

| Yöntem | RGB kenar | Renk kenarı | Y kenarı | Kayıp | Ek | Renk kaybı | Renk artışı |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 4,7415 | 4,3862 | 4,3885 | 3,8334 | 0,7824 | 3,3320 | 2,0090 |
| shield | 3,7748 | 3,6436 | 3,3838 | 3,0002 | 0,6861 | 2,7612 | 1,5823 |
| galena | 4,5459 | 4,1755 | 4,1426 | 3,7030 | 0,7493 | 3,4673 | 1,9515 |
| prizm | 4,9290 | 4,7816 | 4,5618 | 4,1554 | 0,6685 | 4,9554 | 1,6427 |
| amber | 4,7872 | 4,1760 | 4,4866 | 3,8528 | 0,8520 | 3,5139 | 1,8454 |
| iris | 4,9508 | 4,8039 | 4,5867 | 4,1777 | 0,6675 | 4,9509 | 1,6732 |
| topaz | 4,8112 | 4,1996 | 4,5150 | 3,8749 | 0,8523 | 3,5135 | 1,8757 |

Her iç merkez ile iç alanda kalan sağ ve alt komşusu arasındaki işaretli fark, hedefin aynı kenarıyla karşılaştırılır. 1.177.600 kenarda RGB, iki renk farkı ve parlaklık ayrı ölçülür. Kayıp, hedefin mutlak RGB kenar büyüklüğünden eksilen kısım, ek ise onu aşan kısımdır. Renk kaybı ve artışı pikseldeki en büyük ve en küçük kanal arasındaki açıklığın hedefe göre eksik ve fazla paylarıdır. Yön değiştiren bir kenar mutlak büyüklüğünü koruyabildiği için işaretli farkın hatası da raporlandı.

### V3’ten kötü koşul sayısı

| Yöntem | RGB | Zaman | R−G | B−G | Eksik | Ara | Tam | Açılma | Kenar | Duruş |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| shield | 0 | 0 | 1 | 4 | 0 | 0 | 0 | 32 | 0 | 0 |
| galena | 24 | 0 | 12 | 13 | 0 | 16 | 32 | 29 | 6 | 32 |
| prizm | 16 | 12 | 16 | 16 | 16 | 16 | 27 | 30 | 16 | 32 |
| amber | 32 | 0 | 11 | 0 | 0 | 15 | 32 | 22 | 20 | 32 |
| iris | 16 | 13 | 16 | 16 | 16 | 16 | 27 | 32 | 16 | 32 |
| topaz | 32 | 0 | 13 | 0 | 0 | 15 | 32 | 23 | 22 | 32 |

Her sütun 32 koşul üzerinden sayıldı. Açılma eşli RGB izi, kenar işaretli RGB farkının hatası, diğer bölge başlıkları ortalama mutlak RGB hatasıdır.

### Sürgüsüz kontrol

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y | Eksik | Ara | Tam |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 4,7430 | 6,9270 | 6,8403 | 5,1749 | 2,7665 | 4,0924 | 6,8152 | 4,8349 | 3,6357 |
| shield | 3,5450 | 5,1654 | 5,0910 | 4,1707 | 2,3788 | 2,9172 | 4,3316 | 3,3836 | 3,2453 |
| galena | 4,9032 | 6,5737 | 5,9521 | 5,2987 | 2,7516 | 4,1470 | 5,7725 | 4,7233 | 4,5730 |
| prizm | 4,7577 | 7,5347 | 6,3764 | 6,1864 | 2,8165 | 4,1134 | 5,6959 | 4,3772 | 4,5159 |
| amber | 4,9840 | 6,8436 | 6,0838 | 5,1076 | 2,4409 | 4,3214 | 5,8305 | 4,6519 | 4,7589 |
| iris | 4,7711 | 7,5428 | 6,4232 | 6,2058 | 2,8255 | 4,1280 | 5,6959 | 4,3772 | 4,5443 |
| topaz | 5,0015 | 6,8624 | 6,1304 | 5,1323 | 2,4499 | 4,3415 | 5,8305 | 4,6519 | 4,7961 |

Bu dizi aynı lambaları ve gölgeyi taşır. Sürgü yokken de renk ve ayrıntı hataları ölçülür. Görüntü kendi kendisiyle karşılaştırılarak sıfır iz yazılmadı.

## En büyük yerel artışlar

Amber için 48 × 32, 60 kare/s, ince ağ, faz 0 ve doğru vektörlerle 7. karenin (34, 8) noktasında renk hatası sıfırdan 18 koda çıktı. 36 × 24, 60 kare/s, geniş ağ, faz 0 ve doğru vektörlerle 8. karede (16, 9) merkezli yerel hata 4,6592’den 9,8610’a yükseldi.

| Yöntem | Ölçü | Koşul | Kare | x, y | V3 | Hata | Artış |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| prizm | Piksel | `36x24/36/fine/0/exact` | 22 | 24, 17 | 18,0000 | 38,0000 | 20,0000 |
| prizm | Renk | `36x24/60/fine/0/exact` | 30 | 5, 10 | 28,0000 | 53,0000 | 25,0000 |
| prizm | Kare | `48x32/36/fine/0/exact` | 24 | — | 5,3044 | 10,2242 | 4,9198 |
| prizm | Zaman | `36x24/36/fine/1/exact` | 16 | — | 10,5447 | 11,9783 | 1,4336 |
| prizm | Bölge | `48x32/36/fine/0/exact` | 6 | 16, 8 | 5,3504 | 16,0620 | 10,7116 |
| prizm | Eksik | `36x24/60/fine/0/exact` | 21 | 13, 7 | 7,1498 | 16,5834 | 9,4336 |
| prizm | Ara | `36x24/36/fine/0/exact` | 6 | 16, 8 | 6,6321 | 16,5596 | 9,9275 |
| prizm | Açılma | `36x24/60/fine/0/exact` | 18 | 6, 7 | 11,0000 | 24,0000 | 13,0000 |
| prizm | Duruş | `48x32/36/fine/0/exact` | 24 | — | 5,3044 | 10,2242 | 4,9198 |
| amber | Piksel | `36x24/60/fine/1/exact` | 21 | 11, 5 | 13,0000 | 28,0000 | 15,0000 |
| amber | Renk | `48x32/60/fine/0/exact` | 7 | 34, 8 | 0,0000 | 18,0000 | 18,0000 |
| amber | Kare | `48x32/36/fine/0/exact` | 24 | — | 5,3044 | 8,0157 | 2,7113 |
| amber | Zaman | `36x24/60/fine/0/late` | 36 | — | 0,0000 | 1,1708 | 1,1708 |
| amber | Bölge | `36x24/60/wide/0/exact` | 8 | 16, 9 | 4,6592 | 9,8610 | 5,2019 |
| amber | Eksik | `48x32/36/fine/1/late` | 16 | 10, 24 | 5,6026 | 9,4330 | 3,8304 |
| amber | Ara | `48x32/60/fine/1/exact` | 25 | 23, 24 | 3,3724 | 7,1338 | 3,7614 |
| amber | Açılma | `36x24/60/fine/0/exact` | 18 | 7, 5 | 7,0000 | 20,0000 | 13,0000 |
| amber | Duruş | `48x32/36/fine/0/exact` | 24 | — | 5,3044 | 8,0157 | 2,7113 |
| iris | Piksel | `36x24/36/fine/0/exact` | 22 | 24, 17 | 18,0000 | 38,0000 | 20,0000 |
| iris | Renk | `36x24/60/fine/0/exact` | 10 | 15, 5 | 9,0000 | 33,0000 | 24,0000 |
| iris | Kare | `48x32/36/fine/0/exact` | 24 | — | 5,3044 | 10,2242 | 4,9198 |
| iris | Zaman | `36x24/36/fine/1/exact` | 16 | — | 10,5447 | 12,0996 | 1,5549 |
| iris | Bölge | `36x24/60/fine/0/exact` | 22 | 14, 7 | 5,8030 | 16,1665 | 10,3635 |
| iris | Eksik | `36x24/60/fine/0/exact` | 21 | 13, 7 | 7,1498 | 16,5525 | 9,4027 |
| iris | Ara | `36x24/36/fine/0/exact` | 6 | 16, 8 | 6,6321 | 16,5408 | 9,9087 |
| iris | Açılma | `36x24/60/fine/0/exact` | 18 | 6, 7 | 11,0000 | 24,0000 | 13,0000 |
| iris | Duruş | `48x32/36/fine/0/exact` | 24 | — | 5,3044 | 10,2242 | 4,9198 |
| topaz | Piksel | `36x24/60/fine/1/exact` | 21 | 11, 5 | 13,0000 | 28,0000 | 15,0000 |
| topaz | Renk | `48x32/60/fine/0/exact` | 7 | 34, 8 | 0,0000 | 18,0000 | 18,0000 |
| topaz | Kare | `48x32/36/fine/0/exact` | 24 | — | 5,3044 | 8,0157 | 2,7113 |
| topaz | Zaman | `48x32/60/wide/1/exact` | 34 | — | 5,0673 | 6,0628 | 0,9955 |
| topaz | Bölge | `36x24/60/wide/0/exact` | 8 | 16, 9 | 4,6592 | 9,8610 | 5,2019 |
| topaz | Eksik | `48x32/60/wide/1/exact` | 33 | 19, 23 | 1,1262 | 4,7899 | 3,6638 |
| topaz | Ara | `48x32/60/fine/1/exact` | 25 | 23, 24 | 3,3724 | 7,1338 | 3,7614 |
| topaz | Açılma | `36x24/60/fine/0/exact` | 18 | 7, 5 | 7,0000 | 20,0000 | 13,0000 |
| topaz | Duruş | `48x32/36/fine/0/exact` | 24 | — | 5,3044 | 8,0157 | 2,7113 |

V3 ve aday **aynı kare ve aynı konumda** karşılaştırıldı. Piksel en büyük mutlak kanal hatası, renk en büyük mutlak R−G veya B−G hatasıdır. Kare ve zaman karşılıkları RGB hatası ve taşınmış değişimin RMS değeridir. Bölge, eksik ve ara satırlarında 5 × 5 pencere içindeki işaretli kanal ortalamalarının RMS değeri kullanılır. Güven koşulu yalnız pencerenin merkezine uygulanır. Açılma satırında ilk açık karede iki görüntü arasındaki en büyük mutlak kanal farkı, duruşta son sabit bölümün en kötü kare RMS artışı var. Konum sırası x, y. Kare ve konumlar sıfırdan başlar.

## Yeniden üretim

[Denetimler](test_chase.py) iki güven ucunu, ara güveni, kayıt özetlerini, bölgeleri, tepe konumlarını ve rapor tablolarını sınar. JSON kökündeki `cases` ve `peaks` olaya, `wall` altındaki aynı alanlar sürgüsüz eşe aittir. `trust` matrislerinde satırlar gözlem fazı, sütunlar artan güven sırasındadır. Uç örnek dizisi ölçü, aynı konumdaki V3 hatası, yöntemin hatası, koşul sırası, kare, x ve y içerir. `_growth` son eki en büyük artışı gösterir. Mutlak tepeler ayrıca kaydedilir. Koşul sırası boyut, hız, ağ, faz ve rehberdir.

`odak` dizininde ilk iki komut sınamaları, üçüncüsü seçili koşulları, sonuncusu kaydı değiştirmeden tüm koşulları doğrular. Son komuttan `--check` kaldırılırsa tam kayıt yazılır.

```sh
python3 -B test_chase_scene.py
python3 -B test_chase.py
python3 -B test_chase.py --case 48x32/60/fine/0/exact 48x32/36/fine/1/late 36x24/60/wide/0/exact 36x24/60/fine/0/late
python3 -B chase.py --check
```

İlk koşu yaklaşık 176 saniye sürdü. `evidence/chase.json` SHA-256 özeti `f881c1d80800935af2f1fd2dd62282661a8de9cad559acbf291f87b499d108f5`.
