# Lemmylevni 1.5.9 · Canlı kare üretimi geçişi

**Assassin’s Creed IV Black Flag ve Call of Duty 2 · 32 bit oyun köprüsü**

1.6.0 test raporundaki oyun kayıtları **1.5.9** sürümüne ait. Black Flag’de XeFG’den Apex’e geçiş sonrasında kaynak kare başına yaklaşık iki NR çağrısı görüldü. Ayrı bir kontrollü deneyde aynı kareyi iki kez işleyen yol tekrar üretildi.

## Assassin’s Creed IV Black Flag

RX 9070 XT · 2560 × 1440 · 1.5.9 çekirdeği `4327fffa396d`

Üç oturumun sonuncusunda köprü sayacıyla OptiScaler’ın NR çağrıları aynı zaman aralıklarında karşılaştırıldı.

| Aynı oturumdaki bölüm | Kaynak kare | Süre | Kaynak kare/sn | Kare başına NR çağrısı |
|---|---:|---:|---:|---:|
| XeFG | 1.200 | 22,773 sn | 52,69 | ≈ 1 |
| Menüden Apex seçildikten sonra | 600 | 16,465 sn | 36,44 | ≈ 2 |

Kaynak hızı, köprü sayacının geçen süreye bölünmesiyle hesaplandı. İki saniyede bir alınan NR sayaçları pencere sınırlarına doğrusal ara değerleme ile taşındı. Apex seçimi sonrası köprü, kare üretimi durumunu 0 bildirdi. Apex’in kaç ara kare ürettiği ve ekrana toplam kaç kare ulaştığı ölçülmedi.

Başka bir oturumda 600 kaynak kare 19,013 saniye sürdü ve hız 31,56 kare/sn oldu. O oturumun ayrıntılı OptiScaler günlüğü bulunmadığı için aynı neden doğrulanamadı.

## Call of Duty 2

| Ayrı oturumların son bölümü | Kaynak kare | Süre |
|---|---:|---:|
| Çalışırken Apex’e geçiş | 1.200 | 31,597 sn |
| Doğrudan Apex ile açılış | 1.200 | 16,727 sn |

Kayıtlar farklı oturumlardan geldi. Sahne koşulları eşitlenmediğinden fark doğrudan sağlayıcı maliyeti olarak yorumlanamaz.

## Kontrollü yeniden üretim

İç D3D12 sunum zinciri kurulduğunda dış DX11 köprüsü kaynak karenin sahipliğini kaybedebiliyordu. Köprüde işlenmiş kare, iç sunum çağrısında yeniden NR yoluna girebiliyordu. 1.6.0 değişikliği dış köprünün sahipliğini geri yükledi.

600 karelik geçiş deneyinde önceki kod 1.200, değiştirilmiş kod 600 NR girişi üretti. Pencere, SDK ve GPU benzetimle temsil edildi. 1.6.0 ile gerçek oyun performansı, gecikme veya gölgelenme ölçülmedi.

*Kaynak · Lemmylevni-1.6.0-Test-Raporu.md içindeki iki oyun incelemesi, Kasım 2026.*
