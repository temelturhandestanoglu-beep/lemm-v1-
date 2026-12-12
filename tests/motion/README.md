# XeFG kılavuz hareketi araştırması

Bu deney oyuna bağlanmaz. Normal 2.1.2, E4, F5, Mochizuki, HUD, INI ve sunum zamanlamasına müdahale etmez. Karar ölçütü yalnız değişen vektörlerin doğruluğu değildir. Kaç hataya erişildiği, hareketli nesneler, görünürlük ve ardışık hataların tutarlılığı birlikte değerlendirilir.

## Kodda doğrulandı

GitHub Actions içinde `hareket` işi koruma listesindeki F5Flow ve üç hareket kaynağını doğrudan derler. `window.cpp` sabit çarpanı, 2×, menü, aralık, takas zinciri ve oturum değişikliklerini denetler. `warp.cpp` Windows D3D12 WARP üzerinde ilk önce yapay olarak hatalı vektörlerle, sonra gerçek F5 ile ayrı bir hareket dokusu üretir. Yalnız testte iki doku da okunur. Bir çarpan seçiminin gerçek sunum sayısına dönüştüğü sınanmaz.

## Benzetimde/WARP'ta ölçüldü

`measure.py` N3 kamerasını yavaş ve hızlı döndürür, yönünü değiştirir. Dördüncü sahnede zıt yönlerde ilerleyen bir fon, kalın bir nesne ve altı piksel genişliğinde üç ince şerit vardır. Her konumda doğru önceki konum bilinir. Görünmeyen noktalar başarıya eklenmez. `F5` satırları özgün F5 ve sınırlı D3D12 adımını karşılaştırır. `CPU` satırları aynı ham F5 alanı üzerinden çevrimdışı dört ayrı yöntemi dener. Hiçbiri tahmini kurarken sahnenin gerçek hareketini kullanmaz.

- `camera` kamera hareketini ikinci dereceden bir yüzeyle yaklaşıklar. Uyum zayıfsa vazgeçer.
- `local` çevredeki sekiz örneğin en az beşinin desteklediği hareketi dener.
- `checked` merkeze daha yakın üç destek noktası daha arar ve adımın kendisini de görüntüyle doğrular.
- `edge` farklı yönlerde hareket eden iki yüzey sınırında, merkezin daha yakın olduğu taraftan bir hareket önerir.

EPE bir vektörün gerçek hareketten Öklid uzaklığıdır. Toplamlar yalnız değişen ve doğrulanabilen konumlar içindir. Zamansal hata değişimi, gerçek hareketle izlenen aynı noktada peş peşe iki tahmin hatasının farkının uzunluğudur. Özellikle yeni 1 piksel eşiği aşımlarını ve yanlış yöne giden konumları inceleyin. Geniş sahada kötüleşme, düşük kapsama veya tek bir sahneye özgü iyileşme oyun yoluna almak için yetersizdir. 0,48 piksel sınırı gereği iki düzeltmenin farkı 1 pikseli aşamaz. Tek başına bu kontrol kalite kanıtı değildir.

`f5-synthetic-motion` yalnız yapay gri kareleri ve değiştirilmemiş F5 vektörlerini yedi gün saklar. ML modeli, oyun görüntüsü veya üçüncü taraf çalışma dosyası içermez.

## Oyunda doğrulanmadı

XeFG ara kareleri, XeLL, VRR, fiziksel ekran, gerçek NR yükü, RX 9070 XT kare süreleri ve giriş gecikmesi bu düzenekte ölçülmez. EPE iyileşmesi görünür ghosting yüzdesi değildir.
