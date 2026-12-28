# XeFG sahne değişimi duyarlılığı

**Karar** — Ayarı yalnız deneyde sınadık. Ürün, menü, INI, Sade 2.00 ve gecikme tercihleri değişmedi.

## Mevcut davranış

Çalışma dalındaki [XeFGProxy](../../OptiScaler/proxies/XeFG_Proxy.h) DLL simgesini arıyor. [XeFG_Dx12](../../OptiScaler/framegen/xefg/XeFG_Dx12.cpp) bu işlevi çağırmıyor. [Oyun girişini taklit eden tablo](../../OptiScaler/inputs/FG/XeFG_Inputs_Dx12.h) çağrıya yalnızca başarı döndürüyor. Bu yoldan gelen eşik çıkışa aktarılmıyor. [OpenNR 4865ca7](https://github.com/MatheusFerreiraS/OpenNR-OptiScaler/blob/4865ca776168f9d9ecab3a7151ba009a911f0a85/OptiScaler/proxies/XeFG_Proxy.h) da simgeyi alıyor.

Dalın sabitlediği [Intel SDK başlığı](https://github.com/intel/xess/blob/8fe81bdbbaf00b3c1b733fd0d830c333dc84e6f0/inc/xess_fg/xefg_swapchain.h#L434-L446) `xefgSwapChainSetSceneChangeThreshold(handle, float)` için **0,0–1,0** aralığını ve **0,7** varsayılanını belgeliyor. Değer arttıkça algoritma sahne değişimini daha kolay algılıyor ve ara kare üretimini daha sık atlayabiliyor. Sıfır en düşük duyarlılığı seçiyor. Özelliği kapattığına dair belge yok. Farklı DLL sürümlerinde etkin varsayılanı okuyacak bir API bu başlıkta yok.

Yüksek duyarlılık kesme anında iki farklı görüntünün karışmasını azaltabilir. Hızlı dönüş veya parlama sırasında yanlış algılama, akıcılık kaybı ve sunum aralıklarında dalgalanma riski var. Düşük duyarlılık gerçek kesmeleri kaçırabilir. [Intel kılavuzu](https://github.com/intel/xess/blob/8fe81bdbbaf00b3c1b733fd0d830c333dc84e6f0/doc/xess_fg_developer_guide_english.md#L883-L893) kesme ve ışınlanmada açık `resetHistory` bildirimi öneriyor. Eşik bu sinyalin yerini almıyor. XeLL, çarpan, uyku ve FPS sınırı ayrı kalmalı. Uçtan uca gecikmeye etkisi ölçülmedi.

## Yalıtılmış CPU deneyi

`python -IB tests/lab222/xefg_scene.py` sabitlenmiş SDK başlığını, gerçek vekil erişimini, iki oluşturma yolunun ortak bölümünü, çarpan oturumu ve geçmiş sıfırlama kodunu geçici dizinde derler. DLL yerine çağrı kaydedici kullanır. Başlığın satır sonları LF olarak normalleştirildikten sonra SHA-256 değeri doğrulanır. Linux üzerinde GCC ile geçti.

- Yeni zincirde seçim yokken, yalnız XeLL zorlanırken, simge eksikken, geçersiz bağlamda veya sınır dışı, sonsuz ve NaN değerlerde çağrı sayısı sıfır.
- 0,0 / 0,5 / 0,7 / 0,9 / 1,0 değerleri yeni zincir başına bir kez iletildi. Aynı adresin yeniden kullanımı sınandı. İki hata dönüşünde ayar uygulanmış sayılmadı ve tekrar denenmedi. 7.168 karede geçmiş ve çarpan durumu denetlendi.
- Önerilen uygulama noktası iki başarılı D3D12 zincir oluşturma yolunda `BeginCountSession` sonrası. Yalnız gerçek XeFG çıkışında, sabit ve dinamik modlarda açık seçimle denenebilir. Geçici yetenek sorgusu, OpenFG ve diğer sağlayıcılar kapsam dışı. Otomatiğe dönüş yeni zincirde çağrısız olmalı. Mevcut zincirde çağrıyı kesmek önceki değeri geri almaz.

Bu deney Intel algoritmasını çalıştırmadı. Kabul öncesi aynı sahnede otomatik, 0,5 ve 0,9 ile kesme, ışınlanma, hızlı dönüş, parlama ve sabit kamera karşılaştırılmalı. Sabit 2×, 3× ve dinamik modda yanlış atlama, kesme sonrası iki karede iz, sunum aralıkları ve giriş gecikmesi ayrı ölçülmeli. SDK'nın `framesPresented` sayısı tek başına kesmenin nedeni veya ekranda görülen kare sayısı için kanıt sağlamaz.
