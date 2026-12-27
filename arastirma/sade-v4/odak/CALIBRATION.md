# Faz 0’da artış yönü ve stil aktarımı

**Küçük ikinci artışlarda yön güvenilmez.** N3−Q ile b arasındaki açı, iki vektör de sıfırdan farklıyken 0 < ‖b‖ ≤ 2 grubunun %42,3’ünde ve ‖b‖ > 8 grubunun %6,5’inde 90°’yi geçti. Küçük artışlarda eksensel tahmin üç stilde de RGB hatasını azalttı. Büyük artışlarda en düşük hatayı veren yöntem stile göre değişti.

## Ölçüm

Dokuz JPEG’in özetleri [sabit kaynaklarla](../koruma/pins.json) doğrulandı. Her stilde yalnız (2i+j) mod 4 = 0 konumlarındaki 32 karenin iç 108 × 108 pikseli kullanıldı. Üç stilde aynı 32 konum toplam 96 bölge ve 1.119.744 piksel ediyor. Tüm ölçüler 8 bit RGB kod ölçeğinde. X her üç geçişin giriş panelinde birebir aynı.

İlk iki gözlem a = P−X ve b = Q−P. Karşılaştırılan üç artış b, ortalama M = (a+b)/2 ve eksensel E = b × (1 + sınırla(a·(b−a)/(a·a+4), −0,5, 0,5)). E, [Flow Axial](flowmodel.py) içindeki yalın yerel tahminle aynı. [Önceki hesapla](transportfit.py) her bileşende 10⁻¹² içinde eşleşti. Ton karışımı, geçmiş ve son sınırlama uygulanmadı. a yalnız ölçüm kontrolü.

| Hedef | a | b | M | E |
| --- | ---: | ---: | ---: | ---: |
| İlk değişim N1−X | 1,422 | 4,086 | 2,192 | 5,016 |
| N1’e geri kalan N1−Q | 12,489 | 11,606 | 11,866 | 11,171 |
| Üçüncü değişim N3−Q | 5,654 | 3,934 | 4,379 | 3,876 |

Hatalar kanal başına RMSE. a ve N1−X’in yönleri tanımlı 1.070.967 örneğin 9.147’sinde ters (%0,85). b ile N3−Q için oran %24,75 (244.884 / 989.323), b ile N1−Q için %97,14 (996.482 / 1.025.785). E pozitif çarpanla yalnız b’nin boyunu değiştiriyor. N1−Q = (N1−X)−a−b olduğundan ilk geçişin hatası küçükken b ile bu hedefin ters düşmesi beklenir.

## N3−Q grupları

Her satır tek özelliğe göre ayrıldı. c, a ile b’nin kosinüsü. Eğrilik ‖b−a‖/(‖a‖+‖b‖), ışık X’in (R+2G+B)/4 değeri ve S, X’in HSV doygunluğu. Sıfır paydada eğrilik ve S sıfır. Son sütunda en düşük RGB hatasını veren yöntemler Standard, Natural, Cinematic sırasıyla yer alıyor.

| Grup | Piksel | b | M | E | Stil seçimi |
| --- | ---: | ---: | ---: | ---: | --- |
| c tanımsız | 89.673 | 1,736 | 1,735 | 1,736 | b M M |
| c ≤ 0 | 200.013 | 3,219 | 2,846 | 2,700 | E E E |
| 0 < c < 0,8 | 301.492 | 3,670 | 3,798 | 3,499 | E E E |
| c ≥ 0,8 | 528.566 | 4,547 | 5,368 | 4,645 | b b E |
| Eğrilik < 0,25 | 247.627 | 4,851 | 5,165 | 4,940 | E b E |
| 0,25 ≤ eğrilik < 0,5 | 363.674 | 4,150 | 5,107 | 4,106 | b b E |
| Eğrilik ≥ 0,5 | 508.443 | 3,210 | 3,253 | 3,024 | E E E |
| ‖b‖ = 0 | 66.492 | 1,516 | 1,723 | 1,516 | b = E |
| 0 < ‖b‖ ≤ 2 | 174.445 | 1,992 | 2,089 | 1,861 | E E E |
| 2 < ‖b‖ ≤ 8 | 553.119 | 3,078 | 3,059 | 2,909 | E E E |
| ‖b‖ > 8 | 325.688 | 5,876 | 6,862 | 5,913 | b b E |
| Işık < 26,775 | 809.955 | 2,934 | 2,810 | 2,950 | M M E |
| 26,775 ≤ ışık < 72 | 295.833 | 5,643 | 6,832 | 5,494 | E b E |
| Işık ≥ 72 | 13.956 | 8,208 | 9,520 | 7,784 | E E E |
| S < 0,25 | 18.024 | 3,124 | 3,033 | 3,121 | M E E |
| 0,25 ≤ S < 0,5 | 50.925 | 3,921 | 3,858 | 4,103 | M E E |
| S ≥ 0,5 | 1.050.795 | 3,947 | 4,422 | 3,877 | E b E |

## İki stilden üçüncüsüne

Her turda 64 bölgede her grup için RGB hata kareleri toplamı en düşük artış seçildi. Eşitlik sırası b, M, E. Dışarıda tutulan 32 bölgede bu seçim aynen kullanıldı. Beş özelliğin 432 olası kesişiminde eğitimde boş kalan gruplara iki stilin genel seçimi uygulandı. Bu durum toplam 12 pikseli etkiledi. Aşağıdaki seçimin hedefi N3−Q. Son iki sütun aynı seçimin Q üzerine eklenmesiyle elde edilen hatalar.

| Dışarıda | Sabit b | Sabit M | Sabit E | İki stilden tek seçim | Kesişim N3 | Kesişim N1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Standard | 4,456 | 4,920 | 4,473 | 4,473 | 4,288 | 11,503 |
| Natural | 3,751 | 3,986 | 3,844 | 3,844 | 3,739 | 11,744 |
| Cinematic | 3,537 | 4,174 | 3,208 | 3,537 | 3,303 | 10,291 |
| Tümü | 3,934 | 4,379 | 3,876 | 3,971 | 3,798 | 11,197 |

İki stilden tek seçim üç turda da üçüncü stilin en iyi yöntemini kaçırdı. Tek özelliğe göre seçimde N3 hatası yön için 3,897, eğrilik için 3,942, ‖b‖ için 3,939, ışık için 3,933 ve doygunluk için 3,973. Kesişimlerin toplam N3 kazancına rağmen Cinematic’te sabit E üstün. Sabit E’ye göre N1 hatası 11,171’den 11,197’ye ve N3 renk hatası 3,098’den 3,143’e çıktı. Renk hatası R−G ve B−G farklarının ortak RMSE’si.

Aynı kesişimlerde seçimin hedefi N1−Q olunca dışarıda N1 11,052 ve N3 3,787 oldu. Bu, ölçülen üç stil ve tek sahneye özgü bir aktarım denetimi. JPEG, stil ve model farklarının gürültüdeki payları ayrılamıyor. Yeni sahneye aktarım ya da tam aday performansı hakkında sonuç çıkarmıyor. Adaylar ve kabul eşikleri korunuyor.

[Ölçüm kaydı](evidence/calibration.json) her hedef ve grupta yönü tanımlı ve ters örnekleri, renk ve RGB hatalarını içerir. Dışarıda tutulan stil üzerinden sonradan hesaplanan grup alt sınırı `held_bin_min_rgb` yalnız karşılaştırma içindir. [Betik](calibration.py) Odak dizininde şu komutla çalışır.

```sh
OPENBLAS_NUM_THREADS=1 python3 -B calibration.py "$DATA"
```
