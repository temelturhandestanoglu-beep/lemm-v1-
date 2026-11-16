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
