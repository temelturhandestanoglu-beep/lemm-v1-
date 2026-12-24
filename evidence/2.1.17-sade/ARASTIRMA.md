# Sade · Sınavlar ve elenen yöntemler

22–23 Aralık 2026 · [Güncel durum](README.md) · [Ham kayıtlar, Claude](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/349ecb0d1fbe7b3a9d8ff602014df0fb05305dab/arastirma/claude-ogrenilmis-gecis) · [Ham kayıtlar, ChatGPT](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/49b0a007b64ca12822bfe3ea8df495c885d352de/arastirma/ikinci-gecis-ogrenci)

Soru şuydu: kare başına bir ağ çağrısıyla Gerçek 2 Geçiş’e yakın, Ortak Hızlı ve Ekstrapolasyon’dan daha az iz bırakan bir görüntü üretilebilir mi? Bütün ölçümler yazılımsal Vulkan’da, Mochizuki’nin gerçek ağıyla yapıldı. Oyun ve RX 9070 XT ölçümü yok. Her kural sınavdan önce yazılıp gönderildi.

## Sınavlar

| Sınav | Soru | Sonuç | Kayıt |
|---|---|---|---|
| Seçim, 11 sahne | Hangi hızlı yöntem Gerçek 2’ye en yakın? | Sade 2,08 kod, Ortak Hızlı 2,57, Ekstrapolasyon 3,76. En az iz Ekstrapolasyon’da | [Rapor](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/349ecb0d1fbe7b3a9d8ff602014df0fb05305dab/arastirma/claude-ogrenilmis-gecis/README.md) |
| Ani ışık | Namlu parlamasından sonraki kare lekeler | Düzeltildi | [Rapor](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/349ecb0d1fbe7b3a9d8ff602014df0fb05305dab/arastirma/claude-ogrenilmis-gecis/sade-test/ANI-ISIK.md) |
| 1 | Kaskın eski sınırı neden duvarda kalıyor? | Neden bulundu. Bazı sınırlarda kaldı | [Sonuç](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/349ecb0d1fbe7b3a9d8ff602014df0fb05305dab/arastirma/claude-ogrenilmis-gecis/cizgi/SONUC.md) |
| 2 | Yumuşak lekeler | İz azaldı, çizgi sınırında kaldı | [Sonuç](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/349ecb0d1fbe7b3a9d8ff602014df0fb05305dab/arastirma/claude-ogrenilmis-gecis/cizgi/SONUC-2.md) |
| 3 | 2,00 ve 3,00 birlikte | 2,00 geçti. 3,00 iki sınırda kaldı | [Sonuç](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/349ecb0d1fbe7b3a9d8ff602014df0fb05305dab/arastirma/claude-ogrenilmis-gecis/cizgi/SONUC-3.md) |
| 4 | 3,00 için üç zorunlu ölçü | 2,00 geçti. 3,00’te üç sınır aşıldı: ortalama iz %3, tuğla duvarda ton, bir sahnede kontrast kıl payı | [Sonuç](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/349ecb0d1fbe7b3a9d8ff602014df0fb05305dab/arastirma/claude-ogrenilmis-gecis/cizgi/SONUC-4.md) |
| 5 | Derinlik vermeyen eski oyunlar | 25 sınırın 24’ü geçti. Düz duvar 1,125, sınır 1,000 | [Sonuç](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/349ecb0d1fbe7b3a9d8ff602014df0fb05305dab/arastirma/claude-ogrenilmis-gecis/cizgi/SONUC-5.md) |
| 6 | Eski sınırların yankısı ve tarak çizgileri | 35 sınırın 34’ü geçti. **Güncel pakette bu kural var** | [Sonuç](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/349ecb0d1fbe7b3a9d8ff602014df0fb05305dab/arastirma/claude-ogrenilmis-gecis/cizgi/SONUC-6.md) |

**24 Aralık:** beyaz çizgi koruması ayrı bir sınavdan geçti: [sınırlar, ilk kuralın hatası, sonuç](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/arastirma/claude-ogrenilmis-gecis/arastirma/hale/SINAV.md). Paketin tamamı için [genel sınav ve sonucu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/arastirma/claude-ogrenilmis-gecis/arastirma/genel/GENEL-SONUC.md).

## Elenen yöntemler

Yeniden denemeden önce buraya bakın. Hiçbiri ürüne girmedi.

| Yöntem | Neden elendi | Kayıt |
|---|---|---|
| Tek çağrıyla ikinci geçişi tahmin eden küçük modeller: tek katsayı, 57 ve 307 parametre (ChatGPT) | Ortak sınavda Gerçek 2’ye uzaklık 3,10–3,38 kod. Ekstrapolasyon 3,18, Sade 1,69 | [Büyük ağ](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/49b0a007b64ca12822bfe3ea8df495c885d352de/arastirma/ikinci-gecis-ogrenci/large/README.md) · [Ortak sınav](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/349ecb0d1fbe7b3a9d8ff602014df0fb05305dab/arastirma/claude-ogrenilmis-gecis/README.md) |
| Dönüşümlü A/B tahmincisi, 486 parametre (ChatGPT) | Birinci geçiş ölçülünce hata %28 düştü, ikinci ölçülünce yaklaşık %80 arttı | [Rapor](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/49b0a007b64ca12822bfe3ea8df495c885d352de/arastirma/ikinci-gecis-ogrenci/alternating/README.md) |
| Sade ekran rengi (ChatGPT) | Sekiz koşulun beşini geçemedi. Hızlı ışıkta renk bozuldu, titreme yaklaşık %11 arttı | [Rapor](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/49b0a007b64ca12822bfe3ea8df495c885d352de/arastirma/ikinci-gecis-ogrenci/alternating/RENK.md) |
| Komşu ve Komşu 2 (ChatGPT) | İlki Ekstrapolasyon’u geçemedi. İkincisinde ters renk hatası 2,21 puan arttı, sınır 1. Claude’un sahnelerinde Sade’den ayrılmadı | [Rapor](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/49b0a007b64ca12822bfe3ea8df495c885d352de/arastirma/ikinci-gecis-ogrenci/isik-ayrimi/v2/README.md) · [İkinci sınav](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/349ecb0d1fbe7b3a9d8ff602014df0fb05305dab/arastirma/claude-ogrenilmis-gecis/komsu2/SONUC.md) |
| Koyu yüzeydeki açık şerit için iki düzeltme (Claude, 24 Aralık) | İlki şeridi azaltmadı (6,43 → 6,67). İkincisi o sahneyi düzeltip başkasını bozdu (3,36 → 3,79 ve 4,12 → 4,63) | [Rapor](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/arastirma/claude-ogrenilmis-gecis/arastirma/genel/GENEL-SONUC.md) |
| Yeni yüzey modu F, G, H (Claude) | Seçim sahnelerinde iz alanı %66–76 azaldı, sınavda %6 arttı | [Rapor](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/349ecb0d1fbe7b3a9d8ff602014df0fb05305dab/arastirma/claude-ogrenilmis-gecis/README.md) |
| Öğrenen birleştirici, 65 bin parametre (Claude) | Sınavda Sade’yi geçemedi, 43,28 ve 43,35 dB | Aynı rapor |
| Sade 2 ve temiz geçmiş (Claude) | Sade 2: seçimde iz alanı %9,7 → %8,7, yeni sahnelerde %27,0 → %27,8. Temiz geçmiş: %31 → %35, sınava girmedi | [Kural](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/349ecb0d1fbe7b3a9d8ff602014df0fb05305dab/arastirma/claude-ogrenilmis-gecis/sade2/KURAL.md) |
| Bölgesel birleştirme (Claude) | Seçimde 17,0 → 11,8 puan, yeni sahnelerde 20,2 → 20,8 | [Kural](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/349ecb0d1fbe7b3a9d8ff602014df0fb05305dab/arastirma/claude-ogrenilmis-gecis/bolgesel/KURAL.md) |
| Son kuralın yedi ara sürümü (Claude) | Yeni çizgi, bozulan ton veya titreme | [Sonuç 6, “Denenip bırakılanlar”](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/349ecb0d1fbe7b3a9d8ff602014df0fb05305dab/arastirma/claude-ogrenilmis-gecis/cizgi/SONUC-6.md) |

## Öğrenilenler

- Seçim sahnelerindeki kazanç görülmemiş sahnelerde küçülüyor. Kural sınavdan önce sabitlenmeli.
- İz ölçüsü yalnız son karenin sınırına değil, iki ve üç kare öncekine de bakmalı. İlk ölçü bu yüzden bir kusuru kaçırdı.
- “Gerçek 2’ye uzaklık” ton ölçüsü, Gerçek 2’nin kendi gölgesini doğru sayıyor. Şeridin çevresinden farkı da ölçülmeli.
- Seyrek örnekleme kendi çizgisini üretebiliyor.
- Yeni kural ani ışık, parmaklık, yürüyen nesne, düşen levha ve derinliksiz oyunla da denenmeli.
