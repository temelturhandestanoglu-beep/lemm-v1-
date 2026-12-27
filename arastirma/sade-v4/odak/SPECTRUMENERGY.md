# 3,00 · Ortak stil koşullarının bağımsız denetimi

**Eğitimde dört aday da dokuz stil koşulunu karşıladı.** Ayrılan 288 bölgeye geçince Prizm ve Iris 5, Amber ve Topaz 6 koşulu korudu. Hepsi genel etki alt sınırlarını korudu ve genel N1 hata üst sınırını aştı. N3 hatası her iki çiftte de V3, Helium ve Galena’dan yüksek çıktı. Tam güven ve iki ayrı yarı güven koşulunda Prizm ile Iris’in çıkışları aynıydı. Amber ile Topaz da kendi aralarında eşleşti.

## Tam güvenli son çıkış

Yerleşik durumda Helium ve Galena aynı görüntüyü veriyor. Son iki sütun aynı bölgedeki V3’e göre N1 ve N3 hatası artan bölge sayılarını gösteriyor.

| Bölüm | Yöntem | Y−X | Y−Q | Y−N1 | Y−N3 | N1 artan | N3 artan |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Eğitim · 96 | V3 | 13,9541 | 1,8034 | 7,4734 | 3,8852 | 0 | 0 |
| Eğitim · 96 | Helium, Galena | 14,0315 | 1,9405 | 7,4493 | 3,8754 | 20 | 67 |
| Eğitim · 96 | Prizm, Iris | 14,0447 | 1,9413 | 7,4464 | 3,9911 | 19 | 68 |
| Eğitim · 96 | Amber, Topaz | 14,0324 | 2,0309 | 7,2942 | 4,3459 | 24 | 87 |
| Ayrılmış · 288 | V3 | 14,3412 | 1,8266 | 7,6103 | 4,0588 | 0 | 0 |
| Ayrılmış · 288 | Helium, Galena | 14,5321 | 2,0694 | 7,6936 | 4,0500 | 61 | 204 |
| Ayrılmış · 288 | Prizm, Iris | 14,5761 | 2,0891 | 7,7251 | 4,1312 | 72 | 209 |
| Ayrılmış · 288 | Amber, Topaz | 14,5649 | 2,1711 | 7,5703 | 4,4858 | 97 | 248 |

Ayrılan bölgelerde Prizm’in N3 hatası Helium ve Galena’ya göre 152 bölgede, Amber’inki 206 bölgede arttı. Aynı karşılaştırmada N1 hatası sırasıyla 164 ve 188 bölgede arttı. Amber’in toplu N1 hatası yine de 0,1233 kod daha düşük çıktı. Bölge sayıları her gerilemeyi eşit sayarken toplu RMSE büyük hatalara daha çok ağırlık veriyor.

### Stiller arasında aktarım

Aşağıdaki sayılar 96’şar değerlendirme bölgesinden geliyor. Son sütun, ilgili stilde eğitimden kalan ortak kısıtlardan hangilerinin artık sağlanmadığını gösteriyor. Amber ve Topaz’ın daha sıkı iç N1 sınırıyla da sonuç aynı.

| Stil | Yöntem | Y−X | Y−Q | Y−N1 | Y−N3 | Kaçan koşul |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Standard | Prizm, Iris | 15,1371 | 2,2270 | 8,3173 | 4,6240 | N1 |
| Standard | Amber, Topaz | 15,0410 | 2,1889 | 8,0409 | 5,0406 | N1 |
| Natural | Prizm, Iris | 14,0219 | 1,9363 | 7,5572 | 4,0392 | X, Q |
| Natural | Amber, Topaz | 14,0406 | 2,0090 | 7,4602 | 4,2931 | X |
| Cinematic | Prizm, Iris | 14,5480 | 2,0940 | 7,2622 | 3,6748 | N1 |
| Cinematic | Amber, Topaz | 14,5958 | 2,3053 | 7,1846 | 4,0654 | N1 |

V3’e göre N1 hata farkı eğitimden değerlendirmeye Prizm’de 0,1418 ve Amber’de 0,1393 kod arttı. N3 hata farkı ise sırasıyla 0,0334 ve 0,0337 kod daraldı. En dar eğitim paylarından biri Natural’da Prizm’in Q sınırının 0,000369 kod üzerindeydi. Değerlendirmede aynı koşul 0,01192 kod aşağıda kaldı.

### Etkinin yönü, renk ve ayrıntı

288 bölgede ilk katkının RMS büyüklüğü 7,4762, ikinci katkınınki 5,9516 koddu. Son ek katkı Y−Q, ikinci katkı Q−P ve N3’e kalan N3−Q ile ayrı karşılaştırıldı. Renk ve ayrıntı hataları N3’e göre.

| Yöntem | Y−P | Y−Q | Son katkı ile Q−P kosinüsü | Son katkı ile N3−Q kosinüsü | Renk hatası | Ayrıntı hatası |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,6219 | 1,8266 | 0,8893 | 0,7019 | 2,7826 | 2,7047 |
| Helium, Galena | 7,6580 | 2,0694 | 0,7690 | 0,6675 | 2,7106 | 2,6661 |
| Prizm, Iris | 7,7086 | 2,0891 | 0,7897 | 0,6340 | 2,8544 | 2,6518 |
| Amber, Topaz | 7,5115 | 2,1711 | 0,6303 | 0,4885 | 2,7606 | 2,7493 |

Amber’de son katkı V3’ten daha büyük olmasına rağmen N3’e kalan yönle uyum daha düşük. Prizm’de N3 ayrıntı hatası V3’ten düşükken renk hatası daha yüksek. Amber’de renk hatası azalırken ayrıntı hatası arttı.

### Yarı güvenli son çıkış

Her hücredeki iki sayı sırasıyla slot 0 ve slot 1 ölçüleri. Sapma her yöntemin kendi tam güvenli çıkışına göre hesaplandı.

| Yöntem | Sapma | Y−N1 | Y−N3 | N3 renk hatası | N3 ayrıntı hatası |
| --- | ---: | ---: | ---: | ---: | ---: |
| Helium | 2,1204 / 1,8848 | 9,3306 / 9,2054 | 3,7806 / 3,3246 | 2,7518 / 2,6054 | 2,7280 / 2,7877 |
| Galena | 0,6168 / 1,0107 | 7,7598 / 8,3259 | 4,0512 / 3,6451 | 2,8352 / 2,5171 | 2,6167 / 2,6424 |
| Prizm, Iris | 2,2348 / 2,4396 | 8,2136 / 7,6936 | 4,8941 / 4,5383 | 3,3889 / 3,7961 | 2,9740 / 3,2330 |
| Amber, Topaz | 1,9822 / 2,7677 | 8,0300 / 7,2966 | 5,2923 / 4,6063 | 3,4687 / 3,7607 | 3,1897 / 3,0184 |

Yeni yöntemlerin her iki slotta da N3 renk ve ayrıntı hatası tam güvendeki değerlerinin üzerine çıktı. Amber’in ikinci slottaki N1 hatası 7,2966’ya inerken X’e göre etkisi 13,5989’a düştü.

## Yöntem

[Ölçüm betiği](spectrumenergy.py) üç stilin her birinde 32 eğitim ve 96 değerlendirme bölgesini ayırıyor. Eğitim bölgelerinin sıfırdan başlayan satır ve sütunları (2i+j) mod 4 = 0 koşulunda. Her bölge 108 × 108 merkez içeriyor. X giriş, P birinci geçiş, Q ikinci geçiş, Y ise yöntemin sınırlama sonrası çıkışı. N1 ve N3 ayrı görüntü hedefleri. Adayın girdileri yalnız X, P, Q ve belirtilen güven koşulu.

Dört aday [e9016dda sürümünde](spectrummodel.py) sabitlendi. Prizm ve Iris 32 katsayı, Amber ve Topaz 44 katsayı kullanıyor. Her çiftin yalnız geçmişten gelen ortak kanal düzeltmesinin sınırlandırılması farklı. Geçmiş devre dışı olduğundan her çift için son çıkış dizilerinin eşitliği de sınandı.

Genel eğitim koşulları RMS(Y−N1) ≤ 7,46, RMS(Y−X) ≥ 14,03 ve RMS(Y−Q) ≥ 1,94. Her stil için N1 sınırını o stilin RMS(Q−N1) değerinin eğitimdeki genel RMS(Q−N1) değerine oranıyla çarptık. X ve Q alt sınırlarında aynı işlem RMS(Q−X) oranıyla yapıldı. Bu hesabı [önceki kaydın](evidence/energy_gap.json) kontrol satırlarından yeniden kurup [stil bütçelerinin](evidence/stylebound.json) dokuz değeriyle karşılaştırdık. Üç stilde sınırların kare ortalamasının karekökü genel sınırı veriyor.

| Stil | N1 üst | X alt | Q alt |
| --- | ---: | ---: | ---: |
| Standard | 7,689935 | 14,044249 | 1,941970 |
| Natural | 7,654390 | 14,089497 | 1,948227 |
| Cinematic | 7,016411 | 13,955925 | 1,929757 |

Amber ve Topaz için öğrenmede N1 üst sınırı ayrıca 7,34 alınmıştı. Bu iki yöntemin N1 stil sınırları da 7,34/7,46 oranında küçültüldü. [Ölçüm kaydının](evidence/energy_spectrum.json) `internal` alanı bu ek durumu, `relative_passes` ise herkes için ortak 7,46 sınırını kullanıyor. Eşik kararlarında yuvarlanmamış değerler kullanılıyor. Değerlendirmede eğitim sınırları sabit tutuldu. Bu bölümdeki sayımlar, eğitim koşullarının aynı sahnenin ayrılmış bölgelerine ne ölçüde taşındığını gösteriyor. Üç stil aynı sahnenin konumlarını paylaşıyor.

### Etki ve hata

Bütün uzaklıklar 8 bit kod ölçeğinde, son kayan noktalı RGB üzerinde hesaplanıyor. X, P ve Q sütunları Y’nin bu üç görüntüden RMS uzaklıkları. Yönler, ilgili dizilerin bütün RGB bileşenleri tek vektör olarak alınarak hesaplanan kosinüsler. +1 aynı, −1 ters yönü gösterir. Sıfır uzunlukta yön tanımsızdır.

- `XY_XP` toplam etkiyi ilk katkıyla karşılaştırır.
- `XY_XQ` toplam etkiyi ilk iki katkının toplamıyla karşılaştırır.
- `PY_PQ` ilk geçişten sonraki değişimi ikinci katkıyla karşılaştırır.
- `QY_PQ` son ek katkıyı ikinci katkıyla karşılaştırır.
- `QY_QN3` son ek katkıyı N3’e kalan değişimle karşılaştırır.

Renk hatası R−G ve B−G farklarının ortak RMS hatası. Ayrıntı hatası parlaklık hatasının yatay ve dikey komşu farklarının ortak RMS değeri. Komşuluklar bölge sınırını geçmiyor. [Kayıttaki](evidence/energy_spectrum.json) `gradient` çıkışın kendi gradyan büyüklüğü. `N3_detail` ve `N1_detail` ise ilgili hedefe göre gradyan hatası.

### Güven ve aktarım

Tam güvenli, geçmişsiz koşulda her bölge için V3, Helium ve Galena etkileri [önceki 29 yöntemin sonuçlarıyla](evidence/energy_gap.json) denetleniyor. Eşli gerileme sayacı, aynı bölgedeki ortalama kare hatanın karşılaştırma yöntemini 10⁻⁹’dan fazla aşmasını sayıyor. `paired_shift`, aday ile karşılaştırma yöntemi arasındaki RMSE farkının değerlendirmede eğitime göre değişimini veriyor. Pozitif değer karşılaştırma yöntemine göre gerilemedir. Tek sahne üzerindeki bu fark tek başına aşırı uyumu kanıtlamaz.

Her iki slotta da güven 0,5 alınarak X, P, Q sabit tutuldu ve katkı geçmişi kapatıldı. Yeni adaylarda slot 0 için f = P−X, slot 1 için f = Q−P. Yarı güvende P ve Q, X’e iki kez f eklenerek elde edilen ara görüntülerle yarı yarıya karıştırılıyor. Sınırlar özgün Q etrafında uygulanıyor. Helium ve Galena ise kendi önceki güven karışımlarını kullanıyor. `shift` tam güvenli son çıkıştan RMS sapma, `changed8` RGB8’e yuvarlamadan sonra farklı piksel sayısı. V3 burada tam güvenli sabit görüntü kontrolüdür. Bu deney hareketli dünyada eksik katkının gerçek değerini veya yeniden izdüşüm hatasını ölçmüyor.

## Tekrarlama

Odak dizininde `DATA` dokuz JPEG’in bulunduğu dizin. [Yedi birim testi](test_spectrumenergy.py) sınırları, veri ayrımını, yön hesaplarını, ölçüleri ve iki slotu sınar. İkinci komut ölçümü yeniler. Son komut yalnız kaydı denetler.

```sh
OPENBLAS_NUM_THREADS=1 python3 -B test_spectrumenergy.py
OPENBLAS_NUM_THREADS=1 python3 -B spectrumenergy.py "$DATA"
OPENBLAS_NUM_THREADS=1 python3 -B spectrumenergy.py
```
