# Sade V4 · 33. tur · 3,00

**Axle, çift saçak sahnesindeki ağır geçişi 1.445’ten 6 kod² değerine düşürdü.** Aynı yerde V3 30. Bunun yanında hareketli gölgede yeni bir taşma işareti oluştu. Pawl o işareti üretmedi ve Pinion’a göre 20 geçişte hareket hatasını düşürdü. Hiçbir yöntem Pinion’daki 17.346 renk sıçramasını azaltamadı. V3 kullanımda kalıyor.

[Hipotez ve kurallar](PAWL33-PLAN.md) · [Kod](pawl33.py) · [44 koşul](evidence/pawl33_44.json) · [52 koşul](evidence/pawl33_review.json) · [Frenler](evidence/pawl33brake.json)

## İki uçtan hesaplanan hareket

| İkinci ağ, soğuk saçak | V3 | Pinion | Pawl | Ratchet | Axle |
|---|---:|---:|---:|---:|---:|
| Kaydırma (200,117) | 30 | 1.445 | 326 | 326 | 6 |
| Titreşimli kaydırma, aynı konum | 33 | 1.445 | 326 | 326 | 6 |
| Kaydırma (164,121) | 9 | 51 | 51 | 51 | 51 |
| Titreşimli kaydırma, aynı konum | 10 | 51 | 51 | 51 | 51 |

[Ölçüm](evidence/rb33a_score.json) 5→6. fiziksel kareler, ilk iki açık yaş. Birim kod². İlk noktada Axle (1,17,22) → (3,18,21), örtücüsüz eş iki uçta da (4,18,21). Hata vektörünün değişimi (2,1,−1), kareleri toplamı 6. İkinci nokta Pinion ile eşit ve hâlâ V3’ten kötü. [Pinion’un gölge kazanımı](PINION31.md) üç yeni yöntemde de korundu. Gölge 30 Hz, (229,146) için ilk iki geçiş 3 ve 2. Bütün koşullarda üç yöntemin de en yüksek pikseli artık [hareketli kamera](evidence/harbor33a_score.json), ikinci ağ, ışık 48 Hz, (211,152), 16. kare, 747 kod². Aynı anda V3 216. 5×5 parlama tepesi 6.292 ve kakma zemininde V3’e göre 4.079 kod² fazlalık sürüyor.

## Aynı konum ve aynı zaman

| Yöntem | İz azalması | Dalga azalması | Renk hatası azalması | Sıçrama | Taşma işareti | Pinion’a göre iyileşen / kötüleşen geçiş |
|---|---:|---:|---:|---:|---:|---:|
| Pinion | %70,822 | %30,917 | %43,040 | 17.346 | 5.723 | — |
| [Heddle](HEDDLE32.md) | %71,096 | %31,505 | %43,834 | 17.188 | 5.606 | 11.280 / 6.169 |
| Pawl | %70,825 | %30,954 | %43,080 | 17.346 | 5.723 | 20 / 0 |
| Ratchet | %70,825 | %30,954 | %43,079 | 17.346 | 5.723 | 18 / 0 |
| Axle | %70,826 | %30,960 | %43,092 | 17.346 | 5.724 | 18 / 0 |

Her adayın kendi örtücüsüz eşiyle hesaplanan iz MAE, ardışık RGB hata değişiminin RMS’i ve karşıt renk RMS’i V3’ün ilgili ölçülerine göre verildi. 52 koşulda 613.080 açılma merkezi ve 3.065.400 geçiş. Üç yeni yöntemin her birinde üç ölçüden herhangi birinin V3’ü geçtiği koşul sayısı sıfır. Aynı adresteki hareket hatası ise V3’e göre Pawl ve Ratchet’ta 277.185, Axle’da 277.184 geçişte daha yüksek. Axle’da 1.320.162 adım daha düşük ve 1.468.054 adım eşit. Başka bir yöntemden iyi yerel değerler bu hesaba eklenmedi.

Pawl, Ratchet ve Axle’ın Pinion’a göre azalttığı hareket enerjisi sırasıyla 7.312, 7.310, 8.526 kod². Temiz eşler Pinion ile aynı kaldı. Heddle ve Axle’ın Pinion’a göre değiştiği RGB örnekleri ve bunların etkilediği adımlar hiç kesişmedi. Bu iki yöntemi tek gölgelendiricide denemeden birlikte sağlanacak bir kazanım ileri sürülemez. Heddle ile doğrudan karşılaştırıldığında Axle’ın 6.187 adımı daha iyi, 11.280 adımı daha kötü.

## Hareketli gölgedeki yeni kayıp

İkinci ağ, 24 Hz, dünya (69,72), 3. kare. Örtücüsüz eşin 3×3 çevresindeki dokuz RGB değeri de (6,7,8). Pinion gösterimi (8,7,8), Axle (0,7,8). Rec.709 ağırlıklarıyla yerel aralığa göre +0,4252 kod yerine −1,2756 kod fark oluştu. Pawl ve Ratchet (6,7,8) üretti. Sonraki karede hepsinin gösterimi (0,10,9), temiz eş (2,8,8). Pinion ve Axle’ın hata değişimleri (−4,2,1) ve (+4,2,1). İki hareket enerjisi de 21. Pawl ve Ratchet 9. Yalnız hareket enerjisine bakmak renk hatasının yön değiştirdiği bu durumu saklayabilir.

[İki ağda aynı fren uçları](BRAKECHECK34.md) 75.416 geçiş. Koyu ve girdi tonu değişmeyen 46.752 geçişin hareket enerjisi toplamı V3 219.380, Pinion, Heddle ve Axle 228.419, Pawl ve Ratchet 228.407 kod². Koyu zemindeki üç yeni yöntem de V3’ün yaklaşık %4,1 üstünde. V3’ün renk bileşenleri sabitken 11.540 adımın 1.837’si tüm bu adaylarda bir kod eşiğini geçiyor. [34. tur](RUDDER34-PLAN.md) yeniden izdüşüm geçerli fakat yaşın etkisi sürerken iki geçişe uygulanan değişiklikleri ayırıyor.

## Kapsam

6.528 yeni yazılımsal Vulkan karesi. [Duvar ve doku](evidence/pawl33_old.json), [iki levha](evidence/pawl33_camera.json), [çift saçak](evidence/rb33a_score.json), [ışık](evidence/fener33a_score.json), [hareketli kamera](evidence/harbor33a_score.json). [Statik aritmetik](evidence/pawl33cost.json) V3 10.754, Pawl 11.665, Ratchet 11.674 ve Axle 11.676. Okuma 674, yazma 131, bariyer 15. Bunlardan gerçek GPU süresi çıkarılmadı. NVIDIA’ya yakınlık, gerçek RX 9070 XT performansı ve uzun süreli oyun sınavı açık. 2,00 ve 1,00’a geçilmedi. Bağımsız Drift ve Cut bu geliştirme ölçülerine dahil edilmedi.

```bash
source /workspace/scratch/env.sh
python3 -B -m unittest test_pawl33 test_review33 test_report33 test_brakecheck34
python3 -B review33.py /workspace/scratch --first44
python3 -B review33.py /workspace/scratch
python3 -B brakecheck34.py --add 33a
python3 -B report33.py /workspace
```
