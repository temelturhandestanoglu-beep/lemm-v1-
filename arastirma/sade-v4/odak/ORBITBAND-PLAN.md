# Dönüşün duyarlılığını sınırlama · ön kayıt

[Önceki ölçüm](GUARDPROBE.md) yalnızca ortalama hata kısıtının yerel değişimi sınırlamadığını gösterdi. Yeni soru, ilk iki geçişten yön öğrenmek için ham renkte bir kodluk hareketin büyümesini önceden sınırlayıp sınırlayamayacağımız. Bu çalışma yalnız 3,00 ve tam güvenli merkez için CPU tanısıdır.

## Yansıma ve iki parçalı eğri

a = P − X, b = Q − P, v = 2a + b, A = ‖a‖, B = ‖b‖. s = A² + B² + 3/255². Yeni terim m = (2bbᵀ − B²I)a / s. Etki yönünü b ekseni etrafındaki yansımadan çıkarır. Payda iki artımın enerjisini birlikte kullanır. Eski dönüş yaklaşımındaki b terimi ve tek taraflı payda kaldırılır.

Kanal renk yönü Q + F(a) − K(v) + γm. Düzeltme teriminin RGB ortalaması çıkarılır. Ortak parlaklık, önceki 16 bileşen ve m ortalamasından ayrıca öğrenilir. F ve K sıfırdan geçen, her kanalda aynı sürekli doğrusal parçalardan oluşur. Her ikisinin düğümleri −24, −6, 0, 6 ve 24 kod. Tasarımda V3 girdisi, uzamsal filtre ve geçmiş seçimi yoktur.

## Sabit X'te tek kanallı ham fark

∂ₐm = (2bbᵀ − B²I)(I − 2aaᵀ/s)/s. Normu en çok B²/s. B > 0 için b = Be, a = ce + r, h = te + y ve r,y eksene dik olsun. O zaman

    ∂ᵦm[h] = (2B/s) ((1 − B²/s) t (ce − r) + cy + (r·y)e).

İki terim dik. İkincinin normu en fazla A‖y‖. Türevin normu en çok 2AB/s. B = 0 için sıfır. Böylece ∂ₐm − k∂ᵦm normu en çok (B² + 2kAB)/s ≤ λ(k) = (1 + √(1 + 4k²))/2. Son eşitsizlik iki boyutlu simetrik matrisin en büyük özdeğerinden gelir.

R−G ve B−G satır normları √2. Her olası F eğimi u ve K eğimi w için, 0 ≤ u,w,γ ≤ 1 şartına ek olarak

    P             |u − w| + √2 λ(1) γ ≤ 1
    Q             |1 − w| + √2 γ ≤ 1
    P ve Q ters   |u − 1| + √2 λ(2) γ ≤ 1

koşulları yeterlidir. Düğüm aralarında türevi tüm değişim boyunca bütünleştirmek sonlu adımı kapsar. Ortak parlaklık iki renk farkından düşer. Bu sınırlar tek RGB kanalı, hareketli X, geçersiz geçmiş, kutu, FP16, RGB8 veya algısal kalite için geçerli bir garanti değildir.

## Karar öncesi deney

- Geçmişle aynı 96 faz sıfır eğitim bölgesi, 16.384 sentetik örnek ve yedi gösterimde 15'er katı koşul. Ortalama eğitim hatasında 0,002 güvenlik payı. En çok altı deneme. Katsayılar 1/8192 adımına yuvarlanır. Yuvarlama sonrasında eşitsizlikler yeniden denetlenir. Türev sınırlarında sıfırdan farklı dönüş için 4/8192 iç pay bırakılır.
- Sırasıyla γ sıfır kontrolü, serbest γ, en az 1/32 ve en az 1/16. Sıfır kontrolünde K yine öğrenilir. En küçük saklanmış sentetik RMS, yalnız 105 koşulu ve analitik denetimi geçip çözücü yakınsayan sıfırdan farklı denemeler arasından seçilir. Serbest model sıfırı seçerse ayrıca kaydedilir. Seçim başarısızsa sınırlar gevşetilmez.
- Katsayılar kaydedildikten sonra [eski renk bankası](GUARDPROBE.md) üzerinde P, Q ve ters hareket ile dört gösterim ayrı karşılaştırılır. Eşikler aynı kalır. Ek olarak türev formülü bağımsız sayısal fark ve düğüm geçişleriyle kontrol edilir. Yeni bir hareket sınavının girdileri seçim için kullanılmaz. Bu sonuçların hiçbiri üretim kararı değildir.
