# EXODUS Demo · Ara sahnelerde NR sürekliliği

**[Lemmylevni 2.1.6](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/d3eb7e54b239e5f470f7db103c0e05b544643dbb) · EXODUS Demo 1.7.23.0 · RX 9070 XT · DX12 · FSR 4.1.2**

İki oturumda dört ara sahne girişi ve dört dönüşte ağ yeniden kuruldu. Hazırlık süreleri **1.030–1.198 ms** arasında, ortalama **1.133,875 ms**. Bildirilen belirti, görüntü akarken NR etkisinin kısa süre kaybolup geri gelmesiydi. Görsel kesintinin süresini ölçecek eşzamanlı video bulunmuyor.

## Boyutlar ve model

Mochizuki, yükseltme öncesinde `CC_SILVER_AARDWOLD_OPTIMIZED` kalite ağını kullandı. Son oturumda RenoDX v6, oyunun pozlama verisi, DXGI 26 renk ve DXGI 34 hareket biçimleri kaydedildi. Son giriş ve dönüşte merkez odaklı işleme (Foveation) açıktı. Önceki oturumda tam iç çözünürlükte de aynı yeniden kurulum örüntüsü görüldü.

| Son geçiş | Oynanış | Ara sahne |
|---|---:|---:|
| Yükselticiye bildirilen çıkış | 3840 × 2160 | 3840 × 1633 |
| Geçerli iç çözünürlük | 2561 × 1441 | 2561 × 1089 |
| Ağ çalışma alanı | 2239 × 1343 | 2239 × 1023 |

## Dört giriş ve dört dönüş

| Geçiş çifti | Girişte hazırlık | Dönüşte hazırlık | Ara sahnede NR’ye gönderilen kare/sn | Büyük ağ | Küçük ağ |
|---|---:|---:|---:|---:|---:|
| 1 | 1.198 ms | 1.165 ms | 29,99 | 8,96 ms | 7,10 ms |
| 2 | 1.144 ms | 1.170 ms | 30,03 | 8,98 ms | 7,11 ms |
| 3 | 1.198 ms | 1.094 ms | 30,02 | 8,97 ms | 7,26 ms |
| 4 · Foveation açık | 1.030 ms | 1.072 ms | 29,88 | 7,18 ms | 5,44 ms |

Ağ süreleri boyut değişiminden önceki son 120 GPU örneğinin ortancasıdır. İlk üç çiftte ağ yüksekliği 1441 ile 1089 arasında, son çiftte 1343 ile 1023 arasında değişti. NR hızı, küçük ağ hazır olduktan sonraki sayaç farkının geçen süreye bölünmesiyle hesaplandı. Son çiftin XeFG kaynak sayacı yaklaşık 29,92 kare/sn gösterdi. Aynı görüntü iki ağ boyutuyla karşılaştırılmadı. Ekrana ulaşan kare sayısı ölçülmedi.

| Son geçişin aşaması | Giriş | Dönüş |
|---|---:|---:|
| Boyut kaydından ağ kurulumuna | 429,803 ms | 2,745 ms |
| Ağ kurulumundan ilk başarılı komut kaydına | 1.030,571 ms | 1.073,284 ms |
| XeFG’nin kapanıp yeniden açılması | 243 ms | 249 ms |

İlk boyut değişiminde köprü 300 ms bekledi ve iki hazırlık karesini atladı. Dönüşte tanınan boyut için de ağ yeniden kuruldu. Ağın hazır olduğu an ile ilk başarılı kayıt farklı olaylardır. XeFG geçişi bu zaman aralıklarıyla örtüşebilir. Bu süreler toplanarak donma süresi hesaplanamaz.

## Bellek ve yük

Uygulamanın %90 bütçe sınırı içindeki en düşük **geçiş öncesi** pay 3.888 MiB idi. Son iki geçiş için 5.535 ve 5.299 MiB kaldı. Bu sekiz örnekten tüm oturumun en düşük değeri çıkarılamaz. Son iki boyutun aktivasyon ve ağırlık alanları arasındaki toplam fark yaklaşık 80 MB idi.

## Laboratuvar karşılaştırması

İki oturumun sekiz boyut değişimi ve son girişteki 18 köprü kaydı kullanıldı. Eksik adımlar yapay zaman dizisiyle tamamlandı. Testler hazır bir ağla başladı.

| Denenen yöntem | Yeniden kurulum | Bekleme ve hazırlık nedeniyle atlanan simülasyon adımı |
|---|---:|---:|
| 2.1.6 otomatik seçim | 8 | 30 |
| Her zaman büyük alanı kullanma | 0 | 30 |
| Yalnız köprü beklemesini kaldırma | 8 | 0 |
| Uyumlu geçişte çalışan ağı ve kapasiteyi koruma | 0 | 0 |

Son satır, yeterli bütçe varsayımıyla çalışan prototipe aittir. Gerçek oyun yükü ve bellek payı için eşleştirilmiş karşılaştırma olmadığından otomatik etkinleştirme doğrulanmadı. Oyun kaydından kesintisiz 30 × 2 çıkış veya sabit VRAM sonucu çıkarılamaz.

*Kaynak · Lemmylevni-NR-Surekliligi.md, 15 Aralık 2026. Oyun verileri ve bunları kullanan kontrol deneyi ayrı gösterildi.*
