# Task 5 — kabul araçları ve hata enjeksiyonu

R13/R17/R18 araç bölümünde ürün ölçümü ile sentetik fixture birbirinden ayrıldı. Ana süreçteki enstrümantasyon, menü ve paket ayrı çalışma kapsamındadır.

| Çalıştırılan | Sonuç |
|---|---|
| Analiz regresyonları | 7 test başarılı. Eksik/unknown frame type, NA, input hash, yanlış PID ve süreç başlangıcı, ham ETW key, eksik grup kapanışı, kayıp olay, strict %1 ve boş matris kontrol edildi. İlk RED analiz modülü henüz yokken alındı. |
| CPU F01–F12 | 12/12 başarılı. F01/F02/F03/F04/F05/F06/F12 hata kareleri 500 ve 1000, 999 sağlıklı komşu ve 1001 forward. F07–F09 üretim x86 işçisi ve proxy ile. F10 üretim XeFG Shutdown + iki saniyelik SDK double ve eşzamanlı ayrı süreçte üretim x86 Present. F11 aynı referans double'ı ile başarısız ve sonraki başarılı native-boundary resize. |
| Ek yürütmeler | x86 33 alt vaka, x86 DXGI proxy resize 41 vaka, Streamline Present/Present1 34 çağrı yolu, F5 confidence ve Daniel gerçek method-body suite'leri, FrameBundle ve native DX12 method-body doubles başarılı. |
| Native araç | 189 KB sınıfında AMD64 Windows konsol PE çapraz derlendi. SHA-256 `f167f18e3d9ed9115cda3b459d61ea90c13386aa0157e25aaae114440faa718a`. DRED cihaz öncesi; fiziksel RX 9070 XT ve WARP ayrı. İki queue, GPU clear, gerçek descriptor/allocator/fence/resize, 50/100/250/1000 ms ve harici watchdog. |
| Fiziksel native / WARP | Her backend için 5 vaka NOT_RUN. Windows sürücüsü, gerçek GPU ve DRED hata kaydı çalıştırılmadı. |
| Fiziksel oyun | G01–G13, üç oyun, sürüm başına 17 senaryo, iki DRED modu, üç sürüm = 102 hücre; 0 fiziksel yakalama. K01–K14 UNMEASURED; sonuç NO_GO. Her oyunda 60 dakika gerekli. |

Ham çalışma dizini `../v103-work/acceptance103`. Teslimde `native-build/Stability103.exe` ve `native-build/build.json`, `cpu-final/results.json`, `cpu-final/delayed-destroy.log`, `analyzer-green.log`, `capture-plan.json`, `host-plan.json`, `physical-native/native-results.json`, `warp-native/native-results.json`, `physical-matrix/acceptance.json` ve `physical-matrix/matrix.json` kullanılmalıdır. Gerçek 2 saniyelik CPU injection'ın log süresi 2000,62 ms. Bu süre oyun ölçümü değildir.

Kalan bağımlılıklar gerçek Windows etkileşimli masaüstü, RX 9070 XT, lisanslı oyunlar/saves, tam grup kapanışı veren bağımsız tracing gerektiğinde o kaynaktır. Standart PresentMon CSV'sinin kayıplı FrameType semantiği nedeniyle verified displayed ve per-group oranı kendiliğinden doldurulmaz. Envanter tek başına oyun GPU'sunu kanıtlamaz. G12 pencere eylemleri driver istekleridir, oyunun backend'inden gözlenen sonuçlar ayrıca gerekir.
