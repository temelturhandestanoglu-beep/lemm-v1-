# Sade hız sürümü: görüntü aynı mı? (sınır yazımı)

23 Aralık 2026, puanlamadan önce yazıldı. Karşılaştırma: `ea986d71` paketinin gölgelendiricisi (y1) ile yeni hızlı gölgelendirici (h12, `il.comp` sha256 `9ba1bee2…`). Ağ cevapları kayıttan oynatılıyor, iki sürüm aynı cevabı görüyor. Yazılım sürücüsü (lavapipe); ekran kartı ölçümü değildir.

Tasarımda görülen sahneler: hz (h-tugla, h-silah, h-iki kaba vektörlü), hq (ikisi), c4 (g-karanlik, g-lekeli, g-parlak, g-sis), b1 (hybrid-shadows, 2560x1440). Bunlar sınav sayılmaz.

## Görülmemiş sahneler

1. Cronos yolu: g-boya, g-fayans, g-kemer, g-direk, g-yuruyen, g-isik (640x384, 12 kare; 2,00 ve 3,00)
2. Sekizinci sınavın gerçek iki geçiş kayıtlı sahneleri: gp (3), hp (3)
3. 2560x1440 gerçek görüntüler: kemerli geçit (brixelizer), hangar (variable-shading), gemi (cas), atölye (hybrid-reflections); her biri kaba vektörlü

## Sınırlar (her sahnede, y1'e göre)

| Ölçü | Sınır |
|---|---|
| Ağa giren resim | bit bit aynı |
| Ortalama fark | en çok 0,40 basamak (255'te) |
| 2 basamaktan çok ayrılan piksel | en çok %0,60 |
| 4 basamaktan çok ayrılan piksel | en çok %0,20 |
| Kanal ortalamasının kayması | en çok 0,10 basamak |
| Blok sınırında fark sıçraması / blok içi (yalnız 2560x1440) | en çok 1,15 |
| Kare kare değişim, hareketi geri alınmış duvarda (yalnız 2560x1440) | y1'in en çok 1,02 katı |

Ayrıca üç zorunlu Sade ölçüsü yeniden alınır: ortalama kenar izi en çok 2,836, açık duvar izi en çok 1,000, kask arkasındaki ton farkı en çok 1,351 (y1: 2,578 / 0,225 / 0,951).

Bir sınır tutmazsa sonuç "geçti" diye yazılmaz; neden bulunur, düzeltilir ve yeni sahnelerle yeniden sınanır.
