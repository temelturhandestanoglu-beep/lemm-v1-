# Lemmylevni 2.3.6 kaynak kökeni

## NR dahil baskının kökeni

Bu baskının temeli, 348.521.846 bayt boyutundaki özgün `Lemmylevni-2.3.6-final.zip` dosyasıdır; SHA-256 değeri `1739056de3f350c46550c52373bbd6aa9b8201d068e2926863778b46eaacdd44` olur. Ürünün yedi derlenmiş bileşeni, kurucu kodu ve oyun dosyası yolları aynı baytları korur. İkili kaynak revizyonu `76d3e8527a10703d212be4643746a12925d6f2f2` olarak kalır. Yeni arşivin kimliği, paketleme tarifi ve ek dosyaları kendi teslim kaydına bağlıdır; özgün test sonuçları yeniden çalıştırılmış gibi sunulmaz.

NR kaynağı, [NVIDIA RTX Remix 1.6.1 x64 sürümünden](https://github.com/NVIDIAGameWorks/rtx-remix/releases/tag/remix-1.6.1) alınan `nvngx_dlssnr.dll` 310.9.16.0 dosyasıdır. Boyutu 266.424.944 bayt; SHA-256 değeri `2bc19bc09a7b89dd44f73e2ac0108fcc586e2154bdd0830f242f4f040e28789f`. Yayıncının dosya envanteriyle eşleşir. Özgün lisans bildirimleri ve kaynak kaydı `Ekler/NeuralHub-NR/` altındadır. DLL değiştirilmedi; Lemmylevni derlemesinin bir çıktısı değildir.

## Ürün kaynak zinciri

2.3.6, teslim edilen 2.3.1 final kaynak ağacının devamıdır. Taban revizyonu `53b9e562554b82da8e551e7a71b0ae05b99b976a`, tam kurulum ZIP'inin SHA-256 değeri `e64bfb5a10e6c6c5aae0b528ce7d4463093fa1a7b6ef02eda9e31f9fdc7d4dde` olarak sabitlenmiştir. Bu değerler 2.3.1 tabanına aittir. 2.3.6 teslim revizyonu için paketin `SOURCE_REVISION.txt` dosyasını, ikili kimlikleri için `BUILD-INFO.json` ve `installer/release-manifest.json` dosyalarını kullanın.

Önceki zincirde 2.3.0 final `a0674f5098cbf20cd5b397abcad5d9c543c1c973` ve 2.2.0 candidate.4 `ed158614d479f67b24c8f9bcde73ad9cef3f46fd` bulunur. 2.3.6'da devam edilen F5, AntiLag2 ve motor seçimi çalışmalarıyla Daniel NR taşıyıcısı ve host entegrasyonu bu özel kaynağa aittir. Taşıyıcı için kullanılan FidelityFX public başlıklarının kökeni, yerel uyarlaması ve dosya özetleri kaynak ağacında `OptiScaler/dlssnr/transport/sdk/SOURCE.json` içinde kayıtlıdır. NeuralHub hostu ve kullanıcının modeli taşıyıcının kaynak veya derleme girdileri değildir.

## Dış bileşenler ve seçilmiş kaynaklar

- [MFG Unlocker 1.7.2](https://github.com/dashdogy/MFG-Unlocker/releases/tag/v1.7.2): kaynak revizyonu `d3cf74c23621671a1a5ca4ffbddeb8dc43d5f9f7`; resmi ZIP SHA-256 `e002d624e3e7ba5cedab7211043c096fe8f555c30ff43500235a0686c7893f22`; DLL SHA-256 `a9b1c01727fa72763bef8f604e44ec165ce1c98272de00719572b766a11cf28f`. DLL dosya sürümü `1.7.2.19`. Lisans ve NOTICE, aynı kaynak revizyonuna bağlıdır. Paket oluşturucu boyut, hash, PE mimarisi ve export sözleşmesini denetler.
- [OptiScaler Agility kontrolü](https://github.com/optiscaler/OptiScaler/commit/80a79665f07ae0f42ce2f34107f68247a835442a): eksik `D3D12Core.dll` ile SDK yükseltmesini başlatmama davranışı özel kaynağa uyarlanmıştır.
- [MFG 1.7.2 OptiScaler dalı](https://github.com/dashdogy/OptiScaler/releases/tag/mfgunlocker-v1.7.2): DX11→DX12 iç içe swapchain kuyruk sahipliği, GPU zamanlamasında doğru API nesnesi ve Vulkan overlay hata yolları ayrı ayrı incelenmiştir. Bu dalın çekirdek DLL'si paketimize alınmamıştır. Aktarılan değişikliklerin gerçek karar gövdeleri regresyon testlerinde çalıştırılır.
- ANR B20 ve mevcut Intel XeSS/XeFG/XeLL pinleri korunur. Kullanıcının sağladığı `NeuralHub_v0.10.0-pre.1.zip` değiştirilmemiş isteğe bağlı ek olarak kalır. Bu NR dahil baskıda yukarıda kimliği verilen özgün NVIDIA NR kaynak DLL'i ayrıca bulunur; NeuralHub'ın normal içe aktarma işlemiyle kullanılır.

## Kaynak ve kanıt arşivi

Tam kaynak ZIP'i teslimin izlenen kaynaklarını, dosya kimliklerini ve kendi başına geri yüklenebilir Git bundle'ını içerir. Geri yükleme denetimi ayrı dizinde çalışır; eksik dosya, değiştirilmiş içerik, yanlış revizyon veya kirli kaynak doğrulanmış teslim sayılmaz. Ürüne ait yedi Windows bileşeninin derleme kayıtları aynı kaynak manifestine bağlanır. Vendorun kapalı ANR, Intel, MFG ve Daniel uygulama kaynakları bu projeye aitmiş gibi sunulmaz.

CPU testleri, yazılım GPU shader çalıştırmaları, Windows WARP readback'leri ve fiziksel oyun kabulü farklı kapsamlar olarak kaydedilir. Eski derinlik deneyleri native readback verilerini bağımsız çözücüyle kontrol etti. Daniel taşıyıcı deneyinde GPU çıktısı fixture içindeki beklenen RGBA16F değerleriyle karşılaştırıldı. Geçmiş Windows çalışmaları kendi kaynak kimliklerini korur. Son arşivdeki doğrulama manifesti hangi kanıtın son kaynakla eşleştiğini belirtir.

## Önceki kurtarma sınırı

2.2 tabanı, doğrulanmış `49b8f907420b9a9226ffa72c8ba481f60d01c7e3` Lemmylevni 2.1.0-recovery.1 ağacından türemiştir. Özgün özel 2.1 revizyonu `eb013cee3ed9aafc044c56f6ae94d079b497654b` bütünüyle kurtarılamamıştır; son nesneler ve tam dosya envanteri erişilebilir değildi. Recovery tabanı `0682aaf702b94386e37fbe94720b37cd69c7f7ad` üzerine doğrulanmış Present kaynakları ve testleri alınarak kurulmuştur. 2.3.6, eksik özgün 2.1 ağacının birebir kopyası olduğu iddiasını taşımaz.

İki eski tanı shader'ının özgün `stage_stats.comp` ve `seq_scrub.comp` dosyaları erişilebilir değildir. Doğrulanmış SPIR-V başlıkları ve köken kayıtları kaynak arşivinde korunur. Bu açık sınır, tam kaynak arşivinin dosya bütünlüğü denetiminden ayrı tutulur.
