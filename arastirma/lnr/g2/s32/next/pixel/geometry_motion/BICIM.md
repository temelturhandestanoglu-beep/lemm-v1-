# GM1 dosyası ve kalan sınırlar

`GIRIS.md` içindeki koordinat ve geçerlilik sözleşmesi geçerlidir. `gmformat.parse` küçük uçlu 48 bayt başlığı denetler. İlk dört bayt LGM1. On bir işaretsiz 32 bit alan sırasıyla sürüm 31, RGB genişliği 24, toplam katsayı sayısı, gövdenin FNV-1a değeri, doğrusal renk kodu 1, 709, RGB kolu genişliği 24, bayraklar, FP32 için 32, ek ışık yarıçapı ve h gizli genişliğidir. Kimlik denetiminde ayrıca tüm dosyanın SHA-256 özeti kullanılır.

Katsayılar 48. bayttan başlar. Başlangıçtan sonraki indisler float birimindedir. Satır önce çıkış, sonra giriş. Sapmalar ağırlık matrisinden sonra gelir.

| Başlangıç | Katsayı | Boyut |
|---|---|---|
| 0 | RGB a, sapma | 24×24 + 24 |
| 600 | RGB b, sapma | 24×24 + 24 |
| 1200 | RGB out, sapma | 12×24 + 12 |
| 1500 | gölge | 1×2 |
| 1502 | ek kol, sapma | h×24 + h |
| 1502 + 25h | renk ve genlik, sapma | 4×h + 4 |

D16 için h=12, 1.854 FP32, 7.464 bayt. D37 için h=24, 2.202 FP32, 8.856 bayt. İkisi de 135 bayraklı. 1 derinlik, 2 vektör, 4 geçmiş geometri. 8 uzak renk girişini çıkaran deney, 16 yerel renk aralığı, 32 geçerli derinliğe göre sınırlama, 64 karşıt renk uzayında artık, 128 düşük renk güveni ve uç değer koruması. Yalnız tam D ve V içeren kayıtlar araştırma oyun istemcisi için değerlendirilir. Bir eksiltme deneyinin yalnızca eğitim girdisi değiştirilmiş olabilir. Örneğin D30 kamera kontrolü oyun paketi değildir.

Ek kolun girdisi 4×RGB düzeltmesi, ilk dokuz yerel özellik ve 12 geometri özelliğidir. İlk dördü sağ, sol, alt ve üst komşuda 10(Dkomşu−D)/D değeri, [−1,1] aralığına kırpılır. Sonra Vx, Vy, en yüksek komşu akış farkı, D ve V geçerliği, önceki uyum ile örtücü ağırlıkları ve varsa uzak parlaklık farkı gelir. V için ölçek min(0,25,45/H), fark için bunun iki katı. Örnekleme için tam piksel vektörü saklanır. Geçersiz bileşen sıfır ve ilgili geçerlik biti kapalı. Geçmiş dört komşuda ayrı ayrı 0,00001 + 0,0075 Z ile denetlenir. İki ayrı derinliğin ortalaması eşleşme kanıtı değildir. Çok küçük derinlik biriminde mutlak terim sonucu etkileyebilir. 1080 ve 1440 satırda düşey özellik 24 ve 32 piksel/karede doyar. Ayrıştırıcı ölçümler `factors/` altında.

Sıfır ek yarıçapta P07m'nin mevcut yakın ve uzak RGB örnekleri korunur. 30, 60 ve 90 ayarları piksel, 180 kodu yuvarlanmış H/12 içindir. D16 ve D37 ek yarıçapı sıfırdır. Hareketli ışık, malzeme ve yaş etiketleri yalnız eğitimde veya ölçümde kullanılır. Normal çalışmada bir ağırlık, tek son renk üretimi, gerçek dünya çiziminden hemen sonra ve arayüzden önce çalışır. D37–42 düzeltmesi aynayı ayrı bir yüzey olarak işaretleyip arkasından gelen geçersiz örneği reddeder. D16 paketi önceki yolu kullanır.
