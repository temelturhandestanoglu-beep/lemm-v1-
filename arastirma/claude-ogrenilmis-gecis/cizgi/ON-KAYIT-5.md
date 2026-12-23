# Ön kayıt 5: derinlik vermeyen eski oyunlarda Sade 3,00 (23 Aralık 2026, 05:55)

Sonuçlar görülmeden yazıldı. Ağ kayıtları sürüyor; hiçbir çıktı karesi açılmadı ve puanlanmadı. Yalnız girdi resimlerine, sahneler bozuk mu diye bakıldı.

**Neden:** World at War ve Call of Duty 2 gibi oyunlarda derinlik yok. Dördüncü sınavın kuralı yeni açılan yeri derinlikten okuyordu. Derinlik kapatılınca aynı sahnelerde kenar izi 1,860'tan 1,959'a, açık duvar 0,890'dan 1,054'e, düz duvarda kask arkası ton 1,198'den 1,790'a çıkıyordu.

**Ne değişti:** derinlik yoksa, eski karenin izlenemediği ya da zemin kayarken yerinde duran yer yeni açılmış sayılıyor. Ani ışıkta kapalı. Derinlik varken çıktı bayt bayt aynı.

**Kural:** `kural5.patch` (taban `8044a9ec`, paketteki kural), `il.comp` SHA-256 `f3e83268e6b1d234f86ea5ced27213da0dc561931909af3398def7226c14e526`, derlenmiş `renodx_il_sade.spv` `55e9718038620dd461181b67dc540e67bf8752eeee2c9e09e30afeb85e04d355`.

**Ayarlandığı sahneler:** dördüncü sınavın 10 sahnesi, derinliksiz (kenar izi 1,860, açık duvar 0,894, kask arkası ton 1,197).

**Sınav:** `sinav5_veri.py` (SHA-256 `daaf75d459be9ae2c60704b2dcf3370f09852a1b6bb1f22a7a2fadbcf0184c36`), 10 yeni sahne × 10 kare: `kask-siva`, `kask-panel`, `duvar-iki`, `silah-dar`, `kosu-karanlik`, `direk`, `egilme`, `arac`, `namlu`, `gece-yuruyus`. Mochi'nin gerçek büyük ağı, 640×384, yazılımsal Vulkan. Oyun ve RX 9070 XT değil.

**Tek puanlama:** `skor.py h s0d,p20d,p22d,p22` + `sinav4_olc.py h p22d s0d`. Karşılaştırma ilk paketteki Sade, o da derinliksiz. Sınırlar dördüncü sınavınkilerle aynı:

- 3,00 ortalama kenar izi ≤ Gerçek 2 (2,00); düz duvar (`duvar-iki`) ≤ 1,000; `kask-siva` ve `kask-panel` ton farkı ≤ ilk Sade.
- 3,00'ün etkisi ≥ ilk Sade; ayrıntı, oynama, renk, kontrast ve eski resmin baskısı `ON-KAYIT-4.md`'deki gibi.
- Ek: 3,00 kenar izi, paketteki kuralın derinliksiz halini (`p20d`) geçmez.

Aynı sahneler derinlikle de puanlanır (`p22`); bu, dördüncü sınavın kuralı için ikinci bir görülmemiş küme olur. Bilgi olarak yazılır.

Bir sınır bile aşılırsa öyle yazılır.
