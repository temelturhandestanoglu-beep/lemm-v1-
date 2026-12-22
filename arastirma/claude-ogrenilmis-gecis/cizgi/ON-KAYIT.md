# Ön kayıt: Sade'nin eski kenar çizgisini silen genel kural (23 Aralık 2026, 00:25)

Sınav sonuçları görülmeden yazıldı. Kural bundan sonra değişmez; değişirse yeni sahnelerle yeni sınav gerekir.

**Kural:** `kural.patch` (taban `53c9bb8d`), `il.comp` SHA-256 `edf1b0174164e98089990bea789d4d9e2de3291c0d24af96ca6a1c52b222e55f`. Önceki kareden gelen her şey (öteki geçiş, bu geçişin eski cevabı, güven haritası) ekrana yalnız benzer renkli dokuz noktanın ortalamasıyla girer. Bütün ince ayrıntı bu karenin ölçümünden gelir. Ağın girdisi ve geçmişi değişmez.

**Ayarlandığı sahneler:** kask sahnesi (3 dizi, 14 kare) ve ani ışık sahneleri (3 dizi, 20 kare). Sınav sahneleri bunlarda yok.

**Sınav:** `sinav_veri.py`, 10 yeni sahne × 10 kare, 640×384. Mochi'nin gerçek büyük ağı, yazılımsal Vulkan. Oyun ve RX 9070 XT değil. Karşılaştırma: paketteki Sade (`53c9bb8d`). Referans: Gerçek 2.

| Ölçü (`sinav_olc.py`) | Geçme sınırı |
|---|---|
| Eski kenar çizgisi, ortalama | Sade'nin en çok %50'si, 2,00 ve 3,00 |
| Eski kenar çizgisi, her sahne | Sade'den en çok 0,10 kod fazla |
| Eski resmin baskısı, ortalama | Sade'nin en çok %60'ı |
| Gerçek 2'ye uzaklık (yalnız 2,00) | ortalama en çok %1 fazla, sahne başına en çok %5 |
| Ayrıntı gücü | ortalama en az 0,985 katı, sahne başına en az 0,95 katı |
| Oynama ve tek/çift kare farkı | ortalama Sade'yi geçmez, sahne başına en çok %10 ya da 0,10 kod |
| Renk (L, a, b ortalaması) | sahne başına Sade'den 0,5'ten az sapma, Gerçek 2'ye en çok 0,3 uzaklaşma |
| Hareketsiz sahne | uzaklık ve tek/çift farkı en çok 0,05 kod fazla |

Bir sınır bile aşılırsa kural sınavdan kalmış sayılır ve öyle yazılır.
