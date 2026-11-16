# Daniel D2: görüntü kaybı düzeltmesi

## Kanıt ve sınır

Taban commit: `fc2bf1b9bf5bfb6fa4f29a0b649d706d27a749b0` (1.6.4 D1-preview).
Kullanıcının 16 Kasım 2026 tarihli gerçek oyun günlükleri ve minidump'ı iki ayrı arıza gösteriyor:

1. 11:12:17 yerel oturum, x64 host PID21680: pinned NeuralHub pre3'ün 64×64 composition probe çağrısı `D3D12Core+0x240CFD` içinde NULL+0x19C okumasıyla çöküyor. Opti PDB kimliği D1 DLL ile eşleşiyor. Native queue/factory argümanları geçerli nesneler; henüz oyun karesi aktarılmamış. Kök OS/driver tetikleyicisi kanıtlanmış değil.
2. 11:09 yerel oturum: Daniel NGX Init ve Create başarılı, Evaluate sürekli `0xBAD00002`. Exact pre3 Evaluate kodunda bu sonuç compute runtime açık değil dalından geliyor. `Present(S_OK)` ve SDK group=2/Ready sonuçları buna rağmen kaydediliyor. Bu sayaçlar çalışan Daniel çıktısı kanıtı değil.

Composition probe `FLIP_DISCARD` kullanıyor. Microsoft `CreateSwapChainForComposition` sözleşmesi `FLIP_SEQUENTIAL` gerektiriyor. Host, boş composition sonucu geldiğinde kendi HWND probe yolunu zaten uyguluyor; crash yüzünden bu yola ulaşamıyor. Uyum koruması private RVA çağırmadan veya vendor binary değiştirmeden bu mevcut hata yolunu kullanır.

Kaynakta ayrıca native swapchain ile Opti/Streamline wrapper IUnknown kimliğinin ayrılması veya original factory trampoline'ının sonradan takılan host kancasını atlaması mümkün. Pre3 queue çözümleyicisi kendi map'i başarısız olduğunda `GetDevice(IID_ID3D12CommandQueue)` kullanıyor. Bu istek için gerçek native creation queue'sunu taşıyan açık COM bağlantısı eklenir; global `currentCommandQueue` kullanılmaz.

## Uygulama

- Yalnız pinned hosttan gelen, dump'taki exact composition descriptor ve DIRECT queue probe'unu `DXGI_ERROR_INVALID_CALL` + NULL output ile reddet. Diğer çağrılar aynen original trampoline'a gider.
- Native factory dönüşü sarmalanmadan önce native swapchain ile onun creation queue'sunu bağla. DIRECT queue ve aynı device kimliğini doğrula; COM sahipliğini swapchain'in private data ömrüne bağla. Yalnız exact hostun queue IID isteği bu bağlantıyı kullanır. Diğer GetDevice çağrıları original üzerinden yürür. Explicit queue ile başarılı ResizeBuffers1 eski bağı geçersizleştirir.
- GetDevice ve ResizeBuffers1 uçlarını desteklenen COM aliaslarının gerçek vtable girişlerinde pointer CAS ile kur. Süreç threadlerini askıya alma; yayımlanmış thunk/original kaydını tekrar kullanma. Yarım kurulum, koruma hatası veya başka bir hook ile yarış yeni ilişki yayımlamamalı. Başlatma sonrası bekleyen menü seçimi yerine etkin sağlayıcı kimliğini kullan.
- Gerçek native Daniel Evaluate hatasını atomik ve kalıcı olarak bildir. Provider kilidi veya native Evaluate callback'i içinden Streamline seçenekleri çağırma. Sunum sınırında eOff + kaynakları koruma uygula. Başarısız eOff sonrasında güvenli olmayan FG sunumuna devam etme. Seçim Daniel kalır; ANR/XeFG'ye motor geçişi yok.
- İç native Present/Present1 sınırında yalnız güvenlik durumunu oku; yeniden SDK kapatma çağrısı yapma. Sahiplik doğrulaması, ortak DeferredRelease, paired queue bildirimi ve referans bırakma korunmalı. Kasıtlı erteleme native Present hatası gibi kaydedilmemeli.
- Başarılı native Evaluate görülmeden veya hata sonrasında SDK FG FPS/Ready sonucunu yayımlama. Yerel aktiflik ve FPS limiter durumu üretimin kapalı olduğunu yansıtsın.
- Durum geçişleri ile özel host günlük yolunu standart Opti günlüğüne yaz.

## Doğrulama ve teslim

Gerçek üretim gövdelerinde önce başarısız, sonra geçen CPU regresyonları; COM ref ömrü, yanlış device/queue, foreign caller/IID, hook kurulum hataları, resize, kalıcı Evaluate hatası, eOff reddi ve ANR/native kontrol yolları. Ardından Windows SDK hedefli tam core DLL derlemesi ve ilgili mevcut regresyonlar.

Teslim, mevcut D1 kurulumu için core düzeltmesi olacak. Windows oyun/GPU yürütülmediği sürece D2 kararlı veya oyun içinde doğrulanmış olarak adlandırılmayacak. Kaynak görüntünün korunması ile gerçek interpolated Daniel çıktısının başarıyla üretilmesi ayrı kabul ölçütleridir. Compute açılmasının başarısız kalması halinde ayrım için modun `DanielMFG/daniel-mfg.log` dosyası gerekir.

Referans: https://learn.microsoft.com/en-us/windows/win32/api/dxgi1_2/nf-dxgi1_2-idxgifactory2-createswapchainforcomposition
