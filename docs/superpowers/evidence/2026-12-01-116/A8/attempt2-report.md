# A8 ikinci ve son üretim adayı

**Uygulayıcı sonucu:** A8 hedefi **134/134**, mevcut F5/E2 kapalı davranışı **68/68** ve C3 durum satırı **20/20**. İkinci aday kaynakları donduruldu. Bağımsız inceleme ve tam CPU 53 kontrolörün kabul aşamasında. İlk adayın reddedildiği durumlar aşağıda ayrı, ham sonuçlar iki aday için de korunuyor.

## Düzeltme

1. Soğuk başlatma veya canlı devir sırasında gerçek `MochizukiNrPrepareModel` hazırlık çağrısının son bellek kararı, oturuma ait güncel ve kilitli bir durum metnine yazılır. `PrepareFrameImpl`, gerçek `EnsureNetwork` veya `MakeGeometry` sonucunda oluşan nedeni aktarır. Sonuç başarılıysa ya da güncel neden başka bir durumsa aktif metin temizlenir. Reclaim önizlemesi bu metne yazmaz. `GetStatus` bu kopyayı döndürür. Runtime `RememberError`, `GetLastError` ve `GetInfo.last_error` tarihçeleri kullanılmaya devam eder. Aktif uyarı bunlardan yenilenmez.
2. Soğuk ve canlı hazırlıkta mevcut host akışı `PrepareModelWorker → Prepare → RefreshRuntimeStatus → SDK GetStatus → RuntimeStatus` yoluyla seçilen Mochizuki adayının güncel ret nedenini iki arayüze ulaştırır. Hazırlık sırasında route `Off` kalabilir. Present, sahibi `Create` aşamasında ve istek hâlâ güncelse uyarıyı gerçek durum yayınına ekler. Pre-SR, bekleyen facade için aynı `RuntimeStatus` kopyasını yalnız ilgili istek nesli etkinse okur. Başvuru kapanırsa veya source değişirse pre-SR uygunluk nesli silinir. Bu kopya kaydı değiştirmez ve model hazır sayılmaz.
3. Etkin host'ta mevcut gerçek `Status()` nedeni kullanılır. İki yüzey de, güvenilen runtime ret metninden gereken/kalan sayısal MB değerini alıp aynı Türkçe uyarıyı üretir. NR menüsü mevcut `AmdBridge::Status()` çağrısını sürdürür. FPS, mevcut Lemmylevni durum satırı ve NR açıkken uyarıyı ekler. Gözlem tarihçesi `observationDetail → NrContinuity.lastProblem` tanı işlevinde kalır. `RecoveryMargin` ayrı açıklaması korunur.
4. İlk adaydaki `LmxxfBackend.cpp` ekleri geri alındı. `LmxxfBackend.cpp` ve `LmxxfBackend.h` 8a602c3 ve gerçek E2 cb755caca tabanlarıyla bayt eşit. E2'nin tam ortak dosya önkoşulu değişmedi. Etkin kayıt kaynaklarının çözünürlük ve toplam bütçe içeren özgün `VramAdmits` gövdesi de pinned 1.1.5 ile aynı hash'e döndü.
5. FPS'nin pre-SR yolu günlüğün `messageMutex` kilidini beklemez. Try-lock başarısızsa o çizimde uyarıyı atlar. Kilit boşsa var olan bağımsız köprü mesajının önceliği korunur. Present zaten yayımlanmış durumun CPU kopyasını okur ve yayıncı mevcut try-lock davranışını sürdürür.

Tek ürün denemesi olarak dondurulan bu ikinci aday yeni retry/probe, GPU işlemi, DLL çağrısı, çözünürlük veya varsayılan değişikliği eklemez. `Owner::Preparing` yalnız mevcut `Create` ve istek eşitliğini okur. İlk adayın uyarı metni dönüşümünün çalıştırıldığı yer ve soğuk hazırlık taşıyıcısı değişti. A8 özgün düzeltmedir, upstream kod veya Ported-from yok.

## Ham kanıt ve komutlar

Çalışma dizini `/workspace/lemmylevni-src`. `E=/tmp/lemmylevni116-evidence/A8/recovery-run`. Komutlar `source /workspace/lemmylevni-tools/build-env.sh` ortamında, `ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 PYTHONDONTWRITEBYTECODE=1` ile çalıştırıldı. Test sonuçlarının JSON, derleyici ve çalıştırma komutları kendi alt dizininde mevcut. Ana fixture GCC 14.2.0 ve ASan/UBSan ile derlendi.

| Komut | Çıkış ve sonuç |
|---|---|
| `python tests/test_nr_oom_recovery25.py --source-ref b885f390ef6a8266ad364555c2e809855eb46ef7 --out "$E/expanded-pinned115-red"` | Derleme 0 ve yürütme 1. Ürün değişikliği öncesi 86/134 geçti, 48 hata. |
| `python tests/test_nr_oom_recovery25.py --source-ref 7448634bf4e35fcf60cb7366f1bd1bd81e91fc7b --out "$E/expanded-candidate-1-red"` | Derleme 0 ve yürütme 1. Ürün değişikliği öncesi 101/134, 33 hata. |
| Aynı iki sabit kaynak, çıktı son eki `-replay`, ayrıca `--source-ref 8a602c3057f766f2ecd71764887619c24d41619b --out "$E/expanded-prior-red-replay"`. | Son fixture baytlarıyla her derleme 0, her yürütme 1. Pinned 86/134, ilk aday 101/134 ve kabul edilmiş prior 86/134. |
| `python tests/test_nr_oom_recovery25.py --out "$E/expanded-candidate-2-green-checked"` | Derleme 0, yürütme 0, 134/134. |
| `python tests/test_f5_auto_ffx115.py --out "$E/f5-candidate-2"` | 0, beş sözleşme, ünite ve 68/68 eski gerçek E2 kapalı karşılaştırması. |
| `python tests/test_status_line114.py --out "$E/status-line-candidate-2"` | 0, 20/20. |
| `python tests/test_overlay_1471.py --out "$E/overlay-candidate-2"` | 0, 11/11. |
| `python tests/nr_vram_replacement136.py` | 0. |
| `python tests/test_nr_prepare2381.py --out "$E/prepare-candidate-2"` | 0, 41/41. |
| `python tests/test_nr_live_adapter2381.py --out "$E/live-adapter-candidate-2"` | 0, 18/18. |
| `python tests/test_nr_source_ownership103.py --out "$E/source-ownership-candidate-2"` | 0, 15/15. |
| `FSR_ADMISSION_1472_OUT="$E/fsr-admission-candidate-2" python tests/test_fsr_admission_1472.py` | 0, 76/76. Kesit yürütücüsü yeni hazırlık parametresine uyumlandı. Var olan assertions korundu. |
| `python tools/generate-turkish-catalogue.py --check` | 0. |
| `g++ -std=c++20 -O1 -g -pthread -no-pie -fsanitize=address,undefined -fno-sanitize-recover=all "tests/$test.cpp" -o "$temp/$test"`. `test` sırasıyla `nr_continuity` ve `turkish_dynamic_status`. Derlenen iki ikili çalıştırıldı. | 0, iki PASS. Ham `locale-continuity-candidate-2-driver.log`. |
| `git diff --check` | 0. |

Test hazırlığındaki `expanded-candidate-1-test-dev` koşusunda, Windows'taki `FreeLibraryAndExitThread` yerine kullanılan fixture stub'ı dönüşsüz davranmadığı için UBSan durdu. Stub thread sınırında düzeltildi. İlk çalışma ağacı GREEN çağrısında `@GEOFRAME@` işaretçisi yeni satırdan etkilenip derleyiciye ulaşmadı. Ürün değişmeden extraction anchor düzeltildi. Her iki hazırlık sonucu ham dizinde ayrı durur. Hiçbiri davranış RED'i veya GREEN sayılmadı.

RED ve GREEN yeni kurtarma ortamında çalıştırıldı. Eski executor hamları kayıp. `/tmp/a8-recovery/observed.md` eski gözlem kaydıdır. İlk adayın yeni hamları, bağımsız inceleme karşı örneği ve ikinci aday kanıtı birbirine karıştırılmadı. İlk aday gerçek A8 aktif yolunda 89/89 geçmişti, ancak genişletilmiş dört Prepare cold/live vakası SDK cache'inde `mochizuki idle` görüyordu. F5 ilk adayı `LmxxfBackend.cpp` önkoşulu nedeniyle 0/68 olarak bildirdi, 68 kıyas başlamamıştı. İkinci adayda aynı guard geçti ve 68 kıyas gerçekleşti.

## Eşitlik ve test sınırları

- Aynı son fixture ile yapılan dört çalışma arasında **408** satırlı **14.307 B** standart retry izi ve **14** satırlı A8 olay izi bayt eşit. SHA-256 sırasıyla `069c127d595f0d729a1ec2620aa425edf91ea50070a27d5e3d4f6b8828317a0b` ve `cd845b970c622e296073b8aa4b9bee6e1f3717aec334706b4a79eae0d44daece`. Hold anahtarı, deadline, budget/probe/attempt zamanları, build ve sahiplik/release sayaçları bu izde. Eski OOM ve geometri assertion'ları dört koşuda da geçti.
- **194** kaynak/başlık SHA-256 girdisi gerçek Git bloblarına veya aday çalışma dosyalarına karşı yeniden doğrulandı. Çıkarılan gerçek gövde hash'leri, test hash'leri, değişen kaynak SHA'ları, raw stdout/receipt referansları ve her komutun çıkış kodu `docs/superpowers/evidence/2026-12-01-116/A8/attempt2-targeted.json` ve ham `receipt.json` dosyalarında.
- İki final-image ve iki pre-SR senaryosunda gerçek worker, gerçek SDK ret nedeni ve mevcut host cache yenilemesi çalıştı. Route hazırlıkta `Off/Create` kaldı. Worker TLS hata metni UI thread'inin TLS sentinel'ini değiştirmedi. Daha sonra gerçek Admit yeni build başlattı. Belgelenmiş **500 ms minimum host cache yenileme aralığı** değiştirilmedi. Eski pending uyarı yeni SDK kopyası alınana kadar görülebilir. İlk yeni başarılı refresh ve Present yayını sonrasında menü/FPS temiz. Etkin yolun ayrı testi try-lock altında bir yayını kaybedip sonrakinde uyarıyı temizliyor.
- Ürün gövdeleri: Gate, Hold, Recover ve EnsureNetwork, PrepareFrame'in ilgili karar ve sonuç bölümleri, SDK PrepareModel export ve GetStatus, host worker, host Prepare sınıflandırması, RefreshRuntimeStatus'un GetStatus/cache bölümü, gerçek Owner geçişleri, pre-SR aktif durum yayını, Present hazırlık uygunluğu ve status kompozisyonu, AmdBridge sağlayıcıları, iki UI çağrısı ve gerçek locale callback'i. Test, tam Windows model hazırlığı ve çizim başlatmaz. Native saat, D3DKMT, ayırma/devreye alma, Windows COM/thread başlatma sınırı, host oturum önkoşulları, GetInfo'nun bağımsız tanı kolu, GPU kayıt ve ImGui raster sonu kontrollü CPU sınırlarıdır.
- `retention-attempt2.json` temizlenen 11 geçici ELF ikilisini ve 246.467 B üretilmiş F5 baseline başlığının iki kayıpsız parçasını kaydeder. Ham log ve JSON'ların tamamı korunur. Fiziksel ham dosya başına 200.000 B sınırı doğrulandı. Tracked kanıta büyük ham çıktı kopyalanmadı.

## Öz inceleme ve kabul sınırı

- Kritik hazırlık boşluğu, gerçek worker'ın sahiplik hâlâ Off iken yayımladığı dört CPU vakasında yeniden üretildi ve adayda geçti. Eski hazırlık uyarısı bir oturum ve bağlı istek yolunun mevcut SDK durum yenilemesine tabidir.
- Önemli F5 kaynak önkoşulu giderildi. Host dosyalarının bayt eşitliği hem 8a602c3 hem cb755caca için doğrulandı.
- Küçük FPS I/O kilidi bağımlılığı, pre-SR günlük kilidi tutulurken çizimin beklemediği CPU vakasında giderildi. O çizimde uyarının atlanabilmesi bilinçli ve log precedence aynıdır.
- Küçük çözünürlük/bütçe tanı kaybı giderildi. İlk tarihteki 2440/0, 701/123 ve doyurulmuş 64-bit ihtiyaç metinleri TLS ve host durumunda bire bir eski tanıyı, kullanıcı yüzeyinde hedef Türkçeyi veriyor.
- Ürün/fixture düzeltme diff'i proof eklerinden önce **50.716 B**. Windows derlemesi/çalışması, fiziksel GPU, oyun ve CoH3 üzerinde doğrudan izleme yapılmadı. Bu uygulayıcı full CPU 53, stage, commit ve push çalıştırmadı. Bağımsız kabul incelemesi bekliyor.
