# Geniş yüzey ve 4K deneyi

[Ana ölçüm raporu](README.md) · [Deneyin kaynak kodu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/dc3148bfe20efb498e0c5aecc302fe87ecb717eb/tests/fast_surface/large.py) · [Kullanılan filtre](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/dc3148bfe20efb498e0c5aecc302fe87ecb717eb/tests/fast_surface/tone.comp)

## Nasıl tekrar edilir?

[Ortamı hazırladıktan sonra](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/dc3148bfe20efb498e0c5aecc302fe87ecb717eb/tests/fast_surface/README.md) aşağıdaki komutları 2.2.1’in kaynak kökünde iki tam RenoDX SPIR-V klasörü ile çalıştırın. İlk klasör yayımlanan 2.2 ana sürümünün gölgelendiricilerini taşır. İki yolda da 2.2.1’in C++ aşaması kullanılır. Deneyler yazılımsal Vulkan üzerinde çalışır.

```bash
export VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation
export VK_LAYER_ENABLES=VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT
python3 -B tests/fast_surface/large.py ../spv-22 ../spv-aday --strict
python3 -B tests/fast_surface/large.py ../spv-22 ../spv-aday --uhd --strict
```

Altı karenin ilk üçünde iki dizinin ön plan rengi farklı. Dördüncü kareden itibaren tüm girdiler özdeş. Geçmiş sıfırlanmıyor. Gerçek ve Ekstrapolasyon eşitliği kontrol ediliyor. `--strict` 2.2.1’in son üç karedeki çıktılarını tüm kanallarda eşit olmaya zorluyor. Renk ve zamansal hata ayrıca raporlanıyor. Bu seçenek onlara sınır koymuyor.

- 384 × 256 testlerinde geniş bir cisim 12 piksel ilerliyor. Düz ve dokulu sürümlerde ilk renk farkı 105, küçük değişimde 3 seviye. Kesirli sürümde hız 11,75 piksel ve renk farkı 3 seviye.
- 3840 × 2160 sahnede yuvarlak uçlu dokulu nesnenin hareket vektörü (−23,625, 1), arka planınki (5,625, 0,375). Ortada sabit bir nişangâh var. Tek bir 4K sahne kullanıldı. Girdi dosyasının SHA-256 değeri `a8ead9bc95c5f7ba63f5c552f8042aa00be6b660c4c55958fa1ac1426e08aab4`.
- 4K ve dört küçük sahne düzeltme sürecinde de kullanıldı. Sonuca bağımsız bir saha doğrulaması anlamı verilmemeli.

## Önceki rengin etkisi

Her satırda örnek sayısı son üç karedeki RGB kanal sayısıdır. Fark toplamı, iki geçmişin kanal değerleri arasındaki mutlak farkların toplamıdır. Ekstrapolasyonda tüm satırlarda sıfır fark çıktı.

| Sahne | Güç | Örnek | Farklı kanal 2.2 | 2.2.1 | Fark toplamı 2.2 | 2.2.1 | En yüksek fark 2.2 | 2.2.1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Düz | 2,00 | 884.736 | 300.314 | 0 | 353.655 | 0 | 12 | 0 |
| Düz | 3,00 | 884.736 | 330.934 | 0 | 708.944 | 0 | 12 | 0 |
| Dokulu | 2,00 | 884.736 | 279.061 | 0 | 324.233 | 0 | 13 | 0 |
| Dokulu | 3,00 | 884.736 | 307.832 | 0 | 708.470 | 0 | 14 | 0 |
| Düşük fark | 2,00 | 884.736 | 56.628 | 0 | 57.251 | 0 | 12 | 0 |
| Düşük fark | 3,00 | 884.736 | 49.643 | 0 | 50.509 | 0 | 14 | 0 |
| Kesirli | 2,00 | 884.736 | 52.843 | 0 | 53.854 | 0 | 13 | 0 |
| Kesirli | 3,00 | 884.736 | 50.869 | 0 | 52.630 | 0 | 14 | 0 |
| 4K | 2,00 | 74.649.600 | 10.855.119 | 0 | 12.782.775 | 0 | 15 | 0 |
| 4K | 3,00 | 74.649.600 | 10.191.629 | 0 | 31.294.494 | 0 | 15 | 0 |

## Gerçek geçişe uzaklık

İlk dizideki altı karenin tümü üzerinden 0–255 ölçeğinde ortalama mutlak hata ve beş kare geçişindeki zamansal hata hesaplandı. İlk dizi ön plan rengini koruyor. İkinci dizi renk değiştiriyor. Küçük değer tercih edilir. Ortalama bir kanal seviyesinin altındaki farklar bile koyu veya tek renkli bir bölgede incelenmeye değerdir.

| Sahne | Güç | Ekstrapolasyon | 2.2 | 2.2.1 | Zamansal 2.2 | 2.2.1 |
|---|---:|---:|---:|---:|---:|---:|
| Düz | 2,00 | 2,082821 | 0,311993 | 0,431866 | 0,091832 | 0,209631 |
| Düz | 3,00 | 5,801519 | 4,878420 | 4,942636 | 0,358710 | 0,541090 |
| Dokulu | 2,00 | 2,106617 | 0,351983 | 0,405484 | 0,385636 | 0,327845 |
| Dokulu | 3,00 | 5,951106 | 4,851175 | 5,017191 | 0,979814 | 0,920853 |
| Düşük fark | 2,00 | 2,106617 | 0,351983 | 0,405484 | 0,385636 | 0,327845 |
| Düşük fark | 3,00 | 5,951106 | 4,851175 | 5,017191 | 0,979814 | 0,920853 |
| Kesirli | 2,00 | 2,107776 | 0,357921 | 0,405915 | 0,396783 | 0,327408 |
| Kesirli | 3,00 | 5,955675 | 4,849639 | 5,021743 | 0,977260 | 0,914623 |
| 4K | 2,00 | 2,290717 | 0,284502 | 0,263381 | 0,441917 | 0,272622 |
| 4K | 3,00 | 6,331808 | 5,188328 | 5,258913 | 1,020220 | 0,945717 |

## 4K ölçümünü bölgelere ayırma

Aşağıda yalnız girdilerin özdeş olduğu son üç kare var. “Sabit renk” dizisinde cismin rengi baştan beri aynı. “Renk değişimi” dizisinde ilk üç karedeki renk farklı. Zemin maskesi bir önceki karede yuvarlatılmış nesne sınırının içinde, şimdiki karede dışında kalan ekran konumlarıdır. Kodda kullanılan yarıçap koşulu önceki karede ≤ 591, şimdiki karede > 591. Bu maske hareketi izleyen diğer deneyin maskesinden farklıdır.

| Dizi | Bölge | Güç | Örnek | Uzaklık 2.2 | 2.2.1 | En büyük hata 2.2 | 2.2.1 |
|---|---|---:|---:|---:|---:|---:|---:|
| Sabit renk | Tüm ekran | 2,00 | 74.649.600 | 0,286685 | 0,261555 | 11 | 4 |
| Sabit renk | Açılan zemin | 2,00 | 404.874 | 0,441360 | 0,135526 | 10 | 2 |
| Renk değişimi | Tüm ekran | 2,00 | 74.649.600 | 0,406749 | 0,261555 | 12 | 4 |
| Renk değişimi | Açılan zemin | 2,00 | 404.874 | 0,445432 | 0,135526 | 12 | 2 |
| Sabit renk | Tüm ekran | 3,00 | 74.649.600 | 5,189868 | 5,273594 | 26 | 19 |
| Sabit renk | Açılan zemin | 3,00 | 404.874 | 5,814527 | 5,489977 | 19 | 13 |
| Renk değişimi | Tüm ekran | 3,00 | 74.649.600 | 5,580191 | 5,273594 | 26 | 19 |
| Renk değişimi | Açılan zemin | 3,00 | 404.874 | 5,781241 | 5,489977 | 23 | 13 |

## Kontrast ve kenarlar

Altı karede, ilk dizinin Gerçek geçişten işaretli farkını E kabul ettik. Yatay ve dikey komşularda |E(p) − E(q)| ortalaması yerel kontrast hatasıdır. Her yatay ve dikey kenar bir kez sayıldı. Bölgeye ayırırken sol veya üst pikselin maskesi kullanıldı. Yüzdelikler tekil kanal hatasının dağılımından gelir. Tüm karede görülen daha düşük hata, cismin içinin de iyileştiği anlamına gelmiyor.

| Bölge | Güç | Uzaklık 2.2 | 2.2.1 | Kontrast hatası 2.2 | 2.2.1 | %99 eşiği 2.2 | 2.2.1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Tüm ekran | 2,00 | 0,284502 | 0,263381 | 0,265489 | 0,159344 | 1 | 2 |
| Nesne | 2,00 | 0,289686 | 0,728321 | 0,331994 | 0,241759 | 1 | 2 |
| Açılan zemin | 2,00 | 0,441360 | 0,135526 | 0,465092 | 0,151753 | 3 | 1 |
| Tüm ekran | 3,00 | 5,188328 | 5,258913 | 0,398482 | 0,302333 | 12 | 14 |
| Nesne | 3,00 | 5,450803 | 5,914406 | 0,473259 | 0,393864 | 13 | 14 |
| Açılan zemin | 3,00 | 5,814527 | 5,489977 | 0,966838 | 0,464717 | 13 | 10 |

## Yorum

Bu sahnede geçmişteki rengin izi kaybolurken, açılan zeminin Gerçek geçişe uzaklığı ve yerel kontrast hatası iki güçte de düştü. Cismin içindeki ortalama renk hatası iki güçte de arttı. Hızlı 3’te tüm görüntünün ortalama renk hatası da arttı. Düz yüzeydeki zamansal sapmanın hareket başlangıcında toplandığını aşağıdaki ek kontrolde gözledik. Bunlar doğrudan görüntü kalitesine dair olumsuz bulgulardır. Eski renkten kaynaklanan farkın sıfırlanması, modelin üretmesi gereken her ayrıntının korunduğunu göstermiyor.

## Nesneyi izlerken renk kararlılığı

Düz ve dokulu yüzeylerde ilk dizinin nesne merkezini yatayda kare başına 12 piksel hareket ettirerek takip ettik. Merkez çevresindeki 146 × 116 piksellik dikdörtgenin Gerçek geçişteki rengi tüm karelerde aynıydı. Hareketin başlangıcı ayrı tutuldu. Geri kalan dört kare geçişi için 203.232 kanal değişimi sayıldı. Tablodaki değerler ardışık görüntüler arasındaki mutlak farktır.

| Yüzey | Güç | Dört geçişte ortalama 2.2 | 2.2.1 | En büyük fark 2.2 | 2.2.1 |
|---|---:|---:|---:|---:|---:|
| Düz | 2,00 | 0 | 0 | 0 | 0 |
| Düz | 3,00 | 0 | 0 | 0 | 0 |
| Dokulu | 2,00 | 0,028367 | 0,045751 | 1 | 1 |
| Dokulu | 3,00 | 0,000015 | 0,067056 | 1 | 1 |

İlk harekette 2.2.1 düz yüzeyde en fazla iki, dokulu yüzeyde üç seviye değişti. Sonraki dört geçişte düz yüzeyde değerler aynı kaldı. Dokuda değişim sıklığı arttı. Bu ek ölçüm, kamera hareketinde hissedilen titreşimin gerçek oyunda kaybolduğunu kanıtlamaz.
