# Lemmylevni 1.6.4 · Black Flag ve Daniel MFG

**16 Kasım 2026 · Assassin’s Creed IV Black Flag · RX 9070 XT · D1–D6 önizlemeleri**

Kayıtlar iki ayrı sorunu gösteriyor. Bazı oturumlarda yardımcı uygulama ilk oyun karesine ulaşmadan çöktü. Başka oturumlarda OptiScaler açıldı ancak Daniel kare hesaplamasını başlatamadı. **D6 ile gerçek oyunda ara kare üretildiği veya ekranda gösterildiği bu belgelerde doğrulanmadı.**

Bu tarihsel incelemede rapor başlığındaki sürüm genellikle bir sonraki düzeltme adayını anlatıyor. Aşağıda her bulgu, kaydın alındığı sürüme göre sıralandı.

## Gerçek oyun kayıtları

| İncelenen sürüm | Gözlem | Bulguyu aktaran rapor |
|---|---|---|
| D1, ilk oturum | Başlangıç ve özellik oluşturma başarılı. Hesaplama hatası en az 2.000 kez tekrarlandı. | D2 |
| D1, sonraki oturum | Üç denemede yardımcı görüntü yüzeyi kurulurken çökme görüldü. | D2 |
| D2 | Dört deneme sonrasında köprü kapandı. Son denemede aynı yüzey kurulumunda çökme doğrulandı. | D3 |
| D4 | İlk yüzey isteği reddedildi. Alternatif pencere yüzeyi hazırlanırken farklı bir çökme görüldü. | D5 |
| D5 | OptiScaler açıldı. Daniel yanlış ekran kartı bilgisi aldığı için hesaplama hedefi seçemedi. | D6 |

### D1 · İki farklı arıza

İlk oturumda DLSSG çıkışı içinde Daniel seçiliydi. Yetenek sorgusu ve kare üretim nesnesinin oluşturulması başarılıydı. Sonraki değerlendirmeler D3D12 hesaplama ortamının açılamamasıyla ilişkili hata verdi. Günlükte tekrar sayısı önce 1.000’e, sonra 2.000’e ulaştı. Aynı sırada sunum çağrıları başarılı dönebiliyor ve arayüz iki kareli gruplar gösterebiliyordu. Bu sayımlar geçerli ara kare üretimini doğrulamıyor.

Sonraki oturumdaki üç deneme ise 64 × 64 piksellik geçici bir composition yüzeyi hazırlanırken sonlandı. İlk kaynak kare aktarılmadı ve Daniel değerlendirmesi başlamadı. Bu iki oturumun hata sayıları birleştirilemez.

### D2 · Menü neden görünmedi?

D2 çekirdeğinin yüklendiği günlük ve çökme dökümündeki sürüm bilgileriyle eşleştirildi. Dört yardımcı süreç denemesinde de köprü kurulum yanıtı alamadı. Son denemede yardımcı uygulama başladığını bildirdikten yaklaşık 118 ms sonra yüzey kurulumu sırasında erişim ihlali kaydedildi. Köprü dördüncü başarısızlıktan sonra devre dışı kaldı. Oyunun kendi sunumu devam etti.

Çökme dökümünde yardımcı yüzey tanımının 12 alanı da beklenen istekle eşleşiyordu. Ek kuyruk kontrollerinden hangisinin korumayı etkisiz bıraktığı belirlenemedi. Aynı dosyalarda en az 600 başarılı sunum ve açık menü içeren eski bir oturum da vardı. Sürümü ve sağlayıcısı bilinmediği için D2 sonuçlarına katılmadı.

### D4 · Alternatif yüzeyde ikinci çökme

Dört günlük ve çökme dökümü, dört denemenin de aygıtın tanındığı aşamaya ulaştığını fakat kurulum yanıtı vermediğini gösterdi. Son denemedeki olay sırası aşağıda. Süreler ilk olaydan itibaren yaklaşık değerlerdir.

| Geçen süre | Olay |
|---|---|
| 0 ms | Geçici composition isteği reddedildi. |
| 1,1 ms | 64 × 64 pencere tabanlı yüzeyin kurulması denendi. |
| 1,9 ms | AMD grafik modülünde okuma ihlali görüldü. |
| 68,9 ms | Aynı hata işlenmemiş istisna olarak kaydedildi. |

Önceki D1 ve D2 çökmelerinden farklı bir çağrı noktasına ulaşıldı. Hatanın AMD modülünde görünmesi sürücü kusurunu tek başına kanıtlamıyor. İlgili yüzey, oyunun asıl görüntüsü yerine başlangıçta sunum işlevlerini hazırlamak için kullanılmaktadır.

### D5 · Model hazır, hesaplama hedefi bulunamıyor

OptiScaler ve RTXMFG aynı adaptörü RX 9070 XT olarak tanıdı. Daniel’in hesaplama sorgusuna ise aynı adaptör için RTX 5090 bilgisi döndü. D3D12 aygıtı mevcuttu ve 310.9.1.0 modelinin 67 tensörü doğrulanmıştı. Daniel, bildirilen kartı AMD hesaplama hedefleri arasında bulamadığı için çalışma ortamını açmadı ve özellik oluşturma isteklerini reddetti.

Daniel günlüğü eşleşen oturumda **3.229 ret** gösterdi. Daha önce sonlanan OptiScaler günlüğünde **3.219 tamamlanmış hata** vardı. İki kayıt aynı oturumu farklı noktalarda bıraktı. Sayılar toplanmadı. İki ayrı oturumda daha aynı kart tanıtımı sorunu görüldü. D5 bulgusu önceki tüm arızaların aynı sebeple ortaya çıktığını kanıtlamıyor.

## Kod incelemesi ve kontrollü deneyler

| Aday | Denenen değişiklik | Kanıt ve sınırı |
|---|---|---|
| D2 | Geçici yüzeyi denetleme ve başarısız hesaplama sonrasında yanıltıcı FG sayaçlarını engelleme | Kod testleri yapıldı. Sonraki D2 oyun kaydında yüzey kurulumu yine başarısızdı. |
| D3 | Belirli geçici yüzey isteğini kuyruk sorgularına bağımlı olmadan reddetme | Kontrollü 35 senaryo geçti. D3 için ayrı bir oyun kabul kaydı yok. D4 oturumunda bu denetimin çalıştığı görüldü. |
| D4 | Aynı nesnede açma ve kapatma işlemleri çakışınca eski onayın geçerli kalmasını önleme | Sıralama hatası laboratuvarda üretildi. Bu hatanın gerçek oyundaki çökmeyi tetiklediği gösterilmedi. |
| D5 | AMD özellik taramasının başka iş parçacıklarına ait aygıt referanslarını bırakmasını önleme | Önceki kod yedi senaryonun beşinde başarısız oldu. D5 yedisini de geçti. Son gerçek çökmedeki referans sırası belirlenemedi. |
| D6 | Daniel’in kart sorgularında fiziksel adaptör bilgisini koruma | D5’te dokuz kimlik senaryosunun dördü başarısızdı. D6’da dokuzu ve 64 regresyon grubu geçti. Gerçek oyun ve fiziksel GPU doğrulaması yok. |

D5’te uygulamanın açılmış olması önceki aygıt referansı hatasının çökmenin tek nedeni olduğunu göstermiyor. D6 için de kartın doğru tanınması, hesaplama ortamının açılması, geçerli ara kare üretilmesi ve o karenin görüntülenmesi ayrı ayrı doğrulanması gereken aşamalardır.

_Kaynaklar · Lemmylevni 1.6.4 D1–D6 önizleme raporları. Ham günlükler, çökme dökümleri, süreç ve aygıt tanımlayıcıları ile yerel saatler bu metne alınmadı._
