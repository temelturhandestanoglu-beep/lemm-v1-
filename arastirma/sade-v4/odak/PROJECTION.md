# RGB sınırlarında ortak kaydırma

[İlk tek kod deneyinde](SENSITIVITY.md) X ve Q sabitken P değişse de 32 boyutlu Horizon hesabının renk farkları son sınırlamadan önce sabit kaldı. Üç kanalı bağımsız sınırlamak bu özelliği bozdu. Burada aynı sınırlar içinde, kanal farklarının değişimini en aza indiren kapalı çözümü denedik. Bu ek hesap dört adayın ölçülen shader’larını değiştirmedi.

## Matematik

İstenen RGB düzeltmesi d, önceki kodun izin verdiği kanal aralıkları [lᵢ, hᵢ]. z bu kutuda kalacak şekilde ‖z−d−t(1,1,1)‖² toplamını z ve ortak kayma t üzerinden en aza indir. Sabit t için çözüm d+t'nin kanallara göre kırpılmasıdır. Sabit z için t, üç kalıntının aritmetik ortalamasıdır. Amaç fonksiyonu bu ortalama çıkarıldıktan sonraki hata enerjisini, yani RGB farklarının bozulmasını ölçer. Birden fazla sıfır hatalı çözüm varsa t için sıfıra en yakın olanı seç.

Her kanal için aralık Aᵢ = [lᵢ−dᵢ, hᵢ−dᵢ]. Ortak kesişim boşsa, en büyük alt sınır L ve en küçük üst sınır U farklı kanallardan gelir. m = (L+U)/2. Üçüncü aralık m’yi içeriyorsa t = m. İçermiyorsa m’yi üçüncü aralığa kırp ve bu değeri L ve U ile birlikte ortala. Sonuç iki uç sınır arasında kaldığı için etkin küme değişmez. Her iki durum da m’nin üç aralığa ayrı ayrı kırpılıp ortalamasının alınmasıyla hesaplanabilir. Üç kanal varsayımı önemli.

[Uygulama](rgbprojection.py) ve [testler](test_rgbprojection.py). Rastgele 4.000 kutuda geçerlilik, kutudaki doğrusal yönler için birinci derece eniyilik koşulu, ortak kayma altında renk farklarının değişmezliği ve tam doygun kanallar sınandı.

## Sınır sonrası tekrarı

Aynı eğitim bölgeleri, aynı dört katsayı dizisi, aynı 6.614.692 P değişimi, aynı 4.892.795 renk sabit V3 karşılaşması. N1 en çok 7,46. X ve Q sırasıyla en az 14,03 ve 1,94 olmalı. [Ölçüm](evidence/projectiontest.json).

| Yöntem | N1 | X | Q | N3 | Yeni adım | Eğitimde sonuç |
|---|---:|---:|---:|---:|---:|---|
| Basalt | 7,51445 | 14,09951 | 2,01475 | 3,94585 | 0 | N1 sınırını aştı |
| Lumen | 7,45472 | 14,03906 | 1,94311 | 3,90323 | 0 | Üç koşul sağlandı |
| Helium | 7,45078 | 14,03223 | 1,93267 | 3,87375 | 0 | Q etkisi yetersiz |
| Horizon | 7,44849 | 14,03082 | 1,93060 | 3,85273 | 0 | Q etkisi yetersiz |

Sınır sonrasındaki ham renk duyarlılığı dördünde de 10⁻¹² altında kaldı. Yalnız P değişiminde ölçülen bu özelliğin Q hareketi veya geçmiş katkısı açıkken süreceği çıkarılamaz. Dört tanıdan üçü eğitim sınırlarını ihlal etti. Yöntem mevcut adayların yerine geçirilmedi. Sonraki seride uzayın kendisi bu projeksiyonla birlikte öğrenilmeli ve Q etkisi korunmalı.

Tekrar için Odak dizininden `python3 -B projectiontest.py "$DATA"` ile ölçün. Veri yolu vermeden kayıt doğrulanır. `python3 -B -m unittest test_rgbprojection` eniyilik denetimidir.
