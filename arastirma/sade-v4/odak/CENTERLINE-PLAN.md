# Katkı çiftinin ortak değişimini çözme · 3,00

[Erken müdahalede](EARLYCONTRAST.md) tek güncel katkıyı almak dokuyu iyileştirdi, düz sahnede zamansal hatayı büyüttü. [Geç düzeltmede](WALLCONTRAST.md) en düşük ortalama iz iki katkı birlikte geri taşındığında elde edildi. [Yedi tercih](PATHLIMIT.md) yerel hataları çözmeye yetmiyor. Yeni soru, her iki fazda da toplamı ve aralarındaki ilişkiyi aynı denklemle ele alarak farklı sayısal değerler üretmenin etkisi.

Duvar işlemi sonrasında a = P − X ve b = Q − P. Öncesindeki ikili a₀ ve b₀. Farklar u = a₀ − a ve v = b₀ − b. Güncel ve diğer yuvaya göre f ve r, bunların değişimleri u_f ve u_r. Etkin bölgede a ve b'ye eklenmesi gereken iki yeni düzeltmeyi hesaplayacağız. X ve renklendirme katsayıları sabit. Önceki adayların son görüntüleri, olaysız eş ve V3 giriş olmayacak.

## Üç model

1. **Sum** toplam yeniliği aynen geri taşır. Düzeltmelerin norm karelerinin toplamı en küçük olsun. dₐ + dᵦ = u + v altında dₐ = dᵦ = (u + v)/2. Her kanalın son Q katkısı duvar öncesi toplamla aynıdır. İki artım arasındaki fark korunur.
2. **Balance** toplamı ve iki artım arasında bulunan ölçek ilişkisini birlikte korur. Düzgünleştirilmiş simetrik ortak değişim katsayısı ρ = 2(a·b)/(‖a‖² + ‖b‖² + 3/255²). |ρ| < 1. ‖dₐ − u‖² + ‖dᵦ − v‖² + ρ² ‖dᵦ − dₐ‖² en küçüklenir. Çözümde m = (u + v)/2, h = (u − v)/(2 + 4ρ²), dₐ = m + h ve dᵦ = m − h. İki düzeltmenin toplamı u + v olur.
3. **Coupled** yenilenen yuvayı gözlem kabul eder. ‖d_f − u_f‖² + ‖d_r‖² + ‖d_r − ρd_f‖² en küçüklenir. d_f = 2u_f/(2 + ρ²), d_r = ρu_f/(2 + ρ²). Burada tahmin edilen diğer değişimin iki katkının işaretli ilişkisine uyması istenir. Diğer yuvanın duvar öncesi tahminine gerek yoktur. Toplam doğrudan kısıtlanmadığından etkide veya ayrıntıda azalma varsa kayıp olarak sayılmalıdır.

Her yöntem etkin bölgede aynı gösterim girdilerini kullanır. P ve Q ayrı ayrı görünür aralığa kırpılır. İlk iki yöntemde Q doğrudan Q₀ alınır. Renk etkisi, ayrıntı kazancı ve dalgalanmayı birbirinin yerine saymıyoruz. Uzamsal filtre, yeni doku okuması veya zamansal ortalama yoktur. ρ yalnız o pikselin iki katkısına bağlıdır.

## Kapsam

Plum denetimini tekrarla. Üç araştırma kolunda geçerli geçmişteki son iki taşımanın yerine ve erken açıklıkta aynı denklemi koy. Ortak koşul 3,00, aktif grup, boşluk sıfır, g_new pozitif. Geçersiz geçmiş erken durumu, geçerli geçmişte 0,25 piksel altı hareketsizlik ve v4_change sıfır geç durumu verir. Kirli hareket ve boşluğun pozitif olduğu durumlar değişmez. Yaş veya piksel konumu ile yöntem seçimi yoktur.

Kapalı çözümleri bağımsız doğrusal sistem ve sıfır katkı, uç ölçek, ters yön, yuva ve kanal değiş tokuşu ile sınayacağız. Eski iki ağ ve dört sahne, aynı eşler ve altı yaş. İki bölgede maske farkı, geçişler, yerel en kötü hareket ve renk, dokuda işaret kuvveti kontrol edilecek. Erken ile geç arasındaki sıçrama özellikle incelenecek. Bunlar önceden görülmüş sahnelerdir. Returnlight yeni ve tekil uygulama sabitlenene kadar ayrılacaktır. Dört yolun sayıları birbiriyle birleştirilmeyecektir.
