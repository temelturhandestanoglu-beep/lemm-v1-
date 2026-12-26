# Tek geçiş 1,00 · NVIDIA yakınlığı

**Karar** — Genel şiddet artışı, sabit RGB düzeltmesi ve koşullu renk tablosu elendi. Aynı görüntüde bir bölgenin veya bir çözünürlüğün hatasını azaltmak diğerlerinde yeterli olmadı. Hiçbiri V3’e ya da oyuna uygulanmadı.

## Şiddet deneyi

X oyunun girdisi, A standart AMD Mochi, N aynı model ailesinin orijinal NGX çıktısı. Tümü tek değerlendirme. Sınanan sayı, A−X değişiminin k katı ile N−X değişiminin farkının RMS değeridir. Kırpma veya yuvarlama içermeyen analitik duyarlılık ölçüsü. **k, Sade’nin güç ayarı değildir.** Gerçek iki geçiş veya Sade ile oluşacak sonucu tahmin etmez.

| Model ve boyut | 0,90× | 1,00× | 1,05× | 1,10× | 1,25× | 1080p’ye göre ayarlı |
|---|---:|---:|---:|---:|---:|---:|
| Small 1080p | 1,120 | 0,889 | 1,102 | 1,441 | 2,700 | 0,861 |
| Small 1440p | 1,381 | 0,864 | 0,939 | 1,222 | 2,488 | 0,921 |
| Silver 1080p | 1,640 | 1,344 | 1,584 | 1,992 | 3,595 | 1,319 |
| Silver 1440p | 1,399 | 1,016 | 1,183 | 1,523 | 2,898 | 1,021 |

En küçük kareler çözümü k = ⟨A−X, N−X⟩ / ⟨A−X, A−X⟩. 1080p’de Small için 0,97648, Silver için 0,97898 çıktı. Katsayıları değiştirmeden 1440p’de sınayınca ikisi de ilk hâlinden geriye düştü. 1440p’ye özel katsayı seçilse bile Small için RMS 0,8641’den en iyi 0,8575’e, Silver için 1,0159’dan 1,0123’e inerdi. Bunlar aynı çözünürlüğe uydurulmuş matematiksel alt sınırlar.

## İki ayrı düzeltme

80 × 45 eşit karodan satır ve sütun toplamı çift olan 1.800 tanesiyle yalnız 1080p’de ayarlandı. Aşağıdaki tabloda iki boyutta da diğer 1.800 karonun RMS hatası var. Tam kareyle sayılar bu yüzden farklı. Aynı sahne kullanıldığı için bağımsız bir oyun sınavı sayılmaz.

| Model ve boyut | Başlangıç | Sabit, ondalıklı | Sabit, RGB8 | Koşullu, RGB8 | Koşullu ile kötüleşen karo |
|---|---:|---:|---:|---:|---:|
| Small 1080p | 0,887 | 0,886 | 0,887 | 0,877 | 388 |
| Small 1440p | 0,865 | 0,865 | 0,865 | 0,919 | 752 |
| Silver 1080p | 1,348 | 1,289 | 1,348 | 1,259 | 539 |
| Silver 1440p | 1,016 | 1,061 | 1,016 | 1,127 | 1.144 |

- **Sabit düzeltme.** Kanal başına ortalama N−A farkını ±0,5 kodla sınırladım. Mevcut RGB8 çıktısına eklendiğinde yuvarlamadan sonra tek kanal değeri değişmedi. Ondalıklı ara değerlerde Silver’ın 1440p hatası arttı. Ağın kendi yüksek hassasiyetli çalışma yüzeyini ölçmedim.
- **Koşullu düzeltme.** Her kanalda giriş değeri için sekiz aralık, A−X için 15 aralık kullandım. Her hücrede 64 adet sıfır fark örneğiyle ortalamayı dengeleyip en yakın tam sayıya yuvarladım, değişimi ±1 kodla sınırladım. 1080p’de ortalama düştüğü hâlde Silver’ın yüz bölgesi hatası 3,844’ten 4,030’a çıktı. 1440p’de iki modelde de tam sınav alanı, yüz bölgesi, renk ve kenar hataları arttı.

## Tekrarlama

[Önceki ölçümdeki](../reference/README.md) aynı sekiz çıktı ile [iki giriş PNG’si](https://github.com/Overclockers/DLSSNR-AMD/tree/191b97b54175d50c7ec5992b54322dd3eb0ef8ac/docs/ngx-verification/310.8.0/single-frame-inputs) gerekir. Betikler on PNG’yi SHA-256 ile doğrular. `REF` kökü `docs/ngx-verification`. Python 3, NumPy ve Pillow kullanılır.

```sh
cd arastirma/sade-v4/projection
python -B projection.py "$REF"
python -B calibrate.py "$REF"
```

[Şiddet verileri](results.json) ve [kalibrasyon verileri](calibration.json) RGB kod biriminde. `face_rmse` 1440p’de (1252,704) konumlu 48 × 52 piksellik yüz dikdörtgenine aittir, ten maskesi değildir. `edge_rmse` parlaklık hatasının yatay ve dikey komşu farklarının RMS değeridir. Kalibrasyonda karo sınırını kesen kenarlar dışarıda kalır. `chroma_mae` kırmızı−yeşil ve mavi−yeşil farklarındaki ortalama mutlak hata. `edit_cosine` A−X ve N−X vektörlerinin kosinüs benzerliğidir.

Bu eski Linux verisinden güncel OPTIMIZED, hareket izi, FPS veya gecikme sonucu çıkarılamaz. Çözünürlükler arası aktarım sınavı tek sahnenin farklı ölçeklerini ve kısmen örtüşen örnekleme alanlarını kullanır.
