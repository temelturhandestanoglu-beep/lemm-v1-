# Alpha11'den seçilen 2.3.6 düzeltmeleri

Tarih: 24 Kasım 2026. Taban kaynak: `95356098ea943304d35ffa440c8f32922788dfd9`.
Bu kayıt geliştirme kaynağı içindir; yeni kurulabilir sürüm veya oyun kabulü değildir.

Sonraki kullanıcı talebi bu iki düzeltmeyi eski oyun FSR kararlılığıyla birlikte
2.3.7 tam paket kapsamına aldı. Güncel kapsam ve doğrulama
`../2.3.7/2.3.7-YENILIKLER.md` ve `../2.3.7/OLCUM.md` içindedir.

## Eklenen davranışlar

### Sahip olunan FG komut nesnelerinin ömrü

`IFGFeature::CheckForRealObject` native nesneyi ödünç verir: başarılı
`QueryInterface` referansını kendisi geri bırakır. Önceki oluşturma yolları,
sahip oldukları Streamline proxy işaretçisini bu ödünç işaretçiyle değiştiriyor,
proxy referansını kaybediyordu. Yeni `ReplaceWithRealObject` önce native nesneyi
`AddRef` ile tutar, sonra sahip olunan proxy'yi `Release` eder ve işaretçiyi
değiştirir. Sıra, proxy native nesnenin tek sahibi olduğunda da nesneyi korur.

Uyarlama yalnız 16 allocator/command-list oluşturma noktasına uygulanır:
ortak copy yolu, DLSSG, FSRFG ve XeFG. Ödünç factory/queue girdilerine
uygulanmaz. Native nesne ve başarısız sorgu davranışı korunur.

Kaynak: [OptiScaler 6b4933f](https://github.com/optiscaler/OptiScaler/commit/6b4933f940d9a3330fcd6b9d208c6563f1e0e2f9).

### Vulkan FG görüntü listesinde gerçek sayı

FG'nin sahip olduğu swapchain dışarıdan görüntü listesiyle sorgulandığında,
önce mevcut görüntü sayısı öğrenilir. Başarılı sorguda çağıranın kapasitesi
bu sayıdan büyükse dolum çağrısı gerçek sayıyla yapılır. Böylece bazı
Streamline/FFX yollarının boş ya da yazılmamış kuyruk elemanlarını geçerli
görüntü gibi kaydettirmesi önlenir.

Bu değişiklik `hkvkGetSwapchainImagesKHR` içindedir; swapchain oluştururken
istenen `minImageCount` ile ilgili değildir. Küçük kapasite,
`VK_INCOMPLETE`, başarısız sorgu, count-only çağrı ve native yönlendirme
sözleşmeleri korunur.

Kaynak: [OptiScaler eead1e7](https://github.com/optiscaler/OptiScaler/commit/eead1e72dfe9213545275a1b84caeaa0bfb2d114).

## Alpha11'in diğer değişiklikleri için karar

[Alpha11](https://github.com/TheAutomatic/dlss-5-amd-project/releases/tag/v2.1.0-alpha11)
Windows paketi Mochizuki `0.0.9m9`, OpenRR `0.1.7plus3` ve OptiScaler
`nightly-20261123` / `b7b07d2d` içerir. Bunlar tek bir yeni NR motoru değildir.
Tüm paketi değiştirmek özel NR/FG yollarımızla eşdeğer bir işlem olmaz.

| Değişiklik | Bu çalışmadaki karar ve nedeni |
|---|---|
| XeFG/XeLL hata korumaları | İlgili korumaların önemli bölümü taban kaynakta zaten var. Yeni özellik sayılmadı. |
| Mochi FP8 ACO push-layout | Ayrı uyarlama adayı. Windows özel runtime ile ACO register/push sabitlerinin birlikte eşleşmesi gerekiyor. |
| Mochi Vulkan pipeline robustness | Ayrı uyarlama adayı. Fiziksel destek ile mantıksal cihazda gerçekten etkinleştirilen özellik ayrılmalı. |
| D3D12 ağırlıklarının parçalı yüklenmesi | Yeni queue/fence ve hata sonrası kaynak ömrü denetlenmeden alınmadı. |
| D3D11→D3D12 Present katmanlarının yerinde çalışması | Özel F5/final-image/HUD yollarıyla doğrudan eşleşmiyor; bu değişikliğe dahil edilmedi. |
| OpenRR wrapper/root-signature düzeltmeleri | Bu çalışma OpenRR motoru eklemiyor veya değiştirmiyor. |
| AMD Windows DXVK/DX11 düzeltmeleri | Loader, factory ve ikili kütüphane değişikliklerini birlikte gerektiriyor; iki dar düzeltmeye karıştırılmadı. |
| Crisp-D10 varsayılan keskinleştirme | Kullanıcının görünüm ve kalite seçimini değiştirmemek için alınmadı. |

## Doğrulama kapsamı

İki regresyon çalıştırıcısı gerçek üretim fonksiyonlarının gövdelerini derler;
COM/Vulkan dış sınırları sayılabilir CPU test nesneleriyle sağlanır.
ASan/UBSan kullanılır. Ortamın ptrace kısıtı nedeniyle LSan kapalıdır;
COM testleri kaynak ömrünü ve referans sayılarını açıkça denetler.

- COM: dört oluşturma yolu; proxy, native, aynı nesne ve başarısız QI;
  gerçek temizleme ve yeniden oluşturma gövdeleri.
- Vulkan: 17 senaryo; fazla/eşit/küçük kapasite, sıfır görüntü, sorgu ve
  dolum hataları, null/count-only girdileri, native yönlendirme ve sentinel.
- Eski kaynakta COM proxy senaryoları ve Vulkan'ın üç fazla/sıfır görüntü
  senaryosu başarısız olur. Sonraki çalıştırmalar aynı kontrolleri kullanır.

Birleşik CPU workflow, temiz Windows x64 çekirdek derlemesi ve bağımsız
incelemenin kesin sonuçları kaynak dondurulduktan sonra bu kayda eklenecektir.

## Sınırlar

Bu iki değişiklik görsel işleme maliyetini ölçmez; F5 FPS sorununun,
XeFG–AntiLag2 frame-role uyumsuzluğunun veya Daniel NR model çıkarımının
çözüldüğüne kanıt değildir. Yeni fiziksel RX 9070 XT/oyun çalıştırması yoktur.
Mevcut mühürlü 2.3.6 kullanıcı ZIP'i bu çalışma tarafından değiştirilmez.
