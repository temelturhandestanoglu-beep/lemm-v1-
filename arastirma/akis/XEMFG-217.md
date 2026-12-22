# 2.1.17 + Ekstrapolasyon · eski oyunlarda XeFG için başlangıç ölçümü

Ürün değişmeden önce 470134b9'daki [geçiş sayımlarını](gecisler-213.csv) yeniden topla.

```
python tests/legacy_trails217.py
```

Dört ortak sahne × dört geçiş, XeFG 2×, Windows WARP. [Ölçüt ve kalibrasyon](SONUCLAR-213.md). Sayılar dünya yüzeylerinde yanlış yüzeyin rengini taşıyan piksel örnekleri. Bu deney 2.1.3'te kaydedildi. Bu dalda yeni oyun görüntüsü alınmadı.

| Motor | 1440p | 4K | Hızlı + ters dönüş payı |
|---|---:|---:|---:|
| F5 | 172.107 | 562.795 | %99,40 / %96,22 |
| FidelityFX | 430.860 | 2.116.239 | %98,94 / %98,75 |
| FFX64 (yalnız kalibrasyon kontrolü) | 105.082 | 359.532 | %95,71 / %97,71 |

İz iki motorda da var. WARP'ta (3, 2) kayma kalibrasyonunu özgün FidelityFX geçemedi, FFX64 geçti. Bu sayılarla RX 9070 XT'de bir motor seçilemez. Köprüde motor ayarı 0 (varsayılan) FidelityFX, 1 F5. F5 başarısız olursa FidelityFX'e düşebilir. Belirli bir oyun kaydının hangi motora ait olduğu etkin motor ve aynı sahnedeki karşılaştırma olmadan belirlenemez.

Sabit opak HUD deneyinde aynı geçişlerde dünya iz sayısı değişmedi. Bu çalışmanın hedefi ekranda sabit silah, nişangâh ve yazıya taşınan hatalı harekettir. Genel dönüş izlerinin azalacağı varsayılmıyor.
