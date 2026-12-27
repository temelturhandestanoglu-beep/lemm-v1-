# Üç harekette bir kod sınırı

**Önceki geçişteki değişim, son geçişteki değişim ve aynı kanalda ters değişim için yeni bir hesap.** [Arbor](ARBOR.md) yalnız birincisine sürekli güvence veriyordu. Bu hesap üçü için de başlangıçta bir kod sınırı veriyor. [Asıl ölçüm](evidence/sprigstep.json) kutu ve saklama işlemlerinin bu güvenceyi nerede bozduğunu gösteriyor. Yazılım araştırması, düzey 3,00. Gerçek gölgelendirici maliyeti ölçülmedi.

## Model

X giriş, P ara görüntü, Q son görüntü. Y = Q + g · 1 + C(f(P−X)). C kanal ortalamasını çıkarır. g önceki 16 terimli parlaklık kestiricisidir. f her kanalda aynı, sıfırda sıfır, sürekli, parçalı doğrusal ve eğimleri 0 ile 1 arasında.

X sabitken P’nin tek bir kanalını +1 oynatınca o kanaldaki f değişimi a ∈ [0,1]. Yalnız Q değişirse adım 1. Aynı kanalda P artıp Q azalırsa a−1 ∈ [−1,0]. C’nin çıkardığı ortalama ve g, kanal farklarında yok olur. Ters yönde aynı ispat geçerli. Bu ispat bir pikselin baştaki renk farklarıyla sınırlıdır. RGB kutusunun sınırları Q ile değişir.

[12 eğitim koşulu](evidence/sprigfit.json) faz 0’da 96 bölgede çalıştı. Linear tek eğim. Soft 3, 9, 24, 56 ve Dark 1, 3, 7, 15 kodda yön değiştirir. Bu ikisi mutlak değer için hesaplanır ve işaret geri verilir. Signed negatif ve pozitif değişimleri −24, −6, 0, 6, 24 kod kesme noktalarıyla ayrı öğrenir. [Uygulamada](sprigfit.py) önce negatif olmayan eğim şartı altında çözülür. Sonra 1/8192 ızgarasına getirilmiş her eğim üst sınır bakımından da sınanır. Dört aile üç farklı N1 bütçesinde yedi eğitim aşamasını geçti. Bu tarama 1’i aşan eğimler için yeniden çözüm iddiası taşımıyor.

## Önce ve sonra

[Her hareket](sprigstep.py) 32.768 × 6 yönde doğrulandı. Ham başlangıçta hiçbir yönde bir kodu aşan renk adımı görülmedi. Sonraki sayılar V3’ün iki saklanmış renk farkının da değişmediği alt kümeye ait.

| 7,46 bütçesinde Signed | Sınırsız | RGB kutusu | FP16 | 8 bit |
|---|---:|---:|---:|---:|
| P | 0 | 0 | 0 | 438 |
| Q | 0 | 2 | 856 | 268 |
| Ters | 0 | 1 | 15 | 267 |

En düşük sürekli eğitim N3 değeri Signed ile 3,80926. Q zaten N3 iken renk normu 30.118 merkezde azaldı. [Glade Joint](GLADE-PLAN.md) aynı N1 sınırında 2.558 merkezde kayıp veriyordu. N3 ortalamasındaki iyileşme bu riski karşılamıyor.

## Parlaklıktan bağımsız tamsayı fazı

[İkinci deney](sprigcell.py) önce Q + f(P−X) değerini kanallarda ayrı ayrı en yakın koda yuvarlıyor. Tam yarımda yukarı yönlü seçim her tam sayı ötelemesiyle uyumlu. İstenen kanal farkları bu kodların farklarıdır. Böylece bir kanalda yukarıdaki sınırlı değişimler, kutu yokken herhangi bir parlaklık kestiriminden bağımsız olarak en fazla bir tam kod değişir. Split sürümü Q ve f değerlerini toplamadan önce ayrı ayrı yuvarlar. Düz girişte birebir özdeşlik korunur.

[Cell’in](CELL.md) kutu içinde erişilebilir en iyi tam sayı çözümü ve güvenli taşıması bu yeni hedefe uygulandı. İlk deneyden farklı olarak ek terim renk farkları belirlendikten sonra taşınıyor. Tek geçiş P için V3 sabitken 162.196 yön, Q için 2.424 yön kaldı. Her hareketin kendi sabit alt kümesi kullanıldı.

| Toplamı yuvarlama | P / Q / Ters, son olay | P / Q / Ters, ham taşıma | Yedi aşama |
|---|---|---|---|
| Signed 7,46 | 0 / 2 / 1 | 122 / 481 / 277 | Geçti |
| Signed 7,43 | 0 / 3 / 2 | 154 / 464 / 269 | N1 kaybı |
| Linear 7,46 | 0 / 0 / 0 | 74 / 492 / 359 | X ve Q kaybı |
| Linear 7,43 | 0 / 2 / 1 | 101 / 465 / 359 | N1 kaybı |

[İki saklama yolunun kaydı](evidence/sprigcell.json) başlangıç hedefinin, erişilebilir kodun ve gerçek taşıyıcının farklı olabildiğini gösterir. Linear 7,46’nın üç sıfırı tek başına bir geçiş sağlamıyor. Signed 7,46 küçük payla X şartını korudu. İki yöntemde de ham aşımlar oluştu. Ortak kaymanın parlaklık etkisi, farklı yuvarlama kipleri ve ölçülen renk kayıpları ayrıca denetlenmeli. Bunlar 21. seride denenen dört adayın sonuçlarına eklenmedi.
