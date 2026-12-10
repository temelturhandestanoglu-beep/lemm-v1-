# N3: kamera + kalıntı hareket alanı (prototip, 11 Aralık 2026)

Yol haritasındaki N3 önerisinin bilgisayar ortamında, yapay sahnelerle ölçümü. Oyuna, pakete ya da OptiScaler
koduna hiçbir şey girmedi. GPU kullanılmadı; süre ölçülmedi.

Çalıştırma: `python3 -I n3_prototip.py` (numpy gerekir; sonuçlar `sonuclar.json`). Bir koşu yaklaşık 1 dakika.

## Yöntem

- **Sahneler:** Işın izlemeyle çizilen oda: zemin, duvarlar, kutular, dama ve dalga desenli dokular, 4 örnekli kenar
  yumuşatma, 480x272, 10 kare. Kamera ve nesne hareketi bilindiği için her pikselin gerçek hareketi hesaplanır.
  Derinlik tamponu D3D biçiminde (klasik sonlu ya da ters Z).
- **Blok (temel çizgi):** 8x8 blok, üç katlı ışıklılık piramidi, SAD araması, sıfır ve komşu blok adaylarıyla yayılım,
  alt piksel parabolü. FidelityFX Optical Flow'un yaklaşımına benzer ama onun kendisi değildir. AMD'nin shader'ı ve F5
  burada çalıştırılamadı.
- **Kamera + kalıntı (önerilen):**
  1. Blok hareketlerinden ve derinlikten kameranın dönmesi, ötelenmesi, odak uzaklığı ve derinlik biçimi
     RANSAC + Gauss-Newton ile kestirilir. Oyunun görüş açısı ve derinlik biçimi bilinmek zorunda değil.
  2. Blok araması önceki karenin kamera modelinden başlar. İlk karede tüm karenin kaba kayması kullanılır.
     Güdümlü ve güdümsüz aramadan blok başına SAD'ı düşük olan alınır.
  3. Piksel başına hareket derinlikten hesaplanır. Blok hareketi görüntüyü açıkça daha iyi açıklıyorsa (hareketli
     nesne, HUD) o blokta blok hareketi kalır.
- **Ölçüt:** Uç nokta hatası (EPE, piksel). Hareket yönü OpenNR ile aynı: önceki konum eksi şimdiki konum.

## Sonuçlar (sabit sahne pikselleri, tohum 1)

| Sahne | Blok ort / p95 (px) | Kamera+kalıntı ort / p95 (px) | Hatası >1 px olan pikseller |
| --- | --- | --- | --- |
| Yavaş dönüş (1,5°/kare) | 0.54 / 1.73 | 0.09 / 0.11 | %12 → %0 |
| Hızlı dönüş (6°/kare, ~52 px) | 25.81 / 69.77 | 0.09 / 0.09 | %72 → %0 |
| İleri yürüyüş + yan adım | 0.47 / 1.47 | 0.07 / 0.14 | %11 → %1 |
| Dönüş + hareketli kutu | 0.51 / 1.58 | 0.07 / 0.16 | %12 → %1 |
| Dokusuz duvarlar | 6.26 / 26.76 | 1.16 / 2.74 | %74 → %39 |
| HUD katmanı | 0.90 / 2.16 | 0.32 / 0.49 | %15 → %3 |
| Görüntü gürültüsü | 0.65 / 1.94 | 0.19 / 0.80 | %18 → %4 |
| Ters Z derinlik tamponu | 0.51 / 1.58 | 0.14 / 0.43 | %12 → %2 |

Diğer bölgeler:

- **Hareketli nesnenin kendisi:** fark yok, öneri biraz geride (ort 1.73 → 1.98, p95 10.5 → 11.4). Kalıntı seçim
  eşiği nesne kenarlarında hâlâ kamera tarafına kayıyor.
- **HUD pikselleri:** fark yok (ort 1.59 → 1.83).
- **Açığa çıkan bölgeler:** medyan büyük ölçüde düşüyor (hareketli kutu sahnesinde 7.81 → 0.23), p95 değişmiyor
  (42–45 px). Bu bölgelerde önceki karede veri yok; hiçbir yöntem doğrusunu bilemez.
- **Tekrarlanabilirlik:** 2, 3, 4 tohumlarıyla hızlı dönüşte p95 0.07–0.09, hareketli kutuda 0.24–0.30, dokusuz
  duvarda 2.45–2.62. Gürültülü sahnede bir tohum 0.73 verdi.
- **Odak uzaklığı:** İleri yürüyüşte ve dokusuz duvarda yanlış kestirildi (%15–31), ama hareket yine doğru. İleri
  harekette odak ile derinlik ölçeği birbirinden ayrılamıyor; hareket alanı bundan etkilenmiyor.

## Sınırlar

- Sahneler yapay ve basit: kenar yumuşatma var ama hareket bulanıklığı, saydam yüzey, parçacık, ışık değişimi yok.
- Derinlik tamponu kusursuz. Gerçek oyunda derinlikte HUD, gökyüzü, saydam yüzey ve MSAA sorunları olur. BO2'nin
  derinlik biçimi bu çalışmada doğrulanmadı.
- Temel çizgi FidelityFX Optical Flow'un kendisi değil. Gerçek fark daha küçük ya da daha büyük olabilir.
- GPU maliyeti ölçülmedi. Kamera kestirimi blok başına ~2000 gözlemle yapılıyor; CPU'da C++ ile milisaniyenin altında
  olması beklenir (tahmin). Piksel başına hareket ve seçim bir compute geçişi.
- Hızlı dönüşte ilk kareyi yakalamak, tüm karenin kaba kaymasına dayanıyor. Sahne kesmesinden sonra da gerekir.

## Call of Duty: World at War gerçek kaydı (2026-12-11, RX 9070 XT, 2560x1440)

- Kayıt kodu oyunda çalıştı: Present görüldü, tuşlar algılandı, çökme yok.
- Scroll Lock kaydı: 30 kare renk ve gerçek derinlik (D24S8, biçim 75). Derinlik renkle hizalı (görsel kontrol). Klasik Z: dünya 0.95–0.99, gök 1.0, eldeki silah ~0.015.
- Pause kaydı World at War'da işe yaramadı: oyun Pause tuşuyla duraklama menüsünü açıyor, iki renk kaydı da menü görüntüsü.
- Sahnede kamera neredeyse sabit: ilk 11 karede yarım çözünürlükte ~1 px/kare dikey kayma, sonra durgun. Silah animasyonu hareket ediyor. Bu kayıt kamera dönüşündeki kazancı ölçemez.
- Bulunan hata: eldeki silah (görüş modeli) dünya kamerasıyla hareket etmiyor ama kamera modeline giriyordu. Kamera neredeyse sabitken model silahın hareketini kameranın yer değiştirmesi sanıyor, öteleme binlerce birime kaçıyor ve silah piksellerine anlamsız büyük hareket veriyordu (ortalama 14.2 px, bir karede 131 px).
- Düzeltme: derinliği 0.1'in altındaki pikseller kamera modeline girmiyor, blok hareketiyle taşınıyor.

| --fov 80.7 (cg_fov 65, 16:9) | blok | kamera+kalıntı (eski) | kamera+kalıntı (silah ayrık) |
|---|---|---|---|
| fotometrik hata | 0.00305 | 0.00365 | 0.00340 |
| kamera seçilen oran | – | %68 | %83 |
| kamera modeline uyan blok | – | %96.4 | %97.9 |
| ortalama hareket | – | 14.2 px | 0.69 px |

Sabit kamerada blok eşleme doğal olarak iyi; fotometrik ölçüt alt piksel farkını göstermiyor. Kamera dönüşlü bir kayıt gerekiyor.
