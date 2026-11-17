# SDD ledger — plan: docs/superpowers/plans/2026-11-17-stabilization-s1.md

## S0 — doğrulanmış taban
2026-11-17: D1 tam geçmiş + D1-D6 bundle; iki kaynak arşivi SHA256/CRC doğrulandı. HEAD a2a78811073e5287a57fd7bb375b3219e225a2a6, tree 69c13aeb990a9b234217081642429352b25fe400. git fsck başarılı. İzole recovery/stabilization-s1 dalı.
Başlangıç: test_daniel_wrapped_present 22/22; test_daniel_present_failure 14/14. Gerçek GPU/Windows/SDK koşusu yok.

Pre-flight: S1 wrapper gövdesini tüketen S3 testleri aynı dosyaya bağlı; S1 sayaç değişikliği, S3 kilit değişikliği ayrı commit/test olacak. S2 mutex API tüketicileri mevcut getOwner etiket semantiğini koruyacak. Global label→thread dönüşümü yapılmayacak.

## S1 — başladı
Bulgu: LocalPresent, DanielPresentSafe kontrolünden önce _frameCounter ve state.frameCount artırıyor. Erken DXGI_ERROR_WAS_STILL_DRAWING halinde native çağrı yokken sıra tüketiliyor.

## Task S1: complete — native sunum sırası
Yeni test D6'da beş kasıtlı güvenlik ertelemesinde başarısız oldu; 17 kontrol geçti. Sayaç artışı yalnız gerçek Present/Present1 çağrısına iletme dalına taşındı. TEST çağrıları ve güvenlik reddi sıra tüketmiyor; native hata döndürse de gerçekten iletilen denemenin eski sayaç davranışı korunuyor. Mevcut kuyruk başlangıç/son, referans bırakma ve hata bildirimi korunuyor.

Doğrulama: `python tests/test_daniel_wrapped_present.py --out <evidence>/S1/green` 22/22; `python tests/test_daniel_present_failure.py --out <evidence>/S1/failure` 14/14; `.github/workflows/birim-testleri.yml` içindeki bütün 18 test grubu bu kaynakta geçti. C++ parçaları ASan/UBSan ile çalıştı; native sınırlar mock. Windows DLL/GPU/oyun kabulü YAPILMADI.

Ruling: SubmitDeferredCommandLists, D6 ağacında yalnız boş virtual tanıma sahip; sayaç artışından önceki konuma alınmasının mevcut uygulamada ek tüketicisi bulunmadı. Daha sonra override eklenirse bu sıra tekrar sınanmalı. Sayaç ekran FPS'si veya üretilmiş kare kanıtı değildir.

## S2 — sıradaki
OwnedMutex, işlem etiketi ile gerçek iş parçacığı sahipliğini karıştırıyor. Önce yabancı iş parçacığı aynı etiketle unlock ettiğinde alttaki mutex'e ulaşabildiğini güvenli test çiftinde yeniden üret; mevcut getOwner etiketi korunacak.

## Task S2: complete — thread sahipliği
OwnedMutex işlem etiketi getOwner() değişmeden kaldı; ek atomik std::thread::id, unlock yetkisini kilidi alan gerçek thread ile sınırlar. Kopyalanabilen OwnedLockGuard artık kopyalanamaz; sahiplik taşıyan scope nesnesi iki destructor ile yanlış release üretemez.

Yeni test eski kodda yabancı aynı-etiketli unlock (lock ve try_lock yolları) ve guard kopyası olmak üzere 3 hata yakaladı. 9 kontrol geçti. Düzeltmede 12/12 geçti. Hatalı yabancı unlock baseline'ı gerçek mutex üzerinde UB çalıştırmamak için sınır casusu kullanır; 4 thread x 5.000 yasal kritik bölüm gerçek std::shared_mutex ile sınandı. ASan/UBSan açık. Yeni Windows DLL/GPU testi yok.

Etkilenen kontroller: ANR dispatch-token, swapchain ömrü, üç COM wrapper arayüzü ve DLSSG sunum aralığı testleri geçti. 18 CI grubu tekrar geçti. Toplu CI çağrısı son gruba gelince araç süresi doldu; son test tek başına yeniden çalıştı ve geçti, yarım koşu başarı sayılmadı.

Test bakımı: S1'in forwarding bloğunu içeri girintilemesi, swapchain_interfaces_140.py'nin dört boşluğa bağlı kaynak çıkarımını bozdu. D6 baseline bu testi geçti. Yalnız yatay boşluk eşlemesi esnekleştirildi; forwarding davranış assertion'ları değiştirilmedi ve üç wrapper yeniden geçti. İlk başarısız kayıt korundu.

## S3 — sıradaki
Present ve Present1 yerel kilidinin DO_NOT_WAIT altında bloklamasını gerçek gövdelerde testle üret; normal bekleyen yol korunacak. Global mutable state/COM tasarımı değiştirilmeyecek.

## Task S3: complete — Present/Present1 yerel DO_NOT_WAIT sınırı
Üretim PresentImpl/Present1Impl gövdelerindeki koşulsuz OwnedLockGuard, DO_NOT_WAIT için OwnedTryLockGuard ile ayrıldı. Kilit meşgulse DXGI_ERROR_WAS_STILL_DRAWING dönüyor; native çağrı yok, başka thread'in kilidine dokunulmuyor. Aynı thread'in nonblocking yeniden girişi de reddediliyor. Normal sunumun bekleyen kilit davranışı korunuyor. Bu iki wrapper'ın açık FrameLimit::sleep çağrısı DO_NOT_WAIT altında atlanıyor; mevcut spacing yardımcısı zaten TEST/DO_NOT_WAIT'te uyumuyor.

TDD: D6 sonrası S2 kodunda 16 başarısız / 10 geçen kontrol; düzeltmede 26/26 (13 vaka x Present/Present1). Test üretim method/guard gövdelerini derliyor; alt mutex'te hatalı bloklama/reentry gerçek kilitlenme/UB yerine güvenli sınır casusuyla yakalanıyor. Native graphics/LocalPresent/pacing doubles; tam GPU akışı değil. Normal flags=0 hata ve FG kontrolleri korunuyor. DO_NOT_WAIT ekleme genel olarak bütün iç SDK/GPU beklemelerinin yokluğunu kanıtlamaz.

Mevcut wrapper interface testinin fixture'ına <optional> ve eksik DXGI_PRESENT_DO_NOT_WAIT sabiti eklendi; davranış beklentileri gevşetilmedi. İlk fixture derleme hatası kanıtta tutuldu. Üç wrapper interface, 144 XeFG present-thunk flags vakası, Daniel wrapped 22/22 ve failure 14/14, mevcut CI 18/18 yeniden geçti. Üretilmiş kareleri global tek fiziksel Present'e sınırlayan yanlış kural yok. Yeni Windows DLL ve donanım koşusu yok.

## S4 — sıradaki
SetFullscreenState içindeki local guard'ın scope sonunda native çağrıdan önce bırakıldığı görüldü. Aynı thread Present/Present1 reentry ve farklı thread aynı etiket davranışı önce üretim method testinde ayrılacak; COM referans yönetimi değiştirilmeden yalnız local guard ömrü/sahipliği düzeltilecek. Sağlayıcı FG mutex ve resize davranışı ayrı değerlendirme gerektirir.

## Task S4: complete — yeni regresyonları sürekli test tarifine bağlama
Yeni S1/S2/S3 testleri yalnız bu sohbetin elle çalıştırdığı komutlar olarak bırakılmadı. `.github/workflows/birim-testleri.yml` içine dört hedefli üretim-gövdesi testi ve dört mevcut wrapper/ANR/XeFG uyumluluk testi eklendi. Her komutun hata kodu `set -euo pipefail` ile tee üzerinden de korunur; kanıt upload adımı `always()` koşulludur. Daha önce aynı repoda kullanılan upload-artifact@v4 sürümü korundu; SDK/dependency yükseltilmedi.

Konfigürasyon öncesi kontrol dört zorunlu testin akışta bulunmadığını gösterdi. Son iki bash adımına ayrı ayrı sahte python3 exit17 enjekte edildi; iki adım da 17 ile durdu. Gerçek son YAML'den çıkarılan iki bash adımı yerelde aynen yürütüldü, ikisi exit0: hedefli 22+14+12+26 senaryo ve mevcut dört uyumluluk grubu geçti. İlk birleşik uzun araç çağrısı 60 saniyede kesildi; bunu başarı saymadan adımlar ayrılıp yeni çağrılarla bütünü tekrar tamamlandı. İlk yarım log korunuyor. Uzak GitHub Actions koşusu, push, branch protection veya yayın engeli kurulumu YAPILMADI. Bu commit yerel ve kalıcı yedeklenen CI TARİFİDİR.

## Sonraki çalışma — çözülmemiş adaylar
- SetFullscreenState local guard scope kusuru kaynakta görüldü. Yalnız scope'u uzatmak, native moda geçişte iç içe ResizeBuffers callback'i gelirse yeni deadlock oluşturabilir. Present/Present1/resize/fullscreen reentry, gerçek thread ve sağlayıcı mutex edinme sırası birlikte test edilmeden ürün davranışı değiştirilmedi. Kaynak gözlemi, gerçek oyunun kök nedeninin kanıtı değildir.
- Streamline modern girdi menüsü legacy dlssgLastFrame sayacını okuyor; modern girdi yaşam döngüsü/freshness doğrulaması ve ayrı test gerekir. S1-S3 bu etiketi düzeltmez.
- Daniel options cache, XeFG confirmed-Off ve sunum sahipliği, F5/ANR performans/ghosting, COM kimliği, kurulum/rollback ve bütün SDK/runtime kombinasyonları açık. Bunlar çözülmüş olarak raporlanmayacak.
- Ürün değişikliği yalnız OwnedMutex.h ve wrapped_swapchain.cpp üzerindedir. Tam Windows hedef derlemesi ve gerçek RX9070XT oyun koşusu henüz yok; mod kurulum paketi üretme.

## S5 — resumed from S4; ownership exceptions, not a broad lock extension
2026-11-17: restored D1 + D1-D6 + S4 bundles into a fresh repo; S4 commit/tree match the saved identity. Separate worktree stabilization/s5. Baseline workflow running with fresh command logs.
Ruling: preserve SetFullscreenState's existing local barrier scope, rather than hold a new mutex across native DXGI. Microsoft DXGI best practices describes synchronous SendMessage reentry and cross-thread deadlock. Scope alone is not proof of a bug; fix only reproduced owner/label exceptions. Cost: whole mode-transition serialization and cross-thread callback cycles remain open, not claimed solved.
Hypotheses to reproduce: (1) foreign thread with Present label 4 bypasses local locking; (2) same-thread Present1 label 5 attempts recursive local lock; (3) nested resize attempts recursive provider label-3 lock while fullscreen owns it; (4) fullscreen unlock uses mutable currentFG instead of the provider it acquired.

## Task S5: complete — narrowly scoped reentry ownership corrections
Production change: fullscreen/ResizeBuffers/ResizeBuffers1 borrow a Present lock only for the actual owning thread, operation 4 or 5, and the existing DLSSG replacement condition. Provider operation 3 may be borrowed by the same thread on nested resize, never a foreign thread. Fullscreen releases the exact provider it acquired; pointer is captured AFTER the preexisting local barrier. This does not add provider lifetime retention or claim arbitrary concurrent provider destruction safe.
TDD: first 33 cases, 12 baseline failures/21 controls. Expanded full method harness adds actual Present/Present1 -> native callback -> mode/resize paths: S4 15 failures/24 controls; new code 39/39. Production method/OwnedMutex bodies execute with ASan/UBSan; underlying mutex spies throw instead of hanging on recursive/foreign locks. No native DXGI/GPU/provider implementation runs. Original native HRESULT forwarding, no provider/config-disabled paths, outer lock preservation, same-thread nested resize, and acquired-provider release are exercised.
Compatibility: S3 nonblocking 26/26; swapchain_hooks_140, three wrapper interfaces and swapchain_lifetime_140 pass. Initial unchanged S4 workflow 26/26 groups freshly passed. New S5 test is added to existing workflow. End-of-turn full workflow will be run at the final commit. No Windows DLL build or hardware/game test.
Remaining risks: fullscreen local barrier is NOT extended across DXGI. Cross-thread message-pump/render lock cycles, arbitrary provider destruction, unsupported same-thread operation labels and generic fullscreen success-state semantics remain separate work. S5 does not assert Phantom Blade or any game is fixed.

## S6 — modern Streamline input indicator, scoped observation only
Ruling: do not copy modern tokens into legacy dlssgLastFrame and do not infer generated/displayed frames from SDK acceptance. The existing panel will show Waiting / Input received / Input prepared for the exact modern route, with legacy path unchanged. Qualify receipts by current source, provider diagnostic generation, frame record validity and <=1 second monotonic freshness. Metadata query is try-only; it must not acquire the provider render mutex or invoke SDK tagging/presentation. Add a diagnostic-only generation bumped by existing provider reset/context boundaries; no render admission condition changes. Provider pointer lifetime remains the existing UI contract, not solved here.
Test target: compile the actual existing menu card with actual ModernState/adapter bodies and fake graphics/UI boundaries; modern successful inputs must not show legacy OFF, startup must not show legacy ON, and reset/stale/poisoned inputs must not show prepared. Native GPU outcomes remain unmeasured.

## Task S6: complete — modern Streamline girdi göstergesi
S6, yalnız native D3D12/modern Streamline -> XeFG yolu için giriş gözlemini eski dlssgLastFrame sayacından ayırır. Menü artık Girdi bekleniyor / Girdi alındı / Girdi hazırlandı gösterir; hazırlık sonucu gösterilmiş ara kare kanıtı değildir. Legacy/global-only ve diğer çıktı yolları önceki gösterge yolunda kalır. Gözlemler geçerli kare kaydı, kaynak kimliği/nesli, mevcut sağlayıcı ve ayrı atomik tanılama nesliyle kontrol edilir; 1 saniye monoton saat tazeliği aranır. Menü metadata kilidini yalnız try-lock ile dener, provider render mutex'i veya SDK çağrısı yapmaz. Render kabul koşulları, çarpanlar, modeller, SDK dosyaları ve kullanıcı varsayılanları değişmedi.

Yeni tanılama nesli gerçek ResetPublishedState ve başarılı SDK context oluşturma sınırlarında ilerletilir. Yeni atomik üye eski alanların aralarına değil sınıfın sonuna eklendi; bu tam ürün/ikili ABI doğrulaması değildir. Sağlayıcı pointer ömrü mevcut menü sözleşmesine bağlıdır. Genel concurrent destruction, adres yeniden kullanımı/ABA, tüm legacy host yollarının göstergesi ve ölçülmüş maliyet bu turun kabul kapsamı değildir. Eski sonucu sonsuza kadar aktif tutmak yerine tazelik kaybı bekleme gösterir; bu tek başına FG'nin kapandığı anlamına gelmez.

TDD: genişletilmiş gerçek adapter + gerçek menü kartı testi S5 üzerinde 26 başarısız/3 kontrol; yeni kodda 29/29. SDK/DXGI/ImGui sınırları sahtedir, deterministik saat kullanılır; ASan/UBSan ve -Werror açık. Menü okumasının SDK etiketleme/sunum/başlatma yapmadığı ayrıca denetlenir. Reset/create üretim gövdeleri için iki yeni nesil testi eski kodda 2 hata/17 kontrol verdi; yeni lifecycle grubunda 19/19 geçti. Bunlar yeni 33 grup toplamının içindeki alt senaryolardır, ayrıca toplanmaz.

Son yerel workflow: gerçek birim-testleri.yml içindeki beş bash adımının tamamı yeniden yürütüldü; 5 C++ + 4 Python + 10 mevcut grafik/kamera + 10 hedefli + 4 uyumluluk = 33/33 farklı grup geçti. Türkçe üretim başlığı --check geçti; taramada 2835 display literal, 2427 katalog, 408 teknik/sayısal, eksik 0. Bu görsel oyun arayüzü testi değildir.

İlk geniş koşu test_mochi_presented_telemetry fixture'ında FGXeFGDynamicMFG alanı olmadığı için derleme hatasıyla durdu. Gerçek Config.h varsayılanı false olan alan fixture'a aynı değerle eklendi; hiçbir davranış beklentisi kaldırılmadı. İlk başarısız log korunarak bütün workflow yeni dizinde yeniden geçti. Son koşu boyunca kaynak manifesti değişmedi. Sonradan yalnız bu ilerleme kaydı eklendi. Uzak Actions, Windows DLL derlemesi, fiziksel RX9070XT/oyun testi ve bağımsız insan/ajan incelemesi yapılmadı; manuel diff incelemesi yapıldı.

## Sonraki teknik devam — S6 sonrası
S1-S6'yı yeniden yapma. Son kümülatif kaynak checkpoint'ini ve kimliğini Library/Notion'dan aç. Önce Daniel ayar-cache sözleşmesini gerçek options çağrı gövdeleriyle test et: yalnız başarılı ve aynı context/nesle ait ayar atlanabilir; başarısız/eski ayar başarı sayılmamalı. Ardından XeFG confirmed-Off ile tam teardown ayrımı; daha sonra F5 -> ANR/XeMFG ortak yol takılması. S5 genel fullscreen/cross-thread yaşam süresi sorunlarını, S6 ise FPS/ghosting/gerçek sunum başarısını çözmüş sayılmaz. Yeni kurulum paketi için temiz Windows hedef derlemesi ve ayrı gerçek oyun kabulü gerekir.
