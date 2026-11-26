# 1.03 GPU kaynak emekliliği ve bekleme bütçesi

## Uygulanan davranış

UI allocator kabulü artık gerçek fence'i yoklar; canlı yoldaki 5000 ms bekleme kaldırıldı. Meşgul, eksik fence, başarısız Signal ve cihaz kaybı durumunda allocator sıfırlanmaz. QueueIdle ve QueueIdleSet önceki marker, yeni marker ve bütün kuyruklar için tek mutlak bekleme bütçesi kullanır. Driver/Signal çağrısının kendi süresi bu yöntemle kesilemez.

DeferredRelease::EnqueueWhen koşulu tamamlandıysa yaş beklemez; tamamlanmadıysa geçen süre kaynağı bırakamaz. Başka eski Enqueue/Release yollarının yaş politikası korunur ve GPU kanıtı diye tanımlanmaz.

Ortak IFG kaynak kopyaları, FSR hudless kopyaları ve ham NGX proxy derinlik kopyaları GpuCopyRetirement103 güçlü COM sahipliğine alındı. Oluşturma, kaynak değiştirme, kapatma, ReleaseFeature ve proxy yıkımı bu sahipliği kullanır. Emekli karantinası 512 MiB/64 kaynakla sınırlıdır. Etkin kaynaklar bu sınırdan ayrı izlenir; mevcut sahiplerin sabit halkaları onları sınırlar. Normal yüksek çözünürlük/HDR ayak izi 512 MiB'ye düşürülmez.

Replacement eski kaynağın emeklilik alanını atomik olarak rezerve ettikten sonra yeni GPU tahsisine izin verir. Tahsis hatası rezervasyonu iptal eder ve eski pointer'ı korur. Yayın eskiyi karantinaya ve yeniyi etkin sahipliğe birlikte geçirir. Eşzamanlı değişimler kapasiteyi iki kez kullanamaz. Kapasite yoksa eski kaynak tutulur, etkilenen yeni tahsis reddedilir ve log yazılır; kalite/çözünürlük/pass/Fast değiştirilmez. NGX istenen depth kopyasını oluşturamazsa eski boyutlu kopyayla Evaluate'e devam etmez. ReleaseFeature başarısızsa kopyalar etkin sahibinde kalır.

Status alanları: bytes, activeBytes, retiredBytes, reservedBytes, active, retired, reserved, refusals, pressure. Başarısız emeklilik kaynağı işaretlenir; tahsis veya rezervasyon iptali baskıyı temizlemez. Aynı kaynağın sonradan başarılı emekliliği veya gerçek cihaz kaybıyla kaldırılması temizler. Yalnız kapasite doluluğu bayrağı collector gerçek kayıp kaldırması yaptığında açılır; başka işaretli kaynak varsa baskı sürer.

## Açık sınır

R03 tam bitmiş sayılmaz. Caller-owned liste henüz gönderilmemiş ve vendor başka queue'da tüketiyor olabilir. Bu karantina normal cihazda ikisinin de tamamlandığını varsaymaz. Kesin geri kazanım gerçek GetDeviceRemovedReason cihaz kaybı veya işletim sistemi süreç temizliğidir. Provider destroy CPU dönüşü kanıt değildir; yalnız context yeniden kurmak baskıyı gidermeyebilir. Tekrarlanan format/çözünürlük değişimleri VRAM tutabilir ve etkilenen yeni tahsisleri sonunda reddedebilir.

Etkin halkanın aynı nesnesine yeniden yazmanın son tüketiciyle sıralanması bu karantinanın kanıtı değildir. Shader_Dx12 pipeline/root-signature/constant-buffer ve FT_Dx12 iç buffer bırakmaları hâlâ kendi yaş politikasındadır. SCRecording/PresentDrawResources gibi fiziksel slot fence'ine bağlı mevcut yollar korunur. Bütün dokuz kaynak sınıfının bütün route'larda fence ile emekliye ayrıldığı söylenemez.

Bundled sl_dlss_g.h içindeki inputsProcessingCompletionFence ve lastPresentInputsProcessingCompletionFenceValue bu işte genel DLSSG kopyalarına bağlanmadı. Son tüketici fence'i de henüz gönderilmemiş bağımsız üreticiyi tek başına kapsamaz.

## Doğrulama

- test_gpu_retirement103.py: üç üretim grubu geçti. Gerçek RED ../v103-work/tests/gpu-retirement103-red-v2/: UI beklemesi, çift harcanan 75 ms bütçe, tamamlanan predicate'in yaşa takılması. Önceki derleme uyarıları davranışsal RED sayılmaz. GREEN: ../v103-work/tests/gpu-retirement103-verified/.
- test_gpu_copy_quarantine103.py: gerçek Book ve kaynak oluşturma/ReleaseFeature gövdeleri geçti. Çıktı ../v103-work/tests/gpu-copy-quarantine103-final3/. 10000 collector çağrısında kanıtsız bırakma yok; cihaz kaybı bırakması; 65'inci emeklilik reddi; 512 MiB üzerinde etkin HDR ayak izi; emekli byte sınırı; iki 256 MiB rezervasyon; iptal/tekrar; tahsis ve vendor hatasında eski kaynak; dolu bütçede GPU tahsisi çağrısı yok. Bu bölümün testleri uygulama sonrası yazıldı; davranışsal TDD RED iddiası yoktur.
- test_custom_fg_runtime.py 94/94: ../v103-work/tests/gpu-retirement103-custom-fg-final2/.
- test_fg_hud_lifetime158.py: 24 Present, yanlış/eksik UI 0; tahsis hata kontrolleri geçti.
- swapchain_queue_idle_140.py ve test_fg_sc_recording159.py: eski fence/timeout, dört fiziksel slot, 120 meşgul Present, bağımsız kuyruk, başarısız Signal ve allocator korumaları geçti. ASan/UBSan etkin; host ptrace nedeniyle LeakSanitizer detect_leaks=0. COM/event sahipliği ayrıca sayılır.
- Pinned Windows x64 clang-cl: IFGFeature_Dx12.cpp, FSRFG_Dx12.cpp ve Nvngx_DllProxy.cpp fsyntax-only exit 0. Log ../v103-work/tests/gpu-retirement103-syntax-final2.log.

Gerçek Windows sürücüsü, RX 9070 XT, oyun görüntüsü veya fiziksel ekran ölçümü yapılmadı. Tam ürün build'i ve paket kabulü ana entegrasyona aittir.
