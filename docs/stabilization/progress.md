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
