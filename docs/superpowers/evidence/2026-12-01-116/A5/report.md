# A5 — 60 saniyelik ölçüm özeti

İlk üretim denemesi hedefli CPU kontrollerini geçti. Uygulama tabanı `8575577148897b100ba0ffc93ebfa19d87c81c7a`, ağaç `1ec30a3a9d437d9c4d3624974c31b68cca352627`. Sabit RED tabanı `b885f390ef6a8266ad364555c2e809855eb46ef7`, ağaç `b937e4c86efee330409c3d29990e09e9afa860a1`.

## Davranış

- Bilinmiyor çarpana `x` eklenmiyor. Bilinen ve sonlu çarpanın biçiminde `x` korunuyor. Recorder'ın anlamlandırmadığı SDK kuyruk oranı, uygulanan çarpan olarak kullanılmıyor.
- Etkin pencere boyunca mevcut tek `Measure::Present` çağrısında `Native` Recorder'da olay varsa onun, aksi halde `Dx9Host` Recorder'ın anlık `gameFps` metriği okunuyor. Bilinen ve sonlu okumaların aritmetik ortalaması `oyun FPS ort` alanında. `sampleCount` kaynak seçimi için kullanılıyor. Aynı `sampleCount` ve aynı sayısal FPS ile gelen ölçüm çağrıları ayrı örnek. Örnekleme, mevcut kare başına ölçüm çağrısı kadansında. Recorder'ın kendi SDK olay kadansı bağımsız.
- Tam 60.000 ms olan ölçüm çağrısının FPS örneği pencereye bir kez giriyor. Daha geç gelen ilk ölçüm çağrısı pencereyi eskisi gibi kapatıyor ve ham son snapshot'ı alıyor. O çağrının FPS örneği pencere ortalamasına girmiyor. Finish'in son snapshot okuması ortalamaları güncellemiyor. Aralık analizi aynı kaldı.
- DX9-host FG-GPU NR örneği mevcut gerçekleşmiş zaman damgası sorgusunun sayısal `nrMs` değeri. Aynı kaynak ve epoch, başarılı NR gönderimi, dolu NR alanı, en fazla 2.000 ms yaş ve ölçüm zaman aralığı koşulları var. Pencere üyeliği sorgu gönderim zamanına göre hesaplanıyor. Mevcut tek `Poll` sonucu, iki saniyelik günlük kapısından önce toplanıyor. Pencere bitişinde normal `lastTelemetry.neuralMs` bilinen ve sonluysa 0.0 dahil öncelikli. Diğer durumda varsa FG-GPU ortalaması `(FG-GPU)` ekiyle yazılıyor.
- Başlık `OptiScaler/resource.h` içindeki `VER_FORK_VERSION` üzerinden geliyor. Üretim derleme girdisi `1.1.6`; ikinci fixture derlemesindeki tek kontrollü macro değişimi `7.8.9` üretti. Upstream `10.0.0` güncelleme sürümü kapsam dışında.
- Ham son `Snapshot`, sayaç farkları, yedi çıktı satırının sırası, etkin olmayan `Present` hızlı yolu, dosya/günlük yayımlama ve sonrasında Recorder/Config restorasyonu korundu. Pencere toplamları sabit boyutlu. Etkin ölçümde yeniden Start no-op.

## RED ve GREEN

Sabit 1.1.5 git nesnelerinden gerçek Measure.cpp ve Recorder, yardımcı üretim başlıkları ile Frame telemetri bloğu alındı. C++20/GCC 14.2.0 ile iki UBSan derleme/bağlantı, üretim değişikliklerinden önce 0 döndü. Asıl RED komutu 1 döndü, 11 vaka çalıştı. Sekiz işlevsel başarısızlık ve üç pozitif kontrol kaydedildi. İki ilk fixture hazırlık derlemesindeki eksik göreli include yerleşimi (`red`, `pinned-red`) ayrı saklandı. Onlarda çalışma zamanı vakası yürütülmedi.

| Vaka | 1.1.5 RED gözlemi | İlk üretim denemesi |
| --- | --- | --- |
| `unknown_multiplier` | `bilinmiyorx` | `bilinmiyor` |
| `game_fps_mean` | Son `40.0` | `oyun FPS ort 23.3`, ham son değer `40.0` |
| `game_fps_equal_counts` | İlk pencerenin satırında son `8.3` | Gecikmiş son örnek dışarıda `10.0`; iki aynı örnek sayısıyla ikinci pencere `7.5` |
| `game_fps_no_valid_sample` | Ortalama etiketi yok | `oyun FPS ort bilinmiyor`, Native kaynak önceliği korunuyor |
| `build_version`, gerçek resource | `1.1.5` kontrolü geçti | `1.1.6` |
| `fg_gpu_only` | NR bilinmiyor | 2/4/8 ms için `4.7 (FG-GPU)`, dört Poll ve tek FG-GPU günlüğü |
| `native_nr`, `native_nr_zero` | `7.5` ve `0.0` kontrolleri geçti | Aynı değerler, FG-GPU eki yok |
| `fg_gpu_rejections` | Fallback yok | `6.0 (FG-GPU)`; eski/gelecek, yanlış transport, kaynak/epoch, boş/yalnız flow, nonfinite ve pencere dışı girdiler elendi |
| `fg_gpu_window_reset` | İlk pencere fallback yok | Aynı süreçte `3.0 (FG-GPU)`, `bilinmiyor`, `10.0 (FG-GPU)` |
| `build_version`, kontrollü resource | Macro `7.8.9`; başlık hâlâ `1.1.5` | Başlık `7.8.9` |

## Çalıştırılan komutlar

Sabit çalışma dizini `/workspace/lemmylevni-src`. Python çağrılarında `PYTHONDONTWRITEBYTECODE=1`. Aşağıdaki `$proof`, `/tmp/lemmylevni116-evidence/A5` yoludur. Alt programların komut bağımsız değişkenleri, çıkış kodları, hash'ler ve gözlemler her grubun JSON/günlüğünde.

| Komut | Sonuç |
| --- | --- |
| `python3 tests/test_measure_summary116.py --baseline --out "$proof/functional-red"` | 1. İki derleme 0, çalışma zamanı 8 beklenen başarısızlık ve 3 geçen kontrol. |
| `python3 tests/test_measure_summary116.py --out "$proof/functional-green"` | 0. İki derleme 0, 11/11 davranış vakası geçti. |
| `python3 tests/test_measure_experimental115.py --repo /workspace/lemmylevni-src --out "$proof/e4" --baseline 9ae86940869b3f30f6a79b954d5558e576a3ef60 --without-dxgi-fence` | 0. Eski 15/15, güncel 15/15, 15/15 karşılaştırma, 6/6 Deneysel vaka, 3/3 kaynak sözleşmesi, 8/8 ortak kaynak eşitliği, 8/8 derleme/bağlantı, bağlı A5 11/11. |
| `python3 tests/test_measure114.py --repo /workspace/lemmylevni-src --out "$proof/c2"` | 0. 15/15 gerçek Measure/Recorder/ImGui davranış vakası, 0 atlanan. Bildirim sözdizimi kontrolü ayrı. |
| `python3 tests/test_measure_overlay115.py --repo /workspace/lemmylevni-src --out "$proof/m1"` | 0. 4/4 davranış ve 2/2 kaynak sözleşmesi. M1'in tarihî referansı beklenen 1 kodu ve sıfır ölçüm/Finish çağrısıyla RED. |
| `python3 tests/test_measure_hooks114.py --repo /workspace/lemmylevni-src --out "$proof/hooks"` | 0. 42/42 gerçek sayaç, kabul, kesme ve stall kancası. |
| `python3 tests/test_foveation_present.py --out "$proof/foveation"` | 0. Derleme 0, 36/36 mevcut vaka. |
| `git diff --check` | 0. |

E4'te `Analyze`, `MetricText` ve `LastSummary` bayt eşit. Start'ta yalnız pencere reseti, Present'te eski giriş/interval bloğundan sonra örnekleme ve 60 sn eşik kontrolü için sınırlı kaynak farkı. C2/E4 güncellemesi bağımsız beklenen FPS değerlerini ve bilinmeyen çarpan biçimini ayrı kontrol ediyor. Karşılaştırma için yalnız doğrulanan sunum alanları ve tarihî E4 farklarına izin veriyor. Ham METRIC/STATE/STAT/COUNTERS ve ilgisiz çıktı parçaları karşılaştırmaya dahil. Mevcut fence'siz altı E4 vakası ve ayar varsayılanları korundu.

## Kaynak kimliği ve inceleme

| Değişen dosya | SHA-256 |
| --- | --- |
| `OptiScaler/dlssnr/amd/PresentExperimental.h` | `f0858a08b2dea7976e6161e8b292de6f2f1c3e1eafbcb67ab1d2a71699658914` |
| `OptiScaler/telemetry/LemmylevniMeasure.cpp` | `df960e53cbd81ddc8cfd8b17d9387e02c5e1dd82e9b16b2032d732d048e4377f` |
| `OptiScaler/telemetry/LemmylevniMeasure.h` | `bc5436334224921598b896bcefe64a980ea00d374663a834896ed8d93c1abfb6` |
| `tests/foveation_present_fixture.cpp.in` | `3d60c52cb502efcabf3043b4d77e7244ef9f4e4a8beb3346535c60995631c609` |
| `tests/measure114.cpp.in` | `7f9bc70269adc342b3153a3f7ef63a3e373546c5e8920b7c22b284a2a61d3694` |
| `tests/test_measure114.py` | `1b2643b314f5210440e79523e11eb8a8a22c06636f017ab33d4440ba1fd2034f` |
| `tests/test_measure_experimental115.py` | `faaa3b0099858df46d7bfbb17f0eca16a6eee75dc21b5874b7d2cb8a6b064558` |
| `tests/measure_summary116.cpp.in` | `d32685cd983aa5f3fc9e1116281ef702df6723ae65dcedec465e291e9d05c196` |
| `tests/test_measure_summary116.py` | `0b6c72531662c7a0f55fcf239b7e138d40c362bb96ac2f52a4dc4417c789c376` |

Sabit RED Measure.cpp SHA-256 `8875a1d478d17da8b9451d65b4c54850f63b574abff57a692d9aed05642b5b48`, Frame başlığı `ae28662a8f16642e49745f58c80d5913c91818ea898354107d2dfdc1ed95e221`, resource başlığı `e92e615b5225f446b339f0ab2f7e9a40782a5158811a2a2c178d72415b787de4`. Güncel resource başlığı `ed1397f69e8adbc9244b1289107eec3702ca2fb598126faac246375694b9bed2`. Her iki Recorder başlığı `79f28a0417ec8a4e8b17ea32d1babfcde92e87727abc7e80d1cfb8f9d065a2f9`. Ek derleme girdilerinin kimlikleri A5 JSON'larında.

Öz incelemede FG-GPU yazarı yalnız kısa akümülatör mutex'ini alıyor. Start ve Finish bunun öncesinde ölçüm mutex'ini tutuyor. FG-GPU üretim kodu Recorder yazma çağrılarından döndükten sonra akümülatöre giriyor. Finish bu kilit altında Active'i kapatıp ortalamayı kopyalıyor, ardından kilidi bırakıp Recorder, GuideSafetyStatus, günlük, dosya ve restorasyon işlemlerine ilerliyor. Ayrı kilit, DX9-host FG yolunun ölçüm özeti dosya yazımını beklemesini önlüyor. Mevcut zamanlayıcı doğrulanmış tamamlanmış sorguyu tek sefer veriyor. Ek GPU sorgusu, bekleme veya günlük ayrıştırma yok.

A5 fixture'ı gerçek Measure/Recorder ve Frame telemetri gövdesini derliyor. GPU tarafında tamamlanmış sorgu payload ve submit zamanı, D3D aygıt başlatma ve journal scope kontrol ediliyor. Saat, Config depolaması, guide durum okuması, exe yolu ve günlük sink'i sınır çiftleri. Dosya gerçek geçici dosya sisteminde yazılıyor. E4 ve C2 dört gerçek ImGui çeviri birimini kullanıyor. Foveation fixture'ı DX12 telemetri şemasıyla önceki vakalarını yürütüyor. DX9-host collector çağrısı o dar fixture'da yanlış yola düşerse test hata veriyor. Gerçek collector davranışının kanıtı bağımsız A5 fixture'ı. Recorder bilinen bir uygulanan çarpan üretmediği için Fixture gerçek SDK yolundan bilinen çarpan yaratmıyor; pozitif çarpan eki üretim koşulunda incelendi.

Upstream uyarlaması ve alınan kod yok, `Ported-from` uygulanmıyor. MIT runtime veya Daniel değişmedi. Yeni HostProgress/GuideProgress sarmalayıcısı, NVIDIA/ANR/Daniel ikilisi, A3/A4 değişikliği, ref değişikliği ve yayın yok. Tam 53 CPU grubu, commit/yama, uzak bayt doğrulaması ve paketleme controller aşaması. Windows çalıştırılmadı, fiziksel GPU veya oyun testi yürütülmedi. Etkin ölçüm başına yeni Recorder okumasının oyun içi süre maliyeti bu fixture'ın ölçtüğü kapsam dışında.

Ham kanıt 318 dosya, 331.149 bayt, en büyük dosya `hooks/results.json` 24.060 bayt. Çalıştırılabilir ve derleme dizini kalmadı. A5/E4/M1 geçici derlemeleri kendi temizliğini yaptı; C2, Foveation ve hook ikililerinin boyut ve hash kayıtları ilgili `removed-artifacts.json` dosyasında.

## İkinci ve son üretim denemesi — gerçek host FG rotası

Bu bölüm ilk adayın DX9-host üretim bağlantısı hakkındaki değerlendirmesinin yerine geçiyor. İlk aday `29b74c1350d7185b5971d9c05a7f63358d16cf8a`, ağaç `71fc5923f7285b728baacec8117c82fa44731ee7`. Bağımsız inceleme, ilk adayın yalnız `Transport::Dx9Host` kabul eden toplayıcısına gerçek host sunumunun ulaşmadığını saptadı. İlk adayın tam CPU koşusu kesildi ve kabul tamamlanmadı. Önceki RED/GREEN ve ham kanıtlar tarihsel sonuç olarak aynen saklandı.

`tools/dx9-x86/host.cpp:286,379,548` D3D11 aygıtı ve sarılı swapchain ile sunum yapıyor. `Dx11wDx12SC::Present`, `dx11_with_dx12_sc.cpp:859–863`, mevcut FG Render çağrısında `Dx11DepthCrossing::BridgeHost()` sonucunu iletiyor. Bu karar mevcut `Util::IsDx9BridgeHost()` ile `OptiScalerDx9Host.exe` sürecini saptıyor. Yalnız A5 telemetrisine ait bu bayrak gerçek `Render` → `Frame` yolundan mevcut NR örneği kapısına ulaşıyor. Render'ın `Transport::Dx12` argümanı aynı kaldı. Bu transport Foveation dahil görüntü politikalarında kullanılıyor. Bayrağın varsayılanı false olduğundan native DX12, sıradan DX11 FG ve oyun içi doğrudan DX9→DX12 FG sunumu kaynak olarak dışarıda. `RenderResource` ve diğer varsayılan çağrılar da aynı varsayılanı kullanıyor.

`OptiScalerDx9Host.exe` D3D9, DXGI ve OpenGL x86 köprülerinin ortak yardımcı süreci. `dx9_wire.h:99` içindeki `Hello` özgün oyun API'sini taşımıyor. Bu nedenle kapsam mevcut yardımcı sürecin DX11 FG Render çağrısı. Bir oyunun özgün API'si hakkında sınıflama yapılmıyor. Bağımsız kaynak/epoch, tazelik, tamamlanmış sorgu, tek Poll, günlük sınırlaması, zaman penceresi ve normal NR önceliği kuralları önceki adayla aynı.

### Rota RED ve son GREEN

GCC 14.2.0/UBSan ile `29b74c` git nesnelerindeki gerçek üretim kaynakları, düzeltmeden önce iki kez başarıyla derlendi ve bağlandı. 14 çalışma zamanı vakası yürütüldü. 11 kontrol geçti. Üç host vakası beklenen çıkış 1 ile başarısız oldu:

| Vaka | İlk aday | İkinci aday |
| --- | --- | --- |
| `fg_gpu_only` | Gerçek çağrıda dört Poll ve tek FG-GPU günlüğü, özette `NR ms bilinmiyor` | `NR ms 4.7 (FG-GPU)` |
| `fg_gpu_rejections` | `NR ms bilinmiyor` | Yalnız kabul edilen `6.0 (FG-GPU)` |
| `fg_gpu_window_reset` | İlk pencere `NR ms bilinmiyor` | Sırasıyla `3.0 (FG-GPU)`, `bilinmiyor`, `10.0 (FG-GPU)` |
| `native_dx12_no_fg_gpu`, `non_host_dx11_fg`, `direct_dx9_no_fg_gpu` | Her biri geçti | Her biri geçerli `nrMs=7.000` günlüğünü ve özette `NR ms bilinmiyor` değerini doğruladı |

Fixture üç gerçek çağrı deyimini, üretim Render ve Frame imzalarını ve varsayılan argümanlarını, Render→Frame deyimini, Frame telemetri bloğunu, `BridgeHost` ve `Util::IsDx9BridgeHost` gövdelerini derliyor. Tüm yolların gerçek Render transport'u hâlâ `Dx12`. Kernel/Windows/COM girişleri, gerçek sorgunun tamamlanmış payload ve submit zamanı, guide journal scope, swapchain SDR sorgusu, Render'ın Frame öncesi cihaz ve kaynak hazırlığı ile süreç exe yolu CPU sınırları. Çalıştırılan host adı kararı gerçek gövde, platformun büyük/küçük harf kıyaslaması Linux uyarlaması. İlk fixture'daki sentetik `Dx9Host` transport girişi kaldırıldı. Foveation, Host Progress ve FSR admission fixture'larında yeni argüman için yalnız sınır uyarlaması var. FSR fixture'ı gerçek çağrının host işaretini aktardığını da kontrol ediyor. Mevcut assertion'lar korunuyor.

### İkinci deneme komutları

Çalışma dizini `/workspace/lemmylevni-src`, `PYTHONDONTWRITEBYTECODE=1`, `$proof=/tmp/lemmylevni116-evidence/A5`.

| Komut | Çıkış ve gözlem |
| --- | --- |
| `python3 tests/test_measure_summary116.py --route-baseline --out "$proof/route-red"` | 1. İki UBSan derleme/bağlantı 0, 3 beklenen fonksiyonel hata, 11 geçen kontrol. |
| `python3 tests/test_measure_summary116.py --out "$proof/route-green"` | 0. İki UBSan derleme/bağlantı 0, 14/14 geçti. |
| `python3 tests/test_measure114.py --repo /workspace/lemmylevni-src --out "$proof/route-c2"` | 0. 15/15, hata ve atlanan 0. |
| `python3 tests/test_measure_experimental115.py --repo /workspace/lemmylevni-src --out "$proof/route-e4" --baseline 9ae86940869b3f30f6a79b954d5558e576a3ef60 --without-dxgi-fence` | 0. 15/15 eski ve güncel C2, 15/15 karşılaştırma, 6/6 fence'siz E4, 3/3 kaynak sözleşmesi, 8/8 aynı ortak kaynak, 8/8 derleme/bağlantı, bağlı A5 14/14. |
| `python3 tests/test_foveation_present.py --out "$proof/route-foveation"` | 0. Derleme 0, 36/36. |
| `python3 tests/test_host_progress_core.py --repo /workspace/lemmylevni-src --out "$proof/route-host-progress"` | 0. ASan/UBSan derleme 0, 12/12. |
| `FSR_ADMISSION_1472_OUT="$proof/route-fsr-admission" python3 tests/test_fsr_admission_1472.py` | 0. UBSan derleme ve çalışma 0, `checks=76 failures=0`. CPU fixture derleyicisinin `anrTagsAcceptedThisFrame` kullanılmıyor uyarısı günlükte. |
| `git diff --check` | 0. |

### Son aday kimlikleri ve kanıt

| İlk adaydan farklı kaynak veya fixture | SHA-256 |
| --- | --- |
| `OptiScaler/dlssnr/amd/PresentExperimental.h` | `b459358ed1c23d31b592a9f66b0fb37beb1f9937d537b224c0458e8159eff283` |
| `OptiScaler/with_dx12/dx11_with_dx12_sc.cpp` | `e7bc37f0b867adbc782d36448bcc9486f278e79cee5b0d448842df2524e29c07` |
| `tests/foveation_present_fixture.cpp.in` | `05413431d1467d56f1f5ae6a577d80c0a3b883efdc1f79257c0cbacd1133d2b8` |
| `tests/host_progress_core.cpp.in` | `cf1b6aa76802ca201c502eefbd5f432af1da5145e03a5cf1f7dee2f77b48ba91` |
| `tests/measure_summary116.cpp.in` | `637b5103fdc7c551d8ef52f717f162e480e3d7c6186f39f784b8e6045f9d40da` |
| `tests/test_fsr_admission_1472.py` | `7dd541b7c763465d8e7063d416390cd49322819c6f3b0bf04717d032514bc3ab` |
| `tests/test_measure_summary116.py` | `d46238b214ef603a2482e360ab7d793cd91dae9fe4bd725efe78df445063204d` |

`targeted-route-fix.json` 128.287 bayt, SHA-256 `796b46465647ae64fa85358069a01ed338a6407d031be265f7e77e739576a90f`. İçindeki ek sonuç dosyaları ve test çıktıları özgün UTF-8 baytları, uzunlukları ve hash'leriyle saklı. RED için 19 kaynak girdisinin hash'i aday git nesneleriyle, GREEN için 19'u son çalışma ağacıyla doğrulandı. Önceki izlenen `targeted.json` bayt eşit, SHA-256 `73e64d4f1b503bbb2a804491edf5694414c000a5be3b3c41584cf4b3b9080cf3`. Hedefli ham kanıt ve ilk inceleme karşı örneği 559 dosya, 638.815 bayt. En büyük dosya 24.060 bayt. Test ikilileri çıkarıldı. Denetleyicinin ayrı ilk CPU geçici çıktısı bu sayımlara dahil edilmedi.

Üretim kapsamı yalnız çağrı zincirinin host işareti ve mevcut FG-GPU toplayıcı kapısı. Sayaç, FPS, pencere, sürüm, kaynak görüntü ve GPU iş akışında başka A5 revizyonu yapılmadı. Tam CPU, commit, yayın, Windows, fiziksel GPU, oyun ve oyun içi süre ölçümü bu fix raporunda doğrulanmış sayılmıyor.
