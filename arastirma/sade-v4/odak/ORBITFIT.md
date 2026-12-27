# Üçüncü katkı · Yön ve büyüklük

**İlk optimizasyonda 105 eğitim koşulunu geçen altı çözümün tümünde yeni renk katsayısı sıfır oldu.** Sınırları doğrudan koyduğumuzda dönme ve ölçekleme modelinin parlaklık katsayısı 0,09619 ve renk katsayısı 0,06970 oldu. Yedi aşamalı eğitimdeki en büyük işaretli sapma −0,00547 kod kare. Bu, eğitim sonucudur. V4’ün geçiş kararı için yeterli olmaz.

[İlk ön kayıt](ORBITFIT-PLAN.md) · [Uygulama](orbitfit.py) · [Denemeler](evidence/orbitfit.json) · [Yeni ön kayıt](ORBITGUARD-PLAN.md) · [Kısıtlı çözüm](orbitguard.py) · [Kayıt](evidence/orbitguard.json)

## İlk dokuz deneme

3,00 faz 0, üç stilden 96 eğitim bölgesi. Her satırın 24 katsayısı var. 16.384 sentetik dizide doğrusal hareket, ölçek ve dönüş açısı değişti. Ardışık üç katkı, ilki 1–32 kod boyunda, çarpan 0,70–1,15, açı ±45° aralığında olacak biçimde üretildi. Kutuya sığmayan diziler alınmadı. Düzlemdeki tahmin, küçük payda düzenlemesi öncesinde bu aileyi tanımı gereği çözüyor. Tabloda RGB çıkış kutusu, FP16 ve RGB8 sonrasındaki RMS hatası var. Tepe, tek merkezdeki üç kanallı hata vektörünün uzunluğu. Son iki katsayı, yeni tahminin parlaklık ve renk paylarıdır.

| Hesap | Ağırlık | İhlal / 105 | Genel | Koyu | Tepe | Parlaklık | Renk |
|---|---:|---:|---:|---:|---:|---:|---:|
| Sabit | 0 | 0 | 7,9753 | 5,7589 | 57,2984 | 0 | 0 |
| Sabit | 0,25 | 0 | 7,5758 | 5,4847 | 50,2209 | 0,08459 | 0 |
| Sabit | 1 | 15 | 6,9171 | 5,0920 | 46,0436 | 0,26501 | 0,07361 |
| Birinci derece | 0 | 0 | 7,9753 | 5,7589 | 57,2984 | 0 | 0 |
| Birinci derece | 0,25 | 0 | 7,6012 | 5,5029 | 50,2209 | 0,03210 | 0 |
| Birinci derece | 1 | 23 | 6,4784 | 4,7482 | 42,3569 | 0,17676 | 0,12646 |
| Dönüş | 0 | 0 | 7,9756 | 5,7587 | 57,2984 | 0 | 0 |
| Dönüş | 0,25 | 0 | 7,5985 | 5,4973 | 51,0037 | 0,04077 | 0 |
| Dönüş | 1 | 22 | 6,3799 | 4,6761 | 43,7388 | 0,13953 | 0,16553 |

Sabit 0,25 ilk kural uyarınca seçildi. Ağırlık 1 daha düşük sentetik hataya karşılık N3, N1 ve etki denetimlerinde kayıp verdi. Kayıplı yolun sonucu seçilen adayla birleştirilmedi.

## Bağımsız ilk sınav

Dokuz deneme 6a64f4d, [192 doğrusal olmayan girdi](PRISMFIELD.md) ve [puanlama](fieldscore.py) 3f99ee3 içinde sabitlendi. Dört aile × sekiz dönüşüm × üç ışık aralığı × iki doku. Her koşulda 56 × 56 iç merkez. [Tüm kayıtlar](evidence/fieldscore.json) saklama öncesi ve sonrası ayrı. Giriş ve iki geçiş temiz. Bu denemede gerçek NVIDIA karşılaştırması ya da hareket yok. Hedef aynı yapay dönüşümün üçüncü çıktısı.

| Yöntem | RGB RMS | Koyu | Düz | Sık doku | Sık doku ayrıntı hatası | V3’ten kötü / 192 |
|---|---:|---:|---:|---:|---:|---:|
| V3 | 5,5153 | 3,4740 | 4,6547 | 6,2587 | 5,0611 | 0 |
| Shield | 4,9227 | 4,9220 | 4,4009 | 5,3943 | 4,0944 | 62 |
| Aspen | 6,0897 | 4,3130 | 5,8157 | 6,3518 | 3,5999 | 147 |
| Olive | 6,1890 | 4,3690 | 5,9114 | 6,4546 | 4,1505 | 148 |
| Plum | 6,3071 | 4,4298 | 6,0300 | 6,5725 | 4,3753 | 150 |
| Sabit 0,25 | 5,9422 | 4,3089 | 5,6326 | 6,2365 | 4,1408 | 144 |
| Birinci derece 0,25 | 5,9487 | 4,3132 | 5,6421 | 6,2403 | 4,0918 | 144 |
| Dönüş 0,25 | 5,9385 | 4,3070 | 5,6338 | 6,2283 | 4,0735 | 144 |
| Dönüş 1 · elendi | 4,9465 | 3,7511 | 4,6229 | 5,2502 | 3,6805 | 93 |

Sabit 0,25 V3’e göre 144 durumda geriledi. 47.602 merkezde katkının hedefle iç çarpımı negatifti. Dönüş 1 genel RMS’yi düşürdü. Ancak koyu görüntülerde V3’ün üstünde ve eğitimden elenmişti. En büyük kanal hatası Sabit 0,25 için 51, Dönüş 1 için 45 kod, ikisi de turn/2/middle/high koşulunda. Kazanımın sınırlı olması farklı renk ve parlaklık hareketlerinin aynı yön modeline sığmadığını düşündürüyor.

## Doğrudan kısıtlar

Dönüş 1’de bazı kısıtlar eşzamanlı bozulunca sentetik hedefin ağırlığını değiştirmek yerine 15 karesel sınırı doğrudan çözücüye verdik. Her birinde hesap ve saklama farkının önceki en yüksek payını ayırdık. Aynı 96 bölge ve 16.384 eğitim dizisi korunuyor. Çözücü Prismfield görüntülerini okumaz. Katsayılar 0ed1ca5’te sabitlendi.

| Model | Tur | İhlal / 105 | En büyük sapma | Sentetik RMS |
|---|---:|---:|---:|---:|
| Sabit | 6 | 4 | +0,00289 | 7,1261 |
| Birinci derece | 6 | 2 | +0,00512 | 7,0646 |
| Dönüş | 1 | 0 | −0,00547 | 6,9972 |

Sabit ve birinci derece son turlarda aynı katsayı ızgarasına dönüyor. Sayısal sonuç modelin tüm çözümlerinin olanaksızlığını kanıtlamaz. Dönüş, kendi 0,25 başlangıcına göre sentetik RMS’yi %7,91 azalttı. [İkinci bağımsız sınav](HELDFIELD-PLAN.md) yeni ağırlıkların daha önce görülmemiş görüntülere aktarımını inceler.
