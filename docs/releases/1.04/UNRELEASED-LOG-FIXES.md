# 1.04 günlük incelemesi — teslim engelli

## Durum

Kullanıcının **“bunları çözmeden bir şey çıkarma”** talimatı geçerlidir. Son teslim edilmiş ürün **1.03 rc1** olarak kalır. Bu kaynak geliştirme çalışmasıdır; yeni ürün paketi, başarılı teslim kaydı veya sürüm adayı onayı oluşturulmamıştır.

Bu değişikliklerin tabanı `5910e7798627cae0ad60171974ad2b47a433f48d` commit'idir. O tabanın 7 Windows hedefli üretim rolü, 45 CPU iş akışı grubu ve 108 PowerShell kurucu/yaşam döngüsü/ayar komutu iç doğrulamada geçti. Bu sonuçlar sonraki değişikliklere otomatik aktarılmaz. Windows hedefli çapraz derleme, Windows'ta veya fiziksel GPU'da çalıştırma değildir.

## Kaynakta giderilen XeFG kabul hatası

`WrappedIDXGISwapChain4::PresentImpl` ve `Present1Impl`, exclusive Present sahipliğini pacing beklemesinden ve mevcut yerel mutex'ten önce alıyordu. Oluşturulan karenin worker'ı henüz native sunuma ulaşmamışken, oyunun flags=0 olan bloklayan sunumu `0x887A000A` ile reddedilebiliyordu. Gerçek native sunum sürerken ikinci bloklayan çağrı da mevcut mutex'in sıralamasından yararlanamıyordu.

Sahiplik şimdi pacing ve yerel mutex sonrasında alınır. Bekleme öncesindeki native kimlik, owner, session ve generation bekleme sonunda yeniden doğrulanır. Resize, retirement veya aynı adresin yeni session ile kullanılması eski bekleyen sunumu geçersiz kılar. `DO_NOT_WAIT`, aynı-thread geri giriş reddi ve açık maintenance devamı korunur. Paylaşılan owner kayıtlarının genel kuralları gevşetilmez.

Kalıcı `test_xefg_present_admission104.py`, gerçek üretim gövdeleri, registry/scopes ve `OwnedMutex` ile çalışır. Yerel thread'in gerçek kilit girişini OS sınırında gözler; 25 ms gibi bir zamanlama varsayımına dayanmaz. İki saniyelik sınır yalnız testin takılmasını tespit eder.

| Kaynak | Deterministik sonuç |
|---|---|
| Özgün 1.03 / `82267b8a0402b99c930b62a4b70336cfeccb5040` | Dört sıralama senaryosu başarısız, sekiz kontrol başarılı |
| Önceki 1.04 tabanı / `5910e77` | Dört sıralama ve dört resize/retirement senaryosu başarısız, sekiz kontrol başarılı |
| Düzeltilmiş yöntemler | 16/16 başarılı; ASan/UBSan |

Etkilenen 13 mevcut script de geçti. `wrapped_swapchain.cpp`, eski PCH kullanılmadan gerçek Windows x64 hedefi için derlendi. Bağımsız inceleme üretim yamasında engelleyici kusur bulmadı; testteki zamanlama varsayımı inceleme sonrasında kaldırılıp yeniden doğrulandı.

Bu, kullanıcı kayıtlarındaki 31 XeFG callback'inin tamamının veya yaklaşık bir saniyelik tüm boşlukların aynı sebepten geldiğini kanıtlamaz. Her callback'te flags, thread, owner ve çağrı kimliği yoktur. Dış SDK'nın pozitif `frames=2` sonucu, ekranda gösterilmiş iki kare veya bütün iç sunumların başarılı olması anlamına gelmez.

## Mochizuki: gönderilmiş build işinin kaynak ömrü

Gerçek `nrvk::Context::one_shot` / `upload_with` gövdelerinde başarılı submit ardından fence zaman aşımı, GPU işi beklerken staging belleğinin bırakılmasına yol açabiliyordu. Yalnız staging belleğini tutmak yeterli değildir: hedef graph kaynakları, aygıt ve kurulumun diğer sahipleri de erken yıkılmamalıdır.

Yeni sahiplik kapsamı yalnız adapter'ın açıkça sahiplenilmiş asenkron `Session::Build` içindeki `ProductRuntime` kurulumunda etkinleşir. İlk başarısız fence bekleyişinden sonra aynı fence üzerinde tamamlanma veya device loss görülene kadar bu worker'ın kurulum yığını ve kaynakları korunur. İş yeniden gönderilmez. İptal isteği tamamlanma kanıtı sayılmaz. Sonradan tamamlanma görülse bile ilk başarısız sonuç yeniden atılır; başarısız build hazır model olarak sunulmaz.

Bu kapsam `one_shot`, `Runner::run_once` ve `Runner::run_graph_once` içindeki üç ilk fence bekleyişini içerir. Graph kurulumundaki activation temizleme gönderimi de aynı sahiplikle korunur. Ortak tek submit sınırı ve üç wait noktası kaynak çağrı zincirinde sayıldı; kurulum dışındaki teşhis çalıştırması bu kapsama dahil değildir.

Süreç genelindeki tek build kabul hakkı worker bitene kadar tutulur. Başka session'lar yeni bekleyen thread biriktirmez; seçilmiş istek sonraki çağrıda tekrar değerlendirilir. Uyumlu mevcut runtime'ın kullanım koşulları korunur. Worker başlamadan önce DLL referansı başarıyla alınır; normal join sonrasında bırakılır. Destroy sırasında ayrılan worker'ın kod referansı süreç sonuna kadar tutulur.

Bu güvenlik sınırının bir bedeli vardır: fence kalıcı olarak sonuçlanmazsa ilgili worker ve kaynakları süreç sonuna kadar kalabilir, yeni model build'leri bekletilir. Render thread'ine genel bir sınırsız fence bekleyişi eklenmez. Genel synchronous/reload/download/diagnostic çağrılar bu yeni sahiplik kapsamına otomatik alınmaz; bu yardımcıların bütün olası kullanım biçimlerinin düzeltildiği iddia edilmez.

Kalıcı testler gerçek üretim gövdelerini kullanır; Vulkan/Win32 native sınırları kontrollüdür. ASan/UBSan sonuçları fiziksel sürücü veya gönderilmiş oyunun yeniden çalıştırılması değildir. Test isimleri ve son kapsam aynı daldaki CI iş akışında bulunur.

| Denetim | Sonuç |
|---|---|
| Gerçek upload gövdeleri: tamamlanma, bekleyen iptal, geç tamamlanma, device loss ve scope ayrımı | 9/9 |
| Gerçek Session yöntemleri: tek build hakkı, DLL ömrü, başlatma hatası ve ayrılmış worker | 9/9 |
| İki gerçek Runner yöntemi: normal, geç tamamlanma, iptal, device loss ve unowned ayrımı | 10/10 |
| Mevcut OOM kabul regresyonu | Başarılı |
| Etkilenen `MochizukiNrRuntime.cpp` ve `nr_runtime.cpp` Windows hedefli derlemesi | 2/2; link veya Windows çalıştırması değil |

## Kapanmamış günlük nedenleri

### Resynced Daniel Dispatch

Kullanıcının kaydında yedi ayrıntılı `std::system_error` satırı, NR tarafındaki 30 gönderim kaydında 14 `record_failed`, 14 `submission_unavailable` ve iki `result_unavailable` bulunur. Ayrıntılı hata mesajlarının zaman sınırlaması nedeniyle yedi satır, toplam hata sayısının yalnız yedi olduğunu göstermez.

Önceden düzeltilen Execute mutex geri giriş kusuru gerçek bir kaynak hatasıdır. Bunun bu Windows exception'larının kesin nedeni olduğu gösterilmedi. Aynı backend'e iç içe `RecordOwned` girişi ikinci Dispatch üretmeden reddedilir. Dispatch zincirinin taşıyıcıya ulaşmadan attığı istisna ile taşıyıcının içindeki istisna mevcut kayıtta aynı görünür; üç gerçek gövde deneyi bu tanı sınırını doğruladı.

Mevcut dosyalarda first-chance exception stack'i, atan modül/RVA, exception thread kimliği, `system_error` numeric code/category ve hata sonrası public carrier gözlemi yoktur. Kesin kilit/çağrı kenarı bulunamadığından bu sorun çözülmüş olarak işaretlenmez. Kapalı host için private RVA çağrısı veya binary değişikliği yapılmadı.

### Space Marine optimized Mochizuki

Build başlangıcı `22:36:23.420`, son ağırlık yükleme satırı `22:36:25.534`, `ExitProcess` kaydı `22:36:32.781`'dir. Gözlem penceresi build başlangıcından 9.361 saniye, son upload satırından 7.247 saniyedir. Bu kayıt ilk 30 saniyelik fence zaman aşımına ulaşmaz. Son yazılan log, sonraki loglanmayan işlemler arasından kesin bekleme yerini belirlemez.

Hazır runtime veya model çıktısı görülmez; açık bir ACO derleyici/layout hatası da yoktur. Oturumun bitme nedeni ve hazır olmama nedeni mevcut veriyle belirlenemedi. Timeout kaynak ömrü düzeltmesi bu kısa oturumun nedeninin çözülmesi olarak sunulmaz.

Kullanıcının `CC_SILVER_AARDWOLD_OPTIMIZED`, 2560×1440, tek gerçek pass, Fast Strength=2 ve Reset Warm-up=0 seçimi korunur. Base FP8 için sınırlı native compiler retry optimized modeli değiştirmez. INI ve özel modeller değiştirilmez; kalite, çözünürlük ve pass sayısı düşürülmez.

## Teslim kararı

Daniel istisnası ve kısa optimized Mochizuki oturumunun nedeni açık kalır. XeFG'deki belirli yerel kusur düzeltilmiştir; bütün fiziksel hataların giderildiği gösterilmemiştir. Fiziksel 1.04 kabul matrisi **102 NOT_RUN, 14 UNMEASURED, NO_GO** durumundadır. Yerel test başarısı bu statüyü değiştirmez.

Geliştirme kaynağının özel depoda korunması ürün yayımlanması değildir. Kaynak koruma manifesti `release_channel=development` ve `delivery_blocked=true` taşır. Teslim engeli kaldırılmadan ürün/evidence arşivi yayımlanmaz ve başarılı teslim kaydı hazırlanmaz.
