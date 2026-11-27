# 1.04 rc2 — son Daniel incelemesi

## Güncel kapsam

Son kullanıcı talebi: “XEFG sorunsuz çalışıyor, daniel arada bir çıktı veriyor sadece daniele kanalize ol diğer her şey şuanlık çalışıyor.” XeFG ve diğer yollar çalışıyor kabul edilerek yalnız Daniel düzeltildi.

Yeni 18 dosya ayrı oturumlara bölündü. `OptiScaler(20261127-094107).log` Space Marine / Mochizuki; `OptiScaler(20261127-094147).log` Black Flag / Daniel, PID 3368. İkisi de rc1/fab2120. Son Daniel host süreci 1.922 kayıt ve GPU ilerlemesi bildirir. CC çalışma süreleri yaklaşık 7,3–7,4 ms, HT yaklaşık 11,6–12,0 ms; bunlar toplam frame kuyruğu gecikmesi değildir. Model geçişi ve ilk hazırlık ayrı olaylardır. Eski süreçteki late-reset uyarıları güncel Daniel oturumuna taşınmaz.

Kaynakta yeni RecordOwned'un önceki gönderilmiş kaydı fence bitene kadar reddettiği doğrulandı. RED regresyonu ilk işi gönderip GPU tamamlanmasını tutarken ikinci güncel karenin çıktısını alamadı. rc2 bunu üç ayrı iş kaynağıyla giderir; CPU beklemesi eklemez, hiçbir kaynak kendi covering fence'inden önce yeniden kullanılmaz. Gerçek host copy source'unun ömrü yeni exact-retain export'uyla tutulur. Güncel safha/erteleme ayrıntısı normal fallback için de kayda geçer.

Bu mekanizma bütün sampled result_unavailable satırlarının tek fiziksel nedeni olarak kanıtlanmış değildir. Gerçek Black Flag sürekliliği ve private host iç tamponlaması adayın oyun içi sonucu ile doğrulanmalıdır. Test ve paket kanıtı aynı yeni kaynak revizyonuna bağlanır.

## Tarihsel rc1 incelemesi

Aşağıdaki bölüm önceki teslim kararını ve o sıradaki arızaları korur; güncel kullanıcı kapsamını değiştirmez.

### 1.04 rc1 deneme adayı — günlük incelemesi

## Durum

Kullanıcının 27 Kasım 2026 tarihli **“O zaman çıkar madem bakalım düzelmiş mi.”** talimatı, önceki teslim yasağını bu **1.04 rc1 deneme adayı** için kaldırır. Adayın kaynak, derleme, test ve ZIP kimlikleri kendi teslim kaydında tutulur. Bu izin fiziksel oyun kabulü veya sorunların giderildiği sonucu değildir; stabil final statüsü verilmez.

Bu değişikliklerin tabanı `5910e7798627cae0ad60171974ad2b47a433f48d` commit'idir. O tabanın 7 Windows hedefli üretim rolü, 45 CPU iş akışı grubu ve 108 PowerShell kurucu/yaşam döngüsü/ayar komutu iç doğrulamada geçti. Bu sonuçlar sonraki değişikliklere otomatik aktarılmaz. Windows hedefli çapraz derleme, Windows'ta veya fiziksel GPU'da çalıştırma değildir.

Daha sonra `1eb4c77e1252eed6b360142b54aef11b9c1fcfca` kaynağında yedi üretim rolü, 45 CPU grubu ve üç shader işi tam olarak yeniden doğrulandı. O koşunun birleştirilmiş kayıt SHA-256 değeri `7830953bb3403d5a06592ac54a87bd249d6aef83668639b850d5fe94476f9137` idi. Deneme iznine göre güncellenen belgeler yeni kaynak kimliği oluşturur; adayın derleme ve kurucu doğrulaması bu yeni kimliğe ayrıca bağlanır. Eski makbuzların revizyon alanları değiştirilmez.

## 27 Kasım yön düzeltmesi

Kullanıcının yeni öncelikleri XeMFG açılınca FPS'nin ağır düşmesi ve Black Flag Resynced'de Daniel'in çalışmamasıdır. Mochi/ANR çalışmaktadır; F5 akıcılığı öncelikten çıkarılmıştır. Bu incelemede model, kalite, çözünürlük, gerçek pass sayısı, Fast Strength, Reset Warm-up veya INI ayarları değiştirilmez.

Yeni 19 dosya, oturum kimlikleri ve içerik hash'leriyle ayrıldı. `amd_nr_frames(5).log` dosyasının ilk 105 satırı önceki dosyanın aynısıdır; birleşik Mochi günlüğü üç ayrı oturum içerir. Tekrarlanan kayıtlar yeni hata diye sayılmaz. Yeni gerçek oturumlar hâlâ **1.03 / 82267b8a0402** kaynağına aittir; yayınlanmamış geliştirme kodunun kullanıcı tarafından çalıştırıldığı iddia edilmez.

`mochizuki_nr(20261126-220719).log` içindeki üç oturum 16,5 / 14,4 / 1,7 saniyede hazır olur. Son oturumda frame 7102'ye kadar telemetry vardır. `OptiScaler(20261126-220719).log` ANR / DLSSG replacement FG yolunu gösterir; 23 final-image özet penceresinde **6138/6138 NR-modified input** vardır. Giriş hızı medyanı 57,0, wrapper çağrı hızı medyanı 114,4/s'dir. Wrapper sayısı fiziksel gösterilen FPS değildir; `submitted-not-completed` kaydı GPU tamamlanması sayılmaz. Bu oturumda XeFG FGPresent/swapchain yolu görülmez.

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

## Üçüncü inceleme: SDK ve native sunumun ortak sahibi

Önceki 16 senaryo SDK dış katmanı ile native iç katmanın farklı canonical owner kayıtları olabildiğini kapsıyordu. Kullanılan SDK'nın gerçek kimlik davranışı ayrıca incelenince önemli bir eksik ortaya çıktı: exact `libxess_fg.dll` SHA-256 `ec5e0c65e075570c6ede72618bb666d0be0c2e10b2ea9762c0fe8cb8e375ab27` içindeki `QueryInterface(IUnknown)` native zincire iletilir. İçte bizim wrapper varsa onun `IUnknown` adresi de native owner'a alias olarak kayıtlıdır. Dış SDK ve iç native sunum aynı immutable owner kaydına çözülür.

SDK'nın QI gövdesi RVA `0x20CA00`, özel PE eşlemesinde yalnız dış QI/AddRef/CFG sınırları kontrollü tutularak ayrıca denendi: IUnknown native'e iletilir, IDXGISwapChain SDK dış nesnesini döndürür. DLLMain, Windows, sürücü veya GPU çalıştırılmadı. Bu sonuç vendor binary'sinde bir değişiklik yapmaz.

Gerçek `RegisterFGLifecycleOwner` aynı owner'ı korur. Dış `FGPresent` bütün SDK çağrısı boyunca exclusive Present hakkını tutarken SDK'nın ayrı işçisi iç wrapper'a gelir. TLS üzerindeki native-forward izni başka thread'e geçmez; iç `Present` / `Present1` owner zaten presenting olduğu için gerçek DXGI çağrısına ulaşmadan `0x887A000A` döndürür. Pacing ve localMutex sonrasına taşınan önceki kabul düzeltmesi bu ortak-owner durumunu çözmez.

Exact DLL'de dış Present1 `0x20BDEA → 0xD250 → 0x220C70` yoluyla presenter `ctx+0x158` completion olayını bekleyebilir. Worker native Present1'i `0x220462 → 0x25C0 → 0x21F730` yolundan çağırıp sonra aynı olayı `0x220526` konumunda işaretler. Dış SDK çağrısı açıkken işçinin native sunuma girmesi binary'de erişilebilir bir yoldur. Bu, kullanıcı oturumundaki her branch'in yürütüldüğünün fiziksel kaydı değildir.

Native sunum yardımcısında ayrı `WaitForSingleObject(...,1000)` bulunur. Dönüşü kontrol edilmeden alttaki Present1 çağrılır; callback'teki `0x887A000A` bekleyişin dönüş değeri değil, alttaki Present1 zincirinden gelen HRESULT'tur. Oyun ve SDK'nın aynı waitable olayı iki kez tükettiği hipotezi elendi: SDK dış slot 33 ayrı yaratılmış olayı çoğaltır, native presenter başka DXGI olayını bekler. Yalnız 1000 ms sınırının varlığı, fiziksel bir saniyelik boşlukların tamamını bu bekleyişe atamaya yetmez.

Gerçek constructor/QI/registry/scopes, bütün `RegisterFGLifecycleOwner` ve bütün `FGPresent`, `Present` / `Present1` gövdeleriyle hem özgün **1.03 / 82267b8a0402**, hem önceki geliştirme kaynağı **22987b6** üzerinde iki shared-owner worker yolu RED'dir; HRESULT `0x887A000A`, native çağrı sayısı sıfırdır. Farklı-owner worker ve aynı-thread shared-owner kontrolleri geçer. İki eski kaynak yeni driver ile ayrı ayrı yeniden derlendi; sonuçlar önceki çıktının yeniden etiketlenmesi değildir.

### Uygulanan rol ayrımı

Tek immutable owner ve canonical alias haritası korunur. Owner üzerinde **SDK transaction** ve **physical Present** ayrı kabul haklarıdır. Bir SDK transaction ile bir fiziksel sunum iki yönde de örtüşebilir. Aynı rol ikinci kez alınamaz; wrapper'ın fiziksel sunum için mevcut localMutex ve DO_NOT_WAIT davranışı değişmez. SDK rolü yalnız current provider/context/generation ile eşleşen, raw-pointer alias kaydı bulunan gerçek SDK girişine verilir. Aynı canonical kimliğe sahip sıradan native alias bu rolü alamaz.

Rol ön seçimi COM çağrısı yapmaz. Yaşam döngüsü hakkı alındıktan sonra QI/source qualification, native/owner/session/generation ve SDK context/epoch anahtarı tekrar doğrulanır. QI callback'i hazırlık sırasında fazladan native sunum başlatamaz. Cross-thread TLS forwarding yetkisi açılmaz.

SDK'nın normal Present gövdesi RVA `0x20C9C0`, vtable slot 22 üzerinden Present1'i çağırır (`0x20C9E0–0x20C9E7`). İki giriş de hook edildiği için `ForwardNestedPresent` aynı SDK transaction rolünü korur. İç içe çağrının yanlışlıkla physical Present hakkını edinip worker'ı yeniden engellemesi ayrıca RED/GREEN olarak doğrulandı. Test gerçek `hkFGPresent`, `hkFGPresent1`, `FGPresentRecursion` ve `ForwardNestedPresent` gövdelerini de kapsar.

Maintenance her aktif rol için ayrı aynı-thread native-forward kanıtı ister. Dış SDK thread'inin yetkisi, başka thread'deki fiziksel sunumu geçersiz kılamaz. Remove ve serbest generation yenilemesi iki hakkı da gözetir; retirement yeni işi reddeder. Aynı-thread SDK → physical geçişi fiziksel hakkı gerçekten edinir. Mevcut depth/motion teşhis çizimindeki iki aktivite gözlemi her iki rolü tanır; bu gözlem admission izni yerine kullanılmaz.

Kalıcı `test_xefg_shared_owner104.py` içinde **31/31 ASan/UBSan senaryosu** geçti: normal/nested Present yolları, iki yönde eşzamanlılık, aynı rolü tekrar edinme, farklı thread'de maintenance, ayrı forward yetkileri, maintenance devamı, retirement, eski SDK generation/epoch, QI geri girişi, kayıtlı exact giriş, native alias, DO_NOT_WAIT/probe ve native hata kodunu değiştirmeden iletme. LeakSanitizer yalnız ptrace altında çalışmama kısıtı nedeniyle kapalıdır; ASan ve UBSan açıktır.

`FG_Hooks.cpp`, `wrapped_swapchain.cpp` ve `Streamline_Inputs.cpp` gerçek Windows x64 hedefi için eski PCH kullanılmadan derlendi. Windows'un harf duyarsız include davranışı güncel checkout'a bağlı VFS eşlemesiyle sağlandı; önceki kaynak ağacından header alınmadı. Bu derleme link, ürün paketi veya Windows/GPU çalıştırması değildir. Üretim koduna vendor DLL patch'i, bekleme süresini kısaltma veya hata sonucunu başarıya çevirme eklenmedi.

İlk hedefli incelemede yeni test ve etkilenen mevcut tüketiciler dahil **21 benzersiz CPU test scriptinin** son geçerli çalıştırması başarılıdır; tekrar koşuları kapsam sayısına eklenmez. Önceki 16 sunum-kabul senaryosu korunur. Mevcut Streamline sınır testinde 34/34 ve DLSSG aralık testinde 21/21 sonuç vardır; bunların kendi derleme seçenekleri korunur, bütün eski testlere yeni ASan kapsamı atfedilmez. Eski fragment fixture'ları rol/lease/doğrulama bölümünü eksiksiz almak ve yeni API imzalarını tanımak için uyarlandı; mevcut beklentiler gevşetilmedi. Yeni shared-owner testi mevcut 104 grubuna eklenmiştir; CI iş akışı 45 run grubu olarak kalır. Bu ilk hedefli aşama tam ürün derlemesi değildi; sonraki tam koşu ve deneme adayı kimlikleri Durum bölümünde ayrı tutulur.

Bağımsız inceleme güncel kaynak üzerinde 31/31 senaryoyu tekrar çalıştırdı, 31 üretim gövdesi/tam dosya kaydını ve son Windows derlemesinin yedi kaynak hash'ini doğruladı; açık somut uygulama engeli kalmadı. İlk yamanın nested-role ve QI-before-lease kusurları teslimden önce ayrı RED testleriyle bulunup düzeltildi. Yanlış fonksiyona uygulanmış bir ara hunk ve derleyicinin yakaladığı tek satır biçimi de son kaynakta giderildi; başarısız ara makbuzlar son başarılı kanıt yerine kullanılmadı.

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

Yeni Black Flag oturumunda (01:06:19–01:07:08) aynı exception sürer. Yeni eklenen NR bölümünde 14 `record_failed`, 17 `submission_unavailable`, 75 `result_unavailable` ve 107 `prepared` kaydı vardır. Ayrıntılı Opti günlüğünde 526/809/956/1078/1200/1322/1444 girdilerinde yedi `resource_deadlock_would_occur` mesajı görünür; mesajlar zaman sınırlamasına tabidir. `apiAccepted=0` native hata kodu değil, çağrının başarıyla dönmediğini belirten boolean alandır. Sonraki output reddi kayıtları ayrıca exception sayılmaz.

Aynı oturumun 21 XeFG penceresinde toplam 1996 Present'in tamamı unprepared/unmatched; generated, SDK error, TryActivate ve InternalPresent busy sayaçları sıfırdır. Daniel hatası için XeFG'nin başarılı üretimi veya iç sunum hatası önkoşul değildir.

Public AMDNR kaynağındaki eşleşmeyen submission callback'ini mutex almadan eleme deseni yerel Daniel kodunda zaten vardır. Yerel backend mutex'i recursive'dir. Carrier'ın bilinen CopyTextureRegion/renk ResourceBarrier/QI çağrılarından tekrar blocking frameMutex/Run girişine giden somut yerel çağrı kenarı bulunmadı. Başka bir mutex'i varsayımla recursive yapmak veya public upstream analoğunu yeni bir host düzeltmesi diye sunmak için kanıt yoktur.

Exact NeuralHub host `v0.10.0-pre.1`, 15.724.544 bayt, SHA-256 `2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89` olarak mevcut host sözleşmesine bağlandı. Hostta PDB/CodeView/COFF sembolleri yoktur. Hata tablosundaki index 5 → numeric 36 → `std::system_error` throw yolu doğrulandı; kullanıcının kaydında code 36 ölçülmüş değildir. Birden çok iç mutex aynı yolu kullanabilir. Carrier export adresi aynı kalsa da kod girişine hook takılabildiğinden yalnız Dispatch pointer'ının modülü throw sahibini belirlemez.

Mevcut 1.03 `capture-stability103.ps1` PresentMon, log ekleri, GPU envanteri ve Windows 4101/1001 olaylarını toplar; first-chance throw adresi/thread/stack yakalamaz. Yeni paketi çalıştırmış gibi veri üretilemez. Sonradan alınan `daniel-mfg.log`, 28.584 bayt ve SHA-256 `8d1c4029d2872dd4c94c9a39caeb6f61ce81042141f2994033f0ba45808c1a04` olarak incelendi. 641 öz sınama başarılıdır; gözlenen iki oturumda model hazırlığı/yeniden oluşturma döngüsü sürerken NR dispatch/job/frame sayaçları sıfırdır. Eşleşen host fixture'ının ilk model hazırlığında gfx12 için erken native queue gönderimi bulunup eski yerel gönderim kilidine koşullu olarak bağlandı. Aynı/farklı kuyruk ve vendor proxy üzerinden gerçek üretim gövdelerini kullanan üç geri giriş testi güncel kaynakta geçti. Bu statik yol kullanıcının gerçek throw adresini veya çağrı yığınını kanıtlamaz; yeni adayda ilk başarılı NR çıktısı henüz gözlenmemiştir.

### Tarihsel kısa Space Marine Mochizuki oturumu

Build başlangıcı `22:36:23.420`, son ağırlık yükleme satırı `22:36:25.534`, `ExitProcess` kaydı `22:36:32.781`'dir. Gözlem penceresi build başlangıcından 9.361 saniye, son upload satırından 7.247 saniyedir. Bu kayıt ilk 30 saniyelik fence zaman aşımına ulaşmaz. Son yazılan log, sonraki loglanmayan işlemler arasından kesin bekleme yerini belirlemez.

Bu kısa eski kesitte hazır runtime veya model çıktısı görülmez; açık bir ACO derleyici/layout hatası da yoktur. Oturumun bitme nedeni bu kesitten belirlenemez. Sonraki üç oturum hazır olmayı ve çalışan NR girdilerini gösterdiği için bu eski kesit güncel ana engel sayılmaz. Timeout kaynak ömrü düzeltmesi bu kısa oturumun nedeni olarak sunulmaz.

Kullanıcının `CC_SILVER_AARDWOLD_OPTIMIZED`, 2560×1440, tek gerçek pass, Fast Strength=2 ve Reset Warm-up=0 seçimi korunur. Base FP8 için sınırlı native compiler retry optimized modeli değiştirmez. INI ve özel modeller değiştirilmez; kalite, çözünürlük ve pass sayısı düşürülmez.

## Teslim kararı

Daniel istisnasının kesin nedeni ve XeMFG açılınca yaşanan ağır sunum hızı kaybının fiziksel olarak giderilmesi açık kalır. Mochi'nin hazır çalışması yeni günlüklerle doğrulanmıştır. XeFG'deki belirli yerel kusurların CPU testlerinde giderilmesi bütün fiziksel hataların giderildiği anlamına gelmez. Fiziksel 1.04 kabul matrisi **102 NOT_RUN, 14 UNMEASURED, NO_GO** durumundadır. Yerel test başarısı bu statüyü değiştirmez.

Önceki geliştirme kaynak kaydındaki `release_channel=development` ve `delivery_blocked=true` alanları o aşamanın tarihçesidir. Kullanıcının yeni talebi bu adayın teslimine izin verir. Güncel teslim `release_channel=candidate`, `stable_release_accepted=false` ve fiziksel kabul `NO_GO` bilgileriyle kaydedilir. Kaynak koruma, derleme, kurucu doğrulaması ve kullanıcıya aday teslimi ayrı kayıtlardır; hiçbiri tek başına fiziksel FPS veya NR başarısı sayılmaz.
