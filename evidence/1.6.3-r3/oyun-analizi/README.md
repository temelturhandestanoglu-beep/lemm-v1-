# Lemmylevni 1.6.3 R3 · Assassin’s Creed IV Black Flag

**15 Kasım 2026 · RX 9070 XT · 2560 × 1440 · XeFG 2×**

XeFG oturumun başında ara kare bildirirken son beş raporlama penceresinde **457 sunumun tamamı tek kareye düştü**. SDK açık kaldı ve bir ara kare isteğini kabul etti. Bu sırada sunum çağrıları başarılı döndü, ancak SDK her defasında tek kareyle birlikte `WARNING_TOO_FEW_FRAMES` uyarısı verdi.

Bu sonuç 32 bit DXGI/D3D11 oyununun 64 bit yardımcı uygulama üzerinden çalıştığı bir oturuma ait. Sayaçlar SDK’nın bildirdiği grupları gösteriyor. Monitörde görülen kare hızı ve giriş gecikmesi ayrıca ölçülmedi.

## Aynı oturumun iki farklı ölçüm aralığı

Yedi dosya karşılaştırıldı. Tanılama paketindeki 628 satır ile ayrı OptiScaler günlüğünün başlangıcı, yol maskelemesi dışında eşleşti. Ayrı günlük aynı oturumun 28 satır daha uzun devamını içeriyor. Köprü ve NR kayıtlarında görülen önceki oturum toplamlara katılmadı.

### Başlat–Bitir ölçümü

| Ölçüm | Sonuç |
|---|---:|
| Süre | 47,101941 sn |
| Kaydedilen / kabul edilen Present | 2.287 / 2.287 |
| Köprü hatası | 0 |
| Kaynak giriş hızı | 48,57 kare/sn |
| F5 Ready | 1.528 |
| F5 InvalidMotion | 444 (%19,41) |
| InvalidMotion ile aynı kayıtta FG sıfırlama isteği | 444 |
| Bilinen toplam FG sıfırlama isteği | 506 (%22,13) |
| Doğrulanmış iki kareli SDK grubu | 1.780 (%77,83) |
| Bu gruplardaki kuyruk kareleri | 3.560 |
| Sınıflandırılamayan grup | 507 |
| SDK uyarısı / hatası | 506 / 0 |

Ölçüm, dönemindeki 60 saniyelik kabul süresine ulaşmadı. Buna rağmen 444 geçersiz hareket gözlemi kayıtlı. Sınıflandırılamayan 507 grup arasında uyarılı sonuçlar da var. Bunları sıfır kare olarak saymak hatalı olur. Aynı sunum birden fazla ölçüte girebilir.

### Ayrı günlükteki 34 rapor

| Rapor sırası | Sorgu | İki kare | Tek kare |
|---|---:|---:|---:|
| İlk 22 pencere | 2.284 | 2.198 | 86 |
| Sonraki 7 pencere | 616 | 379 | 237 |
| Son 5 pencere | 457 | 0 | 457 |
| **Toplam** | **3.357** | **2.577** | **780** |

SDK’nın toplam kuyruk bildirimi 5.934 kareydi. Son beş pencerede sırasıyla 90, 89, 92, 93 ve 93 tek kareli sunum görüldü. Günlük genelinde 768 yetersiz kare uyarısı, 12 hazırlıksız durum ve 12 SDK kapalı durumu kaydedildi. Sıfır kare, sorgulanamayan sonuç ve SDK hatası kaydedilmedi. Bu aralık Başlat–Bitir ölçümüyle çakıştığından iki tablonun toplamları birleştirilemez.

## F5 hareket kılavuzu ve geçmişin sıfırlanması

Sekiz ayrıntılı örnekte geçersiz hedef piksel sayıları sırasıyla 1, 2, 3, 1.061, 1.073, 1.044, 1.093 ve 1.062 idi. Her ölçüm 3.686.400 pikseli kapsıyordu ve bir kare öncesine aitti. Sekizinde de ham hareket, güven ve maske geçersizlikleri sıfırdı. Bu ayrıntılar 444 gözlemin tümü için kaydedilmedi.

R3’te tek geçersiz hedef piksel bile FG geçmişini sıfırlama isteği doğurabiliyordu. `F5GuideCopy.h` sonlu olmayan bileşenleri ve yatayda ±2.560, dikeyde ±1.440 sınırını aşan değerleri aynı sayaçta topluyordu. Kopyalama aşamasında bu vektörler sıfıra çevrildiği için geçersiz değerin SDK’ya geçtiği sonucuna varılamaz.

| Son 512 kayıttaki durum | Adet |
|---|---:|
| InvalidMotion, sıfırlama ve SDK uyarısı | 340 |
| Recovering, sıfırlama ve SDK uyarısı | 11 |
| Ready, sıfırlama ve SDK uyarısı | 6 |
| Ready, sıfırlama yok, iki kareli başarılı grup | 155 |

Önce 152 ardışık kayıtta iki kare bildirildi. Ardından 278 ardışık kayıtta InvalidMotion görüldü. İlk ve son geçersiz kayıt arasındaki süre 6.108,114 ms idi. On ayrı düşük güven uyarısının hiçbirinde kılavuz kaynaklı FG sıfırlaması yoktu. Kalite geçmişi ile FG sürekliliği ayrı izleniyor.

## NR, derinlik ve çalışma durumu

- İlk ağ hazırlığında 94 çağrı atlandı. Ardından ağın işlediği kare sayısı arttı ve atlama sayısı sabit kaldı. Son FG kaybıyla eşzamanlı bir NR kurulumu görülmedi.
- Mochizuki FP8 ve tek gerçek ağ geçişiyle çalıştı. 125 örnekte Interleaved kapalıydı. ANR bu ölçümde seçilmedi.
- Köprü gerçek derinlik aktardı. Farklı bir NR katmanındaki derinlik bayrağı tek başına köprü verisini açıklamıyor.
- Kayıtlarda aygıt kaybı, bellek yetersizliği veya çökme belirtisi bulunmadı. Normal kapanış da kaydedilmedi.

## Dosya ve laboratuvar denetimi

Tanılama paketinin bütünlük denetimi ve dokuz dosyanın özeti doğrulandı. Çekirdek ile dört çalışma bileşeni R3 dağıtımıyla eşleşti. Düzeltilmiş Smooth ve GuideMotion gölgelendiricilerinin gömülü verileri de kaynak doğrulamasından geçti. Bu kontroller eski paket kullanımını desteklemiyor.

400.000 sayısal örnekle yapılan CPU deneyi geçersiz hedef üretmedi. Deneyde oyun karesinin gerçek girdileri ve tüm GPU zinciri yoktu. İlk bozuk değeri hangi işlemin ürettiğini belirlemek için temizlemeden önceki hedef, dört komşu girdi, derinlik, ağırlıklar ve sayısal hata türünün aynı tamamlanmış kareden alınması gerekiyor.

### R4 raporuyla çapraz kontrol

R4 belgesi aynı 47,101941 saniyelik veriyi, 444 geçersiz hareketi, 506 sıfırlama isteğini ve son 457 tek kareli sunumu yeniden aktarıyor. Ayrı bir oyun denemesi olarak sayılmadı.

**Bildirilen gözlem.** Hareket kenarlarını koruma kapatıldığında akıcılığın arttığı bildirildi. Ayar aynı anda görünüş ağırlıklarını, derinlik eşleştirmesini ve yüzey kılavuzunu etkiliyor. Aynı sahnede eşleştirilmiş ölçüm olmadığı için kazancın büyüklüğü ve sebebi bilinmiyor.

**Deneysel takip.** R4 geçersiz hedefi dört gerçek girdiden yeniden hesaplamayı sınadı. Yazılım Vulkan’da 24 senaryo geçti. Bu deneyler R3’teki ilk bozuk değerin kaynağını veya R4’ün gerçek oyunda sorunu giderdiğini doğrulamıyor.

_Kaynaklar · 1.6.3 R3 gerçek oyun incelemesi ve 1.6.3 R4 hedef hareket onarımı raporu. Yayıma hazırlanan metinde kişisel dosya bilgileri ve yerel saatler çıkarıldı._
