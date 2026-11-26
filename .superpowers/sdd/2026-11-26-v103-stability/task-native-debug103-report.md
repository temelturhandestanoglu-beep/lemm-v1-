# R09 · Gerçek native motion/depth tanılaması

Modern SL2/native D3D12 girdileri artık yalnız menü adı olarak kalmıyor. Gerçek sahipli native Present öncesindeki `modernDebugPresent` çağrısı ayrı tanılama renderer'ına kesin frame/PCL/owner kaydını verir. Native motion, gerçek depth, kaynak frame kimliği ve SL reset bayrağı mevcut olduğunda gerçek girdiden çizilir. Native girişte tahmini hareket, confidence ve rejection üretilmiş gibi gösterilmez; bu kanıt yoksa shader `VERI YOK` çizer. Mevcut FFX/F5 yollarındaki yedi görünüm korunur.

## Kaynak ömrü ve GPU sahipliği

- `ONLY_NOW`: gerçek, hâlen açık ve gözlenmiş komut kaydı içinde `CopyTextureRegion` kaydedilir. Hem özgün oyun kaynağı hem sahipli kopya, mevcut `RecordingRetention` tarafından gerçek producer fence'e kadar tutulur. Callback sonrasında özgün resource accessor'ı kullanılmaz. Kaynak ve komut listesi cihaz kimliği eşleşmelidir.
- `UNTIL_PRESENT`: kesin owner Present sınırında, gerçek queue marker'ı sonrasında ayrı tanılama listesinde kopyalanır. Özgün resource gerçek tüketici fence'ine kadar `ResourceLease` ile tutulur; shader yalnız sahipli kopyaya bağlanır.
- Sekiz renderer slotunun her birinin allocator/list, SRV/RTV heap, PSO ve output/pass nesneleri ayrıdır. Tamamlanmamış veya device-removed fence slot tekrar kullanımına izin vermez. Execute sonrası başarısız Signal slotu karantinaya alır; exception yolunda da kaynaklar unsubmitted diye bırakılmaz.
- Kaynak durumu SL'nin bildirdiği durumdur; bağımsız barrier izlemesi olarak sunulmaz. Kopya sırasında geçişler bu durumdan yapılır ve özgün durum geri yüklenir.
- Hareket ölçeği SL `mvecScale × etiket alt dikdörtgeni çözünürlüğü` olarak işareti korunarak uygulanır. 3D/unknown convention, geçersiz ölçek, çok mipli kaynak veya desteklenmeyen format bilinmeyendir. R32 ve R16 device-depth aileleri desteklenir; packed D24/S8 plane kopyası kanıtlanmadığı için reddedilir. Depth linearize edilmeden ham cihaz değeri gösterilir.
- FG kapalıyken mevcut kesin input sözleşmesi varsa debug-only Present görselleştirme yapar. SDK Present, SDK etiketleme, FG activation veya NR ayar değişikliği bu metodun parçası değildir. SL kaynak kolektörünün mevcut authorized callback davranışı değişmez.

## Doğrulama

`../v103-work/native-debug103/` altındaki kanıtlar:

- `callback-direct-final/results.json`: 15/15 üretim kolektörü, gerçek kopya gövdesi ve slot fence politikası; CPU D3D12 sınırları, UBSan. Callback'ten sonra aynı listede oyun kaynak içeriğinin değişmesi, destination retention, Reset öncesi/sonrası, yanlış queue, FG off, unknown 3D, crop/scale/reset, unsupported packed depth, eski frame, owner yokluğu, recording mismatch, pending consumer, failed Signal ve desteklenmeyen command-list türünde tanılama komutu yazılmaması sınanır.
- `sl-regression-final/results.json`: 17/17 mevcut native kaynak ömrü regresyonu.
- `sl-adapter-direct-final.log`: mevcut saf tablo, actual adapter, gerçek SL hook/forwarding, submission seams ve Fix1 batch/duplicate senaryoları geçti. Fixture'daki eski duplicate D3D12 enum değerleri ortak native CPU sınırından alınacak şekilde düzenlendi; assertion kaldırılmadı.
- `shader-verified/results.json`: Microsoft `cs_5_0` kaynak/DXBC eşleşmesi; yazılımsal llvmpipe/Vulkan üzerinde yedi görünüm, eksik veri, native crop ve işaretli hareket ölçeği, native reset readback.
- `graphics-sm5/results.json`: renderer'ın tam üretim vertex/pixel shader dizgileri Microsoft `vs_5_0` ve `ps_5_0` ile derlendi. Derleyici hostu yalnız seçilen shader stage bakımından uyarlanır; Microsoft DLL değiştirilmez.
- `syntax-rtv-final/results.json`: `Streamline_Inputs.cpp`, `menu_overlay_dx.cpp` ve `FG_Hooks.cpp`, Windows SDK/MSVC başlıklarıyla temiz derlendi. Native renderer yalnız RTV olarak kullanılabilen gerçek backbuffer'a çizer.

## Son entegrasyonda eski fixture uyumu

Yeni native owner ve Frame103 dış sınırları eski testlere eklendi. Üretimden çıkarılan fonksiyonlar ve eski assertion'lar değiştirilmedi. `fg_lifecycle_boundary103.h`, provider admission/telemetry odaklı fixture'larda hiç native owner kaydı olmadığını ve trace'in ayrı bir sink olduğunu açıkça modeller; bu testlerden yeni owner veya metrik doğruluğu iddiası çıkarılmaz.

- `mochi-fixture-first/results.json`: 93 davranış senaryosu + derleme, tüm komutlar exit 0.
- `dlssg-fixture-first/results.json`: 21/21 interval senaryosu, UBSan.
- `safety-fixture-first/results.json`: 75/75 admission/alias/paused/dynamic/rearm senaryosu, ASan+UBSan (`detect_leaks=0`).
- `nonblocking-fixture-first/results.json`: 44/44 nonblocking admission senaryosu, ASan+UBSan (`detect_leaks=0`).
- `swapchain-interfaces-final.log`: üç gerçek wrapper constructor/Present/Release yolu geçti. Bu fixture gerçek `OwnerRegistry` ve üretimden çıkarılmış gerçek TLS PresentScope/NativeForwardScope kullanır; yalnız canonical COM kimliği Native test ledger'ından gelir. Owner/alias kaydı, Present bitişi ve son Release sonrası kayıt kaldırma ek assertion'larla doğrulanır. LeakSanitizer devre dışıdır.

Bunlar fiziksel Windows/D3D12 sürücüsü, vendor runtime veya scan-out testi değildir. NativeMotionPair guide encoder'a native kaynak aktarıldığı iddia edilmez; bu değişiklik tanılama içindir. Modern FrameBundle Color receipt kapsamı ayrıca açık kalır. Veri olmayan/opak SL1, global-only veya farklı provider yoluna sahte kimlik eklenmez.

Paylaşılan `FG_Hooks.cpp` dosyasındaki tek yeni tanılama hunk'ı, gerçek forwarding lambda içinde `xefg::NativeForwardScope` sonrasındaki `modernDebugPresent` çağrısıdır; bütün dosyanın commit'i kök entegrasyonuna bırakıldı.
