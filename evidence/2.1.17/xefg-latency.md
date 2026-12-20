# XeFG ve gecikme bildirimleri

20 Aralık 2026 · Başlangıç noktası [eb486681](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/eb486681e0807d8452eab980671a9a654344601c)

## Düzeltmeler ve tekrarlanabilir kontroller

| Test | Önceki durum | Düzeltilen davranış |
|---|---|---|
| [XeLL](../../tests/lemmylevni2/xell217.py) | İlk 64 çağrıdan sonra 65. kare için bekleme yapılmadığında 1. karenin kaydı yeterli oluyordu. | Tam 32 bit kimlik ve başarılı sonuç aranır. Geç gelen işaretler, taşma, kapanış ve yeniden kullanım denendi. 100.000 sıralı kimlik ve aralıklı akış geçti. Yalnız işaret veren 4.096 karede bekleme çağrısı yok. |
| [Anti-Lag 2](../../tests/lemmylevni2/xefg_al2_217.py) | 5× talebinin tek sunuma düştüğü ilk grupta ilk kimlik yinelenmiş sayıldı. | XeFG tek çıktı bildirmişse ilk sunum gerçek olarak işaretlenir. Yalnız ara kare gösteren tanı modu hariçtir. Rapor gecikirse beklenmez ve başka gruba uygulanmaz. 2×–8×, 28 geç raporlu kısalma ve kuyruk değişimleri denendi. |
| [XeFG projeksiyonu](../../tests/lemmylevni2/projection217.py) | Sonsuz kamera düzlemi sonlu düzlem bekleyen fonksiyona gidiyordu. Aynı slot yeniden gönderilince ters Z sırası değişebiliyordu. | Normal ve ters Z için matematiksel limit kullanılır. 65.536 sonlu referans birebir eşleşti. 196.608 sonsuz düzlem örneği iki kez gönderildi. İki derleme kipinde de sonuçlar doğrulandı. |
| [Streamline alanı ve kamera](../../tests/lemmylevni2/rect217.py) | Ayrılan dokuda başlangıç noktası sıfırdan farklı olan 26.592 etiketin tamamında konum kayboldu. 24 geçersiz alan kabul edildi. | D3D12 Streamline → XeFG derinlik ve hareket etiketlerinde konum korunur. 26.596 geçerli alanda hata yok, 24 geçersiz alan reddedildi. 65.536 kamera girdisinde uzak düzlem kareyle aynı yuvada kaldı. |

Testler kaynak kodundan aldıkları C++ işlevlerini işlemci üzerinde çalıştırır. Sunum ve SDK çağrıları test nesnelerine gider. Projeksiyon betiği skaler bir DirectXMath karşılığı kullanır. Microsoft DirectXMath ile ayrıca aynı vakalar sınandı. Sayılar iki kez toplanmadı.

## Korunan davranış

- [Önceki testler](../../tests/lemmylevni2/streamline_cronos.py) üç farklı kuyruk derinliğinde 300.000 işaretle çalıştı. Cronos'ta 1.708 piksel ayrılan kaynakta etkin genişlik 1.705 kaldı.
- Beklemenin yeri, FPS sınırı, VSync, çarpan, kuyruk, XeFG zamanlayıcısı, HUD koruması, NR modeli ve 2.00 geçişi bu değişiklikte aynı kaldı. [Denetim](../../tests/lemmylevni2/timing_review217.py) beş kaynak farkını yalnızca sabitlenmiş satırlarda geri alır ve önceki dosya kimliklerini yeniden doğrular.
- Birden fazla çıktı olduğunda ilk veya son karenin gerçek olduğunu varsayan yeni bir sıra uygulanmadı. Sürücünün raporu geç dönebiliyor. Sunum durumu ekranda görülen kareyi tek başına kanıtlamaz. Frame Warp ve hareketi tahminle değiştiren yeni filtre eklenmedi.

## Ölçüm sınırı

Fiziksel RX 9070 XT ve oyun motoruyla giriş gecikmesi, ekranda kalma süresi ve algılanan iz miktarı ölçülmedi. Bu sonuçlardan milisaniye veya FPS kazancı çıkarılamaz. Donanım karşılaştırması aynı kayıt ve gerçek kare hızıyla 2×, 3×, 4×, 5×, 6× üzerinden yapılmalı. Kameranın dönüşü ile tıklamadan görüntüye kadar olan süre ayrı ölçülmeli. Görüntü karşılaştırmasında gerçek kare, ara kare ve arayüz ayrı izlenmeli.
