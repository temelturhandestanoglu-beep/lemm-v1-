# Duvar ölçümlerini ham baytlardan doğrulama

`sonuçlar.csv` içinde 15 yöntem, iki vekil ağ ve dört koşul için 120 ölçüm var. `base` birinci, `alt` ikinci ağı gösterir. Düz zeminde 30 ve 60 kare/sn, koyu dokulu zeminde 30 kare/sn ve ani aydınlanma ayrı tutuldu. RGB8 kodu cinsinden dört hata sütununda daha düşük değer iyi. Kontrol Plum’ın tekrarları tabloya bir kez alındı.

- `trail` olaylı ve olaysız karelerin mutlak kanal farkının altı yaştaki ortalamasıdır.
- `temporal_rms` aynı adresteki işaretli farkın beş değişiminin kareli ortalama köküdür. Hızlı sönme de bu değeri yükseltebilir.
- `chroma_rms` kırmızı eksi yeşil ve mavi eksi yeşil farklarındaki hatanın, `rgb_rms` üç kanaldaki hatanın kareli ortalama köküdür.
- `age_0` ilk açık karede, `age_5` altıncı açık karede ortalama mutlak hatayı gösterir.

## Bağımsız kontrol

Arşivi boş bir klasöre açın. Python 3.10 veya üstü ve NumPy ile o klasörde aşağıdaki komutlar çalışır. Oyun, Vulkan, derleyici ve depo gerekmez.

~~~sh
python3 -B test_wallreader.py
python3 -B wallreader.py > tekrar.csv
~~~

Okuyucu sekiz ham dosyanın ve her yöntemin örneklerinin SHA-256 özetini denetler. İşaretli farkları 64 bit tamsayıyla hesaplar. Her yaşın mutlak, kareli ve renk hata toplamlarını, ardışık yaşların kareli hareket toplamlarını deney kaydından bağımsız yeniden hesaplar ve kayıtla karşılaştırır. Hatalı bayt, farklı kontrol tekrarı veya olaysız eş değişimi işlemi durdurur. Arşivdeki `SHA256SUMS` ayrıca dosya bütünlüğünü denetlemek içindir. Araştırma kaynaklarının tam tekrarı için BASLA.txt içindeki depo kaydı gereklidir.

## Ham biçim

`samples` altında her ölçüm ve ağ için bir uint8 dosyası bulunur. Sıra düz 30, aydınlanma, düz 60 ve koyu doku 30. Merkez sayıları sırasıyla 11.172, 77.044, 4.746 ve 11.172. Her koşulun dizisi C sırasıyla yöntem × 2 akış × 6 yaş × merkez × RGB. Önce olaylı akış, sonra olaysız eş gelir. Ana Orchard dosyasının son kanıt katmanı işaretleri içerir ve karşılaştırmadan çıkarılır. Yöntem sırası `wallreader.py` içindeki ARMS alanındadır. Görüntü boyutu 384 × 216. Bu dosyalar tüm kareleri içermez, aynı merkezlerin altı açık yaştaki değerlerini tutar.

Sayılar yerel yazılımsal Vulkan araştırmasıyla sınırlıdır. Kullanıcı ayarı, gerçek FPS, fiziksel ekran kartı, algısal üstünlük veya yeni sürüm kararı olarak yorumlanmamalıdır.
