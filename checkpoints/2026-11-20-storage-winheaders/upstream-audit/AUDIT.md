# 2.0 upstream sürüm ve kaynak denetimi

**Anlık görüntü: 20 Kasım 2026, 22:02:26 UTC.** İncelenen kaynak: `a7629f2a347b798b859a03c217f78bda9efd4131`; ağaç: `8021f906974c045d8b7d34d722fb89efdadc2c16`. Kaynak çalışma ağacı temizdi.

## Sonuç

Resmî yayımlanmış sürüm etiketleri mevcut `upstream-lock.json` ile aynı. Bununla birlikte OptiScaler geliştirme dalı kilitteki kaynaktan **dört commit ileride**. Bunlardan Vulkan FFX sürüm sorgusunu düzelten `9287be1032bae136f9d242f949b80594feba5abd` yerel kaynakta yok. Diğer üç commitin alınması bu düzeltmenin ön şartı değil.

Mochi ve OptiScaler için sürüm numarası eşitliği, yerel özelleştirilmiş kaynağın stock dağıtımla aynı olduğu anlamına gelmiyor. Bu denetimde kaynak, paket veya ikili değiştirilmedi; Daniel/özel NeuralHub host ve modeline dokunulmadı.

## Sürüm karşılaştırması

Tüm yayın tarihleri UTC. GitHub release listeleri 22:02:17–22:02:18; Mochi resmî GitLab API'si 22:02:24–22:02:26 arasında yeniden okundu.

| Bileşen | Yerel pin / uygulanan kapsam | Doğrulanan en yeni yayımlanmış kaynak | Yayın tarihi | Uyumluluk sınırı |
|---|---|---|---|---|
| ANR | FG-V.B20; 30 runtime dosyası ve iki notice pinli | [FG-V.B20](https://github.com/apex-compute/ANR/releases/tag/FG-V.B20) | 19 Kasım 12:40:35 | GitHub `prerelease=false`; ürünün kendi adı ANR FG Beta. Bu bayrak fiziksel GPU kararlılığı kanıtı değil. |
| Mochi | v0.0.7 tabanı `cc27501d...` + seçilmiş v0.0.9 portları | [v0.0.9](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/releases/v0.0.9), kaynak `9503f6b1...` | 12 Kasım 21:17:16.593 | Tam stock 0.0.9 geçişi yok. Windows paketi adı preview; yerel Lmxxf ABI, mevcut modeller ve kullanıcı ayarları korunmuş. Yedi model/native D3D12 kabulü iddiası yok. |
| Intel XeSS FG | SDK 3.0.2; FG dosya sürümü 1.3.1.78 | [XeSS SDK v3.0.2](https://github.com/intel/xess/releases/tag/v3.0.2) | 24 Temmuz 18:24:17 | Dağıtım sürümü ile DLL dosya sürümü farklı alanlar. Intel Git blob kimliği ve boyutu yerel kilitle eşleşiyor. |
| Intel XeLL | SDK 3.0.2; dosya sürümü 1.3.2.10 | [XeSS SDK v3.0.2](https://github.com/intel/xess/releases/tag/v3.0.2) | 24 Temmuz 18:24:17 | Mevcut XeFG rotasının eşlik eden gecikme bileşeni. Yeniden ikili indirilmedi. |
| MFG Unlocker | 1.7.1; DLL 1.7.1.177 | [v1.7.1](https://github.com/dashdogy/MFG-Unlocker/releases/tag/v1.7.1) | 12 Kasım 15:25:53 | DLL değiştirmek deneysel Plugin API 3 DLSSG sağlayıcı rotasını kendiliğinden eklemez. |
| OptiScaler stable | Resmî referans v0.9.5; yerel paket özelleştirilmiş v10 kaynak hattı | [v0.9.5](https://github.com/optiscaler/OptiScaler/releases/tag/v0.9.5) | 16 Kasım 19:17:35 | Stable bakım hattının DLL'si özelleştirilmiş v10 kaynağın yerine geçmez. |
| OptiScaler nightly | Referans nightly-20261120 / `4a8d55a9` | [nightly-20261120](https://github.com/optiscaler/OptiScaler-nightly/releases/tag/nightly-20261120) | 20 Kasım 12:37:01 | Prerelease. Sonradan gelen dört master commiti içeren yeni yayımlanmış nightly görülmedi. |
| MFG–Opti fork | Referans mfgunlocker-v1.7.1 | [mfgunlocker-v1.7.1](https://github.com/dashdogy/OptiScaler/releases/tag/mfgunlocker-v1.7.1) | 12 Kasım 15:25:16 | Ayrı entegrasyon fork'u; yerel özel DLL ile aynı kabul edilemez. |
| OpenNR–Opti | Referans v0.6.10-opennr; sınırlı uyumluluk portları | [v0.6.10-opennr](https://github.com/MatheusFerreiraS/OpenNR-OptiScaler/releases/tag/v0.6.10-opennr) | 17 Kasım 02:05:40 | Tam fork değişimi yapılmış değil. ANR ile ayrı proje. |

“XeMFG” adına karşılık mevcut kilitte ayrı tek bir ürün bulunmuyor; XeSS FG, XeLL ve MFG Unlocker ayrı kimliklerle denetlendi. Mevcut korunmuş rota XeFG çıkışı ve Streamline → XeFG girişi.

## Yeni OptiScaler kaynak farkı

[Resmî karşılaştırma](https://github.com/optiscaler/OptiScaler/compare/4a8d55a9dc5ebdc802805188c4460dc6f544bc3e...ca7df362da03127f7f40d4d54e1f5203d513d846) dört commit ve 16 değişmiş dosya gösteriyor:

| Commit | Tarih, 20 Kasım UTC | Değişiklik | Bu denetimin kararı |
|---|---|---|---|
| `9287be1032bae136f9d242f949b80594feba5abd` | 17:12:18 | Vulkan FFX sorgusunda cihaz bağlamı | Dar kapsamlı uyarlama adayı; yerel eksik doğrulandı. |
| `351d80395c3a3997eeebd84d200f3b0351728012` | 18:22:18 | MacType bildirimi | Yeni sürüm numarası uğruna alınması gerekmiyor. |
| `77f766efe0f90b67942070edf739980e2ef970f7` | 18:39:36 | LCDA → DAS adı | Vulkan düzeltmesinin bağımlılığı değil. |
| `ca7df362da03127f7f40d4d54e1f5203d513d846` | 18:51:55 | EnumConfig düzenlemesi | Geniş yapılandırma değişimi; dar düzeltmeye katılmamalı. |

### Vulkan bulgusunun kesin kapsamı

`FFXFeature::QueryVersionsVulkan()` ve `FSRFG_Vk::QueryVersions()`, `ffxQueryDescGetVersions` yapısını sıfırlıyor, fakat `device` alanını doldurmuyor. `FFXFeatureVk::InitFFX` de kendi canlı `Device/PhysicalDevice/GDPA` bilgisi hazırken parametresiz sorguyu çağırıyor. Menüdeki `EnsureVersionsVulkan`, ilk sorgudan sonra cihaz sonradan hazır olsa bile `queryTried` yüzünden yeniden sorgulamıyor.

[AMD'nin resmî API başlığı](https://github.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK/blob/7539ae8b6568ad29ed78a753404351daf3b5cca7/Kits/FidelityFX/api/include/ffx_api.h), Vulkan için bu alanı `VkDeviceContext*` olarak tanımlar. [Vulkan başlığı](https://github.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK/blob/7539ae8b6568ad29ed78a753404351daf3b5cca7/Kits/FidelityFX/api/include/vk/ffx_api_vk.h), bağlamı `VkDevice, VkPhysicalDevice, PFN_vkGetDeviceProcAddr` sırasıyla tanımlar. Yerel eski descriptor'ın header sonrası alanları aynı sıradadır. [9287be düzeltmesi](https://github.com/optiscaler/OptiScaler/commit/9287be1032bae136f9d242f949b80594feba5abd) bu nedenle `&backendDesc.vkDevice` geçiriyor. Ham `VkDevice` veya descriptor header adresi geçmek doğru uyarlama değildir.

Dar uygulama yolu dört dosyadır: `FFXFeature.cpp/.h`, `FFXFeature_Vk.cpp`, `FSRFG_Vk.cpp`. Sorgunun iki aşamasına aynı geçerli cihaz bağlamı iletilmeli; driver üzerinden sunulan FSR4/FG ve SDK bulunmayan durum korunmalı.

**Menü için upstream getter'larını kopyalamak yeterli değil.** Yerel `Vulkan_Hooks.cpp` cihazı overlay/NR şartıyla yakalıyor, swapchain yolu yalnız `_device` değerini değiştirebiliyor ve upstream'te bulunan `hkvkDestroyDevice` burada yok. Eski veya yanlış eşleşmiş cihaz adresi döndürme riski var. Menü yenilemesi yapılacaksa `Vulkan_Hooks.cpp/.h` içinde eşleşmiş cihaz yaşam süresi ayrıca ele alınmalı. Doğrudan cherry-pick önerilmiyor.

Bu, kaynak ve SDK sözleşmesi düzeyinde doğrulanmış eksiktir; belirli fiziksel GPU'da hata tekrarlandığı anlamına gelmez. Runtime kabulü için Windows/Vulkan yürütmesi gerekir. Bu denetim testleri veya paket yayınını gerçekleştirmedi.

## Kanıtlar

- `RESULT.json`: salt okunur güncel release kayıtları, tam kaynak SHA'ları, yerel pinler, karşılaştırma ve kapsam.
- `UPSTREAM_9287be.json`: tek resmî commitin dört dosyalık GitHub diff'i, değiştirilmeden kaydedilmiş patch alanları.
- `SDK_CONTRACT.json`: resmî AMD başlık kesitleri, yerel çağrı noktaları ve dar doğrulama gereksinimleri.
- `MANIFEST.json`: bu raporların SHA-256 değerleri ve incelenen yerel dosyaların tam hash'leri.

Yerel ana kilit SHA-256: `8dba5de85fce2a81476ab04f9d5ab96b59bf71334fd14bfcfbaf87eed9c20839`.
ANR B20 kilidi SHA-256: `8c3fca154cc71dffa2128ad7e37bc88c0d5fd5b40f1ee340625849f208f26cf4`.

İkili dosyaların hash'leri bu raporda kilitten aktarılmıştır; bu dar denetimde ikililer tekrar indirilip hesaplanmadı. Intel FG/XeLL için resmî Git blob kimliği ve boyut ayrıca eşleşti. Mevcut kilit ile resmî release metadata eşleşmesi, tüm özelliklerin çalıştığına veya “final stabil” kabulüne kanıt oluşturmaz.
