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
