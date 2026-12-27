# 3,00 · Eksik katkı ve sabit çiftte güven denetimi

**Yarı güvenle bir katkı eksiltildiğinde Talus, dört yeni aday içinde kendi tam çıkışına en yakın sonucu verdi.** Bu sonuç üç stilde de iki slot için korundu. Galena’ya göre sapma ilk slotta 1,8762’den 1,6921’e, ikincide 2,7143’ten 2,5075’e düştü. Galena’ya karşı N3 hatası da her iki slotta azaldı, N1 hatası arttı. Yeni adaylar arasında N3 hatası en düşük olan Cairn’dı.

[028577ca sürümündeki](supportmodel.py) dört aday aynı Helium merkezini kullanıyor. [Önceden sabitlenen deneyde](SUPPORT-PLAN.md) Cairn ve Mica eksik katkıyı eldeki katkıyla, Talus ve Shale her slot için sekiz katsayıyla tahmin ediyor. Mica ve Shale ayrıca uyuşmazlık büyüdükçe karşı katkıyı daha fazla bastırıyor. Bu ek işlem, eksiltilmiş çiftte iki slotta da tam çıkıştan sapmayı artırdı. Gözlenmiş doğru katkının yalnızca bir bölümü değiştirildiğinden bu sonuç hatalı hareket geçmişine taşınamaz.

## Tam güven

384 bölgedeki 13.436.928 kanalın her birinde Cairn, Talus, Mica, Shale ve Galena, Helium ile aynı FP64 bitlerini üretti. Dört adayın 96 eğitim bölgesindeki genel N1, X ve Q ölçüleri sırasıyla 7,4493, 14,0315 ve 1,9405 koddu. N1 ≤ 7,46, X ≥ 14,03 ve Q ≥ 1,94 eğitim koşulları korundu. Ayrılan 288 bölgede N1 hatası 7,6936’ya çıktı ve V3’ün üzerinde kaldı.

| Yöntem | Y−X | Y−P | Y−Q | Y−N1 | Y−N3 | N3 renk | N3 ayrıntı | N3 gerileyen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 14,3412 | 7,6219 | 1,8266 | 7,6103 | 4,0588 | 2,7826 | 2,7047 | 0 |
| Helium, Galena ve dört aday | 14,5321 | 7,6580 | 2,0694 | 7,6936 | 4,0500 | 2,7106 | 2,6661 | 204 |
| Prizm, Iris | 14,5761 | 7,7086 | 2,0891 | 7,7251 | 4,1312 | 2,8544 | 2,6518 | 209 |
| Amber, Topaz | 14,5649 | 7,5115 | 2,1711 | 7,5703 | 4,4858 | 2,7606 | 2,7493 | 248 |

Son sütun, V3’e göre N3 hatası artan bölge sayısı. Bu ve aşağıdaki ana tablolar 288 değerlendirme bölgesine ait. İkili değerlerde önce slot 0, sonra slot 1 veriliyor.

## Güven 0,5 iken son görüntü

| Yöntem | Sabit çiftte sapma | Eksik çiftte sapma | Eksik çiftte N1 | Eksik çiftte N3 |
| --- | ---: | ---: | ---: | ---: |
| V3 | 0,0000 / 0,0000 | 2,1064 / 2,4861 | 6,6783 / 6,6149 | 5,0694 / 5,3611 |
| Helium | 2,1204 / 1,8848 | 2,6688 / 2,9393 | 8,6169 / 8,1425 | 4,8481 / 4,3842 |
| Galena | 0,6168 / 1,0107 | 1,8762 / 2,7143 | 6,9012 / 7,2146 | 5,1212 / 4,7639 |
| Prizm, Iris | 2,2348 / 2,4396 | 3,0813 / 3,8110 | 7,9657 / 7,3748 | 5,6681 / 5,5483 |
| Amber, Topaz | 1,9822 / 2,7677 | 2,7492 / 4,3253 | 7,8650 / 6,8968 | 5,9654 / 5,6998 |
| Cairn | 1,5240 / 1,3764 | 2,1612 / 2,6706 | 8,2266 / 7,8100 | 4,7699 / 4,4457 |
| Talus | 0,6771 / 1,3921 | 1,6921 / 2,5075 | 7,1565 / 7,6743 | 4,9717 / 4,4653 |
| Mica | 2,6394 / 3,3570 | 2,8043 / 3,6321 | 8,3899 / 8,0350 | 5,2312 / 4,9619 |
| Shale | 2,2978 / 3,2195 | 2,3961 / 3,4425 | 7,0295 / 7,8664 | 5,5167 / 4,9464 |

Sapma, yöntemin aynı bölgedeki tam güvenli özgün çıkışına uzaklığıdır. Yöntemler farklı tam güvenli çıkışları hedefleyebilir.

### Sabit çiftte iki slot

| Yöntem | Y−X | Y−Q | Y−N1 | Y−N3 | N3 renk | N3 ayrıntı |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 14,3412 / 14,3412 | 1,8266 / 1,8266 | 7,6103 / 7,6103 | 4,0588 / 4,0588 | 2,7826 / 2,7826 | 2,7047 / 2,7047 |
| Helium | 16,3245 / 15,9259 | 3,7461 / 3,3571 | 9,3306 / 9,2054 | 3,7806 / 3,3246 | 2,7518 / 2,6054 | 2,7280 / 2,7877 |
| Galena | 14,6073 / 15,1355 | 2,1310 / 2,4926 | 7,7598 / 8,3259 | 4,0512 / 3,6451 | 2,8352 / 2,5171 | 2,6167 / 2,6424 |
| Prizm, Iris | 15,3568 / 13,8386 | 3,3576 / 2,6290 | 8,2136 / 7,6936 | 4,8941 / 4,5383 | 3,3889 / 3,7961 | 2,9740 / 3,2330 |
| Amber, Topaz | 15,2163 / 13,5989 | 3,4729 / 2,0650 | 8,0300 / 7,2966 | 5,2923 / 4,6063 | 3,4687 / 3,7607 | 3,1897 / 3,0184 |
| Cairn | 15,9348 / 15,7235 | 3,3809 / 3,1578 | 8,9863 / 8,9348 | 3,7393 / 3,4430 | 2,5624 / 2,5241 | 2,7159 / 2,7146 |
| Talus | 14,8738 / 15,7087 | 2,5320 / 3,1623 | 8,0670 / 8,8680 | 3,9667 / 3,5974 | 2,7903 / 2,5778 | 2,6754 / 2,6853 |
| Mica | 15,9318 / 14,3113 | 3,9708 / 3,5707 | 8,8165 / 8,4427 | 4,8980 / 4,5736 | 3,3256 / 4,0205 | 3,2952 / 3,5799 |
| Shale | 14,2390 / 14,2582 | 2,9212 / 3,4202 | 7,2061 / 8,2925 | 5,4079 / 4,6088 | 3,4517 / 3,8036 | 3,2281 / 3,4618 |

### Eksik çiftte etki, renk ve ayrıntı

| Yöntem | Y−X | Y−Q | Y−Q′ | N3 renk | N3 ayrıntı |
| --- | ---: | ---: | ---: | ---: | ---: |
| V3 | 13,7740 / 12,6114 | 1,8107 / 2,3148 | 1,6997 / 1,8301 | 3,1205 / 4,2505 | 2,7442 / 3,1525 |
| Helium | 15,7761 / 14,1817 | 3,7644 / 3,0278 | 3,6815 / 3,3287 | 3,4835 / 3,8726 | 3,0854 / 3,3261 |
| Galena | 13,9926 / 13,3257 | 2,2563 / 2,3036 | 2,0360 / 2,4438 | 3,3308 / 3,8040 | 2,8873 / 3,0798 |
| Prizm, Iris | 15,1610 / 12,9430 | 3,8100 / 3,3733 | 3,2429 / 2,5101 | 3,9280 / 4,8633 | 3,3452 / 3,6415 |
| Amber, Topaz | 15,0807 / 12,5577 | 3,9494 / 3,0006 | 3,2014 / 1,9653 | 4,0664 / 4,8765 | 3,4992 / 3,4590 |
| Cairn | 15,3636 / 13,8905 | 3,3406 / 2,7503 | 3,2980 / 3,0639 | 3,2336 / 3,7991 | 2,9980 / 3,1865 |
| Talus | 14,2076 / 13,8406 | 2,4304 / 2,5835 | 2,3734 / 3,0518 | 3,2643 / 3,5793 | 2,8884 / 3,0806 |
| Mica | 15,5571 / 13,7354 | 3,8611 / 3,4918 | 3,5622 / 3,1543 | 3,6008 / 4,3718 | 3,3256 / 3,5906 |
| Shale | 14,1173 / 13,6774 | 2,8920 / 3,2900 | 2,4120 / 3,1011 | 3,5399 / 4,0989 | 3,2050 / 3,4551 |

### Eksik katkı onarıldığında

| Yöntem | İlk ara görüntü | İkinci ara görüntü | İkinci renk | İkinci ayrıntı |
| --- | ---: | ---: | ---: | ---: |
| Onarım öncesi | 0,0000 / 2,5249 | 1,7581 / 2,5155 | 1,4956 / 2,4079 | 1,2281 / 1,1580 |
| Cairn | 0,0000 / 2,1916 | 2,1828 / 2,1808 | 2,1693 / 2,1526 | 1,4398 / 1,4360 |
| Talus | 0,0000 / 2,0765 | 1,6702 / 2,0681 | 1,4127 / 2,0091 | 1,2529 / 1,3282 |
| Mica | 0,0000 / 3,0557 | 2,8756 / 3,0480 | 2,7831 / 2,9169 | 1,9972 / 1,9593 |
| Shale | 0,0000 / 2,9167 | 2,3511 / 2,9107 | 1,8539 / 2,7352 | 1,8296 / 1,8417 |

Bu tablo son çıkış sınırlandırıcısından önce, onarılmış görüntülerin özgün P ve Q’ya olan hatasını gösteriyor. Talus, Q görüntüsünün RMS hatasını iki slotta da azalttı. Buna karşılık Q’nun ayrıntı hatası ilk slotta 1,2281’den 1,2529’a, ikincide 1,1580’den 1,3282’ye çıktı. Her adayda, onarımın girişinde gözlenebilen güncel katkı onarım sonrasında 10⁻¹⁰ kod içinde korundu.

### Ayrılan bölgelerde Galena karşılaştırması

| Yöntem | Sapma artan | N1 artan | N3 artan | En büyük bölge sapması |
| --- | ---: | ---: | ---: | ---: |
| Cairn | 245 / 147 | 288 / 284 | 94 / 44 | 5,1473 / 9,3714 |
| Talus | 39 / 28 | 170 / 194 | 102 / 54 | 3,8022 / 8,6396 |
| Mica | 280 / 279 | 288 / 279 | 188 / 200 | 7,0467 / 15,0844 |
| Shale | 279 / 269 | 125 / 240 | 275 / 219 | 6,3287 / 14,2422 |

Sayılar 288 bölge üzerinden. En büyük sapma tek bir bölgenin özgün tam güvenli sonuca göre RMS değişimidir.

### Eğitim ve stil ayrımı

| Yöntem | Eğitim · 96 | Standard · 96 | Natural · 96 | Cinematic · 96 |
| --- | ---: | ---: | ---: | ---: |
| Galena | 1,8417 / 2,5911 | 2,0350 / 2,9139 | 1,8361 / 2,4417 | 1,7458 / 2,7659 |
| Cairn | 2,1158 / 2,5693 | 2,2315 / 3,0405 | 2,0110 / 2,3252 | 2,2335 / 2,5971 |
| Talus | 1,6631 / 2,4010 | 1,8267 / 2,8054 | 1,6218 / 2,1815 | 1,6195 / 2,4966 |
| Mica | 2,7462 / 3,4679 | 2,9936 / 4,1315 | 2,5493 / 3,0342 | 2,8515 / 3,6469 |
| Shale | 2,3392 / 3,2582 | 2,7149 / 3,8462 | 2,2045 / 2,8679 | 2,2345 / 3,5404 |

Sütunlar eksik çiftteki sapmayı gösteriyor. Eğitim sütunu her stilden 32 bölge içeriyor. Son üç sütunun her biri ayrı bir stilin değerlendirme bölgelerine ait.

## Düzen

[Ölçüm betiği](supportenergy.py) dokuz JPEG’in özetini denetleyerek üç stilde aynı sahneyi okuyor. Sıfırdan sayılan konumlarda (2i + j) mod 4 = 0 koşuluna uyan 96 eğitim bölgesi ile kalan 288 bölge ayrı. Her bölge 108 × 108 iç piksel. Sonuçlar, geçmiş kapalıyken CPU’da sınırlama sonrası FP64 görüntülere ait. V3 de dahil olmak üzere her yöntem aynı bozulmuş görüntü çiftini görüyor. Yalnız V3 için komşuluk hesabı kırpma öncesinde tüm görüntüde yapıldı.

X giriş, P birinci geçiş, Q ikinci geçiş. Katkılar a = P−X ve b = Q−P. Y yöntemin tam güvenli geçmişsiz çıkışı. Her iki slotta da yarı güven için iki ayrı deney var.

1. **Sabit çift.** Özgün X, P ve Q değişmiyor. Yalnız güven 0,5 oluyor. V3’ün sabit görüntü hesabında bu parametre yok.
2. **Eksik çift.** [Pay bozma işlemi](share.py) önce diğer katkının yarısını gözlenen katkının 0,6 katıyla değiştiriyor. Slot 0’da P′ = kırp(X+a) ve Q′ = kırp(P′+0,5b+0,3a). Slot 1’de P′ = kırp(X+0,5a+0,3b) ve Q′ = kırp(P′+b). Güven yine 0,5. Adaya yalnız X, P′ ve Q′ veriliyor. Özgün çiftten gelen gizli katkı modele taşınmıyor.

Slot 1’de Q′ kırpılırsa ölçülebilen Q′−P′, başlangıçtaki b’den farklı olabilir. Değerlendirmedeki 3.359.232 pikselde bu durum ilk slotta hiç gözlenmedi, ikinci slotta 173.114 pikselde gözlendi. Kayıttaki `fresh_changed_pixels` bu nedenle en az bir katkı kanalı 10⁻¹⁰ koddan fazla değişen piksel sayısıdır. 96 eğitim bölgesinde P′, Q′ ve renk sapmalarını [önceki pay ölçümüyle](evidence/share.json) karşılaştırdık. Eğitim etiketleri ve katsayılar değerlendirme bölgelerine göre değiştirilmedi.

### Okuma anahtarı

- `full`, `half_0` ve `half_1` tam güven ve sabit çift koşullarını gösteriyor. `fake_0` ve `fake_1` eksik çiftle yapılan ölçümler.
- X, P ve Q uzaklıkları her zaman özgün üç görüntüye göre hesaplandı. `live_P` ve `live_Q` doğrudan modele verilen ara görüntülere uzaklıklar.
- `shift` aynı yöntemin özgün, tam güvenli Y değerinden RMS sapması. `changed8` doğrudan RGB8’e yuvarlandığında en az bir kanalında fark olan piksel sayısı. Renk hatası R−G ile B−G farklarının ortak RMS’i. Ayrıntı hatası parlaklık hatasının bölge içi yatay ve dikey komşu farklarının ortak RMS’i. Bu uzaklıkların tümü 8 bit kod ölçeğinde.
- N1 ve N3 bağımsız görüntü karşılaştırmaları. Aynı yöntemin tam güvenli çıkışına yaklaşması bu hedeflere de yaklaşacağı anlamına gelmiyor. Eşli gerileme sayacı aynı bölgenin ortalama kare hatasındaki 10⁻⁹ üzeri artışı sayıyor.

[Önceki 33 yöntemin](evidence/energy_spectrum.json) sabit sonuçları korundu. Tam güvenli ve yarı güvenli kontrollerde V3, Helium, Galena, Prizm, Amber, Iris ve Topaz karşılaştırıldı. [Ölçüm kaydında](evidence/energy_support.json) aynı hesaplar hem stil bazında hem de üç stil birlikte bulunuyor. [Sabit görüntü](evidence/stills_support.json) ve [malzeme ölçümü](evidence/material_support.json) ile yapılan `jointaudit.pictures` çapraz kontrolü dört adayın N1 ve N3 sonuçlarını doğruladı. Bu sabit görüntü deneyi geçiş sırasında görülecek gerçek hareket veya ışık hatasını doğrudan ölçmüyor.

## Tekrarlama

Odak dizininde `DATA` dokuz JPEG’in bulunduğu dizin. İlk komut [birim testlerini](test_supportenergy.py), ikincisi bütün bölgelerin ölçümünü, sonuncusu kayıt denetimini çalıştırır.

```sh
source /workspace/scratch/env.sh
DATA=/workspace/scratch/data
taskset -c 0 python3 -B test_supportenergy.py
taskset -c 0 python3 -B supportenergy.py "$DATA"
taskset -c 0 python3 -B supportenergy.py
```
