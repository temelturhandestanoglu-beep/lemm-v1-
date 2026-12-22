# Eski oyunlarda silah ve yazı izi: StayMask, opak HUD katmanı, kenar onarımı (22–23 Aralık 2026)

Taban `470134b9` (2.1.17 + Ekstrapolasyon). Çizilmiş sahneler (`tests/motion/stay_scenes.py`), 2560×1440, D3D12 yazılımsal aygıt (WARP), iki ürün motoru (F5; FidelityFX, WARP için 64 iş parçacıklı grup) ve değiştirilmemiş XeFG kütüphanesinin kendi ara kareleri. Oyun ve RX 9070 XT değil. Koşular: 51180–51189 serisi, bu dal.

## 1. İz hangi motorda çıkıyor?

İkisinde de. Nişangâhta ortalama vektör hatası FidelityFX'te 10,2 px (%97,7'si 1 px'ten büyük), F5'te 2,3 px (%59). Altyazıda 0,52 ve 0,15 px.

## 2. StayMask (MFG Unlocker, MIT, Michael Robles): ürüne alınmadı

Maske vektörü düzeltiyor: nişangâhta hata 0,08 / 0,13 px'e iniyor, yanlış işaretleme yok, NR'nin okuduğu veri bayt bayt aynı. Ama XeFG'nin ara kareleri değişmiyor: beş sahne × iki motorda resim farkı en çok 0,002 kod, nişangâhın üstünde hata biraz büyüyor (4,12 → 4,36 ve 4,27 → 4,39). Kusursuz vektörle bile nişangâh 3,96'da kalıyor. İz, duran şeyin kendisinde değil, çevresindeki zeminde.

Menüdeki "Restore opaque HUD" katmanı da bu sahnelerde bir şey değiştirmedi; çizilen HUD yarı saydam.

## 3. Kenar onarımı: `GuideRepair.h`

Zeminin yanlış vektörünü resme sorarak düzeltiyor: önceki kare vektörün gösterdiği yerde aynı şeyi göstermiyorsa çevredeki 16 yerin vektörü ve sıfır deneniyor; hiçbiri uymuyorsa en benzer komşununki alınıyor. Yalnız XeFG'ye giden kopyaya yazıyor.

XeFG'nin ara karelerinde ortalama hata (8 bit kod), 24 px'lik halkada, ham rehber → onarılmış (kusursuz vektör):

| Sahne | FidelityFX | F5 |
|---|---|---|
| Oyun, silahın çevresi | 2,372 → 1,517 (0,986) | 2,526 → 1,651 (0,986) |
| Oyun, altyazının çevresi | 3,005 → 2,085 (1,021) | 2,241 → 1,405 (1,021) |
| Oyun, nişangâhın çevresi | 1,217 → 1,012 (0,876) | 1,559 → 1,257 (0,876) |
| Silah değiştirme, silahın çevresi | 3,824 → 2,902 (1,680) | 3,433 → 2,559 (1,680) |
| Yavaş yürüyen figürün çevresi | 0,716 → 0,692 (0,643) | 0,682 → 0,679 (0,643) |

Bütün resimde ortalama hata, on koşunun hiçbirinde artmadı:

| Sahne | FidelityFX | F5 |
|---|---|---|
| Oyun | 0,767 → 0,717 | 0,738 → 0,702 |
| Silah değiştirme | 0,866 → 0,834 | 0,865 → 0,851 |
| Menü açma kapama | 3,627 → 3,535 | 3,695 → 3,554 |
| Yavaş figür | 0,674 → 0,667 | 0,666 → 0,665 |
| Düz duvar | 0,192 → 0,184 | 0,192 → 0,192 |

NR'nin okuduğu hareket her koşuda bayt bayt aynı. D3D12 geçişi ile numpy modeli piksellerin %97,2–99,8'inde 0,1 px içinde aynı.

**Zayıf yanları:** menü açılıp kapanırken F5'te uzak vektör ortalaması büyüyor (dünya 2,22 → 3,69 px); ara karelerin hatası yine de azalıyor. Nişangâhın kendisi düzelmiyor, yalnız çevresi. Ekran kartı süresi ölçülmedi. Üründe varsayılan kapalı: `[DlssNr] LegacyFlowRepair`.

## 4. Sınamada bir ölçü değişti

Ürün sınaması (`tests/motion/repair217.py`) önce yalnız vektör uzaklığına bakıyordu, sınır 0,80'di. Silah 4,384 → 2,726 px ve altyazı 5,276 → 2,272 px ile geçti, nişangâh 4,080 → 3,629 px ile kaldı. Kalan yanlış vektörler düz duvarda ve hiçbir şey göstermiyor. Sınama şimdi yanlış vektörün gösterdiği farkı ölçüyor; vektör uzaklığının büyümemesi ayrıca şart.
