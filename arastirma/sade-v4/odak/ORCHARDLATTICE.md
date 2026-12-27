# Orchard · Kayan çit ile karakter

[Önceki sınav](LATTICEWALL.md) 3caa5ab kaydında sabitlenen Olive, Cherry, Plum ve Quince için tekrarlanır. Aynı sahne geçmişte kullanıldığı için bu tekrar yöntemler arası karşılaştırma sağlar. 23. serinin bağımsız sınavı [Loopshade](LOOPSHADE.md) kaydındadır.

## Bulgular

**Her Orchard adayı 16 koşulda V3’ten daha yüksek RGB hatası verdi.** FP16 → RGB8 hattında V3 ortalaması 4,7167, Hazel 4,3898 ve Aspen 4,5465. Olive ve Cherry ortalamaları 4,7475 ile 4,7434, Plum ve Quince 4,6114 ile 4,6071 oldu. Kısmi güvende Cherry, Olive’e göre 2.431 noktada RGB hatasını düşürüp 160 noktada yükseltti. Quince ve Plum için sayılar 2.510 ve 187.

**Zaman ve kenar hataları 32 koşulda da düştü.** Her iki kamera freninde zaman hatası bütün koşullarda azaldı. Kanal açıklığı kaybı dört adayda da ortalamada arttı. B−G hatası ilk çiftte tüm koşullarda azalırken ikinci çiftte 28 koşulda arttı. Son sabit bölümde V3 RGB hatası 3,2329, Olive ve Cherry 4,2249, Plum ve Quince 4,1215 oldu. Dört aday da bu bölümde 32 koşulun tamamında geriledi. İlk çiftte 380 yeni RGB ve 8 renk, ikincide 385 yeni RGB ve 5 renk adımı vardı.

**Çitin açtığı 24.960 duvar merkezinde** doğrudan iz V3’te 2,4863, Olive ile Cherry’de 2,5130 ve 2,5152, Plum ile Quince’te 2,4651 ve 2,4670 idi. İkinci çiftin toplam ortalaması düşse de 23 koşulda iz arttı. Hedef farkı çıkarıldığında dört aday da 32 koşulda iyileşti. Karakterin açtığı 2.000 merkezde iz 0,7622’den 0,6990–0,7290 aralığına düştü. Açık duvarda çit için 381–403 yeni RGB ve 646–757 yeni renk adımı kaldı.

**En büyük 5×5 gerileme** doğru hareket vektörüyle `36x24/30/fine/0/exact` koşulunda 4. karede (15, 15) merkezinde gerçekleşti. V3’ün 0,6470 kodluk hatası Olive’de 2,6269’a yükseldi. En büyük tek piksel artışı `30x20/30/fine/0/exact` koşulunda 14. karede (14, 14) noktasında 3 koddan 13’e çıktı.

## Denetim

[Ölçüm](orchardlattice.py) [eski karşılaştırıcının](latticewall.py) sahnesini, tüm koşullarını, üç geçişli hedefini, maskelerini ve eşiklerini korur. Önceki 8 yönteme dört aday eklenir. Gösterim alanında V3 sonucu boş tutulur. Adaylar hedefleri, maskeleri veya eşleri almaz. İlk iki puanlı karede boş alana yapay değer verilerek aday sonuçlarının değişmediği sınanır. Olive ile Cherry ve Plum ile Quince geçerli geçmiş, sıfır yaş veya tam boşluk durumunda aynıdır. CPU’da yaş 1 − güven olduğundan kısmi güvenle ortaya çıkan farklar ayrıca kaydedilir. Bu vekil duvar katmanını ve donanım hızını sınamaz.

[Önceki kayıt](evidence/latticewall.json) korunur. [Yeni kayıtta](evidence/latticewall_orchard.json) eski 8 ham çıktının ortak özeti `baseline`, ilk dört çıktının özeti `controls`, tüm 12 çıktının özeti `outputs` alanındadır. Doğrulama üç akışta 96 koşulun görüntü özetlerini, girdilerini, hedeflerini, sayısal ölçülerini, karşılaştırmalarını ve tepe adreslerini eski dosyayla birebir eşleştirir.

Ana olayda aydınlık çit ile koyu karakter zıt yönde hareket eder. Aynı merkezde karakter etkisi `event − fence`, çit etkisi `event − actor` farkıdır. İz doğrudan farkı, hedef çıkarılmış hata iki hedefin komşu etkisi de çıkarıldıktan sonra kalan farkı gösterir. Kendi sütununda ilgili nesnenin açtığı duvar, Ortak sütununda iki nesnenin birlikte açtığı duvar vardır. Diğer sütunu karakter eklenirken yalnız telin göründüğü, çit eklenirken telin yeni açtığı karakter noktalarını kapsar. Hareket ve duruş tablolarının ilk beş ölçüsü zaman hatası, RGB sütunu son sabit bölümün ortalama mutlak hatasıdır.

RGB ortalama mutlak hatadır. Zaman doğru vektörle taşınan önceki hatadan farkın RMS değeridir. Renk R−G ve B−G, Y parlaklık, kenar sağ ve alt komşu farkları, solma hedef kanal açıklığının kaybıdır. Yeni olay için V3’te sıfır olan RGB veya renk farkı yöntemde bir kodu aşmalıdır. Yeni alan için V3 izi en fazla iki kodken yöntemin izi ikiyi aşar. Kare hatası RMS değeridir. 5×5 bölgede işaretli kanal ortalamalarının RMS değeri kullanılır. Artış hesaplanırken aynı yerdeki V3 ölçüsü çıkarılır.

## Tekrar

İlk ölçümde eski grupta hep sıfır kalan bir olayın tepe adresi denetimi durdurdu. `fence_open1_steps/new_step` alanında yeni yöntemlerden biri daha erken olay ürettiği için V3’ün sıfır değeri daha erken bir koşula yazılmıştı. Değeri sıfır olan böyle bir adres gerçek sıçrama göstermez. İlk koşu 167,6 saniye sonunda kayıt yazmadan durdu. Tekrarda eski sekiz yöntemin olay tepeleri ayrıca hesaplanır. Yeni dört yöntemin adresleri geniş grubun içinden seçilir. Sentetik test her iki grupta ilk olayın farklı zamanda gerçekleştiği örnekte değer ve adres eşitliğini denetler. Karşılaştırma eşikleri değişmedi.

```sh
source /workspace/scratch/env.sh
taskset -c 2 python3 -B test_orchardlattice.py Arithmetic -v
taskset -c 2 python3 -B orchardlattice.py --check
taskset -c 2 python3 -B test_orchardlattice.py --case 36x24/30/fine/0/exact
taskset -c 2 python3 -B test_orchardlattice.py --report
taskset -c 2 python3 -B test_orchardlattice.py -v
```

`orchardlattice.py` önceki dosyayı denetleyip yeni kaydı yazar. `--check` yeni kaydı da birebir doğrular. [Testlerdeki](test_orchardlattice.py) `--case` seçili koşulların akışlarını ve o koşullardan gelen tepe adreslerini tekrar hesaplar.

İkinci koşu 194,0 saniye duvar saati ve 137,5 saniye CPU süresi aldı. Önceki 96 akışın her biri birebir eşleşti. 11 test ile en büyük 5×5 gerilemesinin koşul tekrarı geçti. Kayıt SHA-256 özeti `e6bcf0d6338b4eed6d5a6ebca47b4ead7383ed62057bcc6e2da1d4925b61cb11`.

## Tablolar

Ham tabloda değerler 255 ölçeğindedir. Diğer tablolarda çıktı ve hedef ayrı ayrı önce FP16’ya, ardından en yakın RGB8 koduna yuvarlanır. D doğru, B bozuk rehberi gösterir. Koşul anahtarında boyut, hız, ağ vekili, faz ve rehber sıralanır.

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
| olive | 4,7475 | 6,4373 | 6,9199 | 4,4969 | 2,2880 | 4,9424 |
| cherry | 4,7434 | 6,4290 | 6,9070 | 4,4892 | 2,2856 | 4,9387 |
| plum | 4,6114 | 6,4251 | 7,0174 | 4,5888 | 2,4395 | 4,7550 |
| quince | 4,6071 | 6,4165 | 7,0047 | 4,5808 | 2,4369 | 4,7513 |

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
| olive | 4,7543 | 6,4291 | 6,9066 | 4,4802 | 2,2818 | 4,9372 |
| cherry | 4,7500 | 6,4205 | 6,8933 | 4,4723 | 2,2793 | 4,9334 |
| plum | 4,6190 | 6,4168 | 7,0036 | 4,5821 | 2,4279 | 4,7532 |
| quince | 4,6148 | 6,4083 | 6,9908 | 4,5744 | 2,4254 | 4,7495 |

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
| olive | 4,8019 | 6,4703 | 6,9705 | 4,4657 | 2,2828 | 5,0230 |
| cherry | 4,7981 | 6,4624 | 6,9578 | 4,4584 | 2,2802 | 5,0197 |
| plum | 4,6530 | 6,4457 | 7,0605 | 4,5527 | 2,4443 | 4,8188 |
| quince | 4,6492 | 6,4377 | 7,0485 | 4,5455 | 2,4418 | 4,8155 |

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
| olive | 2,6304 | 3,0945 | 0,8284 | 1,6949 | 0,8613 | 2,3918 |
| cherry | 2,6302 | 3,0940 | 0,8283 | 1,6934 | 0,8607 | 2,3918 |
| plum | 2,3444 | 2,8157 | 0,8389 | 1,5448 | 1,2203 | 1,9817 |
| quince | 2,3440 | 2,8152 | 0,8390 | 1,5438 | 1,2200 | 1,9815 |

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
| olive | 4,3268 | 4,7550 | 5,0372 | 3,3443 | 0,8159 | 2,5117 | 1,7482 | 5,1295 | 8,5167 |
| cherry | 4,3207 | 4,7474 | 5,0309 | 3,3398 | 0,8147 | 2,5053 | 1,7472 | 5,1219 | 8,5043 |
| plum | 4,4323 | 4,8453 | 5,1446 | 3,4047 | 0,8607 | 2,5684 | 1,8616 | 5,2726 | 8,7769 |
| quince | 4,4261 | 4,8374 | 5,1382 | 3,4002 | 0,8593 | 2,5615 | 1,8608 | 5,2650 | 8,7639 |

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
| olive | 4,2783 | 5,2708 | 6,4625 | 3,1111 | 6,8612 | 4,0985 | 4,8265 | 4,8131 |
| cherry | 4,2715 | 5,2665 | 6,4511 | 3,1038 | 6,8453 | 4,0985 | 4,8122 | 4,8131 |
| plum | 4,1832 | 5,1610 | 6,4573 | 3,0401 | 6,8568 | 3,9384 | 4,6782 | 4,6866 |
| quince | 4,1763 | 5,1568 | 6,4455 | 3,0332 | 6,8397 | 3,9384 | 4,6636 | 4,6866 |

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
| olive | 7,8068 | 9,0541 | 6,4566 | 8,7467 | 0,4478 | 4,2249 | 380 | 8 |
| cherry | 7,7923 | 9,0390 | 6,4437 | 8,7297 | 0,4478 | 4,2249 | 380 | 8 |
| plum | 7,9186 | 9,1547 | 6,5685 | 8,8931 | 0,4342 | 4,1215 | 385 | 5 |
| quince | 7,9043 | 9,1381 | 6,5564 | 8,8759 | 0,4342 | 4,1215 | 385 | 5 |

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
| olive | 7,8631 | 9,0546 | 6,3028 | 8,9314 | 0,4590 | 4,2957 | 407 | 4 |
| cherry | 7,8488 | 9,0375 | 6,2911 | 8,9132 | 0,4590 | 4,2957 | 407 | 4 |
| plum | 7,9668 | 9,1564 | 6,4103 | 9,0702 | 0,4435 | 4,1750 | 429 | 3 |
| quince | 7,9533 | 9,1410 | 6,3983 | 9,0532 | 0,4435 | 4,1750 | 429 | 3 |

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
| olive | 0,9215 | 0,9946 | 0,8491 | 0,9874 | 0,2034 | 2,8147 | 0 | 3 |
| cherry | 0,9214 | 0,9943 | 0,8497 | 0,9874 | 0,2034 | 2,8147 | 0 | 3 |
| plum | 0,9349 | 1,0021 | 0,8669 | 1,0026 | 0,1806 | 2,5204 | 0 | 8 |
| quince | 0,9350 | 1,0023 | 0,8672 | 1,0030 | 0,1806 | 2,5204 | 0 | 8 |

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
| olive | 0,0462 | 0,0820 | 0,6990 | 0,5744 | 0,0503 | 0,0316 | 0,0312 | 0,0375 |
| cherry | 0,0463 | 0,0822 | 0,7003 | 0,5766 | 0,0503 | 0,0315 | 0,0313 | 0,0375 |
| plum | 0,0491 | 0,0844 | 0,7290 | 0,6004 | 0,0521 | 0,0348 | 0,0354 | 0,0459 |
| quince | 0,0490 | 0,0841 | 0,7268 | 0,5990 | 0,0522 | 0,0350 | 0,0351 | 0,0459 |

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
| olive | 0,0998 | 0,8140 | 0,0581 | 0,0642 | 0,0431 | 0,0419 | 0,0734 | 0,0534 | 0,0568 |
| cherry | 0,0998 | 0,8133 | 0,0578 | 0,0641 | 0,0430 | 0,0422 | 0,0732 | 0,0534 | 0,0571 |
| plum | 0,0998 | 0,8087 | 0,0577 | 0,0644 | 0,0427 | 0,0412 | 0,0755 | 0,0526 | 0,0548 |
| quince | 0,0996 | 0,8068 | 0,0575 | 0,0640 | 0,0428 | 0,0410 | 0,0756 | 0,0530 | 0,0544 |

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
| olive | 0,0324 | 0,0662 | 0,0527 | 0 | 2 | 1 | 1 | 1 | 5 |
| cherry | 0,0327 | 0,0663 | 0,0532 | 0 | 2 | 1 | 0 | 0 | 4 |
| plum | 0,0339 | 0,0665 | 0,0558 | 0 | 3 | 1 | 0 | 2 | 1 |
| quince | 0,0339 | 0,0666 | 0,0560 | 0 | 3 | 1 | 0 | 2 | 1 |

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
| olive | 55 | 26 | 103 | 4 | 0 | 1 | 0 | 14 |
| cherry | 55 | 28 | 105 | 4 | 0 | 1 | 0 | 14 |
| plum | 75 | 19 | 93 | 8 | 0 | 3 | 0 | 8 |
| quince | 72 | 19 | 96 | 7 | 0 | 3 | 0 | 8 |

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
| olive | 1,5460 | 2,4549 | 2,5130 | 2,5851 | 2,5336 | 1,2430 | 1,0245 | 1,6000 |
| cherry | 1,5469 | 2,4570 | 2,5152 | 2,5838 | 2,5350 | 1,2429 | 1,0241 | 1,6000 |
| plum | 1,5118 | 2,4092 | 2,4651 | 2,5703 | 2,4735 | 1,2109 | 0,9891 | 1,5553 |
| quince | 1,5126 | 2,4112 | 2,4670 | 2,5699 | 2,4747 | 1,2110 | 0,9896 | 1,5553 |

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
| olive | 2,7545 | 2,8229 | 2,0533 | 3,0287 | 1,1258 | 0,7736 | 3,7568 | 1,2528 | 0,9582 |
| cherry | 2,7514 | 2,8196 | 2,0468 | 3,0261 | 1,1256 | 0,7733 | 3,7544 | 1,2535 | 0,9580 |
| plum | 2,7388 | 2,8063 | 2,0528 | 3,0012 | 1,1058 | 0,7849 | 3,7146 | 1,1723 | 0,9750 |
| quince | 2,7356 | 2,8030 | 2,0469 | 2,9975 | 1,1058 | 0,7848 | 3,7101 | 1,1725 | 0,9756 |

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
| olive | 1,7218 | 1,4639 | 1,6768 | 8 | 11 | 9 | 26 | 36 | 22 |
| cherry | 1,7224 | 1,4644 | 1,6777 | 9 | 12 | 9 | 27 | 37 | 22 |
| plum | 1,6727 | 1,4400 | 1,6406 | 9 | 9 | 11 | 28 | 31 | 19 |
| quince | 1,6737 | 1,4409 | 1,6412 | 9 | 8 | 11 | 27 | 29 | 19 |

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
| olive | 3308 | 381 | 754 | 479 | 154 | 139 | 136 | 45 |
| cherry | 3311 | 381 | 757 | 476 | 154 | 141 | 136 | 45 |
| plum | 3373 | 402 | 650 | 469 | 145 | 139 | 135 | 34 |
| quince | 3370 | 403 | 646 | 469 | 145 | 137 | 135 | 34 |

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
| olive | 5,1780 | 5,0778 | 5,5658 | 6,3912 | 0,0497 | 0,0810 | 1,6809 | 1,7772 | 7,0607 | 7,8335 |
| cherry | 5,1780 | 5,0778 | 5,5658 | 6,3912 | 0,0497 | 0,0810 | 1,6809 | 1,7772 | 7,0575 | 7,8368 |
| plum | 5,0380 | 4,9514 | 5,5846 | 6,5061 | 0,0509 | 0,0804 | 1,6430 | 1,7427 | 7,2005 | 8,1543 |
| quince | 5,0380 | 4,9514 | 5,5846 | 6,5061 | 0,0509 | 0,0804 | 1,6430 | 1,7427 | 7,1995 | 8,1552 |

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
| olive | 16 | 0 | 7 | 0 | 0 | 6 | 32 | 10 | 24 |
| cherry | 16 | 0 | 7 | 0 | 0 | 6 | 32 | 10 | 24 |
| plum | 16 | 0 | 12 | 28 | 0 | 1 | 32 | 14 | 23 |
| quince | 16 | 0 | 11 | 28 | 0 | 1 | 32 | 14 | 23 |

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
| Tümü | olive−hazel | 0,3577 | 0,3586 | 0,3568 | -0,0170 | 16448 | 119760 |
| Tümü | cherry−hazel | 0,3535 | 0,3535 | 0,3536 | -0,0220 | 17216 | 119045 |
| Tümü | plum−hazel | 0,2215 | 0,1834 | 0,2596 | 0,1047 | 31948 | 92366 |
| Tümü | quince−hazel | 0,2173 | 0,1787 | 0,2559 | 0,0994 | 32431 | 91782 |
| Tümü | olive−aspen | 0,2010 | 0,1647 | 0,2374 | 0,0217 | 36417 | 97648 |
| Tümü | cherry−aspen | 0,1969 | 0,1596 | 0,2341 | 0,0167 | 36994 | 97104 |
| Tümü | plum−aspen | 0,0649 | -0,0104 | 0,1402 | 0,1434 | 69263 | 62419 |
| Tümü | quince−aspen | 0,0606 | -0,0152 | 0,1364 | 0,1381 | 69715 | 62101 |
| Tümü | cherry−olive | -0,0042 | -0,0051 | -0,0033 | -0,0050 | 2431 | 160 |
| Tümü | quince−plum | -0,0043 | -0,0047 | -0,0038 | -0,0053 | 2510 | 187 |
| Kısmi | cherry−olive | -0,0143 | -0,0174 | -0,0112 | -0,0172 | 2431 | 160 |
| Kısmi | quince−plum | -0,0146 | -0,0163 | -0,0129 | -0,0182 | 2510 | 187 |
| Destek kaybı | olive−hazel | 0,2941 | 0,2794 | 0,3088 | -0,0467 | 137 | 610 |
| Destek kaybı | plum−hazel | 0,3610 | 0,2127 | 0,5092 | 0,0697 | 321 | 726 |
| Destek kaybı | olive−aspen | 0,1469 | 0,0772 | 0,2167 | -0,0796 | 507 | 452 |
| Destek kaybı | plum−aspen | 0,2138 | 0,0105 | 0,4171 | 0,0368 | 621 | 564 |
| Sabit | olive−hazel | 0,3855 | 0,3850 | 0,3859 | -0,0094 | 2323 | 21997 |
| Sabit | plum−hazel | 0,2821 | 0,2825 | 0,2816 | 0,1589 | 4169 | 17694 |
| Sabit | olive−aspen | 0,2140 | 0,2137 | 0,2143 | 0,0531 | 6132 | 16925 |
| Sabit | plum−aspen | 0,1106 | 0,1111 | 0,1101 | 0,2214 | 12321 | 11948 |

### En yüksek hata

| Yöntem | Ölçü | Koşul | Kare | x, y | V3 | Aday | Fark |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| olive | Piksel | `36x24/20/fine/1/broken` | 12 | 27, 5 | 67,0000 | 66,0000 | -1,0000 |
| olive | Renk | `36x24/20/fine/0/broken` | 7 | 24, 12 | 57,0000 | 57,0000 | 0,0000 |
| olive | Kare | `30x20/30/fine/0/broken` | 15 | — | 11,5326 | 10,4822 | -1,0504 |
| olive | Zaman | `30x20/30/fine/0/broken` | 15 | — | 18,1960 | 15,3715 | -2,8245 |
| olive | Bölge | `36x24/20/wide/0/exact` | 4 | 12, 16 | 5,0544 | 5,9174 | 0,8630 |
| olive | Destek | `36x24/30/wide/1/broken` | 15 | 7, 11 | 5,6838 | 5,7110 | 0,0272 |
| olive | Fren 1 | `36x24/30/wide/0/broken` | 10 | 14, 16 | 5,2416 | 5,6597 | 0,4181 |
| olive | Fren 2 | `36x24/20/wide/0/broken` | 16 | 22, 16 | 5,6146 | 5,8077 | 0,1931 |
| olive | Karakter | `36x24/20/fine/1/exact` | 9 | 23, 13 | 8,0000 | 11,0000 | 3,0000 |
| olive | Çit | `36x24/20/fine/0/broken` | 9 | 14, 6 | 36,0000 | 38,0000 | 2,0000 |
| olive | Sabit | `36x24/20/fine/0/exact` | 20 | — | 5,0533 | 5,2821 | 0,2289 |
| cherry | Piksel | `36x24/20/fine/1/broken` | 12 | 27, 5 | 67,0000 | 66,0000 | -1,0000 |
| cherry | Renk | `36x24/20/fine/0/broken` | 7 | 24, 12 | 57,0000 | 57,0000 | 0,0000 |
| cherry | Kare | `30x20/30/fine/0/broken` | 15 | — | 11,5326 | 10,4698 | -1,0628 |
| cherry | Zaman | `30x20/30/fine/0/broken` | 15 | — | 18,1960 | 15,3437 | -2,8523 |
| cherry | Bölge | `36x24/20/wide/0/exact` | 4 | 12, 16 | 5,0544 | 5,9174 | 0,8630 |
| cherry | Destek | `36x24/30/wide/1/broken` | 15 | 7, 11 | 5,6838 | 5,7110 | 0,0272 |
| cherry | Fren 1 | `36x24/30/wide/0/broken` | 10 | 14, 16 | 5,2416 | 5,6597 | 0,4181 |
| cherry | Fren 2 | `36x24/20/wide/0/broken` | 16 | 22, 16 | 5,6146 | 5,8077 | 0,1931 |
| cherry | Karakter | `36x24/20/fine/1/exact` | 9 | 23, 13 | 8,0000 | 11,0000 | 3,0000 |
| cherry | Çit | `36x24/20/fine/0/broken` | 9 | 14, 6 | 36,0000 | 38,0000 | 2,0000 |
| cherry | Sabit | `36x24/20/fine/0/exact` | 20 | — | 5,0533 | 5,2821 | 0,2289 |
| plum | Piksel | `36x24/20/fine/1/broken` | 12 | 27, 5 | 67,0000 | 68,0000 | 1,0000 |
| plum | Renk | `36x24/20/fine/0/broken` | 7 | 24, 12 | 57,0000 | 62,0000 | 5,0000 |
| plum | Kare | `30x20/30/fine/0/broken` | 15 | — | 11,5326 | 10,6890 | -0,8436 |
| plum | Zaman | `30x20/30/fine/0/broken` | 15 | — | 18,1960 | 15,4706 | -2,7253 |
| plum | Bölge | `36x24/20/wide/0/exact` | 4 | 12, 16 | 5,0544 | 5,5972 | 0,5428 |
| plum | Destek | `36x24/30/wide/1/broken` | 15 | 7, 11 | 5,6838 | 5,3652 | -0,3186 |
| plum | Fren 1 | `36x24/20/wide/0/broken` | 8 | 10, 11 | 6,0839 | 5,3454 | -0,7385 |
| plum | Fren 2 | `36x24/20/wide/0/broken` | 16 | 22, 16 | 5,6146 | 5,5781 | -0,0365 |
| plum | Karakter | `36x24/20/fine/1/exact` | 9 | 23, 13 | 8,0000 | 9,0000 | 1,0000 |
| plum | Çit | `36x24/20/fine/0/broken` | 9 | 14, 6 | 36,0000 | 37,0000 | 1,0000 |
| plum | Sabit | `30x20/20/fine/0/exact` | 20 | — | 4,9993 | 5,6126 | 0,6133 |
| quince | Piksel | `36x24/20/fine/1/broken` | 12 | 27, 5 | 67,0000 | 68,0000 | 1,0000 |
| quince | Renk | `36x24/20/fine/0/broken` | 7 | 24, 12 | 57,0000 | 62,0000 | 5,0000 |
| quince | Kare | `30x20/30/fine/0/broken` | 15 | — | 11,5326 | 10,6728 | -0,8599 |
| quince | Zaman | `30x20/30/fine/0/broken` | 15 | — | 18,1960 | 15,4521 | -2,7439 |
| quince | Bölge | `36x24/20/wide/0/exact` | 4 | 12, 16 | 5,0544 | 5,5972 | 0,5428 |
| quince | Destek | `36x24/30/wide/1/broken` | 15 | 7, 11 | 5,6838 | 5,3652 | -0,3186 |
| quince | Fren 1 | `36x24/20/wide/0/broken` | 8 | 10, 11 | 6,0839 | 5,3454 | -0,7385 |
| quince | Fren 2 | `36x24/20/wide/0/broken` | 16 | 22, 16 | 5,6146 | 5,5781 | -0,0365 |
| quince | Karakter | `36x24/20/fine/1/exact` | 9 | 23, 13 | 8,0000 | 9,0000 | 1,0000 |
| quince | Çit | `36x24/20/fine/0/broken` | 9 | 14, 6 | 36,0000 | 37,0000 | 1,0000 |
| quince | Sabit | `30x20/20/fine/0/exact` | 20 | — | 4,9993 | 5,6126 | 0,6133 |

### V3’e göre en büyük yerel artış

| Yöntem | Ölçü | Koşul | Kare | x, y | V3 | Aday | Fark |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| olive | Piksel | `30x20/30/fine/0/exact` | 14 | 14, 14 | 3,0000 | 13,0000 | 10,0000 |
| olive | Renk | `36x24/20/fine/1/exact` | 6 | 5, 5 | 35,0000 | 45,0000 | 10,0000 |
| olive | Kare | `30x20/30/wide/1/broken` | 25 | — | 3,7079 | 5,0851 | 1,3772 |
| olive | Zaman | `36x24/30/fine/0/broken` | 26 | — | 0,0000 | 0,6980 | 0,6980 |
| olive | Bölge | `36x24/30/fine/0/exact` | 4 | 15, 15 | 0,6470 | 2,6269 | 1,9799 |
| olive | Destek | `36x24/30/fine/0/broken` | 14 | 19, 14 | 0,7218 | 2,0198 | 1,2979 |
| olive | Fren 1 | `36x24/20/fine/1/broken` | 8 | 8, 14 | 0,5680 | 1,9524 | 1,3843 |
| olive | Fren 2 | `36x24/20/fine/1/broken` | 16 | 26, 14 | 0,6274 | 1,9104 | 1,2830 |
| olive | Karakter | `36x24/20/fine/0/exact` | 9 | 23, 13 | 2,0000 | 5,0000 | 3,0000 |
| olive | Çit | `30x20/20/fine/0/broken` | 12 | 16, 12 | 4,0000 | 12,0000 | 8,0000 |
| olive | Sabit | `30x20/20/wide/0/exact` | 20 | — | 3,8861 | 5,1078 | 1,2218 |
| cherry | Piksel | `30x20/30/fine/0/exact` | 14 | 14, 14 | 3,0000 | 13,0000 | 10,0000 |
| cherry | Renk | `36x24/20/fine/1/exact` | 6 | 5, 5 | 35,0000 | 45,0000 | 10,0000 |
| cherry | Kare | `30x20/30/wide/1/broken` | 25 | — | 3,7079 | 5,0851 | 1,3772 |
| cherry | Zaman | `36x24/30/fine/0/broken` | 26 | — | 0,0000 | 0,6980 | 0,6980 |
| cherry | Bölge | `36x24/30/fine/0/exact` | 4 | 15, 15 | 0,6470 | 2,6269 | 1,9799 |
| cherry | Destek | `36x24/30/fine/0/broken` | 14 | 19, 14 | 0,7218 | 2,0450 | 1,3231 |
| cherry | Fren 1 | `36x24/20/fine/1/broken` | 8 | 8, 14 | 0,5680 | 1,9119 | 1,3439 |
| cherry | Fren 2 | `30x20/30/fine/0/exact` | 22 | 8, 11 | 0,7842 | 2,0486 | 1,2644 |
| cherry | Karakter | `36x24/20/fine/0/exact` | 9 | 23, 13 | 2,0000 | 5,0000 | 3,0000 |
| cherry | Çit | `30x20/20/fine/0/broken` | 12 | 16, 12 | 4,0000 | 12,0000 | 8,0000 |
| cherry | Sabit | `30x20/20/wide/0/exact` | 20 | — | 3,8861 | 5,1078 | 1,2218 |
| plum | Piksel | `30x20/30/fine/0/exact` | 14 | 14, 14 | 3,0000 | 13,0000 | 10,0000 |
| plum | Renk | `36x24/20/fine/1/exact` | 6 | 5, 5 | 35,0000 | 49,0000 | 14,0000 |
| plum | Kare | `30x20/20/wide/0/broken` | 18 | — | 3,7121 | 4,8175 | 1,1054 |
| plum | Zaman | `36x24/30/fine/0/broken` | 26 | — | 0,0000 | 0,7282 | 0,7282 |
| plum | Bölge | `36x24/20/fine/0/exact` | 4 | 15, 15 | 0,6119 | 2,3494 | 1,7375 |
| plum | Destek | `36x24/30/fine/1/broken` | 14 | 19, 14 | 0,8030 | 2,4489 | 1,6460 |
| plum | Fren 1 | `36x24/20/fine/1/broken` | 8 | 24, 14 | 1,0198 | 2,3132 | 1,2934 |
| plum | Fren 2 | `30x20/30/fine/0/exact` | 22 | 8, 11 | 0,7842 | 2,1238 | 1,3396 |
| plum | Karakter | `30x20/20/fine/0/exact` | 12 | 16, 12 | 2,0000 | 5,0000 | 3,0000 |
| plum | Çit | `36x24/30/fine/0/exact` | 21 | 27, 16 | 4,0000 | 12,0000 | 8,0000 |
| plum | Sabit | `30x20/20/wide/0/exact` | 19 | — | 3,8861 | 4,8465 | 0,9604 |
| quince | Piksel | `30x20/30/fine/0/exact` | 14 | 14, 14 | 3,0000 | 13,0000 | 10,0000 |
| quince | Renk | `36x24/20/fine/1/exact` | 6 | 5, 5 | 35,0000 | 49,0000 | 14,0000 |
| quince | Kare | `30x20/20/wide/0/broken` | 18 | — | 3,7121 | 4,8175 | 1,1054 |
| quince | Zaman | `36x24/30/fine/0/broken` | 26 | — | 0,0000 | 0,7282 | 0,7282 |
| quince | Bölge | `36x24/20/fine/0/exact` | 4 | 15, 15 | 0,6119 | 2,3494 | 1,7375 |
| quince | Destek | `36x24/30/fine/1/broken` | 14 | 19, 14 | 0,8030 | 2,4377 | 1,6347 |
| quince | Fren 1 | `36x24/20/fine/1/broken` | 8 | 24, 14 | 1,0198 | 2,2967 | 1,2769 |
| quince | Fren 2 | `30x20/30/fine/0/exact` | 22 | 8, 11 | 0,7842 | 2,0985 | 1,3143 |
| quince | Karakter | `30x20/20/fine/0/exact` | 12 | 16, 12 | 2,0000 | 5,0000 | 3,0000 |
| quince | Çit | `36x24/30/fine/0/exact` | 21 | 27, 16 | 4,0000 | 12,0000 | 8,0000 |
| quince | Sabit | `30x20/20/wide/0/exact` | 19 | — | 3,8861 | 4,8465 | 0,9604 |
