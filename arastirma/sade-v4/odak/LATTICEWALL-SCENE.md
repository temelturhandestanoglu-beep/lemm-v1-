# Latticewall · 22. seri için bağımsız girdi

[Üretici](latticewall_scene.py), karanlık bir duvar önündeki iki yüzeyi zıt yönlerde kaydırır. Öndeki ince aydınlık kafes sağa, gerisindeki koyu karakter sola gider. Kamera iki defa sertçe durur. Her iki duruş sırasında da karakterle çit birbirinin önünden geçmeye devam eder. Bu kayıt yalnız girdiyi ve geometrik tanı alanlarını sabitler. Üretici ve [testler](test_latticewall_scene.py) herhangi bir görüntü yöntemi, eğitim kaydı, hedef veya puan kullanmaz.

## Üç eş akış

| Akış | Görünen katmanlar, önden arkaya | Aynı merkezdeki eşitlik |
| --- | --- | --- |
| `event` | Çit, karakter, duvar | Ana olay |
| `fence` | Çit, duvar | Görünür karakter payı sıfırken `event` ile aynı RGB |
| `actor` | Karakter, duvar | Çit payı sıfırken `event` ile aynı RGB |

`event−fence` karakteri, `event−actor` çiti eklemenin etkisini izlemek içindir. Tam açık duvarda üç giriş de eşittir. Komşu görüntüler farklı kalabilir. Aynı merkezde üç geçişli hedeflerin de eşit olduğu varsayılmaz.

Kamera, renkler ve katmanların yolları üç akışta da ortaktır. Her akış kendi görünen yüzeylerine göre hareket vektörü alır. Duvarın orta şeridi sabit (21, 28, 37) RGB kodundadır. Şeridin dışındaki tuğla derzleri duvara bağlıdır. Karakterin ceketi (6, 10, 15), yakası (53, 24, 47) kodlarını taşır. Soğuk ve sıcak teller baklava biçimli gözler oluşturur. 30 piksel genişliğindeki görünümde yatay kesitte tel kalınlıkları 0,3125 ve 0,28125 pikseldir. Kavşaklarda parlak yuvarlak bağlantılar yer alır. Her pikselde 8×8 alt örneğin öndeki katmana ait rengi seçilir, 64 renk ortalanıp 255’e bölünür. Görüntülerde sonradan yumuşatma yoktur.

## Zaman ve kapsam

İki boyut (30×20 ve 36×24), iki hız (20 ve 30 kare/sn), iki ağ vekili (`wide`, `fine`), iki başlangıç fazı ve iki hareket rehberi (`exact`, `broken`) akış başına 32 koşul oluşturur. Tekil sahne sayısı dörttür. Faz, vekil ve rehber tekrarları bağımsız çekimler sayılmaz. Akış başına 848 kare ve 620.736 piksel, üç akışta toplam 1.862.208 piksel vardır. Her akışın ilk dört karesi ısınmadır. Beş piksellik dış pay çıkarıldığında akış başına 203.040 iç merkez kalır. Her maskenin her boyut ve hızda en az bir merkezi 5×5 pencere için gereken yedi piksel iç sınırda yer alır.

| Kare/sn | İlk kayma | İlk duruş | İkinci kayma | İkinci duruş | Son hareketli kare | Son sabit bölüm |
| --- | --- | --- | --- | --- | --- | --- |
| 20 | 4–7 | 8 | 12–15 | 16 | 17 | 19–21 |
| 30 | 4–9 | 10 | 16–21 | 22 | 24 | 26–30 |

Kareler sıfırdan başlar. `halt1` ve `halt2` kameranın ilk hareketsiz kareleridir. `pause` ilk duruşun tamamı, `restart` ikinci kaymanın ilk karesidir. `final` başladıktan sonra hem o an hem bir önceki karede tüm yüzeyler sabittir. Son hareketli kareyi izleyen ilk hareketsiz kare genel kapsama girer, `final` dışında kalır.

30 piksel genişliğindeki koordinatlarda kamera önce (3,5, −0,5), sonra (2,5, 0,875) piksel kayar. Çit kameradan 1,25 kat etkilenir. Tüm yüzey ötelemeleri çözünürlüğe uyarlandıktan sonra 1/64 piksele yuvarlanır. Geçmişe giden vektör o yüzeyin önceki ekran ötelemesinden güncel ötelemesi çıkarılarak hesaplanır.

## Girdi ile tanının ayrılması

`inputs(w,h,hz)` salt okunur görüntü, hareket alanları ve ortak güven dizisini döndürür. `layers(w,h,hz)` bunlara tanı için ortak ve rehbere bağlı maskeleri, yüzey konumlarını ve kaplama paylarını ekler. İkinci işlevin verdiği beşli `images, guides, masks, by_guide, data` sırasındadır. Güven `data["trust"]` içindedir. Maskeler üç akışın aynı olay konumlarını belirtir. Yüzey kimliği, kaplama ve eş görüntüler ilerideki yöntem girdilerine dahil edilmez.

- **Doğru rehber** `exact` en fazla görünen alt örneğe sahip yüzeyin ötelemesini seçer. Eşitlikte öndeki yüzey kazanır. Tek vektör, karma bir pikseldeki tüm yüzeyleri tam izleyemez.
- **Bozuk rehber** `broken` hareketli bölümde 3×2 bloklarda doğru, ters işaretli, gecikmiş, iki piksel sağdan gecikmiş, sıfır veya yapay (−2, 0,5) vektör taşır. Her iki kamera freninde tüm ekran bir önceki tam alanı kullanır. Güven 2×3 bloklarda 0, ¼, ½, ¾ veya 1 değerini alır. Isınmada ve tüm hareket durduktan sonra güven 1’dir.
- **Aynı konumda farklı vektör** `full_wrong` tam güvende iki rehberin ayrıldığı 52.960 merkezi seçer. Bunun 25.848’i açık duvardadır. `full_lost` içinde doğru vektörle geçmişte baskın güncel yüzeyden en az yarı pay, bozuk vektörle tam sıfır pay gelir. Bu 1.520 merkez iki rehberde de aynı adrestedir. Paylar önceki rasterin üç yüzey kapsamını çift doğrusal örnekleyerek hesaplanır. Geçmiş görüntü katkısının değerini bilmeye gerek yoktur.
- **Rehbere özgü destek** `other` baskın yüzeyin önceki payı birden küçük, `weak` dörtte birden küçük, `full_weak` ayrıca tam güvenli merkezlerdir. Son kümede doğru rehber için 468, bozuk için 2.700 merkez vardır. 30×20 ve 30 kare/sn’de doğru rehberin bu payı tam sıfıra düşürdüğü yer bulunmadığından her koşulda boş olmayan bu tanı grupları tercih edildi. Sıfır pay özel durumu iki rehberi birlikte kullanan `full_lost` ile ayrıca korunur. Bunlar giriş kapsamı tanımlarıdır. Çıktı kabul eşikleri belirlenmedi.
- **Çitin açtığı karakter** için karakterin güncel alt örnekleri önceki kareye karakterin kendi hareketiyle taşınır. `uncover_actor` önceki konumda telin örttüğü bir parça varken şu anda telin hiç görünmediği 5.000 merkezdir. `cover_actor` önceki konumda örtüşme yokken örtüşmenin başladığı 5.248 merkezdir. Güncel tel ve karakter örtüşmesi `crossing` içinde 9.248 merkezde bulunur.
- **Duvar açılması** için aynı işlem duvar ötelemesiyle yapılır. `reveal` önceki konumda örtülü olan 26.216 açık merkezdir. `actor_reveal` daha önce karakterin, `fence_reveal` çitin göründüğü yerleri seçer. İkisinin kesişimi `joint_reveal` içinde 744 merkezdir. `open0/1/2` duvar açıldıktan sonra kamera kıpırdamadan üç kare açık kalan aynı 7.448 merkezi izler. Böylece aynı ekran koordinatında aynı fiziksel duvar noktası ölçülebilir.

## Doğrulama

```sh
source /workspace/scratch/env.sh
taskset -c 1 python3 -B test_latticewall_scene.py -v
taskset -c 1 python3 -B latticewall_scene.py
```

Sekiz test zamanlamayı, eş görüntüleri, her yüzeyin alan payını, önceki alt örnek geometrisini, duvar açılmalarını, bağımsız geri örneklemeyi, kapsamı ve kilitli dizileri denetler. Her boyut ve hız için dizi yolları, şekilleri ve küçük uçlu sayısal içerikleri SHA-256 özetine dahildir.

- İçerik `a72e17b8c6f1b518b03209399385048e9f768c501037e70d70e27ae8ced4e925`
- Üretici `af68a22151d49afd257f7ea5fce99179c39333af3c6f88721ace3b40ae6f488a`
