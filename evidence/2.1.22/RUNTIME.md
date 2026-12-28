# 2.1.22 çalışma zamanı denetimi

## Kaynak ve bütünlük

| Kaynak | Sabit commit | Yerel karşılığı |
| --- | --- | --- |
| [OpenSR 0.1.6](https://github.com/OpenNeuralRendering/OpenSR/tree/2258f200663f26ff769cd42d044af2fd8c3b83c8) | `2258f200663f26ff769cd42d044af2fd8c3b83c8` | `upscalers/opensr/opensr_api.h`, ABI 1 ve 2, L/M |
| [OpenFG 0.1.5](https://github.com/OpenNeuralRendering/OpenFG/tree/07fbee70d6a9ef66fa28d6396e1ac9fe7e1f769b) | `07fbee70d6a9ef66fa28d6396e1ac9fe7e1f769b` | `framegen/openfg/openfg_api.h`, Vulkan ve HUD |
| [OpenNR-OptiScaler](https://github.com/MatheusFerreiraS/OpenNR-OptiScaler/tree/4865ca776168f9d9ecab3a7151ba009a911f0a85) | `4865ca776168f9d9ecab3a7151ba009a911f0a85` | GPL kapsamındaki `OpenSrFeature_Vk.cpp/.h`, `OpenSrFeature_Dx12.cpp`, `FeatureProvider_Vk.cpp`, `IFeature_VkwDx12.cpp`, `Vulkan_Hooks.cpp` ve `OpenFG_Bridge.cpp` uyarlamaları |

İki API başlığı satır sonları normalleştirilerek kaynakla karşılaştırıldı. `runtime222.py` Windows derleme işinde kaynak commit'lerini, iki başlığı, x64 PE dışa aktarımlarını, DLL ve çekirdeklerin bağımsız derleme dizinlerinden gelen SHA-256 değerlerini, izin metinlerini ve kaynak kaydını denetler. Dört yeni OpenSR girdisi `hl_input_t_v`, `hl_input_ldr_t_v`, `hl_input_mvhi_t_v` ve `hl_input_mvhi_ldr_t_v` biçimindedir. CMake bu girişler için ayrıca RADV kopyası üretmiyor. Karşılaştırma testi 2.1.21'deki iki eski DLL ve iki eski SPIR-V özetini sırayla dener. Her biri için ayrıca tek bayt bozulması sınanır. Sürüm kaynağı, derleme araçları ve gerçek çıktı için ilgili Windows işinin günlüğü esas alınmalıdır.

## Çağrı zinciri

- D3D12 ve yerel Vulkan, kullanıcının model dosyasını `Check` ile sınar. Sürüm dizesi tanı içindir. L veya M için 0.1.6'nın eksik ağırlık hatası alınırsa K ayrı bağlamda başlatılır. K başarısızsa FSR yolu kullanılır. Tercih edilen modeli kayıtlı tutup çalışanı menüde ayrıca gösteriyoruz. Yeni talep veya yeniden denetleme dosya aramasını yeniler.
- `[Upscalers] VulkanUpscaler=opensr` yerel Vulkan'ı seçer. `[OpenSR] Enabled` D3D12 içindir. Eski seçimler korunur. Vulkan 1.3, aygıt ekleri ve ABI 2 doğrulanır. Sürücü talebi reddederse ekler ters sırayla geri alınır. Kullanımı gözlenmeyen görüntüye doğrudan erişim hakkı varsayılmaz. İzlenen aktarım kuyruklarında hesaplama reddedilir. Vulkan→DX12 geçişinde A2R10G10B10 kanalları biçimli görünümlerle A2B10G10R10 düzenine çevrilir.
- DRS büyümesi yerel Vulkan'da tek seferde çıkış boyutuna yapılır. Önceki bağlam aygıt boşalana kadar yaşar. D3D12 kuyruğu bilinmiyorsa geçen süre tamamlanma sayılmaz. Doğrulanmış kuyruk ve işaret tekrar aranır. Aygıtın boş olduğu doğrulanamayan Vulkan bırakmasında erken silme yerine nesneler süreç sonuna kadar tutulabilir.
- OpenFG Vulkan derleyicisinin ayrı aygıtı oyun kancalarına katılmaz. İlk girdilerin boyut ve biçimleri işçiye değer olarak gider. Aygıt imhası aynı aygıtta süren derlemeyi bekler. Eski ve yeni bağlam doluysa kuyruklar boşalana kadar sonraki yeniden kurulum FSR FG'ye bırakılır. HUD'sız görüntü kesintisinde 30 ardışık kabul kuralı uygulanır. Ek çarpan görüntüleri farklı kuyruk ailelerinde eşzamanlı paylaşılır.

## Sürücü sınırı

[OpenNR sürücü notları](https://github.com/MatheusFerreiraS/OpenNR-OptiScaler/blob/4865ca776168f9d9ecab3a7151ba009a911f0a85/FUTURE-DRIVERS.md) ve [c2b30de1c1da79347c001b5a99ec0089fe2e9d05](https://github.com/MatheusFerreiraS/OpenNR-OptiScaler/commit/c2b30de1c1da79347c001b5a99ec0089fe2e9d05) incelendi. Yeni INI anahtarı eklenmedi. Sürücü numarasına göre karar verilmez. OpenSR GPU desteğini ve kod nesnesini denetler. D3D12'de `ElfRefused` alırsa güvenli derlemeyi dener. OpenFG desteklenmeyen PAL biçiminde kapanır. İki yükleyici de `OPENNR_DRIVER_PATH=trust` ile çalışmayı reddeder. Mochizuki'nin yerel PAL 3.6 denetimi ve ACO başarısızlığında sürücü derleyicisiyle yeniden başlatma yolu korundu.

## Yerel test kapsamı

`SANITIZE=1 python3 -IB tests/lemmylevni2/runtime222.py` ve `opensr220.py` Linux'ta geçti. `runtime222.py OpenSR OpenFG` ayrıca iki sabit kaynak ağacıyla geçti. `bridge221.py`, `fg221.py`, `hud_open221.py`, `menu_owner221.py`, `openfg_input221.py` ve `openfg_latency221.py` tekrar çalıştırıldı.

- Kütüphane yanıtları taklit edilerek eksik dosya, tanınmayan dosya, bellek hatası, aygıt kaybı, eksik K, yalnız K ve onarılmış L/M sınandı. Kullanıcı model ikilisi eklenmedi.
- 2560×1440, 1920×1080, 3840×2160 ve üç tek sayılı boyutta 384 pencere hesabı denendi. Eski kaydırılmış kod çözücü formülü 44 durumda son komşu penceresini atladı. Yeni formülde bu sayı sıfırdı. Alt dikdörtgen ve dolgu işaretleriyle 198.086.120 çıkış pikselinin CPU yazım maskesinde son satır ve sütun dahil boşluk bulunmadı.
- 10 bit renk desenleri, FP16 ve RGB10A2 alfa, parlak HDR sınırı, SDR, aynı görüntü numarasını kullanan iki aygıt, kuyruk ailesi ve işçi bırakması CPU'da sınandı. PAL 3.6, 3.7, 4.0 ve bozuk kayıtlar taklit edildi.
- Bunlar ürün kodundan derlenen kesitler, kaynak denetimleri ve CPU hesaplarıdır. Gerçek AMD kartı, yeni fiziksel sürücü, kullanıcı ağırlıklarıyla çıkarım, Vulkan oyun yürütmesi ve GPU piksel geri okuması bu yerel testte yoktur. FPS, GPU süresi veya VRAM sonucu çıkarılamaz.

## Yeniden üretilebilen çekirdek farkları

[Windows derlemesinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52298992944/job/161740852587) Visual Studio 2022 x64, CMake 3.31.6 ve Vulkan SDK 1.4.335.0 ile OpenSR ABI 1/2 ve OpenFG ABI 2 çağrıları geçti. Üçüncü taraf bildirimleri, lisanslar, kaynak kaydı, DLL'ler ve SPIR-V dahil 501 girdi kendi derleme dizinlerine göre doğrulandı. 488 çekirdeğin 463'ü 2.1.19 ve 2.1.21'dekiyle aynıdır. OpenFG'deki 12 blend_lite / downsample ve OpenSR'daki 9 rrl çekirdeği değişti. Dört yeni girişle birlikte 25 dosya `kernels222.tsv` içindeki SHA-256 değerlerine bağlandı. Diğer SPIR-V girdilerinde en küçük değişiklik paket doğrulamasını keser.

Çıktı alt dikdörtgeni oyun tamponunda korunur. RCAS veya ölçekleme için ayrılan ara hedefte başlangıç sıfır kalır. (11, 7) konumundan 2560×1440 yazım, 2571×1447 tahsise tam sığar. Aynı boyutta Y=8 ve taşan X reddedildi. Geçerli ara hedefe dönüldüğünde geçmiş sıfırlandı.
