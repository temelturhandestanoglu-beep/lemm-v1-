# Sade (test) · 23 Aralık akşamı, üç oyun

**Radeon RX 9070 XT · 26.12.1 · 2560×1440 · paket ve DLL [ea986d71](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/ea986d71)**

[Sade durumu](../README.md) · [Bir önceki akşam, ilk paket](README.md) · [Oyun arşivi](../../README.md)

**Görüntü beğenildi, FPS eski oyunlarda belirgin düştü.** Depo sahibinin sözü: “görüntü harika ama fps düşüyor”. Üç oyunda da doğru paket ve Sade çalıştı. Çökme, NR veya XeFG hatası yok.

## Süre ve FPS

Aynı oyunlar, bir akşam arayla. Yalnız Sade’nin açık, menünün kapalı olduğu pencereler. Gerçek kare, XeFG öncesi. Sahneler aynı değil.

| Oyun, NR boyutu | İlk paket, 22 Aralık | ea986d71, 23 Aralık |
|---|---:|---:|
| World at War, 2560×1440 | 12,9 ms · 62 FPS | 16,0 ms · 51 FPS |
| Call of Duty 2, 2560×1440 | 11,8 ms · 69 FPS | 15,0 ms · 58 FPS |
| Cronos, 1708×960 | 5,1 ms · 42 FPS | 6,4 ms · 41 FPS |

Süre, NR yolunun ekran kartı zamanıdır. Ağın kendi süresi değişmedi (Cronos’ta 4,13 ms, iki akşam da). Duran görüntüde fark yok: Call of Duty 2’nin ana menüsünde 11,86 ms.

**Sebep:** Sade’nin, yeni açılan yerin arkasındaki oturmuş duvarı arayan bölümü. Hareket vektörü vermeyen oyunlarda hareket tahmin ediliyor. Tahmin biraz şaşınca ekranın çoğu yeni açılmış sayılıyor ve bu bölüm neredeyse her yerde çalışıyor. Benzetimde ekranın %62–92’si, hareket tam bilinince %21. [24 Aralık paketinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/b744cd7f) bu bölüm piksel başına değil, 16 × 16’lık blok başına bir kez çalışıyor. Oyunda henüz ölçülmedi.

## Oturumlar

| Oyun | Kayıt aralığı | Güç | XeFG | GPU örneği | Ortalama | Tepe |
|---|---|---|---|---:|---:|---:|
| World at War | 19:20:10–19:22:03 | 1,98 | 2× | 5.555 | 14,76 ms | 24,8 ms |
| Cronos The New Dawn | 19:22:58–19:54:01 | 3,00 ve 2,00 | 2×, sonda 4× ve 3× | 76.966 | 6,89 ms | 14,6 ms |
| Call of Duty 2 | 19:55:18–19:58:49 | 3,00 | 2× | 13.448 | 12,90 ms | 24,1 ms |

Ortalamalar açılışı ve menüleri de içerir. Cronos’ta 19:28–19:53 arasında süre hiç oynamıyor, oyun o sırada bekliyor olabilir. 50 ms’den uzun aralık: World at War 4, Cronos 15, Call of Duty 2 11. Hepsi açılış, bölüm yükleme veya menü anında.

Cronos’ta XeFG 2×’te gerçek kare 42,8, 3×’te 39–42.

## Ton ve renk eşleme, oyunda ilk ölçüm

`LemmySDR` ölçeri. Değerler 0–255 parlaklık, parlak bant 192 ve üstü. Her satır başka bir sahne.

| Oyun, ayar | Renk açısı sapması, NR → ekran | Parlak bant, oyun → NR → ekran |
|---|---:|---:|
| World at War, açık | 5,0 → 3,7 | 223 → 190 → 213 |
| World at War, açık | 8,4 → 4,5 | 201 → 161 → 192 |
| World at War, açık | 10,5 → 4,4 | 218 → 191 → 213 |
| World at War, kapalı | 10,3 → 10,3 | 221 → 168 → 168 |
| Call of Duty 2, açık | 8,2 → 4,0 | 231 → 173 → 208 |
| Call of Duty 2, kapalı | 6,2 → 6,2 | 228 → 212 → 212 |

Açıkken NR’nin parlak yerlerden aldığının %61–82’si geri geliyor, renk sapması çoğunlukla yarıya iniyor. Eski yöntem 22 Aralık’ta %9’unu getiriyordu. Süreye görünür bir yükü yok: World at War’da açık 15,7 ve 16,3 ms, kapalı 16,1 ms. Oyuncu World at War’da açık, Call of Duty 2’de kapalı bıraktı.

## Cronos videoları

İki video, 2,00 ve 3,00. Karşıtlığı artırılınca ilk paketin videosunda duvarda görünen eski kask kenarı bu ikisinde yok. Koyu benek veya yeşilimsi leke de görülmedi. Yer bir önceki akşamkinden farklı, saniyede 7–10 kareye bakıldı.

## Denenmeyenler

Ekstrapolasyon ve Ortak Hızlı ile aynı sahnede karşılaştırma, **Kenar hareketini onar (test)**, Cronos’ta dünkü duvar.

Ham günlükler ve videolar eklenmedi. Kişisel dosya yolları ve oyun görüntüsü içeriyorlar.
