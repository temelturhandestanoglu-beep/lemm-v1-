# Spec compliance — Needs fixes

İncelenen görev 1, `c27204e480e72d4b8caf2f8210e4312306f1fb45..5fc5292c068091ea2f38618b58526d76f52d329b`. Yeni kılavuz beklemesi, toplam 16 ms sürenin son kesirli milisaniyesinde kalan süreden büyük bir Windows zaman aşımı isteyebiliyor. Bu durum şartnamenin 1. maddesini ihlal ediyor. `OptiScaler/dlssnr/amd/PresentExperimental.h:232`, `OptiScaler/dlssnr/amd/MotionEvidence.h:10`.

## Sağlanan koşullar

- Bağımsız kaydın üretici listesi, çiti ve başarılı Signal sonucu korunuyor. F5 kullanılıyorsa F5 kaydı da kabul edilmeli. Son sayaç gözlemi aynı garanti belgesine yazılıyor. Güncel kesme, F5 güvenliği ve dışa aktarım bu değeri kullanıyor. `OptiScaler/dlssnr/backend/LmxxfBackend.cpp:1216`, `OptiScaler/dlssnr/amd/PresentExperimental.h:2455`, `:2487`, `:2490`, `:2500`, `:2830`, `OptiScaler/dlssnr/amd/MotionEvidence.h:44`.
- Context bir olay oluşturuyor. Önceki kayıt için hem sayaç tamamlanması hem bildirim teslimi doğrulanınca olay yeniden kullanılabiliyor. Zaman aşımı ve uyandırma tek başına kaynak teslim etmiyor. Gerçek çiti hazır, başarısız, kaldırılmış ve bekleyen durumlarda karşılaştıran testler var. `OptiScaler/dlssnr/amd/PresentExperimental.h:207`, `:223`, `:228`, `:241`, `tests/present_guide_safety_fixture.cpp.in:529`, `:536`.
- İnce PrepareGuides ayrıntıları mevcut son kimlik `0x47000044` sonrasına eklenmiş. Bağımsız okuyucu işlem sırasını, üst kapsam zamanını, dönüşü, hatanın iletilmesini ve LastError değerini denetliyor. Sağlayıcı geçişi kaynak ve kare kimliğiyle ilk F5 Init öncesinde kaydediliyor. Günlüğün 320 bayt ve sürüm 1 olması derlemede sınanıyor. `OptiScaler/diagnostics/CoreGuideDetails.h:77`, `OptiScaler/dlssnr/amd/PresentExperimental.h:279`, `:1273`, `:1333`, `:1371`, `tests/host_progress_win_boundary/prepare.cpp.in:41`, `:152`, `:175`, `:190`.
- Çekirdek etiketi, sürüm sözleşmesi, onaylanan tek menü etiketi ve iş akışındaki yeni test değişiklik kapsamında. Runtime, profil ve ana makine bekleme politikası dosyalarında değişiklik yok. `OptiScaler/resource.h:33`, `packaging/v110/test_historical_contracts.py:31`, `OptiScaler/menu/MfgTelemetryMenu.h:68`, `.github/workflows/birim-testleri.yml:68`, `provenance/mochi110-upstream.json:10192`.

## Critical

Bulgu yok.

## Important

1. **Kesirli kalan süre yukarı yuvarlanıyor.** `OptiScaler/dlssnr/amd/PresentExperimental.h:232` ve `:235`, `OptiScaler/dlssnr/amd/MotionEvidence.h:10`. Mevcut yardımcı önce geçen süreyi tam milisaniyeye aşağı yuvarlayıp 16'dan çıkarıyor. Yeni bekleme bu sonucu doğrudan işletim sistemine veriyor. 15,9 ms harcandığında 0,1 ms kalıyor ama 1 ms isteniyor. Bu fark zamanlayıcı gecikmesinden önce, programın istediği süre içinde oluşuyor. Olay kurulumu sonrası kalan nanosaniyeden sığan tam milisaniye sayısını alın. Bir tam milisaniye kalmadığında yalnızca çiti yoklayın. Mevcut kopyasız yolların zamanlama sözleşmesini koruyun. `tests/present_guide_safety_fixture.cpp.in:488` ve `:493` şu anda tam milisaniyeli girdi üretiyor. Kayıt öncesinde ve kurulumu izleyen son hesapta kesirli süreyi sınayan değişmez beklentiler ekleyin.

   Tek odaklı tekrar üretim, uygulayıcının doğrulanmış `guide-verified/present-guide-safety.cpp` üretim çıkarımının geçici kopyasıyla yapıldı. Olgunun ayrımı için yalnızca denetlenebilir saati 15.900.000 ns'ye aldım ve Win32 bekleme sınırına taşan bir isteği bildiren denetim ekledim. Üretim kodu ve derleme bayrakları aynıydı. `wait-delayed` çıktısı `elapsed_ns=15900000 grant_ms=1 wait_end_ns=16900000`, ardından `positive requested wait exceeds the 16 ms frame deadline`. Senaryo çıkışı 1. Son değer, istenen sürenin tamamının tüketilmesi halinde ulaşılacak model zamanıdır. Fiziksel Windows zamanlaması ölçülmedi.

## Minor

Başka kod bulgusu yok. Uygulayıcı raporunda iki LeakSanitizer çalışmasının ptrace kısıtıyla kesildiği, ilgili koşuların sızıntı taraması kapatılarak ASan/UBSan ile geçtiği belgelenmiş. Kanıt sınırı görev raporunun “Düzeltme sırasında görülen başarısız denemeler” bölümünde.

## Fark dışındaki odaklı kontroller

- Yeni olayın çit veya dokular emekli olmadan yeniden kullanılma riski için `OptiScaler/dlssnr/amd/PresentExperimental.h:521`, `:785`, `:871`, `:899`, `:1815`, `:2643`, `:2692` incelendi. Boyut değişiminde dokular ana/post tamamlanması ve SDK kirası ile korunuyor. Çit Context'te kalıyor. Görüntü bağlamları süreç ömrü boyunca tutuluyor.
- Kesik kalan Frame hunk'ında sinyalin hangi kuyruğa ait olduğu, tam NR beklemesinin bağımsız yola sızması ve tüketicinin yanlış emekli edilmesi riskleri için `OptiScaler/dlssnr/amd/PresentExperimental.h:2067`, `:2346`, `:2457`, `:2472`, `:2490`, `:2500`, `:2830` ile `OptiScaler/dlssnr/backend/LmxxfBackend.cpp:1216` incelendi. Bağımsız kopya yalnız pipelined kılavuz için kaydediliyor. Ana/post ve SDK sahiplik kapıları gözlem sonucundan bağımsız.
- Tam milisaniye dışındaki hibe riski için ortak süre yardımcısı ve başlangıç saatinin kaynağı incelendi. `OptiScaler/dlssnr/amd/MotionEvidence.h:8`, `OptiScaler/dlssnr/amd/PresentExperimental.h:1542`, `:1676`. Yukarıdaki tek odaklı senaryo dışında bildirilen testler tekrar çalıştırılmadı.

## Doğrulanmamış sınırlar

Fiziksel Windows/D3D12 olay teslimi, sürücü zamanlaması, gerçek oyun kabulü ve HF4'teki 172 ms duraklamanın hangi çağrıdan geldiği bilinmiyor. Tüm CPU iş akışı, temiz çekirdek derlemesi, ikili export/import karşılaştırması, HF4 runtime SHA doğrulaması ve teslim ZIP içeriği kontrol sahibinin sonraki aşamasında. Bu görev incelemesi için ikili kabul kanıtı üretilmedi. `docs/superpowers/specs/2026-11-29-hf5-guide-wait.md`, “Release boundary” ve “Validation”.

**Task quality — Needs fixes.** İşletim sistemine verilen yeni süre toplam kare payını aşabiliyor. Tek Important bulgu giderildikten sonra düzeltme farkı ve kesirli süre regresyonları yeniden incelenmeli.
