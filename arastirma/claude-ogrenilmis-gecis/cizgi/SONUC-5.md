# Sonuç 5: derinlik vermeyen eski oyunlarda Sade 3,00 (23 Aralık 2026, 06:19)

Yazılımsal ölçüm: Mochi'nin gerçek büyük ağı, 640×384, yazılımsal Vulkan, görülmemiş 10 sahne, tek puanlama. Oyun ve RX 9070 XT değil. Sınırlar `ON-KAYIT-5.md` ve `ON-KAYIT-4.md`, tam çıktı `sinav5-sonuc.txt` (derinliksiz) ve `sinav5-derinlikli.txt`.

## Üç zorunlu ölçü, 3,00

| Ölçü | Sınır | İlk Sade | Paketteki önceki kural | Bu kural, derinliksiz | Bu kural, derinlikle |
|---|---|---|---|---|---|
| Ortalama kenar izi | Gerçek 2: 1,456 | 2,299 | 1,478 | **1,440 geçti** | **1,433 geçti** |
| Düz duvar (`duvar-iki`) | 1,000 | 4,674 | 1,201 | **1,125 kaldı** | **1,145 kaldı** |
| Kask arkası ton, sıvalı duvar | ilk Sade: 0,529 | 0,529 | 0,513 | **0,454 geçti** | **0,454 geçti** |
| Kask arkası ton, panelli duvar | ilk Sade: 1,405 | 1,405 | 1,356 | **1,063 geçti** | **1,063 geçti** |

Derinliksiz 25 sınırın 24'ü geçti. Kalan tek sınır düz duvar; o sahnede Gerçek 2'nin kendisi de 1,000'in üstünde (1,031). Derinlikle ilk Sade'nin sınırları 0,514 ve 1,325; ikisi de geçti.

2,00 bütün sınırları geçti: kenar izi 1,341, Gerçek 2 1,456, ilk Sade 2,120.

## Dördüncü ve beşinci sınav birlikte

Ölçülebilen 17 görülmemiş sahne, derinlikle, 3,00: kenar izi 1,634, Gerçek 2 (2,00) 1,622, ilk Sade 2,613. Yani 3,00, Gerçek 2 Geçiş'in 2,00'de bıraktığı kadar iz bırakıyor; iki sınavdan birinde %3 üstünde, ötekinde %2 altında.

## Pakete giren

Bu kural (`54c89277`). Derinlik varken dördüncü sınavın kuralıyla bayt bayt aynı. Ürün sınamasının 9 bölümü geçti; dokuzuncusu artık derinliksiz de koşuyor (önceki kural 2,76 kod, şimdi 0,77).
