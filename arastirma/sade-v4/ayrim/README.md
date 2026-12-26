# Sade V4 · Işık ve renk araştırması

**V3’te kalıyoruz.** Bağımsız V4 hesabı için 15 yeni yaklaşım ve kontrol olarak önceki Pulse4 sınandı. Hiçbiri görüntü, iz ve zamansal kararlılık koşullarını birlikte sağlamadı. Testlerde V3 yalnız karşılaştırma amacıyla çalıştı.

En net bulgu 36 hareketli renk ve ışık geçişinden geldi. Split her koşulda üç geçişli vekil hedefe V3’ten daha yakın çıktı. Ancak olay bittiğinde aynı yüzeyde kalan fark 36 koşulun 24’ünde daha büyüktü.

## Nesnenin arkasındaki iz

Cisim bulunan ve bulunmayan iki koşunun farkını aynı yüzeyde izledim. Düz koyu duvarda ilk üç kareyi, dokulu koyu duvarda altı kareyi ölçtüm. Değerler 0–255 ölçeğinde, küçük değer daha iyi. Düz duvardaki değişim mutlak fark ortalaması, dokudaki değişim kareli ortalamanın karekökü (RMS). Hızlı sönme de kareler arasındaki değişimi artırabildiğinden büyüme ve toplam iz ayrıca izlendi.

| Yöntem | Düz iz | Dalgalanma | İç katkı | Kenar katkısı | Dalgalanma arttı | Dokuda iz | Dokuda değişim |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,0965 | 0,0746 | 0,0485 | 0,0261 | 0/8 | 0,8202 | 0,6493 |
| Pulse4 | 0,0892 | 0,1435 | 0,0716 | 0,0719 | 8/8 | 0,6478 | 0,6756 |
| Dim | 0,1035 | 0,0813 | 0,0483 | 0,0330 | 3/8 | 0,6310 | 0,6616 |
| Split | 0,1329 | 0,2344 | 0,1165 | 0,1180 | 8/8 | 0,6693 | 0,6769 |
| Gentle | 0,1329 | 0,2344 | 0,1165 | 0,1179 | 8/8 | 0,6693 | 0,6773 |
| Bothclean | 0,1055 | 0,1111 | 0,0685 | 0,0426 | 8/8 | 0,6709 | 0,6935 |
| Even | 0,0892 | 0,1073 | 0,0716 | 0,0357 | 8/8 | 0,6478 | 0,6756 |
| Round | 0,0951 | 0,0742 | 0,0463 | 0,0279 | 5/8 | 0,6370 | 0,6730 |
| Calm9 | 0,1204 | 0,1583 | 0,1000 | 0,0583 | 8/8 | 0,6860 | 0,6889 |

Kenar katkısı, önceki karede cismin iki piksellik sınırına yakın olan yüzey noktalarından gelir. İçeride kalan diğer örnekleri ayrı saydım. Her iki toplam aynı örnek sayısına bölündüğünde eski dalgalanma ölçüsünü tam olarak veriyor. Yuvarlama yüzünden tablodaki son basamak değişebilir. Kenara yakın örneklerin payı 30 Hz’de %6,75, 90 Hz’de %20,64.

**Dim**, yalnız düşük parlaklıkta Pulse4’ün düzeltme kuvvetini yumuşattı. Pulse4’e göre toplam dalgalanma %43,4 azaldı. V3’e göre fark %92,4’ten %9,0’a indi. İç bölgenin toplam ölçüye katkısı V3’te 0,0485 ve Dim’de 0,0483 oldu. Kenar katkısı 0,0261’den 0,0330’a çıktı.

Düz duvardaki sekiz koşulun beşi iyileşti, üçü geriledi. En büyük artış 90 Hz’de ilk vekil işlemde 0,0547 koddu. İki vekil işlem aynı yönde sonuç vermedi. İlkinde ortalama dalgalanma 0,0379’dan 0,0653’e yükseldi. İkincisinde 0,1112’den 0,0973’e indi. Bu büyüklüklerin gözle fark edilip edilmediği ölçülmedi.

Dokulu yüzeyde Dim’in ortalama izi V3’e göre %23,1 azaldı. İki kod sınırını aştıktan sonra düşüp yeniden aşan kanal dizilerinin oranı %0,316’dan %0,134’e indi. Ancak aynı yüzeyde değişim RMS değeri dört koşulun ikisinde yükseldi. Düz duvardaki ortalama iz de %7,3 arttı.

**Dört komşu etkisi.** Split’te dalgalanma 0,2344 oldu. Yeni açılan yüzeylerde giriş renginin komşu etkisini azaltınca 0,2206’ya, ilk katkının komşu etkisini azaltınca 0,1475’e indi. İkisi birlikte uygulandığında Bothclean 0,1111’e ulaştı. Düşüş %52,6. Buna rağmen sekiz koşulun tamamında V3’ün üzerinde kaldı. Burada aynı merkezin komşu ağırlıkları değişiyor. V3 görüntüsü hiçbir adımda kullanılmıyor.

**Round**, en koyu bölgede düzeltme kuvvetini yarıya indirip nesne kenarı değiştikçe kazancın oynamasını sınırladı. Düz duvarda ortalama iz %1,4, ortalama dalgalanma %0,5 azaldı. Fakat her ölçümde ayrı ayrı sekiz koşuldan beşi geriledi. İkisinin birlikte gerilediği koşul sayısı üç. İkisi birlikte yalnız bir koşulda iyileşti. Tek bir ortalama ile seçilseydi bu aday geçebilirdi.

Dokulu duvarda Round’un izi %22,3, izdeki yeniden büyüme %29,1 ve renk geçişindeki iz %31,1 düştü. Bu üç ölçüde dört koşulun dördü de iyileşti. Aynı dokuda ardışık karelerin hata değişimi ise ortalama %3,7 yükseldi ve dört koşulun ikisinde geriledi. Kamera kaymasında 12 koşulun altısında artış var. Bu farkların görünürlük eşiği ölçülmedi.

## Ani ışık ve üçüncü kare

İki vekil ağ, üç yüzey ve dört ışık geçmişi toplam 24 ölçüm verdi. Kararma ve ikinci parlama dizilerinin aynı sonuçları iki kez sayılmadığında 18 koşul kalıyor. İlk dört sonuç sütunu bu 18 koşula ait. Üçüncü kare, ilk parlama dizisindeki altı koşula ait. Son sütun sekiz koşullu ayrı bir ışık testinden geliyor.

| Yöntem | İlk kare | İkinci kare | Altı kare | Gerileme | Parlama 5 · üçüncü kare | Ayrı test · ikinci kare |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 3,4596 | 0,6454 | 0,7145 | 0/18 | 0,0000 | 1,2473 |
| Pulse4 | 2,1064 | 0,5133 | 0,4550 | 0/18 | 0,0000 | 1,2440 |
| Dim | 2,1588 | 0,5498 | 0,4698 | 2/18 | 0,0000 | 1,2440 |
| Split | 2,1022 | 1,2572 | 0,5884 | 4/18 | 0,1799 | 2,9085 |
| Gentle | 2,1022 | 1,2467 | 0,5907 | 4/18 | 0,2528 | 2,9263 |
| Bothclean | 2,1035 | 1,2564 | 0,5878 | 4/18 | 0,1799 | 2,9085 |
| Even | 2,1064 | 0,5133 | 0,4550 | 0/18 | 0,0000 | 1,2440 |
| Round | 2,1381 | 0,5467 | 0,4653 | 2/18 | 0,0000 | 1,2458 |
| Calm9 | 2,0948 | 0,8926 | 0,5231 | 2/18 | 0,1108 | 2,5925 |

Pulse4’ün altı kare ortalaması 18 koşulun tamamında V3’ü geçti. Dim’in ortalama hatası 0,7145’ten 0,4698’e düştü, ancak iki koşulda arttı. Ayrı parlama testinde ikinci kare ortalaması çok yakın olsa da sekiz koşulun ikisi geriledi.

Split’in renk düzeltmesi ile zamanlama etkisini ayırmak için aynı zamanlama kuralını kullanan Timing’e baktım. İlk parlama dizisinde üçüncü karede kalan fark 0,3485’ten 0,1799’a indi. Yine de altı koşulun altısında V3 sıfırdayken Split’in izi sürdü. Dördüncü karede bu dizinin farkı sıfırlandı. Ayrı ışık testinin ikinci karesinde ise hata Timing’de 1,9401 iken Split’te 2,9085’e çıktı. V3 aynı testte 1,2473 verdi. Eski B katkısına tepkiyi bütün ışık değişimlerinde güçlendirmek uygun görünmüyor.

Round altı kare ortalamasında 18 koşulun 16’sını iyileştirdi. Ortalama düşüş %34,9. En büyük gerileme ikinci vekil ağda koyu yüzeyin kararması sırasında 0,1068 koddu. B’ye kasıtlı hata verdiğim ayrı sınamada komşu şeritte fark sıfır kaldı. Hatalı bölgenin kendi RMS değeri ise V3’te 10,9338 iken Round’da 13,3656 oldu.

## Aynı hareket kuralı, farklı renk tepkisi

A ve B iki ortak görüntü katkısı. Timing, önceki ölçüm ile güncel katkı arasındaki farkı ve iki katkının anlaşmazlığını kullanıyor. Split aynı kurala B yenilendiğinde ek bir düzeltme getiriyor. Önceki B ile yeni B arasındaki RGB farkını kanalların ortalamasına ve geriye kalan renk farkına ayırıyor. Bu iki kısmı ayrı ağırlıklandırıyor. Gentle aynı denklemin farklı ağırlıklı hali. V3’ün 3.00 çıktısı, kazancı ve piksel seçimi bu hesaplara girmiyor.

Aşağıda eski cismin rengi yönünde kalan farkı ölçtüm. Ters yöndeki fark ayrı hesaplandı. Sıcak, soğuk ve parlak sütunları ilk 56 çiftin alt gruplarıdır. Ters yön de ilk 56 çiftin ortalamasıdır. 96 çift önceki araştırmanın ek koşullarını içerir. Bu iki grup geliştirme sırasında kullanıldı.

| Yöntem | Sıcak | Soğuk | Parlak | 56 çift | Ters yön | 96 çift | 160 yeni çift | Son grupta gerileme |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,1201 | 0,0537 | 1,9664 | 0,3213 | 0,2148 | 0,3571 | 0,4371 | 0/160 |
| Pulse4 | 0,1237 | 0,0596 | 2,3065 | 0,3689 | 0,2233 | 0,4282 | 0,5141 | 118/160 |
| Timing | 0,3175 | 0,1384 | 0,3800 | 0,1315 | 0,0930 | 0,1472 | 0,4231 | 88/160 |
| Split | 0,0591 | 0,0129 | 0,3504 | 0,0724 | 0,0983 | 0,0918 | 0,3744 | 80/160 |
| Gentle | 0,0801 | 0,0186 | 0,3562 | 0,0770 | 0,0949 | 0,0969 | 0,3807 | 84/160 |
| Direct | 0,0877 | 0,0544 | 0,3959 | 0,0888 | 0,1004 | 0,1077 | 0,3832 | 92/160 |
| Dim | 0,0994 | 0,0506 | 1,8664 | 0,3012 | 0,2259 | 0,3367 | 0,3904 | 8/160 |
| Calm9 | 0,0803 | 0,0467 | 0,3695 | 0,0851 | 0,1242 | 0,1052 | 0,3738 | 81/160 |

**Split, Timing’e göre sıcak ve soğuk renklerde eski izin büyük bölümünü azalttı.** 56 koşulun ortalaması 0,1315’ten 0,0724’e indi. Ters yöndeki fark 0,0930’dan 0,0983’e çıktı. Kırmızı ve soğuk renk alt grupları bu artışa en çok katkı verdi. V3 ile tek tek karşılaştırıldığında 56 koşulda eski yönde 8, ters yönde 24 gerileme görüldü. Siyah nesnede ters yöndeki fark V3’te 0,2032 iken Split’te 0,2249 oldu.

**Yeni 160 çiftte** altı renk yönü aynı ağırlıklı parlaklıkta tutuldu. Kanal başına 0, 28 veya 84 kodluk ek aydınlanma ve iki gri kontrolü denendi. İki vekil dönüşümün çıkışları yarı hassasiyete yuvarlandı. Bu sınama, aday denklemleri sabitlendikten sonra eklendi. Split’in eski renk yönünde ortalama hatası 0,4371’den 0,3744’e düştü, ancak 80 koşulda gerileme görüldü.

- Yalnız renk değişirken Split, 48 koşulun 19’unda geriledi.
- 28 kodluk aydınlanmada hata 0,1725’ten 0,3186’ya çıktı. 48 koşulun 39’u geriledi.
- 84 kodluk aydınlanmada hata 1,0408’den 0,7042’ye indi. 48 koşulun 12’si geriledi.
- İki gri grupta toplam 16 koşulun 10’unda hata arttı.

## Kamera hareketi ve üst üste gelen ışıklar

Hareketli koyu yüzeyde renk değişimi, üst üste sıcak ve soğuk ışık ve gölgeyi ayrı ayrı sınadım. Kamera sağa, sola veya yön değiştirerek hareket etti. İlk sekiz görüntüsü farklı olan iki akışta sonraki altı girdiyi eşitledim. Ortam ışığı ve kamera hareketi sürüyor. Burada kalan fark geçmişin etkisi. Aynı zamanda 14 kare boyunca üç işlemi de o karede yapan CPU hedefinden uzaklığı ölçtüm.

| Yöntem | Kalan iz RMS | İz değişimi | İz büyümesi | Üç geçişli hedef RMS | Hedef hatasının değişimi |
| --- | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,1772 | 0,2255 | 0,0115 | 1,7935 | 0,4240 |
| Pulse4 | 0,2221 | 0,2701 | 0,0094 | 0,7361 | 0,4751 |
| Dim | 0,1853 | 0,2295 | 0,0095 | 2,0851 | 0,4469 |
| Split | 0,1981 | 0,2467 | 0,0108 | 0,9673 | 0,4619 |
| Gentle | 0,1939 | 0,2419 | 0,0108 | 0,9674 | 0,4604 |
| Direct | 0,2121 | 0,2591 | 0,0096 | 0,7263 | 0,4728 |
| Calm9 | 0,2067 | 0,2565 | 0,0108 | 0,9732 | 0,4564 |

Split’in hedefe uzaklığı ortalama %46,1 azaldı. Ancak geçmiş etkisinin RMS değeri %11,8 arttı. Yalnız güncel girişi göstermek iki geçmişin farkını sıfırlar, istenen görüntü etkisini de kaybettirir. Bu nedenle iki ölçü birlikte değerlendirildi.

## Sabit NVIDIA karşılaştırması ve renk güvenliği

[Mochizuki’nin Witcher 3 kayıtları](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/tree/e9c63bd1e93a9e92fbd46ebcec8c29b88d7a5432/docs/ngx-verification/310.9.16/renodx-style-stack) üzerinden 3.00 hesabının üç ve tek değerlendirmeli NVIDIA kayıtlarına uzaklığı N3 ve N1 olarak ölçüldü. Dokuz JPEG, üç stil, 12 grup ve 384 bölge aynı oyun karesine dayanır. Hareketli deneylerde gerçek NVIDIA hedef dizisi yoktur.

| Yöntem | N3 RMS | N1 RMS | N3 gerileme | Koyu renk gerileme | Yatay ayrıntı gerileme |
| --- | ---: | ---: | ---: | ---: | ---: |
| V3 | 4,0161 | 7,5763 | 0/384 | 0/12 | 0/12 |
| Pulse4 | 3,4737 | 8,9410 | 138/384 | 12/12 | 12/12 |
| Dim | 3,7271 | 8,3974 | 201/384 | 3/12 | 0/12 |
| Split | 3,4388 | 8,8700 | 98/384 | 0/12 | 5/12 |
| Gentle | 3,4388 | 8,8700 | 98/384 | 0/12 | 5/12 |
| Bothclean | 3,4388 | 8,8700 | 98/384 | 0/12 | 5/12 |
| Even | 3,4731 | 8,9430 | 138/384 | 12/12 | 12/12 |
| Round | 3,6561 | 8,3492 | 183/384 | 2/12 | 0/12 |
| Calm9 | 3,4403 | 8,8797 | 100/384 | 1/12 | 8/12 |

Split, N3 hatasını %14,4 azalttı. 384 bölgenin 98’inde ise hata arttı. Koyu alanların renk hatası 12 grubun hiçbirinde artmadı. Yatay ince ayrıntı beş grupta geriledi. N1 uzaklığının artması 3.00 çıktısının tek geçişli hedefe uzaklaşmasıdır. Sade 1.00 uç testi ayrı yapıldı.

Önceki Shield’da yalnız ilk geçiş komşusu renkliyken 18 gri merkez bir kod ayrışmıştı. Bu turda önce yeşil kanal çıkarıldı, sonra kalan farkın ortalaması çıkarıldı. Dört ayrı düzende 41.472’şer gri merkezde, tüm yöntemlerde yuvarlanmış RGB8 kanal ayrışması sıfırdı. Bu kontrol yalnızca merkez ve iki merkez katkısı gri kaldığında geçerlidir. Hareketli bir sahnedeki bütün renk bozulmalarını kapsamaz.

## Hangi deney sürdürülmeli?

Round’un N3 hatası %9,0 azaldı ve 12 grubun hiçbirinde yatay ayrıntı hatası artmadı. Koyu alanların genel hatası dokuz grupta, koyu renk hatası iki grupta yükseldi. Split ise koyu rengi daha iyi korudu, ama ışık değişimlerinde ikinci kare sorunlu kaldı.

Bir sonraki araştırmada Round’un koyu yüzey hesabında dört komşunun nesne kenarından etkilenmesini azaltmak ve aynı anda koyu alan ayrıntısını korumak öncelikli. Orta büyüklükte aydınlanma ile kararmayı ayrı ölçmek gerekiyor. Eski B’ye tepkiyi artıran kuralı olduğu gibi taşımak ışık hatasını yeniden büyütebilir. Bir sonraki ölçümde ortak koşullarda hem izi hem değişimi ayrı sınamak gerekli.

## Kapsam ve performans

- Yazılımsal Vulkan, 384 × 216, iki vekil işlem ve sekiz işte denetimler dahil 62.208 kare çalıştırması. V3’ün 504 ve kontrol adayı Pulse4’ün 126 ölçüm satırı önceki sonuçlarla eşleşti. 19 kasıtlı bozuk kayıt reddedildi. 1.00 ve 2.00 koruma sahnelerinde RGB8 çıktı ve sınanan ağ girdileri aynı kaldı.
- CPU ana deneylerinde 33.328 adım. İçinde 16.384 adımlık uzun akış, [beş kaynak görüntünün](https://github.com/GrimsVerk/nr-runtime-research/tree/4999b78c9c47ab0ee1b6763bf5f4dafdb86fbbc5) on bölgesinde üretilmiş hareket, gürültü ve tek kod duyarlılığı var. NumPy, ortak geçmiş desteğini yaklaşık modeller. Özellikle yeni yüzeydeki onarımın ve ekran kenarı işlemlerinin birebir modeli değildir.
- 2.00 üzerindeki ekran hesabı araştırma shader’ında değişti. Ortak Mochi ağ girdileri, kuyruklar ve çağrı planı korundu. V3 kaynağı değiştirilmedi. Yeni bir ağ eğitilmedi. Hiçbir yöntem V3 görüntüsünü yedek olarak çağırmıyor.
- Optimize edilmiş SPIR-V’de 674 görüntü okuması, 131 yazma ve 15 bariyer sabit kaldı. Matematik işlemi sayısı V3’te 10.754, Pulse4’te 10.780, Split’te 10.880. Ek ağ çağrısı veya bekleme yok. **RX 9070 XT’de FPS, %1 düşük FPS, kare süreleri ve giriş gecikmesi ölçülmedi.** Bu sayımlar donanım süresini vermez.
- Kayıtlar [birinci](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52011526276), [ikinci](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52011634938), [üçüncü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52011729117) ve [dördüncü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52011858349) çalışmalarda bulunuyor. Arşivdeki HOW.md deneyleri ve doğrulama adımlarını anlatır.
