# Yerleşme · İlk iki açık yaştan sonra hata ne kadar hızlı sönüyor?

## Ölçüm öncesi kayıt

Aynı x, y görüntü adresini ilk açık yaştan altıncı yaşa izle. Olaylı RGB8 ile aynı yöntemin olaysız eşi arasındaki işaretli fark e olsun. Nesneyi izleme, elips ayrıldıktan sonra açığa çıkan sabit yüzeyi izle. İki ağın düz 30, düz 60, dokulu 30 ve ışık koşullarında V3, Aspen, Plum, Fresh, Balance ve Variance ayrı tutulacak. Önceden ölçülmüş bu altı yöntemin eşlerini, yöntem sırasını, şekillerini ve önceki hata toplamlarını doğrula. Yeni bir yöntem çalıştırma.

1. Her yaşta işaretli kanal toplamlarını, izi, kare hatayı ve sıfırdan farklı piksel sayısını say. Yaşlar arasında aynı işaretle sönme, sıfırlanma, sıfırdan çıkma, büyüme, işaret dönüşü ve sabit kalma ayrı. Dönüşte eski işaretin sıfıra kadar olan yolu ve yeni işaretin başlangıcını ayır. U ve V ardışık hatalar, d sıfıra doğru atılan kod, a sıfırdan uzaklaşan kod iken (V−U)² = d² + a² + 2da. Karışık terim yalnız dönüşte oluşur. Doğrudan sönmenin payı için işaret değiştirmeyen küçülme ve sıfırlanmanın toplam kare maliyetini kullan. Erken, geç ve diğer durumlarda, özellikle erken→geç adımında bunu ayır.
2. Olaysız eşin üç kanalı adım boyunca aynı kalmışsa görüntü çıkışının RGB adımını ve R−G, B−G renk adımını ölç. Her iki ölçüde en büyük mutlak bileşenin bir kodu aşmasını say. Altı yaşın tamamında eş donuksa sıfıra ulaşma, yeniden belirme ve altıncı yaşta kalan RGB ve renk farklarını ayrıca say. Tek tek piksel tanıklarında adresi, kareyi, yaşı, eş dizisini, işaretli hatayı ve koşulları sakla.
3. Başlangıç yaşını 1, 2 ve karşılaştırma için 3, 4, 5 al. Önceki gerçek gözlemleri sabit bırak. Başlangıçtan sonraki gerçek zamansal kare hata toplamını, sonraki yaşta hemen sıfırlanma ve altıncı yaşa doğrusal sönme ile karşılaştır. Doğrusal diziyi her kanalda en yakın tamsayıya, eşitlikte mutlak değeri büyük olana yuvarla. Sabit başlangıç ile sıfır son arasında en düşük kare toplamı ardışık tamsayı adımlarının en fazla bir kod farklı olmasıyla elde edilir. Başlangıçtaki mutlak değer L, kalan adım sayısı d ve L = dq + r ise alt sınır (d−r)q² + r(q+1)². Eşin değişmesi RGB8 aralığını ihlal ettirirse bunu ayrıca say. Her varsayımın iz maliyetini de hesapla.
4. Gerçek son hata sıfır olmayabilir. Gerçek son değere kadar tamsayı alt sınırını da kaydet. Böylece gerçekte varılan son noktaya göre fazladan hareket ile sıfıra varma zorunluluğunun maliyetini karıştırma. Altıncı yaşta gerçekten sıfırlanan piksel alt kümesini ayrı göster. Bu karşılaştırmalar gözlem sonrası hesap, çalışma anında olaysız eşi bilmek mümkün değil. Önceki başarı ölçülerini, eşikleri ya da adayları değiştirme.

<!-- ÖN KAYIT SONU -->

## Sonuç · İlk açık yaştaki hata hangi sınırı koyuyor?

**Düz 60’ta Variance’ın ilk yaş çıktısını sabit tutup altıncı yaşta olaysız eşe tam dönmek, iki ağda da V3’ün gerçek zamansal kare hata toplamından daha pahalı.** İlk ağda gereken en az 4.347 kod², V3’ün ödediği 1.366 kod². İkinci ağda gereken en az 4.163 kod², V3’ün ödediği 2.967 kod². V3 altıncı yaşta ilk ağda 4.746 merkezin 2.548’inde, ikinci ağda 173’ünde hâlâ olaysız eşinden farklı. Variance ikisinde de sıfıra ulaşmış durumda.

İlk iki yaşı da korursak yalnız 1→2 geçişi 3.792 ve 3.814 kod² tutuyor. Kalan dört adım için en düşük gider 1.425 ve 2.517 kod², ikisi de gerçekte elde edilmiş. **Sonraki yaşları tek başına değiştirerek bu kaybı kapatmak mümkün değil.** İlk iki yaş sabitse ilk adımın maliyeti son yaşta hata bırakılsa da değişmez. İlk yaş tek başına sabitken hesaplanan 4.347 ve 4.163 kod² sınırları ise altıncı yaşta tam eşleşme şartına bağlıdır.

### Sönme ile başka hareketleri ayırma

[Önceki ölçümlerdeki](WEIGHTSTATS.md) beş adımın kare hata toplamı, zamansal RMS’nin karesi × 15 × merkez sayısıdır. Bu toplamın ne kadarının işaret dönüşü olmadan küçülme veya sıfırlanmadan geldiği aşağıda. Her sütun ayrı yöntemi gösterir. Payın yüksekliği tek başına bir başarı ölçüsü değildir.

| Ağ ve koşul | V3 | Aspen | Plum | Fresh | Balance | Variance |
|---|---:|---:|---:|---:|---:|---:|
| base düz 30 | %28,42 | %62,85 | %69,09 | %70,64 | %88,35 | %88,39 |
| base düz 60 | %15,30 | %61,62 | %83,93 | %76,42 | %91,57 | %91,66 |
| base doku 30 | %79,06 | %88,39 | %89,14 | %84,36 | %92,98 | %92,82 |
| base ışık | %91,49 | %93,43 | %94,28 | %88,90 | %99,10 | %99,29 |
| alt düz 30 | %82,03 | %75,90 | %83,32 | %72,88 | %93,59 | %96,69 |
| alt düz 60 | %87,66 | %81,35 | %93,58 | %75,96 | %83,13 | %83,24 |
| alt doku 30 | %64,18 | %76,38 | %78,22 | %70,96 | %84,18 | %81,66 |
| alt ışık | %93,16 | %94,13 | %94,85 | %89,44 | %99,04 | %96,57 |

### Variance’ın zamansal kare hata toplamı · kod²

Toplamın sağındaki dört bileşen ayrık maliyet terimleridir. Sönme aynı işaretle küçülme veya sıfırlanmadır. Uzaklaşma, sıfırdan çıkışı, büyümeyi ve işaret dönüşünün sıfırdan sonraki kısmını kapsar. Çapraz terim işaret dönüşünde 2da, dönüşte sönme terimi sıfıra kadarki d²’dir.

| Ağ ve koşul | Toplam | Sönme | Uzaklaşma | Çapraz | Dönüşte sönme |
|---|---:|---:|---:|---:|---:|
| base düz 30 | 12.406 | 10.966 | 1.440 | 0 | 0 |
| base düz 60 | 5.217 | 4.782 | 435 | 0 | 0 |
| base doku 30 | 25.965 | 24.102 | 1.534 | 198 | 131 |
| base ışık | 579.906 | 575.798 | 1.733 | 1.450 | 925 |
| alt düz 30 | 8.094 | 7.826 | 241 | 18 | 9 |
| alt düz 60 | 6.331 | 5.270 | 1.061 | 0 | 0 |
| alt doku 30 | 58.066 | 47.416 | 5.170 | 3.084 | 2.396 |
| alt ışık | 416.065 | 401.783 | 4.624 | 5.082 | 4.576 |

Düz 60’ta Variance’ın iki ağda da yön değiştiren kanalı yok. İlk ağdaki 435 ve ikinci ağdaki 1.061 uzaklaşma kod²’si daha önce sıfır olan bileşenlerin birer kod değişmesinden geliyor. Bu yeni hataların sonraki sönmesi de zamansal maliyet. Örneğin ilk ağda 4.347 zorunlu gider + 435 yeni hata + 435 yeni hatanın sönmesi = 5.217 kod². İkinci ağda 4.163 zorunlu gidere ek 2.168 kod² var. Bunun 2.122’si yeni hatalar ve sönmeleri. Kalan 46 kod², iki kodluk sıçramaların iki tek kodluk adıma bölünmemesinden kaynaklanıyor.

### Düz 60’ta Variance · toplam / sönme

Z ve P, [erken koşulda](EARLYCONTRAST.md) merkez güveninin sıfır ve pozitif olduğu durumlar. W geçerli [duvar koşulu](WALLCONTRAST.md). Diğer yerlerde sıfır ve pozitif güven kayıtta T ve O. V3 ve Aspen’de bu işaretler eşlenmiş adresleri tarif eder.

| Ağ | Z→P | P→P | Z→W | P→W | W→W |
|---|---:|---:|---:|---:|---:|
| base | 3.473 / 3.076 | 347 / 347 | 319 / 281 | 1.005 / 1.005 | 73 / 73 |
| alt | 3.527 / 2.486 | 747 / 747 | 287 / 267 | 1.670 / 1.670 | 100 / 100 |

İlk ağda 397, ikinci ağda 1.041 yeni kanal hatası Z→P’de oluştu. Her ikisinde de erken koşul hâlâ açık. Sadece erken koşuldan çıkıştaki geçişi incelemek en büyük uzaklaşma grubunu kaçırıyor.

## Hemen veya kademeli sıfırlama

Her başlangıç yaşında o yaşın ölçülen hatası korunur. **Gerçek / hemen / doğrusal** yalnız başlangıçtan sonraki hareket toplamlarıdır. Birim kod². Hemen seçeneği sonraki yaşta sıfıra gider. Doğrusal seçenek altıncı yaşta sıfıra varan tamsayı dizileri arasındaki en düşük gideri verir. İki adımın büyüklükleri en az iki kod farklıysa büyükten küçüğe bir kod aktarmak kare toplamını düşürür. En düşük giderde adımlar q veya q+1 olur. Aynı yönde en yakın tamsayıya yuvarlanmış doğrusal yol bu koşulu sağlar. Her yöntemde, her başlangıçta ve her eşte üretilen yol RGB8 aralığında kaldı.

Başlangıç 1’de beş, 2’de dört adım var. Gerçek son hata sıfır değilse gerçek gider sıfır hedefi için hesaplanan en düşük giderden küçük olabilir. Son sütun gerçek altıncı yaş değeri korunursa birinci yaştan itibaren gereken en düşük giderdir.

| Ağ ve koşul | Yöntem | Başlangıç 1 | Başlangıç 2 | Gerçek uçlar |
|---|---|---:|---:|---:|
| base düz 30 | V3 | 6.312 / 2.444 / 2.444 | 5.471 / 2.373 / 2.373 | 4.024 |
| base düz 30 | Aspen | 7.341 / 2.166 / 2.166 | 4.755 / 2.152 / 2.152 | 1.923 |
| base düz 30 | Plum | 5.937 / 2.700 / 2.700 | 4.315 / 2.058 / 2.058 | 2.301 |
| base düz 30 | Fresh | 7.383 / 3.480 / 3.480 | 4.401 / 1.072 / 1.072 | 3.139 |
| base düz 30 | Balance | 12.538 / 9.616 / 9.616 | 3.826 / 3.826 / 3.826 | 9.616 |
| base düz 30 | Variance | 12.406 / 9.526 / 9.526 | 3.746 / 3.746 / 3.746 | 9.526 |
| base düz 60 | V3 | 1.366 / 1.600 / 1.600 | 1.019 / 1.853 / 1.853 | 1.046 |
| base düz 60 | Aspen | 2.720 / 724 / 714 | 1.603 / 1.033 / 1.033 | 622 |
| base düz 60 | Plum | 1.954 / 1.598 / 1.598 | 1.335 / 1.463 / 1.463 | 1.330 |
| base düz 60 | Fresh | 3.868 / 2.316 / 2.316 | 1.282 / 718 / 718 | 2.168 |
| base düz 60 | Balance | 5.350 / 4.448 / 4.448 | 1.461 / 1.461 / 1.461 | 4.448 |
| base düz 60 | Variance | 5.217 / 4.347 / 4.347 | 1.425 / 1.425 / 1.425 | 4.347 |
| base doku 30 | V3 | 62.316 / 118.244 / 48.312 | 35.553 / 71.005 / 36.389 | 40.534 |
| base doku 30 | Aspen | 57.437 / 85.389 / 39.925 | 23.745 / 37.989 / 24.191 | 35.569 |
| base doku 30 | Plum | 56.771 / 83.971 / 39.509 | 22.758 / 35.514 / 23.364 | 34.937 |
| base doku 30 | Fresh | 37.851 / 46.101 / 27.871 | 16.662 / 20.208 / 16.494 | 23.825 |
| base doku 30 | Balance | 27.929 / 28.453 / 19.343 | 7.626 / 7.340 / 6.970 | 19.369 |
| base doku 30 | Variance | 25.965 / 26.646 / 19.410 | 7.975 / 7.514 / 7.130 | 19.405 |
| base ışık | V3 | 2.066.221 / 2.901.710 / 769.336 | 200.860 / 362.805 / 186.379 | 695.605 |
| base ışık | Aspen | 953.607 / 1.132.298 / 395.340 | 76.637 / 95.092 / 73.036 | 385.703 |
| base ışık | Plum | 894.228 / 1.061.585 / 376.819 | 64.790 / 78.875 / 63.737 | 367.656 |
| base ışık | Fresh | 681.502 / 737.835 / 311.461 | 64.790 / 78.875 / 63.737 | 305.484 |
| base ışık | Balance | 552.352 / 550.577 / 265.757 | 1.972 / 1.883 / 1.883 | 265.844 |
| base ışık | Variance | 579.906 / 580.408 / 275.142 | 3.573 / 2.277 / 2.277 | 275.232 |
| alt düz 30 | V3 | 10.734 / 7.684 / 7.346 | 6.734 / 3.492 / 3.492 | 7.516 |
| alt düz 30 | Aspen | 5.975 / 4.035 / 4.031 | 2.972 / 2.742 / 2.742 | 3.615 |
| alt düz 30 | Plum | 9.656 / 6.679 / 6.629 | 5.447 / 3.120 / 3.120 | 6.488 |
| alt düz 30 | Fresh | 11.342 / 5.609 / 5.073 | 6.025 / 1.888 / 1.888 | 5.010 |
| alt düz 30 | Balance | 8.639 / 9.201 / 7.921 | 2.353 / 2.353 / 2.353 | 7.921 |
| alt düz 30 | Variance | 8.094 / 8.742 / 7.496 | 2.183 / 2.107 / 2.107 | 7.496 |
| alt düz 60 | V3 | 2.967 / 2.408 / 2.342 | 1.400 / 929 / 929 | 2.341 |
| alt düz 60 | Aspen | 1.866 / 1.395 / 1.395 | 1.126 / 1.185 / 1.185 | 1.170 |
| alt düz 60 | Plum | 4.768 / 4.172 / 4.044 | 2.582 / 2.400 / 2.400 | 4.048 |
| alt düz 60 | Fresh | 6.355 / 3.313 / 3.191 | 2.998 / 1.074 / 1.074 | 3.191 |
| alt düz 60 | Balance | 6.623 / 5.233 / 4.393 | 2.644 / 2.644 / 2.644 | 4.393 |
| alt düz 60 | Variance | 6.331 / 4.963 / 4.163 | 2.517 / 2.517 / 2.517 | 4.163 |
| alt doku 30 | V3 | 72.343 / 81.193 / 38.243 | 45.819 / 49.219 / 29.319 | 36.419 |
| alt doku 30 | Aspen | 60.642 / 66.475 / 32.513 | 30.712 / 31.685 / 20.857 | 30.590 |
| alt doku 30 | Plum | 60.611 / 69.952 / 33.488 | 30.219 / 32.792 / 21.122 | 30.811 |
| alt doku 30 | Fresh | 57.172 / 55.985 / 27.027 | 30.462 / 27.937 / 17.901 | 25.342 |
| alt doku 30 | Balance | 73.924 / 85.680 / 30.970 | 26.762 / 26.136 / 12.482 | 31.010 |
| alt doku 30 | Variance | 58.066 / 61.714 / 25.890 | 29.124 / 25.834 / 13.076 | 25.894 |
| alt ışık | V3 | 1.368.978 / 1.872.047 / 535.089 | 161.377 / 243.654 / 145.112 | 479.464 |
| alt ışık | Aspen | 604.539 / 661.220 / 281.028 | 43.259 / 53.564 / 50.068 | 276.283 |
| alt ışık | Plum | 566.300 / 616.494 / 266.462 | 41.804 / 51.072 / 48.754 | 261.056 |
| alt ışık | Fresh | 533.941 / 526.621 / 237.523 | 41.804 / 51.072 / 48.754 | 235.135 |
| alt ışık | Balance | 342.617 / 340.972 / 187.534 | 2.087 / 2.440 / 2.440 | 187.357 |
| alt ışık | Variance | 416.065 / 409.566 / 209.026 | 11.399 / 8.868 / 8.848 | 208.791 |

Kademeli sönme iz bırakabilir. Düz 60’ta Variance’ın ilk yaştan sonraki gerçek mutlak hata toplamı ilk ağda 1.425, ikinci ağda 2.519 kanal kodu. Yuvarlanmış doğrusal örnek 8.694 ve 8.326 kod bırakır. Bu örneğin iz maliyeti aynı kare toplamını sağlayan bütün yollar için zorunlu değildir. Bir kodluk hatanın hangi adımda sıfırlandığı kare toplamını değiştirmez. İlk ağda hemen sıfırlamak ve doğrusal sıfırlamak bu yüzden aynı zamansal maliyeti verir.

İlk ağın ışık koşulunda Variance’ın gerçek gideri 579.906, doğrusal örneğin gideri 275.142 kod². Buna karşılık ilk yaştan sonra kalan iz 6.624 koddan 545.476 koda çıkar. Yalnız zamansal gideri küçültmek ilk açık yaşta ortaya çıkan hatanın kalıcılığını gözden kaçırabilir.

## Olaysız eş sabitken kalan olaylar

Her hücre ardışık iki yaşta olaysız eşin üç kanalı da sabitken **RGB adımı / renk farkı adımı** sayılarını gösterir. Her iki sayımda da herhangi bir bileşenin değişimi bir kodu aşarsa piksel-adım bir kez sayılır. Renk farkında R−G ve B−G kullanılır. İki sayım kesişebilir. Aynı görüntü adresindeki sıfıra dönüş de görünür bir renk adımı olabilir.

| Ağ ve koşul | V3 | Aspen | Plum | Fresh | Balance | Variance |
|---|---:|---:|---:|---:|---:|---:|
| base düz 30 | 0 / 0 | 0 / 183 | 0 / 4 | 0 / 300 | 0 / 1.091 | 0 / 1.031 |
| base düz 60 | 0 / 0 | 5 / 5 | 0 / 0 | 0 / 560 | 0 / 697 | 0 / 659 |
| base doku 30 | 2.260 / 1.894 | 2.785 / 1.884 | 2.885 / 1.546 | 1.412 / 1.048 | 948 / 1.117 | 974 / 1.049 |
| base ışık | 82.174 / 70.386 | 58.843 / 50.660 | 56.781 / 46.281 | 57.976 / 48.161 | 48.929 / 38.060 | 52.809 / 41.371 |
| alt düz 30 | 24 / 89 | 0 / 294 | 25 / 206 | 181 / 314 | 120 / 120 | 58 / 58 |
| alt düz 60 | 33 / 235 | 0 / 99 | 54 / 34 | 61 / 113 | 4 / 4 | 23 / 23 |
| alt doku 30 | 4.648 / 6.735 | 4.735 / 5.939 | 4.405 / 4.892 | 4.781 / 5.477 | 6.707 / 7.383 | 5.557 / 6.301 |
| alt ışık | 77.489 / 84.918 | 55.070 / 60.454 | 52.300 / 55.171 | 54.312 / 56.679 | 37.566 / 41.362 | 46.296 / 49.531 |

Tüm altı yaşta eşin sabit olduğu alt kümede altıncı yaşa kalan RGB hatalı piksel sayısı / bir kodu aşan renk farkı taşıyan piksel sayısı aşağıda. Alt küme her yöntemin kendi eşine göre belirlenir. Tam örnek sayıları `history.frozen.n` alanındadır.

| Ağ ve koşul | V3 | Aspen | Plum | Fresh | Balance | Variance |
|---|---:|---:|---:|---:|---:|---:|
| base düz 30 | 5.164 / 0 | 279 / 0 | 433 / 0 | 433 / 0 | 0 / 0 | 0 / 0 |
| base düz 60 | 2.548 / 0 | 92 / 0 | 272 / 0 | 272 / 0 | 0 / 0 | 0 / 0 |
| base doku 30 | 9.052 / 567 | 3.905 / 0 | 3.877 / 0 | 3.877 / 0 | 126 / 0 | 129 / 0 |
| base ışık | 28.563 / 1.290 | 10.274 / 0 | 9.594 / 0 | 9.594 / 0 | 225 / 0 | 228 / 0 |
| alt düz 30 | 464 / 3 | 848 / 0 | 245 / 0 | 245 / 0 | 0 / 0 | 0 / 0 |
| alt düz 60 | 173 / 0 | 225 / 0 | 14 / 0 | 14 / 0 | 0 / 0 | 0 / 0 |
| alt doku 30 | 8.365 / 1.396 | 2.984 / 12 | 3.324 / 9 | 3.324 / 9 | 154 / 1 | 191 / 0 |
| alt ışık | 26.164 / 2.424 | 7.742 / 44 | 7.748 / 16 | 7.748 / 16 | 449 / 0 | 524 / 0 |

Düz 60’ta iki ağda da 4.746 merkezin tamamında eş altı yaş boyunca sabitti. İlk ağda Variance tek kanalda bir kodu aşan RGB adımı üretmedi. Buna karşılık renk farkı 659 kez bir kodu aştı. V3’te iki sayı da sıfırdı. İkinci ağda Variance 23 RGB ve 23 renk adımı, V3 ise 33 RGB ve 235 renk adımı verdi. Bu iki sayım, genel zamansal RMS ile aynı sonuca varmak zorunda değil.

### Piksel tanıkları

- İlk ağ, düz 60, (46, 64). Sabit eş (21, 19, 7). Variance hatası ilk açık yaşta (+1, −1, +1), ikinci yaşta (0, 0, 0). Kare 2’ye geçerken üç tek kodluk sönme, R−G ve B−G’de ikişer kod değişim üretti.
- İkinci ağ, düz 60, (64, 64). Sabit eş (3, 23, 16). Variance ilk yaştaki (−2, 0, 0) hatasını kare 4’te tek adımda sıfırladı. Maliyeti 4 kod². Aynı hatayı iki tek kodluk adımda sıfırlamak 2 kod² tutar ve bir yaş daha hata bırakır.
- İkinci ağ, dokulu 30, (106, 67). Sabit eş (9, 50, 46). İlk üç yaşta Variance hatası (−3, 0, 0), (+2, 0, +1), (−1, 0, 0). İlk kırmızı dönüşünün gideri 25 kod². Bunun 9’u eski hatadan sıfıra, 4’ü yeni hataya ve 12’si işaret dönüşünün çapraz terimine aittir.

## Kapsam ve doğrulama

384 × 216, güç 3,00. Her ağda düz 30 ve dokulu 30 için 11.172’şer, düz 60 için 4.746, ışık için 77.044 merkez var. İlk yaş, açılma veya ışık eşitlenmesinden sonraki ilk seçilen karedir. İlk yaş öncesi adım bu ölçümde yoktur. Kare, x ve y sıfırdan, açık yaş birden başlar.

[Yeni hesap](settlement.py), [Orchard](ORCHARDSURFACE.md), [Fresh](EARLYCONTRAST.md), [Balance](CENTERSTATS.md) ve [Variance](WEIGHTSTATS.md) ham kayıtlarını okur. Yeni Vulkan karesi veya eğitim örneği yok. Eski Plum dizilerinin tamamı, seçilen RGB8 dizilerinin SHA-256 özetleri, yöntem sırası, yaş başına hata ve geçiş toplamları kontrol edildi. Olaysız eşler Fresh, Balance ve Variance için Plum ile aynı kaldı. Süre, gerçek oyun performansı ve yeni bir yöntemin başarı kararı bu çalışmanın dışında.

[Veride](evidence/settlement.json) `ages` ve `signed` yaş ölçülerini, `steps` kanal adımlarını, `levels` ve `paths` koşul ayrımlarını, `history` olaysız eşin sabitliğini ve yeniden ortaya çıkan hataları verir. `heldColor1` iki görüntü de değişmezken kalan bir kod üzeri renk farkı. `scenarios` beş başlangıç yaşını, gerçek sonu sıfır olan alt kümeyi, maliyetleri ve izleri ayrı tutar. `witnesses` gerçek adres ve hata dizilerini içerir. Ön kayıt özeti ilk başlıktan ön kayıt sonu işaretinin sonundaki satır sonuna kadar hesaplanır.

Önceden kaydedilen verinin testi Odak dizininden çalışır. Yeniden üretmek için dört yerel yakalama dizininin hazırlanmış olması gerekir. İkinci komut kendi JSON kaydını yeniden yazar.

```bash
taskset -c 1 python3 -B test_settlement.py
taskset -c 1 python3 -B settlement.py "$orchard" "$early" "$center" "$weight"
```
