# HF6 işlem kanıtı

Çekirdek ilk kez `getGpuInfo` içinde dosya açmayı dener. Normal konum çekirdek DLL'inin yanındaki `Tani`, ikinci konum `%TEMP%\Lemmylevni-Tani` dizinidir. Dosya adı `Lemmylevni-PID-süreçDoğumu-yakalama.lmvd` biçimindedir. Süreç doğumu Windows FILETIME değeridir. Yakalama kimliği bu süreçteki tek haritanın başlangıç QPC değeridir. Menü açılamadığında dosya doğrudan kopyalanabilir. Çevrimdışı çözüm için Python 3, betik ve yanındaki sürümlü JSON sözlüğü yeterlidir.

```sh
python tools/read-fault-evidence.py yakalama.lmvd --out tani
python tools/read-fault-evidence.py yakalama.lmvd --bridge-log dxgi-x86.log --out tani
```

`SONUC.txt` özeti, `Rapor.json` kimliği, kapsamı, açık girişleri, saklanan dönüşleri, olayları, hataları ve köprü gözlemlerini içerir. Çözücü tanınmayan veya kesilmiş başlıkta hata kodu 2 döndürür ve reddetme nedenini yazar. Bozuk ya da sözlükte bulunmayan tek yuva, `coverage.unreadable` altında görünür. Diğer geçerli yuvalar okunabilir.

## Kanıtın anlamı

- Açık giriş, belirli iş parçacığında çağrıya girildiğini ve yayımlanmış bir dönüş bulunmadığını gösterir. CPU veya GPU kilitlenmesi, sürücü hatası ve kapalı SDK'nın iç nedeni bu gözlemden belirlenemez.
- Açıkça kaydedilmiş sonuç alanı yalnızca çağrı yerindeki gerçek API dönüşünü taşır. HRESULT için başarı yüklemi `SUCCEEDED(hr)` olabilir. `WAIT_TIMEOUT`, `WAIT_FAILED` ve `GetLastError()` ayrı verilerdir. `Deferred` beklenen ertelemeyi taşır. İlk fırsat istisnası veya döküm alınması tek başına ölüm kanıtı vermez.
- Son başarılı dönüş ve gerçek hazırlama/gönderim/tamamlama kilometre taşları ayrı türlerdir. Başarılı kayıt, görüntünün doğru olduğunu veya GPU'nun çalışmayı bitirdiğini göstermez. 50 ms ve üzerindeki dönüşler CPU QPC farkıyla seyrek geçmişe eklenir. Olağan kısa başarılar yalnızca yeniden kullanılabilir canlı yuvalarda kalır.
- Hata havuzu, bilinen alan maskesi ve bilinen **bütün değerleri** eşit olan kimlik için saklanan ilk gözlemi tutar. Boş kimlik ayrı çağrı kimliği kullanır. Bilinmeyen alan başka bir değere eşlenmez. Sonraki erteleme önceki hatanın sonucunu değiştirmez. Çok yazarlı sıralama nedensel ilk hata sırası değildir. Kayıp ve havuz doluluğu ilk gözlem iddiasını sınırlar.
- Bir dosyanın kopyasının bütün yuvaları aynı anda örneklediği bilinmez. Her yuva doğrulanır. Birbirini izleyen işlem gözlemleri farklı anlara ait olabilir. Süreç kapatıldıktan sonra kopyalama yeni yazımları ortadan kaldırır. CLI bu durumu yalnızca dosya baytlarından ispatlayamaz.
- Köprüde aynı IPC satırında süreç PID'si (`hostPid`), doğumu (`hostBirth`), oturum, nesil ve kare bulunmalıdır. Verilen kaynak revizyonu da uyuşmalıdır. Eski HF2 satırları süreç doğumu ve PID içermediğinde yalnızca kısmi eşleşme sayılır. Yakındaki PID satırı, zaman yakınlığı, `host termination requested` ve `terminal=0` başarılı öldürme kanıtı değildir. Yerel sert süre aşımı, kabul edilen sonlandırma isteği ve gözlenen süreç çıkışı ayrı sonuçlardır. SDK iç nedeni bilinmiyor. Yinelenmiş alanlı satır kendi satır numarasıyla geçersiz girdi sayılır. Başka bir satırdaki tam kimlikli gözlem ayrıca doğrulanabilir.
- İşçi başlamadan önceki çağrılar, kayıp yuvalar ve SDK ikilisinin görülmeyen iç adımları bilinmiyor. Windows dosya önbelleği süreç öldürülünce yayımlanmış bankayı koruyabilir. Güç kesilmesine, disk hatasına veya işletim sistemi sayfa gecikmesine karşı süre veya kalıcılık garantisi yoktur. Veriler yereldir.

## Kayıt ekleme

`FaultEvidenceSites.def` dosyasına daha önce kullanılmamış bir kimlik, kalıcı ad, bileşen, göreli kaynak yolu ve işlem eklenir. Mevcut satırın anlamını değiştirmeden `python tools/read-fault-evidence.py --sync-sites` çalıştırılır. Çözücü ile eşlik eden JSON birlikte dağıtılır. Biçimin değişmesi yeni sürüm okuyucusu ve eski yakalamaların geriye uyumluluk testini gerektirir. Kaynağın tam derleme revizyonu veya `unknown` her dosyanın başlığındadır.

```cpp
namespace FE = Lemmylevni::Diagnostics::FaultEvidence;
FE::Correlation identity{};
identity.valid = FE::Correlation::RequestGeneration;
identity.requestGeneration = request.generation;
FE::Details entry{};
entry.valid = FE::Details::Expected;
entry.expected = expectedValue;
FE::Scope scope(site, FE::EvidenceClass::ExternalSdk, identity, entry);
const HRESULT hr = originalCall();
scope.Returned(FE::ResultDomain::HResult, static_cast<uint32_t>(hr), SUCCEEDED(hr));
return hr;
```

İşçi oluşturulurken bilinen kimliği değer olarak kopyalayın. Bir alanın sıfır olması geçerli değeri temsil edebilir. Geçerlilik bitini yalnızca gözlenen alan için ayarlayın. Nesne etiketi süreç ve sahip nesliyle sınırlıdır. `Finish` son ayrıntılardaki geçerli alanları girişteki alanlarla birleştirir. Kapsam açık sonuç olmadan kapanırsa normal yıkım `NoResult`, istisna ile yığın çözülmesi `Unwound` üretir. Kayda almak için yeni bir GPU/SDK çağrısı, sorgu, bekleme veya dosya yazımı yapılmaz.

## Sürüm 1 yerleşimi

Tüm sayılar little-endian. Saklama sözcüğü her desteklenen mimaride kilitsiz 32 bit atomiktir. 64 bit değer düşük, sonra yüksek sözcükle yazılır. Kesin alan ve bit sıraları `tools/fault-evidence-schema-v1.json` içindedir.

| Ofset (bayt) | İçerik |
| ---: | --- |
| 0 | Hazır işareti, `0x44564d4c` |
| 4 | 61 sözcüklü değişmez başlık. Son sözcük sağlama toplamı |
| 248 | Sıra sayacı, kayıp bayrakları, düşürülenler, üzerine yazılan geçmiş, ilk-hata yazıcı sahipliği |
| 268 | 64 canlı yuva |
| 28940 | 64 canlı çağrının yazma sahipliği |
| 29196 | 256 seyrek geçmiş yuvası |
| 143884 | 16 saklanan ilk hata yuvası |
| 151052 | Seyrek geçmiş sıra sayacı |
| 151056 | 256 geçmiş yuvasının son rezervasyon numarası |
| 152080 | Dosya sonu |

Her yuva 448 bayttır. Yazıcı, yayımlanan etiket, yuva kimlik tuzu ve yayın doğrulama sözcüğü ilk dört sözcüktür. 54 sözcüklü bankalar yuva içinde 16 ve 232. baytlarda başlar. Kayıt sözcüğü 52 bayrakları, 53 sağlama toplamını taşır. Her iki yayın sözcüğü eşleşmelidir. Uyuşmazlıkta çözücü yuvayı açık, dönmüş veya boş diye sınıflandırmaz. Eski 148048 baytlık yayımlanmamış prototip reddedilir. Etiket `(invocation << 1) | bank` değeridir. Sıfır henüz kayıt olmadığını gösterir. Sağlama toplamı, 32 bit sözcükler üzerinde `h = (h XOR word) * 16777619 mod 2^32` ile hesaplanır. Başlangıç `2166136261 XOR salt` değeridir. Başlık tuzu sıfırdır. Kayıt tuzu başlık toplamı ile bire dayalı fiziksel yuva sırasının XOR'udur. Sağlama toplamı bozulmayı tanımaya yardım eder. Kimlik doğrulaması sağlamaz.

Canlı yuva girişte ayrılır, eşleşen tam çağrı numarasıyla kapanır. Eski veya çift End yeni çağrıyı kapatamaz. Yazıcı önce kullanılmayan bankayı doldurur, sonra doğrulama sözcüğünü ve son olarak yayın etiketini atomik olarak yazar. Önceki banka bu sürede okunabilir. Okuyucu en çok üç deneme yapar. Kesilmiş bir yazımın yerinde önceki geçerli kayıt ve eksik güncelleme işareti bulunabilir. End kapanış sahipliğini almışsa, yuva yazıcısını henüz almadan kesildiğinde de eski Running bankası eksik olarak gösterilir. Sonuç bilinmiyor. Boş canlı yuvada kapanış biti geçersizdir. Bilet için en çok sekiz CAS, sayaç için üç CAS, canlı yuva için 64 aday, hata için 16 aday denenir. Geçmiş yazıcısı tek adaya sahiptir. Sıra numarası `0x7fffffff` sınırını aşınca yeniden kullanılmaz. Seyrek geçmişin kendi rezervasyon numarası vardır. Geciken yazıcı daha yeni rezervasyonu ezemez.

| Kayıp biti | Anlamı |
| ---: | --- |
| 1 | Canlı yuva bulunamadı |
| 2 | Geçmiş yazıcısı çakıştı veya rezervasyon eskidi |
| 4 | Hata havuzu dolu |
| 8 | Aynı anda başka hata saklanıyordu |
| 16 | Bilet tükendi veya sınırlı sayıdaki CAS denemesi sonuçsuz kaldı |
| 32 | Eski veya yinelenmiş End |
| 64 | Tutarsız kayıt veya kullanılamayan saat/iş parçacığı |
| 128 | En az bir sayı artırımı sınıra veya çekişmeye takıldı. Sayaçlar alt sınırdır |

`ReadSnapshot` için rapor işçisi büyük `Snapshot` nesnesini öbekte ayırır. Hazır olmayan, durdurulmuş veya arızalı kayıtçı false döndürür. `Availability`, `CapturePath` ve `RetentionIncomplete` raporlama tarafında okunur. Yol boşsa başarılı bir yerel yakalama bilinmiyor. Kayıtçı yükleyici kilidinde beklemez. Stop yeni kabulü kapatır. Önceden başlamış tekil bir yazıcı bitirebilir. Paylaşılmış görünüm süreç ömründe kalır. Sadece bu görünüm sınırları içindeki `EXCEPTION_IN_PAGE_ERROR` kaydı kapatır.

Kayıt bayrağı 1, geçmişteki Failure/LongReturn olayının gerçek End kopyası olduğunu ve parent alanının kaynak çağrıyı verdiğini belirtir. Olağan bir alt çağrının parent alanı üst çağrının döndüğünü göstermez. Bayrak 2, End gözlenirken geçerli dönüş zamanı alınamadığını gösterir. Bu durumda returned sıfırdır, özgün sonuç ve ham değer saklanır, yuva serbest kalır. Zamanı bilinmeyen dönüş, en son zamanlanmış dönüş seçimine katılmaz. Çözücü ve yerel anlık görüntü, aynı çağrının girişini ve doğrulanmış dönüşünü birlikte gördüğünde önceki açık gözlemi ayrı işaretler. Başarılı LongReturn, canlı yuva yeniden kullanılmış olsa bile dönüş kanıtıdır. Özette çağrı numarası özgün kapsama, olay numarası seyrek geçmiş kaydına aittir.

Bakım dizin başına en çok 256 aday adı inceler. 257. aday mevcutsa ilk bölümde kendisinden daha yeni en az 16 doğrulanmış kapalı dosya bulunan eski adaylar temizlenebilir. Taranmayan bölüm için bakım eksikliği bildirilir. Uygunluğu, ürün başlığı, kaynak kimliği, gerçek dosya boyutu, yuva toplamları, özgün dosya adı ve süreç doğumu doğrulanan bitmiş yakalamalardan en yeni 16'sını tutar. Canlı, PID'si başka sürece geçmiş, sınıflandırılamayan, erişilemeyen, yeniden ayrıştırma noktası olan veya biçimi yabancı dosyalar silinmez. Silmeden önce aynı dosya tanıtıcısı üzerinde tekrar doğrulanır. Tamamlanamayan bakım rapora yansır.

## Gelecek sürüm geçidi

`python3 -B tests/test_fault_evidence_hf6.py --out <dizin>` gerçek üretim kayıt kodunu, eşzamanlı yazıcıları, kilitlenmiş girişin korunmasını, sıra ve yuva tükenmesini, yanlış kimlikleri, bozuk biçimi ve yazım sırasında SIGKILL alan Linux çocuğunun dosyasını sınar. Ham kayıtlar ve komutlar çıktı dizininde tutulur.

Windows x64 geliştirici komut ortamında `tests/fault_evidence/windows.ps1` doğrudan çekirdek kayıtçısını, LastError korumasını, erken durdurmayı, iki konumun da erişilememesini, süreç doğumunu, ACL ile erişim reddini, salt okunur tanıtıcıdan eşleme isteyen gerçek Win32 çağrısının reddini ve SEH içinden MappingFault geçişini sınar. Ayrıca 257 bitmiş yakalama arasındaki seçimi, silmeden hemen önce değişen dosyanın korunmasını ve End banka yazımı sırasında bir Windows çocuğunun sonlandırılmasını sınar. Hedef fikstürün SEH deneyi işletim sistemine yazılımsal in-page istisnası yükseltir. Fiziksel disk arızası üretmez. Ayrı x86 ve x64 başlık tüketicileri çekirdek nesnesi olmadan bağlanmalıdır. Çapraz derleme, Linux süreç sonlandırması ve fiziksel Windows çalıştırması ayrı kanıtlardır.

## HF6 üretim kayıtlarını okuma

| Kayıt | Doğrudan gözlenen bilgi |
|---|---|
| OriginalPresent | Orijinal DXGI çağrısının giriş ve dönüşü. 320 baytlık v1 günlükte ayrıntı sözcüğü `0x53000000 \| yol \| (Present1 << 2) \| (SDK işlemi << 3)`. Yol 1 normal, 2 genel iletim, 3 iç içe iletim, 0 bilinmeyen. Başarısızlık HRESULT'un işaretli 32 bit değerine göre belirlenir. |
| F5Worker ve F5Adopt | İşçinin başladığı, hazırlığı bitirdiği ve eski ya da aynı cihaz için adayın gerçekten alındığı ayrı olaylardır. Kayıttaki kaynak ve render sayacı iş sıraya konurken kopyalanır. İşçi shader derlemesini, gömülü bytecode aramasını ve PSO oluşturmayı ayrı ayrı ölçer. |
| MochiPrepareModel, MochiPrepareFrame ve MochiEnqueue | Sonuç alanı 10 LMXXF'dir. Önceki 0–9 değerleri korunur. 32 bit ham kod API'den gelir. Model hazırlığında `detail` gerçek flags, `observed` çağrıya geçen pass sayısıdır. Kare reddinde gerçek Mochi UNAVAILABLE ertelenmiş sonuçtur. |
| MochiCompletion | Runtime session, frame, tamamlanma sırası, model ve ayar nesli sırasıyla role, phase, detail, observed ve expected alanlarındadır. Job runtime işidir. Host bilgisi yalnız beş kimliği de eşleşen hazırlanmış kayıttan gelir. Eşleşme yoksa yalnız runtime makbuzu okunur. |
| DanielDemandDelivery, DanielSubmitted ve DanielCompleted | İlki grup revizyonu için modun ayar dosyası teslimidir. Hostun dosyayı tüketip tüketmediği bilinmiyor. Diğer ikisi eşleşen listenin CPU gönderimi ve gerçek fence'in ilgili hedefi kapsamasıyla ayrılır. |
| GuideExportDecision | `detail` üretimin seçtiği FrameLifecycle::Rejection, `phase` GuideExportResult değeridir. FrameMismatch birden fazla nedenle dönebilir. Aynı kaynak, sahip nesli ve kararda ilk örnek ve her 64. tekrar tutulur. Bir örneğin yokluğu geçerli girdi kanıtı vermez. |
| FirstChance ve DumpWrite | İlki filtrelenmiş ilk şans kodudur. Ayrı DumpWrite sonucu döküm yazma çağrısını belirtir. Oyunun sonradan kapanıp kapanmadığı bu iki kayıttan bilinmiyor. |

Menü raporunda `gunlukler/olay-kaydi.json` isteği işleyen iş parçacığında alınır. Dosya yolu kişisel bölümler maskelenerek gösterilir. JSON aynı anda alınmış küresel görüntü sunmaz. `open` okunan anda dönüşü görülmeyen girişleri, `uncertain_running` önceki sağlam banka eşlik eden eksik yazımları içerir. `superseded` daha sonra doğrulanmış dönüşle uzlaştırılan gözlemdir. `end_origin` yalnız EndCopy bayrağı taşıyan gerçek dönüş kopyasında bulunur. Tam kimlik eşleşmesi olmayan ilk hatayı bir isteğe bağlamak mümkün değildir.

Odaklı entegrasyon testi `python3 -B tests/test_fault_evidence_integration_hf6.py --out ÇIKTI` komutuyla çalışır. Kaynak geçmişindeki sayısal kimlikler bağımsız bir beklenti listesiyle denetlenir. Değişmeyen çalışma zamanı dosyasında SDK içi çağrıların gözlenmemiş kısmı bilinmiyor.

FlowBytecode ve FlowCreatePipeline için role değerleri Luma 1, Down 2, Match 3, Median 4, Smooth 5, Visualise 6, Global 7 ve CameraModel 8 şeklindedir. SDR, scRGB ve PQ luma varyantları 17, 18 ve 19 kullanır. TrustBytecode ve TrustCreatePipeline için DepthProxy 1, ClearCounter 2, Trust 3, CopyFlow 4, GuideDepth 5, GuideMotion 6 ve Uncover 7 değerini taşır. İsteğe bağlı güven ve pozlama PSO'ları 8 ve 9 kullanır. F5 kaynak/heap rolü istatistik readback 1, istatistik UAV 2, temizleme heap'i 3, kopya heap'i 4, kesim readback'i 5 şeklindedir. Bu roller bir adres veya derleyici tahmini gerektirmeden çağrının amacını gösterir.

### Bekleme ve ret kayıtları

- Süreli snapshot beklemesinde kalan süre HostProgress SnapshotEventWait girişinden sonra, gerçek Win32 çağrısının hemen önünde ölçülür. Bloklanan çağrıda açık kalan kayıt bu kapsama aittir. SnapshotWait ancak gerçek bekleme döndüğünde ham Win32Wait sonucunu ve gerekiyorsa anlık LastError değerini taşır. Bütçe tükenmişse bu sonuç üretilmez. Önceki olayın sıfır süreli yoklaması kendi kayıtlı hedefini kullanır.
- MochiDirectEnqueue, doğrudan liste thunk'ının bekleyen işten aldığı kimlikle gerçek LMXXF çağrısını kapsar. DanielFileCreate yalnız geçici ayar dosyasının CREATE_NEW işlemindeki terminal Win32 hatasını taşır.
- GuideProofDecision için önceki seri bilinmiyorsa beklenen değer yoktur. GuideExportDecision nesil reddinde karşılaştırılan session veya swapchain nesillerini, ResourceStale ve DescriptorStale durumlarında kaynak veya tanımlayıcı nesillerini taşır. Bağımsız post snapshot sağlık okumasının beklenen fence hedefi yoktur.
- DanielReceipt, DanielPresentReceipt, DanielPreSrReceipt ve PreSrSubmitDecision için detail, ReceiptCheck değeridir. Sırasıyla 1–14 Observe sonucu, modül, cookie, bağlam, liste, kuyruk, çağıran, genişlik, yükseklik, son sonuç, kopya, kimlik, RecordedOutput ve SubmittedOutput koşullarıdır. 16–21 istek türü, istek nesli, oturum ve sahip epoch'u, drain ve havuz kabulüdür. RecordedOutput, SubmittedOutput ve havuz kabulü toplu mantıksal sonuçlardır.
- Seyrek kararlar her thread ve site için ayrı sayılır. Kaynak veya karar değişince ya da 64. tekrarda DecisionSamples bir önceki grupta bastırılmış gerçek tekrar sayısını taşır. JSON alanı `suppressed_repeats`, ham detayda `observed`; `role` örneklenen site, `detail` ret türü, `phase` aşamadır. Son grubun henüz yayımlanmamış tekrarları anlık görüntüde yer almayabilir.

## HF6 yerel dosya denetimi

`1.1 base-r5-hf6` ürün sürümü `1,1,0,6`, upstream dosya sürümü `10,0,0,1` kullanır. HF4 Mochizuki çalışma zamanının SHA-256 değeri `2126769905d75623e48ff7f77bae0f5c59c64743bd4aec021486855fe6e88154`.

`NrAssetWorker` (105) yerel doğrulama ve dosya üstverisi işlerinin istek neslini ve biletini kaydeder. Tam dosya kontrolü, dosyaların inceleme anındaki durumunu gösterir. `DanielAssetProbe` ve dosya işlemlerinin sonuçları aynı işin bağlamını taşır. Başarılı model hazırlama bildirimi, çalışma zamanına gerçekten gönderilen bayraklar ve geçiş sayısıyla değerlendirilir.

Gelecek sürümlerde CI, sabit sözlük ve çözümleyici uyumluluğunu, arıza enjeksiyonunu, engellenmiş denetim sırasında gerçek menünün yanıt vermesini, eski biletin reddini ve gerçek hazırlama çağrısının hazır model anahtarıyla eşleşmesini sınar.

## HF7 kayıtlarını okuma

LMVD v1 dosyası 152080 bayttır. İlk 107 site kimliği eski anlamını korur. İki çözücü de mevcut kanıtı gösterir. HF6 dosyasında `Failed` yazan çağrı HF7 ile okunduğunda da `Failed` görünür.

- **Daniel dosyaları.** Site 108 süreç bağlamasını kaydeder. Dosya oluşturma, yazma, flush, değiştirme ve doğrulama kayıtlarında geçerli `role=1` oturumun global `store/settings.ini` dosyası, `role=2` oyun `neuralhub.ini` dosyasıdır. Geçerli `object`, son hedef yolunun sondaki NUL hariç, değiştirilmemiş UTF-16LE baytları üzerinden hesaplanan FNV-1a-64 parmak izidir. Tam yollar normal günlükte bulunur. Başarısız BOOL ve yardımcı Win32 kodu ayrı okunur. Kod 5 `ERROR_ACCESS_DENIED`, kod 32 `ERROR_SHARING_VIOLATION` anlamına gelir. Eski kayıtta hedef alanları yoksa iki INI'den hangisine yazıldığı bilinmiyor.
- **Daniel hazırlığı.** Site 109 alt kapsamının `phase` değerleri sırasıyla 1 emeklilik, 2 taşıyıcı, 3 bağlam, 4 çıktı, 5 staging, 6 dönüşüm, 7 Fast kaynaklarıdır. Aşama 4–7'de geçerli `observed` sıfır tabanlı slottur. Geçerli `role` yapısal ret nedenidir. Kod alanı çağrının gerçek türünü taşır. `None 0` olayında SDK sonucu yoktur. Site 110 son girilmiş aşamayı, varsa slotu ve `detail=1` için standart C++ istisnasını, `detail=2` için diğer C++ istisnasını bildirir. İşçinin başarısız veya ertelenmiş kapanışı son aşamanın ayrıntılarını taşıyabilir. Birinci slot tamamlanırsa sonraki slotun hatasıyla birlikte çalışan kapasite kaydı da görülebilir.
- **Present kilidi.** Site 111 `FgLockHeld` ancak o çağrı gerçekten sahiplik aldığında açılır. `object` mutex kimliği, `role` işlem etiketi, `thread` sahibi gösterir. Dışarıdan ödünç alınan sahiplik ikinci kapsam açmaz. `Returned` zaman damgası OS mutex bırakma çağrısının hemen öncesindeki noktadır. İki işlem arasında uygulama işi yoktur. Bir kapsamın kapanışı iş parçacığının çıkışını kanıtlamaz.
- **Mochizuki beklemesi.** Arka plan model hazırlığında `prepareModel` ham 4 döndürürse aynı işçi bir sonraki runtime çağrısından önce `GetLastError` ile o çağrının TLS metnini alır. Bu tek amaçlı sorgu GPU beklemesi veya ek GPU sorgusu yapmaz. Sabit HF4 runtime'ındaki ilk ağ derlemesi, dolu derleme yuvası, Fast ağ/kaynak beklemesi veya önceki modelin bekleyen geçişe uymaması için tam ileti doğrulanırsa çağrı ve ilgili işçi gözlemi `Deferred` olur. Bilinmeyen, eksik, kesilmiş veya alınamayan neden ile gerçek biçim/tahsis hatası `Failed` kalır. Ham 4, modelin hazır olmaması ve mevcut 100 ms yeniden deneme davranışı korunur.
- **Saklama.** 64 canlı yuva, 256 halkalı geçmiş yuvası ve 16 ilk hata yuvası vardır. Aynı tam bilinen anahtarın saklanan ilk hatası değişmez. Özet ayrıca diğer saklanan hataları ve C++ istisnasıyla kapanan kapsamları (`Unwound`) gösterir. Geçmişe kopyalanan kapanışın `parent` alanı özgün çağrıdır. Aynı çağrının kopyası iki kez sayılmaz. Farklı çağrılar aynı hatayı üretse de ayrı kalır. Kayıp sayaçları ile üzerine yazılan geçmiş toplamı raporda yer alır. On altı farklı gerçek hata anahtarı havuzu doldurabilir. Köprü kimlik doğrulaması kendi kurallarına bağlıdır.
