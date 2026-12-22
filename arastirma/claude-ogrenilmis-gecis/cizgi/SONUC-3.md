# Sonuç 3: 2,00 bütün sınırları geçti, 3,00 iki çizgi sınırında kaldı (23 Aralık 2026, 02:36)

Yazılımsal ölçüm: Mochi'nin gerçek büyük ağı, 640×384, yazılımsal Vulkan, görülmemiş 10 sahne, tek puanlama. Oyun ve RX 9070 XT değil. Tam çıktı `sinav3-sonuc.txt`, sınırlar `ON-KAYIT-3.md`.

| Ortalama | Ortak Hızlı | İlk Sade | Son Sade | Gerçek 2 |
|---|---|---|---|---|
| Eski kenar çizgisi, 2,00 | 3,925 | 3,251 | **2,656** | 2,836 |
| Eski kenar çizgisi, 3,00 | 4,395 | 3,728 | **3,075** | (2,836) |
| Düz duvar `kask-karsi`, 2,00 / 3,00 | 1,05 / 1,28 | 1,06 / 1,29 | **0,44 / 0,56** | 0,53 |
| Düz duvar `acik-duvar`, 2,00 / 3,00 | 1,31 / 1,76 | 1,30 / 1,88 | **0,85 / 1,06** | 0,89 |
| Oynama, 2,00 / 3,00 | 1,202 / 1,302 | 0,881 / 0,958 | 0,865 / 0,923 | – |
| Tek/çift kare farkı, 2,00 / 3,00 | 0,773 / 0,816 | 0,416 / 0,444 | 0,405 / 0,433 | – |
| Gerçek 2'ye uzaklık, 2,00 | 3,208 | 2,746 | 2,719 | 0 |
| Ayrıntı gücü, 2,00 / 3,00 | 0,996 / 1,006 | 0,992 / 1,002 | 0,991 / 1,004 | 1 |

**2,00:** 12 sınırın 12'si geçti. Çizgi, Gerçek 2'nin altında.

**3,00:** 11 sınırdan 9'u geçti. Kaldıkları: çizgi ortalaması 3,075 (sınır 2,836) ve `acik-duvar` 1,06 (sınır 1,0). Sınır 2,00'lik Gerçek 2'den alınmıştı, çünkü Gerçek 2'nin 3,00 karşılığı yok. Etki 3,00'te her yerde büyüyor, duvarın kendi dokusu da. Bu bir açıklama, geçti saymak için gerekçe değil.

Bir önceki kurala göre çizgi aynı (2,638 / 3,025), 2,00'de yumuşak leke %5,5 az (3,227 → 3,049), titreme biraz az, iyi izlenen pikselde okuma 49'dan 14'e indi.

## Pakete giren

Son kural (`il.comp` `ON-KAYIT-3.md`'deki SHA-256). 3,00'te kalan iki sınır yüzünden Sade hâlâ **test** adıyla duruyor.
