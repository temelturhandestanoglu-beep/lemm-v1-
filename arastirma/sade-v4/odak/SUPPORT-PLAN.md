# 17. seri · Hangi pay onarılmalı?

[Ön tanıda](SHARE.md) ilk fazın eksik katkısını güncel katkıyla eşitlemek, tam Q’ya olan hatayı artırdı. İkinci fazda aynı varsayım çoğu durumda hatayı düşürdü. Yeni deneyde karşı katkıyı kestirme ile güvenilmez geçmişi ayıklamanın etkilerini ayrı ölçüyoruz. 3,00 için tek bir adayın bütün geçiş koşullarını sağlaması gereği değişmedi.

## Hipotezler

Gözlenebilir güncel katkı f, karşı pay R, tahmin edilen karşı katkı p, eksiklik g. İlk fazda f = P−X ve R = Q−P. İkinci fazda roller ters. Yeni düzeltme d = g(p−0,6f). İlk fazda Q’ya, ikinci fazda P ve Q’ya aynı d eklenir. Kanal başına ortak uygulanabilir aralık korunur. Yeni merkez yalnız görünür renge uygulanır. Geçmiş belleğine geri yazılmaz.

Sağlamlık deneyinde e = R−0,6gf−(1−g)p, V = 3(a+0,25)+b‖255f‖² ve t = ‖255e‖². d’den 4g(1−g) t/(t+V) e çıkarılır. V üç kanalın toplam beklenen hata karesi ve kanal başına yarım kodluk sayısal paydır. Çarpan, iki gözlemden birinin tümüyle kayıp olduğu veya hiç eksik olmadığı sınırda sıfır. Yarım güvende büyük uyuşmazlıkları bastırır. Aykırı görünen bir katkı gerçekte doğru malzeme ayrıntısı da olabilir. Yeni sahnede doğru ve hatalı geçmiş ayrı incelenecek.

| Aday | p hesabı | Uyuşmazlığa bağlı ek düzeltme |
| --- | --- | --- |
| Cairn | f | Yok |
| Talus | Faz başına sekiz katsayı | Yok |
| Mica | f | Var |
| Shale | Faz başına sekiz katsayı | Var |

Ayrı katsayılar yalnız üç stilin 96 eğitim bölgesinden, X, P ve Q ile en küçük kareler kullanılarak hesaplanacak. Sekiz terim f, mutlak f, parlaklık ve enerjiye göre ölçeklenen f ile bunların kanal ortalamaları. Katsayı adımı 1/8192. Negatif olmayan a ve b için kanal başına karşı katkı hatasının karesini kanal başına güncel katkı enerjisi üzerine yansıt. Her stil bir defa dışarıda bırakılacak. Eğitimde N1, N3, V3 ve hareket sahneleri kullanılmayacak.

## Eşlenik karşılaştırma

Tüm adaylar aynı bağımsız V4 merkezini (Helium) ve kullanılabilir aralığa kırpılan ortak hareket artışını kullanır. Bu seçim, yeni faz hesabını değişen bir durağan merkezden ayırır. Sıfır eksiklikte dört hareketli çıktı aynı olmalı. Tam eksiklikte Cairn ile Mica ve Talus ile Shale eşleşmeli. Durağan tam güvende N1 kaybının süreceği biliniyor. [Önceki sonuçlar](SPECTRUM.md) göz önünde tutularak bu adaylar için de tüm ölçüm ve ret koşulları korunacak. Bir adayın hareket sonuçları başka bir adayın renk sonuçlarıyla birleştirilmeyecek.

Yeni yanlış yüzey, gölge ve duruş sınavı ile yedi sayısal giriş grubu yeni adayların ölçümünden önce sabitlenecek. Güven hesabı, görünür katkıya uygulanan stil ve geçmişin doldurulması gerçek işleyicide daha karmaşık. CPU’da doğrudan verilen g ile tam yazılımsal Vulkan sonuçları ayrı tutulmalı.
