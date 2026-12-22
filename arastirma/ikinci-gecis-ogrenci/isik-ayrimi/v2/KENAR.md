# İnce kenar tanısı

Bu tanı, ana sınav açıldıktan sonra yapıldı. Tüm puanları daha önce görülen görüntülerde yeniden hesaplanan tek bir uzamsal kuraldır. Yeni sınav başarısı olarak kullanılamaz.

[Kod](edge.py) Sade ile Komşu 2 arasındaki düzeltme farkına 3×3 ağırlıklı ortalama uygular. Çevrede açılan alan desteği yarıyı geçmezse Sade korunur. Dışarıdaki piksellere düzeltme taşınmaz. Yöntem yalnızca ekran hesabında ve NumPy ile denendi.

## 60–67, aynı sekiz sahne

| Yöntem | Eski renk 1–2 | Ters renk 1–2 | Şiddet 1–2 | Tam kare | Renk | Oynama | Kenar |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Sade | 27,516 | 9,591 | 5,952 | 9,600 | 8,782 | 5,338 | 9,278 |
| Komşu 2 | 21,589 | 11,799 | 4,431 | 9,438 | 8,593 | 5,276 | 8,274 |
| Kenar koruma | 23,775 | 10,727 | 4,653 | 9,470 | 8,636 | 5,285 | 8,785 |

| Sahne | Sade kenar | V2 kenar | Koruma kenar | Sade şiddet | V2 şiddet | Koruma şiddet |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 60 | 2,443 | 2,288 | 2,912 | 0,572 | 0,664 | 0,515 |
| 61 | 3,834 | 7,405 | 3,844 | 2,492 | 1,746 | 2,274 |
| 62 | 11,273 | 9,134 | 10,789 | 22,161 | 15,620 | 16,030 |
| 63 | 4,018 | 4,652 | 4,026 | 0,318 | 0,272 | 0,239 |
| 64 | 1,340 | 1,338 | 1,332 | 0,652 | 0,566 | 0,560 |
| 65 | 2,428 | 3,396 | 2,545 | 1,099 | 1,021 | 0,997 |
| 66 | 22,725 | 19,174 | 21,272 | 19,793 | 15,058 | 16,101 |
| 67 | 0,788 | 1,250 | 0,853 | 0,528 | 0,502 | 0,505 |

## Önceki 18

| Yöntem | Eski renk 1–2 | Ters renk 1–2 | Şiddet 1–2 | Tam kare | Renk | Oynama | Kenar |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Sade | 15,079 | 5,793 | 1,932 | 4,109 | 3,311 | 1,908 | 2,096 |
| Komşu 2 | 10,760 | 7,240 | 1,654 | 4,157 | 3,304 | 1,929 | 2,193 |
| Kenar koruma | 11,002 | 7,030 | 1,665 | 4,142 | 3,297 | 1,920 | 2,130 |

## Hareket hatalı dört koşu

| Yöntem | Eski renk 1–2 | Ters renk 1–2 | Şiddet 1–2 | Tam kare | Renk | Oynama | Kenar |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Sade | 13,289 | 3,021 | 0,863 | 3,050 | 1,600 | 1,265 | 3,864 |
| Komşu 2 | 11,282 | 5,384 | 0,872 | 3,068 | 1,605 | 1,272 | 4,119 |
| Kenar koruma | 11,419 | 4,105 | 0,861 | 3,057 | 1,601 | 1,268 | 3,898 |

