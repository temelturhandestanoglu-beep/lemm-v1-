# DLSS NR ASI açıklaması ve Mochizuki karşılaştırması

Tarih: 22 Kasım 2026. Kapsam: kaynak incelemesi; derleme, oyun çalıştırması veya GPU performans ölçümü yapılmadı.

## Sonuç ve kanıt sınırı

Kullanıcının paylaştığı açıklamadaki `DlssNrPlugin.asi` dosyasının bağımsız kaynak deposu belirlenemedi. Bu nedenle eklentinin kendi sürümü, lisansı, GPU desteği ve kaynak yönetimi doğrulanmış sayılmaz. Açıklamada bulunan box küçültme, matched residual, OkLab ve HDR ölçümü kavramlarının karşılıkları, atıf verilen Dagherbou parent forkunda incelendi.

Firecrawl `developer_search` ile upstream kaynaklar arandı; GitHub bağlayıcısıyla depo bilgisi, PR, commit, README, lisans ve C++/HLSL dosyaları okundu. GitHub dosya/depo/issue aramaları ve web aramaları bağımsız ASI adını doğrulamadı. Firecrawl çağrısı başarılıydı; bağlantı, yetki veya kredi hatası yaşanmadı. Aramanın sonuç vermemesi, deponun bulunmadığının kanıtı değildir.

İncelenen parent dalı `Dagherbou/OptiScaler_DLSSNR:dlss-neural-rendering`, commit `973761621353b99bee3dc7d4bb27b117fef2644f`, commit tarihi 3 Eylül 2026 17:33:42 UTC'dir. [OptiScaler PR #1116](https://github.com/optiscaler/OptiScaler/pull/1116) ise `dlssnr-pr` dalından açılmış, inceleme sırasında açık ve birleştirilmemiş durumdaydı. PR ile incelenen parent commit aynı sürüm olarak kullanılmamalıdır. [Commit kaydı](https://github.com/Dagherbou/OptiScaler_DLSSNR/commit/973761621353b99bee3dc7d4bb27b117fef2644f)

## AMD açısından anlamı

Parent modül NVIDIA NGX feature 18 ve `nvngx_dlssnr.dll` üzerinden çalışır. `nvngx.dll_dlssnr.dll` çağrıları ileten yardımcı dosyadır; gerçek model değildir. Parent, iki dosyayı OptiScaler veya oyun çalıştırılabilir dosyasının yanında arar. [Modül README](https://github.com/Dagherbou/OptiScaler_DLSSNR/blob/973761621353b99bee3dc7d4bb27b117fef2644f/OptiScaler/dlssnr/README.md)

[Plugin SDK](https://github.com/optiscaler/OptiScaler/blob/master/plugin_sdk/README.md), ASI dosyalarının `plugins` klasöründen `LoadAsiPlugins=true` ile yüklenebildiğini doğrular. Bu yükleyici mekanizması bir NVIDIA modelini AMD yürütme koduna dönüştürmez. Bağımsız ASI için RX 9070 XT uyumluluğu veya Mochizuki üzerinde hız kazancı gösteren doğrulanmış kanıt yoktur. Parent forkta bulunan diğer API yolları da kaynakları görülmeyen ASI'ye otomatik olarak atfedilemez.

## Matematikten çıkarılabilecek ders

Parent HLSL küçültmede hedef pikselin kaynak görüntü üzerindeki tam ayak izini, sınır piksellerinin kısmi örtüşmeleriyle ortalar. İşlem encode sonrasında yapıldığı için burada ortalanan değerler sRGB kodlu proxy değerleridir; doğrusal ışık ortalamasıyla aynı sonuç değildir.

Matched residual, düşük boyutlu model cevabıyla onun aynı boyutlu girdisi arasındaki farkı alır: `d = model − proxy`. Tam boyutlu özgün görüntüden yeniden oluşturulan proxy `P` üzerinde `P + αd` hesaplanır. `α`, bütün RGB kanallarının aynı katsayıyla geçerli aralıkta kalmasını sağlar. Böylece küçültmenin kaybettiği ayrıntı, modelin değiştirdiği ayrıntıyla karıştırılmaz. Native boyutta bu özel yol atlanır.

RenoDX türevi birleştirme, özgün görüntünün proxy üzerinde kalan HDR parlaklık payını geri taşır; OkLab ile modelin renk yönünü korur. Gölgelerde oranların büyümesini azaltmak için luminance hesabına `1/512` tabanı eklenir. Aktarılabilir temel ders, model girdisiyle karşılaştırma tabanının encoding, exposure ve filtre bakımından eşleşmesidir. [HLSL: downsample, residual ve resolve](https://github.com/Dagherbou/OptiScaler_DLSSNR/blob/973761621353b99bee3dc7d4bb27b117fef2644f/OptiScaler/shaders/dlssnr/precompile/dlssnr.hlsl)

Kullanıcı çözünürlük düşürmek istemiyor. Bu inceleme, küçültülmüş model çalışmasını bir öneri, yeni özellik veya yeni varsayılan olarak sunmuyor. Mevcut algoritmanın anlaşılması, aynı çalışma koşullarında doğru karşılaştırma yapmak içindir.

## 64×64 ölçüm ve kaynak ömrü

Parent HLSL'de 64×64 tile ortalaması/tepe ölçümü kodları kalmış olsa da incelenen D3D12 akışında canlı istatistiksel ölçüm kaldırılmıştır. C++ 1901–1938, dispatch boyutunu `1×1` yaparak yalnız oyun exposure değerini taşır. 2059–2061, calibration dispatch'inin kaldırıldığını belirtir. Dolayısıyla shader metninde kod bulunması, çalıştırıldığını kanıtlamaz. İşlenmiş görüntüyü tekrar exposure ölçümüne beslemek tonun kendi değişimini izlemesine neden olabilir; parent yorumları kaldırma gerekçesi olarak bu feedback sorununu kaydeder.

C++ 645–696, emekli kaynakları 32 evaluate sonra bırakır. Bu bir geciktirme yaklaşımıdır; GPU tamamlanmasını fence ile doğrulamaz. State envelope root imzasını geri yükler, ancak çıktı state geçişinden sonraki bazı erken dönüşler ayrıca incelenmelidir. Bunlar parent üzerindeki statik bulgulardır; mevcut Mochi'de aynı kusurun bulunduğu iddiası değildir. [D3D12 uygulaması](https://github.com/Dagherbou/OptiScaler_DLSSNR/blob/973761621353b99bee3dc7d4bb27b117fef2644f/OptiScaler/shaders/dlssnr/DlssNr_Dx12.cpp)

## Mochizuki'de zaten bulunan altyapı

Yerel kaynakta aktif AMD yolu `OptiScaler/dlssnr/amd/AmdBridge.cpp` üzerinden `MochizukiNrRuntime.dll` backend'ini seçiyor. Yalnızca kullanılmayan NVIDIA shader dosyalarıyla benzerlik söz konusu değil:

- `OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp`, 3549–3559: hazırlama ve birleştirmeyi RenoDX stage yapıyor; ağ `native_compose=true` ile onun proxy'sini işliyor.
- Aynı dosyada `RecordReno`, 4169–4312: Vulkan üzerinde gerçek stage kaydı, ayrı pass/history yönetimi ve oyun exposure aktarımı bulunuyor.
- `third_party/mochizuki/windows/src/core/nr_renodx.cpp`, 1259–1268 ve 1700–1730: ağ boyutu ayrı hesaplanıyor; SDR alan ortalamalı giriş seçeneği koşullu olarak mevcut.
- `nr_renodx.hpp`, 77 ve 86: içerik ölçümü/oyun exposure kaynağı ve area-input dahil farklı aktarım seçenekleri tanımlı.

Bu nedenle yeni bir ASI ambalajı tek başına yeni renk algoritması veya yeni AMD inference yeteneği değildir. Yararlı devam işi; mevcut tam çözünürlük koşullarında giriş/çıkış matematiğini, ton feedback'ini, reset nedenlerini ve fence ile korunan kaynak ömrünü incelemektir. Performans üstünlüğü için aynı sahne, ayarlar ve donanımda ölçüm gerekir.

## Lisans sınırı

Parent depo [GPL-3.0 lisans metni](https://github.com/Dagherbou/OptiScaler_DLSSNR/blob/973761621353b99bee3dc7d4bb27b117fef2644f/LICENSE) taşır. [RenoDX attribution dosyası](https://github.com/Dagherbou/OptiScaler_DLSSNR/blob/973761621353b99bee3dc7d4bb27b117fef2644f/Licenses/RenoDX_ATTRIBUTION.txt), renk birleştirme parçalarını Carlos Lopez Jr.'ın MIT lisanslı çalışmasına bağlar. Plugin SDK'nin MIT olması, parenttan alınan tüm uygulama kodunu MIT yapmaz. Bağımsız ASI'nin lisansı doğrulanmadı. Bu not kapsamında model DLL'si veya başka bir ikili değiştirilmedi.
