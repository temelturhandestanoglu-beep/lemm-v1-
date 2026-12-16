# Lemmylevni 1.1 Base R5 HF6 · Black Ops II, Mochizuki ve Daniel

29 Kasım 2026 tarihli rapor · Radeon RX 9070 XT · 2560 × 1440

**Bir köprü sürecinde Mochizuki NR ve XeFG çalışmayı sürdürdü. Diğer süreçte Daniel NR talebinin ardından 520. karede köprü süre sınırına ulaştı.** Son gözlem, XeFG üzerinden iletilen iç içe bir `Present1` çağrısına aitti. Çağrının içinde beklemeye hangi bileşenin yol açtığı belirlenemedi.

İncelemede günlükler, durum ve ayar kayıtlarından oluşan toplam on dosya ile HF6 kaynak ve teslim kayıtları kullanıldı. İki oyun penceresine ayrı yardımcı süreçler bağlanmıştı. Bu süreçler aşağıda A ve B olarak adlandırıldı. Her iki oturumda da süreler RTXMFG’nin eşzamanlı açılış kaydından itibaren hesaplandı. Arşivleme sırasında oyun veya derleme testleri tekrarlanmadı.

## İncelenen sürüm

| Alan | Kimlik |
|---|---|
| Çekirdek | `1.1 base-r5-hf6-lemmylevni` |
| Kaynak kaydı | `ea9e2765b67b3584f14ed05082933807b79ac88b` |
| Git ağacı | `609ff4a1b1f004b40933eddf85b3234f5c34fcb3` |
| HF6 paketi | `Mochi-R5-HF6.zip` · 10.389.474 bayt |
| Ana DLL | `OptiScaler.dll` · 38.169.600 bayt |

Özgün incelemede paket ve ana DLL teslim kayıtlarıyla eşleştirildi. İki başlangıç da HF6 sürümünü bildirdi. HF6 yalnız ana DLL’yi değiştirmiş, HF4 Mochizuki çalışma ortamını korumuştu. Bu nedenle NR günlüğündeki HF4 etiketi beklenen bir durumdu. Yüklü çalışma ortamının dosya özeti günlüklerle yeniden doğrulanamadı.

## İki eşzamanlı oturum

| Gözlem | A · Mochizuki ve XeFG | B · Daniel talebi |
|---|---|---|
| Daniel başlangıcı | Ayar yazma hatasının bu oturuma ait olduğu dolaylı olarak çıkarıldı. | Daniel’in yüklendiği günlükle doğrulandı. |
| Son doğrulanan durum | 9.600. köprü karesi için başarılı sunum ve yanıt | 520. kare isteğinde süre aşımı ve oyunun kendi sunumuna dönüş |
| Son gözlem | Yaklaşık 187 sn | 22,424 sn |

Köprü kayıtları iki farklı oyun penceresini ve iki farklı yardımcı süreci doğruladı. İki oyun sürecinin neden eşzamanlı çalıştığı bilinmiyor. Ortak OptiScaler günlüğünde satırlar birbirine karıştığı için açıkça eşleştirilemeyen olayların aidiyeti kesin kabul edilmedi.

## B oturumu · 520. karede köprü sınırı

| Başlangıçtan sonra | Olay |
|---:|---|
| 22,130 sn | Daniel için istenen NR ayarlarının yazılıp geri okunduğu kaydedildi. |
| 22,306 sn | İlk gecikme uyarısı geldi. `SdkPresent` kapsamı 47 ms, kare isteği 63 ms önce başlamıştı. |
| 22,424 sn | Kesin süre sınırına ulaşıldı. `SdkPresent` kapsamı 172 ms, kare isteği 188 ms ve ortak bütçe 204 ms önce başlamıştı. |

Son anda bekleyen istek ile ilerleme kaydı eşleşti. İşlem henüz tamamlanmamıştı. Köprü kareyi yerel yoldan sundu, paylaşılan kaynağı karantinaya aldı ve yardımcı sürecin sonlandırılmasını istedi. Köprü yeniden başlatmaya kadar devre dışı kaldı.

HF6’nın tanı işareti iç içe çağrıyı, `Present1` kullanımını ve XeFG SDK rolünü birlikte kaydetti. Kaynaktaki çağrı sırası `hkFGPresent1` → `ForwardNestedPresent` → `HostProgress::OriginalPresent` → `o_FGSCPresent1` idi. Tanı işareti çağrı yolunu gösteriyor. Gerçek dönüş kodu ayrı kaydedilir ve burada dönüş görülmedi.

**172 ms, son örnekte izlenen çağrı kapsamının yaşıdır.** Bu süre tek bir sürücü işlevine yüklenemez. Kalıcı kilitlenme veya oyunun kendiliğinden çöktüğü doğrulanmadı. AMD sunum ölçeri ayarına dört ret kaydedildi. Son ret yaklaşık 11 saniye önceydi. Kesintiyle bağlantısı kanıtlanamadı.

### Daniel tarafındaki kanıtlar

- `v0.10.0-pre.1` sürümü, `a3875958` derlemesi yüklendi. Başlangıçta görüntü iyileştirme sağlayıcısı kapalıydı. Sunum bağlantıları kuruldu ve D3D12 aygıtı bulundu.
- RX 9070 XT üzerinde 641 denetim içeren D3D12 öz testi 31,1 ms sürdü. Çalışma ortamı 98 ms’de hazır oldu. Bu ilk hazırlık ile 520. karedeki kesinti farklı aşamalarda gerçekleşti.
- İstenen NR ayarları yükseltme öncesi DLSS-NR, otomatik model, Fast kalite ve tek geçişti. Yapı yoğunluğu 1, ton yoğunluğu 0 idi. SR, RR ve FG sağlayıcıları `Passthrough` durumundaydı. Daniel MFG etkinleştirme isteği görülmedi.
- Ayarların yayımlanması ile köprü sınırı arasında yaklaşık **294 ms** geçti. Ayarların yazılması, etkin sağlayıcının değiştiğini veya model çıktısının tamamlandığını tek başına göstermiyor.
- Son model seçimi CC, NVIDIA önayarı 2 ve `310.9.16.0` sürümünü bildirdi. Satırda zaman damgası yoktu. Tamamlanmış NR çıktısı doğrulanamadı. Daha önce doğrulanan 67 tensör FG ağırlıklarına aitti.

Ayar yenilemesinin sunum zincirinde gecikmeyle ilişkili olması olası. Daha önceki ayrı bir oturumda da CC seçimi ve aynı aşamada süre aşımı vardı. Bu benzerlik beklemenin aynı iç işlevden kaynaklandığını kanıtlamıyor. Model hazırlığının tamamının ana iş parçacığında yürüdüğü de gösterilemedi.

Bir başlangıçta ayarların atomik yazılması veya doğrulanması başarısız oldu. Başarılı yükleme B ile eşleştiğinden bu ayrı hatanın A’ya ait olması olası. Geçici dosya adları farklı olmasına karşın iki süreç aynı kalıcı ayar dosyalarını kullanıyordu. Eşzamanlı erişim çakışması bir olasılık. Hangi dosya işleminin hata verdiği belirlenemedi.

## A oturumu · NR sürekliliği ve F5 geçişi

| Son NR sayacı | Değer |
|---|---:|
| Toplam çağrı | 9.697 |
| Gerçek model işi | 8.975 |
| Kapalı veya beklemede | 442 |
| Süre bütçesi nedeniyle atlandı | 280 |
| Sıfır geçişli veya bilinmeyen | 0 |
| En uzun ardışık atlama | 1 |

İlk F5 geçişinden önce 276 atlama kaydedilmişti. Sayaç 280’e ulaştıktan sonra son yaklaşık 100 saniyede artmadı. Önceki sorunun açıklamasının sonraki kayıtlarda kalması yeni atlama olarak sayılmadı.

| Geçen süre | Hareket sağlayıcısı ve NR |
|---:|---|
| 71,193 sn | F5 hazırlığı bekleniyordu. |
| 71,376 sn | F5 kullanılabilir duruma geldi. 3.844. sunumda FidelityFX’ten F5’e geçildi. |
| Yaklaşık 104–107 sn | NR oturumu yeniden hazırlandı. Tetikleyen olay bilinmiyor. |
| 120,320 sn | 6.541. sunumda FidelityFX’e dönüldü. |

İlk F5 bekleme kaydı ile geçiş arasında 183 ms vardı. Bu oturumda `F5Init` aşamasında sonlandırıcı süre aşımı yaşanmadı. Mochizuki örneklerinde 2560 × 1440 çözünürlük, FP8, `CC_SILVER_AARDWOLD_OPTIMIZED` ve tek gerçek ağ geçişi görüldü. Eski R2 sürümündeki 47 saniyelik hazırlık bu ölçümden çıkarıldı.

### XeFG sunumları

Aşağıdaki süreler raporların bitiş anlarını kapsıyor. Tablo yalnızca seçilen üç kesiti gösteriyor.

| Rapor sonları (sn) | Rapor | Girişim | Ara kareli | Tek kareli | Hazırlıksız | SDK hatası |
|---|---:|---:|---:|---:|---:|---:|
| 24,934–30,946 | 4 | 403 | 0 | 1 | 402 | 0 |
| 46,941–52,974 | 4 | 404 | 0 | 15 | 389 | 0 |
| 125,056–187,188 | 32 | 3.528 | 3.475 | 49 | 4 | 0 |

Son kesitte girişimlerin **%98,50’si** ara kareli olarak doğrulandı. İki sorunlu bölüm F5’e geçişten önce FidelityFX çalışırken görüldü. Dolayısıyla kesintilerin tümü F5’e bağlanamaz.

Bu bölümlerde meşgul kuyruk, üretici işinin tamamlanmaması, güncel kare eşleşmesinin sağlanamaması ve hazır olmayan hareket veya derinlik verileri kaydedildi. Bazı hazır durumları önceki kareye aitti. SDK kabul oranı monitörde görülen kare hızını, tüm oturumun ortalamasını veya karşılaştırmalı hız kazanımını ölçmüyor.

## Tanı sınırları

- Ortak günlükte bazı satırlar başka bir sürecin satırlarıyla bölündü. A oturumundaki RTXMFG, ortak dosyaya erişirken Windows paylaşım hatası alınca ayrı dosyaya geçti.
- RTXMFG durum çıktısı yerel XeFG üretimi göstermediği sırada çekirdeğin SDK sayaçlarında ara kareli sonuçlar vardı. Bu nedenle tek başına durum dosyasından üretimin durduğu sonucu çıkarılamaz.
- On dosya arasında olay anına ait ayrı `.lmvd` tanı kaydı yoktu. İç çağrının neden dönmediği ve ayar yazma hatasının hangi işlemde gerçekleştiği doğrulanamadı.

İlk incelemede Daniel ayarlarının yayımlanması, arka planda hazırlık, etkin sağlayıcının devri ve alt sunum çağrısının dönüşünün aynı kare üzerinde izlenmesi önerildi. FidelityFX sırasındaki kılavuz hazırlığı ayrı ele alınmalı. Mevcut kayıt, 200 ms sınırının artırılması ya da görüntü kalitesinin düşürülmesi için yeterli dayanak sağlamıyor.

Bu sonuçlar yalnız tarihsel HF6 sürümüne aittir. Daha yeni sürümlerde hangi bileşenlerin bulunduğu veya nasıl çalıştığı bu oturumlardan çıkarılamaz.
