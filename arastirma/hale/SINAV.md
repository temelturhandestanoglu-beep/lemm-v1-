# Sade'nin beyaz sınır çizgisi: sınır yazımı

24 Aralık 2026. Yeni sahneler ağdan geçmeden önce yazıldı. Bir kez puanlanır, tutmayan sınır "geçti" yazılmaz.

Depo sahibinin üç kıstası (14:27): görüntü bozulmayacak, başka bozulma olmayacak, FPS düşmeyecek.

**Sınanan:** `GoruntuKoruma.h` içindeki `EdgeLine`, ürünün kendi HLSL metni. **Yeni sahneler:** çizilmiş figürlü dört sahne × 6 kare (`yeni_veri.py`), sekiz gerçek oyun ve örnek resmi × 5 kare (`yeni_gercek.py`). Hiçbiri ayarda kullanılmadı. Mochi'nin gerçek büyük ağı, Sade V3, 2,00 ve 3,00.

| | Ölçü | Sınır |
|---|---|---|
| 1 | Beyaz çizgi (çizilmiş sahneler): sınırda iki yandan da 6 basamaktan çok parlak pikselin payı | en çok filtresizin 1/5'i ya da %0,1 |
| 2 | Aynı fazlalığın %99'u | en çok 3 basamak |
| 3 | Gerçek resimlerde 2 basamaktan çok değişen piksel | her resimde en çok %1 |
| 4 | Kalan ince ayrıntı ve NR etkisi | her sahnede en az 0,98 ve 0,99 |
| 5 | Yeni koyu çizgi ya da nokta: 5×5 çevresinin filtresiz en koyusundan 3 basamak daha koyu piksel | 0 |
| 6 | Sınırda kareden kareye oynama | en çok 1,03 × filtresiz |
| 7 | En çok değişen yerlere gözle bakış | yeni kusur yok |
| 8 | Seçenek kapalıyken ve öbür yöntemlerde | eski görüntü, bit bit (GitHub'da, WARP) |
| 9 | Piksel başına ek okuma | bugünkü filtreninkinden çok değil (eski oyun yolu) |

Yazılımsal ölçümdür; oyun ve RX 9070 XT değildir.
