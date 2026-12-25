# 4K'da 30 gerçek FPS'ten 60: ara karede bozulma nereden geliyor

24–25 Aralık 2026. İstek: "eski upscale olmayan oyunlar, 4K, base 30 FPS, 2×, XeFG veya OpenFG 60 FPS: artifakt ve ghosting'i azaltma, daha da akıcı yapma, latency'i düşürme".

XeFG'nin kendi dosyası (2.1.17'deki `libxess_fg.dll`), yazılımsal aygıtta (WARP), 3840×2160, `frameRenderTime` 33,33 ms. Sahneler çizilmiş (`sahne.py`): sokak, elde silah, yazı, direkler, koşan adam; gerçek hareketi ve gerçek ara karesi biliniyor. Oyun ve RX 9070 XT değildir. OpenFG burada koşulamıyor (NVIDIA dosyası gerekiyor), ama aynı hareket kılavuzunu alıyor.

## Geliştirme sahneleri (koşu `51658231039`)

Ortalama hata, kod. Parantez içi: 24 koddan fazla şaşan piksel payı.

| Sahne, 4K piksel / kare | Kusursuz hareket | FidelityFX | FidelityFX + onarım | F5 | **F5 + onarım** |
|---|---:|---:|---:|---:|---:|
| `walk:64` | 0,609 | 0,700 | 0,693 | 0,691 | **0,658** |
| `turn:64` | 1,185 | 1,479 | 1,322 | 1,420 | **1,299** |
| `run:128` | 1,966 | 2,382 | 2,190 | 2,203 | **2,053** |
| `turn:160` | 2,658 | 3,417 | 3,135 | 3,223 | **2,988** |
| `turn:256` | 3,844 (%2,2) | 5,394 (%4,9) | 4,961 (%4,1) | 4,826 (%3,7) | **4,443 (%3,1)** |

Ekranda duranların (silah, yazı, nişangâh) çevresindeki 36 piksel:

| Sahne | Kusursuz | FidelityFX | FidelityFX + onarım | **F5 + onarım** |
|---|---:|---:|---:|---:|
| `walk:64` | 1,06 | 2,58 | 1,25 | 1,27 |
| `turn:64` | 2,67 | 6,87 | 3,29 | **3,14** |
| `run:128` | 4,10 | 8,14 | 4,88 | **4,45** |
| `turn:160` | 5,49 | 9,11 | 6,59 | **6,36** |
| `turn:256` | 7,02 | 11,62 | 9,37 | **8,17** |

- Onarım ("Kenar hareketini onar") iki motorda da en büyük tek kazanç: silah ve yazı çevresindeki hatanın fazlasını yarıdan çok azaltıyor.
- F5, FidelityFX'in yanlış bulduğu hızlı hareketi daha iyi buluyor: `turn:256`'da ortalama vektör hatası 15,9'a karşı 7,9 piksel.
- Kalan hatanın çoğu XeFG'nin kendisinden: gerçek hareket verilse de `turn:256`'da 3,84.
- Yanlış sahne kesmesi hiçbir motorda yok.

**Kazandırmayanlar:** onarımın daha uzağa bakan hâli (`uzak`; F5'te fark %0–1), FidelityFX'i yarım boyda çalıştırmak (daha kötü), gerçek derinlik vermek (fark %1'in altında).

## Sınav (koşu `51666072797`): F5 + onarım **geçmedi**

Dört görülmemiş sahne, sınırlar `ON-KAYIT.md`'de önceden yazıldı.

| Sahne | FidelityFX + onarım | F5 + onarım | Oran | Yalnız birinde görünen yer | Durağan şeylerin çevresi |
|---|---:|---:|---:|---:|---:|
| `kis:96` | 2,379 | 2,407 | 1,012 | 17,31 → 16,88 | 6,02 → 6,00 |
| `gece:192` | 1,523 | 1,484 | 0,974 | 5,15 → 4,88 | 1,77 → 1,50 |
| `oda:100` | 1,462 | 1,476 | 1,010 | 4,18 → 4,21 | 3,31 → 3,42 |
| `dur:72` | 0,623 | 0,616 | 0,989 | 6,55 → 6,67 | 0,01 → 0,01 |
| Ortalama oran | | | **0,996** (sınır 0,98) | **0,987** (sınır 0,97) | |

| Sınır | Sonuç |
|---|---|
| 1. Bütün resim | kaldı: `kis` %1,2 kötü (sınır %1), ortalama 0,996 |
| 2. Yalnız birinde görünen yer | kaldı: ortalama 0,987 |
| 3. Durağan şeylerin çevresi | geçti (en çok +%3,3) |
| 4. 24 koddan fazla şaşan pay | geçti (en çok +0,05 puan) |
| 5. Yanlış sahne kesmesi | geçti |
| 6. Tek kare | kaldı: üç sahnede +%5,3–6 |

Geliştirme sahnelerindeki %2–10 kazanç yeni sahnelere taşınmadı. Geliştirme sahnelerinin çoğunda resim yalnız öteleniyordu; perspektifli odada ve ince dallarda F5 geride. **Karar:** varsayılan ve öneri FidelityFX + onarım olarak kalır, F5 menüde seçenek olarak durur.

## Doğrulanan: onarım

"Kenar hareketini onar" iki kümede de kazandırıyor (FidelityFX, dokuz sahnenin dokuzunda bütün resim daha iyi):

| Görülmemiş sahne | Bütün resim | Silah ve yazı çevresi |
|---|---:|---:|
| `kis:96` | 2,471 → 2,379 (−%3,7) | 7,56 → 6,02 (−%20) |
| `gece:192` | 1,680 → 1,523 (−%9,3) | 2,02 → 1,77 (−%12) |
| `oda:100` | 1,514 → 1,462 (−%3,4) | 3,84 → 3,31 (−%14) |
| `dur:72` | 0,641 → 0,623 (−%2,8) | 0,01 → 0,01 |

Bedeli: `dur`'da yalnız bir karede görünen yerde 24 kodu aşan pay %9,5'ten %10,0'a çıkıyor.

Kusursuz hareketle ulaşılabilecek hata: 2,086 / 1,158 / 1,364 / 0,553.

## Ölçülemeyen

F5'in 4K'da karta yükü. Mustafa'nın 1440p World at War günlüklerinde kart süresi F5'le (22 Aralık) 13,0–14,7 ms, FidelityFX + onarımla (24 Aralık) 13,0–13,5 ms, ama NR sürümü de değişti; karar verdirmez.

## Akıcılık: ekranın tazeleme hızı (aritmetik, ölçüm değil)

Saniyede 60 kare, değişken tazeleme (FreeSync) kapalıyken 144 Hz ekranda eşit aralıkla gösterilemez: 144 / 60 = 2,4, yani kareler sırayla 2 ve 3 tazeleme (13,9 ve 20,8 ms) ekranda kalır. 120 Hz'de her kare tam 2 tazeleme (16,7 ms) kalır. 30 gerçek FPS'te 2× için ya FreeSync açık olmalı ya da ekran 120 Hz'e alınmalı. 4× (120 FPS) için de 120 Hz tam oturur.
