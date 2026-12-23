# Sonuç 8: ani ışıkta yeşilimsi lekeler (23 Aralık 2026, 19:58)

Ön kayıt: `ON-KAYIT-8.md`. Kural: `kural8.patch`, `ea986d71` üzerine. Bir kez puanlandı; ham çıktı `sinav8-cronos.txt`, `sinav8-eski-oyun.txt`.

Yazılımsal ölçüm: Mochi'nin büyük ağı, 640×384, 15 görülmemiş sahne. **Oyun ve RX 9070 XT değil.**

## Sonuç: 56 sınırın 32'si geçti, düzeltme pakete alınmadı

| 2,00, ortalama | Cronos yolu, 8 ışıklı sahne: şimdiki → yeni (Ekstrapolasyon) | Eski oyun yolu, 4 ışıklı sahne |
|---|---|---|
| Duvar lekesi | 1,41 → 1,14 (0,87) | 3,11 → 2,23 (1,89) |
| Siluet lekesi | 1,51 → 1,01 (0,76) | 3,70 → 2,23 (2,13) |
| Siluet lekesi, en kötü kare | 3,09 → 1,72 (1,29) | 8,15 → 3,53 (4,01) |
| Yeşil fazlalığı, en kötü kare | 3,56 → 2,80 (2,03) | 2,41 → 1,71 (0,96) |
| Renk lekesi | 0,81 → 0,69 (0,66) | 0,81 → 0,71 (0,64) |
| Gövde | 2,62 → 2,37 (2,10) | 2,91 → 3,22 (3,18) |
| Titreme | 1,86 → 1,58 (1,09) | 2,72 → 2,05 (1,65) |

**Geçenler:**
- Işığı sabit üç sahnede (duz, doku; eski oyunda duz) ağın girdisi de ekran da bugünkü paketle bit bit aynı.
- İlk ışık değişiminden önceki bütün kareler bit bit aynı.
- Duvar ve siluet lekesinin ortalaması, titreme, ince ayrıntı: iki kümede, iki güçte.
- Önceki sınavların 50 sahnesinin 44'ünde kural tek piksele dokunmuyor. Dokunduğu beş sahne ışıklı (titrek-isik, simsek, patlama, namlu, cakma); altıncısı kamyon, iki karede pikselin %1,1 ve %1,0'ı (`sinav8-harita50.txt`).
- Gözle: şimdiki pakette görülen dikdörtgen bloklar ve haleler (cakim, siren, kapi, lamba, eski oyunda cakim) yeni kuralda yok.

**Kalanlar** (sahne: şimdiki → yeni):
- 3a, 7a: yeşil fazlalığı ve renk lekesi ortalaması yeterince azalmadı (sınır 0,6 ve 0,8; bulunan 0,71–0,79 ve 0,82–0,98).
- `i-patlama`: duvar 2,32 → 2,81, siluet en kötü kare 1,84 → 2,18, siluette yeşil 9,65 → 11,26. Patlama karesinde fark yok (4,44 → 4,40), sönerken var (3,27 → 4,51; 2,15 → 3,32).
- `i-orman`: yeşil 4,92 → 6,14. Çift karelerde (birinci geçişin sırası) yeşil fazla, tek karelerde az.
- `i-ates`: renk, en kötü kare 2,45 → 2,90; 3,00'te gövde en kötü kare 3,92 → 4,74. `i-spot`: renk, en kötü kare 0,42 → 0,55.
- `o-lamba`: gövde 1,66 → 2,45; 3,00'te duvar en kötü kare 1,57 → 1,91 ve renk. `o-kosu`, 3,00: renk 0,35 → 0,48, siluette yeşil 1,07 → 1,42 (Ekstrapolasyon 0,74 ve 1,16).
- Gözle, 3,00: namlu parlamasının kenarında tek karelik ince açık yay, 1 kodun altında.

## Neden
1. **Yaprak ışık sanılıyor.** `i-orman`da her karede yerlerin %61–65'i kullanılamaz, çünkü yapraklar izlenemiyor. Kural bunu ani ışıktan ayırmıyor.
2. **İkinci pay yanlış kestiriliyor (ölçülecek).** Oran, değişimin büyüklüğüne bağlanmıştı. Aynı büyüklükte bir değişimde Cronos yolunun parlamasında ikinci pay birincinin 0,74'ü, eski oyun yolundakinde 0,30'u. Ağın cevabı büyük ölçüde geçmişe çekilmedir; ikinci payın, birincinin geçmişe ne kadar çektiğine bağlı olması beklenir. Yanlış pay ağın geçmişine girdiği için sonraki karelerde sürer.

Bu sahneler artık ayar sahnesidir. Düzeltilen kural yeni, görülmemiş sahnelerle dokuzuncu sınava girer.
