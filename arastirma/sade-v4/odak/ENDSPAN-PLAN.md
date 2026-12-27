# Tek kanalın iki uç arasındaki toplam adımı · ön kayıt

3,00 düzeyinde yalnız sentetik bir CPU tanısı. Görüntü, önceki sentetik sınav girdileri ve eğitim kullanılmayacak. [QSTEPS](QSTEPS.md) yuvarlanmış renk farklarını ve [SHIFTREACH](SHIFTREACH.md) bir hareketin iki uçtaki ortak kod seçimini inceledi. Burada tek kanalın 0–255 boyunca bütün çıktılarını, adım aşımının toplamını ve V3 sabit alt kümesini ayıracağız.

## Sabit girişler

Her yol boyunca X, P, Q’nun diğer iki kanalı, komşuluk ve güven durumu sabit. Tümü tamsayı RGB kodları. X için dörder koyu ve açık renk seçildi.

- Koyu merkezler (8,8,8), (6,15,24), (26,12,5), (18,28,10).
- Açık merkezler (247,247,247), (229,241,250), (250,231,213), (224,248,211).

Her X için ölçekler 2, 12, 26 kod. Her ölçekte (a,b) yönleri aşağıdaki dört çift. P = kırp(X+ölçek·a), Q* = kırp(P+ölçek·b). Kırpma aralığı [0,255].

| a | b |
|---|---|
| (1,1,1) | (1,1,1) |
| (−1,−1,−1) | (−1,−1,−1) |
| (1,−1,0) | (−1,0,1) |
| (0,1,−1) | (1,−1,0) |

Her kanalda ayrı ayrı Qⱼ = t, t = 0,…,255 taranacak. Q* yol üstündeki işaretli merkez. Toplam 288 yol, 73.728 çıktı ve artan yönde 73.440 komşu adım. Örtüşme veya kırpma sonucu yinelenen örneklerin ağırlıkları değişmeyecek. Bunlar saha sıklığı tahmini değildir.

## Çıktı ve sınır

Yöntemler V3, Shield, Hazel, Aspen, Olive ve Plum. Geçmişsiz, tam güven, sıfır açılma işareti, slot 0 ve düz X, P komşuluğu. V3 tek başına hesaplanacak. Başka hiçbir yönteme V3 değeri veya sabitlik maskesi verilmeyecek. Kutu sonrası FP64 ve önce FP16 sonra RGB8 çıktısı ayrı ölçülecek. Her yolda uçların gerçekten 0 ve 255 olduğu denetlenecek.

H(t) hareket eden kanaldaki çıktı, k(t)=H(t)−t. Her adımın ileri aşımı maks(ΔH−1,0), mutlak aşımı maks(|ΔH|−1,0). Uçlar sabitse ileri aşım toplamı k’nın toplam değişiminin yarısıdır. Bu miktar en az maks(k)−min(k), dolayısıyla en az maks|k| ve en az |k(Q*ⱼ)| kadardır. Mutlak aşım ayrıca ters yönde bir koddan büyük adımları kapsar. Olay sayısı ve taşan kod toplamı ayrı bildirilecek. Sayım toleransı 10⁻¹⁰ kod. Tam RGB adımı için en büyük mutlak kanal hareketi de sayılacak.

V3 sabitliği, V3’ün saklanmış üç kanalının da aynı kaldığı komşu adımlardır. Bu maske her iki ölçüm yolunda aynı olacak. Küresel alt sınır bu alt kümeye aktarılmayacak. Ardışık sabit adımların oluşturduğu her [u,v] koşusunda yalnız uçlar ve uzunluktan gelen maks(|H(v)−H(u)|−(v−u),0) alt sınırını ayrı toplayacağız. Koyu ve açık yollar, her kanal ve toplam ayrı tutulacak. Yöntem seçimi veya yeni bir geçiş eşiği yok.
