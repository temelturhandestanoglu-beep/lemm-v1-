# Çift Eksen · 2,00 · İşlemci ön kaydı

[Aralık](../PLAN.md) merkezde iki kare önceki eş faz bugünküyle aynıysa ve güven tam ise diğer fazı doğru sayıyor. Bu kabul, yalnız o fazın yanlış olduğu durumu kaçırıyor. [Tek ölçümden izdüşüm](../NORMPAIR.md) eğitim enerjisini korurken birçok merkezde gerçek etkiyi fazla küçülttü. Yeni soru, dört komşunun karşılıklı desteği ile yanlış merkezin kabulünü sınırlarken gerçek faz farkının korunup korunamayacağı.

## Öneri

F güncel artım, N onun paylaşımlı bellekteki kopyası, O eş fazın iki kare önceki artımı, G diğer fazın bir kare önceki artımı. X girdi, t yerel güven. H=G+(N−O)/2, D=H−N. Hesaplar RGB kodu ölçeğinde. K(v,a)=1−smoothstep(a,2a,‖v‖∞). Ardışık fark için iki kod, ölçümün uzamsal farkı için dört, giriş rengi için sekiz kod başlangıç ölçeği. Bunlar araştırma katsayısıdır. Geçme eşiği değiller.

Yatay ve düşey eksende dokuzar piksel uzaklıktaki karşılıklı ikişer merkez aynı işlemden geçer. Bir uç için t² K(N−O,2) K(X−X₀,8) K(N−N₀,4). Çift gücü iki uç değerinin küçüğü ile K(D₊−D₋,2) çarpımıdır. Faz farkı iki ucun aritmetik ortalamasıdır. Yatay ve düşey farkı güçleriyle ağırlıklandırıp d elde et. Güçler p,q ise iki eksenin destek ölçüsü max(p,q)−min(p,q)·(1−K(d₁−d₂,2)). Eksenlerin kuvveti eşitken uzlaşma yoksa dış desteği kaldır.

B=4+‖N₀‖∞. Dış desteği K(d,B) ile çarpıp w elde et. Geçerli merkez için ağırlık c=t₀² K(N₀−O₀,2) K(D₀,B) [(1−w)/2 + w K(D₀−d,2)]. Geçersiz veya görüntü dışı merkezde c=0. Taze artıma dokunma. Diğer faz tahmini cH₀+(1−c)(F+wd). İki gerçek post işlemi ve yuva sırası değişmeyecek. Tahmin geçmişe yazılmayacak.

## Sınama

[Özgün banka](../probe.py) ve [ölçüm kaydındaki](../probe.json) tüm girdiler, Rota, Aralık, basit tutma ve ölçüler yeniden doğrulanacak. Sekiz koşulda aynı RMS ve sıçramalarla birlikte etki normunun hedefin yarısına ulaşmadığı ve yönünün tersine döndüğü adresler sayılacak. İlk üç yaşta yüksek güven (>3/4) sayısı incelenecek.

Bu banka daha önce görüldü. Koyu çizginin yatayda eşleşen iki ucu olması bir avantajdır. Yalnız tanı için dört eksen konumu yerine mevcut dört çaprazı sırayla ikili olarak kullan. Ayrıca merkezin G hatasını dört uca da taşıyarak ortak yanlışlık riskini, tersine G farkı gerçekte doğruyken diğer gözlemler aynı olduğunda oluşan kaybı ölç. Bu ek bulgular sekiz koşulu değiştirmez. Sonuçlar görülünce ölçek, konum ve kabul kuralı ayarlanmayacak.
