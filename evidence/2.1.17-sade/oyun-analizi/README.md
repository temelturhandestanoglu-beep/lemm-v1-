# Sade (test) · İlk paketin üç oyundaki kayıtları

**22 Aralık 2026 · Radeon RX 9070 XT · 26.12.1 · 2560×1440 · paket [53c9bb8d](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/53c9bb8d5310e22d76755636c6bec05806841698), DLL [9c678db4](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/9c678db4777c26e8eb60d4e2f44c58c397f27d61)**

[Sade durumu](../README.md) · [Ölçüm tabloları](olcumler.json) · [2.1.16 oyun analizi](../../2.1.16/oyun-analizi/README.md) · [Oyun arşivi](../../README.md)

**Sade üç oyunda da çalıştı. NR veya XeFG hatası kaydedilmedi. Cronos’ta hızlı kamera dönüşünde kaskın arkasında iz görüldü.** Bu iz sonraki paketlerin konusu oldu. **[Bir sonraki akşam, 23 Aralık paketi](23-aralik.md):** görüntü beğenildi, eski oyunlarda FPS düştü. **[24 Aralık, V3](24-aralik.md):** FPS geri geldi.

Oturumlar kısa ve yöntemler arasında geçilerek oynandı. Aynı sahne aynı ayarla tekrarlanmadı. Aşağıdaki süreler FPS kazancı veya giriş gecikmesi göstermez.

## Oturumlar ve NR süresi

| Oyun | Kayıt aralığı | NR yolu ve ağ boyutu | XeFG | GPU örneği | Ortalama | Tepe |
|---|---|---|---|---:|---:|---:|
| Call of Duty 2 | 23:25:03–23:28:50 | DX9 köprüsü · 2560×1440 | 3× → 2× | 13.762 | 12,018 ms | 41,1 ms |
| Cronos The New Dawn | 23:29:32–23:33:40 | DX12 · yükseltme öncesi 1708×960 | 5× → 2× | 7.336 | 5,458 ms | 14,6 ms |
| Call of Duty World at War | 23:34:29–23:37:30 | DX9 köprüsü · 2560×1440 | 2× | 10.619 | 13,418 ms | 134,2 ms |

Ortalamalar Sade’nin yanında Ortak Hızlı, Gerçek 2, Gerçek 3 ve Ekstrapolasyon denemelerini, açılışı ve menüyü de içerir. Süre, NR yolunun D3D12 zaman damgasıdır. Kopyalar ve koruma dahildir. Model `CC_SILVER_AARDWOLD_OPTIMIZED`. Call of Duty 2 ilk 14 saniyede `CC_SMALL_FP8` ile çalıştı.

## Cronos · Sade ve Ekstrapolasyon

| Yöntem | Aralık | GPU örneği | NR ortalaması |
|---|---|---:|---:|
| Sade | 23:31:26–23:32:11 | 1.864 | 5,14 ms |
| Ekstrapolasyon | 23:32:11–23:32:56 | 1.948 | 4,65 ms |

Fark 0,49 ms. Sahne ve kamera hareketi aynı değildi. Ekstrapolasyon’un seçildiği an günlüğe yazılmıyor. Aralık, menünün açıldığı 23:32:07, sürenin aynı anda düşmesi ve oyuncunun ikinci videosuyla belirlendi.

Call of Duty 2’de yalnız Sade’nin açık olduğu yedi pencerenin ortalaması 11,71 ms, 7.064 örnek. World at War’da yöntemler günlükten güvenle ayrılamadı.

## Görülen iz

Cronos, 3,00 güç, XeFG 2×. Oyuncu iki video gönderdi, biri Sade, öbürü Ekstrapolasyon. Sade’de hızlı kamera dönüşünde kaskın bir kare önceki dış çizgisi karanlık duvarda kalıyor. Çizginin uzaklığı kamera hızıyla değişiyor, birikmiyor. Ekstrapolasyon videosunda görülmedi. Oyuncunun notu: “Bunun dışında görüntü çok güzel.” [Neden ve ilk düzeltme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/349ecb0d1fbe7b3a9d8ff602014df0fb05305dab/arastirma/claude-ogrenilmis-gecis/cizgi/SONUC.md) · [Sonraki sınavlar](../ARASTIRMA.md)

## Renk, oyunun kendi karesine göre

Günlük 30 saniyede bir oyunun karesini, ham NR’yi ve ekrana gideni ölçüyor. Değerler 0–255 parlaklık, nokta sayısına göre ağırlıklı. Koyu 32 ve altı, parlak 192 ve üstü.

| Oyun ve ayar | Kare | Koyu, oyun → NR → ekran | Orta | Parlak |
|---|---:|---:|---:|---:|
| World at War, güç 3,00, **Ton ve renk eşleme** %100 | 5 | 21,9 → 31,9 → 31,9 | 89,5 → 87,4 → 87,4 | 210,3 → 173,5 → 176,8 |
| Call of Duty 2, güç 2,00’dan başlayıp artırıldı, yalnız hale koruması açık | 7 | 17,1 → 17,6 → 17,6 | 65,3 → 59,9 → 59,9 | 220,7 → 173,0 → 173,0 |

World at War’da 3,00 güç koyu yerleri 10 basamak açıyor, parlak yerleri 37 basamak kısıyor. Ton ve renk eşleme en yüksekteyken bunun yalnız 0,1 ve 3,4 basamağını geri alıyor. World at War’da güç ilk üç karede günlükte yazılı, son ikisinde seçim kayıtlı değil. Call of Duty 2’de parlak bant yedi karede toplam 491 nokta, o sütun zayıf kanıt. Oyunlar ayrı sahnelerde ölçüldü, birbiriyle karşılaştırılamaz.

## Kare teslimi

XeFG’ye 50 ms’den uzun arayla gelen kareler:

| Oyun | Sayı | Not |
|---|---:|---|
| Call of Duty 2 | 12 | 11’i ilk bir dakikada. En uzunu 1,14 saniye |
| Cronos | 31 | 27’si 5× ile geçen ilk 30 saniyede. En uzunu 4,3 saniye |
| World at War | 9 | 8’i ilk bir dakikada. XeFG 23:36:35’te 22 saniye kapandı, NR sürdü. Nedeni günlükte yok |

İki DX9 oyununda geçersiz veya atılan aktarım yok.

Ham günlükler ve videolar eklenmedi. Kişisel dosya yolları ve oyun görüntüsü içeriyorlar.
