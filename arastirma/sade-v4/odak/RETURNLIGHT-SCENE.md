# Returnlight · Faz değişince ve değişmeyince aynı kadraja dönüş

[Üretici](returnlight_scene.py), [testler](test_returnlight_scene.py) ve [kapsam kaydı](evidence/returnlight_scene.json) 24. seri için bağımsız girdiyi sabitler. Bu aşamada V3, aday, eğitim verisi, üç geçişli hedef veya puan kullanılmadı.

**İki olayın kapanışında aynı fiziksel duvar yeniden görünür.** Birinde parlak bir sürgü geri çekilir, diğerinde duvara yansıtılan ışık söner. Kapanışta ve bir önceki karede 5×5 ham RGB çevreleri birebir aynı olan merkezler seçilir. İki kare önce bu merkezlerin RGB değerleri farklıdır. Bir önceki karede farklı fiziksel yüzeyleri izleyen hareket vektörleri de farklıdır. Geçmiş bilgisi gerektiren bu ayrımın, kısa ve uzun duruşlarda ne kadar sürdüğü daha sonra ölçülebilir.

## Zamanlama

| Kare/sn | İlk referans | Tek aralıkla dönüş | Kısa duruş | İkinci referans | Çift aralıkla dönüş | Uzun duruş |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 22 | 3 | 8 | 9–11 | 11 | 17 | 18–25 |
| 33 | 3 | 10 | 11–13 | 13 | 21 | 22–29 |

Kare indisleri sıfırdan başlar. İlk dört kare ısınmadır. İki referansın fazı aynıdır. İlk görüntü 5 veya 7 kare sonra karşı fazda, ikincisi 6 veya 8 kare sonra kendi fazında döner. Kısa duruşta kapanışı izleyen üç, uzun duruşta sekiz ek hareketsiz kare vardır. Dönüş karesinin kendisi duruş sayılarına dahil edilmez. İkinci referans kısa duruşun son karesidir.

İkinci gidişte orta poz bir kez tekrarlanır. Bu fazladan kare çıkarılınca her akışın iki gidişteki ham görüntüleri aynı sırada ve aynıdır. Son iki etkin kare ile kapanış karesi karşılıklı olarak da birebir eşleşir. Hareketsiz referanslar, kapanışlar ve duruşlar boyunca tüm görüntü, üç akışta da ısınmadaki taş duvar görüntüsüne eşittir.

- `refs` iki yerel referansın, `cuts` iki kapanışın indisleridir. Kapanıştaki geçmiş sıfırlanmaz. `cuts` kamera kesmesi belirtmez.
- `phase_ref[t]` aynı fazdaki en son ısınma karesidir. İlk kapanışta 2, ikinci kapanışta 3 olur. Böylece yerel referansla karşılaştırma ve başlangıçtaki aynı fazla karşılaştırma ayrılabilir.
- `odd` ve `even` kapanışları, `odd_open0…3` ve `even_open0…3` eşleşen aynı merkezlerin kapanıştan üç kare sonrasına kadar takibini verir. `short1…3` ve `long1…8` tüm iç alanın hareketsiz kareleridir. `final` uzun duruşun tamamını, `last` son kareyi seçer.

Bu düzen saf faz etkisini tek başına belirlemez. Tek ek poz, hareket geçmişi ve güven dizisi de farklıdır. İki başlangıç fazının her biri aynı görüntü, güven ve rehber dizisini kullandığından, aynı zamanda fazı değiştirmenin etkisi ayrıca karşılaştırılabilir.

## Görüntüler ve eşler

Sahne 26×24 birimlik bir düzlemde kurulur. Koyu taşın üst bölümünde eşmerkezli ince oyma çizgileri ve eğik bir işaret, alt bölümünde düz (19, 25, 34) RGB yüzeyi vardır. Kamera önce (1,375, −0,875) birim kayar, sonra geri döner. Başlangıç konumu kapanıştan bir kare önce yeniden elde edilir. Ötelemeler her çözünürlükte 1/128 piksele yuvarlanır. 8×8 alt örneğin görünen renkleri ortalanır ve 255’e bölünür.

| Akış | Görüntü | Hareket yüzeyi |
| --- | --- | --- |
| `event` | Açıklığın arkasından geçen parlak sürgü ve taş | En büyük görünür pay. Eşitlikte sürgü |
| `lamp` | Aynı taş üzerinde artan ve kapanışta sönen ışık | Taş |
| `wall` | Sürgü ve parlama olmadan aynı kamera yolu | Taş |

Sürgünün ortası (137, 104, 75), kenarı (57, 81, 94) kodundadır. Işık açıkken taş ile sürgü merkezinin rengi arasında doğrusal geçiş yapılır. Tepe anında aydınlık alanın iç bölgesi aynı renge ulaşır. Kapanışta sürgü açıklığın dışında kalır. Yeni gidişten önce görünmez durumdayken karşı yana geçer. Görünmeyen sürgünün bu ötelemesi hiçbir giriş vektörüne atanmaz. Aktarılan doğru ve bozuk vektörlerin bileşenleri beş piksellik emniyet payından küçüktür.

## Eşleşen alanlar

Her akışta iki çözünürlük (26×24, 32×30), iki kare hızı (22, 33), iki ağ vekili, iki başlangıç fazı ve iki hareket rehberi 32 koşul verir. Dört tekil görüntü dizisi sekizer kez kullanılır. Sayılar bu tekrarları içerir. Akış başına 896 kare, 709.632 piksel ve 254.976 iç merkez vardır. Üç akışta toplam 2.128.896 piksel bulunur.

| Grup | Merkez sayısı | Tanım |
| --- | ---: | --- |
| `release` | 21.248 | İki kapanışın tüm iç alanı |
| `reveal` | 9.984 | Önceki karede bir kısmı sürgüyle örtülü |
| `matched3` | 3.968 | Merkez tamamen örtülüydü, iki karedeki 3×3 çevreler eş |
| `matched5` | 2.048 | Aynı koşulla iki karedeki 5×5 çevreler eş |
| `matched_flat` | 832 | Eşlenen 5×5 merkezinde düz taş |
| `matched_mark` | 928 | Eşlenen 5×5 merkezinde en az bir oyma alt örneği |
| `short` ve `long` | 31.872 ve 84.992 | Kapanışın ardından hareketsiz görüntü |
| `thin` | 20.464 | Sürgü yokken görünür çizgi payı sıfırdan büyük ve en çok ¼ |

İki kapanışta 5×5 eşleşme aynı 1.024 noktadadır. Düz ve işaretli alt gruplar tüm alanı tüketmez. 5×5 yerel eşitlik daha geniş çevrelerin veya gelecekteki üç geçişli hedeflerin eşitliği anlamına gelmez. `clear` açıklığın tamamen dışındaki ortak taş alanıdır. `wall` maskesi ise sürgünün görünmediği yerleri kapsar ve ışık altındaki taşla çakışabilir.

## Girdi ve rehber sınırları

`inputs(w,h,hz)` yalnız üç akışın görüntülerini, rehberlerini ve ortak güveni döndürür. `layers(w,h,hz)` sırasıyla görüntü, rehberler, ortak maskeler, rehbere özgü maskeler ve tanı bilgilerini verir. Tüm diziler salt okunurdur. Faz referansları, yüzey kimlikleri, eş görüntüler ve maskeler yöntem girdisine eklenmez.

`exact` güncel yüzeyin önceki ekran konumundan güncel konumunu çıkarır. `broken` hareketli bloklarda doğru, ters, sıfır, gecikmiş veya yapay vektör kullanır. Kapanışta konuma göre bir önceki alan ya da ortak (−2,25, 0,625) vektörü gelir. Güven 0, ¼, ½, ¾ veya 1 olabilir. Kapanış, ısınma ve hareketsiz karelerde güven tamdır. `matched_guide` iki akışın güncel rehberlerinin de aynı olduğu 5×5 merkezlerini seçer. Doğru rehberde 1.024, bozukta 352 merkez bu koşulu karşılar.

`full_wrong` iki rehberin ayrıldığı 60.768 tam güvenli merkezi seçer. `full_lost` bu grupta doğru rehberin aynı yüzeyden en az yarı pay aldığı, bozuk rehberin hiç pay almadığı 4.408 merkezdir. Yüzey payları önceki rasterden çift doğrusal örneklenir. Önceki geometrik tanı sınırları korunur. Dış pay beş piksel, pencere 5×5, karşılaştırma payı 10⁻¹⁰ koddur. Yeni bir kabul eşiği tanımlanmaz.

## Doğrulama

```sh
source /workspace/scratch/env.sh
taskset -c 2 nice -n 10 python3 -B returnlight_scene.py
taskset -c 2 nice -n 10 python3 -B test_returnlight_scene.py -v
```

Sekiz test geçti. Zamanlama, ısınma ve duruş görüntüleri, aynı ve farklı fazlar, iki karede doğrudan 5×5 eşleşme, gerçek yüzey hareketi, bağımsız geçmiş örneklemesi ve her grupta 5×5 iç pencere bulunması denetlendi.

- Dizilerin SHA-256 özeti `c5b2494c8aaedb06e54f40ded4c3794c26f7ce9cca90da4be1be14ea5661a8ea`
- Üretici `d77d3b87cce8896afc8c224d9012029e4c905a252ae10c14e859c2a029fb724e`
- Testler `684e0a755d1097d6394a263b0355847b02072f14033f43ee0a335ad1ba45ee7c`
- Kapsam dosyası `b7b7b7c2808a65311a7b438a55e8bd47fb4cbf9e96d13e45637c84b5b4b52342`
