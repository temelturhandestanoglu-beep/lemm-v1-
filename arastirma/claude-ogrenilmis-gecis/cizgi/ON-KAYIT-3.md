# Ön kayıt 3: Sade'nin son kuralı (23 Aralık 2026, 02:20)

Sonuçlar görülmeden yazıldı. Kayıtlar bellek sınırı yüzünden bu yazıdan önce başladı; hiçbir çıktı karesi açılmadı ve puanlanmadı. Yalnız girdi resimlerine, sahneler bozuk mu diye bakıldı. Kural bundan sonra değişmez.

**Kural:** `kural3.patch` (taban `14097c0b`), `il.comp` SHA-256 `a2b2c3d2f70744638e7bf13836619a6e87a11d32c37fe596d99c9bef134a947a`. İkinci sınavdaki kurala göre üç fark var:

1. Yeni açılan yerin tonu, piramit dolgusundan değil, 18 ve 30 piksel ötedeki aynı renkli ve güvenilen duvardan geliyor. Ani ışıktan sonra kapalı.
2. 2,00 üstündeki ek güç, çevrenin ortalama güvenine tam bağlı (eskiden yarısı bağlıydı).
3. Doğru izlenen piksel hemen bitiyor. Piksel başına görüntü okuması 49 yerine 14. Sonuç bayt bayt aynı.

**Ayarlandığı sahneler:** ilk iki sınavın sahneleri, kask, ani ışık, üç geniş şerit sahnesi (`genis_veri.py`).

**Sınav:** `sinav3_veri.py` (SHA-256 `1b395eb0a530a274d744758a5c24549566fe72e6298e176c8b0e27d2fa2896de`), 10 yeni sahne × 10 kare: `kask-karsi` ve `acik-duvar` (düz duvar), `kosan`, `sokak-silah`, `kapak`, `kalabalik`, `cit-donus`, `tavan`, `simsek`, `dur-kalk`. Hareketler ve kesitler ayarda kullanılmadı; kaynak resimlerin çoğu önceki sınavlarda da geçti, çizilmiş sokak yeni. Mochi'nin gerçek büyük ağı, 640×384, yazılımsal Vulkan. Oyun ve RX 9070 XT değil.

**Tek puanlama:** `sinav3_olc.py`. Karşılaştırma ilk paketteki Sade (`53c9bb8d`), referans Gerçek 2 (2,00).

| Ölçü | Geçme sınırı (2,00 ve 3,00) |
|---|---|
| Eski kenar çizgisi (`hat.py`) | ortalama en çok Gerçek 2'ninki; iki düz duvarın her birinde en çok 1,0 kod ya da Gerçek 2'ninki |
| Eski resmin baskısı | ortalama ilk Sade'yi geçmez |
| Gerçek 2'ye uzaklık (yalnız 2,00) | ortalama en çok %1 fazla |
| Ayrıntı gücü | ortalama en az 0,985 katı, sahne başına en az 0,95 katı |
| Oynama ve tek/çift kare farkı | ortalama ilk Sade'yi geçmez; sahne başına hem %10 hem 0,10 kod aşılırsa kalır |
| Renk (L, a, b ortalaması) | sahne başına ilk Sade'den 0,5'ten az sapma |

Çizgi ölçüsü bu kez `hat.py`. Eski `cizgi` ölçüsü duvar dokusunu ve ağın çizdiği gölgeyi de sayıyor (`SONUC-2.md`). O da bilgi olarak yazılacak.

3,00 için Gerçek 2'nin 3,00 karşılığı yok; çizgide yine 2,00'lik Gerçek 2 sınırı kullanılıyor. Bu daha sıkı bir sınır.

Bir sınır bile aşılırsa kural sınavdan kalmış sayılır ve öyle yazılır.
