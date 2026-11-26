# 1.03 kabul araçları

Bu araçlar geliştirici laboratuvarı içindir. Ürün kurulumuna veya oyunun varsayılan ayarlarına müdahale etmez. Üç ayrı sonuç üretilir: üretim mantığıyla CPU enjeksiyonu, Windows D3D12 entegrasyonu ve fiziksel oyun kabulü.

## D3D12 enjeksiyonu

VS 2022 x64 Native Tools ve Windows SDK ile:

```bat
cl /nologo /std:c++20 /EHsc /MT /O2 /DNOMINMAX tools\stability103\native.cpp /Fe:Stability103.exe /link d3d12.lib dxgi.lib dxguid.lib user32.lib kernel32.lib
python tools\stability103\run-native.py --exe Stability103.exe --backend physical --out physical-native
python tools\stability103\run-native.py --exe Stability103.exe --backend warp --out warp-native
```

Kurtarılan sürüm araç zinciriyle Linux üzerinde aynı kaynak AMD64 PE olarak derlenir:

```bash
python tools/stability103/build-native.py --toolchain /path/to/windows-cross --out /tmp/stability-native-build
python tests/test_acceptance103.py -v
python tests/test_acceptance103_faults.py --out /tmp/stability103-faults
```

Çıktı klasörleri yeni olmalıdır. Derleme manifesti, kullanılan üretim başlığının, fixture'ın, derleme betiğinin, derleyicinin, linker'ın ve EXE'nin SHA-256 değerlerini içerir. Native çalıştırıcı ayrı cihaz/süreçle dört üretici gecikmesini ve retained COM resize vakasını çalıştırır, 15 saniyelik dış watchdog uygular.

Fixture, WARP veya açıklamasında 9070 XT olan fiziksel AMD DXGI adaptörünü açıkça seçer. Vendor/device ID, LUID, adaptör adı ve backend'i raporlar. DRED breadcrumb ve page-fault ayarları cihazdan önce açılır. Test, gerçek RTV clear çalışmasını ayrı bir üretici queue'da fence arkasında tutar. İkinci queue, kendi allocator/list/RTV'siyle güncel backbuffer'ı çizer ve Present eder. Üretim doğrulayıcısı güncel olmayan descriptor veya tamamlanmamış üreticiyi reddeder. Üretim retirement kuyruğu aynı allocator'ı ancak gerçek completion sonrasında resetler. Her iki kuyruk tamamlanmadan kaynaklar bırakılmaz. Resize vakası, gerçek COM referansı nedeniyle DXGI_ERROR_INVALID_CALL alır, nesli korur, referansı bırakıp ResizeBuffers ve Present'i yineler. Ölçümlerde istenen gecikme, gerçek hold, admission ve fallback Present süreleri ayrıdır.

CPU F01–F06/F12 kare 500 ve 1000'de hata enjekte eder. Komşu 999 geçerli kare ve 1001 tek forward kontrol edilir. F07–F09, üretim Bridge/Exchange ve host gövdeleriyle parçalı I/O, yanlış oturum, ölüm, soft/hard davranış ve gerçek-kareye dönüşü kapsar. F10, x86 mimarisinin ayrı süreç sınırında üretim XeFG Shutdown/Destroy gövdesindeki SDK double'ını 2000 ms bekletirken başka bir süreçte üretim D3D9 Present girişini çalıştırır. F11, üretim DXGI proxy'sinde referans tutan COM double'ı ile başarısız resize ve aynı zincirde başarılı retry yapar. Bunlar fiziksel sürücü/SDK davranışının ölçümü değildir.

## Gerçek oyun matrisi

```powershell
python tools/stability103/run-matrix.py --out D:\Runs\103 --lab D:\Lab\site.json
python tools/analyze-stability103.py --capture D:\Runs\103\G02-Warhammer-stability-1.03\single\capture
```

`--lab` olmadan kapasite envanteri üretilir. Linux'ta 102 hücre NOT_RUN ve K01–K14 UNMEASURED olur. NO_GO çıkış kodu 2'dir. G01–G11 teknik yapılandırmaları, G12 ve G13 her üç oyun için, 1.0/1.03/1.04 sürümlerinde DRED'li stabilite ve DRED'siz performans oturumlarında çalışır. G13 için her hücrede en az 3600 saniye gözlenmiş chain zaman çizgisi gerekir. 600 saniyelik G12 ve 120 saniyelik diğer oturumlara ve 3600 saniyelik soak'a başlatma/kapanış payı eklenir. Performans/stabilite ve farklı sürüm verileri ayrı tutulur. G10'da 1.0 aynı süreçte canlı geçiş, yeni sürümler iki ayrı süreç ve normal kapanışla çalışır. G11 soğuk başlatmadır.

Laboratuvar profili üç gerçek oyun, lisanslı save/scene, etkileşimli masaüstü ve aynı Windows/sürücü ayarlarını gerektirir. `builds[version][game]` altında `exe`, `exe_sha256`, `args`, `package`, `package_sha256` ve `modules` bulunur. `modules`, kurulu dosya yolunu orijinal sürüm ZIP üyesine eşler. AC IV ayrıca `host_exe` ve `host_sha256` ister. `presentmon` ve isteğe bağlı `pwsh` profilin kök alanlarıdır. 1.03 ZIP özeti bilinen teslimle karşılaştırılır. Üç sürümün paket kimliği birbirinden farklı olmalıdır.

`scenarios[Gxx][game]` kaydında `logs` mutlak log yolu dizisi, `prepare`, `drive`, `observe`, `quit` shell içermeyen komut/argüman dizileridir. Bunlar belirtilen kurulumun gerçek save/scene/replay adımlarını çalıştırır. Laboratuvar sürücüsüne `LEMMYLEVNI_CASE`, `LEMMYLEVNI_VERSION`, `LEMMYLEVNI_MODE`, `LEMMYLEVNI_PHASE`, `LEMMYLEVNI_EVIDENCE` ve oyun başladıktan sonra `LEMMYLEVNI_PID` verilir.

- `prepare`, başlatmadan önce uygun model/kaliteyi seçer, günlük yollarını oluşturur, G11 için soğuk durumu kurar ve `[DlssNr] Dx12CrashDiagnostics` seçimini yapar. Bu işlem yalnız laboratuvarın kurulum kopyasına uygulanır.
- Oyun askıda yaratılır. PresentMon'un adlandırılmış ETW oturumu gerçekten kayıt olunca oyun devam eder. AC IV'te oyun PID'si ve x64 host için ayrı yakalama başlatılır. Host oturumu başlangıcı kaçırmamak için önceden isim filtresiyle açılır ve gerçek yürütülebilir yol, parent PID, creation time ve PID ile doğrulanır. Başka PID veya eksik host yakalama kabul edilmez.
- `drive` oyun/menü/save etkileşimini çalıştırır. G12 için `window-actions.ps1 -Action lifecycle` gerçek resize, alt-tab ve Alt+Enter istekleri gönderir; yalnız o oyunun ayarıyla gerçekleştirilebilen format değişimi oyun replay sürücüsüne aittir. Tuş isteği fullscreen veya format değişiminin gerçekleştiğini kanıtlamaz.
- `observe` gözlenen gerçek efektif değerleri `effective-controls.json` içine yazar. Alanlar `matrix.json` içinde listelenir. Senaryoya uygulanmayan değerler açık bir değerle kaydedilir. G10/1.0 gerçek canlı geçiş için aynı kayıtta `before-restart-controls.json` ve `after-restart-controls.json` bulunur. Bir ayarı güvenilir biçimde gözleyemeyen sürücü değer uydurmadan durur.
- `quit` normal kapanışı ister. `window-actions.ps1 -Action quit` pencerenin normal kapatma yolunu kullanır. Başarısız koşunun temizliği ayrı yapılır. Zorunlu sonlandırma başarılı test sonucu olamaz.

## Kare ve zaman kanıtı

PresentMon'un güncel display metadata, FrameType, DisplayedTime ve CPUStartQPC sütunları kullanılır. Collector sürüm/EXE hash'i, oturum adı, süreç başlangıcı, QPC penceresi, konsol çıktısı, OS olayları ve adaptör envanterini saklar. Günlükler yalnız ilgili byte aralığından kopyalanır; truncation/rotation/hata bilgisi korunur. Her girdinin hash'i ve boyutu, ayrıca manifestin SHA-256 mührü doğrulanır. Mühür bağımsız imza değildir.

1. `LEMMYLEVNI_FRAME103` üretim logunda geçerli PID/swapchain/QPC ve session/generation/viewport/render/present tam anahtarı gerekir. Requested/completed kaynaktan alınır. Tamamlama bilinmiyorsa null kalır. Aynı kayıttaki exact, resource state, producer-completed ve vendor-return ekran çıktısı yerine kullanılmaz. Ayrı host süreleri günlük kaynağıyla raporlanır.
2. CSV gerçek/generated/repeated türleri, gösterilmeyen NA satırları, belirsiz türler ve pozitif DisplayedTime örneklerinin ms dağılımı ayrı tutulur. Stok CSV'nin bazı derlemeleri NotSet/repeated türlerini Application diye yazabilir. Ham ETW kanıtı olmadığında CSV etiketleri “csv_displayed” kapsamındadır; verified displayed ve tek-kare oranı bilinmiyor kalır.
3. Ham ETW adaptörü varsa aynı capture loglarında `LEMMYLEVNI_DISPLAY103` olayları sağlanabilir. Tam eşleşme PID, zincir, CPUStartQPC, VidPnSourceId, LayerIndex ve **OS** PresentId ile yapılır. Her kayıtta ham real/generated/repeated türü, displayed boolean ve belgelenmiş bağlantı varsa beş parçalı `renderKey` gerekir. `LEMMYLEVNI_SCOPE103` bağımsız raw akışın process creation time, toplam çıktı sayısı ve sıfır lost-events/lost-buffers kanıtını taşır. `tests/test_acceptance103.py` içinde sentetik codec örneği vardır. Stok PresentMon bu iki ek log türünü üretmez. Mevcut sunum gözlemcisinin aggregate değerleri de tek tek grup kapanışı sağlamaz.
4. Grup sonu garantisi veren enstrümantasyon yoksa `groupClosed`/explicit closure varsayılmaz. Etiketli tek tek display'ler sayılabilir, tam grup oranı bilinmiyor kalır. Her render grubunun tek gerçek gösterimini ve bağlı generated üyelerini gözlemlemeden K02 hesaplanmaz. Kasıtlı scene-cut veya user-bypass dışında late, missing, düşük güven ve hatalı kaynak paydada kalır. %1,00 başarısızdır.
5. M01–M11 için eksik stage, fence, duration, source veya olay kapsamı sıfıra çevrilmez. Aynı scene/save, sürücü, HAGS/VRR/VSync, çözünürlük, model, passes, kalite, Fast ve Warm-up ayrıca karşılaştırılır. K01 adaptör envanterinin yanında kullanılan oyun cihazı tanığı gerektirir. Marker'lardan tek başına fiziksel başarılı kabul üretilemez.

`LEMMYLEVNI_STAGE103` kayıtları gerçek SDK, Destroy, fence bekleme ve native Release çağrılarının girişini ve çıkışını ayrı verir. Her kayıt PID, thread, çağrı kimliği, owner pointer, gerçek QPC ve gerçek sonuç alanını taşır. Henüz dönmeyen veya exception ile biten çağrıda dönüş kodu/success uydurulmaz. Analiz bunları `stage_timings` altında kendi çağrı kapsamıyla özetler; yakın timestamp veya eşit sayaçtan swapchain/render karesi bağı kurulmaz. Capture sonunda açık kalan çağrı ayrı sayılır; tamamlanmış bir süre gibi dağılıma katılmaz.

Kaynak sözleşmeleri ve sürüm ayrıntıları `docs/superpowers/specs/2026-11-26-v103-primary-contracts.md` ve `tools/presentation-observer/README.md` içindedir.

## 1.04 ölçüm ekleri

G12 sürücüsü varsayılan 50 resize/alt-tab/fullscreen istek döngüsü kullanır. Format-only resize, oyuna özel replay sürücüsünün sorumluluğundadır. K12 yalnız ham gözlem kapsamındaki `completedActionCounts` her dört eylem için en az 50 ise kapanabilir; istek logları tamamlanma tanığı değildir.

`LEMMYLEVNI_STAGE103.firstUse` açıkça biliniyorsa true/false, diğer durumlarda null olur. Daniel NR context oluşturma ve ilk gerçek public dispatch bu ayrımı üretir. Analiz ilk ve sonraki çağrı sürelerini ayrı verir; capture dosyasındaki ilk satırı soğuk başlangıç diye saymaz. Kapalı hostun iç Present hazırlığını bağımsız ölçtüğünü iddia etmez.

`LEMMYLEVNI_FRAME103.copyMemory`, gözlenen ve uygulamanın sahip olduğu GPU kopyalarının etkin/bekletilen byte sayıları, süreç ömrü tepe değerleri, gözlenen kaynak/yenileme ve ret sayaçlarını içerir. Model weight, toplam adapter VRAM ve proprietary vendor cache kapsamı değildir. Analiz çoklu swapchain değerlerini toplayıp çifte saymaz.
