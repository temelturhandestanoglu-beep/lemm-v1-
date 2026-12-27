# 20. seri ön elemesi · Renk farkına dik bir düzeltme

**Dört model geçerli aralık içinde eğitilince N1, X ve Q koşullarının tamamını karşıladı. Dördünde de N3 hatası aynı eğitim bölgelerindeki V3 değerinden yüksek.** Yeni görüntüleri bu modellerin seçimine açmadık. Bu deney yalnız eğitimdeki 96 bölge ve 1.119.744 merkez için CPU hesabı.

## Neden dik yön?

[Giriş rengini eklemek](CHROMAGATE.md) bazı doğru renkleri zayıflattı. O(Y) = (R−G,B−G) ve u = O(Q) olsun. v = (−u₂,u₁) seçilirse u·v = 0. Düzeltmenin renk bileşeni k v olduğunda ‖u + k v‖² = ‖u‖² + k² ‖v‖². Böylece bu iki farkın sürekli büyüklüğü azalmaz. Renk açısı yine değişebilir. Bu özellik renk doğruluğu veya saklanmış kodlarda aynı büyüklük garantisi vermiyor.

Y = Q + g·1 + h. Ortak g için [Larch’ın 16 terimi](GROVE-PLAN.md) baştan eğitildi. h kanal ortalaması sıfır olan, O(h) = k v koşulunu sağlayan vektör. s = Q−X ve t = (Q−P)−(P−X). Her z ∈ {s,t} için k, O(z) ile v veya u iç çarpımının ‖u‖² + (c/255)² değerine bölümünden türetiliyor. c ∈ {4,16}. Tek terim yalnız s’nin v bileşenini kullanır. İki terim s’nin iki bileşenini, dört terim t’yi de, sekiz terim her iki ölçeği de kullanır.

Her kanalda lo ≤ g + λ h ≤ hi şartı gerekiyor. λ için [0,1] aralığında en büyük değeri seçiyoruz. hⱼ > hᵢ olan her ikili için λ ≤ (hiⱼ−loᵢ)/(hⱼ−hᵢ). Ardından ortak g değerini izin verilen üç aralığın kesişimine taşıyoruz. Bu işlem sabit RGB sınırlarına uyar. Her aşamada X ≥ 14,03 ve Q ≥ 1,94 zorunlu kalır. Kodlama sonrası da aynı eşikler sınanır.

## Birinci arama

[Ham izdüşüm](tangentfit.py) için her çözümün ilk ağırlıkları 1/8192 adımına yuvarlandı. Tablodaki N3 ve X sürekli yasal çıktıda. Sonraki iç sıkılaştırmada sekiz denemenin tamamında kısıtları karşılayan doğrulanmış bir çözüm bulunamadı. Bu sonuç model sınıfının olanaksızlığını kanıtlamaz.

| Yön | 7,46 X | 7,46 N3 | 7,38 X | 7,38 N3 |
|---:|---:|---:|---:|---:|
| 1 | 13,90571 | 4,04427 | 13,85551 | 4,31484 |
| 2 | 13,94395 | 4,02039 | 13,90615 | 4,28425 |
| 4 | 13,95028 | 3,99542 | 13,92218 | 4,22792 |
| 8 | 13,94960 | 3,99063 | 13,92213 | 4,22388 |

## İkinci arama

[Geçerli aralığı da gören çözücü](tangentsolve.py) her pikselde dik eksen üzerindeki bir koordinatı, sonra ortak parlaklığı sınırlar. Sınırda olmayan yerlerde doğrusal türev kullanır. Parlaklık bir kanalın sınırına denk geldiğinde g’nin kendi türevi sıfır, renk koordinatına göre türevi o kanalın eksen değerinin ters işaretlisidir. İki bağımsız sınavda ham ve sınırlı RMS ile sayısal türevleri kontrol ettik.

SLSQP aramasında doğrusal kare hata 96 bölgenin tamamından hesaplanır. Yasal aralık düzeltmesinin kare hataya ek etkisi stil başına tohum 751076 ile tek akıştan çekilen 15.552 merkezde kestirilir. Her çözümün **her turunda** yuvarlanmış katsayıları 96 bölgenin tamamında yedi aşamada yeniden değerlendirip yalnız eksik koşulları içeri doğru sıkılaştırdık. Örneklem puanı kabul için kullanılmadı. İlk dört denemenin hepsinde X eksiği vardı.

| Yön | N1 sınırı | Tur | N1 | X | Q | N3 | RGB8 N3 | RGB8’de norm azalan |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 4 | 7,46 | 2 | 7,45375 | 14,03009 | 2,17196 | 4,08096 | 4,08933 | 202.421 |
| 4 | 7,38 | 3 | 7,37318 | 14,03094 | 2,40824 | 4,44192 | 4,44884 | 207.292 |
| 8 | 7,46 | 2 | 7,45457 | 14,03079 | 2,16772 | 4,07011 | 4,07861 | 201.692 |
| 8 | 7,38 | 2 | 7,37388 | 14,03045 | 2,39498 | 4,42382 | 4,43082 | 208.030 |

Aynı [eğitim görüntülerinde V3](GROVEENERGY.md) için sürekli N3 değeri 3,8852. En iyi 4,07011 bunun gerisinde. Q’ya göre büyüklüğü düşen piksel sayısı ham ve yasal sürekli çıktıda sıfır. FP16 → RGB8 adımında farklar doğdu. Koruyucu yuvarlama da en iyi modelde 201.272 azalmayı önleyemedi. Bunlar sabit karede Q’ya göre sayılar. V3 sabitken oluşan zamansal sıçrama sayısı ayrı bir ölçü.

[İdeal dik yön ve yasal aralık](TANGENTBOX.md) N1 = 7,46 için yaklaşık 3,11225, N1 = 7,38 için 3,34536 veriyor. Mevcut en iyi geçerli modellerle farklar 0,95786 ile 1,07846 kod. İdeal hesap hedefe doğrudan erişebiliyor. Bu farkın tamamını geri kazanmayı beklemek için kanıt yok.

## Üçüncü arama

[Pozitif radyal yön](radialfit.py) renk farkını azaltmadan büyütme serbestliği ekliyor. O(h) = k v + r u, r ≥ 0. Böylece norm karesindeki 1 katsayısı (1+r)² olur. Ortak λ aynı kaldığı için yönlerin oranı korunur. s, Q−P ve t’nin O(Q) ile iç çarpımının iki işaretli yarısı ve iki ölçek ile toplam on iki seçenek var. 0, 1 ve 4 dik terimde iki bütçeyle 72 ham çözüm tarandı. Pozitif katsayılı 25 çözümden grup başına en düşük ham N3’ü veren altısı seçildi. Altısında da yedi aşamalı denetim X’i kaçırdı. Dört dik terimde ilk X açığı 0,07527 ve 0,10251. Doğrudan doğrusal sıkılaştırma burada da yeterli olmadı.

[Ham denemeler](evidence/tangentfit.json) · [Yasal aralıkla eğitim](evidence/tangentsolve.json) · [Radyal yönler](evidence/radialfit.json). Aynı sırayla `python3 -B tangentfit.py`, `python3 -B tangentsolve.py` ve `python3 -B radialfit.py` arşivi denetler. Özgün JPEG dizinini her birine argüman olarak eklemek yeniden ölçer. Tek iş parçacıklı BLAS kullanın.
