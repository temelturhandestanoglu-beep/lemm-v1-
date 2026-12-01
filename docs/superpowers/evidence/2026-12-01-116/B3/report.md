# B3 — GERİ ALINDI

İki kabul denemesi sonunda B3 kabul edilmedi. `git revert --no-commit eef31f0fbb316cc549350d86778786f7a9a77665` başarıyla çalıştırıldı. Üretim, test ve paketleme dosyaları kabul edilmiş B2 commit'i `381ff1142141771ad115b4a708df674f6c9e4960` ile tekrar eşit. B3 davranışı son sürüme alınmadı. Bu dizinde yalnız deneme ve geri alma kanıtı kalır.

- İlk işlevsel aday: 44/46, iki geç dış-referans hatası.
- İkinci aday: mevcut hedefli kümede 46/46; sabit 1.1.5 nihai fixture tekrarında 20/46, beklenen 26 RED.
- İkinci adayın genel CPU koşusu: 53/53, iki worker, 913.810 saniye, kaynak değişmedi.
- Bağımsız inceleme: 0 Critical, 4 Important, 0 Minor. Gecikmiş son Release yeniden edinilmiş zinciri bırakıldı işaretliyor; sıfır SDK tabanında bizim pin XeFG Destroy'u engelliyor; aynı COM nesnesinin diğer arayüzündeki son Release kayboluyor; kalan pinin statik yıkımı DLL kapanışında COM çağırıyor.
- İlk üç sorun tekil CPU karşı örneklerinde yeniden üretildi; her vaka bir kez çalıştı ve exit 1 verdi. Dördüncü bulgu kaynakta kapanış çağrı yoluyla doğrulandı. Windows çökmesi veya gerçek SDK davranışı ölçülmedi.
- Geri alınmış son ağacın tam 53 grup sonucu, commit/ağaç kimliği ve uzak bayt doğrulaması yama dalındaki `checkpoints/B3.json` kaydına bağlanır. Bu, üçüncü üretim denemesi değildir.

`review.md` incelemeyi, `review-results.json` özgün üç komut/çıkış/çıktıyı, `review-focused.cpp` üretilmiş gerçek-gövde fixture'ını korur. `review-generate.py` reddedilmiş adayın test sürücüsüyle çalışacak tarihsel üreticidir; final checkout'ta kaldırılmış B3 sürücüsünün mevcut olduğu iddia edilmez. `targeted.json` ve aşağıdaki uygulayıcı raporu reddedilmiş ikinci adaya aittir. İçlerindeki kabul bekliyor ifadeleri bu tarihsel aşamayı gösterir.

## Reddedilmiş adayın özgün uygulayıcı raporu

# B3 uygulama raporu

**DONE_WITH_CONCERNS.** İki create girişinde gerçek IFG yeniden kullanımı, native son Release ve iç içe resize, son CPU fixture'ında 46/46 geçti. B3 için üretim adayının 53 grup kapısı, incelemesi, commit/yama yayını ve uzak geri okuması denetleyicidedir.

## Taban ve alınan parçalar

RED tabanı `kaynak/1.1.5` → `b885f390ef6a8266ad364555c2e809855eb46ef7`, ağaç `b937e4c86efee330409c3d29990e09e9afa860a1`. Uygulama başlangıcı kabul edilmiş B2 `381ff1142141771ad115b4a708df674f6c9e4960`. Hook ve fixture değişiklikleri çalışma ağacında. Git index, ref ve uzak depo üzerinde işlem yapılmadı.

`Ported-from: janblade/OptiScaler-F5-DLSSNR-Multipass@69db48b428003ad9ebd44d5a70ace26fd4723382 (adapted)`. Bu commit kaynak olarak `optiscaler/OptiScaler@5f1682efaccf7c81c93cfc1a867deebdd1d70d3e` bildiriyor.

- Gerçek FSRFG/XeFG provider türü ve seçili çıktı eşleşince yeni yayınlanan zincirin sağlayıcı taban referans sayısı tek dengeli COM ölçümüyle kaydedilir. Oyun tarafının son Release'i tabana ulaştığında tutulan zincir işaretlenir. SDK'nın native tabanı sıfırsa hook'un ayrı sahip olduğu tek referans kayıtta tutulur. Başarılı yeniden kullanımın tek caller AddRef'i zaten `IFGFeature_Dx12::CreateSwapchain/1` tarafından alınır. Üst katmandaki ikinci AddRef kaldırıldı.
- Başka HWND/kuyruk veya başarısız retained reuse, köprü/sağlayıcı kabulünden ve yakalanmış kuyruk beklemesinden sonra yalnız eski sağlayıcının bağlamını bırakır. Başarısız resize ardından emekliye ayırmadan önce sahip kuyrukları tekrar beklenir. Bağlam bırakılıp provider sonucu olumluysa tek yeni FG oluşturma denenir. Yeni zincir yeni kuyrukları yayımlar. Salt reuse eski kuyruk setini korur. Oluşturma kuyruğunun canonical COM kimliği, ResizeBuffers1 ayrı kuyruk seti yayımlasa da eski oluşturma kuyruğuna sahip setle birlikte saklanır.
- Eski bağlam bırakılırken sonradan AddRef alan dış bileşenin referansı kalır. Eski nesnedeki son dış Release, yeni zincirin State kaydını silmez. Host detach ayrı tutulan hook referansını salar. Restore kayıtlı yaratım kuyruklarını ve SDK tabanını doğrulanmış geri kazanılan alias'a aktarır.
- `ResizeScope` iki FG resize gövdesinde aynı thread için tek mutex sahipliği sağlar. Native forward boyunca owner 6677/6678, wrapper owner 3, owner 7 ile engellenen senkron pencere mesajı ve mutex-kapalı yol ayrı test edildi. Yalnız paylaşımlı olarak alınan eski mutex üç noktadan kaldırıldı.
- Altı fabrika girişi `DxgiFactory_Hooks.cpp:589,1016,1642,1972` ve `DxgiFactory_WrappedCalls.cpp:224,628` konumlarında aynı iki FG girişini çağırır. Dört DX11→DX12 köprü çağrısı da bu iki girişi kullanır. Ortak denetim `FG_Hooks.cpp:516,647`, ek FG denemesi `:558,690`. Altı dış çağrı noktasında aynı denetimi tekrarlamak gerekmiyor. Bu bağlantı kaynak incelemesidir. B2'nin native retry/çağıran davranışı kendi ayrı 68 vakasında sınandı.
- Korunan yerel parçalar arasında görünür ikinci oyun penceresi, pencereli/HDR ve Daniel bağlama, bakım/resize-forward lifecycle grant'i, owner-queue beklemesi bulunur. B2'nin iki factory dosyası, dış wrapper ve IFG alt üretim gövdeleriyle başlangıç HEAD'i arasında diff yok. Commit diff'ine yeni HostProgress/GuideProgress sarmalayıcısı, MIT runtime veya upstream release-drain döngüsü girmedi. F5 HDR keeper, parked XeFG context, CoreWindow için FG yolu, FSR teardown değişikliği alınmadı.

## TDD ve iki deneme

1. Üretim değişikliği öncesi, sabit 1.1.5 kaynaklarından oluşturulan fixture başarıyla derlendi. 36 vakanın 20'si beklenen davranıştan kaldı, 16'sı geçti. Her iki API'de üst ve alt gerçek create birlikte iki caller referansı üretti. HWND/kuyruk değiştirme, başarısız reuse ardından yeni deneme, sıfır SDK tabanı ve native resize'da gereken mutex sahipliği başarısız oldu. Nested RED mevcut 1.1.5'in zaman aşımına uğraması değildi, native çağrıda doğru mutex sahibinin bulunmamasıydı. İlk derleme sırasında fixture'ın bool dönüşü düzeltildi. LeakSanitizer bu ptrace ortamında çalışmadığından `ASAN_OPTIONS=detect_leaks=0` kullanıldı. Sahiplik COM sayaçlarından ölçüldü, genel heap sızıntı testi iddia edilmiyor.
2. İlk uygulamanın başlangıç kümesi 36/36 geçti. Kaynağa göre genişletilen dış AddRef vakasında retained işaretini yeniden refcount örnekleyerek geçersiz saymak erken reddetmeye neden oldu. Bu, güçlendirilmiş kümede 44/46 sonuç verdi. `late-external-red` kaydedilip denetleyiciye işlevsel hata bildirildikten sonra ikinci üretim düzeltmesi yapıldı.
3. Son adayda retained işareti yalnız sağlayıcının bağlamını bırakma yetkisi olarak kullanılıyor. Son test 46/46. Aynı nihai fixture ayrıca tekrar sabit 1.1.5 ile derlendi ve 20/46 geçti, 26 beklenen RED üretti. Bu son taban tekrarı, üretimden önce alınmış ilk RED'in yerine sayılmadı. Denetleyici, 44/46 işlevsel başarısızlığı kabul denemesi 1, düzeltilmiş 46/46 adayı kabul denemesi 2 olarak kaydetti. Son aday inceleme ve 53 grup için donduruldu.

## Çalıştırılan komutlar ve doğrulama

Çalışma dizini `/workspace/lemmylevni-src`. Aşağıda `E=/tmp/lemmylevni116-evidence/B3` ve `export ASAN_OPTIONS=detect_leaks=0`. Odaklı test C++20/pthread ASan+UBSan ile derler ve her senaryoyu ayrı süreçte dört saniye watchdog ile çalıştırır. Tüm watchdog'lar süre içinde tamamlandı.

```sh
python tests/test_fg_retained116.py --out "$E/red" --source-ref b885f390ef6a8266ad364555c2e809855eb46ef7
python tests/test_fg_retained116.py --out "$E/green"
python tests/test_fg_retained116.py --out "$E/green-expanded"
python tests/test_fg_retained116.py --out "$E/final"
python tests/test_fg_retained116.py --out "$E/late-external-red"
python tests/test_fg_retained116.py --out "$E/accepted-focused"
python tests/test_fg_retained116.py --out "$E/expanded-pinned" --source-ref b885f390ef6a8266ad364555c2e809855eb46ef7
python tests/swapchain_hooks_140.py
python tests/test_xefg_lifecycle_failures.py --out /tmp/b3verified-lifecycle
python tests/test_host_fg_switch.py --out /tmp/b3verified-host
python tests/test_nonblocking_present21.py --out /tmp/b3verified-pacing
python tests/test_swapchain_retry116.py --out /tmp/b3verified-b2
python tests/test_fg_swapchain_reuse_157.py --out /tmp/b3verified-lower
python tests/test_native_owner103.py --out /tmp/b3verified-owner
python tests/test_swapchain_reentry_s5.py --out /tmp/b3verified-wrapper
git diff --check
git diff --exit-code HEAD -- OptiScaler/hooks/DxgiFactory_Hooks.cpp OptiScaler/hooks/DxgiFactory_WrappedCalls.cpp OptiScaler/wrapped/wrapped_factory.cpp OptiScaler/framegen/IFGFeature_Dx12.cpp
```

Ön iterasyonlarda aynı regresyon betikleri `/tmp/b3work-*` ve `/tmp/b3final-*` altında mevcut şablonları doğrulamak için çalıştırıldı. Nihai komutların sekizi de çıkış kodu 0 verdi.

| Nihai kontrol | Sonuç |
|---|---|
| B3 bağlı create/release/resize | 23 senaryo × 2 API = 46/46 |
| swapchain_hooks_140 | 46 bağlı vaka ve 10 PASS grubu, iki API'nin başarısız provider cleanup, eski zincir Release ve idle gate kontrolleri dahil |
| XeFG lifecycle | 41 senaryo, ayrıca derleme, 42/42 komut |
| Host geçişi | JSON'da 9/9 restart politikası vakası. Günlükte 7/7 fallback pencere vakası ve iki TU hidden-window kimliği de başarılı |
| Pacing | 86/86 |
| B2 native retry / Daniel | 68/68 |
| IFG alt reuse | 28/28 kontrol |
| Native lifecycle owner | 2/2 derleme/çalıştırma, native sahibin kimliği ve iç içe forward yetkisi geçti |
| Wrapper resize/reentry | 39/39 |

## Fixture sınırları ve özdenetim

Yeni test, iki üst FGHooks create gövdesini, iki gerçek IFGFeature_Dx12 alt gövdesini, SetFGSwapchain ve hkFGRelease'i, iki tam hkResizeBuffers gövdesini ve kullanılan yeni retention/resize kodunu birleştirir. Alt provider'ın caller ref üretmesini fixture taklit etmez. OwnedMutex, OwnerScopes ve MaintenanceScope/ResizeForwardScope üretim kodudur. HWND, SDK context yaratma/yok etme, DXGI/COM nesnesi ve gerçek vtable yerine hook yönlendirmesi, provider-ready, Win32 pencere mesajı, fence/queue bekleme sonucu, display/menu/NR ve native resize kontrollü CPU sınırlarıdır. Canlı SDK, Windows, donanım GPU ve oyun denenmedi.

B3, `FSRFG_Dx12.cpp:1404–1408,1418` SDK DestroyContext HRESULT'ının üst sınıra taşınmaması nedeniyle gerçek FSR SDK yıkımının başarısını bağımsız doğrulayamaz. Hook mevcut ReleaseSwapchain bool ve SwapchainContext gözlemine göre ilerler. XeFG başarısız destroy mevcut gerçek yaşam döngüsü fixture'ında ayrıca sınandı. Yeni 46 vakanın FSR etiketi mock SDK sınırıdır.

Eski 1.4.0 upper-only ödünç-pointer fixture'ı yeni bağlı testle değiştirildi. Referansların 3 reuse döngüsünde tam SDK tabanı + 1 olması, yalnız caller Release ile tabana dönmesi ve eski queue setinin korunması iki API'de hâlâ zorunludur. Ayrı, untracked native Release testi tam bir Release ve dead-pointer temizliği iddiasını korur. Pacing testinin artık kaldırılan mutex yorumunu arayan kesme noktası gerçek if bloğuna alındı. XeFG lifecycle ve host fixture'ları gerçek yeni yardımcı kodu derleyecek SDK yüzeyini sağlar.

Tüm odaklı günlük, JSON ve değişen kaynak hash'leri `/tmp/lemmylevni116-evidence/B3` içinde. `red/results.json`, `late-external-red/results.json`, `accepted-focused/results.json`, `expanded-pinned/results.json`, `verified-*.log/json` asıl kanıtlardır. `final/` ilk uygulama sırasında kullanılan önceki test beklentisine aittir. Geçerli son durum `accepted-focused/`. 34 geçici ELF test ikilisi kaldırıldı (19.513.104 bayt, `cleanup.json`); odaklı sürücü kendi geçici ikililerini süreç sonunda kaldırır. İlk başarısız denemenin geçici derleme dizini otomatik temizlendiği için çeviri birimi `ASAN_OPTIONS=detect_leaks=0 python /tmp/b3retain-probe.py` ile yeniden üretildi. Üretimde hiçbir dosyaya dokunulmadı. Kaydedilmiş beş girdi hash'i (FG_Hooks.cpp `660746c104a835a7f3a4c82b5565bc4666913f148cf49e5d47129a2bd109a0da`) ve 46 çıkış kodu/mesaj, ilk çalışmayla birebir eşleştirildi. `late-external-red/generated-probe.cpp`, `generated.sha256` ve `replay/results.json` saklandı. Yeniden üretimdeki geçici ikili otomatik kaldırıldı. Kanıt toplamı 216334 bayt, en büyük tek dosya 61513 bayt.

## Nihai dosya SHA-256 değerleri

```text
1b96d93bc547dc0155d1519f82accf11ee0e2843c5470884ea081cd80a5bd5ce  OptiScaler/hooks/FG_Hooks.cpp
7c1ba996baa4d551a0ba7ba92f6138b8cf52da63e04ad9f55a9816e6c5b3fdd6  OptiScaler/hooks/FG_Hooks.h
13346da7ec922829e2109d6011aec1f416e9a33911eff3144d5334784e047e09  tests/fg_retained116.cpp.in
9f7302e063e057f637895d98080eff4534a8bc028e625323b68ed7b826a0abab  tests/host_fg_switch_boundary.cpp.in
684916c5858f37b307f29260e016956639277e908c2ceae07dd20d421eb5d0e1  tests/swapchain_hooks_140.py
67c174f4e0e9ef2ae6b4d7519a43c8114f92841143013309619dab264ae43606  tests/test_fg_retained116.py
283e9b1acfcf6efb79fa55167cb95b08d4ff7f3e38964333d4c6fae110bd98ce  tests/test_host_fg_switch.py
a222c1c3571d1ed16908a95566c8833bb3a17e7638ca09ea4a78c10c696c90f2  tests/test_nonblocking_present21.py
054f52e74d99af4c39f5785c9719edc2eaeb15ac18dbbad15c9b3fc834ca71ac  tests/test_xefg_lifecycle_failures.py
```
