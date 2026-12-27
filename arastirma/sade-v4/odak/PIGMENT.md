# Pigment · İkinci geçişi düzeltme hesabından çıkarma

**Sekiz kuralda da 15 koşulun tümünü karşılayan bir ham çıktı yok.** En küçük sayısal alt sınır SplitX’te serbest eğimle 0,117707 kod². Eğimler [0,1] arasında tutulduğunda en kötü ihlal 0,15952691 ile 0,15952693 kod² arasında. Bu skor bir RMS değeri değildir. Her koşul için ölçülen ve istenen hata kareleri arasındaki farkın, ihlal yönü pozitif alınarak hesaplanan en büyük değeridir.

[Deney](pigment.py) yalnız 3,00 düzeyinde üç stilin sıfırıncı fazındaki 96 eğitim bölgesini kullandı. Y = Q + g(X,P)·1 + C(d(X,P)). X giriş, P ve Q ilk iki ara görüntü, C kanal ortalamasını çıkartır. **Q yalnız çıkış tabanı ve karşılaştırma için kullanıldı.** Parlaklık g için [ilk 40 özellik](slopefamily.py) sabit. Katsayılar her kuralda yeniden öğrenildi. Stil etiketi ve V3 görüntüsü özelliklere girmedi.

Renk d için [Signed](sprigfit.py), P−X değerini −24, −6, 0, 6 ve 24 kodda altı doğrusal parçaya ayırıyor. Base tek ortak eğri, Split her kanala ayrı eğri kullanıyor. Diğer kurallar iki eğriyi (1−u) ve u ağırlıklarıyla karıştırıyor. X, 0–1 ölçeğinde kanal değeri, Dark için u = 1/(1+8X), X kuralında u = X, Sat için u = ‖C(X)‖² / (‖C(X)‖² + (18/255)²). Koşullu karışımda X sabit tutulduğundan her parçanın eğimi yine [0,1] içinde.

## Sonuçlar

[Stylepair](STYLEPAIR.md) içindeki `no_loss` koşullarını kullandık. Üç stilde ayrı ayrı N1 ve N3 hataları V3’ü aşmamalı, X ve Q etkileri V3’ün altına düşmemeli. Birleşik eğitimde N1 ≤ 7,46, X ≥ 14,03 ve Q ≥ 1,94. Son sütun, kaydedilen eğimlerle doğrudan hesaplanmış bir üst sınır. Tablodaki alt sınırlar aşağı, örnek ihlalleri yukarı yuvarlandı.

| Kural | Renk katsayısı | Serbest alt sınır | [0,1] alt sınır | [0,1] örneği |
| --- | ---: | ---: | ---: | ---: |
| Base | 6 | 0,27110379 | 0,27110379 | 0,27110380 |
| Split | 18 | 0,21920678 | 0,22016966 | 0,22016967 |
| Dark | 12 | 0,14257076 | 0,20228525 | 0,20228526 |
| X | 12 | 0,14654342 | 0,17838131 | 0,17838132 |
| Sat | 12 | 0,20692935 | 0,23834662 | 0,23834663 |
| SplitDark | 36 | 0,12354472 | 0,17903979 | 0,17903980 |
| SplitX | 36 | 0,11770741 | 0,15952691 | 0,15952693 |
| SplitSat | 36 | 0,13538145 | 0,17572608 | 0,17572609 |

Base için SLSQP durum 8 ile durdu. İlk denemenin başarısızlık kaydı korundu. Yeniden hesaplanan noktanın en kötü ihlali ve ikil alt sınırının farkı 7 × 10⁻¹⁰ kod² altında. Olanaksızlık sonucu çözücünün çıkış durumuna dayanmıyor.

## Denetim

Bir kısıtın karesel ihlali gᵢ ise maks gᵢ ≥ Σ λᵢ gᵢ, burada λᵢ ≥ 0 ve toplamı 1. Renk eğimi c için ayrıca α(−c) + β(c−1) terimleri eklenebilir. α ve β negatif olmadığında bu ek, kutu içinde pozitif olamaz. Ağırlıklı formun katsayı bloğunun pozitif tanımlılığını denetleyip kare tamamlayarak tüm katsayılar üzerinde alt sınır elde ettik. Bunlar kayan nokta aritmetiğindeki sayısal sınırlardır. Son RGB sınırlaması, saklama veya farklı özellik uzayları için genellenemez.

[Kayıt](evidence/pigment.json) sekiz stil matrisi takımını, iki çözümün ağırlıklarını ve ikil çarpanlarını içeriyor. [Testler](test_pigment.py) Signed dilimlerini, başlangıç uzayının tüm genişletmelerde yeniden elde edilmesini, renk eğimini, sentetik RGB ile Gram eşitliğini, ikil kutu hesabını ve kayıt bozulmalarını sınar. Odak dizininde son iki komut JPEG’leri açmaz.

```sh
source /workspace/scratch/env.sh
DATA=/workspace/scratch/data
taskset -c 1 python3 -B pigment.py "$DATA"
taskset -c 1 python3 -B pigment.py
taskset -c 1 python3 -B test_pigment.py
```
