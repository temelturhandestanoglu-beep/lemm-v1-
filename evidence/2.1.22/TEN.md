# Ten yapısı ve eski INI

Aynı eşleme ilk geçiş ve 2, 3, 4+ için ayrı uygulanır. Eski şablonun −1 değerini elle yazılmış −1’den ayırt edemiyoruz. Mevcut görüntüyü korumak için iki kaydı da aynı şekilde ele alıyoruz. Sürgüyü eksi bölgeye alarak **Auto** seçin. Motorun otomatik ten yapısı seçimi ayrı bir anahtarda saklanır. Elle girilen değeri değiştirmez.

| Eski giriş | Yeni otomatik seçim kapalı | Yeni otomatik seçim açık |
|---|---:|---:|
| Eksik, auto, okunamayan veya sonlu olmayan | 1 | −1 |
| −1, diğer negatif sayılar ve 0 | 0 | −1 |
| 0,8 | 0,8 | −1 |
| 1 veya daha büyük | 1 | −1 |

Motorun −1 seçimi etkin maske varken yerel yapıyı izler. Maske kapalıyken ten ayarı bağımsız uygulanmaz. Ten koruması maskeyi etkinleştirir ve otomatik değeri 0,8 yapar. Elle girilen daha düşük değerleri korur. İlk geçişi izleyen sonraki geçişte ilk geçişin ten ve maske ayarları kullanılır. Bağımsız ayarlar saklanır. Orijinal profil, Sade 2,00 ve önceki bağımsız cilt seçimi aynıdır. `skin222.py` gerçek INI üzerinden dört alanı ve dört turu doğrular. `profile221.py` profil ile motor sabitlerini denetler.
