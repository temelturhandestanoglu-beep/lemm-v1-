# C++ görevi · Optimized model adları

Taban `56dbca1a27116e3be0d56e6f946ab4a856028c3f`, dal `stabilization/optimized-alias-20`. Buradaki sonuçlar bu çalışma ağacının C++ kaynakları içindir. Commit ve yayın işlemleri görev kapsamında yapılmadı.

## Üretim değişiklikleri

- `OptiScaler/dlssnr/backend/mochizuki_runtime/LemmylevniSettingsCore.h` dosyasında `lemmy::Parse`, iki adı da Old/Classic ailesine eşler. Geçerli bir açık Optimized anahtarı bulunana kadar son Model değeri örtük optimizasyonu belirler. Geçerli bir anahtardan sonra mevcut son-geçerli-boole davranışı belirleyicidir. Hiçbir Model veya Optimized satırı olmayan dosyanın ayarları değişmez.
- `OptiScaler/dlssnr/DlssNr_Menu.cpp` dosyasında başarılı ayar yazımından sonra host model bayrakları yalnız gerçek Network seçme olayı gerçekleşirse güncellenir. Kullanıcı menüde zaten gösterilen aileye tıklayabilir. Dar kapsam genişletmesiyle kapatılan ilk sorun, başka bir ayarı değiştirdiğinde Classic kurulmamış bir kullanıcıda Original bayrağının zorlanmasıydı.
- `OptiScaler/dlssnr/backend/MochizukiProfilesMenu.h` dosyasındaki `ResultPresetAdapter` karşılaştırma düğmesinin ikinci yan etkisini giderir. Hedef Network alanları diskten yeniden okunup normalleştirilen güncel alanlarla eşleşirse mevcut hazırlama, host/LUT commit ve geri alma işlemleri devam eder. Karşılaştırma çalışırken kullanıcı Network ayarlarını değiştirebilir. Geri dönüş bu en son seçimi korur. Uygulama öncesinde tespit edilen uyumsuzluk host/LUT commit'ini engeller.
- Normal adlandırılmış profil yükleme, generic `ApplyDocument`, `MenuAdapter::PersistNetwork`, model kimlikleri, kurulu INI'ler ve ağırlık doğrulaması korunur. Adlandırılmış profil şeması Optimized alanını depolamaz. Bir tam profilin başka bir oturumda kullanıcının optimizasyon tercihini yeniden oluşturması doğrulanmış bir özellik değildir. Normal profil yazımı kanonik Model yazabilir. Karşılaştırma düğmesi bu tam yazımı yapmaz.

## Test değişiklikleri

`tests/mochizuki_model_alias20.cpp.in`, `tests/nr_engine_assets.cpp`, `tests/test_mochizuki_model_alias20.py`, `tests/optimized_alias_menu_flags.cpp.in` ve `tests/optimized_alias_profile.cpp.in`. Mevcut workflow zaten Python runner'ını çağırır. Yeni adım gerekmiyor.

Eski “uzun Optimized adı Small” beklentisi güncellendi. Geçersiz ve boş Model değerlerinin bağımsız Small beklentileri korunuyor. Gerçek sonuçlar yalnız Classic kuruluyken iki adı kabul etmeyi, küçük ağırlığa geri dönüşü, yanlış içerikli Classic'in reddini, yeni CC dosya adını, INT4 ek dosya zorunluluğunu ve INI baytlarını kapsar.

Host testi hazır değerleri tekrar hesaplamak yerine `File::Read`, `Parse`, `MochizukiFrame`, birleşik çalışma zamanındaki ağ/INT4 atamaları, `Read`, `WriteChanges`, `Updates`, `store::Commit` ve yeniden okuma yolundan geçer. İki ad, harf biçimi, BOM, yorumlar, son Model önceliği, geçersiz/tekrarlı boole değerleri ve açık true/false anahtarlarının her iki sırası literal sonuçlarla denetlendi. Eksik Classic, Original, etkin INT4, ACO kapalı ve RDNA3 girdileri ayrı beklentiler taşır.

Menü testinde gerçek ImGui Network bileşeni ve fare tıklamasıyla birlikte üretim `RenderMenu` çizim/kayıt blokları derlenir. Fast, Interleaved, warmup ve edge alanlarının değişimi bu bloklara bir düzenleme olarak sağlanır. Farklı ve aynı aileyi seçme, gerçek yayın hatası ve bağımsız Original/INT4 değerlerini koruma denetlenir. Karşılaştırmada gerçek Capture, Target, Merge, Prepare, PersistNetwork, Commit, Restore ve ApplyDocument çalışır. Testler etkin karşılaştırma sırasında yeni kullanıcı seçimini, başarısız dosya yayımını, reddedilen model/LUT hazırlığını ve eşleşmeyen Network durumunda host/LUT değerlerinin korunmasını içerir.

## Kanıtlar

`E=.superpowers/sdd/optimized-alias-20261120`. Her satır çalışma ağacının kökünden `python3 tests/test_mochizuki_model_alias20.py --out "$E/<dizin>"` komutuyla çalıştırıldı. Her dizinde `results.json`, derleme ve yürütme logları ile üretilen kesin host test kaynak kodu bulunur.

| Dizin | Runner çıkışı | Host sonucu | Assets çıkışı |
| --- | ---: | --- | ---: |
| cpp-red · Üretim 56 tabanı | 1 | 24 geçti, 17 başarısız; çıkış 1 | -6, yalnız Classic kurulu Optimized önermesi |
| cpp-green · Ayrıştırıcı düzeltmesi sonrası | 0 | 41/41; çıkış 0 | 0 |
| cpp-menu-red-final · Ayrıştırıcı düzeltmesi ve eski üretim menüsü | 1 | 44 geçti, 9 başarısız; çıkış 1; aynı aile, açık INT4 ve yazım hatası kontrolleri geçti | 0 |
| cpp-comparison-red-final · Menü düzeltmesi ve eski üretim karşılaştırma adaptörü | 1 | 57 geçti, 8 başarısız; çıkış 1; tam profil başarı ve atomik başarısızlık kontrolleri geçti | 0 |
| cpp-final-green · Üç düzeltme ve etkin karşılaştırma sırasında model değiştirme senaryosu | 0 | 66/66; çıkış 0 | 0; 14 adlandırılmış model beklentisi ve diğer bütünlük/cache önermeleri |

Bütün tablodaki host ve assets derlemeleri 0 ile tamamlandı. Son çalıştırmada bağımsız ImGui nesne derlemesi de 0. `cpp-final-green/results.json` derleme komutlarını ve kaynak kimliklerini içerir. `cpp-final-green/changed-sources.sha256` yalnız bu görevin 8 dosyasını tanımlar. `git diff --check` temiz. İlk menü test denemelerinde boşta ölçülen yazı yüksekliği ve bir senaryodan sonrakine taşınan host bayrağı düzeltildi. Tablodaki son menü RED kaydı bu test düzeltmelerinden sonradır.

Dört doğrudan ilgili mevcut C++ testi şu komutla derlendi ve yürütüldü.

```bash
E=.superpowers/sdd/optimized-alias-20261120/cpp-compat
mkdir -p "$E"
for t in lemmylevni_settings_store nr_optimized_baseline136 mochizuki_named_profiles mochizuki_profile_transaction
do
    g++ -std=c++20 -I. -Iexternal/vulkan/include -Ithird_party/mochizuki/windows/src/core -IOptiScaler/dlssnr/backend -IOptiScaler/dlssnr/backend/mochizuki_runtime -IOptiScaler "tests/$t.cpp" -o "$E/$t" > "$E/$t-compile.log" 2>&1 && "$E/$t" > "$E/$t-run.log" 2>&1 || exit 1
done
```

Dört derlemenin ve yürütmenin hepsi 0. Bunlar ilk ayrıştırıcı değişikliğinden sonra çalıştırıldı. Son birleşik koşuda gerçek isimli profil ve karşılaştırma adaptörleri ayrıca test edildi.

## Kapsam sınırları

Test Linux CPU üzerinde çalışır. Win32 dosya öznitelikleri, mutex ve atomik dosya yayımı için kontrollü tek-yazıcılı dosya sınırı vardır. Başarısız yayın ayrıca enjekte edilir. GPU ve LUT kaynaklarının hazırlanması yerine kontrollü cihaz/başarısızlık değerleri, ticari model hash'leri yerine tanımlı fixture kullanılır. Model paketleme, gerçek GPU optimizasyon uygunluğu, özel ağırlıkların dönüşümü, Windows'ta oyun başlatma ve kararlı sürüm kabulü bu görevde ölçülmedi.

## Bağımsız inceleme

Son sekiz dosya bağımsız olarak yeniden karşılaştırıldı. Açık P1/P2/P3 bulgusu kalmadı. İnceleyici karşılaştırma düğmesindeki P2 bulgusunun kapandığını doğruladı. Kanıtlar aynı dizindeki `cpp-review.md`, `cpp-review-identity.json` ve `cpp-reviewed.patch` dosyalarında. İncelenen diff’in SHA-256 değeri `ea8da71a64f57ff6f0f27ac88629089c8a4eb2222b0d035741a1bd2d14dce673`.
