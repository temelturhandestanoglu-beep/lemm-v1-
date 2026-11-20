# Vulkan FFX sürüm sorgusu: dar düzeltme tasarımı

**Durum:** Root tarafından beş üretim dosyası ve odaklı testler için onaylandı. Dört Vulkan dosyasına ek olarak `Config.h` yalnız salt okunur volatile erişimi için kapsamdadır. İkinci bağımsız incelemenin geçici tercih bulgusu uygulandı; on dosyanın son hash bazlı incelemesini root başlatacak. Commit, birleştirme ve nihai tam gate root sorumluluğunda.

**Çalışma dalı:** `stabilization/vulkan-query-20`  
**Çalışma ağacı:** `lemmylevni-vulkan-query`  
**Başlangıç:** `a7629f2a347b798b859a03c217f78bda9efd4131`  
**Ağaç:** `8021f906974c045d8b7d34d722fb89efdadc2c16`

## Amaç

Vulkan FFX sürüm keşfinin, sorguyu yapan gerçek feature/FG nesnesindeki geçerli cihaz bağlamını SDK'ye iletmesi; menünün cihaz bulunmayan ilk sorgusunun sonraki keşfi engellememesi. SDK bulunmayan driver-only yol korunur. Yeni sürüm etiketi veya fiziksel GPU kabulü iddiası eklenmez.

## Doğrulanmış kök neden ve API sözleşmesi

Başlangıç kaynağındaki `FFXFeature::QueryVersionsVulkan()` ve `FSRFG_Vk::QueryVersions()`, `ffxQueryDescGetVersions.device` alanını sıfır bırakıyor. Menü çağrısındaki `EnsureVersionsVulkan` bir kez çalıştıktan sonra `queryTried` ile kalıcı dönüyor.

[OptiScaler 9287be](https://github.com/optiscaler/OptiScaler/commit/9287be1032bae136f9d242f949b80594feba5abd) bu alanı dolduruyor. İlgili resmî SDK, OptiScaler'ın `external/FidelityFX-SDK-v2` submodule pinindeki `7539ae8b6568ad29ed78a753404351daf3b5cca7` commitidir:

- [ffx_api.h](https://github.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK/blob/7539ae8b6568ad29ed78a753404351daf3b5cca7/Kits/FidelityFX/api/include/ffx_api.h): Vulkan sorgusunda `device`, `VkDeviceContext*` anlamına gelir.
- [ffx_api_vk.h](https://github.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK/blob/7539ae8b6568ad29ed78a753404351daf3b5cca7/Kits/FidelityFX/api/include/vk/ffx_api_vk.h): bağlam `VkDevice`, `VkPhysicalDevice`, `PFN_vkGetDeviceProcAddr` sırasındadır.
- [ffx_backends_vk.cpp](https://github.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK/blob/7539ae8b6568ad29ed78a753404351daf3b5cca7/Kits/FidelityFX/backend/vk/ffx_backends_vk.cpp): sorgudaki cihaz bağlamını sağlayıcı seçimine iletir.

Yerel eski `ffxCreateBackendVKDesc` yapısının header sonrası alanları bu sıradadır. Geçirilecek adres `&backendDesc.vkDevice` olur; raw `VkDevice` veya header adresi olmaz. Yerel SDK başlıkları değiştirilmez.

## Mevcut çağrı ve yaşam süresi

| Çağrı | Mevcut bilgi | Tasarlanan davranış |
|---|---|---|
| `IFeature_Vk::Init → InitInternal → FFXFeatureVk::InitFFX` | Aynı senkron başlatma içinde atanmış `Device/PhysicalDevice/GDPA` | Mevcut stack backend descriptor'ı sorgudan önce kurulur; sorgu iki aşaması ve context yaratımı boyunca geçerlidir. |
| `FSRFG_Vk::CreateSwapchain → QueryVersions` | `device == _device` ve kuyruk kontrolleri geçmiştir; fiziksel cihaz feature'da kayıtlıdır | Nesnenin cihaz çifti ve mevcut `VulkanHooks::GetDeviceProcAddr` ile stack descriptor oluşturulur. |
| `FSRFG_Vk::CreateContext → QueryVersions` | Mevcut canlı FG nesnesinin cihaz çifti | Aynı senkron bağlam aktarımı kullanılır. |
| `RenderUpscalerCombo → EnsureVersionsVulkan` | Menü cihaz ömrünün sahibi değildir | SDK sorgusu ertelenir; mevcut metadata okunur, gerekiyorsa güvenli driver metadata'sı doldurulur. |

Yerel Vulkan global getter/hook eklemek uygun değildir: cihaz yakalama overlay/NR şartına bağlı, swapchain yolu yalnız cihazı güncelleyebiliyor ve `vkDestroyDevice` hook'u yok. Global adresleri saklamak veya yeni yok-etme takibi eklemek bu dar düzeltmenin kapsamını genişletir.

## Yaklaşımlar

1. **Çağıranın canlı bağlamı — önerilen.** Gerçek başlangıç yolları cihazı senkron iletir; menü metadata ile yetinir. Canlı bağlam dört Vulkan dosyasındadır; geçici tercihin kalıcılaşmasını önlemek için `Config.h` salt okunur erişim sağlar. Yeni global cihaz ömrü yoktur.
2. **Upstream getter + destroy hook portu.** Menüde daha erken SDK keşfi sağlar; ancak yerel hook yaşam döngüsü upstream'ten farklıdır ve ek cihaz takibi gerektirir. Bu düzeltmeye alınmaz.
3. **Nightly/refactor toplu geçişi.** API/proxy/config değişikliklerini genişletir; bu hatanın çözümü için gerekli değildir.

Önerilen görünür fark: bir Vulkan FFX feature henüz başlatılmamışsa SDK'den kesin sürüm adı menüde sunulmayabilir. Mevcut generic FSR girişi seçilebilir kalır; driver metadata'sı varsa o da listelenir. Gerçek başlatma sonrası tam SDK + driver listesi menüye yansır.

## Kesin üretim dosyaları ve arayüz

### 1. `OptiScaler/upscalers/ffx/FFXFeature.h`

`struct ffxCreateBackendVKDesc;` forward declaration eklenir.

İmza:
```cpp
static bool QueryVersionsVulkan(ffxCreateBackendVKDesc* backendDesc);
```

Default argüman yoktur; çağıran gerçek descriptor veya bilinçli olarak `nullptr` verir. D3D12 arayüzleri değişmez.

### 2. `OptiScaler/upscalers/ffx/FFXFeature.cpp`

`QueryVersionsVulkan`:

- Non-null descriptor, non-null logical device, physical device ve proc-address callback varsa SDK sürüm sorgusunu çalıştırır.
- Her iki sorguda `versionQuery.device = &backendDesc->vkDevice` kullanır. Descriptor veya cihaz adresi statik/global alanda saklanmaz.
- SDK yoksa, bağlam eksikse veya SDK sorgusu başarısızsa mevcut driver provider listeleme davranışı korunur.
- Başarısız count/fill sorgusunun yarım/boş ID-name kayıtları menüye aktarılmaz. ID ve name sayıları eşit kalır.
- Sonuç metadata'sı mevcut `State::ffxUpscalerVersionsVk` alanına gider. SDK DLL'si mevcut loader tarafından pinlenir; driver adları mevcut statik provider nesnesinden gelir. Yeni cihaz pointer'ı cache'e eklenmez.

`EnsureVersionsVulkan`:

- Mevcut katalog boş değilse doğrudan döner.
- Boşsa `QueryVersionsVulkan(nullptr)` ile yalnız driver metadata'sını ilk kez keşfeder.
- `InitFfxVk` ve SDK version-list sorgusu yapmaz.
- SDK keşfini kilitleyen `queryTried` kaldırılır. Driver provider'ın kendi mevcut init cache'i korunur. Yalnız menünün driver metadata denemesini kaydeden `driverMetadataTried`, olumsuz sonuçta her çizimde genel spoof kapsamını yeniden açmayı önler; gerçek `InitFFX` ve SDK sorgusu bu bayrağı kullanmaz.
- İlk driver keşfinde genel spoof kapsamı korunur: `FSR4DriverDll::Load`, `GetProvider` içindeki dar kapsamdan önce provider priming çağrısı yapar.
- Beklenen “henüz canlı cihaz yok” durumu hata logu yağmuruna dönüştürülmez.

### 3. `OptiScaler/upscalers/ffx/FFXFeature_Vk.cpp`

- `InitFFX` logical/physical cihaz eksikse erken başarısız olur.
- Var olan backend descriptor kurulumu sorgunun önüne taşınır. `GDPA` yoksa mevcut `vkGetDeviceProcAddr` fallback'i korunur.
- `QueryVersionsVulkan(&backendDesc)` **katalog önceden dolu olsa da** çalışır. Mevcut kodda da `if (!QueryVersionsVulkan() || ids.empty())` sorguyu önce koşulsuz çalıştırır; bu özellik korunur.
- Sorgudan önce `FfxUpscalerIndex.value_as_chosen().has_value()` doğru ve eski katalog/index geçerliyse etkin version ID yakalanır. Aynı anda `has_volatile_value()` ile etkin değerin geçici olup olmadığı alınır. Liste yenilenince aynı ID'nin yeni index'i, etkin değer gerçekten açık ve non-volatile ise normal atamayla kaydedilir. Etkin değer volatile ise yeniden eşleme de volatile kalır. ID artık yoksa index 0 yalnız volatile fallback olarak uygulanır.
- Yenilemeden önce son tam ID/ad kataloğu snapshot olarak alınır. Sorgu başarısız veya boşsa eski metadata geri getirilir ve context oluşturulmadan `false` dönülür. Hatalı sorgunun kısmi verisi yayımlanmaz. Sonraki gerçek deneme aynı eski ID'yi yeniden eşleyebilir; arada yeni kullanıcı seçimi yapılırsa hâlâ aynı eski katalog üzerinde anlamlıdır.
- `CustomOptional<int>{0}` başlangıçta boş optional'dır. `has_value()` volatile-only atamada da doğru olabildiğinden açık tercih kanıtı sayılmaz. `value_as_chosen()` açık 0 seçimini korur; volatile-only varsayılanı boş döndürür. Menü yazıcıları `operator=` kullanır; bunlar açık seçimdir.
- Kaydedilmiş tercih ile etkin index'in sayısal eşitliği kaynak bilgisini belirlemez: açık 0'ın ID'si kaybolduğunda geçici fallback de 0 olabilir. Sonraki katalog sırası değişince bu geçici provider'ın yeni index'i kalıcılaşmaz. Kullanıcı aynı 0'ı yeniden açıkça atarsa gerçek `operator=` volatile bitini temizler ve sonraki başarılı eşleme kaydedilebilir.
- Unset/default veya yalnız volatile index 0, menü driver-only katalog doldurdu diye driver tercihi sayılmaz. Önceden başlatılmış feature'ın mevcut erken dönüşü canlı seçimi korur.
- Önceden katalog yoksa mevcut kayıtlı index ve sınır kontrolü davranışı korunur.
- Böylece driver-only menüde index 0 seçilmişken SDK sürümleri listeye eklenince seçimin başka sağlayıcıya kayması önlenir.
- Başarılı eşlemenin kalıcı yeni index'i, mevcut sayısal INI sözleşmesine uyar. `value_for_config → set_from_config` ile `[driver] index 0 → [SDK1, SDK2, driver] index 2 → aynı tam katalogla yeni süreç` korunur. Süreçler arasında farklı katalog sırası için provider-ID kalıcılığı veya `index 0 = auto` miras davranışının çözümü iddia edilmez.
- Context yaratma, driver `IsSupported`, upscaler version descriptor ve SDK/driver modül ayrımı korunur.

### 4. `OptiScaler/framegen/ffx/FSRFG_Vk.cpp`

- `QueryVersions` mevcut nesne alanlarıyla stack backend descriptor oluşturur.
- Eksik cihaz bağlamında SDK çağrısı yapmaz; driver listeleme yolu korunur.
- Count ve fill sorguları aynı bağlamı alır.
- Count/fill hata dönüşlerinde yarım SDK kayıtları temizlenir; varsa driver kaydı ayrıca eklenir.
- Mevcut FG seçim sınırı kontrolü korunur. Yeni hook, cihaz saklama veya SDK proxy helper'ı eklenmez.

### 5. `OptiScaler/Config.h`

Yalnız şu salt okunur accessor eklenir:

```cpp
constexpr bool has_volatile_value() const noexcept { return _volatile; }
```

Yeni alan, constructor değişikliği, serialization değişikliği veya sınıf yerleşimi değişikliği yapılmaz. Testler gerçek `CustomOptional` gövdesini kullanır; özel alanlara test erişimi eklenmez.

## Üretim dışı dosyalar

- `tests/test_ffx_vulkan_query20.py`: kaynak/ref seçimi, gerçek fonksiyon gövdelerinin çıkarılması, derleme/yürütme ve hash'li sonuç raporu.
- `tests/ffx_vulkan_query20.cpp.in`: yalnız Windows/vendor sınırları için kontrollü callback'ler ve bağımsız beklenen değerler.
- Bu tasarım ve onaydan sonra kısa uygulama planı.

## RED → GREEN kanıtı

Testler üretim fonksiyonlarını değiştirmeden çıkarıp derleyecek: `QueryVersionsVulkan`, `EnsureVersionsVulkan`, `FFXFeatureVk::InitFFX`, `FSRFG_Vk::QueryVersions`; D3D12 kontrolü için değişmeyen `QueryVersionsDx12`. Gerçek yerel FFX/Vulkan yapı tanımları ve gerçek `CustomOptional` sınıfı kullanılacak. Driver/GPU yükleme ve SDK callback'i dış sınır olarak kontrollü olacak; listeleme veya seçim algoritması testte yeniden yazılmayacak.

| Durum | Bağımsız beklenen davranış |
|---|---|
| Gerçek upscaler başlangıcı | Count ve fill, doğru logical/physical/proc üçlüsünü alır; SDK version ID'si context seçiminde kullanılır. |
| Driver-only menü → gerçek başlangıç | Menü SDK'yi cihaz olmadan çağırmaz; dolu driver katalogu sonraki SDK sorgusunu engellemez. |
| Driver-only önbellek, unset/default ya da yalnız volatile index 0 | SDK keşfinden sonra varsayılan index 0 korunur; driver tercihi icat edilmez. |
| Listeye SDK sürümleri eklenmesi | Eski seçilmiş driver version ID'si yeni index'ine taşınır. |
| Başarılı eşleme → Kaydet → yeniden başlat | Gerçek CustomOptional, yeni sayısal index'i kaydeder; aynı tam katalogda driver tekrar seçilir. Unset/volatile varsayılanlar kaydedilmiş açık tercihe dönüşmez. |
| Missing-ID veya invalid index → ikinci feature başlangıcı → Kaydet | Etkin fallback sürümü çalışır; özgün kaydedilmiş 1 veya 8 korunur, `auto` ile ezilmez. |
| Açık 0 → ID kaybı → volatile 0 → ters katalog | Etkin fallback yeni index'e taşınır fakat volatile kalır. Aynı sayısal 0'ın kullanıcı tarafından yeniden atanması ise sonraki başarılı eşlemeyi kalıcı yapar. |
| Tam katalog → başarısız dolum → ters sırada yeniden deneme | Hata context yaratmaz; eski tam ID/ad çiftleri geri gelir; retry hâlâ mevcut seçilmiş ID'yi kullanır. Arada yeni seçim yapılırsa yeni seçimin ID'si kullanılır. |
| Boş katalog → başlangıç | Geçerli kayıtlı index korunur; taşan index 0'a sınırlandırılır. |
| SDK yok, driver var | Başlatma driver yoluyla çalışır; yeni zorunlu SDK bağımlılığı oluşmaz. |
| Count/fill hatası | Hayalî/null-name SDK kayıtları kalmaz; driver fallback varsa kullanılabilir. |
| Cihaz/physical/callback eksik | SDK listesi sorgulanmaz; elde olmayan cihaz adresi türetilmez. |
| FG sorgusu | Aynı canlı bağlam iki aşamada da gönderilir; callback kesin FRAMEGENERATION efekt türünü bekler. Upscaler callback'i kesin UPSCALE bekler. SDK/driver sırası ve seçim sınırı korunur. |
| Menü tekrar açılır | Metadata okunur; boş negatif katalogda genel spoof kapsamı tekrarlanmaz. Sonraki canlı SDK keşfi engellenmez. |
| İkinci gerçek cihaz/feature | Yeni çağrı yeni stack descriptor ile sorgular; önceki cihaz pointer'ına başvurulmaz. |
| D3D12 kontrolü | Gerçek QueryVersionsDx12, ID3D12Device adresini ve aynı listeleme sonucunu korur. |

Baseline komutu:
```sh
python tests/test_ffx_vulkan_query20.py --repo . --source-ref a7629f2a347b798b859a03c217f78bda9efd4131 --out ../continuation20/vulkan-query-red
```

Beklenen: derleme başarılı; upscaler/FG bağlamı ve no-context menü testleri davranış assertion'ıyla FAIL. İmza farkı nedeniyle oluşan compile error RED sayılmaz.

Düzeltme sonrası:
```sh
python tests/test_ffx_vulkan_query20.py --repo . --out ../continuation20/vulkan-query-green
```

İlk uygulama: 34/34 PASS. İlk inceleme düzeltmesinin ayrı RED kaydı başarılı derlemeden sonra 30/38 PASS, 8 davranış FAIL; ayrı GREEN kaydı 38/38 PASS. O turdaki upstream regresyonu 30/30 PASS. İkinci incelemenin volatile kaynak bilgisi düzeltmesinde ayrı RED: derleme 0, 39/42 PASS ve 3 davranış FAIL; son GREEN: 42/42 PASS. Odaklı pakette ASan/UBSan açıktır. Ek anlamlı regresyon olarak mevcut gerçek CustomOptional pending/current H026 testi derleme 0 ve yürütme 0 ile geçti. Önceki raporlar tarihsel adlarıyla korunur.

Seçim/yeni cihaz testleri gerçek InitFFX yolunu çağırır. Root, storage değişikliğiyle doğrusal birleştirme sonrasında nihai committed kaynaktan temiz tam core/NR/host/proxy derlemelerini ve 13 adımlık CPU workflow'u yürütür; alt görev bunları tekrar çalıştırmaz.

## Kapsam sınırları

- `FfxApiProxy::VersionVk()` ayrı modül sürüm metadata yoludur; bugün cihaz olmadan sorgu yapar, fakat bu katalogu veya `queryTried` bayrağını doldurmaz. Bu yama onu değiştirmez.
- D3D12, global Vulkan hooks, Config serialization/EnumConfig, MacType bildirimi, LCDA/DAS adı, ANR/Mochi/MFG ikilileri değiştirilmez. Config.h değişikliği yalnız yukarıdaki salt okunur accessor'dır.
- İş parçacığı kilitleme modeli veya aynı anda birden çok bağımsız Vulkan feature için global katalog tasarımı genişletilmez.
- CPU callback testleri ve çapraz derleme, Windows sürücü/GPU testi değildir. Nihai kararlılık iddiası bu kanıttan çıkmaz.
