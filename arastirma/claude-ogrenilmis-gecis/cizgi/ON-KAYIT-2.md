# Ön kayıt 2: aynı çizgi, düzeltilmiş kural (23 Aralık 2026, 01:15)

Sonuçlar görülmeden yazıldı. İlk kural (`ON-KAYIT.md`) sınavdan kaldı: çizgi silindi, ama düzgün harekette ve 3,00'te titreme arttı. Kural bundan sonra değişmez.

**Kural:** `kural2.patch` (taban `543836c3`), `il.comp` SHA-256 `43adf4f4ff94183ce0fa68d388c25e9f3ae8fca0b1965b6ff0b82bd57c57c8dd`.

1. Bu geçişin iki kare önceki kendi cevabı, aynı yolla taşınınca yeni cevabına uyuyorsa görüntü iki karedir doğru izlenmiştir. Orada öteki geçişin verisi olduğu gibi kullanılır.
2. 2,00 üstündeki ek gücün yarısı, önceki karenin güvenine bağlıdır. Güven çevrenin ortalaması olarak girer, kenar çizmez.

**Ayarlandığı sahneler:** ilk sınavın 10 sahnesi, kask ve ani ışık sahneleri.

**Sınav:** `sinav2_veri.py`, 10 yeni sahne × 10 kare. Kaynak resimlerin ve hareketlerin hiçbiri bu kuralın ayarında kullanılmadı. Mochi'nin gerçek büyük ağı, 640×384, yazılımsal Vulkan. Oyun ve RX 9070 XT değil. Karşılaştırma: ilk paketteki Sade (`53c9bb8d`). Referans: Gerçek 2.

| Ölçü | Geçme sınırı (2,00 ve 3,00) |
|---|---|
| Eski kenar çizgisi, Gerçek 2'nin kendi değerini aşan kısım | ortalama en çok 0,03 kod ve Sade'ninkinin en çok %20'si; sahne başına en çok 0,10 kod |
| Eski resmin baskısı, Gerçek 2'yi aşan kısım | ortalama en çok 0,02 kod |
| Gerçek 2'ye uzaklık (yalnız 2,00) | ortalama en çok %1 fazla, sahne başına en çok %5 |
| Ayrıntı gücü | ortalama en az 0,985 katı, sahne başına en az 0,95 katı |
| Oynama ve tek/çift kare farkı | ortalama Sade'yi geçmez; sahne başına hem %10 hem 0,10 kod aşılırsa kalır |
| Renk (L, a, b ortalaması) | sahne başına Sade'den 0,5'ten az sapma, 2,00'de Gerçek 2'ye en çok 0,3 uzaklaşma |

Çizginin sınırı bu kez Gerçek 2'ye göre. İlk sınavda Gerçek 2'nin kendisi 0,096 kod gösterdi, bu yüzden Sade'nin yarısı sınırı 3,00'te hiçbir kuralla geçilemezdi. Çizgi farkı, iki değerin kareleri farkının kökü değil, düz farkıdır.

Bir sınır bile aşılırsa kural sınavdan kalmış sayılır ve öyle yazılır.
