# Sade V4 • Merkez değişiminin kanıt değeri

Bu seri yalnız 3,00 kuvveti içindir. Önceki 35 adayın hiçbirinde dokuz JPEG'in ayrılmış bölgelerinde N1 ve N3 hataları birlikte azalmadı. Son düzeltmedeki faz payına duyarsızlık da açılma hatasını tek başına engellemedi. Bu nedenle iki ayrı işlem deniyoruz. Birincisi durağan yanıtın yönünü, ikincisi nesne çekildiğinde geçici hatanın hangi bölümünün karşılanacağını belirliyor.

## Durağan yanıt

Orijinal X ve ölçülmüş P, Q üzerinden S = Q − X, T = (Q − P) − (P − X). S ile T'nin kendi değerleri ve üç kanaldaki ortalamaları, aydınlık koşulu ve sekiz koddan büyük değişimin eşiği aşan bileşeni kullanılıyor. Geçişteki alfa, doku, oyun ve nesne konumu model girdisi değil. Sıfır ölçümde sıfır artış şartı korunuyor. Her pikselin rengi kendi merkezinden hesaplanıyor.

[96 eğitim bölgesinde](jointfit.py) iki bağımsız referans için ham farklar, renk farkları ve yatay/düşey türev hatalarının ikinci momentleri çıkarıldı. [Kısıtlı en küçük kareler](jointsolve.py) N3 hata toplamını, renk ve türev terimleriyle birlikte en aza indirmeye çalışıyor. N1 hatası en çok 7,46 kod, X'ten toplam RMS değişim en az 14,03 kod, Q'dan ek RMS değişim en az 1,94 kod. Sadece eğitimde ve çıkış sınırı uygulanmadan önceki tasarım hedefleridir. İlk denemede bazı çözümler sayısal toleransa ulaşmadı. Amaç fonksiyonuyla türevi birlikte 100’e bölüp başlangıç noktalarını çoğalttık. Her eşik, 1/2048 katlarına yuvarlanmış tam katsayılarda yeniden sınandı. Eski sonuçlar V4'ün girdisi değil. Eğitim grubunda karşılaştırma için V3'teki üç değer 7,4734, 13,9541 ve 1,8034’tü. Çıkış sınırları uygulandıktan sonra gücün azalmadığı ayrıca sınanmalı. Bunlar kabul şartlarını değiştirmez.

## Geçici düzeltme

Sadece kullanılabilir geçmişte aynı fazdaki yenilenmiş artışın eskisine göre farkı U, iki artışın eğrilikten sonra kalan faz hatası V. Genlik desteği için her ikisinin de en büyük mutlak bileşeni yarım ve iki kod arasında ayrı ayrı ölçülür. Daha önceki açılma işareti tam ise bu terim sıfır. Işık boşluğu ve kalan fazdaki katsayılar [önceki ölçümden](RECOVERY.md) geliyor.

- Plane, sekiz durağan katsayıyla çalışır. Önceki merkez RGB’sini kullanmaz.
- Facet, on iki katsayı ve varsa merkez değişimini kullanır.
- Rivet bunlara U ve V'nin aynı yönü göstermesini ekler.
- Relief V'yi kanal başına U ile sıfır arasındaki aralığa yansıtır.

Merkez kanıtı yalnız yavaş hareket yolunda zaten okunan önceki RGB örneğinden gelir. Hareket çeyrek pikseli aşarsa veya erken dönüşte örneğe erişilemezse bu şart kullanılamaz. Bu durumda merkez değişmiş varsayımı doğrulanmış sayılmaz. Gölgelendiriciye fazladan görüntü okuması, yazması, saklama alanı veya bekleme eklenmedi. On alanlı eski CPU örneklerinde önceki merkez rengi yok. Bu örnekler merkez koşulunun etkisini kanıtlayamaz. Tam Vulkan akışı ve ayrı gösterge ölçümleri gerekir.

Dört program, yeni yüzey sınavının sonuçları açılmadan donduruldu. V3 ve önceki adayların aynı eşiklerle ölçülmesi, ilk açılma, kararlı merkezdeki renk basamakları, duruş, ayrıntı ve gölge hatalarının tümünün ayrı gösterilmesi gerekiyor.
