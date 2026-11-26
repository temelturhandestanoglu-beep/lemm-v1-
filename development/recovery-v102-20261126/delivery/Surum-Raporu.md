# Lemmylevni 1.02 — Sürüm ve doğrulama raporu

**Tarih:** 26 Kasım 2026  
**Sürüm amacı:** Kare kimliği, GPU kaynak ömrü, host iletişimi ve hata tanısını güçlendiren stabilite düzeltmeleri.

**Teslim durumu:** Tam NR dahil 1.02 paketi oluşturuldu. Aynı temiz kaynak kaydından yedi Windows bileşeni derlendi; 43 iş akışı grubu, 34 kurucu vakası ve x64/x86 yükseltme, geri alma ve ayar koruma kapıları geçti. ZIP içeriği bağımsız denetleyiciyle doğrulandı. Fiziksel Windows/oyun/GPU kabulü bu teslimin çalıştırılmış kapsamına dahil değildir.

## 1. Bu sürümde ne değişti?

1.02, Streamline/XeFG girdilerini ait oldukları kareyle eşleştirir; Daniel NR hatasında hangi işlemin gerçekten çağrıldığını ve nerede kesildiğini kaydeder; x86 host iletişiminde oyun sırasında biriken beklemeyi sınırlar. Güvenli biçimde tamamlandığı kanıtlanmamış paylaşılan kaynakları yeniden kullanmaz. Riskli canlı FG sağlayıcı değişimini sonraki açılışa bırakır. F5'te geçici yerel güven düşüşünün bütün FG geçmişini tekrar tekrar sıfırlamasını önler. [K1–K5]

Model, kalite, render çözünürlüğü, geçiş sayısı, Reset Warm-up ve seçilmiş Fast ayarları bu düzeltmeler için azaltılmadı. Kaynak sözleşmesi doğrulanamayan karelerde gerçek görüntüye dönülür. Bu davranış, bozuk veya eski girdilerle üretilmiş kareyi kabul etmekten kaçınmak içindir; FPS artışı ölçümü değildir. F5 deneysel olarak kalır. [K1, K5]

## 2. Başlangıç noktası: eski 0.7 ile gerçek 1.0 ayrımı

30 Ekim 2026 tarihli 0.7 aktarım notu, önceki kararları ve projenin geçmişini anlamak için kullanıldı. Yeni çalışmanın kod tabanı, 26 Kasım'da teslim edilmiş gerçek **1.0** kaynağıdır: `caadef6a691b1e7758b3612127760f76db24d363`. Ekteki **Lemmylevni-1.0-Stabilite-Arastirmasi.docx**, erişilebilir güncel Notion hafızası, aktarım notları ve önceki oyun günlüklerinin analizleri bu kaynakla karşılaştırıldı. Eski sürüm numaraları veya aktarım notundaki ayar örnekleri güncel tercihin üstüne yazılmadı. [K1, K10]

Karşılaştırmanın ana sonucu, sorunların yalnızca ayar veya model seçimiyle açıklanamadığıydı. Rapordaki kare kimliği, kaynak ömrü, sunum sahipliği ve hata sonrası güvenli ilerleme başlıkları mevcut kodda somut karşılık buluyordu. Kaynak zaten `SlFrameTable`, `RecordingBook`, XeFG kabul slotları, `SourceStamp`, `NrFrameReceipt` ve gönderim/fence sahipliği içeriyordu. Düzeltmeler bu sözleşmeleri kullanan gerçek tüketici yollarına uygulandı. Ayrı bir küresel kare tablosu eklenmedi. [K1–K5]

Önceki günlüklerdeki `apiResult=0`, tek başına Daniel API çağrısının başarılı olduğu anlamına gelmiyordu: alan, çağrı yapılmadan önce de sıfır olabiliyordu. `apiAccepted=false` ile birlikte görülen bu kayıt, gerçek hata aşamasını belirlemeye yetmiyordu. Yeni tanı bunun ayrımını yapar; eski oyun oturumunun bilinmeyen HRESULT değerini sonradan üretmez. Streamline'daki eksik kesin kayıt ve F5 güven kaynaklı reset gözlemleri de yeni testlerin hedefini belirledi; fiziksel oyunda bütün belirtilerin çözüldüğü sonucu olarak kullanılmadı. [K1–K3, K5]

### Kaynak kimliği

Tablo, teslimdeki `controls/source-build-spec-v102.json` dosyasının `previous_product` ve `product` alanlarıyla eşleşir. Aynı dosyanın daha eski arşiv başlangıcını gösteren `base` alanı, bu sürümün karşılaştırıldığı 1.0 ürün kaynağı değildir. [K10]

| Kimlik | Önceki teslim: 1.0 | Yeni teslim: 1.02 |
|---|---|---|
| Git commit | `caadef6a691b1e7758b3612127760f76db24d363` | `11e61de0e013d894f4ff7e43965a00a2bd48b2df` |
| Git tree | `636e511f7ed071f789bfbf7324652143b2944f0d` | `d8719bb7e3c48ef01113f8f797af9cf32abc675f` |
| Kanonik kaynak manifesti SHA-256 | `37f61ea008aaff0a9a5fe79b7c4fa32707cab3d0fe067a22a0efd46d84fbeb00` | `35dd9f65d154e47480050dd92c48568d319269ecf173615b107a63b39a2c1231` |
| Git tarafından izlenen dosya | 9.420 | `9.454` |
| Kaynak dosyalarının toplam içerik boyutu | 492.674.550 bayt | `492.876.044` |
| Erişilebilir commit | 267; sığ geçmiş değil | `270`; `sığ geçmiş değil` |

Bu satırlar kaynak kimliğidir. Kurulum paketindeki dosya sayısını, DLL sayısını veya derleme başarısını ifade etmez.

## 3. Streamline ve XeFG için kesin kare ve kaynak ömrü

Yeni N+1 karesi açıldığında, hâlâ geçerli N karesine ait sabit ve kaynakların yalnızca “en son kare” üzerinden aranması yanlış eşleşmeye veya gereksiz reddetmeye yol açabiliyordu. Kayıt artık token, viewport, kaynak dönemi ve yerel seri kimliğiyle bulunur. Geçerli N girdisi kendi slotunda kalır; N'yi tekrar görmek yeni bir seri veya SDK slotu üretmez. PCL marker'ı da aynı kesin kaydı seçmek zorundadır. [K2]

Bu genişleme eski veriyi sınırsızca kabul etmez. Yabancı viewport, eski kaynak dönemi, tüketilmiş token, geri giden kimlik, halka dışına çıkmış kayıt, çelişen kaynak ve kanıtlanmamış queue/gönderim ilişkisi reddedilir. Eksik sabitler varsayımla doldurulmaz. Ret nedeni token/PCL/viewport/dönem/seri bilgisiyle sınırlı sıklıkta kaydedilir. [K2]

Kaynak ömrü gerçek Present sınırına bağlandı. `UNTIL_PRESENT` kaynağı, onu tüketen gerçek sunumdan sonra sonraki kare için geçerli sayılamaz. İleride kullanılabilecek sabitlerin korunması, eski dokuların ömrünü uzatmaz. SDK yolunun atlandığı fakat oyunun gerçek Present'inin ilerlediği durumda da ilgili kare metadata'sı tüketilmiş sayılır. Modern Streamline yolu, eski dispatch saatini değiştirerek sahte kare atlama tanısı üretmez. [K2]

Bağımsız sınır incelemesinde **34/34** vaka geçti. Bu, gerçek üretim kodunun kontrollü sınırlarla sınanmasıdır; bütün vendor FG Present zincirinin fiziksel GPU'da çalıştırıldığı anlamına gelmez. [K2]

## 4. Daniel NR hatasını doğru aşamada göstermek

Daniel dispatch kaydı üç durumu ayırır: **çağrılmadı**, **çağrıya girildi**, **çağrı normal döndü**. Sayısal API sonucu yalnızca çağrı gerçekten normal döndüğünde geçerlidir. Böylece renk dönüşümü, kaynak ayırma veya bağlama aşamasında oluşan hata, başarılı dispatch görüntüsü vermez. [K3]

Kayıt; hazırlık, önceki fence, taşıyıcı/doğrulama, queue ve bağlam, çıktı/staging, renk dönüşümü, guide bağlama, bariyer, dispatch, çıktı gözlemi ve geri yükleme aşamalarını ayırır. Gerçek HRESULT, başarısız işlem adı, sınırlı uzunlukta istisna metni, kaynak formatı/boyutu/bayrakları/örnek sayısı ve command list/queue kimliği tanıya eklenir. Günlükler kare başına aynı hatayı yazmak yerine hız sınırıyla üretilir. [K3]

Çıktının kabulü için normal API dönüşüne ek olarak kabul, çıktı ikamesi, kopya ve aynı cookie/bağlam/list/queue sahipliği gerekir. Geçersiz gözlem veya iş sahibi olmuş bir çağrıda istisna, ilgili command list'in atılmasını gerektirir. Yeni işin sahipliği alınmadan oluşan hata, daha önce gönderilmiş GPU işini keyfî olarak serbest bırakmaz. AmdBridge ve PresentExperimental tanıları, atma işlemi kaydı temizlemeden önce ilgili receipt'i okur. [K3]

Üretim gövdeleriyle **15/15** aşama vakası ASan/UBSan altında, **14/14** odaklı CPU test hedefi de mevcut ilgili sözleşmelerle geçti. Gerçek Windows SDK başlıklarıyla Daniel backend ve AmdBridge çeviri birimleri derlendi. Denetimli `RGBA16F` ayırma hatası, `0x8007000E` ve doğru işlem adıyla dispatch öncesinde kaydedildi. Bu deney, eski Black Flag oturumunda aynı hata kodunun gerçekleştiğini kanıtlamaz. [K3, K8]

## 5. x86 host beklemesi ve FG sağlayıcısının yaşam döngüsü

Oyun sırasındaki host IPC için **toplam 200 ms** bütçe kullanılır. Kısmi okuma/yazma ve her yeni paket bu süreyi yeniden başlatmaz. Oturum kurulmuşken resize sırasında gereken Drop/Build/Depth işlemleri, kare gönderimi ve ACK de aynı sürekli çalışma bütçesine dahildir. İlk yardımcı süreç bağlantısı ve ilk host/model hazırlığı ayrı başlangıç bütçelerinde kalır. [K4]

ACK, aynı host oturumu, kare ve swapchain nesliyle eşleşmelidir. Yardımcı süreç, paylaşılan GPU kopyası ve ilgili sunum sınırından sonra tamamlanma zamanını kaydeder. Sıfır, gelecekte, istekten önce veya son teslim süresinden sonra damgalanmış yanıt kabul edilmez. Oyun durakladığı için zamanında tamamlanan ACK'nin geç okunması ise host hatası sayılmaz: hazır yanıt ek bekleme olmadan okunur ve kimlik/zaman kanıtı doğrulanır. Okuma tamamlandıktan hemen sonra oyun thread'inin gecikmesi de tek başına geçerli ACK'yi geçersiz kılmaz. [K4]

Yerel yakalama veya oyun thread'inin duraklaması bütçeyi henüz host'a istek gönderilmeden tüketirse o kare gerçek görüntüyle geçilir; sağlıklı host kalıcı arızaya alınmaz. İstek gerçekten başlatılmış ve karşı tarafın sahipliği belirsizse host karantinaya alınır. Oyun gerçek Present yolunda ilerler; paylaşılan nesneler süreç çıkışı doğrulanana kadar yeniden kullanılmaz. İptali henüz kernel tarafından tamamlanmamış `OVERLAPPED` belleği erken serbest bırakılmaz. Aynı oyun sürecinde otomatik host yeniden başlatma uygulanmaz. [K4]

Kaynak ayrımı, D3D9 Reset açısından da önemlidir. CPU bölümünü paylaşan yolda, host'un erişebildiği section/view tutulurken yalnızca oyuna ait özel render target ve yakalama nesneleri bırakılır. Gerçekten dışarı paylaşılmış renk/depth kaynağı ise gerekli sahiplik kanıtı bitene kadar korunur. Hiç gönderilmemiş bir Build denemesinde helper'a çoğaltılmış fakat bildirilememiş section handle'ı geri alınır; kısmen gönderilmiş belirsiz istek bu temizliğe sokulmaz. [K4]

Riskli FG sağlayıcı değişimi, aktif sağlayıcıyı Present içinde eşzamanlı yıkıp yeniden yaratmak yerine **sonraki açılış tercihi** olarak kaydedilir. Kullanıcıya çalışan sağlayıcı ile bekleyen tercih ayrımı gösterilir. Canlı NR motor seçimi bu FG kuralından ayrı kalır. Tam canlı swapchain yeniden kurulum özelliği eklenmedi. [K1, K4]

Son hedefli takım **43/43** vaka geçti. Bağımsız inceleme; duraklamış ACK tüketimi, D3D9 özel kaynaklarının Reset'i engellemesi, gönderim öncesi yerel gecikme, okuma sonrası thread duraklaması ve gönderilmemiş uzak handle sızıntısını ortaya çıkardı; bu beş sınır düzeltildi ve yeniden sınandı. Ek 10.000 gönderimsiz section denemesinde yetim uzak handle kalmadığı doğrulandı. [K4]

**200 ms iddiasının sınırı host IPC beklemesidir.** Driver kaynak oluşturma/yakalama çağrıları, işletim sistemi thread zamanlaması veya bütün Present fonksiyonu için sert duvar saati garantisi verilmez. İptalinin bittiği doğrulanamayan küçük bir I/O tahsisi güvenli ömür için süreç sonuna kadar tutulabilir. [K4]

## 6. F5 yerel güveni ile global reset'i ayırmak

Geçerli, sonlu ve doğru kaynakla eşleşmiş motion/depth verisindeki geçici güven düşüşü artık tek başına bütün FG sağlayıcısının geçmişini sıfırlamaz. Politika her F5 bağlamında ayrı tutulur. Aynı tamamlanmış örneğin tekrar görülmesi ardışık örnek sayısını artırmaz. [K5]

| Tamamlanmış F5 kanıtı | Davranış |
|---|---|
| Güvenilmez alan en az %15; ilk veya ikinci ardışık örnek | Gerçek hesaplanmış motion/depth korunur; yerel uyarı global reset'e çevrilmez. |
| En az %15 olan üçüncü ardışık örnek | Guide çifti FG'ye verilmez; gerçek kare korunur. |
| Degrade durumda en fazla %10 olan üç ardışık örnek | Geçerli guide kullanımına dönülür. |
| %10’dan büyük ve %15’ten küçük | Mevcut kabul/degrade durumu korunur; eşikte gidip gelme azaltılır. |
| En az %98 reddedilmiş alan | Beklemeden gerçek kareye dönülür. |
| NaN, geçersiz/eksik onarım, bilinmeyen tamamlanma, kayıp motion, eski/gelecek kare veya kaynak uyuşmazlığı | Guide aktarılmaz; mevcut sert süreklilik/reset kapıları korunur. |

Scene cut, resize, kaynak dönemi değişimi ve gerçek süreklilik kaybı reset yetkisini korur. Native final-image yolu güncel tamamlanmış kare ister; açıkça pipeline kullanan yolun tanımlı bir kare yaş toleransı korunur. NR'nin mevcut yerel reddetme maskesi durur. XeFG'ye desteklemediği varsayımsal bir piksel güven maskesi geçirilmez. [K5]

Yeni ayarların mevcut FFX varsayılanı korunur; daha önce açıkça seçilmiş F5 tercihi zorla değiştirilmez. Güven, fallback ve ardışık örnek durumu panelde görünür. **Motion/confidence/depth/cut için yedi ayrı GPU önizlemesi eklenmedi.** [K1, K5]

Güven politikasının **25/25** hedefli vakası geçti. Bağımsız tarama **78.125 zaman çizelgesini**, **546.875 güven karesini** ve **3.070.328 assertion'ı** hatasız tamamladı. Bu sayılar CPU sözleşme kapsamını gösterir. %15/%10 ve üç örnek değerlerinin hedef oyunda en iyi görsel kaliteyi verdiği ölçülmedi. Geçici sonlu uyarıların kabulü yerel görsel hatayı tamamen yok etmez; sürekli kötü kanıtta FG üretimi gerçek karelere iner. [K5]

## 7. DRED ve dış ölçüm kanıtı

DRED tanı seçeneği, etkin olduğunda hem native hem interop D3D12 cihazı oluşturulmadan önce uygulanır. Breadcrumb okumasında halka ve sayaç sınırları korunur. Üretim döngüsü ile cihaz oluşturma sırasına ilişkin **3/3** denetim geçti. Gerçek device removal üretilmedi; fiziksel GPU'dan DRED dump'ı alınmış sayılmaz. [K6]

PresentMon yakalama ve analiz araçları, çıktı dosyasını yalnızca mevcut olduğu için geçerli ölçüm saymaz. Hedef PID, QPC zamanları, swapchain, dosya hash'i, tamamlanmış yakalama, örnek sayısı ve sunum verileri denetlenir. Yanlış süreç, eski/geriye giden zaman, negatif/NaN süre, bozuk hash, eksik veri ve yarım kalmış yakalama reddedilir. Birden fazla swapchain ayrı değerlendirilir. [K7]

İç günlük eklendiğinde eksik, boş, kesilmiş veya kopyalanamayan günlük sessizce “temiz” sayılmaz. Üretimdeki Türkçe Daniel günlükleriyle tanı eşleşmesi ve günlük hatalarının sonuçta korunması bağımsız inceleme sonrasında ayrıca sınandı. Araçlar oyun ayarlarını değiştirmez ve DRED'i kendiliğinden açmaz. [K7]

**19/19** yakalama/analiz vakası geçti. Bunlar sentetik ölçüm dosyaları ve gerçek PowerShell ile çalıştırılmış `PlanOnly` akışını içerir. Burada gerçek Windows ETW yakalaması veya fiziksel oyun FPS ölçümü yapılmadı. [K7]

## 8. Araştırma raporuna göre tamamlanan ve açık kalan kapsam

Kaynak içindeki `docs/releases/1.02/RAPOR-KAPSAMI.md` ayrıntılı kapsam kaydıdır. Aşağıdaki sınırlar teslimde de korunmalıdır. [K1]

| Araştırma maddesi | 1.02 karşılığı ve açık sınır |
|---|---|
| P0 ortak kare kimliği | Streamline kesin kayıt ve x86 session/frame/generation tamamlandı. Bütün SDK'ları zorunlu tek yeni `FrameBundle` API'sine taşıma yapılmadı. |
| P0 Daniel aşama/DRED | Çağrı durumu, aşama, gerçek hata/kaynak tanısı ve cihaz öncesi DRED işlendi. Eski oyun oturumunun bilinmeyen HRESULT'si belirlenmiş sayılmaz. |
| P0 modern Streamline | Kesin token, geçerli eski slot ve modern/legacy saat ayrımı işlendi. Eksik sabitlerin veya kaynakların varsayımla üretilmesi yoktur. |
| P0 tek Present sahibi | Mevcut merkezi Present, recursion ve GenerationAccess korumaları korundu; güvenli olmayan canlı FG geçişi engellendi. Bütün hook sistemi yeniden yazılmadı. |
| P1 ANR/XeFG yaşam döngüsü | Riskli FG seçimi sonraki açılışa kaydedilir. Aynı süreçte tam canlı swapchain yeniden kurma özelliği yoktur; NR seçimi ayrı kalır. |
| P1 x86 süre/nesil | Toplam 200 ms sürekli çalışma IPC bütçesi, tam ACK kimliği ve sahiplik karantinası işlendi. Driver çağrıları için genel zaman garantisi yoktur; başlangıç bütçesi ayrıdır. |
| P1 queue/fence | Kesin recording generation, aynı queue gönderim kanıtı, NR sahipliği ve karantina korunur. Kanıtsız cross-queue kullanım veya erken kaynak tekrar kullanımı eklenmedi. |
| P1 dış GPU ölçümü | Yakalama, analiz ve eksik/eski kanıtı reddetme araçları hazırlandı. Fiziksel Windows/ETW/GPU/oyun koşusu bu çalışmada yapılmadı. |
| P2 F5 güven/reset | Yerel maske, üç örnekli %15/%10 politikası ve geçici güven/reset ayrımı işlendi. NaN, eski veri, cut, resize ve kaynak nesli kapıları kaldırılmadı. |
| P2 FFX varsayılanı | Yeni ayarların mevcut `LegacyFlowEngine=0` FFX varsayılanı ve native MV/depth önceliği korunur. Kayıtlı F5=1 tercihi zorla değiştirilmez. |
| P2 F5 debug görüntüleri | Güven/fallback/streak paneli ve mevcut NR maskesi var. Yedi ayrı GPU önizleme bağlantısı uygulanmadı. |
| P2 warmup/cache/budget | Mevcut model/PSO hazırlığı ve kaynak sınırları korundu. Yeni evrensel cache/budget yöneticisi eklenmedi; otomatik kalite/model/pas/çözünürlük düşürme yoktur. |
| P3 Daniel MFG cold start | Mevcut seçim/yükleme/Create/Evaluate tanıları ve sonraki açılış tercihi korunur. Bu seçimle fiziksel yeni oyun oturumu çalıştırılmadı. |
| P3 Vulkan/DX11 ortak model | Mevcut lease/retirement/SourceStamp sözleşmeleri korunur; F5 reset ayrımı tüketicilere işlendi. Bütün API'leri tek yeni katmanda birleştiren mimari dönüşüm tamamlanmış değildir. |

## 9. Çalıştırılmış doğrulama ve bağımsız inceleme

Aşağıdaki sonuçlar odaklı geliştirme ve inceleme koşularıdır. Vaka, test hedefi, zaman çizelgesi ve assertion farklı ölçülerdir; tek bir toplam “test sayısı” olarak toplanmadılar. Üretim C++ gövdeleri kullanıldı; Win32, COM, SDK ve zamanlama sınırlarının kontrollü olduğu testler fiziksel cihaz çalıştırması olarak sunulmadı. [K2–K9]

| Denetim | Gözlenen sonuç | Kanıtın kapsamı |
|---|---|---|
| Streamline bağımsız sınır takımı | **34/34 geçti** | Kesin token, yaşam süresi, sahip Present ve tüketim sınırları; fiziksel GPU yok. |
| x86 host / sağlayıcı hedefli takım | **43/43 geçti** | Gerçek üretim gövdeleri, kontrollü kısmi I/O, zamanlama, kimlik ve sahiplik. |
| Daniel aşama takımı | **15/15 geçti** | Gerçek kayıt/renk/ayırma yolları; ASan/UBSan, kontrollü cihaz/host sınırları. |
| Daniel ilgili CPU hedefleri | **14/14 geçti** | Receipt, çıktı, fast, queue/submission, hazırlık, NR geçişi ve ilgili regresyonlar. |
| F5 güven politikası | **25/25 geçti** | Kaynak/kare/dönem, tamamlanma, kesinti, bağlam ayrımı ve tüketici reset kararları. |
| F5 bağımsız zaman çizelgesi taraması | **78.125 / 78.125** | 546.875 güven karesi; 3.070.328 assertion. |
| Dış yakalama/analiz | **19/19 geçti** | Sentetik CSV/günlük; gerçek PowerShell `PlanOnly`; Windows ETW yok. |
| DRED sınır/sıralama | **3/3 geçti** | Breadcrumb sınırı ve iki cihaz oluşturma yolunda kurulum sırası. |
| Daniel gerçek SDK derleme ön kontrolü | **2/2 çeviri birimi** | Windows SDK ile Daniel backend ve AmdBridge; Linux üzerinde cross-compile. |
| x86/host gerçek SDK derleme ön kontrolü | **4/4 hedef** | x64 helper ile x86 D3D9, DXGI ve OpenGL32; tam paket derlemesi değildir. |

Testler düzeltme öncesi davranışı da yakaladı. Daniel aşama takımı eski üretim gövdelerinde 15 beklenen başarısızlık verdi. İlk F5 güven takımı 19 vakada 14 davranışsal başarısızlık buldu. Host tarafında kısmi I/O'nun bütçeyi yenilemesi, gönderim ve ACK için ayrı beklemeler, bloklayan iptal, oyun sırasında 30 saniyelik yol, cevapsız Drop'tan sonra erken kaynak bırakma ve riskli canlı FG değişimi eski davranışı yeniden üretti. Bu kayıtlar düzeltme sonrası sonuçlarla birlikte saklandı. [K3–K5]

Bağımsız inceleme yalnızca aynı testleri tekrar çalıştırmadı. Streamline'da gerçek Present SDK yolunu atladığında ömrün kapanması; host'ta duraklama, Reset sahipliği ve gönderimsiz handle temizliği; capture tarafında gerçek Türkçe tanı satırları ve eksik günlük durumları ayrıca denetlendi. Daniel receipt/renk dönüşümü/AmdBridge/PresentExperimental tüketim yollarının son salt okunur incelemesinde yeni somut kusur raporlanmadı. Bu sonuç bütün mümkün çalışma durumlarının kanıtı değildir. [K2, K4, K7, K9]

### Geçmeyen isteğe bağlı FP16 eşitlik deneyi

Daniel Fast'in ek sayısal eşitlik deneyi **başarılı sayılmadı**. Mesa lavapipe üzerinde 1×1 ve 3×2 denemeleri geçti; 37×11 görüntünün FP16 fine ara dokusunda **814 değerden 1'i** tam eşitlik denetiminden kaldı. En büyük mutlak fark yaklaşık **1,9 × 10⁻⁶** idi. Aynı başarısızlık eski 1.0 ve yeni kaynakla yeniden üretildi. Shader veya eşik, sonucu geçirmek için değiştirilmedi. [K8]

Bu, bu sürümle ortaya çıkmış yeni bir fark olduğuna kanıt değildir. Aynı zamanda bütün FP16 yollarında bit düzeyinde eşitlik veya hedef ekranın son piksellerinde ölçülmüş eşitlik iddiasına izin vermez. Deney ilk tam eşitlik hatasında durduğu için sonrasındaki bütün vakalar çalışmış sayılmaz. [K8]

## 10. Fiziksel kabulün ve performans iddiasının sınırı

Bu çalışma Linux üzerinde cross-compile, CPU sözleşme testleri ve belirtilen yazılımsal Vulkan deneylerini içerir. **Windows'ta gerçek oyun, fiziksel RX 9070 XT veya başka fiziksel GPU üzerinde bu sürüm çalıştırılmadı.** Black Flag, Warhammer ve Resynced için yeni ekran/scanout kabulü, görüntü kalitesi karşılaştırması, gerçek FPS kazancı veya frametime dağılımı ölçümü yoktur. [K1, K8, K10]

Menüde bir motorun seçilebilmesi; runtime'ın yüklenmesi; API'nin işi kabul etmesi; işin queue'ya gönderilmesi; GPU'nun tamamlaması ve ekranda yeni karenin gösterilmesi ayrı kanıtlardır. Yeni receipt ve yakalama araçları bu ayrımı görünür kılar. Derlenmiş DLL ve CPU başarısı, rapordaki bütün oyun/GPU matrisini kapsayan “Stable” kabulünün yerine geçmez. [K1, K11]

## 11. Nihai teslim ve dosya kimlikleri

| Denetim | Sonuç |
|---|---|
| Temiz ürün derlemesi | **7/7** Windows bileşeni; gerçek PE dosyası, mimari, kaynak revizyonu ve shader kontrolleri eşleşti. |
| Güncel iş akışı | **43/43** grup geçti; aynı kaynak başlangıç ve bitişte değişmedi. CPU ve belirtilen yazılımsal Vulkan koşuları. |
| Kurucu kaynakları | **16/16** PowerShell kaynağı ayrıştırıldı. |
| Tam kurucu matrisi | **34 vaka / 86 komut**; temiz kurulum, yeniden kurulum, yükseltme, onarım, geri alma, kaldırma ve bozuk/eksik payload reddi. |
| x64 yaşam döngüsü | **9** ana komut + **4** ayar/yeniden deneme komutu. |
| x86 yaşam döngüsü | **5** ana komut + **4** ayar/yeniden deneme komutu. |
| Önceki ürün | Gerçek **1.0** ZIP, kaynak ve dosya envanteri sabit kimlikle doğrulandı. Kullanıcı INI'si, özel yollar ve kayıtlı F5 tercihi korundu. |
| Bağımsız ZIP denetimi | CRC, bütün üyelerin SHA-256 değeri, namespace, mühürler, metadata, tanılama kaynakları ve yedi gerçek PE kopyası doğrulandı. |
| Uzak kaynak kurtarma | 27 dosya GitHub'dan geri okundu; yeni bağımsız 1.0 klonuna gerçek delta uygulandı. **9.454 dosya / 270 tam commit** ve bütün kaynak kimlikleri eşleşti; `git fsck --full` geçti. |

| Dosya | Boyut | SHA-256 |
|---|---:|---|
| `Lemmylevni-1.02-NR-Dahil.zip` | 517.615.908 bayt | `1e723261b5bb9a8b8bc4c2104478db9f529c10ff14918a7c2cde961c9c277af3` |
| `Lemmylevni-1.02-Dogrulama.zip` | 11.882.856 bayt | `2a70cf46292df18abfbe959f234b658d88be83feea2ab886b6d1a47c276d3cad` |

Bu rapor ve iki arşivin dosya özetleri ayrıca **Lemmylevni-1.02-SHA256.txt** içindedir. Tam oyun kurulumu için NR dahil ana ZIP kullanılır. ZIP oyun klasörü dışında bütünüyle açılır; oyun kapalıyken **KUR.bat** çalıştırılır, **1 — Kur veya yükselt** ile gerçek oyun EXE'si seçilir. 1.0'dan yükseltmede aynı EXE gösterilir; **Çalışma modu [0] — Mevcut ayarları koru** seçilir. FG sağlayıcısı tercihi sonraki açılışta uygulanır; NR motorunun canlı geçişi korunur. **GERI-AL.bat** kayıtlı son geri alınabilir işlemi geri alır; **KALDIR.bat** yönetilen kurulumu kaldırır.

[Özel GitHub kaynak kurtarma kaydı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/checkpoint/lemmylevni-1.02-20261126-11e61de/development/recovery-v102-20261126), kontrol commit'i `c9334a9c33f9140161c22cc6ec2795f03cabb1bb`. Bu kontrol commit'i ile ürün commit'i `11e61de0e013d894f4ff7e43965a00a2bd48b2df` farklı kayıtlardır. Ham kaynak farkı özel yedekte tutulur; Dogrulama ZIP'i hash ve gerçek geri yükleme makbuzlarını içerir.

İlk bütünleşik aday `9df95c0`, yedi bileşeni derledi ve 43 grubun 39'unu geçti. 07, 16, 18 ve 34 grupları güncel üretim sözleşmesini yansıtmayan test iskeletlerinde derleme hatası verdi. Beş test dosyasının veri türleri ve gerçek yardımcı metotları güncellendi; mevcut davranış kontrolleri korundu. Dört grubun tamamı ve ek mod izolasyonu testi önce ayrı koşuda geçti. Ardından bu teslimin nihai kaynağıyla bütün yedi bileşen ve 43 grup yeniden çalıştırılıp kabul edildi. İlk başarısız koşu `historical-build/9df95c058425759d51d46bcb25728a6d176e890b/` altında ayrı tutulur.

İlk kurucu matrisi iki işçiyle çalışırken dört temiz kurulum vakasını tamamladı; `upgrade-32-repair-missing-runtime` ve `upgrade-64-uninstall` adımları genel dosya işlemi hatalarıyla durdu. Günlükler kesin sistem hata kodunu içermediğinden, nedenin ortam veya kaynak kapasitesi olduğu kanıtlanmış değildir. Başarısız koşunun JSON ve günlükleri `focused-and-baseline/historical-package-matrix-2/inventory.json` ile ayrı tutulur ve nihai kabul toplamına eklenmez. Nihai kurucu sonucu, aynı mühürlenmiş paket montajının tek işçiyle yeniden sınandığı `package/package-execution.json` ve `package/delivery-receipt.json` kayıtlarına dayanır; 34 vaka ve iki mimarinin yaşam döngüsü/ayar koruma kapıları azaltılmadı.

Dokunulmamış 1.0 başlangıç koşusunda iki grubun yazılımsal Vulkan ortam değişkeni eksikti. Doğru `LEMMYLEVNI_VULKAN_ICD` ile iki grup yeniden geçti; ilk hata kayıtları saklandı. Son 1.02 tam koşusu doğru ortamı baştan kullandı. ASan/UBSan kontrolleri çalıştı; çalışma alanının süreç denetimi kısıtı nedeniyle LeakSanitizer devre dışıydı. Bu sonuç bir LeakSanitizer başarısı olarak sunulmaz.

## 12. Kanıt dizini

Aşağıdaki yollar **Dogrulama arşivindeki kanıtların göreli yollarıdır**. `KANIT-MANIFESTI.json`, kendisi dışındaki her arşiv üyesinin boyut ve SHA-256 değerini içerir. Kaynak içindeki belgeler, aynı teslimin kaynak/recovery ağacında bulunur. Mutlak geçici çalışma yollarına ihtiyaç duyulmaz.

| Başvuru | Dosya / kapsam |
|---|---|
| K1 | `release-docs/RAPOR-KAPSAMI.md`, `release-docs/KNOWN-LIMITATIONS.md`. |
| K2 | `focused-and-baseline/task1/root-boundary-review/results.json`; `review-notes/task-1-report.md`; `review-notes/review-task1-dred.md`. |
| K3 | `focused-and-baseline/task2/green.log`, `focused-and-baseline/task2/baseline-final.log`, `focused-and-baseline/task2/final-regressions/summary.json`, `focused-and-baseline/task2/win-cross/summary.log`; `review-notes/task-2-report.md`. |
| K4 | `focused-and-baseline/task3/final-42/results.json` (**dosya yolundaki 42'ye rağmen gerçek içerik 43 vaka**); `focused-and-baseline/independent-review-34/x86-final/results.json`; `focused-and-baseline/task3/cross-compile/results.json`; `review-notes/task-3-report.md`. |
| K5 | `focused-and-baseline/task4/final-confidence/results.json`, `focused-and-baseline/task4/red-confidence/results.json`, `focused-and-baseline/independent-review-34/f5-independent.log`; `review-notes/task-4-report.md`; `review-notes/task-3-4-review.md`. |
| K6 | `focused-and-baseline/task5/dred-final/results.json`. |
| K7 | `focused-and-baseline/task5/root-final-capture/results.json`, `focused-and-baseline/task5/root-final-capture/capture-plan.log`; `review-notes/review-task5-capture-release.md`; `release-docs/TANILAMA.md`. |
| K8 | `focused-and-baseline/task2/fast-shader.log`, `focused-and-baseline/task2/fast-shader-old.log`, `focused-and-baseline/task2/win-cross/summary.log`. |
| K9 | `focused-and-baseline/task3/daniel-independent-review.md`; ilgili bağımsız inceleme ve düzeltme kanıtları. |
| K10 | `controls/source-build-spec-v102.json`; `release-docs/SOURCE-RECOVERY.md`; önceki teslim/aktarım ve araştırma raporu karşılaştırması. |
| K11 | `release-docs/OLCUM.md`. |
