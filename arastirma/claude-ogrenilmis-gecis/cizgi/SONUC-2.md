# Sonuç 2: ikinci sınavdan kaldı, iz büyük ölçüde azaldı (23 Aralık 2026)

Yazılımsal ölçüm: Mochi'nin gerçek büyük ağı, 640×384, yazılımsal Vulkan. Oyun ve RX 9070 XT değil. Tam çıktı `sinav2-sonuc.txt`, sınırlar `ON-KAYIT-2.md`.

| 10 yeni sahne, ortalama | İlk Sade 2,00 | Kural 2 2,00 | İlk Sade 3,00 | Kural 2 3,00 | Gerçek 2 |
|---|---|---|---|---|---|
| Eski kenar çizgisi (kod) | 0,586 | 0,339 | 0,364 | 0,294 | 0,215 |
| Oynama | 0,861 | 0,804 | 0,976 | 0,889 | – |
| Tek/çift kare farkı | 0,561 | 0,507 | 0,652 | 0,572 | – |
| Gerçek 2'ye uzaklık | 2,564 | 2,539 | 3,354 | 3,326 | 0 |
| Ayrıntı gücü | 1,004 | 1,003 | 1,015 | 1,013 | 1 |

**Kaldığı sınır:** çizgi fazlası. 2,00'de 0,124 ve 3,00'te 0,079 kod, sınır 0,03. Sahneler: düz duvar, kapı (yalnız 2,00), kar. Titreme, renk, keskinlik ve baskı sınırlarının hepsi geçti.

## Kalanın nedeni

1. **Yumuşak leke.** Yeni açılan şeritte öteki geçişin tonu, figürün bulaştığı piramit dolgusundan geliyordu.
2. **Ağın kendi gölgesi.** Düz duvarda `cizgi` ölçüsünün kalanı eski kenar değil. Ağ, figürün yanına gölge çiziyor; aynı gölge Gerçek 2'de daha büyük (şeritte 9–22 kod, Sade'de 7–13). 14 kat büyütülmüş resimde eski sınırda çizgi yok.

`cizgi` ölçüsü duvar dokusunu ve bu gölgeyi de sayıyor. Bu yüzden `hat.py` eklendi: eski sınırın 32 piksellik parçalarında sınıra dik profil, parça boyunca ortalanmış. Yalnız sınır boyunca tutarlı olan çizgiyi sayar. Aynı sahnelerde 2,00: Ortak Hızlı 3,99, ilk Sade 3,28, kural 2 2,68, Gerçek 2 3,02. Düz duvarda 3,70 / 2,37 / 0,78 / 0,61.

## Elenen düzeltmeler (aynı sahnelerde, artık görülmüş)

| Deneme | Sonuç |
|---|---|
| Tonu bu geçişin "yeni eksi eski" farkıyla düzeltmek (0,6 ve 1,0) | çizgi 0,339'dan 0,68–1,10'a, titreme arttı |
| Ağın yanlış girdiye verdiği tepkiyi geri eklemek (κ = 0,3–1,4) | her sahnede Gerçek 2'ye uzaklık arttı, κ = 0 en iyisi |
| Uzak komşudan ton, ani ışıkta da açık | 3,00'te tek/çift 1,12'den 1,36'ya çıktı |
| Yakın halkaya daha çok ağırlık vermek | hiçbir ölçü değişmedi |
