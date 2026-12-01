# B4 inceleme kararı

**Şartname uyumu:** B4’te açıkça istenen kilit, COM sahipliği, boş çıktı ve özyineleme koşulları karşılanıyor. **Kod kalitesi:** Needs fixes. **Critical 0 · Important 1 · Minor 0.** Aday `feba4a66a7925f72db4db51706102f0e9ca4d22f`, taban `13bd5b5e533f5710b3be05d6bdaff1a4c04a1ac7`, bildirilen aday ağacı `98a91b1f0b2c5b5b254a890ee2a702feaec256e2`.

## Karşılanan koşullar

- `OptiScaler/misc/IdentifyGpu.h:98` public, paylaşılan `std::recursive_mutex` bildiriyor. `OptiScaler/misc/IdentifyGpu.cpp:431` kilidi yerel cihazdan önce alıyor. Yerel cihaz :432’de bildiriliyor, native çağrı :433’te yapılıyor. :534’te AMD factory referansı bırakılıyor, iç kapsamlarda COM akıllı işaretçileri kapanıyor. :606’da yerel cihazın yıkıcısı kilidin yıkıcısından önce çalışıyor. Cache güncellemesi :610’da farklı kilitle başlıyor. Üretim farkı herhangi bir COM referansı edinme veya bırakma işlemi eklemiyor.
- `OptiScaler/hooks/D3D12_Hooks.cpp:2244`, :2255, :2422 ve :2433 aynı mutex’i Daniel’in iki girişi, OpenGL girişi ve mevcut global bayrak üzerinden gelen factory girişi için dolu çıktı koşuluyla alıyor. :2321 ve :2489 normal API ve factory yollarının Intel ve diğer üretici dallarını kapsıyor. :2307 ve :2480’deki normal boş çıktı dönüşleri korunuyor. Normal kilitler :2336 ve :2503’teki sonuç loglarından önce bitiyor. Değişiklik listesinde MIT runtime, Daniel ikilisi ve B3 kodu yok. Yeni HostProgress veya GuideProgress çağrısı yok.
- `tests/test_d3d12_probe_serialization.py:45` üretim probunu ve iki hook’un tam gövdelerini alıyor. `tests/d3d12_probe_serialization.cpp.in:150` gerçek mutex’te yalnız teşhis amaçlı `try_lock` yapıyor, yerel teşhis kilidi hook çağrılmadan önce bırakılıyor. :352 son sahipli cihaz referansının bırakılmasını, :442 native oyun çağrısına gerçekten girildiğini ölçüyor. :488’de API → factory aynı iş parçacığında çalışıyor. :549 ve :560 olay sırasını, :571 native çağrı sayılarını, :578 HRESULT ve çıktı cihazını, :582 son referansları ayrı doğruluyor. :556 başka bir iş parçacığından post-create sırasında kilidin boşaldığını kontrol ediyor.
- `docs/superpowers/evidence/2026-12-01-116/B4/targeted.json:145` aday için 17 geçen ve 0 kalan, :366 sabit 1.1.5 için 6 geçen ve 11 beklenen hata kaydediyor. Altı boş çıktı yolu prob ilerlemeden native çağrıya ulaşıyor. Aynı dosyada :8 DRED 3/3, :28 sahiplik 7/7. Üretim farkı yalnız OptiScaler’ın üç dosyasını değiştiriyor. Normal kontrol grupları incelemede yeniden çalıştırılmadı.

## Important 1 — Probe mutex'ini bekleyen iş parçacığı oyunun Vulkan sınıflandırmasını değiştiriyor

`OptiScaler/misc/IdentifyGpu.cpp:430` süreç geneli `vulkanSkipHooks` bayrağını :431’deki kilidi beklemeden önce açıyor. Ters yıkım sırasında kilit, bayrak geri yüklenmeden önce de açılıyor. Bayrağın süreç kapsamı `OptiScaler/State.h:406` ve :665’te, `creatingD3DDevice` bayrağının iş parçacığı kapsamı :403’te görülebiliyor. Normal AMD factory yolu `OptiScaler/hooks/D3D12_Hooks.cpp:2498` üzerinde oyun iş parçacığında `creatingD3DDevice` kapsamını açıyor. Oyun önce kilidi aldığında prob kendi native çağrısına girmeden bekliyor. Bu sırada oyunun native çağrısında `OptiScaler/hooks/Vulkan_Hooks.cpp:507` iki bayrağı birden doğru görüyor. Bu koşulu kullanan :617 ve :723, Vulkan instance veya cihaz isteğini oyuna yönelik işlemleri atlayarak özgün fonksiyona geçiriyor.

**Tabandaki davranıştan farkı.** Süreç geneli bayrak 1.1.5’te de vardı. B4, oyun kilidi elinde tutarken bekleyen probun bu bayrağı açık tuttuğu süreyi oyun çağrısının kalan ömrüne bağlıyor. Aynı deneme sırasında 1.1.5 probu oyun native çağrısı dönmeden tamamlayıp bayrağı geri yükledi. Aday bu sırada probun ilerlemesini kilitle engelledi ve oyun iş parçacığındaki gerçek Vulkan koşulu 0’dan 1’e geçti. 1.1.5 sonucundan geçmişte her olası sıranın güvenli olduğu çıkarılamaz.

**Odaklı deney.** Komutlar `/workspace/scratch/fd8a2e7ada80/work116/b4` altında `python3 -B reverse-review.py red` ve `python3 -B reverse-review.py green`. `reverse-review.py:11` mevcut sabit RED ve aday GREEN birimlerini, :14 gerçek Vulkan koşulunu alıyor. :20 prob kilidi sınırına yalnız olay bildirimi ekliyor. :28 oyun native çağrısının içinde aynı koşulu iki kez okuyor. :49 önce oyunu, :59 sonra probu başlatıyor. :65 oyunun native çağrısını açık tutup proba tamamlanma fırsatı veriyor. Gerçek üretim kilidi, RAII kapsamları ve hook gövdeleri korunuyor. İş parçacıkları koşul değişkenleriyle haberleşiyor.

| Kaynak | Derleme / deney çıkışı | Oyun başlangıcında foreign | Oyun native çağrısı dönmeden foreign | Oyun native çağrısı sırasında prob tamamlandı | Oyun mutex’i tutuyor | Native factory / prob |
|---|---|---:|---:|---:|---:|---:|
| Sabit 1.1.5 | 0 / 0 | 0 | 0 | 1 | 0 | 1 / 1 |
| B4 adayı | 0 / 1 | 0 | 1 | 0 | 1 | 1 / 1 |

Ham çıktılar `reverse-review-red.log:1` ve `reverse-review-green.log:1`. İlk deney hazırlığında kullanılmayan API hook’u derleyici tarafından reddedildi. Sonraki hazırlıkta varsayılan LeakSanitizer bu ortamın ptrace kısıtına takıldı. Tablodaki iki koşu aynı son betiği, kabul fixture’ındaki ASan/UBSan ayarlarını ve `ASAN_OPTIONS=detect_leaks=0` değerini kullandı. Deney CPU üzerinde üretim sınıflandırma koşulunu çalıştırdı. Gerçek Vulkan sürücüsü, Windows ve oyun çalıştırılmadı.

**Düzeltme.** `OptiScaler/misc/IdentifyGpu.cpp:431` kilit bildirimini :429’daki yerel RAII nesnelerinden önceye taşı. Bu sıra, prob kilidi aldıktan sonra Vulkan bayrağını açar ve kilidi bırakmadan önce eski değeri geri yükler. Oyun önce native çağrıya girdiğinde prob beklesin ve oyunun `IsForeignCreate()` değeri 0 kalsın. Bu ters sırayı regresyon koşullarına ekle. Mevcut 17 senaryo `tests/d3d12_probe_serialization.cpp.in:534` ve :541’de daima önce probu başlatıyor.

## Doğrulama kapsamı

Farkta prob işlevi ve hooklar ortada kesildiği için kaynakta yalnız cihazın gerçek kapanışını, cache kilidinin başlangıcını ve iki hook’un null/post-create sınırlarını okudum. Yeni kilidin mevcut bayrak ömrüyle ilişkisi için `State.h:403`, :406, :665 ve iki Vulkan çıkışını kontrol ettim. Eski `_creatingD3D12Device` globalinin atomik olmayan üretim erişimleri `D3D12_Hooks.cpp:93`, :2311 ve :2430’da görülüyor. B4 testi `tests/d3d12_probe_serialization.cpp.in:529` ile erken dalı önceden kurulmuş bayrak üzerinden sınar. Bu dalın native çağrısı aynı mutex’e giriyor. Test genel bayrak yarışlarının giderildiğine ilişkin kanıt vermiyor.

Kanonik 53 grup, uzak commit/yama geri okuması ve fiziksel ortam bu görev incelemesinin dışında. Aday kaynağı, index ve ref’ler değiştirilmedi.
