# 18. seri · Renk yönü ve son görüntünün gücü

**Tam güvenli görüntüde dört aday da N3 hatasını artırdı.** 288 değerlendirme bölgesinde V3’ün N3 hatası 4,0588 koddu. En yakın aday olan Flint 4,1922 kod verdi. Aynı karşılaştırmada Flint’in N1 hatası 7,6103’ten 7,6025’e düştü. Jasper ve Chert’te N1 de yükseldi. N3 farkı eğitim bölgelerinde de görüldü.

## Bulgular

Ölçüler 8 bit kod biriminde RMS. Eğitimdeki 96 bölge ayrı gösteriliyor. Diğer tablolarda aksi belirtilmedikçe 288 değerlendirme bölgesinin sonuçları var. Çift değerlerde sıra slot 0 / slot 1. V3 bağımsız referans. Önceki seride Talus eksik çiftte en küçük sapmayı verdi. Yeni adaylar ise Mica’nın onarımını kullanıyor.

### Eğitimde tam güven

| Yöntem | Y−N1 | Y−N3 | Y−X | Y−Q | Stil koşulları |
| --- | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,4734 | 3,8852 | 13,9541 | 1,8034 | 2/9 |
| Talus | 7,4493 | 3,8754 | 14,0315 | 1,9405 | 4/9 |
| Mica | 7,4493 | 3,8754 | 14,0315 | 1,9405 | 4/9 |
| Flint | 7,3737 | 4,0251 | 14,0396 | 1,9432 | 4/9 |
| Slate | 7,3737 | 4,0251 | 14,0396 | 1,9432 | 4/9 |
| Jasper | 7,3724 | 4,1406 | 14,0601 | 1,9729 | 9/9 |
| Chert | 7,3724 | 4,1407 | 14,0601 | 1,9729 | 9/9 |

Dört aday eğitimde ortak N1 ≤ 7,46, X ≥ 14,03 ve Q ≥ 1,94 koşullarını ve sıkı N1 ≤ 7,38 iç hedefini sağladı. Son sütun, stil başına üç [orantılı koşulun](STYLEBOUND.md) toplamından kaçının sağlandığını gösteriyor. Ayrılan 288 bölgeye aynı eşikler uygulandığında Jasper ve Chert 6/9, Flint ve Slate 5/9 koşulu sağladı.

### Değerlendirmede tam güven

| Yöntem | Y−N1 | Y−N3 | Y−X | Y−P | Y−Q | N3 renk | N3 ayrıntı | N3 gerileyen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,6103 | 4,0588 | 14,3412 | 7,6219 | 1,8266 | 2,7826 | 2,7047 | 0 |
| Talus | 7,6936 | 4,0500 | 14,5321 | 7,6580 | 2,0694 | 2,7106 | 2,6661 | 204 |
| Mica | 7,6936 | 4,0500 | 14,5321 | 7,6580 | 2,0694 | 2,7106 | 2,6661 | 204 |
| Flint | 7,6025 | 4,1922 | 14,5220 | 7,5461 | 2,0398 | 2,6457 | 2,6954 | 232 |
| Slate | 7,6025 | 4,1922 | 14,5220 | 7,5461 | 2,0398 | 2,6458 | 2,6954 | 232 |
| Jasper | 7,6375 | 4,2599 | 14,5743 | 7,5867 | 2,0906 | 2,7912 | 2,7177 | 247 |
| Chert | 7,6375 | 4,2599 | 14,5743 | 7,5867 | 2,0906 | 2,7913 | 2,7177 | 247 |

Flint’in N3 renk ve ayrıntı hatası V3’ten düşük. Ancak bunlar toplam N3 RGB hatasının tüm bileşenlerini ölçmüyor. 288 bölgenin 232’sinde Flint’in N3 hatası V3’ten yüksek. Ortalama etki artsa da aynı bölgeler üzerinden yapılan karşılaştırmada X etkisi 194 bölgede, Q etkisi 112 bölgede daha düşük.

### Yarı güven, özgün çift

| Yöntem | Sapma | Renk değişimi | Y−N1 | Y−N3 | Y−X | Y−Q |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,0000 / 0,0000 | 0,0000 / 0,0000 | 7,6103 / 7,6103 | 4,0588 / 4,0588 | 14,3412 / 14,3412 | 1,8266 / 1,8266 |
| Talus | 0,6771 / 1,3921 | 0,4255 / 1,4870 | 8,0670 / 8,8680 | 3,9667 / 3,5974 | 14,8738 / 15,7087 | 2,5320 / 3,1623 |
| Mica | 2,6394 / 3,3570 | 2,5175 / 2,7692 | 8,8165 / 8,4427 | 4,8980 / 4,5736 | 15,9318 / 14,3113 | 3,9708 / 3,5707 |
| Flint | 1,6849 / 2,6413 | 0,0000 / 0,0000 | 8,0417 / 8,3813 | 4,8530 / 3,8924 | 15,0394 / 14,8137 | 3,1690 / 2,9205 |
| Slate | 1,6850 / 2,6414 | 0,0226 / 0,0225 | 8,0417 / 8,3813 | 4,8530 / 3,8924 | 15,0394 / 14,8137 | 3,1690 / 2,9205 |
| Jasper | 1,8429 / 2,5533 | 0,0000 / 0,0000 | 7,9059 / 8,2268 | 5,0024 / 4,0233 | 14,9387 / 14,7108 | 3,1045 / 2,7646 |
| Chert | 1,8430 / 2,5533 | 0,0229 / 0,0232 | 7,9059 / 8,2268 | 5,0024 / 4,0233 | 14,9387 / 14,7108 | 3,1045 / 2,7646 |

Flint ve Jasper’ın renk değişimi iki slotta da 3,3 × 10⁻¹⁵ kodun altında. Ortak parlaklık kayması RGB çıkışını hâlâ değiştiriyor. Ek yuvarlama payı Slate ve Chert’te 0,0225–0,0232 kod renk değişimi oluşturdu. Bu sonuçlar yalnız özgün çift sabitken geçerli.

### Yarı güven, eksiltilmiş çift

| Yöntem | Sapma | Y−N1 | Y−N3 | Y−X | Y−Q | Y−Q′ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,1064 / 2,4861 | 6,6783 / 6,6149 | 5,0694 / 5,3611 | 13,7740 / 12,6114 | 1,8107 / 2,3148 | 1,6997 / 1,8301 |
| Talus | 1,6921 / 2,5075 | 7,1565 / 7,6743 | 4,9717 / 4,4653 | 14,2076 / 13,8406 | 2,4304 / 2,5835 | 2,3734 / 3,0518 |
| Mica | 2,8043 / 3,6321 | 8,3899 / 8,0350 | 5,2312 / 4,9619 | 15,5571 / 13,7354 | 3,8611 / 3,4918 | 3,5622 / 3,1543 |
| Flint | 2,1227 / 3,5120 | 7,6435 / 7,4459 | 5,3093 / 4,9060 | 14,7549 / 13,3298 | 3,2592 / 2,8666 | 2,9053 / 2,6559 |
| Slate | 2,1227 / 3,5121 | 7,6435 / 7,4459 | 5,3093 / 4,9059 | 14,7549 / 13,3298 | 3,2592 / 2,8666 | 2,9053 / 2,6559 |
| Jasper | 2,2504 / 3,5120 | 7,4798 / 7,2018 | 5,4936 / 5,0510 | 14,6223 / 13,1198 | 3,2298 / 2,6885 | 2,7431 / 2,4159 |
| Chert | 2,2504 / 3,5120 | 7,4797 / 7,2018 | 5,4936 / 5,0510 | 14,6223 / 13,1198 | 3,2297 / 2,6885 | 2,7431 / 2,4160 |

Eksiltilmiş çiftte dört adayın da kendi tam çıkışlarına göre sapması her iki slotta Mica’dan küçük, Talus’tan büyük. Talus’un N3 hatası da iki slotta bütün yeni adaylardan düşük. Slot 1’de Jasper ve Chert’in N1 hatası Talus’a göre azalıyor.

### Eksiltilmiş çiftte renk ve ayrıntı

| Yöntem | Renk değişimi | Ayrıntı değişimi | N3 renk | N3 ayrıntı | En yüksek sapma |
| --- | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,8874 / 2,3948 | 1,5390 / 1,1682 | 3,1205 / 4,2505 | 2,7442 / 3,1525 | 5,1668 / 7,4200 |
| Talus | 1,5080 / 2,1465 | 1,2291 / 1,8455 | 3,2643 / 3,5793 | 2,8884 / 3,0806 | 3,8022 / 8,6396 |
| Mica | 2,7858 / 3,0680 | 1,9443 / 2,6897 | 3,6008 / 4,3718 | 3,3256 / 3,5906 | 7,0467 / 15,0844 |
| Flint | 1,5973 / 2,6060 | 1,7521 / 2,6414 | 3,2213 / 4,1271 | 3,4005 / 3,3621 | 6,0727 / 12,2330 |
| Slate | 1,5975 / 2,6061 | 1,7522 / 2,6415 | 3,2213 / 4,1271 | 3,4006 / 3,3622 | 6,0728 / 12,2329 |
| Jasper | 1,6143 / 2,7231 | 1,9419 / 2,4914 | 3,3914 / 4,2630 | 3,4096 / 3,3633 | 8,0671 / 11,3537 |
| Chert | 1,6144 / 2,7232 | 1,9420 / 2,4914 | 3,3914 / 4,2630 | 3,4096 / 3,3633 | 8,0670 / 11,3538 |

### Eksiltilmiş çiftte bölgesel gerilemeler

Her sütun, ilgili yönteme göre hatanın ya da sapmanın arttığı bölge sayısı. Örneğin Flint’in ilk slotta Mica’ya göre sapması yalnız 2 bölgede artarken N3 hatası 186 bölgede arttı.

| Yöntem | Mica’ya göre artan sapma | Mica’ya göre artan N1 | Mica’ya göre artan N3 | Talus’a göre artan sapma | Talus’a göre artan N3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Flint | 2 / 139 | 8 / 3 | 186 / 89 | 269 / 284 | 218 / 188 |
| Slate | 2 / 139 | 8 / 3 | 186 / 89 | 270 / 284 | 218 / 188 |
| Jasper | 26 / 143 | 43 / 13 | 214 / 122 | 268 / 282 | 240 / 225 |
| Chert | 26 / 143 | 43 / 13 | 214 / 121 | 268 / 282 | 240 / 225 |

### Eksiltilmiş çiftte sapmanın stillere dağılımı

| Yöntem | Eğitim · 96 | Standard · 96 | Natural · 96 | Cinematic · 96 |
| --- | ---: | ---: | ---: | ---: |
| V3 | 2,0856 / 2,4224 | 2,3816 / 2,5390 | 1,9933 / 2,2540 | 1,9145 / 2,6485 |
| Talus | 1,6631 / 2,4010 | 1,8267 / 2,8054 | 1,6218 / 2,1815 | 1,6195 / 2,4966 |
| Mica | 2,7462 / 3,4679 | 2,9936 / 4,1315 | 2,5493 / 3,0342 | 2,8515 / 3,6469 |
| Flint | 2,0632 / 3,3956 | 2,3919 / 3,9113 | 1,8599 / 3,0065 | 2,0826 / 3,5589 |
| Slate | 2,0633 / 3,3956 | 2,3919 / 3,9113 | 1,8600 / 3,0066 | 2,0826 / 3,5589 |
| Jasper | 2,1723 / 3,3961 | 2,7789 / 3,6983 | 1,9150 / 3,0272 | 1,9503 / 3,7630 |
| Chert | 2,1723 / 3,3962 | 2,7789 / 3,6984 | 1,9150 / 3,0273 | 1,9503 / 3,7631 |

## Deney düzeni

[18. seri planı](LOCK-PLAN.md) doğrultusunda Flint ve Slate tüm eğitim bölgelerindeki ortak koşulları, Jasper ve Chert ise üç stilin her birindeki orantılı koşulları kullanıyor. İki katsayı takımı da yalnızca 96 eğitim bölgesinden öğrenildi. Slate ve Chert, FP16’dan sekiz bite geçerken yuvarlama sınırına yakın değerleri uzaklaştıran ek payı uyguluyor. Bu deneyde sonuçlar **son sınırlamadan sonra, FP64 düzeyinde** ölçüldü. Bu yüzden payın etkisi görülebilir, GPU ve FP16 saklama hatası bu deneyden çıkarılamaz.

[Ölçüm betiği](lockenergy.py), [fe265d4c sürümündeki modeli](lockmodel.py) dokuz JPEG’in kaynak özetlerini doğruladıktan sonra, tek CPU çekirdeğinde çalıştırıyor. Üç stil aynı Witcher sahnesinden. Bölge içleri 108 × 108 piksel. Sıfırdan başlayan satır ve sütun indeksleri için (2i + j) mod 4 = 0 eğitimde, kalan konumlar değerlendirmede kullanıldı. Başka bir sahneye genelleme ve hareketli geçmiş bu deneye dahil değil.

Her iki slotta da geçmiş kapalı. Tam güvende özgün X, P, Q veriliyor. X giriş, P ve Q ardışık ara görüntüler, Y son görüntü. Yarı güvende iki koşul var.

- **Özgün çift** için X, P ve Q sabitken yalnızca güven 0,5’e indiriliyor. V3’ün bu görüntü hesabı güveni kullanmıyor.
- **Eksiltilmiş çift** için [önceki pay hesabı](share.py) aynen tekrarlanıyor. a = P−X ve b = Q−P. Slot 0’da P′ = kırp(X+a), Q′ = kırp(P′+0,5b+0,3a). Slot 1’de P′ = kırp(X+0,5a+0,3b), Q′ = kırp(P′+b). Girişte yalnız X, P′ ve Q′ var. Slot 1’de Q′ kırpılırsa Q′−P′, b’den farklı olabilir.

Sapma, yöntemin kendi tam güvenli özgün Y çıktısına olan uzaklığı. Renk değişimi ve ayrıntı değişimi de bu çıktıya göre. N1 ile N3 ayrı NVIDIA görüntülerine karşı hatalar. Y−Q özgün ara görüntüye göre, Y−Q′ gerçekten verilen ara görüntüye göre ölçülüyor. Renk ölçüsü R−G ile B−G, ayrıntı ölçüsü parlaklığın bölge içi yatay ve dikey farkları üzerinden hesaplanıyor. N3 gerileyen, tam güvende V3’e karşı N3 hatası artan bölge sayısı. Bölgesel karşılaştırmalarda ortalama karesel hatada 10⁻⁹ üzeri artış sayıldı. En yüksek sapma tek bir bölgedeki en büyük RMS değerini gösteriyor.

## Kontroller ve tekrarlama

[Önceki kayıttan](evidence/energy_support.json) 37 yöntemin tam güvenli sonuçları ile 11 yöntemin beş koşuldaki karşılaştırma değerleri korundu. V3’te komşu kullanımı nedeniyle hesap kırpmadan önce tam görüntüde yapıldı. Talus ve Mica için [önceki kodun](supportmodel.py) yalnız bu iki yöntemi döndüren kopyası kullanıldı. [Birim testleri](test_lockenergy.py) bu hesabın orijinalle bit düzeyinde eşliğini ve girişlerde gizli katkı bulunmadığını denetliyor. Ayrı Python sürecinde ölçüm kodunun yeni modeli yüklemediği ve `jointaudit.pictures` arayüzünün hatalı eşleşmeyi reddettiği doğrulanıyor.

[Ölçüm kaydı](evidence/energy_lock.json) tam ve yarı güvenli sonuçları stil ve bölge grubu bazında saklıyor. `fit_delta`, her stilde adayın hesapladığı N1, X, Q ve N3 ile [eğitim kaydının](evidence/lockfit.json) ilgili çıkış aşaması arasındaki fark. `lock_vs_talus` tam güvenli çıkışa ilişkin FP64 farklarını içeriyor.

V3, Mica ve Talus yeniden hesaplandığında önceki kayıttaki bütün ilgili ölçüler birebir eşleşti. Adayların stildeki eğitim ölçüleri ile `lockfit` sonuçları arasındaki en büyük mutlak fark 1,78 × 10⁻¹⁵ kod. `jointaudit.pictures` dört aday için [sabit görüntü](evidence/stills_lock.json) ve [malzeme](evidence/material_lock.json) kayıtlarındaki N1 ve N3 sonuçlarıyla uyumu doğruladı. Bu çapraz kontrol performans gerilemelerini ortadan kaldırmıyor. Bellekte birer değer değiştirilerek yapılan ek denemelerde yarı güven ölçüsündeki, eksik çiftin bölge değerindeki, V3 karşılaştırma sayacındaki ve eğitim aşamaları farkındaki dört tutarsızlık da reddedildi.

Odak dizininde ilk komutlar tek çekirdekli çalışma ortamını hazırlıyor. Son üç komut sırasıyla testleri, ölçümü ve yalnız kayıt denetimini çalıştırıyor.

```sh
source /workspace/scratch/env.sh
DATA=/workspace/scratch/data
taskset -c 0 python3 -B test_lockenergy.py
taskset -c 0 python3 -B lockenergy.py "$DATA"
taskset -c 0 python3 -B lockenergy.py
```
