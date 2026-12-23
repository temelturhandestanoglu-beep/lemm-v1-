# Eski oyunlarda silah ve yazı izi: StayMask, opak HUD katmanı, kenar onarımı (22–23 Aralık 2026)

Taban `470134b9` (2.1.17 + Ekstrapolasyon). Çizilmiş sahneler (`tests/motion/stay_scenes.py`), 2560×1440, D3D12 yazılımsal aygıt (WARP), iki ürün motoru (F5; FidelityFX, WARP için 64 iş parçacıklı grup) ve değiştirilmemiş XeFG kütüphanesinin kendi ara kareleri. Oyun ve RX 9070 XT değil. Koşular: 51180–51189 serisi, bu dal.

## 1. İz hangi motorda çıkıyor?

İkisinde de. Nişangâhta ortalama vektör hatası FidelityFX'te 10,2 px (%97,7'si 1 px'ten büyük), F5'te 2,3 px (%59). Altyazıda 0,52 ve 0,15 px.

## 2. StayMask (MFG Unlocker, MIT, Michael Robles): ürüne alınmadı

Maske vektörü düzeltiyor: nişangâhta hata 0,08 / 0,13 px'e iniyor, yanlış işaretleme yok, NR'nin okuduğu veri bayt bayt aynı. Ama XeFG'nin ara kareleri değişmiyor: beş sahne × iki motorda resim farkı en çok 0,002 kod, nişangâhın üstünde hata biraz büyüyor (4,12 → 4,36 ve 4,27 → 4,39). Kusursuz vektörle bile nişangâh 3,96'da kalıyor. İz, duran şeyin kendisinde değil, çevresindeki zeminde.

Menüdeki "Restore opaque HUD" katmanı da bu sahnelerde bir şey değiştirmedi; çizilen HUD yarı saydam.

## 3. Kenar onarımı: `GuideRepair.h`

Zeminin yanlış vektörünü resme sorarak düzeltiyor: önceki kare vektörün gösterdiği yerde aynı şeyi göstermiyorsa çevredeki 16 yerin vektörü ve sıfır deneniyor; hiçbiri uymuyorsa en benzer komşununki alınıyor. Sonra her piksel, kendi vektörüyle yenisini tam boyda karşılaştırıp uyanı tutuyor. Yalnız XeFG'ye giden kopyaya yazıyor.

XeFG'nin ara karelerinde ortalama hata (8 bit kod), 24 px'lik halkada, ham rehber → onarılmış (kusursuz vektör). Son sürüm, `a4c89600`:

| Sahne | FidelityFX | F5 |
|---|---|---|
| Oyun, silahın çevresi | 2,372 → 1,566 (0,986) | 2,526 → 1,736 (0,986) |
| Oyun, altyazının çevresi | 3,005 → 2,097 (1,021) | 2,241 → 1,451 (1,021) |
| Oyun, nişangâhın çevresi | 1,217 → 1,025 (0,876) | 1,559 → 1,273 (0,876) |
| Silah değiştirme, silahın çevresi | 3,824 → 2,997 (1,680) | 3,433 → 2,649 (1,680) |
| Yavaş yürüyen figürün çevresi | 0,716 → 0,687 (0,643) | 0,682 → 0,678 (0,643) |

Bütün resimde ortalama hata, on koşunun hiçbirinde artmadı:

| Sahne | FidelityFX | F5 |
|---|---|---|
| Oyun | 0,767 → 0,716 | 0,738 → 0,703 |
| Silah değiştirme | 0,866 → 0,833 | 0,865 → 0,851 |
| Menü açma kapama | 3,627 → 3,537 | 3,695 → 3,548 |
| Yavaş figür | 0,674 → 0,666 | 0,666 → 0,664 |
| Düz duvar | 0,192 → 0,185 | 0,192 → 0,191 |

NR'nin okuduğu hareket her koşuda bayt bayt aynı. D3D12 geçişi ile numpy modeli piksellerin %97,3–99,9'unda 0,1 px içinde aynı.

**Zayıf yanları:** nişangâhın kendisi düzelmiyor, yalnız çevresi. Ekran kartı süresi ölçülmedi. Üründe varsayılan kapalı: `[DlssNr] LegacyFlowRepair`.

## 4. Ürün sınaması ve elenen ara sürümler

`tests/motion/repair217.py`, 1920×1080, F5. İlk ölçü yalnız vektör uzaklığıydı, sınır 0,80: silah 4,384 → 2,726 px ve altyazı 5,276 → 2,272 px geçti, nişangâh 4,080 → 3,629 px kaldı. Kalan yanlış vektörler düz duvarda ve hiçbir şey göstermiyor. Sınama şimdi yanlış vektörün gösterdiği farkı ölçüyor; vektör uzaklığının büyümemesi ayrıca şart.

| Sürüm | Silah | Nişangâh | Altyazı | Yavaş figürün çevresi (sınır × 1,02) |
|---|---|---|---|---|
| Yarım boy karar | × 0,39 | × 0,41 | × 0,36 | 0,872 → 0,944, kaldı |
| 2 pikselden az farka dokunma | × 0,43 | × 0,47 | × 0,39 | 0,872 → 0,919, kaldı |
| Her piksel tam boyda karar veriyor | × 0,37 | × 0,35 | × 0,34 | 0,872 → 0,814, geçti |

Boyut değişimi, D3D12 hata ayıklama katmanı ve GPU doğrulaması altında temiz (`404d86b1`).
