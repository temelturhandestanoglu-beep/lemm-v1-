# Açılış sınavı neden iki kez süreye yetişmedi

25 Aralık 2026. Paketin koşusunda (`51727847287`, `2ea14203`) `acilis (katman)` işi dört kez koştu:

| Deneme | Eski oyun açılışı, dx11 / leave11 | Sonuç |
|---|---:|---|
| 1 | 120 s'de kesildi / 120 s'de kesildi | kaldı |
| 2 | 84,2 / 71,3 s | geçti |
| 3 | 120 s'de kesildi / 112,8 s | kaldı |
| 4 | 78,2 / 72,5 s | geçti |

Sınav, eski oyun ayarıyla 120 kareyi yazılımsal aygıtta (WARP, hata ayıklama katmanı) çizdirir ve bir açılışa 120 saniye verir. Soru: paket mi yavaşladı, makine mi yavaş?

**Ölçü** (`.github/workflows/acilis-kars.yml`, koşu `51740140877`): yayımlanan 2.1.18 ile bu paket aynı makinede dönüşümlü, süre sınırı ölçüm için 600 saniye. Saniye, dx11 / leave11:

| Makine | 2.1.18 | 2.1.19 |
|---|---|---|
| AMD EPYC 9V45 | 53,1 53,2 54,3 / 46,0 46,6 48,6 | 52,3 51,4 55,5 / 46,5 46,4 50,5 |
| Intel Xeon 8573C (1) | 115,5 111,5 113,6 / 102,9 100,4 101,0 | 111,2 116,5 113,6 / 99,3 101,7 103,0 |
| Intel Xeon 8573C (2) | 113,5 109,0 108,7 / 100,9 95,5 97,5 | 109,5 106,0 107,2 / 95,9 94,4 96,3 |

- İki paket her makinede aynı sürede açılıyor (ortalama fark en çok %3, yönü makineden makineye değişiyor). 2.1.19 yavaşlatmadı.
- Intel makinede yayımlanan 2.1.18 de 109-116 saniye sürüyor, yani 120 saniyenin hemen altında. Makine biraz yavaşlayınca sınav kesiliyor. 36 açılışın hepsi süre verilince 0 koduyla bitti; takılma yok.

Sınavın süresi değiştirilmedi. Kalıcı çözüm süreyi makinenin hızına bağlamak olur (düz açılışın süresinin katı gibi).
