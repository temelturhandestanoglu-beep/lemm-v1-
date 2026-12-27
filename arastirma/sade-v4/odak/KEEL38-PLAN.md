# 38. seri · Yerel tepe ve renk sınırında tek hesap · 3,00

[Kaynak](keel38.py) · [Mikro sınamalar](test_keel38.py) · [Davit](MAST35-PLAN.md) · [Spar](SPAR36-PLAN.md) · [Fender](BALLAST37-PLAN.md)

## Soru ve kapsam

Davit'in düz yüzey hesabı ile Spar'ın parlak tepede içe dönük ilk artımı aynı gösterim programında çalıştığında kazançlar korunuyor mu? İki veya daha fazla düz komşu bulunduğunda ilk uygun olan yerine merkezdeki ölçümü en küçük hatayla açıklayanı seçmek, yeni renk adımlarını ve yerel kayıpları azaltıyor mu?

Bu seri açık geliştirme koşulları içindir. PRISM37 seçiminde veya ilk ölçümünde kullanılmayacak. [26. seride](RIDGE26-PLAN.md) ayrı bir Keel olduğundan birleşik kontrolün kayıt adı `keel38`. Ölçüm düzeneğinin sırası `plum`, `keel38`, `bilge`, `gunwale`. İlk satır önceki düzenin kimlik denetimidir. Üç adayın her biri tek kaynak olarak derlenir. Adaylar başka bir sürümü çağırmaz, diğer yöntemlerin sonuçlarını okumaz ve görüntüleri birleştirmez.

## Ortak hesap

Davit'in geçmiş, düz ton ve hareketli görüntü kurallarını koru. Parlak tepede yalnız ikinci yuvada, aynı renkli geçerli çift bulunmadığında, merkez güveni sıfır ve geçmiş güvenilmezken Spar'ın koşullarını uygula. Ağ girdisi I, ilk merkez X, yer değiştirme E = I−X, taze artım F olsun. v(z) = z(1−z)+1/255². Tüm kanallarda |F| ≤ v(I) gerekir. I içteyse, E ve F aynı yönde ortaya gidiyorsa, X−E aralığı aşıyorsa ve F yönünde yeterli alan varsa ilk artım bu kanalda F olur. İkinci artım hesabı korunur. Tek bir merkez aynı anda hem düz yüzey hem tepe hem de renk sınırı olarak işlenmez.

Renk sınırında [mevcut eksen geometrisi](HEDDLE32-PLAN.md) ve merkez kapısı ortaktır. Sıra sol, sağ, yukarı, aşağı. Komşunun ve dört eksen komşusunun merkez rengiyle aynı olması gerekir. Ağın komşuda gördüğü J'nin bütün kanalları (0,1) içinde, komşunun taze artımı D için |D| ≤ v(J) olmalıdır. G = D/v(J) tek bir komşunun üç kanallı eğimidir. Merkeze taşınan artım F + (v(z)−v(I))G biçimindedir. I ve J aynı etkin yuvaya aittir.

- Yuva 0'da eş renkler nedeniyle I ve J, [0,1] aralığına alınmış X'tir.
- Yuva 1'de I, merkezdeki `g_into`. J komşudaki ilk artımdan sonra `post` uygulanmış ve [0,1] aralığına alınmış girdidir.

Başka bir yuvaya bakılmaz. Komşunun geçmişine ek bir yaş veya güven şartı konmaz. Hiçbir eksen kabul edilmezse merkezde mevcut yerel hesap devam eder.

## Değişen tek karar

1. **Keel38** ortak hesapta ilk geçerli eğimi alır.
2. **Bilge** merkezdeki ölçümle uyumu da ister. Her geçerli komşu için B = F−v(I)G, maliyet C = max(|B.R|, |B.G|, |B.B|). C ≤ 0,5/255 olan ilk komşuyu kullanır.
3. **Gunwale** aynı koşulu sağlayan bütün eksenler arasında C değeri en küçük olanı alır. Eşitlikte önceki sıra korunur. Üç kanala tek indeks seçilir. Sınır ve taşıma hesabı Bilge ile aynı kalır.

Sonlu girdilerde Bilge ve Gunwale'in kabul ettiği merkezler aynı olmalı. Bir uygun eksen varsa ya da ilk uygun eksen en düşük maliyete sahipse karar da aynıdır. Fark oluşması için daha sonraki bir eksenin maliyeti kesinlikle küçük olmalıdır. Bu nedenle [aynı tek komşulu iki saçak kaybında](FRINGE36.md) Gunwale'in Bilge'den farklı bir sonuç üretmesi beklenmez. C yalnız I noktasındaki uyumsuzluğu ölçer. Diğer z değerlerinde hata sınırı veya RGB8'de yarım kod doğruluğu garanti etmez. Tam eksen taramasının ek işlem maliyeti ayrıca ölçülmelidir.

## Denetimler

`python3 -B -m unittest -v test_keel38` ile iki yuva, üç kanalda işaret ve yarım kod eşitliği, uç girdiler, geçersiz eğimler, hiç uygun ölçüm olmaması, eşit maliyet ve ilk uygun eksenden daha düşük maliyet sınanır. Kaynak üretiminde yalnızca belirtilen yerel hesaplar değişir. Üç yeni dosya ve iki önceki kaynak zinciri `sources()` içinde özetlenir. Derleyici ön kontrolü iki stil için Vulkan 1.3 SPIR-V üretimi ve doğrulamasıdır. Bu kontrol görüntü kalitesi veya hız sonucu vermez.

Yürütme için önceki Orchard düzeni ve `transportstats.bind(keel38)` korunur. Ayrı çalışmada ilk sekiz alanda kapsam ve temiz eş korunumu, 44 ve 52 koşul eşliği ile açık Drift geliştirme tekrarı incelenecek. V3, Davit ve Spar'a göre birleşik kontrol, ardından ortak adreslerde üç adayın iz, dalga, karşıt renk, yeni sıçrama, taşma, ayrıntı ve en kötü piksel, yama ve kare kayıpları ayrı gösterilmeli. Güç, ürün ve kabul eşikleri değişmez.
