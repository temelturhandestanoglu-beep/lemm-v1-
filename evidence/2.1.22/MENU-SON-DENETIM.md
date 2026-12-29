# Son menü denetimi

Denetimin tabanı `780a74201156f2295a0f7774d1ee16286f46c2bd`. Aşağıdaki gözlemler Linux'taki yalıtılmış kaynak kopyasında C++ kararları, gerçek ImGui, SimpleIni disk işlemleri ve kontrollü aygıt ile pencere yanıtlarından alındı. Tanı betikleri bulunmadığı için girişler örnek çıktılardan yeniden oluşturuldu. Kareler ve ardışık menü işlemleri bağımsız kullanıcı denemesi sayılmadı.

## Yeniden üretim ve düzeltme

| Kimlik ve etki | İlk gözlem ve neden | Değişiklik ve kalıcı kontrol |
|---|---|---|
| M1, yüksek, sonraki oturumda sessiz FG kaybı | DX12, giriş yok, XeFG, yükseltmesiz NR açık. Yalnız NR yolunu kapatınca otomatik giriş kalkıyordu. FG kancası girişi reddettiği halde menüde uyarı 0 ve oturum çıkışı XeFG idi. 20 disk turunda 14 karar uyuşmazlığı görüldü. | `OpenFG_Route.h` içindeki `Resolve` ve `EditPresent` otomatik girdiyi ve kaydedilen tercihi ayırıyor. Sonraki açılışta uyarı 1 ve çıkış kapalı. Girişsiz FSR FG ve Reprojection da reddediliyor. Oyunun kendi DLSSG yolu korunuyor. `menu_routes222.py` ve `menu_round222.py` beş API'de 20 disk turunu ve geri dönüşü geçti. |
| M2, yüksek, yanlış OpenFG bilgisi | Vulkan yükselticisi yalnız Native açıkken aygıt reddinden sonra `VkWanted=0`, `openFgActive=1` gösteriyordu. `Session` yalnız son görüntü yolundaki reddi okuyordu. FFX sunum zincirinin tümü reddedildiğinde de SR izni açık kalabiliyordu. | `OpenFG_Route.h`, `OpenFG_Bridge.cpp`, `Vulkan_Hooks.cpp` ve `FSRFG_Vk.cpp` yerel redde, izinli yedeğe ve ortak sağlayıcı kaybına farklı karar veriyor. `menu_routes222.py` yalnız Native reddinde 0/0, ayrıca yetkili SR yolunda 1/1, tüm zincir reddinde 0/0 gözledi. INI tercihi her durumda korundu. |
| M3, orta, gereksiz veya eksik yeniden başlatma uyarısı | DX12 OpenFG Final Image açık → kapalı → açık dizisi bayrağı 1 bıraktı. Ek karşı örnekte otomatik giriş → açıkça seçilen OptiFG aynı oturum yoluna eşlendiği için başka bir düzenleme kayboldu. | `menu_common.cpp` düzenlemeden sonra `UpdateWarning` çağırıyor. İlk seçim geri geldiğinde bayrak 0, başka giriş düzenlemesi beklerken 1. `menu_routes222.py` 30.720 müdahalesiz çizimde sıfır değişiklik ve her tohumda 4.096 işlemde sıfır karar farkı gördü. |
| M4, yüksek, geçersiz kişi maskesi kılavuzları | 1920×1080 yükseltme öncesi, ayrı derinlik, düşük çözünürlüklü hareket, X=0 ve Y=1. Hazır süreç varsayımıyla kişi geçidi kabul etti. `Partition::Record` doku varlığını denetliyor, ölçek ve tüm boyut koşullarını sınamıyordu. | `AmdBridge::Run`, `PersonSettings.h` ve `PersonPartition.h` geçerli hareket ve bağımsız derinlik istiyor. X=0 reddedildi ve X=1 kabul edildi. `person222.py` ile 37 kılavuz örneği, maske yaşı ve 6.275 ağırlık karşılaştırması geçti. Tek başına kaynak boyutu denemeleri, daha erken ana köprü denetimlerini atlayarak doğrudan kayıt işlevini de sınıyor. |
| M5, yüksek, eski çocuk görüntüsünün ekranda kalma riski | Vulkan son görüntü yolunda F5 → FidelityFX geçişinde ilk altı hazırlık karesine kılavuz gelmeyince OpenFG 1. ve 6. karelerde görünür, sunum beklemiyor, dönüş sıfırlaması kapalı kaldı. Yalnız derinlik kaybı XeFG'de de ayrı bir boşluk bıraktı. | `VulkanPresentExperimental.cpp` içindeki `ProcessShared` iki çocuk pencereyi de kılavuz yokken gizliyor. `OpenFgPresenter::Pause` kaynakları tutuyor ve ilk uygun kareye sıfırlama istiyor. `menu_routes222.py` iki yolda da görünürlük 0, bekleyen sunum 0, sıfırlama 1 gördü. Yeniden geçerli 7. kare, odak kaybı ve aç-kapa-aç geçti. Bu gözlem Vulkan Native yoluna ait değildir. |
| M6, orta, hatalı etkinlik bildirimi | Ek karşı örnekte maskenin süresi dolmadığında hatalı kılavuzlar veya gecikmiş sonuç da uygulandı sayılabiliyordu. Ayrı bir Vulkan denemesinde FFX zinciri başarılı, OpenFG aygıt uzantıları reddedilmişken başlık OpenFG idi. | `PersonSummary.h` gerçek derinlik, hareket ve güncel sonuç arıyor. `Effective222.h` FSR FG yedeğini, izinli çocuk pencereyi ve FG kapalı oturumu bir sonraki isteğin yanında ayrı gösteriyor. `person222.py` ve `status222.py` bu ayrımları sınıyor. |
| M7, düşük, yanlış yardım metni | Yükseltmesiz kullanımda kaymanın sıfır olması, ayarın hiç etkisi olmadığı şeklinde yazılmıştı. | `DlssNr_Menu.cpp` ve çeviri tabloları RG16F ve RG32F farkını ve çözünürlük geçişindeki beklemeyi açıklıyor. `menu_tr210.py` ile Türkçe ve İngilizce açıklama, `i18n.py check` ile sözlükler sınandı. |

## Tekrar

```sh
export LEMMY_AUDIT_SEED=222
for test in menu_routes222 menu_round222 status222 nr_menu218 menu_tr210 person222 skin222 bridge217 ghost503_runtime runtime222 fg221 openfg_latency221
do
    python3 -B "tests/lemmylevni2/$test.py" || exit 1
done
python3 -B tools/i18n/i18n.py check
```

222, 7807420 ve 4294967295 tohumlarının her birinde 4.096 düzenleme geçti. Yerel sınamalarda 64 eski disk turu, 320 API ve giriş/çıkış birleşimi, 224 API ve köprü kararı, 34.803 NR menü kontrolü, 308 piksel genişlikte %100 ve %175 Türkçe/İngilizce görünümler ile 21 başarısız yardımcı profil döngüsü korundu. Çalışma zamanı görüntü gücü, model dosyaları, bekleme eşikleri, üretim çarpanları ve gecikme ayarları değiştirilmedi.

Windows dalında `person222.py` ayrı test yardımcısıyla IPC'yi ve `person_partition.cpp --warp` ile gerçek D3D12 komutlarını, yapay maskeyi ve redden sonraki toparlanmayı sınar. Bu yerel Linux kaydı Windows sonucu içermez. Gerçek kişi modeli, ekran çıktısı, oyun, fiziksel gecikme ve takılma ölçülmedi. Bu belge yazılım kararlarıyla sınırlıdır.

## M8. Başka API'den gelen profil

**Yüksek öncelik, yanlış etkinlik ve sessiz FG kaybı.** DX12'de kaydedilmiş `[FrameGen]` bölümünde `FGInput=FSRFG`, `FGOutput=XeFG`, `Enabled=true` ile Vulkan, OpenGL veya DX9 açılışında karar ret olduğu halde XeFG çıkışı ve etkinlik açık kalıyordu. `OpenFG_Route.h` içindeki `Confirm` yalnız OpenFG ile OptiFG girişini temizliyordu. Ayrı bir Vulkan örneğinde FSRFG girişi ve FSRFG çıkışı kabul edildiği halde `Vulkan_Hooks.cpp` içindeki `CreateFGFeature` sağlayıcı oluşturmuyordu.

`Resolve` artık D3D12 oyun kaynağı gerektiren FSRFG, FSRFG30 ve XeFG girişlerini Vulkan ve DX11 köprüsünde de reddediyor. `Confirm` reddedilen üretim yolunun oturum değerlerini temizliyor. ForceXeLL'in gecikme amaçlı sarmalayıcısı, oyunun kendi XeFG veya DLSSG yolu ve Nvngx sağlayıcısı ayrı değerlendiriliyor. Kayıtlı tercihler korunuyor.

- `menu_routes222.py` beş API ile iki köprü durumunda sekiz giriş, altı çıkış, yükseltmesiz NR ve etkinlik anahtarlarıyla 1.344 oturum denedi. Gerçek Vulkan sağlayıcı seçim kodunda dış SDK çağrıları denetimli yanıtlar kullandı. İlk çalıştırmada ret sonrasında eski durum kalan 318 birleşim, desteklenmeyen D3D12 girişi kabul edilen 124 birleşim ve sağlayıcısız kabul edilen 48 Vulkan birleşimi görüldü. Kategoriler örtüşebilir. Düzeltmeden sonra bu üç sayaç sıfırlandı. Geçerli DX12 ve Vulkan örneklerinde izin ve sağlayıcı oluşturma olumlu kontrolleri geçti.
- `menu_round222.py` gerçek SimpleIni okuma ve yazmayla 20 eski profili başka API'de açıp kaydetti ve DX12'ye geri getirdi. Başlangıçta 20 oturum denetimi başarısız oldu. Düzeltme sonrasında yirmisinde de geçersiz oturum kapandı, seçilen giriş, çıkış ve açık etkinlik DX12 açılışında korundu.
