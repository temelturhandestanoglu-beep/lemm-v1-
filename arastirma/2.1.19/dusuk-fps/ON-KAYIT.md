# Sınav: 4K, 30 gerçek FPS'te F5 + onarım, FidelityFX + onarımdan iyi mi?

25 Aralık 2026, koşudan önce yazıldı. Geliştirme sahnelerinde (`turn:64/160/256`, `walk:64`, `run:128`) F5 + "Kenar hareketini onar" beşinde de en az hatayı verdi. Aşağıdaki dört sahneyle hiçbir motor, onarım ya da ayar denenmedi (`sahne_sinav.py`).

| Sahne | Ne sınıyor | Hız (4K piksel / kare) |
|---|---|---:|
| `kis` | aydınlık kar, ince dallar, yakın çit, dönüşle koşan adam | 96 |
| `gece` | neredeyse siyah duvarlar, parlak pencere ve lambalar, ters dönüş | 192 |
| `oda` | gerçek perspektifle dönen kamera: kenar ortadan iki kat hızlı | 100 |
| `dur` | kamera duruyor, iki adam yakından zıt yöne koşuyor | 72 |

XeFG'nin kendi dosyası, 3840×2160, 33,33 ms, 2×. Karşılaştırılan: FidelityFX + onarım (Mustafa'nın 24 Aralık akşamı kullandığı ayar) ile F5 + onarım.

Önerilmesi için hepsi gerekir:

1. Bütün resmin ortalama hatası hiçbir sahnede %1'den fazla artmaz; dört sahnenin oran ortalaması 0,98 ya da altı.
2. İki kareden yalnız birinde görünen yerlerde ortalama hata hiçbir sahnede %2'den fazla artmaz; oran ortalaması 0,97 ya da altı.
3. Ekranda duranların (silah, yazı, nişangâh) çevresindeki 36 pikselde hata hiçbir sahnede %5'ten fazla artmaz.
4. 24 koddan fazla şaşan piksel payı hiçbir sahnede 0,05 puandan fazla artmaz.
5. Hiçbir motor yanlış sahne kesmesi bulmaz.
6. Tek bir ara karenin hatası %5'ten fazla artmaz.

Sınırlar sonradan değişmez. Sonuç yazılımsal aygıttandır: RX 9070 XT, FPS ve OpenFG ölçülmez.

**Sonuç:** geçmedi (1, 2 ve 6. sınır). Ayrıntı `SONUC.md`'de.
