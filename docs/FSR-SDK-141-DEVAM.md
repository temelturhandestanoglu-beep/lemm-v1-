# FSR SDK bağlantısı — devam kaydı 02

Bu kaynak checkpoint'i 1.4.1 + manuel NR ton yaması üzerine eklenir.
Oyunda etkinleştirilen FSR modu veya performans sonucu değildir.

## Uygulanan bölüm

`OptiScaler/upscalers/legacy_fsr/sdk_dispatch141.cpp` gerçek AMD SDK 2.4.0
`ffxDispatchDescUpscale` yapısını doldurur. Çağıran tarafından sağlanan gerçek
`PfnFfxQuery` ile kullanılan context'in sürümünü sorgular; yalnız `FSR 4.1.2`
ve sürücü sağlayıcısı `FSR 4.1.2 *` kabul edilir. Ardından `PfnFfxDispatch`
çağrısını yapar. Sağlayıcı kimliği sabit sayıdan üretilmez.

`sdk_dispatch_dx12_141.cpp`, gerçek COM nesnelerinin GetDesc/GetDevice sonuçlarını
okuyarak komut listesi, kuyruk, kaynak boyutu, örnek sayısı, cihaz kimliği ve
biçim bağlarını kurar. Şimdilik yalnız Direct kuyruk, tek mip/katman/örnek ve
tam render boyutlu kaynaklar kabul edilir. Başlıklar ayrı
`external/fsr-sdk-2.4.0-recording` dizinindedir; mevcut native FFX SDK ve FG
bileşenleri değiştirilmez.

Yeni birimler vcxproj'ye `/fp:precise` ile kayıtlıdır. Mevcut final-image
Present yolu yeni işlevleri çağırmaz. `Recorded` sonucu yalnız komutların SDK
tarafından kaydedildiği anlamındadır. GPU yürütmesi, sunum veya FPS değildir.

## Entegratörün zorunlu sözleşmesi

1. Gerçek renderer adaptörü düşük iç render, render sırasında kamera jitter'ı,
   nesne hareketleri, projection/depth ve HUD'siz sahne rengini sağlamalıdır.
   Optical flow, yakalanmış son görüntü ve DLL yokluğu bu bilgileri kanıtlamaz.
2. Adaptör gerçek FSR context'ini yaratıp gerçek oluşturma boyutlarını/bayraklarını
   SdkContext141'e koymalı; API function pointer'larını yüklü ve yaşamı korunan
   resmî runtime'dan almalıdır. Yeni context'te forceReset=true; yalnız aynı
   context'in başarılı gönderim ve sunumundan sonra false olabilir.
3. Frame'deki device/queue/color/depth/motion kimlikleri gerçek DX12 pointer
   değerleri olmalıdır. Diğer source/frame/epoch/stream/view ve senkronizasyon
   kanıtları gerçek üreticiden gelmelidir. Metadata bir GPU kaynak kilidi değildir.
4. Çağıran aynı seri çalışma sınırında native guard olaylarını, izin kontrolünü,
   context kullanımını, kayıt ve gönderimi yönetmelidir. Aynı context'te başarısız,
   iptal edilmiş veya henüz sunulmamış kayıtların önüne yeni kayıt sokulmamalıdır.
5. D3D12 state değerlerini gerçek bariyerler belirler; GetCurrentState yoktur.
   Üretici fence beklemeleri, kaynakların GPU işi bitene kadar tutulması,
   ExecuteCommandLists/Signal ve tüketici beklemesi çağıranın görevidir.
6. SDK hatasında kısmen yazılmış komut listesiyle devam edilmez. Komut listesi
   atılır veya gönderilmiş iş güvenli şekilde boşaltılır. Yardımcı SR geçmişini
   geçersizleştirir; kuyruk işini kendisi iptal etmez.
7. Başarılı SDK kayıt makbuzuyla Controller::commit yalnız gerçek gönderim ve
   gerçek sunum sonucu geldiğinde çağrılır. Başarısız/atlanmış sunum false
   olarak bildirilir; bu katman commit'i otomatik yapmaz.

Bu işlevler aynı süreç içindeki güvenilir adaptör API'sidir. Kullanıcı eklentileri
veya doğrulanmamış pointer/metadata için güvenlik sınırı olarak kullanılmaz.

## Korunanlar ve sınırlar

Mochizuki, manuel NR ton yaması, MFG Unlocker ve XeFGFlipQueue=off değişmedi.
Kayıt işlevi mevcut XeMFG sağlayıcısını değiştirmeyi istemez. Yeni FSR FG yok.

Devam kaydı 03 ile mevcut SR runtime DLL'sine bağlantı, gerçek context oluşturma
ve fence kontrollü context kapatma eklendi; ayrıntılar FSR-RUNTIME-03.md'dedir.
Runtime DLL dağıtımı/güncellemesi, gerçek oyun renderer adaptörü, kare kaynak
ömrü ve gönderim/sunum bağlantısı henüz tamamlanmadı. NativeUnknown durumunda
otomatik eski oyun FSR açılmaz. DX9/10/11/OpenGL/Vulkan için çalışan adaptör
eklendiği iddia edilmez; taşınmış DX12 kaynakları ancak yukarıdaki sözleşmeyle
bu bölümü kullanabilir. Yerel/FSR/NR/FSR+NR görüntü ve GPU süresi ölçümleri açık.

## Doğrulama

`python3 tools/test-fsr-sdk141.py` ve `--sanitize`: CPU'da gerçek üretim kodu
ve gerçek SDK başlıkları; SDK sınırında test casusu. AMD DLL'si/GPU çalışmaz.
`python3 tools/test-fsr141.py` ve `--sanitize`: önceki policy/native guard/adaptör
regresyonları. Fiziksel Windows/RX 9070 XT/oyun doğrulaması değildir.
`python3 tools/test-fsr-sdk141.py --context` ve `--context --sanitize`: yeni
context factory'sinin 11 test grubu. Native DLL yükleme/COM/fence sahibini
çalıştırmaz; native owner'ın Windows derlemesi ayrı kanıttır.

Derleme/test son sonuçları teslimdeki DOGRULAMA.json ve Kanitlar dizinindedir.
Windows hedefinde 271 derleme birimi birlikte linklendi. İlk tam geçişte yeni
DX12 wrapper'ındaki Windows `max` makro çakışması bulundu; kaynak düzeltildikten
sonra o birim ve BuildInfo yeniden derlenerek link tamamlandı. Bu doğrulamanın
kaynak commit'i `8d65fed82741826ffd3f18db4f239179fecace9e`; sonraki commit yalnız
bu sonuç belgesini ve iş planını günceller. DLL oyun içi özellik teslimi sayılmaz.

## Kaynaklar

- https://github.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK/releases/tag/v2.4.0
- https://github.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK/blob/v2.4.0/Kits/FidelityFX/docs/getting-started/ffx-api.md
- https://github.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK/blob/v2.4.0/Kits/FidelityFX/upscalers/include/ffx_upscale.h

Context7, GitHub ve Notion bu oturumda kullanıldı. Önceki sohbet bağlantısı
doğrudan açılamadı; güncel Notion kaydı ve doğrulanmış teslim dosyaları okundu.
Eski v0.7 aktarımı geliştirme tabanı yapılmadı.
