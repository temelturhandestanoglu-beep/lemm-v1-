# İki nesnenin ardından aynı duvar

**Settle ilk üç karede en düşük ortalama izi verdi.** V3’te 2,5067 olan hata Settle’da 0,7670 koda düştü. Buna rağmen ikinci karede 192 açılmanın 84’ünde, üçüncü karede 130’unda V3’e göre hata arttı. Dört yeni adayın hepsinde dördüncü, beşinci ve altıncı karelerin hem ham hem yuvarlanmış farkları sıfıra döndü.

## 192 açılmada sonuçlar

Her yöntem için nesnenin geçtiği duvar ile aynı yerin çizgisiz kaydı karşılaştırıldı. Birim 8 bit RGB kodu. Tablolar önce FP16 depolama, sonra RGB8 yuvarlama içeriyor. İz ilk üç karenin, 3–6 sütunu son dört karenin kanal başına ortalama mutlak hatası. Parantezler V3’ten kötü açılma sayısı. Tepe, bütün açılmalarda ilk üç karede görülen en büyük tek kanal farkı.

| Yöntem | İz | 1. kare | 2. kare | 3. kare | 3–6 ortalaması | Tepe |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,5067 (0) | 7,1304 (0) | 0,3897 (0) | 0,0000 (0) | 0,0000 (0) | 35 |
| shield | 1,0385 (0) | 2,8026 (0) | 0,3130 (44) | 0,0000 (0) | 0,0000 (0) | 34 |
| flux | 1,0947 (24) | 2,0689 (6) | 1,0469 (182) | 0,1683 (192) | 0,0421 (192) | 18 |
| reclaim | 0,7986 (0) | 1,9383 (0) | 0,4105 (86) | 0,0470 (162) | 0,0117 (162) | 18 |
| settle | 0,7670 (0) | 1,9454 (0) | 0,3406 (84) | 0,0149 (130) | 0,0037 (130) | 18 |
| hinge | 0,8034 (0) | 2,0299 (0) | 0,3547 (86) | 0,0257 (140) | 0,0064 (140) | 18 |
| balance | 0,8432 (0) | 2,0829 (0) | 0,4066 (78) | 0,0400 (158) | 0,0100 (158) | 18 |

Settle’ın ikinci karede V3’e göre en büyük gerilemesi 45 kare/sn, dalgalı zeminde, `wide` ağı ve 0 başlangıç fazıyla doğuya doğru ilk geçişte oldu. Kısa örtülmeden sonra V3 0,2123, Settle 0,6131 kod verdi. Üçüncü karedeki en büyük ortalama fark, güney geçişinde 90 kare/sn, dalgalı zemin, `wide` ve 1 başlangıç fazında 0,1364 koddu. Bu karede tek kanalda en büyük Settle hatası bir koddu.

## Örtülme süresi ve tekil hatalar

| Yöntem | Kısa iz | Uzun iz | Dönüşte iz | Değişim | Yeni alan | Yeni adım |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,50669 | 2,50669 | 1,67101 | 3,8641 | 0 | 0 |
| shield | 1,03850 | 1,03851 | 0,73434 | 1,4699 | 584 | 70 |
| flux | 1,09400 | 1,09541 | 0,82538 | 1,8218 | 4414 | 8820 |
| reclaim | 0,79867 | 0,79852 | 0,54756 | 1,2433 | 66 | 674 |
| settle | 0,76701 | 0,76696 | 0,51677 | 1,1730 | 4 | 210 |
| hinge | 0,80356 | 0,80332 | 0,54987 | 1,2304 | 18 | 298 |
| balance | 0,84521 | 0,84116 | 0,62593 | 1,2917 | 68 | 514 |

Kısa ve uzun sütunlarda 96’şar açılma, batıya dönüşte 64 açılma var. Her açılma aynı ağırlıkta. Kısa ve uzun iz ortalamaları bu iki vekilde birbirine çok yakın. En kısa örtülmede bile iki geçişin de yenilenmesine zaman vardı. Bu deney tek karelik örtülmeleri kapsamıyor.

Değişim ilk üç karede ardışık işaretli hatalar arasındaki ortalama mutlak fark. Yeni alan, V3 en çok iki kod fark verirken adayın bu sınırı aştığı piksel ve kare çiftlerini sayıyor. Toplam 81.216 gözlem var. Yeni adım, V3’ün üç kanalda sabit kaldığı 15.466 geçişte adayın en az bir kanalda bir kodu aştığı olay sayısı. Dört yeni adayın iz, tepe ve değişim değerleri hiçbir açılmada V3’ü aşmadı. Yine de her adayda yeni alan ve yeni adım olayları görüldü.

## Deney düzeni

İlk dikdörtgen doğuya, ikinci güneye, ilk nesne yeniden batıya hareket eder. Örtülü süreler 1/15 ve 6/15 saniye. Kısa–uzun–kısa ve uzun–kısa–uzun sıraları aynı noktaları üç kere örter. Hız 450 piksel/sn. Dört kaynak kare hızında (30, 45, 60, 90 kare/sn), iki zemin, iki vekil ağ ve iki başlangıç fazı sınanır. Her açılmanın altı karesi izlenir. İz, değişim, en yüksek hata ve yaş başına farklar birlikte değerlendirilir.

Kamera sabit. Her iki akışta sıfır hareket vektörü, tam güven ve sıfır geçmiş yaşı kullanıldı. Görünürlük maskeleri yalnız ölçüm için kullanılıyor. Kaydedilen geçmiş iki ham ağ katkısından oluşuyor. Adayların girdilerinde V3 çıktısı yok. Bu seçim yeniden izdüşüm başarısını ve oyun içi görünürlüğü ölçmüyor.

İki opak dikdörtgen aynı bölgeyi örter. İlk geçiş ve dönüşte aynı renk kullanılır. İkinci nesnenin rengi ve yönü farklıdır. Bu yüzden ikinci nesnenin etkisi yalnız yöne bağlanamaz. Her üç açılmada da altı kare boyunca 5 × 5 çevresi nesnesiz kalan ortak merkezler seçilir. Sırasıyla 256, 168, 96 ve 44 merkez ölçüldü. Toplam 64 kesintisiz dizi ve 27.072 piksel açılması var. Aynı merkezlerin tekrarları bağımsız oyun örnekleri sayılamaz.

[Ham ve yuvarlanmış sonuçlar](evidence/returning.json) içinde `cases` her açılmayı, `by_duration` süreyi, `by_pass` geçiş sırasını ayırır. `worst` bir ölçüde V3’e göre en büyük işaretli farkı verir. Ham veride Settle’ın ilk üç kare izi 0,7689, V3’ün 2,5039 koddu. Üçüncü karedeki ham ortalama hata Settle’da 0,0144 kodla 192 açılmanın tamamında V3’ü aştı.

## Kaynak doğrulaması ve tekrar

Ölçüm öncesi sabitlenen SHA-256 özetleri

- `returning.py` • `b30ca492e9565e598cbc8478c5127f87fcdf44c87adb8336dee8a162f116ae0c`
- `recoverymodel.py` • `3be394e2b62c4dfd6fd669f5bc960a79fb05464dba063e831b4c1025460454da`
- Denetimler, adaylar ve katsayıların ortak özeti • `ca67b03fec91c29d2960b58be8457ada96250b52b3c77ddae4f51e6def5d4f37`

İlk sürüm henüz görüntüler işlenmeden, hiç örtülmeyen piksellerde dizi sınırında durdu. Yalnız bu indeks düzeltildi. Denetim hesabı ve aday koşusunun sabit özetleri aşağıdadır.

- Betik • `8333cd48cfd0b3086c779d0373d4bfc81a5124c87884beebbc79c9bd578f6057`
- Önceki üç yöntemin ayrı koşusu • `bb3414143b902c9514edd5795326f82fcc6db52cf2e5107046bff6b46ecb4492`

[Betik](returning.py) kontrol sonuçlarını ve dört adayın kaynaklarını ayrı denetler. İlk koşu yalnız V3, Shield ve Flux çıktılarını üretir. Aday koşusundaki aynı üç yöntemin yuvarlama öncesi tüm örnekleri bu özetle birebir eşleşti. Katsayılar değiştirilmedi. Görülen koşullar daha sonraki geliştirmelerde bağımsız sınav olarak kullanılamaz.

```sh
python3 -B returning.py
python3 -B returning.py --controls bb3414143b902c9514edd5795326f82fcc6db52cf2e5107046bff6b46ecb4492 --out /tmp/returning.json
cmp evidence/returning.json /tmp/returning.json
```

## Gözlenen hatalar

64 dizide 192 açılma ve toplam 27.072 piksel açılması ölçüldü. Sütunlar FP16 → RGB8 sonrasıdır. İlk üç sütun koşul ortalaması, yaş kayıpları V3'ten kötü koşul sayısı, son sütun yeni olay sayısıdır.

| Yöntem | İlk üç karede iz | Değişim | Tepe | 2. kare kaybı | 3–6. kare kaybı | Yeni adım |
|---|---:|---:|---:|---:|---:|---:|
| V3 | 2,5067 | 3,8641 | 17,6979 | 0 | 0 | 0 |
| Shield | 1,0385 | 1,4699 | 9,9896 | 44 | 0 | 70 |
| Flux | 1,0947 | 1,8218 | 6,1042 | 182 | 192 | 8820 |
| Reclaim | 0,7986 | 1,2433 | 6,1458 | 86 | 162 | 674 |
| Settle | 0,7670 | 1,1730 | 6,1667 | 84 | 130 | 210 |
| Hinge | 0,8034 | 1,2304 | 6,2500 | 86 | 140 | 298 |
| Balance | 0,8432 | 1,2917 | 7,0573 | 78 | 158 | 514 |

Dört yeni adayda ilk üç karelik ortalama, tepe ve değişim 192 açılmada da V3'ü aşmadı. Settle azalan 2. kare ortalamasına rağmen 84 açılmada o kareyi kötüleştirdi. V3 ve Shield üçüncü karede temizlendi. Settle 130 açılmada üçüncü kareye kalıntı taşıdı ve dördüncü karede temizlendi. V3 hatası aynı kalırken 210 yeni adım, V3 iki kodu aşmazken dört yeni alan ihlali var. En düşük ortalama iz de bu kayıpları gidermedi.

Bu sınama tam güven, sıfır hareket vektörü ve yapay ağ ile yapıldı. [Koşul sonuçları](evidence/returning.json) bozuk vektörlü, hareketli kamera veya fiziksel kart ölçümü için kullanılamaz.
