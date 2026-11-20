# Kopyalanmış DLL durumunda Mochizuki veri kökü ayrışması

## Sonuç ve kanıt sınırı

**Üretim fonksiyonlarıyla koşullu kök ayrışması yeniden üretildi.** Host kontrolü başarılı yazma bildiriyor ve `_storage_/dlssnr-amd.ini` oluşturuyor; runtime'ın seçtiği oyun klasöründeki `dlssnr-amd.ini` değişmiyor. Aynı dizin düzeninde host model menüsü Small seçerken runtime ayar/model seçimi Classic oluyor.

Bu, çalıştırılmış bir Windows oyunu veya başarıyla yüklenmiş Mochizuki oturumu kanıtı değildir. Gerçek DLL yüklenmesi, provider ABI, sürücü, GPU ve model ağırlıkları denenmedi. Statik yükleme zincirinde menü doğrulamasının zorunlu yükleme kapısı olmadığı doğrulandı; geçerli kopyalanmış runtime DLL gerçekten yüklenirse bu ayrışmaya giden kod yolu mevcut.

Kaynak yalnız tarihsel frozen7 ağacı: `/workspace/scratch/6421d6e9d4e7/lemmylevni-optimized-alias`, commit `7cabb2f48974ce213eb3a78cf9c2fd8dfad9475c`, tree `4b461b7fdaf33e1ca570855036d7604fad0df491`. Aktif yeni profil düzeltmesi probda kullanılmadı. Başlangıç ve son git durumu temiz; kaynak değişikliği, commit veya uzak yazma yok. Bütün çıktılar bu takip dizininde.

## Tek prob

`reproduce.py` mevcut gerçek üretim fonksiyonu çıkarıcısını kullanır. `Util::DllPath`, `DllDirectory`, `DataDirectory`, host `File/Read/WriteChanges/OriginalModelInstalled/Int4ModelInstalled`, runtime `File::Read`, menüdeki gerçek `runtimeRoot` ifadesi, `ResolveModelSelection` ve `VerifyMochi` çalıştırılır. Algoritmalar yeniden yazılmadı.

Win32 modül konumları, dosya nitelikleri ve tek-yazarlı dosya yayınlama sınırları kontrollü fixture'dır. Modül ve model dosyaları yalnız varlık sentinel'ıdır; PE veya ağırlık değildir. Menü doğrulamasında eksik manifest nedeniyle hash callback'i hiç çağrılmadı; başarılı kriptografik doğrulama taklidi yapılmadı.

Tek C++20/UBSan derlemesi exit **0**, tek çalıştırma beklenen ayrışma exit **23** verdi. Komutlar `commands.json`, ham çıktılar `compile.log` ve `run.log`, gözlemler ve kaynak SHA-256 değerleri `RESULT.json` içindedir. `product_failure_proven=false` bilinçli sınırdır.

Fixture düzeni: host ve runtime DLL yolları `game/_storage_`; EXE, Network INI ve `dlssnr-amd` modeli `game` altında. `_storage_/dlssnr-amd` yoktur.

| Gözlem | Host / menü | Runtime veri yolu |
|---|---|---|
| Kök | `game/_storage_` | `game` |
| Başlangıç warm-up | 0 | 7 |
| Classic model varlığı | Menüde sunulmuyor | Varlık denetiminde mevcut |
| Model seçimi | Small, kopya kökü altından | Classic, oyun kökü altından |
| Warm-up düzenlemesi | Başarı, yeni INI, değer 2 | Değer 7; INI byte'ları aynı |
| Yerel dosya doğrulaması | false, manifest eksik | Bu probda çalıştırılmadı |

## Gerçek ulaşılabilirlik zinciri

- `Util.cpp::DllPath` host modül dosyasını doğrudan `GetModuleFileNameW(dllModule,...)` ile alır. EXE/veri fallback'i yoktur.
- `AmdBridge.cpp::Directory` aynı host DLL parent'ını döndürür. `HasFiles`, aktif Mochizuki ve bu kökte runtime DLL'nin regular file olması koşulunu denetler. Backend bu Directory ile oluşturulur.
- `LmxxfBackend.cpp::EnsureRuntime`, `directory/MochizukiNrRuntime.dll` için doğrudan `LoadLibraryW`, ardından `GetProcAddress`/`GetApi` çağırır. Bu işlev `VerifyMochi` veya manifest doğrulaması çağırmaz. Geçerli PE, yüklenebilir bağımlılıklar ve kabul edilen ABI yine gereklidir; sentinel bunları kanıtlamaz.
- `Selector.cpp` ilk backend isteğini dondurur; eksik backend değeri Mochizuki'ye gider. `NrEngineMenu.h` yalnız kullanıcı denetim düğmesine basınca check callback'ini çalıştırır. Menüdeki false sonucundan otomatik olarak “DLL yüklenmesi engellendi” çıkarılamaz.
- Runtime `DllDirectory`, `LmxxfNrGetApi` adresini içeren gerçek modülü bulur. `DataDirectory`, modül yanında `dlssnr-amd` yoksa EXE yanında arar ve ilk sonucunu cache'ler.
- `PrepareFrame`, `TheFile().SetPath(DataDirectory()/dlssnr-amd.ini)` yapar; `StartBuild` aynı DataDirectory'yi model/shader çalışma köküne verir. Host kontrolü ve menü ise DLL parent'ında kalır.

Kaynakta DataDirectory dizin olma şartı yerine yalnız başarılı `GetFileAttributesW` denetliyor. Bu davranış, ileride ortak çözümleyici oluşturulurken yanlış tür/reparse adayını sessizce güvenilir kabul etmek için örnek alınmamalı.

## Güven denetimleri birbirinden ayrı

1. `packaging/v164/build.py::verify_seal` ve v20 paket üretimi, paket envanteri ve dosya kimliklerini mühürler; runtime'ın her DLL yüklemesinde bu fonksiyonların çalıştığı anlamına gelmez.
2. `NrEngineAssets.h::VerifyMochi`, receipt'teki DLL kimliği, sabit model SHA değerleri ve gerekli shader boyut/varlığını denetler. Model/DLL hash callback'i `CheckedAsset::Open` ile uygulanır; göreli yol ve symlink denetimleri vardır.
3. `nr_model_identity.hpp::FilePin`, gerçekten tüketilen modelin hash/byte kimliğini çıkarır ve Windows'ta okumayı koruyan handle'ı tutar. `nr_runtime.cpp` bunu yüklenen-model telemetry'sine aktarır. Burada beklenen release hash'ine eşitlik zorunluluğu eklenmiş değildir; FilePin'i hash allowlist yükleme kapısı diye anlatmak yanlış olur.

`tools/build-mochizuki-runtime.cmd` incelenen kaynakları doğrudan derler; bu zincirde ayrıca sealed/hash loader overlay'i bulunmadı. Daniel'ın ayrı doğrulanmış yükleyicisi Mochizuki zinciri sayılmamalı.

## En küçük güvenli düzeltme sözleşmesi

**Global `Util::DllPath` değiştirilmemeli.** Mochizuki için modül kökü ile veri kökünü açıkça ayıran dar bir çözümleme sözleşmesi kullanılmalı:

- **Modül kökü:** gerçekten yüklenen/yüklenecek Mochizuki DLL konumu. DLL yükleme yolu ve doğrulanan DLL aynı dosyayı işaret etmeli. EXE klasörüne yeni DLL arama fallback'i eklenmemeli.
- **Veri kökü:** runtime'ın desteklediği sınırlı modül-parent → süreç EXE-parent kararı. Host Network okuma/yazma, model varlığı, profil model önkontrolü, menü model seçimi, runtime INI ve model/shader kökü aynı seçimi kullanmalı. Bağımsız zamanlarda farklı kök cache'lenmesi önlenmeli; seçilen kök teşhis çıktısında görülebilmeli.
- **Manifest doğrulaması:** mevcut tek-köklü VerifyMochi çağrısını sadece EXE köküne taşımak yeterli değil. Manifest/model/shader veri kökünden, DLL hash'i modül kökündeki gerçek kopyadan doğrulanmalı. Orijinal DLL doğru ama yüklenen kopya farklıysa doğrulama başarılı sayılmamalı. Sabit model pinleri, receipt şeması, boyut/hash, relative path, symlink/reparse ve file-handle korumaları gevşetilmemeli.
- **Geçersiz aday:** gerçek dizin olmayan, reparse/symlink olan, okunamayan veya receipt/model kimliği uyuşmayan aday başarısızlık olarak görünmeli. Yeni indirme, keyfî üst-dizin taraması, dosya kopyalama veya yeni INI'ya sessiz geçiş eklenmemeli.
- **Yazma:** seçilen runtime INI atomik olarak güncellenmeli. Başarısız çözümleme/yayınlama, başka kökte boş yeni ayar dosyası oluşturup başarı döndürmemeli. Var olan kullanıcı INI'sını otomatik birleştirme/taşıma bu düzeltmenin kapsamına eklenmemeli.
- **Normal x64:** modül ve veri aynı oyun kökündeyken bugünkü yollar değişmemeli.
- **x86 köprü:** 64-bit host `OptiScaler64/OptiScalerDx9Host.exe` olarak çalışır; kendi EXE klasöründen `OptiScaler.dll` yükler. Süreç EXE'si, 32-bit oyunun EXE'si değildir. Normal veri/manifest/model kökü `OptiScaler64` kalmalı; kullanıcı oyununun üst köküne zorlanmamalı.

LUT/profil depolama ve diğer OptiScaler eklentileri için bütün DllPath çağrılarını topluca değiştirmek bu dar düzeltmenin parçası değildir. Profil `Prepare` içindeki model önkontrolü ise aynı runtime veri köküne bağlanmalıdır. Gerçek runtime DLL host DLL'den bağımsız bir konuma yönlendirilmişse, hangi kökün kullanılacağını başarıyla yüklenen modülden edinmeden tahmin etme.

## Sonraki görevin sınırlı kabul koşulları

Bu tek senaryo yeni kök sözleşmesine bağlanarak host okuma/yazma ve runtime ayarının aynı dosyada buluştuğu gösterilmeli. Buna normal x64, normal x86 `OptiScaler64`, her iki veri adayının mevcut olması, yalnız veri adayının eksik/geçersiz olması ve doğru manifest/orijinal DLL yanında yanlış kopya DLL vakaları eklenmeli. Gerçek hash kontrolleri ve profile failure atomicity korunmalı. Model indirmesi veya GPU çalışması olmadan yalnız CPU/path/trust sınırı iddia edilmeli; oyun kabulü ayrıca kanıtlanmalı.

Bağımsız salt-okuma incelemesi aynı modül/veri kökü ayrımını ve menü doğrulaması ile gerçek yükleyicinin farklı kapılar olduğunu doğruladı. Bu denetim sonraki kaynak görevi içindir; mevcut paket veya profile-fix gate sonuçlarını değiştirmez.
