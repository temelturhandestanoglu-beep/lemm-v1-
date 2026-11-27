# 1.04 rc2 — araştırma raporunun karşılığı

Girdi: deep-research-report.md; SHA-256 16797c845bde26b62819edfc8bc255f8e145e3057656386bc6f8e16a30be943f. Raporun 1.03 rc1 değerlendirmesi aşağıdaki kaynak değişikliklerine ve açık kabul sınırlarına eşlenmiştir. rc1 tabanındaki rapor karşılıkları aşağıda korunur. Son kullanıcı geri bildirimi üzerine rc2 yalnız Daniel NR kuyruk sürekliliğini ve ilgili kaynak ömrünü değiştirir; XeFG çalışıyor olarak bildirilmiştir. Bu dağıtım 1.04 rc2 adayını oluşturur; fiziksel final kabulü yerine geçmez.

## Öncelik matrisi

| Rapor isteği | Kaynaktaki karşılık | Doğrulama sınırı |
| --- | --- | --- |
| P0 — FSR4 AE çoklu fiziksel kaynak, gerçek queue/Execute/replay geçmişi ve gerçek kare fallback | AE kayıt yuvaları; bir kez private seed; kayda gömülü checkpoint kopyaları; native Execute/nested queue bağımlılıkları; current-color fallback; atlanan SDK güncellemesi sonrası tek history reset | Üretim yöntemleri kontrollü D3D12 sınırında çalıştırılır. Fiziksel oyun/sürücü kabulü ayrı kalır. |
| P0 — borrowed/owned COM audit | Üç factory ve on swapchain creation yolu düzeltildi; allocation/constructor exception sırasında original caller korunur ve kısmi COM/owner kayıtları temizlenir. IFG/provider list/allocator yollarındaki doğru helper korundu. | Gerçek üretim gövdelerinde proxy/native/refcount/failure testleri. Gerçek 50 resize ve DRED burada çalıştırılmadı. |
| P0 — submission tek sahibi | Queue ve sıralı native liste kimliğiyle forwarding dedup; farklı nested gönderim korunur; depth suffix ve temporal sınır bütünleştirildi; iki ayrı kilit yerine ortak gönderim kilidi kullanılır. | Aynı çağrı tek receipt; farklı gerçek çağrı ayrı receipt. Başka modun kapalı hook içi davranışı gözlenmiş sayılmaz. |
| P0/P1 — XeFG/XeLL transactional init | Başarısız/null create yayınlanmaz; acquire sahipliği, required exportlar ve failed destroy retry korunur. | Başlangıç aşamalarına ve refcount'a hata enjeksiyonu; vendor SDK'nın fiziksel iç davranışı değil. |
| P1 — unsafe recording passthrough | Açık query/predication/render pass/bundle koruması; query'yi yapay bölme kaldırıldı. | Retten sonra güvenli kayıt toparlanması; oyun GPU görüntüsü burada ölçülmedi. |
| P1 — retired alias/generation | Final release tombstone, Frame/Present/Claim/Renew/alias kabulünün kapanması; DX11 cleanup kaynak kimliğinin retry boyunca korunması. | Bekleyen GPU kaynakları serbest bırakılmaz. Native sürücü resize/alt-tab/fullscreen kabulü ayrı. |
| P1 — ACO layout ve compiler fallback | Erken push aralığı doğrulaması; desteklenen aynı base FP8 modelinde tek native compiler retry; fatal hata ve unsupported modeller korunur. | Sentetik ELF/SPIR-V ile gerçek parser/kernel/import/cache yolları. ACO/native görüntü toleransı fiziksel olarak ölçülmedi. |
| P1/P2 — bellek ve first-use | Gözlenen kopya/karantina tepe belleği, kaynak yenileme/ret sayaçları; Daniel NR ilk public create/dispatch ayrımı; capture analizinde ayrı özetler. | Toplam adapter VRAM, weight-upload peak'i ve proprietary vendor cache ölçümleri tamamlanmadı. |
| P2 — aygıt eşleşmesi | XeLL init/reuse aynı canonical IUnknown aygıt kimliğini denetler; borrowed farklı aygıt isteği reddedilir. Aynı D3D12 LUID adaylarında yalnız dört candidate-local create hatası retry edilir; geçici no-match kalıcı unsupported sayılmaz. Başarısız aday ACO/RDNA3 global modunu değiştirmez. | Fiziksel multi-adapter/unplug/re-enable kabulü yapılmadı. |
| Fiziksel final | 1.0 / 1.03 / 1.04, üç oyun, iki mod, G01–G13 matrisi; G12 en az 50 gözlenmiş döngü, G13 en az 60 dakika. | Çalıştırılmayan hücre NOT_RUN, ölçülmeyen kapı UNMEASURED; NO_GO değişmez. |

## Uyarlama kararları

OptiScaler'ın XeFG cleanup, proxy ownership, XeLL fake-success ve ReShade-device düzeltmeleri commit bazında karşılaştırıldı. Bazıları mevcut 1.03 kodunda zaten doğruydu; yalnız doğrulanmış eksikler değiştirildi. TheAutomatic'ın duplicate-hook commit'i ASI takeover dallarına özgüdür; yerel ağaçta olmayan isim/heuristic eklenmedi. Yerel forwarding ve gerçekten nested gönderim hataları doğrudan düzeltildi.

Mochizuki adaptive push düzeltmesi mevcut MIT kaynakta zaten vardı. Yeni değişiklik erken aralık doğrulaması ve bütün runtime düzeyinde sınırlandırılmış derleyici retry'dır. Process-wide ACO kapatma, INT4→Quality veya experimental→base model düşürme eklenmedi. Kaynak ve lisans ayrıntıları UPSTREAM-KAYNAKLARI.md içindedir.

## Korunan kullanıcı ayarları

Model/kalite, render çözünürlüğü, pass, Reset Warm-up, Fast, NR/FG seçimleri ve mevcut INI/model yolları korunur. Yeni FG/sharpening/BFI/interleaved/foveated/model özelliği eklenmez. Normal AE akışını testten geçirmek için her kare history reseti yapılmaz. Kuyruk veya aygıt hatasının açık toparlanması normal yumuşatma davranışından ayrı tutulur.

Streamed/lazy model upload koşullu öneridir. Fiziksel peak VRAM, first-use frametime, 60 dakika leak slope ve bit-identical çıktı kanıtı bulunmadan uygulanmadı. NeuralHub'ın kapalı first-Present hazırlığı için fake Present/private RVA/pre-open çağrısı eklenmedi. Public çağrı çevresi ölçülür; vendor içi aşamalar bağımsız gözlenmiş kabul edilmez.

## Kanıtın anlamı

TEST-SONUCLARI.json ve final teslim makbuzu çalıştırılan tam doğrulamayı kaynak/ZIP hash'ine bağlar. Önceki sürümün 44/44 veya 108 işlem sonucu yeni sürüme aktarılmaz. CPU fault testleri gerçek üretim yöntemlerini kontrollü native sınırlarla çalıştırır. Çapraz derleme Windows PE üretimini; PowerShell matrisi dosya/kurucu işlemlerini; yazılım Vulkan kendi test shader'larını doğrular. Bunlardan RX 9070 XT oyun performansı, ekranda gösterilen FG veya fiziksel sürücü/TDR sonucu çıkarılmaz.


26 Kasım 2026 tarihli kullanıcı 1.03 Resynced ve Space Marine logları ayrıca incelendi. Resynced'de gözlenen Dispatch hatası için aynı-thread vendor Execute yeniden giriş regresyonu kalıcı test grubuna eklendi. Bu kayıtlardaki XeFG iç sunum hataları ve tamamlanmamış Mochizuki build'i fiziksel 1.04 başarı sonucu sayılmaz; ayrıntılar KNOWN-LIMITATIONS.md ve teslim raporundadır.
