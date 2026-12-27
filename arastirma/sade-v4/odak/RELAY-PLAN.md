# Tek bir artımın yerel taşınması

[Bridge](TRANSPORT.md) girişteki ölçümü doğru yerde kullanınca kazandı. İkinci çağrının bozuk girdiyle ürettiği ölçümden ilk çağrıyı kestirmek en büyük sorun. Şimdiki hipotez, merkez güveni tam olan yakın bir komşunun ilk artımının yeni bir çağrıya ait olabileceği. Gerekçe, yuva 1'de karşı artımın önceki karedeki yuva 0 çağrısına ait olması. Tam tersinin güvenilir olması gerekmiyor. Gösterilen komşu rengi alınmayacak.

Bridge'in aynı 3,00 maskesinde aynı X ve en çok tek kod kadar FP16 yuvarlamalı değişime izin ver. Bir kod için 1/255 + 1/1024 mutlak sınırı kullan. En yakın X, eşitlikte eskiliği en düşük örnek, son eşitlikte shader adres sırası. Komşu seçimi sekiz mevcut konumla sınırlı. Taşınan büyüklük D(z) / [z(1−z) + 1/255²] kanal katsayısı. Renk ortalaması veya X'in kendisini değiştirme yok.

- Link. Yalnız ikinci yuvada merkez güvensizse komşunun ilk katsayısı ile X'i değerlendir. İkinci katsayı merkezden gelir.
- Chord. Aynı ilk katsayıyı kullan. İkinci katsayıyı ilk ve gözlenen ikinci katsayı arasında I−X yönünde, yeni ilk artımın izdüşümüyle hesapla. İzdüşüm [0,1] aralığında.
- Relay. İkinci yuvada güvenilir komşu çiftinin katsayılarını her iki adımda merkezin girdilerine taşı. İlk yuvada merkezi koru ve ikinci katsayıya yalnız komşunun eski katkı yaşı sıfırsa izin ver.

Herhangi bir destek yoksa Bridge denklemleri kalır. Üçünde de V3 yalnız karşılaştırma için. Önceki dört sahne ve iki ağ, aynı yöntemlerle kayıt, daha önce sabitlenmiş eşikler. 30 ve 60 için ayrı kayıp incelemesi. Ayrı saklı sınav bu seçimde kullanılmayacak.
