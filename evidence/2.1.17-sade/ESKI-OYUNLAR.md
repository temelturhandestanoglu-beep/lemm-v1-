# Eski oyunlarda XeFG · Silah, nişangâh ve altyazı çevresindeki iz

22–23 Aralık 2026 · [Güncel test paketi](README.md) · [Ham rapor ve bütün tablolar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/7eadf98427a4775d7ef91c50da8215de9798b8f5/arastirma/akis/SABIT-MASKE-217.md) · [ChatGPT’nin hazırlık çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/6b708be733795008c0091eed0dce1b190faaaf68/arastirma/akis/XEMFG-217.md)

> Çizilmiş sahneler, 2560 × 1440, D3D12 yazılımsal aygıt ve XeFG’nin kendi kareleri. Oyun ve RX 9070 XT değil. Ekran kartı süresi ölçülmedi.

Hareket vektörü vermeyen oyunlarda XeFG’ye giden hareket görüntüden tahmin ediliyor. Ekranda sabit duran silahın, nişangâhın ve altyazının **çevresindeki zemin** yanlış hareket alıyor ve bulanıyor.

## Sonuç

- **İz iki hareket motorunda da var.** Nişangâhta ortalama vektör hatası FidelityFX’te 10,2 piksel, F5’te 2,3 piksel.
- **StayMask alınmadı.** Duran nesnenin vektörünü düzeltiyor, XeFG’nin ara karelerini değiştirmiyor.
- **Kenar onarımı alındı.** Zeminin yanlış vektörünü önceki kareyle karşılaştırıp düzeltiyor. Yalnız XeFG’ye giden kopyaya yazıyor, NR’nin okuduğu hareket bayt bayt aynı.

Çevredeki 24 piksellik alanda ortalama hata, 0–255:

| | FidelityFX, onarımsız → onarımlı | F5, onarımsız → onarımlı | Kusursuz hareketle |
|---|---:|---:|---:|
| Silah | 2,372 → **1,190** | 2,526 → **1,199** | 0,986 |
| Altyazı | 3,005 → **1,157** | 2,241 → **1,157** | 1,021 |
| Nişangâh | 1,217 → **0,894** | 1,559 → **1,014** | 0,876 |

Yedi sahne ve iki motorun hiçbirinde resmin tamamı kötüleşmedi. İlk onarım namlu parlamasında kareleri bozuyordu, ikinci sürümde düzeldi.

## Kullanım

**Insert → NR → Hareket motoru → Kenar hareketini onar (test)**. Kapalı gelir. Ayar dosyasında `[DlssNr] LegacyFlowRepair`. Yalnız [test paketinde](README.md) bulunur.

## Alınmayanlar

| Deneme | Neden |
|---|---|
| StayMask (MFG Unlocker, MIT) | Beş sahne ve iki motorda resim farkı en çok 0,002 |
| Duran yazıyı XeFG’ye ayrı katman vermek | Kusursuz katmanla bile nişangâhın üstündeki hata 4,17 → 4,06 |
| Yarım piksellik ek arama | Yeni açılan zeminde yanlış eşleşme buluyor |
| Aramayı iki kez yapmak | Kazanç yok |

Kod `OptiScaler/dlssnr/amd/GuideRepair.h`, testi `tests/motion/repair217.py`, ikisi de [test kaydında](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/ea48b704de73912175f1dfc24855f71175c049ae).
