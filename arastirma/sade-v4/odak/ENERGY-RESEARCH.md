# İki katkı birbirinden ayrıldığında ne öğrenebiliriz?

[Glade ölçümünde](GLADESURFACE.md) hem ışık açılırken hem de karakterin gerisinde yeni bir duvar görünürken iki katkı arasındaki enerji eşitsizliği artabildi. İkinci ağda, düz duvardaki 60 kare/sn yürüyüşte düzeltme yalnız bir fazda etkinleşti. Çoğu zamansal kayıp bu ek adımın bir sonraki karede kapanmasıyla oluştu. Bu bulgu, farklı geçişlerde üretilen iki katkıyı birbirinin güvenilir zaman örneği saymanın riskini gösteriyor.

## Yayın ve açık uygulama

Schied, Peters ve Dachsbacher’in [Gradient Estimation for Real-Time Adaptive Temporal Filtering](https://cg.ivd.kit.edu/publications/2018/adaptive_temporal_filtering/adaptive_temporal_filtering.pdf) çalışmasının 3. bölümünde önceki yüzey örneği ileri taşınıyor ve aynı yüzey noktası aynı rastgele sayı dizisi ile yeniden gölgelendiriliyor. Amaç örnek konumu veya gürültü değişiminin aydınlanma sanılmasını önlemek. Küçük bölgelerdeki değişimlerin örnek yoğunluğuna etkisi ve kararlı konum gereksinimi 5. bölümde açıklanıyor. Bu proje o eşlenmiş ışın örneklerine sahip değil.

NVIDIA’nın açık [Q2RTX yüksek frekans ve yansıma hesabı](https://github.com/NVIDIA/Q2RTX/blob/master/src/refresh/vkpt/shader/asvgf_gradient_img.comp#L45-L54), parlaklık farkını daha yüksek parlaklığa bölüp küçük değişimlerin etkisini kareyle azaltıyor. [Zamansal aşama](https://github.com/NVIDIA/Q2RTX/blob/master/src/refresh/vkpt/shader/asvgf_temporal.comp#L301-L326) farklı bileşenlerin geçmiş uzunluğunu ve karışımını ayrı ayarlıyor. GitHub’da okunan dosyaların nesne kimlikleri sırasıyla `45316a02381ed5a54194030dd7727b714745021d` ve `f3a4cd612ba2ca4203f590d60200c6dba8b100a9`. Bu koda bakarak Witcher karşılaştırmasındaki kapalı NVIDIA modelinin aynı hesabı yaptığını söyleyemeyiz.

## Deney tasarımı

Güncel katkı f ve öteki katkı r için F = f·f, R = r·r. [İlk enerji düzeltmesi](GLADE-PLAN.md) k yalnızca F > 2R + c ve geçmiş geçersizken pozitif olabiliyor. Bu kural yeterli ayrım sağlasa bile sonuç bir sonraki fazda kaybolabilir. Normalleştirilmiş farkın karelenmesinden esinlenen iki bağımsız ek tanı var.

1. ρ = maks(0, 1 − √(R / maks(F, ε))). Ek pay kρ². Öteki katkı çok küçükse ek pay korunur. Katkılar birbirine yaklaştıkça, özellikle faza göre işaretin değişebildiği bölgede ek pay azalır.
2. Aynı gözlemlerle ek pay k². Küçük k değerleri için daha yumuşak bir başlangıç verir, öteki katkının sıfır olduğu durumda bile k’yı değiştirebilir.

Bu deneyler 3,00’ın ortak renk ve parlaklık hesabını, örnek sayılarını, olağan eksik katkı onarımını ve çıkış kutusunu değiştirmiyor. İki farklı ağ geçişinin enerji farkı doğrudan ışık değişimi ölçümü değildir. Hem aydınlanmada kaybedilen kazancı hem de harekette elde edilen farkı ayrı ölçmek gerekiyor. Parlama, yansıma, yanlış vektör ve farklı hızlar için tek bir eşik garantisi yok.
