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
