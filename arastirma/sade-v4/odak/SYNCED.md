# Eşzamanlı katkılar · 3,00 CPU tanısı

**Dört Tonal adayının ortak zayıf noktası tam güncel katkılarla verdikleri yanıt.** Bu yanıtın ortalama kare hatası V3’te 6,0821 kod² iken Tonal grubunda 8,6693–11,1305 kod² oldu. Eski katkıyı kullanmanın net etkisi V3’te 3,9365 kod², grupta 0,4109–0,5067 kod² çıktı. Dört aday da son durağan duvar karesinde V3’ten yüksek hata verdi.

Agate’te geçmişten kaynaklanan farkın karesi 0,6850 kod². Ortak hata yönü 0,4669 ekledi, ters yön 0,6453 azalttı. Sonuçta geçmişin net etkisi 0,5067 kod² oldu. Agate’in genel kare hatası V3’ün altında kalırken ortalama mutlak hatası V3’ü aştı. Tanı bu iki ölçüyü ayrı tutuyor. Eski kabul koşulları değişmedi.

[Önceki 120 akış](UNSEEN.md) ve aynı üç geçişli hedef korunarak 4.720 kare yeniden oynatıldı. [Önceki kaydın](evidence/unseen.json) her akışına ait girdi, kontrol ve hedef, tam çıktı özetleri birebir eşleşti. Bunlar önceki merkezin de verildiği beş ek çıktıyı içeriyor. Aşağıdaki karşılaştırma yalnız olağan on yöntemi kullanıyor.

## Hesap

Aynı x için tam güncel ilk iki aşamayı a = model(x) ve b = model(a) olarak hesapladık. Hedef g = model(b). Olağan gözlemde y, tek fazı yenileyen mevcut akışın çıktısı. Karşı gözlemde z, aynı yöntemin o anda hem a hem b mevcutken verdiği çıktı. Faz ve hareket vektörü korundu. Diğer katkı ve kendi faz geçmişi a−x ile b−a arasından faza göre seçildi. Böylece geçmişteki kendi katkısı tam güncel katkıya eşit, güven bir ve yaş sıfır oldu. V3 her iki durumda da yalnız karşılaştırma için en son hesaplandı.

- **S = z − g** tam güncel iki katkıyla kalan görüntü hatası.
- **H = y − z** olağan katkı geçmişine dönmenin görüntüde yarattığı fark. Bu terim modelin geçmişe verdiği tepkiyi de kapsar.
- **E = y − g = S + H** gözlenen toplam hata.

Her kanal ve örnek için **E² = S² + H² + 2SH**. Tablolarda kareler ortalamadır, birim kod². Ortalama önce renk kanallarında, sonra gözlemlerde alınır. Pozitif ve negatif çapraz terimler aynı toplam örnek sayısına bölünür. Aynı işaretli farklar hatayı büyütür, ters işaretliler bir kısmını götürür. **Net = E² − S² = H² + 2SH**. Net negatifse katkı geçmişi o grupta ortalama kare hatayı azaltmıştır.

## Ham görüntü

| Yöntem | E² | S² | H² | 2SH (+) | 2SH (−) | 2SH | Net |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 10,0186 | 6,0821 | 2,4205 | 1,7977 | -0,2817 | 1,5160 | 3,9365 |
| shield | 8,3188 | 5,6508 | 1,5296 | 1,3619 | -0,2235 | 1,1384 | 2,6680 |
| track | 6,3627 | 2,2872 | 2,9714 | 1,3154 | -0,2112 | 1,1042 | 4,0755 |
| settle | 2,4153 | 1,5744 | 0,4621 | 0,4926 | -0,1138 | 0,3788 | 0,8409 |
| combined | 7,4078 | 3,3094 | 2,9805 | 1,4073 | -0,2893 | 1,1180 | 4,0984 |
| relief | 8,7361 | 8,0256 | 0,6858 | 0,5065 | -0,4818 | 0,0246 | 0,7104 |
| timbre | 10,8797 | 10,4687 | 0,4221 | 0,5297 | -0,5409 | -0,0111 | 0,4109 |
| ochre | 9,8751 | 9,3729 | 0,4336 | 0,5471 | -0,4786 | 0,0685 | 0,5022 |
| vellum | 11,6190 | 11,1305 | 0,5493 | 0,5522 | -0,6129 | -0,0608 | 0,4885 |
| agate | 9,1760 | 8,6693 | 0,6850 | 0,4669 | -0,6453 | -0,1783 | 0,5067 |

725.040 merkez gözlemi kullanıldı. Isınma kareleri dışında bütün hızlar, fazlar, sahneler ve vektör türleri dahil. S² hareketli örnekleri de kapsadığı için tek başına durağan duvarın hatası sayılamaz.

## V3’e göre fark nereden geliyor?

| Yöntem | ΔE² | ΔS² | ΔH² | Δ2SH | ΔNet | E² / 120 | S² / 120 | H² / 120 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,0000 | 0,0000 | 0,0000 | 0,0000 | 0,0000 | 0 | 0 | 0 |
| shield | -1,6998 | -0,4313 | -0,8910 | -0,3776 | -1,2686 | 16 | 60 | 1 |
| track | -3,6559 | -3,7949 | 0,5508 | -0,4118 | 0,1390 | 6 | 6 | 109 |
| settle | -7,6033 | -4,5077 | -1,9585 | -1,1372 | -3,0957 | 0 | 0 | 0 |
| combined | -2,6108 | -2,7727 | 0,5599 | -0,3980 | 0,1619 | 6 | 6 | 118 |
| relief | -1,2826 | 1,9435 | -1,7347 | -1,4914 | -3,2261 | 34 | 120 | 0 |
| timbre | 0,8610 | 4,3866 | -1,9985 | -1,5271 | -3,5256 | 76 | 120 | 0 |
| ochre | -0,1436 | 3,2908 | -1,9869 | -1,4475 | -3,4344 | 58 | 120 | 0 |
| vellum | 1,6004 | 5,0484 | -1,8712 | -1,5768 | -3,4480 | 87 | 120 | 0 |
| agate | -0,8426 | 2,5872 | -1,7355 | -1,6944 | -3,4298 | 51 | 66 | 0 |

Δ sütunları ilgili yöntemin ham değerinden V3 değerini çıkarıyor. ΔS² ile ΔNet toplamı ΔE²’yi veriyor. Son üç sütun yöntemin ilgili ortalama kare hatasının V3’ü aştığı akış sayısı. H² karşılaştırması geçmişe duyarlılığı gösteriyor. Net etkiyi belirlemek için çapraz terim de hesaba katılmalı.

## Duvar, hareket ve açılma

| Yöntem | Son kare S² | Hareket | Duruş | Kısmi duruş | Açılma | +1 | +2 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 3,3056 | 6,0403 | 0,8459 | 2,9165 | 27,5917 | 1,8052 | 0,2247 |
| shield | 3,7478 | 4,0108 | 0,8224 | 2,8493 | 3,4432 | 1,0946 | 0,1166 |
| track | 1,4476 | 6,2493 | 0,8885 | 3,0288 | 27,0456 | 2,0874 | 0,1878 |
| settle | 0,4727 | 1,2725 | 0,2339 | 1,0397 | 3,9332 | 0,9994 | 0,0921 |
| combined | 1,9237 | 6,3041 | 0,8346 | 2,6909 | 32,4565 | 1,9562 | 0,1973 |
| relief | 7,0101 | 1,0800 | 0,1829 | 0,7507 | 0,8886 | 0,9922 | 0,2509 |
| timbre | 4,4609 | 0,6435 | 0,0496 | 0,4226 | 2,8185 | 1,1019 | 0,1267 |
| ochre | 4,1079 | 0,7795 | 0,0811 | 0,5254 | 3,1844 | 1,1415 | 0,1216 |
| vellum | 7,0101 | 0,7545 | 0,0903 | 0,3770 | 0,8886 | 0,9922 | 0,2509 |
| agate | 4,0204 | 0,7879 | 0,0775 | 0,3503 | 3,5154 | 1,3130 | 0,1669 |

İlk sayı yalnız son boş karedeki tam güncel hatadır. Burada tüm yöntemlerin H² değerleri 2,65 × 10⁻³⁴ kod² sınırının altında kaldı. Diğer sütunlar ham **net** etkiyi gösteriyor. Kısmi duruş tam beklemede kısmen örtülü kalan noktalar. Açılma ilk tamamen açık kare. +1 ve +2 ardından gelen iki kare.

## FP16 → RGB8 görüntü

| Yöntem | E² | S² | H² | 2SH (+) | 2SH (−) | 2SH | Net |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 10,2024 | 6,2684 | 2,4405 | 1,7888 | -0,2953 | 1,4935 | 3,9339 |
| shield | 8,5166 | 5,8432 | 1,5581 | 1,3547 | -0,2394 | 1,1153 | 2,6734 |
| track | 6,5462 | 2,4696 | 2,9919 | 1,3070 | -0,2224 | 1,0847 | 4,0766 |
| settle | 2,5794 | 1,7420 | 0,4854 | 0,4785 | -0,1266 | 0,3519 | 0,8373 |
| combined | 7,5165 | 3,4114 | 2,9958 | 1,4022 | -0,2930 | 1,1092 | 4,1051 |
| relief | 8,9053 | 8,1936 | 0,7140 | 0,4957 | -0,4981 | -0,0023 | 0,7117 |
| timbre | 11,0528 | 10,6354 | 0,4492 | 0,5181 | -0,5500 | -0,0319 | 0,4173 |
| ochre | 10,0051 | 9,4972 | 0,4602 | 0,5318 | -0,4841 | 0,0477 | 0,5079 |
| vellum | 11,7217 | 11,2199 | 0,5750 | 0,5481 | -0,6213 | -0,0732 | 0,5018 |
| agate | 9,3738 | 8,8764 | 0,7116 | 0,4497 | -0,6639 | -0,2142 | 0,4974 |

Görüntüler ve hedef ayrı ayrı önce FP16’ya, ardından RGB8’e yuvarlandı. İki fark bu ortak yuvarlanmış değerlerden hesaplandı.

## İşaretli hatanın kareler arası değişimi

Aynı ekran koordinatında önceki kare hatasını güncel hatadan çıkardık. Bu iki tabloda E, S ve H harfleri kendi ardışık farklarını gösteriyor. İlk ölçüm karesi için son ısınma karesi kullanıldı.

### Ham

| Yöntem | E² | S² | H² | 2SH (+) | 2SH (−) | 2SH | Net |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 10,3681 | 1,5881 | 5,4303 | 3,6115 | -0,2618 | 3,3496 | 8,7799 |
| shield | 6,6673 | 1,3651 | 3,2844 | 2,2728 | -0,2549 | 2,0178 | 5,3023 |
| track | 9,7372 | 0,6529 | 6,6650 | 2,5960 | -0,1767 | 2,4193 | 9,0843 |
| settle | 2,4083 | 0,6345 | 1,0410 | 0,8645 | -0,1317 | 0,7328 | 1,7738 |
| combined | 10,0847 | 0,8364 | 6,6953 | 2,8054 | -0,2525 | 2,5530 | 9,2482 |
| relief | 3,5055 | 1,3139 | 1,4931 | 1,0344 | -0,3358 | 0,6986 | 2,1917 |
| timbre | 4,5487 | 2,9765 | 0,9011 | 1,1551 | -0,4839 | 0,6711 | 1,5722 |
| ochre | 4,2790 | 2,5846 | 0,9310 | 1,1857 | -0,4223 | 0,7633 | 1,6944 |
| vellum | 4,5392 | 2,7323 | 1,1803 | 1,1357 | -0,5090 | 0,6267 | 1,8069 |
| agate | 4,3770 | 2,3850 | 1,4296 | 1,1281 | -0,5657 | 0,5624 | 1,9920 |

### FP16 → RGB8

| Yöntem | E² | S² | H² | 2SH (+) | 2SH (−) | 2SH | Net |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 10,4403 | 1,6577 | 5,4673 | 3,6124 | -0,2971 | 3,3153 | 8,7826 |
| shield | 6,7329 | 1,4122 | 3,3368 | 2,2673 | -0,2834 | 1,9839 | 5,3208 |
| track | 9,7913 | 0,7000 | 6,6951 | 2,6029 | -0,2067 | 2,3961 | 9,0912 |
| settle | 2,4698 | 0,6871 | 1,0852 | 0,8571 | -0,1595 | 0,6976 | 1,7827 |
| combined | 10,1257 | 0,8821 | 6,7096 | 2,8108 | -0,2767 | 2,5341 | 9,2437 |
| relief | 3,5688 | 1,3563 | 1,5467 | 1,0288 | -0,3630 | 0,6658 | 2,2125 |
| timbre | 4,6196 | 3,0333 | 0,9528 | 1,1553 | -0,5217 | 0,6336 | 1,5864 |
| ochre | 4,3510 | 2,6549 | 0,9830 | 1,1767 | -0,4637 | 0,7130 | 1,6960 |
| vellum | 4,5945 | 2,7749 | 1,2324 | 1,1315 | -0,5443 | 0,5872 | 1,8196 |
| agate | 4,4436 | 2,4418 | 1,4801 | 1,1252 | -0,6035 | 0,5217 | 2,0018 |

## Ortalama mutlak hata

| Yöntem | Ham E | Ham S | Ham H | RGB8 E | RGB8 S | RGB8 H |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,1318 | 1,8924 | 0,3251 | 2,1292 | 1,8897 | 0,3254 |
| shield | 2,0257 | 1,8596 | 0,2363 | 2,0225 | 1,8563 | 0,2372 |
| track | 1,4504 | 1,1618 | 0,3614 | 1,4547 | 1,1664 | 0,3613 |
| settle | 0,9632 | 0,8551 | 0,1617 | 0,9701 | 0,8624 | 0,1614 |
| combined | 1,7062 | 1,4328 | 0,3601 | 1,7071 | 1,4344 | 0,3583 |
| relief | 2,4574 | 2,4112 | 0,1750 | 2,4653 | 2,4193 | 0,1758 |
| timbre | 2,4341 | 2,4087 | 0,1492 | 2,4369 | 2,4112 | 0,1497 |
| ochre | 2,3199 | 2,2868 | 0,1500 | 2,3161 | 2,2817 | 0,1503 |
| vellum | 2,6973 | 2,6690 | 0,1641 | 2,6977 | 2,6688 | 0,1643 |
| agate | 2,2215 | 2,1890 | 0,1767 | 2,2295 | 2,1969 | 0,1770 |

Birim 8 bit kodu. Olağan E sütunu [önceki ölçümün](UNSEEN.md) RGB sonucuyla karşılaştırılabilir. Mutlak değerler toplanarak kare hata denkliği elde edilemez.

## Doğrulama ve kapsam

[Betik](synced.py) altışar kareye kadar aynı fazdaki girdileri birlikte değerlendiriyor. Ölçülen merkezlerin en yakın düşey sınıra uzaklığı en az dört piksel. Görüntü formüllerinin komşuluğu bir pikseli geçmiyor. Her akış ve fazda bir kare bağımsız olarak yeniden hesaplandı ve ölçüm alanında birebir eşleşti. Ana akışta her karenin hedefi ayrıca hesaplandı. Her akışın FP16 → RGB8 görüntü ve değişim ortalamaları bütün akış, duruş ve ilk açılma için eski kayıtla denetlendi. Eşitlikteki en büyük mutlak sayısal fark yaklaşık 1,3643 × 10⁻¹² kod² oldu.

Tek CPU iş parçacığıyla tekrar 94 saniye sürdü. Bu karşı deney ikinci güncel katkının sağlanabildiğini varsayıyor. Ek ağ geçişleri tanı içindir. Ürün uygulanabilirliği veya performans kazancı göstermez. Koşullar, eski kanıtlar ve kabul eşikleri değişmedi.

`odak` dizininde aşağıdaki komut [yeni tanı kaydını](evidence/synced.json) üretir. Kayıtta `raw` veya `fp16_rgb8` altında `rgb` görüntüyü, `delta` ardışık hatanın değişimini belirtir. `cases` akış başına sonuçları, `groups` gözlem ağırlıklı toplulaştırmaları saklar.

```sh
python3 -B synced.py
```

Kayıt SHA-256 özeti `45b4532170397437e8a82f9e2ca3e3a0247471a9d73980e9c7c13eeac4a780c2`.
