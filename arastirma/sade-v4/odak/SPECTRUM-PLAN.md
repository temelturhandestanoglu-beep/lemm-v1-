# 16. seri · Kanal başına ışık ve tek merkez hesabı

[Önceki hata](GAP.md) tek bir görüntünün toplam N3 ortalamasının üç ayrı stilin ikisindeki kaybı gizlediğini gösterdi. [Ön deney](STYLEBOUND.md) üç stilin koşullarını aynı katsayılarla uygulamanın maliyetini ölçtü. Bu seri V3 verisi, stil etiketi veya kalibrasyon dışı görüntü kullanmadan eğitilir. Tek bir 3,00 adayı bütün koşulları sağlamalı.

## Yeni merkez

Her kanalda s = Q−X. Karanlıkta payda olarak X+Q+ε, açık uçta 2−X−Q+ε kullanarak s’yi iki yerel kontrasta dönüştürüyoruz. X ve Q [0,1] içindeyken her iki kesrin mutlak değeri de birden küçük. Bu iki yönün işaretli ve mutlak büyüklüklerle çarpımı, ortak pozlamayı ve kanalların doygunluğa yaklaşmasını farklı modelleyebilir. Altı yeni vektör, eski on X,Q vektörüne eklenecek. Her biri için RGB ve kanal ortalaması katsayıları ayrı. Kalan on iki katsayı P’nin yalnız ortak parlaklık katkısını öğrenir. Bu koruma sınırlama öncesi için geçerlidir.

96 eğitim bölgesinde ortak katsayıları 32 ve 44 boyutta ara. Her stilde ayrı orantılı sınırları ve önceki birleşik RMS sınırlarını hem ham hem son çıkışta uygula. 7,46 N1 ile karşılaştırmalı olarak 7,34 eğitim hedefini de dene. İkinci deneme uygunsa onu seç, iki durumda da X ve Q etkisini en az 14,03 ve 1,94 tut. Bir stilin hatasını diğerinden telafi etme. Katsayı adımı 1/8192. Sınırlama kayıplarını yalnız eğitim koşullarını sıkılaştırarak düzelt. Deneme başarısızsa kayıt tutulur. İki boyutta da temel hedefler sağlanmadan aday oluşturulmaz.

## Geçmiş ve hareket

[İlk kare tanısı](GAPTRACE.md) aynı katkıyı iki defa gözlenmiş varsaymanın bazı geçişlerde yararlı olduğunu gösterdi. İkinci bir merkez hesabından kaçınmak için önce P ve Q değerlerini yeniden kuracağız. Geçmişin eksiklik payı g ile P′ = kırp(X+f), Q′ = kırp(P′+f) çiftine doğru güncelle. Bu çifti bir defa değerlendir. Özgün Q çevresindeki fiziksel RGB sınırları değişmemeli. Kısmi güven için bu işlem iki ağırlıklı çıkışın toplamına eşdeğer değil.

| Ad | Merkez | Ortak hareket düzeltmesi |
| --- | --- | --- |
| Prizm | 32 | Son sınırdan önce |
| Amber | 44 | Son sınırdan önce |
| Iris | 32 | Sabit rengin izin verdiği ortak aralıkta |
| Topaz | 44 | Sabit rengin izin verdiği ortak aralıkta |

Son iki yöntemde sıfır geçmiş düzeltmesinde aynı çıkış korunur. Ortak düzeltmenin üç kanalda birden mümkün olan kısmı seçilir. Beklenen risk, parlaklık düzeltmesinin gerektiği yerde yeterli boşluk kalmaması ve RGB8 yuvarlamasının renk sıçraması üretmesidir. Katsayılar ve dört program sabitlenmeden daha önce kullanılmamış hareket sınavının sonuçları alınmayacak. Eski ölçüler, azami hatalar ve maliyet ayrıca kaydedilecek. Korunan ayarlar, görüntü kuvveti ve diğer seviyeler değişmiyor.
