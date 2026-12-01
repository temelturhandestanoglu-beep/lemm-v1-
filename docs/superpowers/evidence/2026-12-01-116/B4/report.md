# B4 — D3D12 probu ve cihaz oluşturma

**Durum** DONE. Pinned 1.1.5 RED 11 beklenen hata ve 6 geçen kontrol. İlk GREEN 17/17. Mevcut AMD COM sahipliği 7/7 ve DRED 3/3.

## Üretim değişikliği

- `OptiScaler/misc/IdentifyGpu.h:98` public `inline static std::recursive_mutex probeDeviceMutex` ve doğrudan `<mutex>` bağımlılığı.
- `OptiScaler/misc/IdentifyGpu.cpp:431` prob, özgün cihaz oluşturma çağrısından önce kilidi alır. Kilit `localDevice` ComPtr'sinden önce ilan edildiği için ComPtr yıkımındaki son prob `Release` çağrısının dönüşüne kadar tutulur. AMD factory/intrinsics sahipliği, GPU cache güncellemesi ve diğer kod aynı.
- `OptiScaler/hooks/D3D12_Hooks.cpp:2238` ve `:2416` her iki hook'ta normal Intel/diğer vendor oluşturması kilitli. Daniel host yolları, OpenGL driver erken yolu ve global `_creatingD3D12Device` factory erken yolu da yalnız dolu çıktı işaretçisi için kilitli. DRED çağrısı, yerel spoofing/creating kapsamları ve özgün çağrı argümanları korundu. Normal API yolunda mevcut `_creatingD3D12Device` bayrağı mevcut çağrı süresini işaretlemeye devam eder, kilit beklerken işaretlenmez.
- Her iki hook'ta `ppDevice == nullptr` için özgün çağrı kilitsiz. Normal oluşturma çağrılarının kilidi sonuç logu, capture, Intel uzantısı, Streamline, `HookToDevice` ve cihaz listesi güncellemesinden önce biter. Yabancı COM referansı boşaltma veya yeni HostProgress/GuideProgress sarmalayıcısı eklenmedi. MIT Mochizuki runtime, Daniel ikilisi ve B3 kapsamı dışında kaldı.

## Çalıştırılan komutlar ve kanıt

Çalışma dizini `/workspace/lemmylevni-src`. Kabul edilmiş HEAD `13bd5b5e533f5710b3be05d6bdaff1a4c04a1ac7`. RED sürümü `b885f390ef6a8266ad364555c2e809855eb46ef7`, ağaç `b937e4c86efee330409c3d29990e09e9afa860a1`. RED'de Git nesnelerinden okunan üretim ve fixture bağımlılıkları kabul edilen HEAD ile bayt bazında eşit.

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B tests/test_d3d12_probe_serialization.py --out /tmp/lemmylevni116-evidence/B4/red --ref b885f390ef6a8266ad364555c2e809855eb46ef7
PYTHONDONTWRITEBYTECODE=1 python3 -B tests/test_d3d12_probe_serialization.py --out /tmp/lemmylevni116-evidence/B4/green
PYTHONDONTWRITEBYTECODE=1 python3 -B tests/test_gpu_capability_lifetime.py --out /tmp/lemmylevni116-evidence/B4/control-lifetime
PYTHONDONTWRITEBYTECODE=1 python3 -B tests/test_dred_diagnostics102.py --out /tmp/lemmylevni116-evidence/B4/control-dred
git diff --check
```

| Koşu | Çıkış | Sonuç |
|---|---:|---|
| Sabit 1.1.5 RED, üretim değişikliğinden önce | 1 | Derleme 0. On bir normal/erken/dolu çıktı yolu özgün çağrı sırasını ihlal etti. Altı boş çıktı yolu ve tüm test içi sahiplik, dönüş kodu, native çağrı sayısı ve capture kontrolleri geçti. |
| İlk üretim adayı GREEN | 0 | Derleme 0. 17/17. On bir seri yol `probe_boundary_done=1 game_native_enter=2`, altı boş çıktı yolu prob kilitliyken `game_native_enter=1 probe_boundary_done=2`. İç içe API → factory senaryosu süre sınırı içinde bir API ve bir factory native çağrısıyla tamamlandı. |
| Geçerli bağımsız sahiplik kontrolü | 0 | 7/7. Diğer thread'e ait sıfır, bir ve iki referans ile AMD factory/intrinsics başarısızlıkları ve destek sonuçları. |
| DRED kontrolü | 0 | 3/3. Breadcrumb sınırı ve her iki hook'un özgün oluşturmadan önce DRED'i açması. |
| `git diff --check` | 0 | Çıktı boş. |

- RED ve GREEN aynı fixture baytlarıyla GCC 14.2 C++20, gerçek `std::recursive_mutex`, `-pthread`, AddressSanitizer ve UndefinedBehaviorSanitizer ile ayrı süreçlerde koştu. Vaka düzeyi üst sınır 10 saniye. Derleme komutu, çıkışlar, çıkarılan gövdelerin ve kaynakların SHA-256 değerleri `red/results.json` ve `green/results.json` içinde. Bu iki koşunun derleme günlükleri boş, vaka günlüklerinin tamamı tek sonuç satırı içeriyor.
- Üretim düzenlenmeden önceki ilk fixture derleme denemesi aynı komutun `--out /tmp/lemmylevni116-evidence/B4/red-dev` varyantıydı. GCC, dokunulmamış Streamline dalındaki iki kullanılmayan yerel değişkeni `-Werror` nedeniyle reddetti. Sadece verbatim hook alıntısının çevresinde fixture düzeyinde `-Wunused-variable` bastırıldı. Pinned RED yukarıdaki başarılı derleme ve işlevsel başarısızlıklardır.
- Kanıt kökü `/tmp/lemmylevni116-evidence/B4`. Derleme günlükleri, sonuç JSON dosyaları, vaka günlükleri, üretilen C++ kaynakları ve `self-review.log` korundu. Üretilen test ikilileri kaldırıldı. En büyük dosya yaklaşık 57 KB, toplam yaklaşık 205 KB.

## Fixture sınırları

- `tests/test_d3d12_probe_serialization.py` mevcut `block` çıkarıcısını kullanır. Tam `updateD3d12Capabilities`, `hkD3D12CreateDevice`, `hkCreateDevice`, `getAllGpus`, `getPrimaryGpu` ve `GetAmdCardInfo` gövdelerini derler. `IdentifyGpu.h` yalnız include ve pragma satırları çıkarılarak alınır. Gerçek kilit üyesi, cache mutex'i, GPU türleri, gerekli RAII kapsamları ve `_creatingD3D12Device` global bildirimi çalışır.
- Win32 modül/simge araması, adapter/factory enumeration ve description, COM QI/AddRef/Release/ComPtr, AMD uzantıları, native giriş noktaları, host ve driver tanıma, yapılandırma/State'ın bağımlı alanları, spoof registry, Streamline, Intel uzantısı, DRED ve post-create hook bağlantısı CPU sınırlarında temsil edildi. Üretim çağrıları yönlendirir ve sonuçları işler. Native denetimler adapter, IID, feature level, özgün çağrı sayısı ve HRESULT'u ölçer. COM sahipliği gerçek artış/azalış sayaçlarıyla ölçülür. AMD probunun factory ve intrinsics arayüzleri aynı cihazı referanslar. Intel senaryolarında ayrı adapter LUID ve cihaz kullanılır.
- Gerçek iki iş parçacığından biri probun COM `Release` sınırında, diğer vaka probun native oluşturma sınırında durdurulur. Ana thread, oyun hook'una giriş ve ilgili çağrı dalının ön sınırını bekler. Oyun thread'i gerçek public mutex'i `try_lock` ile gözlemler ve özgün native çağrının giriş sırası ölçülür. Başarılı capture akışında `HookToDevice` sırasında ayrı thread kilidin tekrar alınabildiğini doğrular. Aynı thread'de gerçek API hook'tan gerçek factory hook'a bir kez tekrar girilir.
- Foreign-early vakası, var olan global bayrağı thread başlamadan önce `true` yapar. Doğal probun `hasD3d12Capabilities` yazımı, oyun thread'i açılmadan önce koşul değişkeniyle görünür hâle gelir. Fixture bu preexisting global alanlara yeni eşzamanlı yazma eklemez. Bu iki alanın genel eşzamanlılık semantiği B4 dışında.
- CPU/Linux + SDK sınırları. Windows derlemesi/çalışması, fiziksel GPU ve oyun denemesi çalıştırılmadı. Tüm 53 CPU grubu, aday commit ve uzak geri okuma kontrolcü aşamasına ait. Aday kaynak bir kez değiştirildi. İşlevsel GREEN başarısızlığı yaşanmadı. Commit, stage, push veya ref değişikliği yapılmadı.

## Değişen dosyaların SHA-256 değerleri

| Dosya | Sabit RED/önce | GREEN |
|---|---|---|
| `OptiScaler/misc/IdentifyGpu.h` | `252541e7474bd1d3eff864c469cbf582068109a92cd8638b82dc90f15bdd4143` | `4f5bb38aae091d21678e4b70ca82f659bc9bfe4de7b52aa23cb864f3f280cf94` |
| `OptiScaler/misc/IdentifyGpu.cpp` | `03929c4821f86c31dcc3b5be6180a100802cd089537aa42df210086c955183a5` | `e36f496005c19bf89cf8978009ec1239f615e22ae435c6b37d001065bd0b77c1` |
| `OptiScaler/hooks/D3D12_Hooks.cpp` | `dacd605f407621741c7cd629d408ae3161a9a1715c9f855e459725229fd701bf` | `799e0494e25f5af8358299b0899fb3d4d8444926cfc2e7da45c5777fd093f20e` |
| `tests/d3d12_probe_serialization.cpp.in` | Yeni, RED ile aynı | `7c8cee14ac92fa2c47f9fadd9012f195e4e61c88eee614e7cce3b2f6fdd2cf36` |
| `tests/test_d3d12_probe_serialization.py` | Yeni, RED ile aynı | `65be7da1d9f45fab5d8c41b1d29660791e0a40e48858c6b190eff8184c9aea12` |

## Upstream ve özdenetim

Ported-from: janblade/OptiScaler-F5-DLSSNR-Multipass@fdab85b46187a2a741c4c9c14093b9d2f345c289 (adapted)

Janblade commitinin kaynağı `optiscaler/OptiScaler@e5898939b309ade80244a6665def7cd2aaf2a962`. Her iki SHA ve uzak depo yerel salt okunur klonlardan doğrulandı.

- **Alınan** public recursive mutex, device ComPtr'nin ömrünü kapsayan prob kilidi ve iki özgün create çağrısına dar kilit kapsamı. Daniel host, OpenGL ve global-bayraklı factory erken dönüşleri yerel koda uyarlanarak örtüldü.
- **Atlanan** upstream'in refcount boşaltma gerekçesi ve ona bağlı önceki amdxc64 onarım kodu, upstream algılama/capture düzeni ve yerel `ScopedSkipSpoofingGlobal` yerini değiştirecek thread-scope farkı. Upstream create argümanları ya da yerel vendor/feature-level seçimi değiştirilmedi.
- `self-review.log` iki hook'ta sonuç logundan sonraki her baytın, mevcut null-output bloklarının ve özgün erken dönüş sayılarının korunduğunu gösterir. Prod prob dosyasında tek kilit satırı, header'da yalnız include ve public üye eklendi. Yeni kaynak veya imza eksikliği yok. Açık kapsam kısıtları native Windows/driver ve oyun doğrulamasıdır.

## İkinci ve son kabul denemesi — Vulkan sınıflandırması

İlk aday `feba4a66a7925f72db4db51706102f0e9ca4d22f`, ağaç `98a91b1f0b2c5b5b254a890ee2a702feaec256e2`. Adayın ilk tam CPU oturumu inceleme üzerine Ctrl-C ile 130 döndü. Tamamlanmış 17 grup geçiyordu. Buradaki ikinci koşular hedefli testlerdir. Tüm 53 grubun ikinci kabul koşusu, yeni commit ve uzak geri okuma kontrolcüye ait.

### Bulgu ve düzeltme

İlk adayın prob scope sırası, süreç genelindeki `vulkanSkipHooks` bayrağını mutex beklemesinden önce açıyordu. Oyun önce factory oluşturma çağrısına girip mutex'i tuttuğunda kendi `creatingD3DDevice` alanı da doğruydu. Prob native çağrıya henüz girmeden gerçek `Vulkan_Hooks.cpp:507` `IsForeignCreate()` koşulu oyun için doğruya döndü. Bu koşul, Vulkan instance ve cihaz hook'larının erken özgün çağrı yolunu seçtirir.

`OptiScaler/misc/IdentifyGpu.cpp:429` üzerindeki kilit ilanı `ScopedCreatingD3DDevice` ve `ScopedSkipVulkanHooks` kapsamlarının önüne taşındı. Böylece önce mutex alınır, sonra iki mevcut kapsam açılır. Ters yıkımda önce `localDevice` bırakılır, sonra iki kapsam geri yüklenir, en son mutex açılır. Üretim farkı bu tek satırın taşınmasıdır. Vulkan, State, hook gövdeleri, COM sahipliği ve kapsam dışı bileşenler ilk adaydaki baytlarını koruyor.

### İkinci RED ve GREEN

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B tests/test_d3d12_probe_serialization.py --out /tmp/lemmylevni116-evidence/B4/fix-red --ref feba4a66a7925f72db4db51706102f0e9ca4d22f
PYTHONDONTWRITEBYTECODE=1 python3 -B tests/test_d3d12_probe_serialization.py --out /tmp/lemmylevni116-evidence/B4/green2
PYTHONDONTWRITEBYTECODE=1 python3 -B tests/test_gpu_capability_lifetime.py --out /tmp/lemmylevni116-evidence/B4/control-lifetime2
PYTHONDONTWRITEBYTECODE=1 python3 -B tests/test_dred_diagnostics102.py --out /tmp/lemmylevni116-evidence/B4/control-dred2
git diff --check
```

| Koşu | Derleme / süreç | Sonuç |
|---|---|---|
| İlk adaydan ikinci RED, üretim satırı taşınmadan önce | 0 / 1 | 17 PASS, 1 beklenen FAIL. `foreign_before_probe=0 foreign_at_probe_wait=1`. |
| Düzeltilmiş ikinci GREEN | 0 / 0 | 18 PASS, 0 FAIL. `foreign_before_probe=0 foreign_at_probe_wait=0`. |
| AMD COM sahipliği | 0 / 0 | 7/7. |
| DRED | 0 / 0 | 3/3. |
| `git diff --check` | — / 0 | Çıktı boş. |

Her iki yeni koşuda `game_mutex_held=1 serialized=1 game_native_return=2 probe_native_enter=3 factory_native=1 probe_native=1 calls=1 state=1 ownership=1`. Derleme günlükleri boş. İlk GREEN'deki 17 vakanın günlükleri ikinci RED ve GREEN ile bayt bazında aynı. İlk sabit 1.1.5 RED kanıtı korundu, `red/results.json` SHA-256 `390df551896b5925afca68d0d0760e4c7dc640ec3402c0278dfb8d1bcf2f9284`.

Yeni CPU vakası gerçek factory hook'u, gerçek prob gövdesini, iki gerçek thread'i, gerçek ortak mutex'i, üretim RAII kapsamlarını ve `Vulkan_Hooks.cpp` dosyasından çıkarılan gerçek `IsForeignCreate()` koşulunu kullanır. Fixture, prob gövdesinin kilit alınmasından hemen önceki satırına yalnız koşul değişkeniyle varış bildirimi ekler. Hash kaydı çıkarılan üretim gövdesini bildirimsiz olarak, derlenen birimi bildirimle birlikte ayrı ölçer. Oyun önce native factory sınırında bekletilir. Proba başlatılan thread, kilit önündeki varışı yayımlar. Bu sırada oyun thread'i native çağrısından dönmeden gerçek koşulu ikinci kez okur. Eşzamanlı erişim sırası koşul değişkeni ve mevcut recursive mutex ile kurulur. Windows/Vulkan sürücüsü, fiziksel GPU ve oyun çalıştırılmadı.

### İkinci aday SHA-256 değerleri ve özdenetim

| Dosya | İlk aday | İkinci aday |
|---|---|---|
| `OptiScaler/misc/IdentifyGpu.cpp` | `e36f496005c19bf89cf8978009ec1239f615e22ae435c6b37d001065bd0b77c1` | `4b48412652e2d1ae0bbc571a3fe757d144d40e4fce3cbf0d163c75c5a0e9aecb` |
| `tests/d3d12_probe_serialization.cpp.in` | `7c8cee14ac92fa2c47f9fadd9012f195e4e61c88eee614e7cce3b2f6fdd2cf36` | `d80976187cadcb93e1fc3821deb7db02cf0a6e9d0356103dd069adfd406e1b09` |
| `tests/test_d3d12_probe_serialization.py` | `65be7da1d9f45fab5d8c41b1d29660791e0a40e48858c6b190eff8184c9aea12` | `5c2e9a61af7415a658198b2448be825a1669947ccd8a4ab6db00d6d8f45749fa` |

`/tmp/lemmylevni116-evidence/B4/fix-self-review.log` tek üretim satırının yer değişimini ve 17 önceki vaka çıktısının eşliğini doğrular. Hedefli koşuların 111 dosyası 356.912 bayt, en büyük dosya 60.705 bayt. Kontrolcünün ayrı ham `cpu1` ağacı bu ölçümün dışındadır. İkinci koşunun üretilen test ikilileri kaldırıldı. İlk adayın upstream kaydı aynı. Yeni upstream parçası alınmadı. Açık işlevsel GREEN hatası yok. Stage, commit, ref veya push işlemi yapılmadı.
