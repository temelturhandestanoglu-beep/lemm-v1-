# 1.5.7 — reddedilen FG yüzey ağırlıklandırması

Bu klasördeki shader ve host sabitleri araştırma kanıtıdır. Ürün bunları yüklemez.

Dört hareket donor'unu point-depth yüzeyine göre ağırlamak iki farklı yüzeyin hareketini karıştırmayı azalttı. Ancak aynı yöntem sürekli eğimli veya eğri yüzeyde doğru affine hareketi bozdu. 2→4 örneğinde depth [.8,.75], motion [80,75] için doğru iç hareket [157.5,152.5] iken aday [158.23909,151.76091] üretti. Forward ve reversed-Z karşı örnekleri aynı sonucu verdi.

`python tests/test_fg_scenes_157.py --candidate --out <yeni-klasör>` üretim adayının gerçek gövdesini bağımsız geometriyle karşılaştırır ve regresyon nedeniyle exit 1 vermelidir. Bu başarısızlık, yayımlanan ürünün başarısızlığı değil; kanıtla reddedilmiş adayın negatif kontrolüdür. Varsayılan test yayımlanan bilinear yolu çalıştırır ve kalan siluet hatasını çözülmüş göstermez.

Sadece üç derinlik örneğinin ikinci türevini kullanmak yüzey sınırını kanıtlamaz: sürekli eğri yüzey [0.4,0.4,0.6] örneklerini verebilir. Gerçek FG çıktısı ve GPU maliyeti doğrulanmadan yeni tahmin varsayılan yapılmadı.
