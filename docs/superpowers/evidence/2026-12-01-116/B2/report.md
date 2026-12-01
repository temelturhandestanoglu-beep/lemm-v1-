# B2 uygulama ve hedefli doğrulama

**Durum: DONE.** Uygulama ve hedefli CPU doğrulaması tamamlandı. Commit, patch yedeği, uzak bayt doğrulaması ve 53 grupluk resmî CPU kabulü kontrolcüye ait.

- Kabul edilmiş çalışma ağacı başlangıcı: `f79dc3b59a86045d46d873ee79f0648c5517cedb`.
- RED kaynağı: `b885f390ef6a8266ad364555c2e809855eb46ef7`, ağaç `b937e4c86efee330409c3d29990e09e9afa860a1`.
- Ported-from: janblade/OptiScaler-F5-DLSSNR-Multipass@2be5119de1537cd9dbccf169293510911f4768b4 (adapted).

## Alınan parçalar

- Hooks'taki üç DXGI ve üç DLSSG yolu ile WrappedCalls'taki üç yol için, düz native oluşturma başarısızsa ve descriptor baytları değişmişse oyun descriptor'ı ile aynı native hedefi bir kez çağır. Hwnd, varsa fullscreen tanımlayıcısının baytlarını ayrıca karşılaştırır. Legacy yerel ilk kopyasında ve bütün özgün descriptor geri yüklemelerinde bayt kopyası kullanılır.
- Yeniden denemeyi mevcut native çağrı korumaları içinde tut. Yeniden deneme başarılıysa `SCAllowTearing`, `SCLastFlags` ve `realExclusiveFullscreen` özgün descriptor'a göre kaydedilir. CoreWindow yolunda fullscreen tanımlayıcısı olmadığından son alan false olur. Sonraki boyut, flag ve wrapper akışı geri yüklenen yerel kopyayı kullanır.
- Üç dış `WrappedIDXGIFactory7` çağıranı sonucu doğrudan döndürür. Böylece aynı descriptor hata verirse başka native çağrı yapılmaz. Değiştirilmiş ve özgün descriptor birlikte reddedilirse özgün descriptor çağrısının HRESULT'u korunur.
- DLSSG CoreWindow'da native çağrının sonucunu gölgelenen yerel değişken yerine, wrapper ve dönüşün kullandığı `result` değişkenine ata. Mevcut üç Daniel hook bağlaması, son başarılı ve dolu native sonuçtan sonra aynı creation device ile çalışmaya devam eder.

## Atlanan parçalar

- F5 `SdrToHdr` planı, HDR geri dönüşü ve `ClearForRetry`, yerel çalışma zamanında bu biçimde bulunmuyor. F5 `otherWindow` ve `SwapchainCreate::Created` çerçevesi taşınmadı. Yerel doğrudan dönüşler ve pencereye göre ekran boyutu yayımlama kapıları korundu.
- Hooks'ta tearing-aware `PrepareDx12InteropDesc/1` yardımcıları mevcut. WrappedCalls ayrı imza kullanıyor. Public yardımcı ortaklaştırması, format/tearing/MSAA politika değişiklikleri ve bridge'e özgü `realDesc/fgDesc` çağrıları B2'ye taşınmadı.
- CoreWindow wrapper devralımı, yeni SetD3D12Objects kapısı, enum/IID ve skip guard refactor'ı ile dış fabrikanın QI, atomic, sayaç, mutex ve log değişiklikleri bu maddenin dışında kaldı.
- A2, Daniel ikilisi, MIT Mochizuki çalışma zamanı, grup tanımları ve sürüm paketleme dosyaları düzenlenmedi.

## RED ve GREEN

Komutlar `/workspace/lemmylevni-src` altında çalıştı. C++ derleyicisi Debian GCC 14.2.0. Yeni fixture gerçek yerel XeFG/vsync descriptor değişikliklerini ve durum yazımlarını, dokuz gerçek native fallback kuyruğunu (native çağrıdan dönüşe kadar) ve üç tam dış `WrappedIDXGIFactory7` fonksiyon gövdesini derler. Başlangıçtaki descriptor kopyaları ve FG/interop sonucunun düz native oluşturmayı seçmesi fixture sınırıdır. Sayılan DXGI/COM çağrıları, Daniel bağlama sınırı, log, Config/State depoları ve dış proses penceresi sahtedir. Seçili üretim gövdeleri düz native çağrı, guard kapsamı, wrapper yayını, Daniel çağrı sırası ve HRESULT kontrolünü yürütür.

| Çalıştırma | Komut | Exit ve sonuç |
| --- | --- | --- |
| Değişiklikten önce, sabit 1.1.5 RED | `python3 tests/test_swapchain_retry116.py --ref b885f390ef6a8266ad364555c2e809855eb46ef7 --out /tmp/lemmylevni116-evidence/B2/red` | Derleme 0, test 1. 27 PASS, beklenen 41 FAIL. |
| Çalışma ağacı GREEN | `python3 tests/test_swapchain_retry116.py --out /tmp/lemmylevni116-evidence/B2/green` | Derleme ve test 0, 68/68 PASS. |
| Son fixture ile aynı sabit RED | `python3 tests/test_swapchain_retry116.py --ref b885f390ef6a8266ad364555c2e809855eb46ef7 --out /tmp/lemmylevni116-evidence/B2/red-replay` | Derleme 0, test 1. 27 PASS, beklenen 41 FAIL. |
| Eski dış gövdeler ile yeni iç yollar | `python3 tests/test_swapchain_retry116.py --repo /tmp/lemmylevni116-evidence/B2/old-outer-source --out /tmp/lemmylevni116-evidence/B2/old-outer` | Derleme 0, test 1. 59 PASS, beklenen 9 FAIL. Üç dış yolda iki reddedilen descriptor artık 3 çağrı üretiyor, eşit descriptor 2 ve pozitif status sondaki çağrıda kayboluyor. |
| Daniel gerçek bağlama, Present ve sahiplik | `ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 python3 tests/test_daniel_binding_retry.py --out /tmp/lemmylevni116-evidence/B2/daniel-binding-retry` | Exit 0, 34/34 PASS. |
| Daniel doğrudan native fabrika bağlaması | `ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 python3 tests/test_daniel_native_factory_binding.py --out /tmp/lemmylevni116-evidence/B2/daniel-native-factory-binding` | Exit 0, 24/24 PASS. |
| Host FG durum sırası | `ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 python3 tests/test_host_fg_switch.py --out /tmp/lemmylevni116-evidence/B2/host-fg-switch` | Exit 0, 9/9 PASS. |
| Swapchain creation reference sahipliği | `ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 python3 tests/test_swapchain_creation_ownership104.py --out /tmp/lemmylevni116-evidence/B2/creation-ownership` | Exit 0, 71/71 PASS. |
| Diff boşluk denetimi | `git diff --check` | Exit 0. |

RED dokuz iç yolun değiştirilmiş descriptor hatasından özgün descriptor'ı hiç denemediğini, dış yolların aynı descriptor hatasında iki DXGI çağrısı ürettiğini ve dış yeniden deneme başarılı olsa bile yerel State/wrapper kaydının kurulmadığını gösterdi. DLSSG CoreWindow ayrıca gölgelenmiş HRESULT'u döndürdü. GREEN, dört giriş ailesinin üç yolunda özgün descriptor başarısını, iki reddin ardından tam ikinci HRESULT'u, eşit descriptor için tek çağrıyı, ilk çağrı başarısını ve pozitif HRESULT korunmasını yürüttü. Dört Hwnd yolu yalnız fullscreen'in değişmesini ve null fullscreen'i ayrı ayrı yürüttü.

İlk fixture derlemesinde sahte SampleDesc tür adı, dış sınıf ileri bildirimi ve geçici FG değişkeni düzeltildi. İlk 50 satırlık yürütme çıktısı LSan'ın ptrace kısıtına takıldı. Tam RED'de leak detection kapatıldı, adres ve tanımsız davranış denetimleri açık kaldı. Son fixture `ASAN_OPTIONS=detect_leaks=0` ile `LSAN_OPTIONS=detect_leaks=0` değerlerini birlikte uygular. İlk GREEN derleme denemesinde WrappedCalls CoreWindow'unkine ait mevcut `auto result` bildirimi bir kaynak düzenlemesinde atlanmıştı. Bildirim ilk çalıştırılabilir GREEN'den önce geri kondu. Daniel fake sınırında Windows `TRUE` makrosu bulunmadığı için `BOOL` başlangıcı 1 yapıldı. Bu derleme denemelerinde davranış testi çalışmadı. Hedefli testlerin derlenmiş bütünce komutları ve sonuçları her test dizinindeki `results.json` ve günlüklerde bulunur.

Eski dış gövdeler kontrolü, iki çalışma ağacı iç kaynak dosyası ile `git show b885f390ef6a8266ad364555c2e809855eb46ef7:OptiScaler/wrapped/wrapped_factory.cpp` çıktısı kullanılarak kanıt dizinindeki geçici kaynak ağacında çalıştırıldı. Git çalışma ağacı değiştirilmedi.

## Kaynak SHA-256

| Dosya | Sabit 1.1.5 RED | Çalışma ağacı GREEN |
| --- | --- | --- |
| `OptiScaler/hooks/DxgiFactory_Hooks.cpp` | `9c5da99f58adb77ce8aa14cd8a77147abb6b3137857e1fc1c4b64bc5eb413c30` | `95f34043221b2da2acfa7ff71c3033bb4b418087bb0dc353664fd442f5bc264f` |
| `OptiScaler/hooks/DxgiFactory_WrappedCalls.cpp` | `e165675eed172282f8ec98d69f5a6f9c37573423f5d9fb3c1c3148a5415b9e86` | `735144367021728a707e20d4c5f7e46a820c07b9a48f6852f356436f2f6d5e66` |
| `OptiScaler/wrapped/wrapped_factory.cpp` | `da4a0a0e636ecb81173d02f52edefe7e52b146d91090c15dcb717a8f09ecf74f` | `fd8bbc9aa0ac442cf1ae754bb96501e70bcd386ea31fca3b9e35979c23e6cefc` |

| Test | Çalışma ağacı |
| --- | --- |
| `tests/test_swapchain_retry116.py` | `898fbfc078b11ab9c058945ae5b7762e153e2f434fb31f9095711684a2ba4890` |
| `tests/swapchain_retry116.cpp.in` | `9c38015173d3aa5dd219984d66eac42c40db6320e06318f38b180ceed3868176` |
| `tests/test_daniel_binding_retry.py` | `52eaa8597884434bf2c3daa69c9e19d5e3e841f24dc44a5a60afdd5c7961858a` |
| `tests/test_daniel_native_factory_binding.py` | `d3aad96d86476490c50f959b3cd065d3f8fd4d118544a052014d8aec27550781` |

## Özdenetim ve sınırlar

Dokuz düz çağrı, aynı native pencere/device/output işaretçilerini ve mevcut guard kapsamını koruyor. Özellikle Hwnd'da null fullscreen korunur ve yalnız fullscreen değişikliği de yeterlidir. Daniel fixture'larında mevcut tek native çağrı, kesin HRESULT, N/Q/B sırası, geçerli referans ve tutulan chain/queue kimliği kontrolleri korundu. Yeni Daniel fake descriptor'ları eşit baytlarla hazırlanır. Fabrika fixture'ı ek native çağrının başarısızlık korumasında ve aynı blokta, Daniel bağlamasının da çağrıdan sonra olduğunu kontrol eder.

Kayıtlar `/tmp/lemmylevni116-evidence/B2` altında. Depoda stage veya commit yapılmadı ve uzak dallar değiştirilmedi. Buradaki sonuçlar Linux CPU fixture yürütmesidir. Gerçek Windows, donanım GPU'su ve oyun çalıştırılmadı. Tam 53 grupluk kabul bu görevin kontrolcü sınırında.
