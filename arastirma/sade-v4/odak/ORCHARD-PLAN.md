# 23. seri · Orchard · İki renk ekseni ve yönlü düzeltme

3,00 için ön kayıt. [Loopshade](LOOPSHADE-SCENE.md) girdileri a35f932 kaydında sabitlendi. Bu dört adayın kodu sabitlenmeden sınav çıktıları üretilmeyecek. V3 yalnız kıyas kaynağı. Eşikler aynı. 2,00 ve 1,00 bekliyor.

## İki renk hesabı

X giriş, P ve Q iki geçişin sonuçları. [96 eğitim bölgesiyle çalışılan deneyde](REGIONTAIL.md) aynı 16 parlaklık terimini kullanan, 105 kontrolü geçen iki çözümü aldık. Ayrıntılar [katsayılarda](orchardplan.py). Her eğri kanal başına, sıfırda sıfır ve altı doğrusal parçalı. Kırılmalar −24, −6, 0, 6, 24 kod. A = P−X ve S = Q−X.

- Olive ve Cherry, single/0. h = F(A). Bu eğitimde en kötü 24 sonuca ek ağırlık uygulanmadı.
- Plum ve Quince, fork/1. h = F(A) − K(A+S). En kötü 24 sonucun ortalama kaybına verilen ağırlık 1. P ve Q birer kod zıt yönde giderse ikinci eğrinin girdisi sabit kalır. Yalnız Q değişirse ikinci eğri bu değişime karşılık verir.

Her çözümde h'nin kanal ortalamasını çıkarıp o çözümle birlikte bulunan parlaklığı ekliyoruz. Çıktı kutusu aynı. Çözümler arası fark hem eğri hem ağırlık hem ortak katsayı farkını içerir. İkinci eğrinin tek başına etkisi diye yorumlanamaz. Norm azalması, yerel renk sıçraması, ayrıntı ve etki ayrıca denetlenecek.

## Geçerli geçmiş

[Bough](BOUGH-PLAN.md) ile aynı koşullarda iki geçişi duvar düzeltmesinden önceki değerlerine yaklaştırıyoruz. Yalnız geçerli geçmiş, grup içi, sıfır boşluk, sıfır v4_change, 0,25 pikselden az hareket ve pozitif n = g_new. Erken çıkışta v4_change ölçülmeden sıfır olabilir. D iki geçişte düzeltme öncesi ve sonrası arasındaki en büyük mutlak farkın RGB8 kod karşılığı. Bu kez yarım adımı wD ≤ n koşuluna izdüşürüyoruz. Sonuç w = min(0,5, n/D). D sıfırken hareket yok. Bu sınır son gösterimdeki kuantalama adımını kapsamaz. n açılma ağırlığıdır. Bu aşamayı yalnız tam Vulkan hattı sınar.

## Geçersiz geçmiş

Güncel katkı f, diğer katkı r, boşluk b. [Önceki](BOUGH-PLAN.md) e, d₀, V korunur. Olive ve Plum önceki d₀ adımını alır. Cherry ve Quince için geçmiş geçersizse k = kırp(n,0,1) (1−b) maks(0,−e·f)/(‖f‖²+‖e‖²+V), aksi halde k sıfır. Bu kez Δ = f−r−d₀ farkının yalnız f yönündeki bileşeninden ek düzeltme istiyoruz.

**d = d₀ + k f (f·Δ)/(‖f‖²+V)**

Bu, ‖Δ−zf‖² + V z² ifadesini küçülten z ile d₀+kzf olur. f sıfırken veya Δ dikken ek taşıma sıfır. Kırpma öncesi ek vektörün normu k‖Δ‖ değerini aşamaz. Renk payı b+k korunur. Dolayısıyla taşıma sıfır olsa bile renk payı değişebilir. Yalnız aynı renk modelindeki çiftlerin farkı bu iki işlemin toplam etkisini verir. Geçerli geçmiş, sıfır n veya tam boşlukta her çiftin çıktısı eşit olmalı. Geçersiz geçmişin RGB değerleri kullanılmamalı.

[CPU](orchardmodel.py) · [GLSL](orchardshader.py) · [Birim sınamaları](test_orchardmodel.py). Öncelik düz koyu duvar, doku, ışık geçişleri ve dönüşte kalan hatalar. Eski sahneler, yeni tekrarlı döngü, ayrılmış 288 bölge ve tam yazılımsal Vulkan ayrı puanlanacak. Yeni örnek okuması veya geçmiş yazımı öngörülmedi. Gerçek GPU performansı için fiziksel doğrulama gerekiyor.
