# Task 2 · C++ model seçimi ve menü doğrulaması

Taban revizyonu `59b2160d596caa6050e85a92b13043108a278688`. Çalışma dalı `stabilization/model-default-20`. Bu görev kaynak dosyalarını çalışma ağacında bıraktı. Commit ve index işlemleri denetleyiciye ait.

## Değişen kaynaklar

| Dosya | İşlev |
| --- | --- |
| `OptiScaler/dlssnr/backend/NrAssetModelSelection.h` | Gerçek `lemmy::Parse`, `Settings::Effective` ve `nr::model_paths::base` ile kurulu dosyadan seçim yapar. Windows'ta aynı `ReadText` ve `GetFileAttributesW` semantiğini kullanır. Taşınabilir doğrulayıcı dosyaları 16 MiB sınırıyla okur ve mevcut sembolik bağlantıyı hesaba katar. |
| `OptiScaler/dlssnr/backend/NrEngineAssets.h` | Çözümlenen dosyanın aile hash'ini ve gerektiğinde INT4 hash'ini mevcut doğrulayıcıyla denetler. Önceki dört argümanlı `VerifyMochi` çağrı biçimini destekler. |
| `OptiScaler/dlssnr/DlssNr_Menu.cpp` | Mevcut Config nesnesinden Original ve etkin INT4 bayraklarını alır. Elle doğrulama aynı seçim anlık görüntüsünü kullanır. |
| `tests/nr_engine_assets.cpp` | Gerçek doğrulama ve izleme işlevlerini diskteki INI, manifest, dosyalar ve sembolik bağlantılarla çalıştırır. |
| `tests/test_mochizuki_model_alias20.py` | Sonuç kaydının kaynak kimliklerine seçim yardımcısını, menüyü, parser/okuyucu başlıklarını ve iki ortak INI örneğini ekler. |

`packaging/v20/tests/fixtures/opennr/OptiScaler.ini` ve `dlssnr-amd.ini` Görev 1’e ait, birlikte commit edilmesi gereken test bağımlılıklarıdır. Pinned 1.6.4 kaynak paketindeki dosyalarla baytları aynıdır. SHA-256 değerleri sırasıyla `f2e377347291d86a2ce64d5902743cbc6196562eb03b1d1873fcd14d03528d54` ve `7c74b726699201cc88dedeb1ef29930d44c9e8cfc1f028191e647a15e09c5a82`.

## Doğrulama kanıtı

Aşağıdaki yollarda `E=.superpowers/sdd/model-selection-20261120`. Komutlar çalışma ağacının kökünden çalıştırıldı.

| Çalıştırma | Sonuç | Kanıt |
| --- | --- | --- |
| RED, üretim değişikliğinden önce. `python3 tests/test_mochizuki_model_alias20.py --out "$E/task-2-red"` | Runner 1. Her iki derleme 0. Host 15/15. Assets alt süreci SIGABRT (-6), “default Classic without Small must be ready” önermesinde. Bu ilk fixture Classic'i açıkça seçti ve Optimized=0 kullandı. | `task-2-red/results.json`, `assets-run.log` |
| Tam eşleşen ek negatif kontrol. Dört kaynak dosyası `git show 59b2160:<path>` ile ayrı bir geçici ağaçta oluşturuldu. Tabanın gerçek VerifyMochi gövdesi, iki birebir INI ve yalnız Classic ile çalıştırıldı. | Derleme 0. İki host bayrağı kapalı, Optimized=1, Small ve INT4 yokken “exact shipped default with only Classic must be ready” önermesi SIGABRT (-6) üretti. | `task-2-exact-red/results.json` içinde tam derleme komutu ve çıkış kodları, `task-2-exact-red/source/tests/nr_engine_assets.cpp` içinde kaynak. Çalıştırma komutu ilgili kanıt dizininde `./assets`. |
| Son GREEN. `python3 tests/test_mochizuki_model_alias20.py --out "$E/task-2-exact-green"` | Runner 0. İki g++ C++20/UBSan derlemesi ve iki yürütme 0. Host 15/15, picker 14 adlandırılmış seçim satırı, aşağıdaki bağımsız doğrulama ve cache geçişleri geçti. | `task-2-exact-green/results.json`, `host-run.log`, `assets-run.log`. Kayıttaki tüm kaynak ve fixture hash'leri mevcut dosyalarla ayrıca karşılaştırıldı. |
| Gerçek ImGui ile mevcut menü kontrolü. `g++ -std=c++20 -O1 -IOptiScaler/include -IOptiScaler/include/imgui -Iexternal/freetype tests/nr_engine_menu.cpp OptiScaler/include/imgui/{imgui,imgui_draw,imgui_widgets,imgui_tables}.cpp OptiScaler/include/imgui/misc/freetype/imgui_freetype.cpp -l:libfreetype.so.6 -o "$E/task-2-imgui/nr_engine_menu"` ve ardından `"$E/task-2-imgui/nr_engine_menu"`. | Derleme ve yürütme 0. Elle doğrulama, tekrar doğrulama ve kareler arası cache kontrolü geçti. İlk yerel denemede sistemde freetype2 pkg-config dosyası bulunamadı. Başarılı komut repo başlıklarını ve kurulu FreeType kütüphanesini kullandı. | `task-2-imgui/compile.log`, `run.log`, `missing-system-freetype-headers.log` |
| Değiştirilen tam `DlssNr_Menu.cpp` için Windows x64 hedefli sözdizimi kontrolü. Pinned toolchain ve üretim derleyici argümanları, mevcut çalışma ağacına uyarlanmış overlay, PCH kapalı, `/Zs`. | clang Windows hedefiyle 0 ve tanı çıktısı boş. Windows tarafındaki gerçek okuyucu ve dosya öznitelikleri yolu da derlendi. | `task-2-windows-syntax/command.json` içinde tam komut, `diagnostics.log`, `exit.txt`. |

İki gerçek INI'nin kullanıldığı GREEN örneği yalnız eski isimli Classic ağırlığını içerir. Diğer davranış kontrolleri yeni Classic takma adıyla Small olmaksızın kabulü, eski adın takma addan önce seçilmesini, yanlış hash, aynı boyutta bozuk DLL, eksik shader, yinelenen ve güvensiz kayıtların reddini kapsar. Gerçek dosya, aynı boyutlu hedefe sembolik bağlantı ve bozuk hedefli eski bağlantı ayrı ayrı sınandı. Eski ağ erişilemiyorsa Network Old → Small geri dönüşü, zorunlu Original/INT4 için eksik Classic veya INT4 reddi ve Small/Experimental için Classic mevcutken Small eksikliğinin reddi geçti. Optimize tercihi çalışma zamanı INI'sinde korunur. Gerçek OptiScaler Config bayrakları menüye mevcut çağrı yolundan gelir; `MochizukiInt4 && MochizukiAco` ifadesi aynıdır. Test, birebir OptiScaler INI'sini ve bayrak değerlerini kontrol eder, Config sınıfının başlatılmasını çalıştırmaz.

Cache testi, 1–999 ms aralığında her milisaniye yapılan çağrıları, 1000 ms'deki yeniden seçim kontrolünü, aynı boyut ve yazım zamanıyla INI değişimini, INI silinmesini, Classic dosyasının silinip gelmesini, eski adın takma adı gölgelemesini, Small→Experimental geçişini, etkin INT4 bayrağı değişimini ve INT4 dosyasının silinmesini kapsar. Seçili host bayraklarının değişimi hemen geçersiz kılar. Disk seçimi yalnız ekranda daha önce doğrulanmış bir sonuç varken saniyede en fazla bir kez okunur. Açık Original veya etkin INT4, Network INI okumasını atlar. Model hash'leri yalnız elle doğrulamada hesaplanır. Aynı adlı normal dosyanın içeriği yerinde değişirse yeniden hash için kullanıcı düğmeyi kullanır.

## Kapsam

Windows CNG ve kapalı ağırlıkların yerine fixture, yedi baytlık DLL'nin gerçek sabit SHA-256 değerini ve birebir içeriğini denetler; model dosyalarında aile hash'leri için kontrollü yedi bayt kullanır. Gerçek üretim hash/manifest/pin seçim mantığı, gerekli shader varlığı ve boyutu çalıştırıldı. Host testindeki Win32 öznitelik ve GPU LUT sınırları sonuç kaydında belirtilmiştir. Başlatma, Windows yürütmesi, model dönüşümü, GPU veya oyun kabulü bu görevde ölçülmedi.

Menü mevcut mühürlü runtime kökünü, yüklü OptiScaler DLL'sinin dizinini kullanır. x86 örneğinde doğru `OptiScaler64` kökünün üstünde ters seçim isteyen yanıltıcı bir INI vardır. Çalışma zamanı ayrıca bazı RE Engine oyunlarındaki `_storage_` DLL kopyaları için EXE dizinine bakabilir; bu değişiklik mühürlü menü doğrulamasını o bölünmüş yerleşime genişletmez.

Tarihsel `packaging/v11/tests/receipt-validator.cpp` çağrısı kaynakta korundu. `model-recovery.py` 253. satırdaki çağrıdan önce açık Experimental seçer, 404. satırda iki aile de vardır, 440. satırdaki ekleme/kaldırma deneyi Classic yokken yalnız Small kullanır. Beklenen doğruluk değerleri korunur. Tarihsel testler ve paketler değiştirilmedi.

## İnceleme düzeltmesi 1 · Model dizininin türü

Bir önceki sonuçta `dlssnr-amd` dizini aynı baytları gösteren sembolik bağlantıyla değiştirildiğinde manuel denetim başarısız oluyor, ancak menü önceki sonucu koruyordu. Düzeltme, seçim kaydına dizinin kendisini izleyen `symlink_status(data, error).type()` değerini ekler. Gerçek dizinden bağlantıya ve bağlantıdan geri geçiş bir sonraki 1000 ms kontrolünde eski sonucu geçersiz kılar.

Önce yalnız `tests/nr_engine_assets.cpp` değiştirildi. Test, kaynak klasörü yeniden adlandırır, aynı yere işaret eden göreli bir dizin bağlantısı oluşturur ve sonra ilk dizin yapısını geri getirir. Gerçek `VerifyMochi`, ilk yapıda başarılı, bağlantı varken başarısız ve geri yükleme sonrasında başarılıdır. İzleyicinin her iki geçişi de yakalaması ayrı önermelerle sınandı.

Çalışma ağacının kökünden iki kez aynı derleme yapıldı. İlk çalıştırmada `E=.superpowers/sdd/model-selection-20261120/task-2-fix1-red`, ikinci çalıştırmada `E=.superpowers/sdd/model-selection-20261120/task-2-fix1-green` kullanıldı.

```bash
mkdir -p "$E"
g++ -std=c++20 -O1 -g -Wall -Wextra -Werror -Wno-misleading-indentation -fsanitize=undefined -fno-sanitize-recover=all -I. -Iexternal/nlohmann tests/nr_engine_assets.cpp -o "$E/assets" > "$E/compile.log" 2>&1
```

RED yürütme komutu `"$E/assets" "$E" > "$E/run.log" 2>&1`. Derleme 0; shell yürütme kodu 134 (SIGABRT). Hata `model directory became a symlink` önermesinde oluştu, hemen önceki manuel reddetme önermesi geçti.

GREEN yürütme komutu `"$E/assets" "$(realpath "$E")" > "$E/run.log" 2>&1`. Derleme ve yürütme 0. Logda `PASS picker invalidates real directory -> symlink -> real directory`, önceki 14 seçim senaryosu, cache ve bütünlük denetimleri yer alır. İki kanıt klasörü de `compile.log`, `run.log` ve `exit.txt` içerir. Düzeltme öncesi kaynaklar `task-2-fix1-before/` içinde bulunur. Bu turda yalnız seçim yardımcısı ve ilgili C++ testi değişti.
