# Loopshade · Aynı kadraja iki dönüş

[Üretici](loopshade_scene.py) ve [sekiz test](test_loopshade_scene.py) 23. seri için yalnız bağımsız girdileri ve tanı maskelerini sabitler. [Kapsam kaydı](evidence/loopshade_scene.json) içerik özetini ve örnek sayılarını verir. Bu işlemde hiçbir aday, üç geçişli hedef, eğitim kaydı veya puan kullanılmadı.

**İki dönüşte de her akışın bütün RGB karesi kendi başlangıç görüntüsüyle birebir aynıdır.** Kamera ve karakter bu karelerde hâlâ hareket eder. Aynı fiziksel duvar noktalarını, arada karakterin örttüğü ve açık kalan yerler olarak ikiye ayırabiliriz. Girişin aynı olması, önceki görüntü katkılarının aynı olduğu anlamına gelmez.

## Üç akış

- `event` karanlık oyma taşın önünde başlıklı bir figür, ince kıvrımlı saçlar, dört dar yarıklı pelerin ve gölgeden yeşil parlamaya geçen bir ışık şeridi içerir.
- `wall` karakteri kaldırır. Kamera ve ışık korunur. Karakter payının sıfır olduğu yerlerde bu giriş ana görüntüye eşittir. Karakterin arkasında kalan iz için `event − wall` kullanılabilir.
- `steady` ışık değişimini kaldırır. Karakter ve hareket alanları ana akışla aynıdır. Görünen duvara değişken ışık düşmediğinde iki giriş eşittir. Önceki ışığın etkisi için `event − steady` kullanılabilir. İki eş, karakter ile ışığın ortak etkisini bağımsız olarak hesaplamaya yetmez.

Görüntü 28×20 birimlik bir düzlemde tanımlanır. Her pikselin 8×8 alt örneğinde öndeki görünür yüzeyin rengi seçilir. Renkler ortalanıp 255’e bölünür. En dar saç telinin yatay genişliği 0,265625, yarığınki 0,40625 birimdir. Düz taş bölgesi sabit ışıkta (24, 30, 39) kodundadır. Gölgede kanallar en çok (14, 18, 21) kod azalır, parlamada en çok (47, 91, 62) kod artar. Sadece duvarın ışığı değişir. Ötelemeler 1/128 piksele yuvarlanır. Alt örnekler ortak düzleme çevrilirken önce 28 ile çarpılır, sonra görünüm genişliğine bölünür. Böylece 35 piksel genişlikte önceden yuvarlanmış 0,8 katsayısının ince sınırdaki örnekleri farklı tarafa geçirmesi önlenir.

## Zaman ve hareket

28×20 ve 35×25 çözünürlükler, 26 ve 39 kare/sn hızlar, iki ağ vekili, iki başlangıç fazı ve iki hareket rehberi akış başına 32 koşul verir. Bunlar dört bağımsız görüntü dizisinin tekrarlarıdır. Her akışta 816 kare, 585.480 piksel ve 190.920 puanlanabilir iç merkez vardır. Üç akışta toplam 1.756.440 piksel bulunur. İlk dört kare ısınma, dıştaki beş piksel emniyet payıdır. Tüm maskeler her boyut ve hızda 5×5 pencere için yedi piksel içeride en az bir merkez içerir.

| Kare/sn | Yavaşlama sonu | İlk duruş | İlk ters adım | İlk dönüş | İkinci ters adım | İkinci dönüş | Son sabit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 26 | 7 | 8–9 | 10 | 13 | 16 | 17 | 18–21 |
| 39 | 9 | 10–12 | 13 | 18 | 22 | 24 | 25–28 |

Kare indisleri sıfırdan başlar. `n = hız / 13`, `tick = kare − 3` olarak tanımlanır. Kamera, a değeri 0’dan 1’e çıkarken (3,125a, −1,875a + 0,875a²) eğrisi üzerinde yavaşlar. Duruşta gölge parlamaya döner, şekil sabit kalır. Sonra a azalır, 0’dan geçip −0,5’e iner. İkinci yön değişimi beklemeden başlar. Kamera aynı eğriyi geri izlerken a tekrar 0 olur. İkinci ters adımda gölge bir kez daha parlamaya geçer. İki dönüşte de ışık değişimi sıfırlanır. `halt`, `reverse1` ve `reverse2` tek karelerdir. `pause` ilk duruşun tümünü, `final` ikinci dönüşten sonraki dört kareyi içerir.

## Dönüş ve açılma grupları

`home1` ve `home2` ayrı ayrı 8.880 iç merkezi seçer. `data["anchor"][kare]`, dönüşle aynı gösterim fazında olan son ısınma karesidir. İlk ve ikinci dönüşler 26 kare/sn için 3., 39 kare/sn için 2. kareye bağlanır. Tam kare eşitliği ayrıca iki dönüş arasında da sınanır. Bu değerler ilerideki ölçüme yöneliktir. Yöntemler geçmişe bakarken bu eşleme verilmeyecektir.

| Dönüşte görünen duvar | İlk dönüş | İkinci dönüş |
| --- | ---: | ---: |
| Açık duvar, `_wall` | 5.328 | 5.328 |
| Arada örtülen, `_covered` | 2.280 | 1.216 |
| Arada hep açık kalan, `_exposed` | 3.048 | 4.112 |
| Düz duvarda örtülen, `_flat_covered` | 1.200 | 384 |
| Düz duvarda hep açık kalan, `_flat_exposed` | 544 | 1.360 |

Örtülme, dönüşteki duvar alt örneklerini aradaki her pozda aynı fiziksel yüzey üzerinde izleyerek belirlenir. İlk grupta başlangıç ile ilk dönüş, ikincide iki dönüş arasındaki kareler incelenir. Bir alt örneğin bir karede bile karakter altında kalması örtülme sayılır. Geçmiş rasterin rengi veya yöntemin geçmiş tahmini bu tanımda yer almaz.

`reveal` bir önceki pozda aynı fiziksel duvar noktasını karakter örterken şimdi tamamen görünen 6.552 merkezi seçer. Bunların 2.528’inde saç payı vardı. `open0/1/2` kamera kıpırdamadan üç kare açık kalan aynı 672 merkezin ardışık görüntüleridir. `thin` görünür saç payı 0 ile ¼ arasında, üst sınır dahil 21.960 merkezi içerir. `slit` en az bir pelerin yarığından duvar görülen 17.512 merkezi içerir. `switch` iki gölge-parlama geçişindeki 5.760 açık ve parlayan merkezi seçer.

## Hareket rehberleri

`inputs(w,h,hz)` yalnız görüntüleri, her akışın iki hareket alanını ve ortak güven dizisini döndürür. `layers(w,h,hz)` sırasıyla görüntü, rehberler, ortak maskeler, rehbere özgü maskeler ve tanı verilerini verir. Bütün diziler salt okunurdur.

- `exact` o anda alt örneklerin çoğunu kaplayan yüzeyin önceki konumundan güncel konumunu çıkarır. Eşit payda karakter seçilir. Tek vektör karma pikselin iki yüzeyini tam temsil edemez.
- `broken` duruş ve iki ters adımda bir önceki alanı kullanır. Diğer hareketli karelerde bloklara göre doğru, ters işaretli, sıfır, gecikmiş komşu veya yapay çapraz vektör gelir. Güven 0, ⅛, ⅝, ⅞ veya 1 olabilir. Isınma, dönüşler ve son sabit bölüm tam güvenlidir.
- `full_wrong` iki rehberde aynı adresteki 73.864 tam güvenli merkezi seçer. `full_lost` bunların 2.400’ünde doğru rehberle önceki baskın yüzey kapsamının en az yarı, bozuk rehberle sıfır olduğu durumu ayırır. Kapsam, güncel baskın yüzeyin **önceki** rasterdeki payından çift doğrusal örneklenir. `other`, `weak` ve `full_weak` her rehberde ayrı ölçülür. Önceki kapsam sınırları sırasıyla 1’den az, ¼’ten az ve tam güven altında ¼’ten azdır.

Mevcut sınavın karşılaştırma payı 10⁻¹⁰ kod, pencere genişliği 5 ve iç sınırı 5 piksel olarak korunur. Bu girdi kaydı yeni bir kabul eşiği koymaz.

## Doğrulama

```sh
source /workspace/scratch/env.sh
taskset -c 2 python3 -B loopshade_scene.py
taskset -c 2 python3 -B test_loopshade_scene.py -v
```

Sekiz test içerik özetini, giriş ve eş akış sözleşmesini, duruşları, ters hareketleri, dönüşlerdeki ham RGB eşitliğini, alt örnek geometrisini, vektörleri ve tüm maskelerin kapsamını denetler.

- Dizi içeriği `f6b454aa60452f46c359daafaa8195e9cbf5f122d5bd6d99622cc2fa58b5d12f`
- Üretici `6632e0119eb29a281cf351e861819e69ee9558e9500442598ccd0b199f9c1b0c`
- Test `87922019085b9d7778149b73a516bb836856dfd8afd575718c5962cb2cee790c`
- Girdi kaydı `1261b0a9e1f5645935c7f009e33f737711dd439de92380de453b07d9d1404635`
