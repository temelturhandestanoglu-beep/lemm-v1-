# Bağımsız sunum gözlemcisi

`LemmylevniPresentationObserver.exe`, resmî PresentMon `PresentData` tüketicisiyle gerçek Windows ETW kayıtlarını okur. Oyun sürecinde ETW oturumu veya tüketim iş parçacığı açmaz. Menüdeki açık başlatma isteğiyle çalışır. DLL yükleme sırasında kendiliğinden başlamaz.

**Bu kaynak paketi hazır bir Windows exe içermez.** Buradaki Linux ortamında Windows SDK/MSVC ve canlı ETW/GPU çalıştırması yoktu. Taşınabilir hesaplama, ham kayıt adaptörü ve protokol testleri çalıştırıldı. Windows derlemesi ve oyun testi ayrıca yapılmalıdır; kaynak dosyalarının varlığı derleme kanıtı sayılmaz.

## Sabit bağımlılık ve derleme

Bağımlılık [Intel PresentMon](https://github.com/GameTechDev/PresentMon) commit'i `4e9d9badcca6d400781b65f82ad3abc0ea1df064` olarak sabitlenmiştir. `upstream.lock.json` kaydı, CMake doğrulaması ve protokol backend kimliği birlikte kullanılır. Başka bir sürüm veya değiştirilmiş API kaynağı sessizce kabul edilmez.

Gerekli girdiler:

- Windows 10/11 SDK ve Visual Studio 2022 C++ v143 veya Visual Studio 2026 v145.
- CMake 4.2.2 veya yenisi, Git ve PowerShell.
- Tam, temiz PresentMon checkout'u. Sadece `PresentData` dosyalarını kopyalamak yeterli değildir.
- Resmî [BUILDING.md](https://github.com/GameTechDev/PresentMon/blob/4e9d9badcca6d400781b65f82ad3abc0ea1df064/BUILDING.md) içindeki vcpkg/Python bağımlılıkları. `pmon::common_utilities`, Boost.Asio, cereal, CLI11, concurrentqueue ve WinReg de kullanılır. Bağımlılıklar önceden sağlanmamışsa upstream yapılandırması bunları indirmeyi isteyebilir. Ağ engeli varsa yapılandırma durur; sahte kitaplık veya DLL kullanılmaz.

Örnek:

```powershell
git clone https://github.com/GameTechDev/PresentMon.git C:\Src\PresentMon
git -C C:\Src\PresentMon checkout --detach 4e9d9badcca6d400781b65f82ad3abc0ea1df064
pwsh -File .\tools\presentation-observer\build.ps1 `
    -PresentMonSource C:\Src\PresentMon `
    -BuildDirectory C:\Build\LemmylevniObserver `
    -OutputDirectory C:\Build\ObserverPackage
```

`-Generator 'Visual Studio 18 2026'` ile VS2026 seçilebilir. Varsayılan hedef x64'tür; x64 gözlemci x86 oyun veya sunum sürecini de açık PID ile izleyebilir. `SourceIdentity` içindeki HWND/swapchain/FILETIME alanları sabit 64 bittir. İstemci hedef PID'yi kendi PID'siyle değiştirmez. İsteğe bağlı `-Architecture Win32` yalnız yardımcı sürecin mimarisini değiştirir.

`Attach.cmake`, resmî PresentMon projesini üst proje olarak bırakıp `pmon::present_data` hedefleri oluştuktan sonra yardımcı hedefi ekler. Böylece upstream'in `project()` öncesi vcpkg ve araç zinciri kurulumu korunur. `PMON_BUILD_SCOPE=CONSOLE` seçilir; UI/CEF, servis ve tam SDK kurulumu gerekmez. Derleme yalnız `LemmylevniPresentationObserver` hedefini ister.

Çıktı `lemmylevni-observer/bin/Release/LemmylevniPresentationObserver.exe` olur. Yanında `PresentMon-LICENSE.txt` ve gerçek exe SHA-256'sını içeren `observer-build.json` bulunur. İlgili üçüncü taraf lisans bildirimlerini de dağıtımda koruyun. `observer-build.json` canlı oyun doğrulaması yapıldığını söylemez.

## Menü / host bağlantısı

Windows istemcisi `OptiScaler/telemetry/PresentationObserverClient.h` içindedir. Constructor hiçbir işlem başlatmaz. `Start` ve `Poll` tek UI/control iş parçacığından çağrılır; `RequestStop` başka iş parçacığından çağrılabilir, bekleme veya join yapmaz.

```cpp
namespace P = Lemmylevni::Telemetry::Presentation;
P::SourceIdentity target;
// pid ve hwnd gerçek sunum sahibinden gelir. Proxy swapchain adresini tahmin etmeyin.
if (P::Client::IdentifyTarget(pid, hwnd, 0, contextEpoch, target))
    client.Start(absoluteObserverExePath, target);

P::Snapshot snapshot;
if (client.Poll(snapshot)) {
    // state, flags ve her Value.known birlikte değerlendirilir.
    // Sahip/context değiştiyse eski sayaçları yeni hedefe taşımayın.
}
client.RequestStop();
```

Kaynak kimliği PID + gerçek süreç oluşturulma FILETIME'ı + HWND + native ETW swapchain + host epoch'tur. Swapchain bilinmiyorsa `0` verilir; aynı HWND'de tek akış görülünce bağlanılır. İkinci akış bulunursa sonuç belirsiz olur ve sayısal ölçümler kapanır. En yüksek FPS'li akış seçilmez. Süreç veya kaynak dönemi değişiminde eski gözlemci durdurulur ve yeni açık başlatma isteği gerekir.

Varsayılan `Start(..., true)` çocuğu `CreateProcessW` ile açık exe yolu üzerinden başlatır; shell, yükseltme veya genel handle kalıtımı yoktur. `Start(..., false)` bağlantıyı hazırlayıp `CommandLine()` döndürür; aynı bağlantıya elle başlatılan tek yardımcı da bağlanabilir. Kullanıcıya otomatik ayrıcalık yükseltmesi yapılmaz. ETW erişimi reddedilirse durum `PermissionDenied` olarak bildirilir.

Paylaşımlı bellek ve durdurma olayı oturum kapsamındadır; 128 bit rastgele nonce ve kullanıcıya özgü DACL kullanır. Başlık sürümü/boyutu, backend kimliği, istemci/üretici süreç başlangıç zamanları, tek üretici claim'i ve sıra numarası kontrol edilir. Snapshot 4 KiB'den küçüktür. Yazma sırasında sıra tek, tamamlandığında çifttir; istemci en fazla üç kez tutarlı kopya dener. Okuma oyun iş parçacığını ETW beklemeye sokmaz. `RequestStop` bir atomic istek ve olay sinyali verir; event handle'ı, eşzamanlı sinyal okuyucusu varken kapatılmaz.

## Ölçümlerin anlamı

| Alan | Kanıt ve sınır |
|---|---|
| `displayedOriginal` | Ham `FrameType::Application` etiketi ve pozitif OS display QPC |
| `displayedXeFG` | Ham `FrameType::Intel_XEFG` etiketi ve pozitif OS display QPC |
| `displayedUnknown` | `NotSet`, `Unspecified` veya tanınmayan tür; özgün kareye çevrilmez |
| `displayedRepeated` | Açık tekrar etiketi; yeni görüntü FPS'sinden ayrı |
| `taggedXeFG` | Etiketli çıktı kaydı; dropped kayıt da içerebilir, GPU üretim tamamlanması değildir |
| `droppedPresents` | Ham `FinalState::Discarded`; görüntülenen sayacına girmez |
| `failedPresents`, `lostPresents` | Başarısız veya çözümlenememiş sunum kayıtları; görüntüleme kanıtı sayılmaz |
| `displayedFps` | Ortak iki saniyelik QPC penceresinde display kayıt sayısı / süre; açık repeated hariç |
| `observedMultiplier` | Aynı pencerede `(displayedOriginal + displayedXeFG) / displayedOriginal`; unknown/başka generator/kayıp varsa bilinmez |
| `inputToDisplayMs` | Aynı görüntülenen original kaydına bağlanmış gerçek `AppInputSample` → display QPC ortalaması |
| `frameStartToDisplayMs` | `AppSleepEndTime`, yoksa `AppSimStartTime` → display QPC; girdi gecikmesi değildir |
| `exactGroupMultiplier` | Bilinmiyor: ham API açık grup-sonu/beklenen üye kanıtı sunmuyor |
| `fgGpuMs` | Bilinmiyor: public XeFG API ayrı GPU interval'i sunmuyor |

`observedMultiplier`, istenen veya SDK'nin kabul ettiği çarpanla doldurulmaz. Düşen original ve generated kareler pencere oranını etkileyebilir; oran yalnız o pencerede görüntülenen etiketli içerik sayımlarını anlatır. İstenen ayarın bire bir uygulandığına veya tek bir logical frame grubunun tüm üyelerine ait iddiada bulunmaz. Pencere sınırları nedeniyle kesirli olabilir.

Gecikme yazılım işaretinden OS görüntüleme zamanına kadardır. Monitörün optik tepki süresini veya fiziksel input cihaz gecikmesini ölçmez. Üretilmiş/repeated kareye original input zamanı kopyalanmaz; eşleşmeyen marker yerine CPU Present süresi kullanılmaz.

Kayıp ETW olayları, tüketici overflow'u, yerel halka dolması ve bozuk kayıtlar mevcut pencerenin sayısal ölçümlerini geçersizleştirir. Kümülatif hata sayaçları korunur; yeni kayıp olmadan temiz pencereye geçilince ölçüm yeniden açılabilir. Son kayıt veya heartbeat iki saniye eskiyse değerler bilinmiyor olur. Yardımcı süreç kapanınca son sağlıklı snapshot canlı ölçüm olarak gösterilmez.

Stok PresentMon CSV'sinde `NotSet` ve `Repeated`, bazı derlemelerde `Application` yazıldığı için bu yardımcı CSV okumaz. Doğrudan `PresentEvent.Displayed`, `FinalState`, `IsLost`, `PresentFailed` ve gerçek zaman alanlarını tüketir. `DXGI_PRESENT_TEST` sayılmaz. Hiçbir sentetik provider etiketi üretilmez.

## Doğrulama

```sh
python tests/test_presentation_observer.py --out /tmp/observer-cpu-evidence
```

Testler 2x–6x gibi istenen ayarlardan kanıt türetmez; ham altı çıktılı kayıtlar, unknown/repeated/dropped ayrımı, kaynak değişimi, PID reuse, tekrar kayıt, stale/kayıp/overflow, bozuk zamanlar, marker eşleşmesi ve wire reddini sınar. Asıl üretim hesap ve adaptör başlıkları C++20 + UBSan ile derlenir. Ek `-ffast-math` çalıştırması `NaN`/sonsuz IPC verilerinin reddini sınar. Bu, Windows API veya GPU testi değildir.

Windows kabul kontrolü ayrıca: gerçek hedef PID/HWND, 2x–6x destek/ret sonucu, normal ve dropped output, generated tag var/yok, ikinci swapchain, hedef/helper kapanışı, telemetriyi başka iş parçacığından kapatma, ölçüm eskimesi ve ETW erişim hatası üzerinde yapılmalıdır. QPC olaylarından fiziksel photon sonucu çıkarılmaz.
