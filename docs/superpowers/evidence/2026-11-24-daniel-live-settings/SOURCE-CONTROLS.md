# Daniel NR: Opti ayar yolu incelemesi

**Sonraki host doğrulaması:** Bu kaynak raporundan sonra exact `v0.10.0-pre.1` host incelendi. Per-game INI'nin Present döngüsünde yeniden okunması ve dört alanın gerçek işlem parametrelerine aktarılması statik çağrı zinciriyle doğrulandı. Aşağıdaki “iletişim yolu henüz doğrulanmadı” ifadeleri bu ilk kaynak incelemesinin sınırını anlatır; güncel kanıt [host-settings-refresh.md](HOST-REFRESH.md) içindedir. Mevcut Opti entegrasyonunun yalnız bootstrap'ta yayın yaptığı tespiti değişmemiştir.

## Sonuç

**2.3.7 Opti entegrasyonu, Daniel’in kalite, geçiş sayısı, yapı ve ton ayarlarını yalnız host başlangıcında ürettiği oyun INI’sine iletiyor.** Menü bu değerleri çalışırken değiştirebiliyor; mevcut entegrasyon onları çalışan hosta yeniden yayımlamıyor. Bu, Daniel motorunun canlı ayar sınırı değildir: exact paket yöneticisinden çıkarılan şema dört anahtarı da açıkça `apply: "live"` olarak tanımlıyor. Harici Opti arayüzünün kullanabileceği canlı iletişim yolu bu kaynak incelemesinde doğrulanmadı. [S1:675–692; S2:96–100,207–221,373–385,496–499; E1:382–420,442–454,525–537]

**Canlı bağlı kontroller de var:** foveation, hareket kılavuzu üretimi, dış zamansal sabitleme, uygun yollarda kişi/renk/kaynak ayrıntısı koruması ve LUT. Bunlar aynı tür kontrol değildir: kimi Daniel’e verilen girdiyi, kimi Daniel’in çıkışından sonraki görüntüyü değiştirir. Modelin kalite/geçiş/yapı/ton parametresini değiştirdikleri iddia edilmemelidir. [S3:327–343; S4:515–542,585–623; S5:924–965,1440–1477,1611–1676]

**Kesin menü hatası:** aktif motor Daniel olduğunda sayfanın sonunda koşulsuz “Mochizuki motoru veya doğrulanmış model dosyaları bulunamadı” metni gösterilir. Daniel görüntü kontrol bloğu bittikten sonra çıkış yoktur; sonraki Mochizuki bloğu aktif motor koşuluyla atlanır, satır 1314’e düşülür. Bu mesaj Daniel’in çalışmadığının kanıtı değildir. [S1:854–880,1311–1314]

İncelenen ürün: commit `b5159982b03b3ae060efac51284dace26d69400f`, tree `5605e38cd8ba5fc2489048594f7f6be1c989067d`. Ürün kaynaklarında değişiklik yapılmadı. Kullanıcının Daniel’in çalıştığı gözlemiyle çelişen bir başarısızlık çıkarımı yapılmadı; eksik ağ telemetrisi başarısızlık sayılmadı.

## 1. Dört temel Daniel kontrolünün uçtan uca yolu

| Opti kontrolü | Config anahtarı | Hostun oyun INI’sindeki karşılığı | Varsayılan / sınır | Mevcut Opti davranışı |
| --- | --- | --- | --- | --- |
| Daniel hesaplama kalitesi | `DanielNrQuality` | `[DLSS-NR] Quality` | `Fast`; `Reference`, `Fast`, `Superfast` | Başlangıçta yazılır; çalışan hosta yeniden gönderilmez. |
| Daniel geçiş sayısı | `DanielNrPasses` | `[DLSS-NR] Passes` | `1`; 1–3 | Başlangıçta yazılır; çalışan hosta yeniden gönderilmez. |
| Daniel yapı yoğunluğu | `DanielNrStructure` | `[DLSS-NR] StructureIntensity` | `1`; 0–2 | Başlangıçta yazılır; çalışan hosta yeniden gönderilmez. |
| Daniel ton yoğunluğu | `DanielNrTone` | `[DLSS-NR] ToneIntensity` | `0`; 0–2 | Başlangıçta yazılır; çalışan hosta yeniden gönderilmez. |

Menü atamaları doğrudan Config alanlarına gider. `SaveIni` bunları Opti INI’sine yazar. `RequestedNrSettings` alanları okur ve normalleştirir. `BootstrapHost`, bu değerleri `state.nrSettings` olarak bir kez alır; `PrepareSettings` özel oyun INI’sini atomik yazar, ardından `HostStart` yol sözleşmesi oluşturulur. `PrepareSettings` çağrısı kaynakta yalnız bu başlangıç yolundadır. Daha sonra `NrSettingsRestartNeeded` çalışan başlangıç kopyası ile yeni istenen değerleri karşılaştırıp yalnız durum bildirir. [S1:675–692; S2:96–100,207–221,373–385,421–438,496–499; S6:608–611,1873–1876; S7:13–18,24–50]

Dolayısıyla mevcut sürümde **sürgüyü değiştir → Save Settings → oyunu yeniden başlat** davranışı vardır. Sadece sürgüyü değiştirmenin veya sadece Save Settings’in çalışan Daniel modeline bu dört değeri taşıdığı bir yol bulunmadı. Menü de mevcut davranışı bu şekilde tarif eder. Bu sonuç INI’nin host içinde nasıl işlendiği hakkında varsayım değildir; Opti’nin yeni değerleri hangi noktalarda ürettiğinin kaynak tespitidir. [S1:692; S2:373–385,496–499]

Exact paket şeması aynı dört anahtar için canlı uygulamayı, aynı enum değerlerini, aynı varsayılanları ve aynı sınırları bildirir. **Motorun canlı yeteneği mevcut; entegrasyonun kullanılabilir canlı taşıma sözleşmesi ayrıca çözülmelidir.** Şemadaki `live`, tek başına dosya yeniden yazma, IPC, export veya `ffxConfigure` çağrısının hangisinin kullanılacağını söylemez. [E1:382–420,442–454,525–537]

## 2. Gerçek dispatch’e gidenler ve dış görüntü işlemleri

`DanielNrBackend::RecordOwned` ortak `AmdPreSr::Settings` parametresini isimsiz alır ve kullanmaz. Aynı durum `Record` imzasında da görülür; Daniel’in gerçek yolu `RecordOwned`’dur. `SettingsFromConfig` içindeki ortak Mochizuki geçiş alanını değiştirmek Daniel geçişlerini değiştirmez. Daniel backend’in çözdüğü çağrılar create/destroy/dispatch ile taşıyıcı bind/observe işlevleridir; burada configure çağrısı bulunmaz. [S3:97–101,177–182,251–258; S4:451–459,1091–1099]

Daniel dispatch’ine gönderilen veri somuttur: renk, çıkış, varsa doğrulanmış derinlik/hareket/pozlama kaynakları; render ve output boyutu; hareket ölçeği; jitter; pozlama; kare süresi; reset. Derinlik tersliği context bayrağına gider. Kamera yakın/uzak/FOV/metre dönüşüm değerleri mevcut kodda sabittir. Kalite, geçiş, yapı ve ton bu descriptor’da alan olarak bulunmaz. [S3:173–186,303–312,327–343]

### Canlı kontrol haritası

| Kontrol grubu | Ulaştığı işlem | Koşul / kapsam |
| --- | --- | --- |
| Odaklı görüntü işleme | Girdi ve kılavuzlar `Warp` ile küçültülür; Daniel yeni boyutla çalışır; sonuç `Unwarp` ile açılır. Boyut değişimi context/history yenilenmesine yol açabilir. | Yükseltici öncesinde D3D11/D3D12 yolu, kişi koruması talep edilmiyorsa; Present’te sahip olunan D3D12 köprüsüyle desteklenen API’ler. Yükseltici sonrasında pre-SR dalında kapalı. |
| Motion engine; kamera/kenar/sabit HUD/arka plan/pozlama kılavuz seçenekleri | F5 veya klasik hareket kılavuzu üretilir; geçerli hareket ve gerçek derinlik Daniel frame/dispatch’ine gider. | Yükselticisiz Present yolu. Sentetik derinlik NR girdisi gibi gösterilmez. Arka plan kurtarma gerçek derinlik ister. |
| Zamansal sabitleme ve eşiği | Daniel sonucundan sonra `ResidualStabilizer::Record`; sonuç kareleri arasındaki dış etki farkını işler. | Güncel sonuç ve geçerli süreklilik/kılavuzlar. Present’te hareket ve gerçek derinlik veya reddetme maskesi; yükseltici yolunda geçerli hareket/derinlik sürekliliği. |
| NR tonunu koru; otomatik/manuel kilit; sınır; referans yakalama | Daniel çıkışına `NrColourGuard::Record` uygulanır. | Doğrulanmış SDR Present; D3D12, D3D11, D3D9 ve D3D9 host köprüsü. Yükseltici öncesi/sonrası `RunDanielOwned` yolunda tüketilmez. |
| Kaynak ayrıntısını koru ve gücü | Daniel çıkışı ile özgün girdi `NrSourceDetail::Record` içinde birleştirilir. | Yukarıdaki desteklenen SDR Present yolları; güç 0’da işlem yok. Yükseltici aşamasında tüketilmez. |
| Post-NR LUT; katman, dosya, güç, sıra, girdi uzayı | Güncel LUT snapshot’ı alınır ve çıkış üzerine uygulanır. | Hem Daniel yükseltici aşaması hem Present; geçerli etkin katman ve SDR gerekir. Ayrı `Save LUT settings` kalıcılığı yönetir, canlı değişiklik için şart değildir. |
| Kişi koruması; model/yüz boyutu; güç/ayrıntı; maskeyi göster | Özgün kare ve Daniel’in son çıktısı kişi maskesiyle birleştirilir. | Yalnız yükseltici öncesi; ayrı kişi modeli, güncel maske ve geçerli kılavuzlar. Daniel’in iç birinci geçişine erişmez. Güç=1, ayrıntı=1, debug kapalıysa tek-sonuç koruması değişiklik üretmez. |
| Oyunun doğrulanmış HUDless katmanını koru | Uygun aynı-kare katman varsa sonuç ile özgün HUD birleştirilir. | Doğrulanmış katman girdisi gerekir; sıradan menüsüz görüntü HUDless sayılmaz. |
| NR açık/kapalı; NR without upscaling | Çalıştırma isteğini ve hangi görüntü yolunun kullanılacağını değiştirir. | Model parametresi değildir. Etkin backend’in ve ilgili yolun mevcut olması gerekir. |
| NR ON badge; köşe/boyut | Görsel durum etiketi. | Model kalite/geçiş/yapı/ton parametresi değildir. |
| NR motoru seçimi | Sonraki başlangıcın `NrBackend` tercihini değiştirir. | Çalışan motor sahipliğini canlı değiştirmez. |

Kaynak bağlantıları: foveation [S4:526–542,585–606; S5:1440–1477,1578–1580; S3:173–186; S8:18–30]; hareket [S1:787–810; S5:924–965,1415–1426]; sabitleme [S4:522–543,608–620; S5:1611–1632]; renk/ayrıntı [S5:1640–1672; S1:352–426]; LUT [S4:621–622; S5:1674–1676; S9:169–172; S10:100–105]; kişi [S1:241–310; S4:515–521,608–617]; HUD [S1:813–819; S5:1281–1293,1678–1683]; anahtarlar/etiket [S1:742–768,830–847]; motor seçimi [S11:78–84].

Buradaki “bağlı”, kaynakta tüketiciye ulaşan yürütme yolunun var olduğu anlamındadır. İncelenen kayıtlar her oyunda her koşulun gerçekleştiğini ölçmez. Özellikle bir kontrolün kılavuz veya renk kodlaması koşulu nedeniyle o karede devre dışı kalması Daniel’in temel NR’sinin çalışmadığı anlamına gelmez.

## 3. Görünür fakat mevcut yolda etkisiz olabilen kontroller

### Doğru bağlanmış, fakat yola göre etkisiz

Daniel görüntü grubu bütün bu kontrolleri aktif Daniel için çizer. Ancak renk koruması/kaynak ayrıntısı Present’e, kişi koruması yükseltici öncesine bağlıdır. Bu nedenle örneğin yükseltici öncesinde renk koruması veya Present’te kişi koruması açıldığında ilgili ayar kaydedilebilir ama o görüntü aşamasında tüketicisi yoktur. Kişi başlığı ve kaynak ayrıntısı açıklaması sınırlamayı söylüyor; gruplar mevcut yola göre tamamen gizlenmiyor. [S1:854–873,250–251,358,421–426; S4:518,611–623; S5:1640–1676]

Foveation ile gerçek kişi koruması talebi pre-SR yolunda birlikte uygulanmıyor: `foveationSupported = !afterUpscale && !personWanted && ...`. İki seçeneğin görünür olması aynı karede ikisinin de çalışacağını garanti etmiyor. [S4:518,530–533]

### Eski Mochizuki model kontrolleri Daniel’e yanlışlıkla bağlanmış değil

Mochizuki’ye ait geniş model/geçiş/RenoDX/ön işleme bölümü `ActiveKindFromConfig() == Kind::Mochizuki` koşuluna bağlı. Daniel seçiliyken bu bloğun görünür olması beklenmez. Ortak `AmdPreSr::Settings` argümanının Daniel tarafından kullanılmaması, tek başına görünür bir Daniel model ayarının yanlış işlendiğini göstermez; görünür Daniel model ayarlarının ayrı INI yolu zaten vardır. [S1:879–880,931–1311; S3:257–258; S7:34–49]

### Kesin yanlış uyarı

Daniel bloğu satır 873’te biter; çıkış yoktur. Mochizuki bloğu satır 879’da başlar ve sadece o bloğun sonunda `return` vardır. Dolayısıyla aktif Daniel, satır 1314’teki eksik Mochizuki/model mesajına ulaşır. Bu gerçek, düzeltilebilir UI akış hatasıdır. [S1:854–880,1311–1314]

### Ortak dış efekt tercihleri motorlara göre ayrılmış değil

NR profil sistemi yalnız enabled/after/present üçlüsünü motor bazında ayırır. Sabitleme, foveation, kişi koruması, renk/ayrıntı ve LUT ayrı motor profilleri değildir; Daniel’de kullanılan `MochizukiStabilizer*` adı dış sabitleme alanının tarihsel adıdır. Aynı alanların iki motorda tüketilmesi yanlış yönlendirme kanıtı değildir, fakat motorlar arasında geçerken aynı dış efekt tercihlerinin taşınması beklenir. [S11:25–32,62–72; S4:516–526; S5:1611–1642]

## 4. Config `auto` ve varsayılan dönüşümü

**Dört anahtarın normal `auto` dönüşümünde hata bulunmadı.** `CustomOptional::value_for_config` varsayılanla aynı değeri `nullopt` olarak verir; sayısal yazıcılar bunu `auto` yapar. Okuyucu `auto` metnini yeniden `nullopt` kabul eder; `value_or_default` gerçek tipli varsayılanı geri verir. Host INI’si `auto` sayısal metnini doğrudan kopyalamaz; bu çözülmüş ve normalleştirilmiş sayıları yazar. [S12:110–136,438–441; S6:1277–1314,2587–2599,2617–2628; S2:96–100; S7:24–49]

| Opti INI’sindeki değer | Bellekte/host INI’sinde sonuç |
| --- | --- |
| `DanielNrPasses=auto` veya eksik | `Passes=1` |
| `DanielNrStructure=auto` veya eksik | `StructureIntensity=1` |
| `DanielNrTone=auto` veya eksik | `ToneIntensity=0` |
| `DanielNrQuality=auto` veya eksik | `Quality=Fast` |
| Kalite alanını varsayılana alıp kaydetmek | Opti INI’sinde `fast`; etkisi aynı |

Bu varsayılanlar exact manager şemasıyla da uyumlu. Tonun 0 olması genel NR’nin kapalı olması anlamına gelmez; yapı yoğunluğu varsayılan 1’dir. [S12:438–441; E1:385,411,445,528]

**Ayrı düşük öncelikli sınır vakası:** `readUInt`, metni işaretli `int` olarak `std::stoi` ile okuyor ve negatifliği reddetmeden `optional<uint32_t>` döndürüyor. Elle `DanielNrPasses=-1` yazılırsa unsigned dönüşümünden sonra normalizasyon üst sınıra, 3’e, sıkıştırır; varsayılan 1’e dönmez. Bu `auto` hatası değildir ve 1–3 sınırındaki GUI sürgüsünden oluşmaz. Statik kaynak çıkarımıdır; bu görevde negatif INI ile oyun çalıştırılmadı. [S6:2699–2723; S7:26; S1:680–682]

## 5. `ffxConfigure` sözleşmesi ve canlı bağlantı

Public FFX API, `ffxConfigure(context, descriptor)` işlevini tipli descriptor ile ilgili provider/context’i yapılandırmak için tanımlar. Null context global yapılandırmaya ayrılır; sıfır dışı dönüş hatadır. Genel giriş, global debug descriptor’larını işler; diğerlerini ilgili provider’ın `Configure` işlevine yönlendirir. Bu giriş, key/value biçimi görüldüğü için istenen herhangi bir model ayarının gönderilebileceği bir sözleşme değildir. [S13:153–157; S14:88–109]

Bu sürümün upstream tanımlarında somut desteklenen işlemler:

- Global debug seviyesi ve mesaj callback’i. [S14:92–102]
- FSR upscaler için beş belgeli sabit: `FVELOCITYFACTOR`, `FREACTIVENESSSCALE`, `FSHADINGCHANGESCALE`, `FACCUMULATIONADDEDPERFRAME`, `FMINDISOCCLUSIONACCUMULATION`. Enum ve `ptr` sözleşmesi header’da; FSR3 provider bunları kendi `ffxFsr3UpscalerSetConstant` işlevine taşır. [S15:167–182; S16:180–210]
- Frame generation context’inde swapchain, present/generation callback’leri, enabled/async, HUDless kaynak, generation rect/frameID gibi alanlar; ayrıca tanımlı debug anahtarları. [S17:107–123,151–163]
- DX12 frame-generation swapchain’inde UI kaynağı kaydı, wait callback ve frame-pacing tuning. [S18:64–104]

**Bunlar Daniel NR `Quality`, `Passes`, `StructureIntensity`, `ToneIntensity` anahtarları değildir.** İncelenen upscale key enum’unda bu dört parametre yoktur. [S15:176–182]

Üstelik mevcut Daniel görüntü taşıyıcısının kendi `ffxConfigure` uygulaması yalnız `h == nullptr` ve global-debug türlerinde OK döndürür; diğer bütün türlere `FFX_API_RETURN_ERROR_UNKNOWN_DESCTYPE` döndürür. Daniel backend de configure exportunu çözmez veya çağırmaz. `DanielRuntime` exportun varlığını denetler; varlık denetimi ayar desteği değildir. [S19:120–124; S3:97–101,177–182; S2:306–308]

Dispatch descriptor’ındaki standart kaynak/boyut/jitter/pozlama/reset alanları zaten canlı aktarılır. Bunların mevcut olması, Daniel’in dört model parametresinin aynı descriptor’da veya bilinmeyen bir configure anahtarında bulunduğunu kanıtlamaz. Taşıyıcı örneğin sharpening alanlarını sıfır dışında reddeder; var olan FFX alanını dahi kontrolsüzce yeniden amaçlandırmak sözleşmeyle uyumlu olmaz. [S3:327–343; S19:146–156]

**Uygulanabilir ayrım:** mevcut dış görüntü işlemleri için zaten desteklenen canlı mekanizmalar var. Daniel’in dört iç model ayarı için exact şema canlı desteği doğruluyor; harici Opti kontrolünün kullanacağı host iletişim yolu bu incelemede henüz doğrulanmadı. `ffxConfigure` için belgesiz descriptor/anahtar uydurmak veya INI değişikliğinin kendiliğinden yeniden yükleneceğini varsaymak bu boşluğu çözmez. Host/manager iletişiminin ayrı incelemesi bu soruyu tamamlamalıdır.

## 6. Doğrulama kapsamı

Bu rapor sabit 2.3.7 ürün kaynağı, onun içerdiği sürüme bağlı upstream FFX header/provider kaynakları ve aynı paket yöneticisinden çıkarılan ayar şeması üzerinden hazırlandı. Ürün derlenmedi, çalıştırılmadı, binary export incelemesi tekrarlanmadı. Mevcut `tests/daniel_nr_shared236.cpp`, varsayılan oyun INI’sini ve normalizasyonu açıkça bekliyor; test bu görevde yeniden koşturulmadı. [S20:23–32]

Kaynak tespiti, Daniel’in görüntü ürettiği kullanıcı gözlemini geçersiz kılmaz. `RuntimeStatusMenu` zaten “Seçilen kalite/geçiş” ile “Gerçek ağ geçişi ölçümü: Ölçülmedi” bilgisini ayrı gösterir. Buradan “model çalışmıyor” sonucu çıkarılamaz. [S21:106–113]

## Kaynak indeksi

Satır aralıkları bu raporda doğrulanan donmuş dosyaların satır numaralarıdır.

| Kimlik | Dosya |
| --- | --- |
| S1 | [DlssNr_Menu.cpp](../../../../OptiScaler/dlssnr/DlssNr_Menu.cpp) |
| S2 | [DanielRuntime.cpp](../../../../OptiScaler/framegen/nvngx/DanielRuntime.cpp) |
| S3 | [DanielNrBackend.cpp](../../../../OptiScaler/dlssnr/backend/DanielNrBackend.cpp) |
| S4 | [AmdBridge.cpp](../../../../OptiScaler/dlssnr/amd/AmdBridge.cpp) |
| S5 | [PresentExperimental.h](../../../../OptiScaler/dlssnr/amd/PresentExperimental.h) |
| S6 | [Config.cpp](../../../../OptiScaler/Config.cpp) |
| S7 | [DanielSharedSettings.h](../../../../OptiScaler/framegen/nvngx/DanielSharedSettings.h) |
| S8 | [FoveationStatus.h](../../../../OptiScaler/dlssnr/amd/FoveationStatus.h) |
| S9 | [LemmyLutControl.h](../../../../OptiScaler/dlssnr/LemmyLutControl.h) |
| S10 | [LemmyLutDx12.h](../../../../OptiScaler/dlssnr/LemmyLutDx12.h) |
| S11 | [NrEngineProfiles.h](../../../../OptiScaler/dlssnr/backend/NrEngineProfiles.h) |
| S12 | [Config.h](../../../../OptiScaler/Config.h) |
| S13 | [Taşıyıcı ffx_api.h](../../../../OptiScaler/dlssnr/transport/sdk/api/include/ffx_api.h) |
| S14 | [Upstream ffx_api.cpp](../../../../external/FidelityFX-SDK-v2/Kits/FidelityFX/api/internal/ffx_api.cpp) |
| S15 | [Taşıyıcı ffx_upscale.h](../../../../OptiScaler/dlssnr/transport/sdk/upscalers/include/ffx_upscale.h) |
| S16 | [Upstream ffx_provider_fsr3upscale.cpp](../../../../external/FidelityFX-SDK-v2/Kits/FidelityFX/upscalers/fsr3/internal/ffx_provider_fsr3upscale.cpp) |
| S17 | [Upstream ffx_framegeneration.h](../../../../external/FidelityFX-SDK-v2/Kits/FidelityFX/framegeneration/include/ffx_framegeneration.h) |
| S18 | [Upstream ffx_api_framegeneration_dx12.h](../../../../external/FidelityFX-SDK-v2/Kits/FidelityFX/framegeneration/include/dx12/ffx_api_framegeneration_dx12.h) |
| S19 | [DanielNrFfxIdentity.cpp](../../../../OptiScaler/dlssnr/transport/DanielNrFfxIdentity.cpp) |
| S20 | [daniel_nr_shared236.cpp](../../../../tests/daniel_nr_shared236.cpp) |
| S21 | [RuntimeStatusMenu.h](../../../../OptiScaler/menu/RuntimeStatusMenu.h) |
| E1 | [Exact paket embedded-settings-schema-0.json](packaged-settings-schema.json) |
