# Lemmylevni 2.3.1 kaynak kökeni

2.3.1 final, Lemmylevni 2.3.0 final (`a0674f5098cbf20cd5b397abcad5d9c543c1c973`) kaynağının devamıdır. Önceki 2.2.0 candidate.4 (`ed158614d479f67b24c8f9bcde73ad9cef3f46fd`) ve özel OptiScaler v10 / Mochizuki tarihçesi korunur. Stok OptiScaler veya Mochizuki ikilileri özel çekirdeğin üzerine geçirilmemiştir. Kesin teslim revizyonu `SOURCE_REVISION.txt`, paket manifesti ve kaynak arşivinin `SOURCE-IDENTITY.json` dosyasında kayıtlıdır. Bu belgedeki ara commit'ler son teslim kimliğinin yerine geçmez.

Devam çalışmasının `212f0d0ec8ecee29857c021be91b27346e3264bf` kontrol noktası, derinlik metadata hata yollarına kayıt kuşağı kontrolü ekler. Öncesinde tamamlanan F5 iş azaltımı, sınırlı OOM toparlanması, exposure örnek koordinatı ve native derinlik kaynak ömrü düzeltmeleri 2.3.0 tabanında bulunur. Sonraki değişiklikler model/geometri yeniden deneme göstergesi, seçilmiş upstream hata düzeltmeleri ve sürüme bağlı doğrulama/paketleme çalışmalarıdır. Ayrıntılı tarihçe Git bundle içinde korunur.

## Dış bileşenler ve seçilmiş kaynaklar

- [MFG Unlocker 1.7.2](https://github.com/dashdogy/MFG-Unlocker/releases/tag/v1.7.2): kaynak revizyonu `d3cf74c23621671a1a5ca4ffbddeb8dc43d5f9f7`; resmi ZIP SHA-256 `e002d624e3e7ba5cedab7211043c096fe8f555c30ff43500235a0686c7893f22`; DLL SHA-256 `a9b1c01727fa72763bef8f604e44ec165ce1c98272de00719572b766a11cf28f`. DLL dosya sürümü `1.7.2.19`. Lisans ve NOTICE, aynı kaynak revizyonuna bağlıdır. Paket oluşturucu boyut, hash, PE mimarisi ve export sözleşmesini denetler.
- [OptiScaler Agility kontrolü](https://github.com/optiscaler/OptiScaler/commit/80a79665f07ae0f42ce2f34107f68247a835442a): eksik `D3D12Core.dll` ile SDK yükseltmesini başlatmama davranışı özel kaynağa uyarlanmıştır.
- [MFG 1.7.2 OptiScaler dalı](https://github.com/dashdogy/OptiScaler/releases/tag/mfgunlocker-v1.7.2): DX11→DX12 iç içe swapchain kuyruk sahipliği, GPU zamanlamasında doğru API nesnesi ve Vulkan overlay hata yolları ayrı ayrı incelenmiştir. Bu dalın çekirdek DLL'si paketimize alınmamıştır. Aktarılan değişikliklerin gerçek karar gövdeleri regresyon testlerinde çalıştırılır.
- ANR B20 ve mevcut Intel XeSS/XeFG/XeLL pinleri korunur. Kullanıcının sağladığı `NeuralHub_v0.10.0-pre.1.zip` değiştirilmemiş isteğe bağlı ek olarak kalır. Özel Daniel modeli dağıtıma eklenmez.

## Kaynak ve kanıt arşivi

Tam kaynak ZIP'i teslimin izlenen kaynaklarını, dosya kimliklerini ve kendi başına geri yüklenebilir Git bundle'ını içerir. Geri yükleme denetimi ayrı dizinde çalışır; eksik dosya, değiştirilmiş içerik, yanlış revizyon veya kirli kaynak doğrulanmış teslim sayılmaz. Altı sahip olduğumuz Windows bileşeninin derleme kayıtları aynı kaynak manifestine bağlanır. Vendorun kapalı ANR, Intel, MFG ve Daniel uygulama kaynakları bu projeye aitmiş gibi sunulmaz.

CPU testleri, yazılım GPU shader çalıştırmaları, Windows WARP readback'leri ve fiziksel oyun kabulü farklı kapsamlar olarak kaydedilir. Test programının kendi PASS yazısı tek başına GPU doğrulaması sayılmaz; native readback verileri bağımsız çözücüyle kontrol edilir. Geçmiş Windows çalışmaları kendi kaynak kimliklerini korur. Son arşivdeki doğrulama manifesti hangi kanıtın son kaynakla eşleştiğini belirtir.

## Önceki kurtarma sınırı

2.2 tabanı, doğrulanmış `49b8f907420b9a9226ffa72c8ba481f60d01c7e3` Lemmylevni 2.1.0-recovery.1 ağacından türemiştir. Özgün özel 2.1 revizyonu `eb013cee3ed9aafc044c56f6ae94d079b497654b` bütünüyle kurtarılamamıştır; son nesneler ve tam dosya envanteri erişilebilir değildi. Recovery tabanı `0682aaf702b94386e37fbe94720b37cd69c7f7ad` üzerine doğrulanmış Present kaynakları ve testleri alınarak kurulmuştur. 2.3.1, eksik özgün 2.1 ağacının birebir kopyası olduğu iddiasını taşımaz.

İki eski tanı shader'ının özgün `stage_stats.comp` ve `seq_scrub.comp` dosyaları erişilebilir değildir. Doğrulanmış SPIR-V başlıkları ve köken kayıtları kaynak arşivinde korunur. Bu açık sınır, tam kaynak arşivinin dosya bütünlüğü denetiminden ayrı tutulur.
