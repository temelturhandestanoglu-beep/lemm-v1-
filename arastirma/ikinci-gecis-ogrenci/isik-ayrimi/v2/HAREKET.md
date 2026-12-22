# Hareket verisinin etkisi

İlk iki kare aynı görüntüye gelen iki geçmişte izleniyor. Tespit tabloları 3–9 karelerinin piksel toplamlarını kullanıyor. Doğru payı, işaretlerin kaçının açılmış yüzey olduğu. Yakalama, gerçek açılmaların ne kadarının bulunduğu. Yanlış alarm, hiç açılmayan veya o anda açılmayan piksellerin yanlış işaretlenme oranı. Yüzdeler 0–100 aralığında.

## 60–67 ana sınav

| Yöntem | Hareket | Doğru % | Yakalama % | Yanlış alarm % | Yanlış piksel | Işık hatası |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Komsu | exact | 100,000 | 100,000 | 0,000 | 0 | 0 |
| V2 | exact | 100,000 | 100,000 | 0,000 | 0 | 0 |
| Komsu | noise | 14,701 | 68,117 | 10,613 | 379316 | 426 |
| V2 | noise | 96,963 | 86,764 | 0,073 | 2608 | 0 |
| Komsu | half | 78,533 | 77,494 | 0,569 | 20329 | 0 |
| V2 | half | 79,497 | 69,649 | 0,482 | 17239 | 0 |

## 80–87 ek hareket sınavı

| Yöntem | Hareket | Doğru % | Yakalama % | Yanlış alarm % | Yanlış piksel | Işık hatası |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Komsu | exact | 100,000 | 92,439 | 0,000 | 0 | 0 |
| V2 | exact | 100,000 | 92,210 | 0,000 | 0 | 0 |
| Recover | exact | 100,000 | 92,439 | 0,000 | 0 | 0 |
| Komsu | noise | 11,937 | 55,420 | 13,267 | 471606 | 2726 |
| V2 | noise | 81,818 | 45,430 | 0,328 | 11645 | 0 |
| Recover | noise | 95,111 | 58,446 | 0,097 | 3465 | 0 |
| Komsu | half | 55,878 | 39,655 | 1,016 | 36117 | 0 |
| V2 | half | 62,022 | 27,460 | 0,546 | 19395 | 0 |
| Recover | half | 63,103 | 36,426 | 0,691 | 24567 | 0 |

Exact ideal, noise ±0,75 piksel, half yarım çözünürlüklü hareketi gösterir. V2 sabit Komşu 2, Recover ayrı renk destekli onarım. Recover geliştirmesinde 60–67 kullanıldı. Bağımsız hareket sonucu için 80–87 esas alınır.

## Hatalı hareket shader ve ağa verildiğinde

### 60 gürültü

| Yöntem | Eski renk % | Ters % | Şiddet | Tam kare | Kenar | Nesnesiz değişen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Sade | 0,278 | 3,241 | 0,424 | 2,500 | 2,231 | 0 |
| Komsu | 0,000 | 5,278 | 0,373 | 2,527 | 2,665 | 84191 |
| Motion | 0,000 | 8,426 | 0,473 | 2,516 | 2,545 | 0 |
| V2 | 0,000 | 8,889 | 0,478 | 2,517 | 2,596 | 0 |
| Recover | 0,000 | 12,315 | 0,527 | 2,526 | 2,272 | 0 |
| Extra | 0,000 | 0,000 | 0,111 | 2,791 | 3,326 | — |

### 61 gürültü

| Yöntem | Eski renk % | Ters % | Şiddet | Tam kare | Kenar | Nesnesiz değişen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Sade | 27,614 | 6,922 | 1,383 | 3,324 | 6,743 | 0 |
| Komsu | 21,355 | 4,602 | 1,010 | 3,646 | 8,863 | 190826 |
| Motion | 27,614 | 6,922 | 1,379 | 3,325 | 6,764 | 0 |
| V2 | 27,614 | 6,811 | 1,378 | 3,325 | 6,760 | 0 |
| Recover | 22,791 | 4,823 | 1,071 | 3,480 | 8,853 | 0 |
| Extra | 25,847 | 0,000 | 0,920 | 5,434 | 11,568 | — |

### 64 yarım çözünürlük

| Yöntem | Eski renk % | Ters % | Şiddet | Tam kare | Kenar | Nesnesiz değişen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Sade | 8,080 | 1,758 | 0,761 | 1,971 | 1,487 | 0 |
| Komsu | 7,310 | 1,806 | 0,679 | 1,962 | 1,599 | 0 |
| Motion | 7,466 | 1,794 | 0,695 | 1,965 | 1,548 | 0 |
| V2 | 7,864 | 1,782 | 0,729 | 1,977 | 1,496 | 0 |
| Recover | 6,985 | 1,879 | 0,677 | 1,965 | 1,473 | 0 |
| Extra | 2,384 | 0,024 | 0,111 | 2,311 | 1,035 | — |

### 65 yarım çözünürlük

| Yöntem | Eski renk % | Ters % | Şiddet | Tam kare | Kenar | Nesnesiz değişen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Sade | 17,183 | 0,161 | 0,885 | 4,004 | 2,661 | 0 |
| Komsu | 13,259 | 4,845 | 1,144 | 4,091 | 4,197 | 0 |
| Motion | 13,388 | 4,845 | 1,148 | 4,091 | 4,188 | 0 |
| V2 | 9,650 | 4,054 | 0,904 | 4,044 | 3,630 | 0 |
| Recover | 9,674 | 4,070 | 0,904 | 4,044 | 3,636 | 0 |
| Extra | 6,024 | 0,000 | 0,418 | 4,646 | 4,465 | — |

Nesnesiz değişen sütununda Sade çıktısına göre iki sıranın yedi ölçüm karesindeki toplam değişmiş piksel sayısı var. Motion yalnız hareket tespitini değiştirir. Recover ve V2 aynı ekran düzeltmesiyle farklı konum işaretleri kullanır. Bozuk giriş iki yöntemde de ağdan önce düzeltilmez.

## Sahne etkisi

| Çıkarılan | Eski renk | Şiddet | Tam kare | Renk | Oynama | Kenar |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Yok | -21,539 | -25,552 | -1,689 | -2,151 | -1,174 | -10,820 |
| 60 | -21,539 | -26,059 | -1,707 | -2,155 | -1,180 | -10,860 |
| 61 | -19,230 | -25,310 | -1,787 | -2,155 | -1,237 | -14,484 |
| 62 | -25,991 | -22,103 | -1,551 | -1,930 | -1,020 | -9,076 |
| 63 | -20,841 | -25,625 | -1,702 | -2,154 | -1,197 | -11,557 |
| 64 | -20,891 | -25,722 | -1,699 | -2,158 | -1,183 | -10,850 |
| 65 | -18,490 | -25,988 | -1,742 | -2,166 | -1,209 | -11,384 |
| 66 | -25,079 | -26,709 | -1,247 | -2,997 | -1,087 | 2,244 |
| 67 | -21,347 | -25,784 | -1,709 | -2,154 | -1,188 | -10,907 |
| 62+66 | -34,042 | -15,732 | 2,994 | 0,502 | 3,046 | 46,311 |

Değerler Komşu 2 için Sade’ye göre yüzde değişim. İlk iki sütun 1–2. kareleri kapsar. Negatif değer iyileşmedir. İki doygun sahneyi dışarıda bırakmak sonradan yapılmış duyarlılık incelemesidir. Ana sınavın puanları değişmemiştir.
