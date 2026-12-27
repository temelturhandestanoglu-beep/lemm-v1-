# Latticewall · Kayan çit ile karakterin ayrı izleri

[Bağımsız sahne](LATTICEWALL-SCENE.md) ve [üretici](latticewall_scene.py) değişmeden kullanılır. [Ölçüm](latticewall.py) ile [testler](test_latticewall.py) yalnız 3,00 düzeyini kapsar. Bough için CPU vekilinde sadece gösterim hesabı vardır. Hazel ile Holly, Aspen ile Rowan ikilileri sıfır ve tam güvende aynı sonucu vermelidir. Test bunu her karede denetler. Kısmi güvende Holly ve Rowan ek düzeltme yapabilir. Zaman ve kenar ölçülerine önceki karenin ve komşuların farkları da girer.

## Bulgular

**Holly ve Hazel tüm koşullarda ortalama RGB hatasını düşürdü. Dört aday da son sabit bölümün 32 koşulunda V3’ün gerisinde kaldı.** FP16 → RGB8 ile toplam RGB hatası V3’te 4,7167, Holly’de 4,3835 ve Hazel’da 4,3898. Ash ve Beech 4,4681 ile 4,4982 arasında, Shield 3,8820. Aspen ve Rowan’ın toplam RGB hatası V3’ten düşük olsa da ayrı koşulların 16’sında daha yüksek. Kısmi güvenli 59.200 merkezde Holly, Hazel’a göre 3.467 noktayı iyileştirip 87 noktayı kötüleştirdi. Rowan ile Aspen arasındaki sayılar 3.441 ve 98.

**İki kamera freninde de zamansal hata dört adayın her koşulunda azaldı.** Tüm akışta kenar ve R−G hataları da 32 koşulun tamamında düştü. B−G hatası Hazel’da altı, Holly’de yedi koşulda yükseldi. Hedefe göre kanal açıklığı kaybı V3’te 2,4713 iken Hazel ve Holly’de 2,5327 ve 2,5262 oldu. Aspen ve Rowan’ın ortalama kaybı daha düşük olsa da sırasıyla 11 ve 10 koşulda V3’ü aştı.

**Çitin doğrudan izi arttı.** Çitin açtığı 24.960 duvar merkezinde V3’ün 2,4863 kodluk ortalama izi yeni adaylarda 2,4944–2,5542 oldu. İki hedefin farkı çıkarılınca hata 3,3468’den 2,8140–2,8746’ya indi. Karakterin açtığı 2.000 merkezde doğrudan iz 0,7622’den 0,7225–0,7260’a düştü. Aynı ekran adresinde iki kare açık kalan 77.288 merkezde V3’ün çit izinin RGB adımı 27.769, renk adımı 29.102 kez sıfırdı. Bu noktalarda Bough adayları 358–383 yeni RGB ve 804–844 yeni renk olayı üretti. Ash ile Beech’te aynı renk olayı sayıları 585 ve 637.

**Duruşta** 36.096 merkezden V3’ün değişmediği 32.751 RGB ve 33.005 renk karşılaştırmasında yeni adaylar 342–426 yeni RGB ve 3–4 yeni renk olayı üretti. Sabit bölümün ortalama RGB hatası V3’te 3,2329, Hazel ve Holly’de 3,8394, Aspen ve Rowan’da 4,0109 oldu.

### Koşul başına değişim aralıkları

Aşağıdaki aralıklar 32 koşuldaki en küçük ve en büyük aday eksi V3 farklarını verir. Eksi değer hatanın düştüğünü gösterir. İz sütunları yalnız ilgili nesnenin açtığı duvar merkezlerini kullanır.

| Yöntem | RGB | Zaman | Sabit RGB | Karakter izi | Çit izi |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hazel | −0,5745 … −0,1017 | −2,7169 … −0,7773 | +0,5134 … +0,7783 | −0,2300 … +0,0894 | −0,4520 … +0,4802 |
| Holly | −0,5875 … −0,1023 | −2,7486 … −0,7782 | +0,5134 … +0,7783 | −0,2347 … +0,1057 | −0,4448 … +0,4922 |
| Aspen | −0,5734 … +0,1877 | −2,8101 … −0,7562 | +0,6038 … +1,0250 | −0,2488 … +0,1193 | −0,6302 … +0,2586 |
| Rowan | −0,5840 … +0,1864 | −2,8404 … −0,7583 | +0,6038 … +1,0250 | −0,2582 … +0,1193 | −0,6200 … +0,2574 |

En büyük RGB kazancı Holly’de `30x20/20/fine/1/exact` koşulunda 5,4742’den 4,8867’ye, en büyük kayıp Aspen’de `30x20/30/wide/1/exact` koşulunda 4,1776’dan 4,3652’ye gerçekleşti. En büyük 5×5 artışı Aspen’de `36x24/20/fine/0/broken` koşulunun 5. karesinde (16, 12) merkezinde 0,6244’ten 2,6674’e çıktı. Tek pikselde `36x24/30/fine/0/broken` koşulunun 15. karesinde (10, 17) noktasında Aspen ve Rowan 19 kodu 29’a yükseltti.

## Düzen

Ana görüntüde karanlık duvar önündeki parlak ince çit sağa, gerisindeki karakter sola kayar. `event` iki nesneyi de içerir. Karakter çıkarılınca `fence`, çit çıkarılınca `actor` kalır. Her biri kendi yüzeylerinin hareket vektörlerini ve kendi geçmişini kullanır. Her akışta 32 koşul, 848 kare, 620.736 piksel ve 203.040 puanlanan merkez vardır. İlk dört kare ile kenardaki beş piksel ölçüme girmez. Dört farklı görüntü dizisi iki ağ vekili, iki başlangıç fazı ve iki hareket rehberiyle tekrarlanır.

[Prism](prism.py) ile aynı CPU hesabında hedef, güncel görüntüye [aynı vekilin](../koruma/quiet/quiet.py) art arda üç kez uygulanmasıdır. İki katkı geçmişten ayrı örneklenip güvenle çarpılır. İlk faz güncel merkezi, ikincisi güncel merkez ile eldeki ilk katkının sınırlandırılmış toplamını işler. Eksik katkı okunurken güncel artışın 0,6 × (1 − güven) katı eklenir. Geçici ek ve gösterilen çıktı geçmişte saklanmaz.

Gösterim girdisi sırayla X, P, Q, boş alan, faz, karşı geçmiş, kendi geçmişi, güven, 1 − güven ve rehber vektöründen oluşur. Adaylar geometrik maskeleri, eş görüntüleri, üç geçişli hedefi veya V3 çıktısını almaz. İlk iki puanlı karede boş alana yapay değer konması sonucu değiştirmemelidir. V3 en son hesaplanır. Aynı koşulda on girdinin SHA-256 toplamı tekrarlandığında gösterim hesabı yeniden kullanılabilir. Yapay değer denetiminde her seferinde yeniden hesaplanır.

## Ölçüler

- Ham değerler 255 ile çarpılır. FP16 → RGB8 hattında çıktı ve hedef ayrı ayrı önce FP16’ya, sonra en yakın tam koda yuvarlanır. Tam ortada çift kod seçilir. RGB mutlak kanal hatasının ortalaması, RMS kare ortalamasının kareköküdür. Zaman, işaretli hatanın doğru vektörle taşınan önceki hatadan farkının RMS değeridir. Renk R−G ve B−G farklarını, Y ise 0,2126 / 0,7152 / 0,0722 ağırlıklı parlaklığı izler.
- Kenar hatası sağ ve alt komşu farklarından hedef farkı çıkarılarak hesaplanır. Kayıp ile ek mutlak kenar genliğindeki azalma ve artışı, solma ile artış merkezdeki en yüksek ve en düşük kanal arasındaki farkın hedefe göre değişimini ayırır. Kenarlarda içerdeki komşu çifti sayısı, diğer ortalamalarda merkez sayısı ağırlık olur. RMS için kareler ağırlıklandırılır.
- Karakter etkisi `event − fence`, çit etkisi `event − actor` ile bulunur. Doğrudan iz (`actor_trail`, `fence_trail`) eş çıktılar arasındaki ortalama mutlak RGB farkıdır. Kullanılan her noktada iki ham merkez birebir aynı olmalıdır. Komşu farkları üç geçişli hedefi değiştirebildiğinden, `pair_error` ve `pair_colour` hesabında iki hedefin farkı da işaretli değerden çıkarılır.
- `clear` açık duvarı, `reveal` duvar hareketi izlenince yeni açılan noktaları gösterir. Kendi sütunu karakterde `actor_reveal`, çitte `fence_reveal` kümesidir. Ortak sütunu iki kümenin 744 noktalık kesişimini verir. Diğer sütunu karakter eklenirken yalnız telin göründüğü, çit eklenirken telin yeni açtığı karakter noktalarını seçer. `open0/1/2` sabit kamerada üç kare boyunca açık kalan aynı 7.448 merkezi izler.
- `halt1` ve `halt2` kameranın iki ani duruşu, `restart` yeniden kaymaya başladığı karedir. Karakter ve çit her iki frende de hareket eder. Son sabit bölümde (`final`) önceki kare ile güncel görüntü aynı olmalıdır. D doğru, B bozuk rehberi belirtir. Her ikisinde de `full_wrong` aynı tam güvenli 52.960 noktayı kullanır. `full_lost` doğru rehberin baskın yüzeyden en az yarı pay getirdiği ve bozuk rehberin hiç pay getirmediği 1.520 noktadır.
- Yeni RGB veya renk adımı için V3’ün adımı sıfırken adayın en büyük mutlak farkı bir kodu aşmalıdır. Karşılaştırma payı 10⁻¹⁰ koddur. İz adımları iki ardışık karede aynı ekran adresinde açık olan duvarda eş çıktı farkının değişimini ölçer. Son sabit bölümde akışın doğrudan çıktı adımı ayrıca ölçülür. Yeni alan için V3’ün en yüksek mutlak eş farkı en fazla iki kodken adayınki ikiyi aşmalıdır. Önceki deneylerin eşikleri korunur.
- [Kayıtta](evidence/latticewall.json) ana olay kökte, eşler `actor` ve `fence` altında tutulur. Her `peaks` dizisi sırasıyla ölçüyü, aynı yerdeki V3 ve yöntem değerlerini, koşul indisini, kareyi, x ve y’yi verir. `_growth` en büyük yerel artışı arar. İndisler sıfırdan başlar. Karelerde seçilen merkezlerin RMS hatası kullanılır ve adres (−1, −1) olur. 5×5 pencerede önce işaretli hataların kanal ortalamaları, ardından bunların RMS değeri hesaplanır. Pencerenin merkezi maskeyi belirler.

Bu küçük sentetik sahnede tek vektör karma pikselin bütün yüzeylerini izleyemez. Gerçek ağ, oyunun güven kestirimi, hareketli NVIDIA karşılaştırması, donanım hızı ve duvar katmanının etkisi ayrı inceleme gerektirir.

## Tekrar

```sh
source /workspace/scratch/env.sh
taskset -c 2 python3 -B test_latticewall.py Arithmetic -v
taskset -c 2 python3 -B latticewall.py --check
taskset -c 2 python3 -B test_latticewall.py --case 36x24/30/fine/1/broken 36x24/20/fine/0/broken 36x24/30/fine/0/broken 30x20/20/wide/0/broken 30x20/20/fine/0/broken 30x20/20/fine/1/exact
taskset -c 2 python3 -B test_latticewall.py --report
taskset -c 2 python3 -B test_latticewall.py -v
```

`--check` tüm ölçümü tekrarlayıp kayıtla birebir karşılaştırır. `--case` seçilen koşulun üç akışını, özetlerini ve bu koşuldan gelen tepe adreslerini tekrar hesaplar. Kayıt ilk kez `latticewall.py` ile oluşturulur.

634448d3a288c0a9c5d1eaf28a2e0c775087aaaa ile sabitlenen adaylarda 13 test, yukarıdaki altı koşul ve tam tekrar geçti. Tek çekirdekte ilk ölçüm 90,7 saniye, tam tekrar 118,5 saniye sürdü. Süreler sınavın duvar saati maliyetidir. Kayıt SHA-256 özeti `7e4853ee01db20762083bfb3b0ee2fb3da5e75dc6bd08ac9206ffc1febdf7947`.

## Tablolar

Ham tablo dışındaki değerler FP16 → RGB8 hattındadır. Koşul adında boyut, kare/sn, ağ vekili, başlangıç fazı ve rehber sıralanır. Aynı nokta karşılaştırmasında kısmi güven satırları çift içindeki değişimi verir. Tam güven alt gruplarında çiftin ilk üyesinin farkı yeterlidir.

### Olay · FP16 → RGB8

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 4,7167 | 7,1887 | 8,4837 | 4,6240 | 2,3502 | 5,0858 |
| shield | 3,8820 | 6,0270 | 6,9743 | 4,2517 | 2,3154 | 3,9330 |
| ash | 4,4681 | 6,1289 | 6,7235 | 4,7774 | 2,4099 | 4,4896 |
| beech | 4,4982 | 6,1623 | 6,7417 | 4,7580 | 2,4022 | 4,5280 |
| hazel | 4,3898 | 6,0539 | 6,7434 | 4,5062 | 2,3125 | 4,5267 |
| holly | 4,3835 | 6,0410 | 6,7228 | 4,4973 | 2,3101 | 4,5201 |
| aspen | 4,5465 | 6,1307 | 6,7065 | 4,4519 | 2,2896 | 4,6755 |
| rowan | 4,5403 | 6,1185 | 6,6865 | 4,4433 | 2,2867 | 4,6689 |

### Olay · ham

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 4,7199 | 7,1764 | 8,4717 | 4,5917 | 2,3343 | 5,0729 |
| shield | 3,8847 | 6,0170 | 6,9615 | 4,2349 | 2,3086 | 3,9205 |
| ash | 4,4701 | 6,1177 | 6,7102 | 4,7738 | 2,3838 | 4,4845 |
| beech | 4,4993 | 6,1502 | 6,7285 | 4,7505 | 2,3753 | 4,5223 |
| hazel | 4,3933 | 6,0421 | 6,7300 | 4,4975 | 2,2899 | 4,5237 |
| holly | 4,3870 | 6,0293 | 6,7097 | 4,4886 | 2,2870 | 4,5171 |
| aspen | 4,5487 | 6,1200 | 6,6937 | 4,4363 | 2,2695 | 4,6688 |
| rowan | 4,5425 | 6,1078 | 6,6736 | 4,4278 | 2,2666 | 4,6622 |

### Karakter yok

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 4,7067 | 7,1908 | 8,5565 | 4,5900 | 2,3349 | 5,1081 |
| shield | 3,9047 | 6,0429 | 7,0524 | 4,2513 | 2,3056 | 3,9861 |
| ash | 4,4898 | 6,1445 | 6,7701 | 4,7470 | 2,4129 | 4,5371 |
| beech | 4,5208 | 6,1783 | 6,7886 | 4,7272 | 2,4057 | 4,5762 |
| hazel | 4,4273 | 6,0780 | 6,7960 | 4,4716 | 2,3169 | 4,5886 |
| holly | 4,4214 | 6,0658 | 6,7760 | 4,4634 | 2,3143 | 4,5825 |
| aspen | 4,5718 | 6,1485 | 6,7551 | 4,4184 | 2,2916 | 4,7250 |
| rowan | 4,5659 | 6,1366 | 6,7352 | 4,4103 | 2,2887 | 4,7187 |

### Çit yok

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,8518 | 2,4700 | 1,0371 | 1,3918 | 0,8033 | 1,6877 |
| shield | 1,6703 | 2,1160 | 0,9439 | 2,6351 | 1,3441 | 0,9583 |
| ash | 2,2642 | 2,7907 | 0,8160 | 2,1483 | 1,1246 | 1,8889 |
| beech | 2,2754 | 2,7974 | 0,8122 | 2,1214 | 1,1122 | 1,9056 |
| hazel | 2,3573 | 2,7654 | 0,8127 | 1,6381 | 0,9401 | 2,0841 |
| holly | 2,3568 | 2,7646 | 0,8124 | 1,6369 | 0,9391 | 2,0839 |
| aspen | 2,4591 | 2,9131 | 0,8105 | 1,5526 | 0,8696 | 2,2192 |
| rowan | 2,4587 | 2,9124 | 0,8102 | 1,5515 | 0,8692 | 2,2190 |

### İnce ayrıntı ve renk

| Yöntem | Kenar | Renk | Y | Kayıp | Ek | Solma | Artış | Tel | Düğüm |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 5,2336 | 5,0430 | 6,1454 | 3,8261 | 1,1295 | 2,4713 | 1,8256 | 6,3002 | 10,4509 |
| shield | 4,4385 | 4,1940 | 5,1247 | 3,3216 | 0,9781 | 2,6689 | 1,6750 | 5,4182 | 9,3102 |
| ash | 4,2666 | 4,8348 | 4,8805 | 3,1317 | 0,9618 | 2,7669 | 1,7973 | 5,0982 | 8,1401 |
| beech | 4,2896 | 4,8456 | 4,9074 | 3,1491 | 0,9656 | 2,7473 | 1,7930 | 5,1282 | 8,1887 |
| hazel | 4,1688 | 4,7799 | 4,8169 | 3,1710 | 0,8272 | 2,5327 | 1,7445 | 4,9489 | 7,9809 |
| holly | 4,1589 | 4,7711 | 4,8055 | 3,1629 | 0,8260 | 2,5262 | 1,7425 | 4,9366 | 7,9627 |
| aspen | 4,1986 | 4,7931 | 4,8348 | 3,1390 | 0,8883 | 2,4613 | 1,7329 | 5,0104 | 7,9654 |
| rowan | 4,1889 | 4,7845 | 4,8235 | 3,1311 | 0,8872 | 2,4547 | 1,7315 | 4,9981 | 7,9474 |

### Yüzeyler ve güven

| Yöntem | Gövde | Tel | Kavşak | Açılan | Örtülen | Eksik | Kısmi | Tam |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 4,6394 | 4,8803 | 7,3563 | 3,4829 | 8,1646 | 5,3583 | 5,1005 | 4,4316 |
| shield | 3,5993 | 4,2253 | 6,0041 | 2,2387 | 6,7202 | 3,6399 | 3,9899 | 3,8691 |
| ash | 4,1746 | 5,1149 | 6,2773 | 3,0366 | 6,7069 | 3,7644 | 4,5339 | 4,5486 |
| beech | 4,1950 | 5,1550 | 6,3162 | 3,0477 | 6,7334 | 3,8060 | 4,5633 | 4,5772 |
| hazel | 4,0335 | 4,9568 | 6,0216 | 3,0148 | 6,4355 | 3,6865 | 4,4471 | 4,4744 |
| holly | 4,0249 | 4,9502 | 6,0081 | 3,0050 | 6,4171 | 3,6865 | 4,4255 | 4,4744 |
| aspen | 4,2561 | 5,1345 | 6,1967 | 3,2381 | 6,6224 | 3,8771 | 4,6120 | 4,6217 |
| rowan | 4,2479 | 5,1279 | 6,1833 | 3,2305 | 6,6038 | 3,8771 | 4,5907 | 4,6217 |

### Olay · hareket ve duruş

| Yöntem | Hareket | Fren-1 | Kalkış | Fren-2 | Sabit | RGB | Adım | Renk |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 9,5664 | 11,1107 | 7,7756 | 10,7741 | 0,4598 | 3,2329 | 0 | 0 |
| shield | 7,8591 | 9,0939 | 6,5336 | 8,9023 | 0,5888 | 2,8154 | 440 | 374 |
| ash | 7,5812 | 8,7097 | 6,3040 | 8,5557 | 0,4575 | 3,9387 | 417 | 2 |
| beech | 7,6022 | 8,7415 | 6,3232 | 8,5779 | 0,4428 | 3,9780 | 378 | 4 |
| hazel | 7,6027 | 8,7638 | 6,2859 | 8,5388 | 0,4580 | 3,8394 | 426 | 3 |
| holly | 7,5795 | 8,7366 | 6,2681 | 8,5105 | 0,4580 | 3,8394 | 426 | 3 |
| aspen | 7,5616 | 8,7001 | 6,2736 | 8,5410 | 0,4641 | 4,0109 | 342 | 4 |
| rowan | 7,5391 | 8,6716 | 6,2557 | 8,5145 | 0,4641 | 4,0109 | 342 | 4 |

### Çit · hareket ve duruş

| Yöntem | Hareket | Fren-1 | Kalkış | Fren-2 | Sabit | RGB | Adım | Renk |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 9,6478 | 11,1409 | 7,5979 | 10,9786 | 0,4697 | 3,2222 | 0 | 0 |
| shield | 7,9465 | 9,1420 | 6,4334 | 9,0952 | 0,5901 | 2,8181 | 470 | 418 |
| ash | 7,6330 | 8,7311 | 6,1424 | 8,7179 | 0,4639 | 3,9730 | 435 | 1 |
| beech | 7,6543 | 8,7575 | 6,1629 | 8,7461 | 0,4484 | 4,0126 | 419 | 3 |
| hazel | 7,6611 | 8,7774 | 6,1315 | 8,7159 | 0,4684 | 3,8953 | 455 | 4 |
| holly | 7,6385 | 8,7518 | 6,1146 | 8,6882 | 0,4684 | 3,8953 | 455 | 4 |
| aspen | 7,6158 | 8,7179 | 6,1198 | 8,7072 | 0,4742 | 4,0564 | 379 | 3 |
| rowan | 7,5934 | 8,6903 | 6,1012 | 8,6807 | 0,4742 | 4,0564 | 379 | 3 |

### Karakter · hareket ve duruş

| Yöntem | Hareket | Fren-1 | Kalkış | Fren-2 | Sabit | RGB | Adım | Renk |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,1431 | 1,2272 | 1,0663 | 1,2165 | 0,2194 | 1,6206 | 0 | 0 |
| shield | 1,0379 | 1,0946 | 0,9830 | 1,0847 | 0,2929 | 1,6427 | 32 | 128 |
| ash | 0,9072 | 0,9688 | 0,8393 | 0,9803 | 0,2061 | 2,4332 | 0 | 26 |
| beech | 0,9031 | 0,9636 | 0,8337 | 0,9763 | 0,2053 | 2,4347 | 0 | 10 |
| hazel | 0,9033 | 0,9653 | 0,8358 | 0,9679 | 0,1961 | 2,5487 | 0 | 2 |
| holly | 0,9030 | 0,9652 | 0,8355 | 0,9677 | 0,1961 | 2,5487 | 0 | 2 |
| aspen | 0,9009 | 0,9694 | 0,8251 | 0,9710 | 0,1964 | 2,6306 | 0 | 12 |
| rowan | 0,9006 | 0,9686 | 0,8247 | 0,9704 | 0,1964 | 2,6306 | 0 | 12 |

### Karakter · doğrudan iz

| Yöntem | Açık | Açılan | Kendi | Ortak | İlk | İkinci | Üçüncü | Sabit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,0537 | 0,0888 | 0,7622 | 0,6151 | 0,0546 | 0,0416 | 0,0414 | 0,0539 |
| shield | 0,0561 | 0,0934 | 0,8018 | 0,6591 | 0,0609 | 0,0420 | 0,0419 | 0,0533 |
| ash | 0,0492 | 0,0861 | 0,7413 | 0,6138 | 0,0524 | 0,0352 | 0,0337 | 0,0422 |
| beech | 0,0494 | 0,0868 | 0,7380 | 0,6089 | 0,0540 | 0,0358 | 0,0338 | 0,0423 |
| hazel | 0,0488 | 0,0839 | 0,7253 | 0,6138 | 0,0521 | 0,0357 | 0,0369 | 0,0446 |
| holly | 0,0488 | 0,0839 | 0,7258 | 0,6151 | 0,0520 | 0,0357 | 0,0369 | 0,0446 |
| aspen | 0,0476 | 0,0847 | 0,7260 | 0,5959 | 0,0512 | 0,0340 | 0,0325 | 0,0390 |
| rowan | 0,0475 | 0,0845 | 0,7225 | 0,5941 | 0,0514 | 0,0339 | 0,0326 | 0,0390 |

### Karakter · hedef farkı çıkarıldıktan sonra

| Yöntem | Açılan | Kendi | Diğer | İlk | İkinci | Üçüncü | Renk-1 | Renk-2 | Renk-3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,1044 | 0,8582 | 0,0654 | 0,0644 | 0,0433 | 0,0388 | 0,0747 | 0,0563 | 0,0575 |
| shield | 0,0908 | 0,7138 | 0,0592 | 0,0630 | 0,0407 | 0,0372 | 0,0737 | 0,0536 | 0,0554 |
| ash | 0,1009 | 0,8357 | 0,0573 | 0,0645 | 0,0411 | 0,0386 | 0,0756 | 0,0518 | 0,0547 |
| beech | 0,1013 | 0,8330 | 0,0571 | 0,0649 | 0,0416 | 0,0380 | 0,0775 | 0,0539 | 0,0545 |
| hazel | 0,0986 | 0,8087 | 0,0568 | 0,0633 | 0,0416 | 0,0408 | 0,0742 | 0,0507 | 0,0575 |
| holly | 0,0984 | 0,8075 | 0,0565 | 0,0631 | 0,0415 | 0,0406 | 0,0743 | 0,0506 | 0,0573 |
| aspen | 0,1001 | 0,8153 | 0,0566 | 0,0623 | 0,0430 | 0,0401 | 0,0707 | 0,0538 | 0,0522 |
| rowan | 0,1000 | 0,8128 | 0,0561 | 0,0623 | 0,0429 | 0,0401 | 0,0706 | 0,0537 | 0,0522 |

### Karakter · fren ve yeniden başlama

| Yöntem | İz-1 | Kalkış | İz-2 | Adım-1 | Kalkış-RGB | Adım-2 | Renk-1 | Kalkış-renk | Renk-2 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,0347 | 0,0708 | 0,0599 | 0 | 0 | 0 | 0 | 0 | 0 |
| shield | 0,0387 | 0,0702 | 0,0696 | 2 | 6 | 3 | 4 | 7 | 7 |
| ash | 0,0360 | 0,0674 | 0,0573 | 0 | 3 | 2 | 1 | 2 | 2 |
| beech | 0,0364 | 0,0661 | 0,0585 | 0 | 2 | 3 | 2 | 2 | 7 |
| hazel | 0,0329 | 0,0663 | 0,0564 | 1 | 3 | 2 | 2 | 3 | 2 |
| holly | 0,0329 | 0,0664 | 0,0564 | 1 | 3 | 2 | 2 | 2 | 2 |
| aspen | 0,0340 | 0,0652 | 0,0553 | 1 | 3 | 2 | 5 | 3 | 6 |
| rowan | 0,0342 | 0,0651 | 0,0555 | 0 | 3 | 2 | 3 | 3 | 6 |

### Karakter · yeni olaylar

| Yöntem | Alan | Adım | Renk | İlk | İkinci | Üçüncü | Sabit-adım | Sabit-renk |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| shield | 156 | 60 | 151 | 25 | 4 | 5 | 0 | 4 |
| ash | 68 | 24 | 95 | 7 | 0 | 2 | 0 | 12 |
| beech | 73 | 23 | 108 | 8 | 0 | 2 | 0 | 9 |
| hazel | 74 | 29 | 111 | 7 | 0 | 3 | 0 | 16 |
| holly | 71 | 29 | 110 | 7 | 0 | 3 | 0 | 16 |
| aspen | 71 | 31 | 107 | 7 | 0 | 4 | 0 | 8 |
| rowan | 70 | 30 | 107 | 6 | 0 | 4 | 0 | 8 |

### Çit · doğrudan iz

| Yöntem | Açık | Açılan | Kendi | Ortak | İlk | İkinci | Üçüncü | Sabit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,5333 | 2,4271 | 2,4863 | 2,5627 | 2,6378 | 1,3604 | 1,0176 | 1,6394 |
| shield | 1,4836 | 2,2184 | 2,2699 | 2,3898 | 2,1677 | 1,1960 | 1,0603 | 1,7926 |
| ash | 1,5215 | 2,4372 | 2,4953 | 2,5945 | 2,5165 | 1,2105 | 0,9901 | 1,5579 |
| beech | 1,5123 | 2,4313 | 2,4892 | 2,5806 | 2,5144 | 1,2017 | 0,9780 | 1,5306 |
| hazel | 1,5777 | 2,4920 | 2,5500 | 2,6371 | 2,5705 | 1,2762 | 1,0435 | 1,6334 |
| holly | 1,5793 | 2,4961 | 2,5542 | 2,6380 | 2,5741 | 1,2755 | 1,0431 | 1,6334 |
| aspen | 1,5105 | 2,4358 | 2,4944 | 2,5820 | 2,5274 | 1,2038 | 0,9847 | 1,5412 |
| rowan | 1,5121 | 2,4397 | 2,4985 | 2,5829 | 2,5303 | 1,2036 | 0,9851 | 1,5412 |

### Çit · hedef farkı çıkarıldıktan sonra

| Yöntem | Açılan | Kendi | Diğer | İlk | İkinci | Üçüncü | Renk-1 | Renk-2 | Renk-3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 3,2606 | 3,3468 | 2,2909 | 3,6790 | 1,2639 | 0,7834 | 3,9537 | 1,2836 | 0,9041 |
| shield | 2,3333 | 2,3930 | 1,5518 | 2,5599 | 1,0547 | 0,6965 | 2,7672 | 1,0514 | 0,8972 |
| ash | 2,7899 | 2,8604 | 2,0616 | 3,0778 | 1,1022 | 0,7803 | 3,7515 | 1,2038 | 0,9842 |
| beech | 2,7976 | 2,8684 | 2,0670 | 3,0891 | 1,1058 | 0,7858 | 3,7536 | 1,2154 | 0,9932 |
| hazel | 2,7517 | 2,8207 | 2,0365 | 3,0241 | 1,1247 | 0,7512 | 3,7154 | 1,2262 | 0,9850 |
| holly | 2,7454 | 2,8140 | 2,0284 | 3,0179 | 1,1241 | 0,7504 | 3,7108 | 1,2266 | 0,9835 |
| aspen | 2,8039 | 2,8746 | 2,1242 | 3,0832 | 1,1009 | 0,7703 | 3,7521 | 1,2350 | 0,9709 |
| rowan | 2,7978 | 2,8685 | 2,1171 | 3,0768 | 1,1005 | 0,7695 | 3,7473 | 1,2342 | 0,9711 |

### Çit · fren ve yeniden başlama

| Yöntem | İz-1 | Kalkış | İz-2 | Adım-1 | Kalkış-RGB | Adım-2 | Renk-1 | Kalkış-renk | Renk-2 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,8133 | 1,3870 | 1,6317 | 0 | 0 | 0 | 0 | 0 | 0 |
| shield | 1,5031 | 1,3993 | 1,5214 | 19 | 29 | 21 | 33 | 49 | 38 |
| ash | 1,6987 | 1,4582 | 1,6593 | 13 | 9 | 5 | 20 | 21 | 23 |
| beech | 1,6925 | 1,4530 | 1,6552 | 11 | 13 | 6 | 26 | 28 | 22 |
| hazel | 1,7523 | 1,4948 | 1,7074 | 7 | 12 | 7 | 21 | 36 | 27 |
| holly | 1,7545 | 1,4969 | 1,7096 | 7 | 12 | 7 | 21 | 36 | 27 |
| aspen | 1,6966 | 1,4353 | 1,6585 | 14 | 11 | 6 | 39 | 40 | 34 |
| rowan | 1,6992 | 1,4365 | 1,6608 | 14 | 11 | 6 | 39 | 40 | 34 |

### Çit · yeni olaylar

| Yöntem | Alan | Adım | Renk | İlk | İkinci | Üçüncü | Sabit-adım | Sabit-renk |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| shield | 2564 | 638 | 1030 | 372 | 174 | 119 | 168 | 143 |
| ash | 3369 | 346 | 585 | 496 | 141 | 138 | 130 | 57 |
| beech | 3333 | 338 | 637 | 499 | 141 | 138 | 115 | 49 |
| hazel | 3295 | 383 | 806 | 423 | 168 | 136 | 152 | 48 |
| holly | 3298 | 381 | 804 | 423 | 168 | 135 | 152 | 48 |
| aspen | 3967 | 358 | 841 | 581 | 168 | 179 | 108 | 58 |
| rowan | 3967 | 358 | 844 | 581 | 168 | 179 | 108 | 58 |

### Tam güven ve iki hareket rehberi

| Yöntem | RGB D | RGB B | Kayıp D | Kayıp B | Karakter D | Karakter B | Çit D | Çit B | Zaman D | Zaman B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 5,1699 | 5,0506 | 6,0917 | 7,4982 | 0,0528 | 0,0923 | 1,6701 | 1,7728 | 8,9059 | 9,4855 |
| shield | 4,4354 | 4,4292 | 5,1132 | 6,5623 | 0,0611 | 0,0835 | 1,4603 | 1,5417 | 7,4313 | 8,6872 |
| ash | 4,9127 | 4,8382 | 5,3118 | 6,3535 | 0,0520 | 0,0831 | 1,6521 | 1,7507 | 7,2501 | 8,1431 |
| beech | 4,9362 | 4,8621 | 5,3307 | 6,3820 | 0,0516 | 0,0828 | 1,6530 | 1,7460 | 7,2691 | 8,1802 |
| hazel | 4,8497 | 4,7733 | 5,1509 | 6,2180 | 0,0494 | 0,0819 | 1,7032 | 1,8085 | 7,0762 | 8,0031 |
| holly | 4,8497 | 4,7733 | 5,1509 | 6,2180 | 0,0494 | 0,0819 | 1,7032 | 1,8085 | 7,0721 | 8,0068 |
| aspen | 4,9880 | 4,9081 | 5,3377 | 6,3254 | 0,0508 | 0,0814 | 1,6477 | 1,7490 | 7,1931 | 8,1002 |
| rowan | 4,9880 | 4,9081 | 5,3377 | 6,3254 | 0,0508 | 0,0814 | 1,6477 | 1,7490 | 7,1895 | 8,1016 |

### V3’e göre gerileyen koşul sayısı

| Yöntem | RGB | Zaman | R−G | B−G | Kenar | Kayıp | Sabit | Karakter | Çit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| shield | 0 | 0 | 16 | 16 | 0 | 0 | 16 | 24 | 6 |
| ash | 0 | 0 | 31 | 21 | 0 | 7 | 32 | 14 | 22 |
| beech | 1 | 0 | 31 | 22 | 0 | 7 | 32 | 16 | 23 |
| hazel | 0 | 0 | 0 | 6 | 0 | 0 | 32 | 9 | 27 |
| holly | 0 | 0 | 0 | 7 | 0 | 0 | 32 | 9 | 28 |
| aspen | 16 | 0 | 0 | 0 | 0 | 7 | 32 | 15 | 21 |
| rowan | 16 | 0 | 0 | 0 | 0 | 7 | 32 | 15 | 21 |

### Aynı noktada yöntem farkları

| Bölge | Çift | RGB | Faz 0 | Faz 1 | Renk | İyileşen | Gerileyen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Tümü | hazel−ash | -0,0783 | -0,0872 | -0,0694 | -0,1843 | 72054 | 58977 |
| Tümü | holly−ash | -0,0846 | -0,0946 | -0,0745 | -0,1900 | 73075 | 58359 |
| Tümü | aspen−ash | 0,0784 | 0,1067 | 0,0501 | -0,2229 | 52197 | 92621 |
| Tümü | rowan−ash | 0,0722 | 0,0992 | 0,0452 | -0,2287 | 52932 | 91792 |
| Tümü | hazel−beech | -0,1083 | -0,0981 | -0,1186 | -0,1707 | 74298 | 50794 |
| Tümü | holly−beech | -0,1146 | -0,1055 | -0,1237 | -0,1764 | 75280 | 50247 |
| Tümü | aspen−beech | 0,0483 | 0,0958 | 0,0009 | -0,2094 | 55166 | 84047 |
| Tümü | rowan−beech | 0,0421 | 0,0882 | -0,0040 | -0,2151 | 55990 | 83359 |
| Tümü | holly−hazel | -0,0063 | -0,0074 | -0,0052 | -0,0057 | 3467 | 87 |
| Tümü | rowan−aspen | -0,0062 | -0,0075 | -0,0049 | -0,0057 | 3441 | 98 |
| Kısmi | holly−hazel | -0,0216 | -0,0255 | -0,0177 | -0,0195 | 3467 | 87 |
| Kısmi | rowan−aspen | -0,0213 | -0,0258 | -0,0168 | -0,0196 | 3441 | 98 |
| Destek kaybı | hazel−ash | -0,1482 | -0,1702 | -0,1263 | -0,0855 | 689 | 423 |
| Destek kaybı | aspen−ash | -0,0011 | 0,0320 | -0,0342 | -0,0526 | 504 | 594 |
| Destek kaybı | hazel−beech | -0,1719 | -0,1408 | -0,2031 | -0,0589 | 686 | 411 |
| Destek kaybı | aspen−beech | -0,0248 | 0,0614 | -0,1110 | -0,0260 | 539 | 584 |
| Sabit | hazel−ash | -0,0993 | -0,1002 | -0,0984 | -0,2606 | 12531 | 10187 |
| Sabit | aspen−ash | 0,0722 | 0,0712 | 0,0731 | -0,3231 | 9106 | 16993 |
| Sabit | hazel−beech | -0,1386 | -0,1395 | -0,1377 | -0,2670 | 12981 | 8428 |
| Sabit | aspen−beech | 0,0329 | 0,0319 | 0,0339 | -0,3295 | 9738 | 15361 |

### En yüksek hata

| Yöntem | Ölçü | Koşul | Kare | x, y | V3 | Aday | Fark |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| hazel | Piksel | `36x24/20/fine/1/broken` | 12 | 27, 5 | 67,0000 | 64,0000 | -3,0000 |
| hazel | Renk | `36x24/20/fine/0/broken` | 7 | 24, 12 | 57,0000 | 56,0000 | -1,0000 |
| hazel | Kare | `30x20/30/fine/0/broken` | 15 | — | 11,5326 | 10,3261 | -1,2065 |
| hazel | Zaman | `30x20/30/fine/0/broken` | 15 | — | 18,1960 | 15,2146 | -2,9813 |
| hazel | Bölge | `36x24/20/wide/0/exact` | 4 | 13, 16 | 4,9997 | 5,2942 | 0,2945 |
| hazel | Destek | `36x24/30/wide/1/broken` | 15 | 7, 11 | 5,6838 | 5,0426 | -0,6412 |
| hazel | Fren 1 | `36x24/30/wide/0/broken` | 10 | 14, 16 | 5,2416 | 4,9902 | -0,2515 |
| hazel | Fren 2 | `36x24/20/wide/0/broken` | 16 | 22, 16 | 5,6146 | 5,1864 | -0,4282 |
| hazel | Karakter | `36x24/20/fine/1/exact` | 9 | 23, 13 | 8,0000 | 11,0000 | 3,0000 |
| hazel | Çit | `36x24/20/fine/0/broken` | 9 | 14, 6 | 36,0000 | 39,0000 | 3,0000 |
| hazel | Sabit | `36x24/20/fine/0/exact` | 20 | — | 5,0533 | 4,9066 | -0,1466 |
| holly | Piksel | `36x24/20/fine/1/broken` | 12 | 27, 5 | 67,0000 | 64,0000 | -3,0000 |
| holly | Renk | `36x24/20/fine/0/broken` | 7 | 24, 12 | 57,0000 | 56,0000 | -1,0000 |
| holly | Kare | `30x20/30/fine/0/broken` | 15 | — | 11,5326 | 10,3045 | -1,2281 |
| holly | Zaman | `30x20/30/fine/0/broken` | 15 | — | 18,1960 | 15,1660 | -3,0300 |
| holly | Bölge | `36x24/20/wide/0/exact` | 4 | 12, 16 | 5,0544 | 5,2890 | 0,2346 |
| holly | Destek | `36x24/30/wide/1/broken` | 15 | 7, 11 | 5,6838 | 5,0426 | -0,6412 |
| holly | Fren 1 | `36x24/30/wide/0/broken` | 10 | 14, 16 | 5,2416 | 4,9902 | -0,2515 |
| holly | Fren 2 | `36x24/20/wide/0/broken` | 16 | 22, 16 | 5,6146 | 5,1864 | -0,4282 |
| holly | Karakter | `36x24/20/fine/1/exact` | 9 | 23, 13 | 8,0000 | 11,0000 | 3,0000 |
| holly | Çit | `36x24/20/fine/0/broken` | 9 | 14, 6 | 36,0000 | 39,0000 | 3,0000 |
| holly | Sabit | `36x24/20/fine/0/exact` | 20 | — | 5,0533 | 4,9066 | -0,1466 |
| aspen | Piksel | `36x24/30/fine/0/broken` | 23 | 19, 10 | 75,0000 | 61,0000 | -14,0000 |
| aspen | Renk | `36x24/20/fine/1/broken` | 7 | 24, 12 | 58,0000 | 57,0000 | -1,0000 |
| aspen | Kare | `30x20/30/fine/0/broken` | 15 | — | 11,5326 | 10,0291 | -1,5035 |
| aspen | Zaman | `30x20/30/fine/0/broken` | 15 | — | 18,1960 | 15,0692 | -3,1268 |
| aspen | Bölge | `36x24/20/wide/1/broken` | 9 | 15, 7 | 5,4073 | 5,5932 | 0,1859 |
| aspen | Destek | `36x24/30/wide/1/broken` | 15 | 7, 11 | 5,6838 | 5,3817 | -0,3021 |
| aspen | Fren 1 | `36x24/20/wide/0/broken` | 8 | 10, 11 | 6,0839 | 5,3312 | -0,7527 |
| aspen | Fren 2 | `36x24/20/wide/0/broken` | 16 | 22, 16 | 5,6146 | 5,5095 | -0,1051 |
| aspen | Karakter | `36x24/20/fine/1/exact` | 9 | 23, 13 | 8,0000 | 11,0000 | 3,0000 |
| aspen | Çit | `36x24/20/fine/0/broken` | 9 | 14, 6 | 36,0000 | 35,0000 | -1,0000 |
| aspen | Sabit | `36x24/20/fine/0/exact` | 20 | — | 5,0533 | 4,9022 | -0,1510 |
| rowan | Piksel | `36x24/30/fine/0/broken` | 23 | 19, 10 | 75,0000 | 61,0000 | -14,0000 |
| rowan | Renk | `36x24/20/fine/1/broken` | 7 | 24, 12 | 58,0000 | 57,0000 | -1,0000 |
| rowan | Kare | `30x20/30/fine/0/broken` | 15 | — | 11,5326 | 10,0055 | -1,5271 |
| rowan | Zaman | `30x20/30/fine/0/broken` | 15 | — | 18,1960 | 15,0282 | -3,1678 |
| rowan | Bölge | `36x24/20/wide/1/broken` | 9 | 15, 7 | 5,4073 | 5,5776 | 0,1703 |
| rowan | Destek | `36x24/30/wide/1/broken` | 15 | 7, 11 | 5,6838 | 5,3681 | -0,3157 |
| rowan | Fren 1 | `36x24/20/wide/0/broken` | 8 | 10, 11 | 6,0839 | 5,3312 | -0,7527 |
| rowan | Fren 2 | `36x24/20/wide/0/broken` | 16 | 22, 16 | 5,6146 | 5,5095 | -0,1051 |
| rowan | Karakter | `36x24/20/fine/1/exact` | 9 | 23, 13 | 8,0000 | 11,0000 | 3,0000 |
| rowan | Çit | `36x24/20/fine/0/broken` | 9 | 14, 6 | 36,0000 | 35,0000 | -1,0000 |
| rowan | Sabit | `36x24/20/fine/0/exact` | 20 | — | 5,0533 | 4,9022 | -0,1510 |

### V3’e göre en büyük yerel artış

| Yöntem | Ölçü | Koşul | Kare | x, y | V3 | Aday | Fark |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| hazel | Piksel | `30x20/30/fine/0/exact` | 14 | 14, 14 | 3,0000 | 10,0000 | 7,0000 |
| hazel | Renk | `36x24/20/fine/1/exact` | 6 | 5, 5 | 35,0000 | 45,0000 | 10,0000 |
| hazel | Kare | `30x20/30/wide/1/broken` | 25 | — | 3,7079 | 4,5192 | 0,8113 |
| hazel | Zaman | `36x24/30/fine/0/broken` | 26 | — | 0,0000 | 0,7237 | 0,7237 |
| hazel | Bölge | `36x24/30/fine/0/exact` | 4 | 15, 15 | 0,6470 | 2,6622 | 2,0152 |
| hazel | Destek | `30x20/20/fine/1/broken` | 7 | 17, 11 | 0,7926 | 2,3026 | 1,5099 |
| hazel | Fren 1 | `36x24/20/fine/1/broken` | 8 | 8, 14 | 0,5680 | 2,0137 | 1,4456 |
| hazel | Fren 2 | `36x24/20/fine/0/exact` | 16 | 16, 7 | 0,3225 | 1,7411 | 1,4186 |
| hazel | Karakter | `36x24/20/fine/0/exact` | 9 | 23, 13 | 2,0000 | 5,0000 | 3,0000 |
| hazel | Çit | `30x20/20/fine/0/broken` | 12 | 16, 12 | 4,0000 | 12,0000 | 8,0000 |
| hazel | Sabit | `30x20/20/wide/0/exact` | 19 | — | 3,8861 | 4,5574 | 0,6713 |
| holly | Piksel | `30x20/30/fine/0/exact` | 14 | 14, 14 | 3,0000 | 10,0000 | 7,0000 |
| holly | Renk | `36x24/20/fine/1/exact` | 6 | 5, 5 | 35,0000 | 45,0000 | 10,0000 |
| holly | Kare | `30x20/30/wide/1/broken` | 25 | — | 3,7079 | 4,5192 | 0,8113 |
| holly | Zaman | `36x24/30/fine/0/broken` | 26 | — | 0,0000 | 0,7237 | 0,7237 |
| holly | Bölge | `36x24/30/fine/0/exact` | 4 | 15, 15 | 0,6470 | 2,6622 | 2,0152 |
| holly | Destek | `30x20/20/fine/1/broken` | 7 | 17, 11 | 0,7926 | 2,3026 | 1,5099 |
| holly | Fren 1 | `36x24/20/fine/1/broken` | 8 | 24, 14 | 1,0198 | 2,4367 | 1,4169 |
| holly | Fren 2 | `30x20/20/fine/1/exact` | 16 | 16, 10 | 1,2744 | 2,6897 | 1,4154 |
| holly | Karakter | `36x24/20/fine/0/exact` | 9 | 23, 13 | 2,0000 | 5,0000 | 3,0000 |
| holly | Çit | `30x20/20/fine/0/broken` | 12 | 16, 12 | 4,0000 | 12,0000 | 8,0000 |
| holly | Sabit | `30x20/20/wide/0/exact` | 19 | — | 3,8861 | 4,5574 | 0,6713 |
| aspen | Piksel | `36x24/30/fine/0/broken` | 15 | 10, 17 | 19,0000 | 29,0000 | 10,0000 |
| aspen | Renk | `36x24/20/fine/1/exact` | 6 | 5, 5 | 35,0000 | 44,0000 | 9,0000 |
| aspen | Kare | `30x20/20/wide/0/broken` | 18 | — | 3,7121 | 4,7422 | 1,0300 |
| aspen | Zaman | `36x24/30/fine/0/broken` | 26 | — | 0,0000 | 0,7006 | 0,7006 |
| aspen | Bölge | `36x24/20/fine/0/broken` | 5 | 16, 12 | 0,6244 | 2,6674 | 2,0430 |
| aspen | Destek | `30x20/20/fine/0/exact` | 17 | 10, 8 | 0,7043 | 2,4810 | 1,7767 |
| aspen | Fren 1 | `36x24/20/fine/1/broken` | 8 | 24, 14 | 1,0198 | 2,8616 | 1,8418 |
| aspen | Fren 2 | `36x24/30/fine/1/exact` | 22 | 26, 10 | 1,3674 | 3,2067 | 1,8393 |
| aspen | Karakter | `36x24/20/fine/0/exact` | 9 | 23, 13 | 2,0000 | 5,0000 | 3,0000 |
| aspen | Çit | `30x20/20/fine/1/exact` | 17 | 13, 5 | 4,0000 | 11,0000 | 7,0000 |
| aspen | Sabit | `30x20/20/wide/0/exact` | 20 | — | 3,8861 | 4,7679 | 0,8819 |
| rowan | Piksel | `36x24/30/fine/0/broken` | 15 | 10, 17 | 19,0000 | 29,0000 | 10,0000 |
| rowan | Renk | `36x24/20/fine/1/exact` | 6 | 5, 5 | 35,0000 | 44,0000 | 9,0000 |
| rowan | Kare | `30x20/20/wide/0/broken` | 18 | — | 3,7121 | 4,7422 | 1,0300 |
| rowan | Zaman | `36x24/30/fine/0/broken` | 26 | — | 0,0000 | 0,7006 | 0,7006 |
| rowan | Bölge | `36x24/20/fine/0/broken` | 5 | 16, 12 | 0,6244 | 2,6469 | 2,0225 |
| rowan | Destek | `30x20/20/fine/0/exact` | 17 | 10, 8 | 0,7043 | 2,4810 | 1,7767 |
| rowan | Fren 1 | `36x24/20/fine/1/broken` | 8 | 24, 14 | 1,0198 | 2,8309 | 1,8111 |
| rowan | Fren 2 | `36x24/30/fine/1/exact` | 22 | 26, 10 | 1,3674 | 3,1579 | 1,7905 |
| rowan | Karakter | `36x24/20/fine/0/exact` | 9 | 23, 13 | 2,0000 | 5,0000 | 3,0000 |
| rowan | Çit | `30x20/20/fine/1/exact` | 17 | 13, 5 | 4,0000 | 11,0000 | 7,0000 |
| rowan | Sabit | `30x20/20/wide/0/exact` | 20 | — | 3,8861 | 4,7679 | 0,8819 |
