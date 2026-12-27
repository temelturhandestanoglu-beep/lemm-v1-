# Tek geçişte NVIDIA NGX ve tarihsel AMD çıktısı

[Kaynak ve sürümler](../../reference/README.md) · [Kimlik denetimi](../../reference/compare.py) · [Yeni hesap](historical.py) · [Tüm değerler](historical.json) · [Testler](test_historical.py)

Bu dört çift, Tomb Raider (2013) içindeki **tek bir durağan görüntünün** iki farklı model ailesi ve iki çözünürlükteki çıktılarıdır. Her çiftte özgün NVIDIA NGX kaydı RTX 5090, tarihsel DLSSNR-AMD Linux kaydı RX 9070 XT üzerinde alınmış. Small için NGX 310.9.16 ve Mochi 0.0.6-linux-preview, Silver için NGX 310.8.0 ve Mochi 0.0.2.5 kullanılmış. Kamera sabit, geçmiş sıfırlanmış ve geçiş sayısı bir. Sekiz kayıt da özgün RGB8 PNG.

**Silver 1080p'de tam kare SSIM 0,996833 iken en düşük karoda 0,883619.** Aynı görüntüde en yüksek ortalama renk farkı ve en yüksek ortalama RGB hatası farklı yerlerde. Tek bir genel ölçü, yerel sapmanın büyüklüğünü ve konumunu saklayabilir.

## Tam kare

Sekiz SHA-256 kimliği doğrulandı. Dört tam karede ve daha önce tanımlı 16 bölgede RGB MAE ve PSNR altı ondalıkta eski kayıtla eşleşti. Dört görüntüde 3.600'er karonun sayısı, 95. yüzdelik RGB MAE, en yüksek RGB MAE ve konumu da doğrulandı.

| Model | Boyut | RGB MAE | PSNR (dB) | SSIM | MS-SSIM | ΔE₀₀ ort. | ΔE₀₀ %95 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Small | 1080p | 0,576 | 49,15 | 0,997764 | 0,999265 | 0,503 | 1,081 |
| Silver | 1080p | 0,906 | 45,56 | 0,996833 | 0,998857 | 0,647 | 1,388 |
| Small | 1440p | 0,566 | 49,40 | 0,997582 | 0,999195 | 0,503 | 1,077 |
| Silver | 1440p | 0,657 | 47,99 | 0,997595 | 0,999177 | 0,550 | 1,190 |

Silver 1080p'de AMD çıktısı ortalamada 0,416 Y′ kodu daha açık. Koyu ahşap bölgesinde bu fark +1,018, gökyüzünde +0,167 kod. Aynı modelin 1440p kaydında tam kare farkı +0,084, yüz çevresi −0,295 kod. Sabit bir parlaklık düzeltmesi bu bölgelerde farklı sonuç verir. Küçük ortalama renk farkı da bütün pikselleri tanımlamıyor. Silver 1080p'de en yüksek ΔE₀₀ değeri (1003, 1067) pikselinde 6,725.

| Model | Boyut | Y′ işaretli fark | Yerel kontrast NGX / AMD | Kontrast MAE | Kenar MAE | Ters / güçlü çift |
|---|---:|---:|---:|---:|---:|---:|
| Small | 1080p | −0,005 | 9,770 / 9,782 | 0,139 | 0,540 | 0 / 1.101.749 |
| Silver | 1080p | +0,416 | 9,321 / 9,254 | 0,198 | 0,611 | 0 / 1.036.382 |
| Small | 1440p | +0,004 | 8,992 / 8,979 | 0,134 | 0,543 | 1 / 1.800.396 |
| Silver | 1440p | +0,084 | 8,442 / 8,429 | 0,144 | 0,529 | 2 / 1.612.665 |

## En kötü karolar

Her hücrede ölçü ve karonun başlangıç konumu birlikte. Alan seçimi her sütunda bağımsız.

| Model ve boyut | En yüksek RGB MAE | En düşük SSIM | En yüksek ortalama ΔE₀₀ | En yüksek kontrast MAE |
|---|---:|---:|---:|---:|
| Small 1080p | 3,396 (744, 408) | 0,984743 (1056, 576) | 1,451 (744, 408) | 0,929 (744, 408) |
| Silver 1080p | 8,458 (1080, 1056) | 0,883619 (1032, 1032) | 3,613 (1056, 1032) | 2,045 (936, 528) |
| Small 1440p | 2,040 (1184, 960) | 0,981436 (2432, 640) | 1,019 (1184, 992) | 0,666 (1184, 992) |
| Silver 1440p | 5,298 (1312, 800) | 0,974668 (1344, 800) | 2,186 (1312, 800) | 0,965 (1280, 800) |

## Güncel Sade araştırmasına aktarım

[Üç güç matrisinde](../MATRIX.md) 2,00 ve 3,00 çok yüksek öncelikli, 1,00 yüksek öncelikli. Bu kayıtlar tek değerlendirmeye ait. Sade'nin 2,00 ayarına, V3 veya V4'e ya da yeni OPTIMIZED ağa bunlardan puan verilemez. **2,00 için** [iki katkıyı kestiren yöntemler](../two/README.md) aynı ağ, giriş, geçmiş, hareket alanları, üslup, çözünürlük, kare ve çıkış aşamasında 2,00 V3 kontrolüyle sınanmalı. Eksik fazın doğruluğu için iki gerçek geçişi de hesaplayan ayrı bir eş gerekir. V3 ile fark, başlı başına kalite artışı veya kaybı göstermez.

Aynı koordinatlarda SSIM, ΔE₀₀, gölgelerde açıklık farkı, kontrast ve kenar farkı ayrı raporlanabilir. Karo büyüklüğü ve ölçüm bölgeleri yeni görüntülerin boyutu ve içeriği için sonuçlar açılmadan sabitlenmeli. Tek ortalamaya dayanmak yerine en kötü konum ve koşul da tutulmalı. Hareket boyunca ayrıca doğru ve bozuk vektörlerle, örtücülü ve örtücüsüz eşler, hareketsiz hedefte yeni renk adımları ve çıkışın girişten uzaklığı ölçülmeli. [Hareketli sahne ölçümü](../SCENE-SCORE.md) bu ayrımı tarif eder. Buradaki tek karelerle iz, zamanlama, güç geçişi veya kare üretimi sınanamaz.

## Tanımlar

* Ölçüler AMD eksi NGX yönündedir. MAE üç kanalın mutlak fark ortalaması, PSNR 255 tepe değeriyle hesaplanır. Tam sayı toplamları yeniden çıkarılır. Tam kare ve daha önce kaydedilmiş dört bölge için altı ondalıkta [eski değerlerle](../../reference/baseline.json) eşleşme zorunludur. RGB sırası korunur. Kayıtta kaydırma ve yeniden boyutlandırma yapılmaz. Özgün hizalama şüphesi denetimi çalışır.
* Y′ kod parlaklığı, 0,2126 R + 0,7152 G + 0,0722 B. SSIM bu eksende 11×11 Gauss penceresi, σ=1,5, 255 aralığı, K₁=0,01 ve K₂=0,03 ile hesaplanır. Varyans ve kovaryans aynı normalize ağırlıklıdır. Yalnız tamamen içerideki pencereler sayılır. Yerel kontrast her penceredeki Y′ standart sapmasıdır. Kontrast MAE iki karşılığın standart sapmaları arasındaki mutlak farkın ortalamasıdır.
* MS-SSIM tam karede beş ölçek kullanır. Her adımda sol üstten başlayarak 2×2 ortalaması alınır, varsa sonda tek kalan satır veya sütun atılır. İlk dört ortalama kontrast-yapı terimi ile son ölçeğin ortalama SSIM değeri sıfırdan sınırlanır. Sırasıyla 0,0448, 0,2856, 0,3001, 0,2363 ve 0,1333 üsleriyle çarpılır. Kırpım ve filtre tanımları farklı olan yazılımlarda sonuçlar değişebilir.
* Renk hesabında SDR kodları sRGB, beyaz nokta D65, gözlemci 2° kabul edildi. Doğrusal RGB'den XYZ ve CIELAB'a geçildi. Her pikselde ΔE₇₆, açıklık L*, doygunluk yerine kullanılan C*ab ve tüm katsayıları bir olan CIEDE2000 hesaplandı. Varsayılan renk uzayı ekran kalibrasyonunu kanıtlamaz. Bu sayılar algılanabilirlik ya da kabul eşiği sayılmaz.
* Kenar hesabı içteki bütün yatay ve düşey komşu çiftlerinin işaretli Y′ farklarına dayanır. Kenar MAE iki fark arasındaki ortalama mutlak hatadır. NGX eğimi mutlak en az 8 kod olan çiftlerde eğimi küçülenler ve işareti ters dönenler ayrıca sayılır. Bu tanısal alt küme yeni bir geçme koşulu getirmez.
* Karo boyu 1080p'de 24, 1440p'de 32 pikseldir. Tam görüntü 80×45 örtüşmeyen karoya ayrılır. Her ölçü kendi en kötü karosunu seçer. SSIM en küçük, diğerleri en büyük ortalamayı kullanır. Karo ve bölge içinde kalan tam pencereler alınır. Eşitlikte ilk satır ve ardından ilk sütun önce gelir. Konumlar sıfır tabanlı sol üst (x, y) şeklindedir.

## Tekrar

[Sekiz dosyanın kaynağı ve sürümü](../../reference/README.md) önceki kayıtta verilmiştir. Kayıt NumPy 2.3.5, SciPy 1.17.0 ve Pillow 13.0.0 ile oluşturuldu. PNG dosyalarının adları [okuyucudaki](../../reference/compare.py) sekiz anahtara `.png` eklenerek oluşturulur. Bu dosyalar depoya konmadı.

```bash
cd /workspace/sade/arastirma/sade-v4/mochi/nvidia
source /workspace/scratch/env.sh
ulimit -v 670000
taskset -c 0 nice -n 19 python3 -B -m unittest -v test_historical
taskset -c 0 nice -n 19 python3 -B historical.py /workspace/scratch/mochi40/nv41 --verify
```

`--verify` bütün PNG'leri yeniden açar. [Kaydı](historical.json) değiştirmeden kaynak, ortam ve sonuçların tam eşliğini ister. Doğrulama seçeneği olmadan çalıştırmak aynı JSON dosyasını üretir. 11 birim testi geçti. Testler PNG gerektirmeden kaydın toplamlarını, [Sharma, Wu ve Dalal'ın CIEDE2000 örneklerinden](https://hajim.rochester.edu/ece/sites/gsharma/ciede2000/) dokuz çifti, SSIM pencerelerini, kenar yönünü ve karo seçimini denetler.
