# B1 — ANR ve Nvngx FG süreç kapanışı

**Durum** İlk ürün revizyonu hedefli doğrulamadan geçti. Pinned 1.1.5 tabanında 24 işlevsel RED, güncel kaynakta 72/72 GREEN, normal ve Daniel doğrulama yollarında 36/36 gözlem eşitliği. Dört mevcut fixture toplam 142/142 geçti. Değişen üretim birimi Windows x64 hedefi için Linux üzerinde çapraz derlendi. Tam 53 CPU grubu ve yayın işlemleri kontrolöre ait. Windows, fiziksel GPU ve oyun çalıştırılmadı.

## Değişiklik

Kabul edilmiş başlangıç `1c408a030db862894eff06526803f7a72e9069f5`, ağaç `c53fcb53bf451661eb9cf025772a69a7b5777f0a`. RED kaynağı `b885f390ef6a8266ad364555c2e809855eb46ef7`, ağaç `b937e4c86efee330409c3d29990e09e9afa860a1`. `Nvngx_FG.cpp` iki başlangıçta aynı baytlara sahipti.

- `OptiScaler/framegen/nvngx/Nvngx_FG.cpp:6,20–30` açık KernelBase proxy include ve `IsProcessExiting()` eklendi. İlk kullanımda `ntdll.dll` içindeki `RtlDllShutdownInProgress` işaretçisi bir kez çözülür. Yerel `State::Instance().isShuttingDown` true iken Rtl çağrısı kısa devre edilir. State false iken mevcut export her çağrıda yoklanır. Koruma varsayılan olarak çalışır.
- `Nvngx_FG.cpp:321,334,604,617` D3D12 ve Vulkan `Shutdown` ile `Shutdown1` akışları gerçek `getProvider()` çağrısını ve ardından eksik sağlayıcıdaki `Fail` dönüşünü korur. Sağlayıcı varsa çıkış bayrağı `Success` döndürür ve hedef Shutdown çağrısını atlar. Sağlayıcı tür kontrolü için yapılan `getType()` bu sırada gerçekleşebilir.
- `Nvngx_FG.cpp:401,715` D3D12 ve Vulkan `ReleaseFeature`, çıkışta ilk dalda `Success` döndürür. Böylece sağlayıcı araması, sağlayıcı mutex'i, kayıt araması, kayıt mutex'i, tanıtıcı mutex'i, native Release ve kayıt silme atlanır.
- Bağımsız test `tests/test_nvngx_process_exit.py` ile `tests/nvngx_process_exit.cpp.in` eklendi. Mevcut ANR fixture'ında normal akışın eksik Rtl export sınırı tanımlandı. XeSS fixture'ı yeni gerçek yardımcıyı çıkarıp aynı eksik export sınırını sağlıyor. İki mevcut fixture'ın davranış doğrulamaları korunuyor.

## Komutlar ve sonuçlar

Aşağıdaki komutlar `/workspace/lemmylevni-src` altında çalıştırıldı. Kanıt kökü `/tmp/lemmylevni116-evidence/B1`.

| Komut | Sonuç | Ham kanıt |
| --- | --- | --- |
| `python3 tests/test_nvngx_process_exit.py --baseline --out /tmp/lemmylevni116-evidence/B1/red` | Üretim düzenlemesinden önce derleme 0, süreç çıkışı 1. 68 vakadan 44 geçti ve 24 beklenen davranış farkı yakalandı. | `red/compile.log`, `red/cases.log`, `red/results.json` |
| `python3 tests/test_nvngx_process_exit.py --compare /tmp/lemmylevni116-evidence/B1/red/results.json --out /tmp/lemmylevni116-evidence/B1/green` | İlk ürün revizyonunda derleme 0, süreç çıkışı 0. 72/72 geçti, 36/36 gözlem eşit. | `green/compile.log`, `green/cases.log`, `green/results.json` |
| `python3 tests/test_custom_fg_runtime.py --out /tmp/lemmylevni116-evidence/B1/custom-fg` | Çıkış 0, 94/94 mevcut ANR/NGX sağlayıcı vakası geçti. | `custom-fg-summary.log`, `custom-fg/results.json` |
| `python3 tests/test_xess_supplied22.py --out /tmp/lemmylevni116-evidence/B1/xess-supplied` | Çıkış 0, 20/20 mevcut XeSS ve kayıt sahipliği vakası geçti. | `xess-supplied-summary.log`, `xess-supplied/results.json` |
| `python3 tests/test_ngx_retirement_s12_provider.py --out /tmp/lemmylevni116-evidence/B1/daniel-provider` | Derleme 0, çıkış 0, 11/11 mevcut Daniel oturum ve sağlayıcı doğrulaması geçti. | `daniel-provider-summary.log`, `daniel-provider/results.json` |
| `python3 tests/test_daniel_shutdown_routes.py --out /tmp/lemmylevni116-evidence/B1/daniel-routes` | Derleme 0, çıkış 0, 17/17 mevcut public D3D12 Shutdown yol testi geçti. | `daniel-routes-summary.log`, `daniel-routes/results.json` |
| `python3 -B /tmp/lemmylevni116-evidence/B1/cross-check.py` | Güncel `OptiScaler.vcxproj` Release x64 bayrakları, sabitlenmiş clang/Windows SDK ve yerel tarifin başlık eşlemesi ile tek `Nvngx_FG.cpp` birimi derlendi. Çıkış 0, derleyici günlüğü boş, COFF nesnesi 1.405.784 bayt. Link ve PE çalıştırması yapılmadı. | `cross-compile.json`, `cross-compile.log`, `cross-summary.log` |
| `git diff --check` ve kaynak baytı karşılaştırması | Çıkış 0. Eklentilerin çıkarıldığı üretim kaynağı iki başlangıcın Git blob baytlarıyla aynı. | `source-review.json` |

Fixture hazırlığındaki ilk derleme eksik NGX bildirimi ve Linux `shared_mutex::native_handle()` dönüş türü nedeniyle reddedildi. Bu hazırlık hatasının günlüğü `fixture-compile-preflight/compile.log` altında ve işlevsel RED sayısının dışında. SDK bildirimleri gerçek `nvsdk_ngx.h` üzerinden alındı ve native tanıtıcı adresi `void*` olarak gözlendi. İlk çapraz derleme hazırlığında tarifin modül yolu eksikti. Sonraki hazırlık, resmi tarifin commit edilmiş bayt önkoşulunda durdu. Bağımsız tek birim derlemesi çalışma ağacının kaynak hash'ini ve gerçek clang çağrısını `cross-compile.json` içinde kaydetti. Ürün kodunu ikinci kez düzenlemek gerekmedi.

## Davranış kanıtı ve sınırlar

- Altı tam üretim gövdesi, gerçek `getProvider`, gerçek `findHandle` ve `registerHandle`, özgün handle yapısı ve registry bildirimleri, `D3D12_ValidateDanielShutdown` ve güncel çalıştırmada gerçek `IsProcessExiting()` derlendi. Taban gövdeleri `git show <b885>:<path>` ile doğrudan Git nesnelerinden alındı. Aynı test sürücüsü ve C++ fixture kullanıldı. Kaynak, imza, satır, gövde, test girdisi, üretilen birim ve SDK başlığı hash'leri RED ve GREEN JSON'larında kayıtlıdır.
- ASan ve UBSan çalıştı. CPU runner'da LeakSanitizer devre dışıydı. Win32 çağrı kuralı/loader export sınırı, D3D12/Vulkan cihaz kimlikleri, sağlayıcı DLL çağrıları ve Stateful Config/format/ImGui yüzeyi fixture sınırıdır. `KernelBaseProxy`'nin gerçek inline getter'ları sahte Win32 callback'lerine bağlandı. Sağlayıcının altı iletim çağrısı, bağımsız tür sorgusu, argüman kimliği ve sonuçları kaydedildi. Soğuk gerçek sağlayıcı keşfi ve DLL detach çalıştırılmadı.
- Kayıt gerçek `std::map` ve `shared_ptr` kullanır. `pthread_mutex_lock` ve `pthread_rwlock_wrlock` gözlemleri gerçek kilit çağrısına gider. Adrese göre sağlayıcı, kayıt ve tanıtıcı kilidi girişleri ayrı sayılır. Exit'teki iki `ReleaseFeature` sağlayıcı mutex'i başka gerçek CPU thread'inde tutulurken tamamlandı. Normal başarı yolu iki API'de `1/2/1` giriş üretti. Başarılı normal bırakma native alanını sıfırlar, yalnız hedef kaydı siler ve test sahibi bırakılınca gerçek `weak_ptr` sonlanır. Çıkış vakalarında native alan, kayıt ve tanıtıcı sahipliği korundu.
- RED 24/32 kapanış vakasında 1.1.5'in eski hedef iletimi, sonuçları ve Release kilit/kayıt etkileri gözlendi. 8/32 eksik veya uyuşmayan sağlayıcılı Shutdown vakası tabanda da doğru `Fail` verdi. GREEN 32/32 kapanış vakası geçti. İki çıkış kaynağı (State ve Rtl değeri 2), altı giriş noktasının her birinde sınandı.
- 32 normal vaka iki sürümde de geçti. Hedef çağrı, hata/başarı, argüman, üç kilit sayısı, registry üyeliği ve native alan/owner gözlemleri birebir eşleşti. Dört Daniel doğrulama vakasında sonuç, kimlik, çağrı ve yönlendirme gözlemleri de eşleşti. Ayrı dört yardımcı süreci eksik export, eksik modül, önbellekteki export işaretçisi, sıfır/sıfır dışı dönüş ve State kısa devresini sınadı. Eksik veya uyuşmayan sağlayıcıda Shutdown gövdesinin helper'ı yoklamadığı her iki sürümde ölçüldü.

## Özdenetim ve kaynak hash'leri

`source-review.json`, 1 include, 1 helper bloğu ve 6 erken dönüş çıkarılınca kalan tüm üretim dosyasının kabul edilmiş başlangıç ve 1.1.5 ile aynı olduğunu doğrular. `D3D12_ValidateDanielShutdown` tam gövde SHA-256 değeri her iki çalıştırmada `85f9c1327eed662e3682b3445c4782b36004da72cca312a9a407f79341bfe8c2`. `getProvider`, `findHandle` ve `registerHandle` gövde hash'leri de aynı. Üretim tarafındaki tek değişiklik GPL OptiScaler çeviri biriminde. Daniel ve MIT Mochizuki kaynakları ile `HostProgress::Call` ve `GuideProgress::Call` sarmalayıcılarına ilişkin fark yok.

| Değişen dosya | Güncel SHA-256 |
| --- | --- |
| `OptiScaler/framegen/nvngx/Nvngx_FG.cpp` | `ccde48efefe8eebc1f7da9dd16c617777b9f3fb38435e5dea747cf700ff52c7e` |
| `tests/custom_fg_runtime.cpp.in` | `961ff0eff92c6f28df4d3c152c297830fe20c3dc220408c82d2778dd4e880b12` |
| `tests/nvngx_process_exit.cpp.in` | `a04beb57276270b8c382652ecf856fa7c4543f4cfd8626a2bd69b17ebef8b8ca` |
| `tests/test_nvngx_process_exit.py` | `8b2013616f4e97a3a0b8fc7f9a4979099c9ecbfbdf10de0f9014c55c999a2de0` |
| `tests/test_xess_supplied22.py` | `be98385ce4f0e36706a8c233d699f191c72ceae09caf439e83bcfd7cf5c19ff5` |
| `tests/xess_supplied22.cpp.in` | `dd745f94f728408bd190b0006942fad69007942960f2f19fbd6c18eeba39233a` |

Üretilen test ikilileri ve çapraz derleme nesnesi kaldırıldı. Ham kanıt en fazla 200.000 bayt/dosya ve toplam 2.000.000 bayt sınırlarının altında.

## Upstream kaydı

`Ported-from: optiscaler/OptiScaler@5e01ef4817011e950794f70b1fe5315fbd3e5059 (adapted)`

- **Alınan parçalar.** Kapanış algılama helper'ı ve dört Shutdown koruması. İki Release guard'ı yerelde fonksiyon başına taşındı. Upstream sürümünde ham tanıtıcı dönüşümünden sonra, tanıtıcı mutex'inden önce geliyordu. Yerel sürümde `getProvider` sağlayıcı mutex'i ve `findHandle` kayıt mutex'i bulunduğu için ikisinden de önce gelir. İhtiyaç duyulan KernelBase proxy include yerelde açıkça eklendi.
- **Atlanan parçalar.** İki Release hunk'ının upstream ham tanıtıcı/değişken yerleşimi ve bu yerleşime ait yorumlar. Yerel registry, `shared_ptr` sahipliği ve normal silme akışı korundu. Upstream'den başka fonksiyon veya commit alınmadı.

[OptiScaler upstream commit](https://github.com/optiscaler/OptiScaler/commit/5e01ef4817011e950794f70b1fe5315fbd3e5059)
