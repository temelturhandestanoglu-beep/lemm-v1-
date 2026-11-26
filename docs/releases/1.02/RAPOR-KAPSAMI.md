# 1.02 — Stabilite raporunun kaynakla karşılaştırılması

Taban, 26 Kasım 2026 tarihinde teslim edilmiş gerçek 1.0 kaynağıdır: `caadef6a691b1e7758b3612127760f76db24d363`. Ekteki **Lemmylevni-1.0-Stabilite-Arastirmasi.docx**, AKTARIM notları, Notion güncel hafızası ve önceki oyun günlüklerinin analizleri birlikte değerlendirildi. Eski 0.7 aktarım paketi güncel kodun yerine kullanılmadı.

Rapordaki ana teşhis yönü doğru: kare kimliği, kaynak ömrü, sunum sahipliği ve hata durumunda ilerleme güvenliği. Özel kaynakta zaten `SlFrameTable`, `RecordingBook`, XeFG kabul slotları, `SourceStamp`, `NrFrameReceipt` ve gönderim/fence sahipleri bulunuyor. Bunların üstüne ayrı ve yarışabilecek ikinci bir küresel tablo eklemek yerine, gerçek tüketici yollarındaki açıklar kapatıldı.

| Rapordaki iş | 1.02 karşılığı | Kabul sınırı |
|---|---|---|
| P0 ortak kare kimliği ve kesin kayıt | Streamline token/viewport/source epoch/local serial kaydı kesin token ile bulunur; x86 host session/frame/generation kimliği ACK'ye kadar taşınır. | Bütün SDK'lara tek yeni FrameBundle API'si dayatılmadı; mevcut taşıma sözleşmeleri korundu. |
| P0 Daniel aşama ve DRED tanısı | Çağrılmamış/girilmiş/dönmüş dispatch ayrımı; kayıt aşaması, istisna, gerçek HRESULT ve kaynak tanımı; native ve interop cihazdan önce DRED. | Eski oyun oturumunun gerçek HRESULT'si yeni testten çıkarılamaz. |
| P0 modern Streamline exact token | N+1 açıldıktan sonra N'nin geçerli girdisi kendi slotunda kalır; yabancı/eski/tekrarlı marker kabul edilmez; eski dispatch saati modern yola uygulanmaz. | Eksik veya bilinmeyen sabitler uydurulmaz; tanı neden kodu üretip gerçek görüntü korunur. |
| P0 tek Present/swapchain sahibi | Mevcut merkezi Present/recursion/GenerationAccess korumaları sürer; canlı FG sağlayıcı değişiminin güvenli olduğu varsayımı kaldırılır. | Tüm hook sistemini yeniden yazma yapılmadı. |
| P1 ANR/XeFG lifecycle | Riskli FG değişimi sonraki açılış tercihi olarak kaydedilir; çalışan sağlayıcı korunur. Oyun Present'inde senkron vendor destroy/recreate yapılmaz. | Aynı süreçte tam canlı swapchain yeniden kurulum özelliği sunulmuyor. Canlı NR motor seçimi ayrı kalır. |
| P1 x86 süre sınırı ve nesil | Kısmi I/O'da yeniden başlamayan toplam deadline; oturum/kare/nesil doğrulaması; timeout sonrası host karantinası ve kaynakların gerçek süreç çıkışına kadar tutulması. | 200 ms sürekli çalışma host IPC bütçesidir; driver içindeki her çağrının duvar saati garantisi değildir. İlk host/model hazırlığı ayrı bütçededir. |
| P1 queue/fence sahipliği | Mevcut kesin recording generation ve aynı queue gönderim kanıtları, NR fence/cookie/bağlam sahipliği ve x86 karantina birlikte korunur. | Kanıtsız cross-queue veya erken resource reuse eklenmez. |
| P1 dış GPU ölçüm altyapısı | PresentMon yakalama/analiz araçları; PID, QPC, swapchain ve hash doğrulaması; eksik/eski verinin reddi; DRED günlük kesiti. | Bu paketin hazırlanmasında gerçek Windows ETW/GPU/oyun koşusu yapılmadı. |
| P2 F5 güven politikası | Yerel maske korunur; %15 giriş/%10 çıkış ve üç ardışık tamamlanmış örnek ile hysteresis. Geçici düşük güven global history reset'i tetiklemez; sürekli kötü girdi gerçek-kare fallback üretir. | NaN, stale, scene cut, resize ve kaynak nesli değişimi güvenlik kapıları korunur. |
| P2 FFX present-only varsayılanı | Yeni ayarların mevcut `LegacyFlowEngine=0` varsayılanı FFX'tir; native MV/depth önceliği korunur. | Eski kullanıcının kayıtlı F5=1 tercihi zorla değiştirilmez; yükseltme bunu sınar. |
| P2 F5 debug görüntüleri | Güven/fallback/streak durumu panelde görünür; mevcut NR yerel maskesi korunur. | Motion/confidence/depth/cut için yedi ayrı GPU preview bağlantısı eklenmedi. |
| P2 pipeline warmup/cache/budget | Mevcut model/PSO hazırlığı ve kaynak sınırları korundu. | Yeni evrensel cache/budget yöneticisi eklenmedi; kaliteyi düşüren otomatik model/pas/çözünürlük geçişi yoktur. |
| P3 Daniel MFG cold start | Mevcut seçim/yükleme/Create/Evaluate tanıları ve sonraki açılış seçimi korunur. | Bu tercihle fiziksel yeni oyun oturumu çalıştırılmadı. |
| P3 Vulkan/DX11 ortak model | Mevcut lease/retirement/SourceStamp sözleşmeleri sürer; F5 reset ayrımı ilgili tüketicilere de uygulanır. | Bütün API yollarını tek yeni katmana taşıyan yeniden mimari tamamlanmış sayılmaz. |

## Ürünün durumu

**1.02 bir stabilite düzeltmesi sürümüdür.** Rapordaki “Stable” tanımı hedef GPU ve oyun matrisi ister. Derlenmiş DLL, CPU testi, yazılımsal Vulkan ve kurucu doğrulaması bu fiziksel kabulün yerine geçmez. F5 deneysel etiketi korunur. Eksik kaynak sözleşmesi ilgili karede gerçek görüntüye dönüş getirir; menüde seçilebilmek çıktı üretiminin kanıtı değildir.

Model, çözünürlük, kalite, geçiş sayısı, Reset Warm-up ve seçilmiş Fast ayarları bu düzeltmeler için azaltılmadı. Daniel NR'de gözlenen eski exception'ın kaynağı tahmin edilip model değiştirilmedi. Gerçek hata aşamasını ölçen kayıt eklendi.

## Teknik sözleşmeler

- NVIDIA Streamline: https://github.com/NVIDIA-RTX/Streamline/blob/main/docs/ProgrammingGuide.md
- Intel XeSS-FG: https://www.intel.com/content/www/us/en/developer/articles/technical/xess-fg-developer-guide.html
- AMD FSR3 frame interpolation: https://github.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK/blob/main/Kits/FidelityFX/docs/techniques/frame-interpolation-api.md
- Microsoft DRED: https://learn.microsoft.com/en-us/windows/win32/direct3d12/use-dred
- PresentMon console/CSV: https://github.com/GameTechDev/PresentMon/blob/main/README-ConsoleApplication.md

Son derleme, kurulum, bağımsız inceleme ve paket kimliği teslimin dış **Surum-Raporu** ve **Dogrulama** dosyalarına kaydedilir. Bu kaynak kapsam tablosu çalıştırılmamış bir oyuna başarı atfetmez.
