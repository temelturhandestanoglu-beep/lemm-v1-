# Lemmylevni 2.3.1 — doğrulama sınırları

`2.3.1 final` teslimin sürüm kimliğidir. Gerçek oyunlar ve fiziksel RX 9070 XT üzerinde genel kararlılık, FPS/1% low, tıklamadan ekrana gecikme, HDR/ghosting veya VRAM tasarrufu ölçüldüğü anlamına gelmez. Özel Daniel host/model kabulü açık kalır. Ayrıntılı sonuçlar kaynak revizyonuna bağlı teslim kanıtındadır.

## Test kapsamları

- CPU regresyonları gerçek üretim karar gövdelerini ve kontrollü API/SDK karşılıklarını çalıştırır. Bir fence modeli gerçek GPU tamamlanmasının yerine geçmez. ASan/UBSan sonuçlarında ortamın izin vermediği LeakSanitizer taraması ayrıca belirtilir; modelle sayılan kaynak sahipliği sistem çapında kaçak taraması değildir.
- Yazılım Vulkan shader dispatch/readback'i belirli üretim shader'larının çıktısını denetler. Bütün oyun sunum zincirinin maliyetini veya fiziksel AMD sürücü davranışını ölçmez.
- Windows WARP testleri native D3D12 kuyruk/fence ve derinlik formatlarını kullanır. Readback'ler bağımsız çözücüyle denetlenir. Çıkarılmış gerçek hook callback'lerinin Detours ile çalışması, tam ürün DLL'sinin bir oyuna yüklenip bütün başlatma/kapanış yollarının sınanmasıyla eşdeğer değildir.
- Testlerde görünmeyen oyun sürücüsü katmanları, bölünmüş üretici/devam listeleri, bütün COM wrapper çeşitleri ve adres yeniden kullanımı için evrensel kabul iddiası yoktur. Test kapsamı dışında kalan yollar hata sonucunu olumlu sunuma çevirmemelidir.
- Derleme, API başarı dönüşü, kuyruğa gönderme, GPU tamamlanması ve ekranda görünme farklı olaylardır. Durum sayfası kanıtı bulunmayan aşamayı başarı saymaz.

## Kaynak korumasının görünür etkileri

- NR kapalıyken on saniye geçmesi, GPU işi bitmemişse belleğin bırakıldığı anlamına gelmez. Kuyruk/liste sahibi veya tamamlanma kanıtı belirsizse oturum kaynakları korunur. F5 ve FG sahipleri yalnız NR kapandı diye bırakılmaz.
- Başarısız tamamlanma kanıtı, izlenemeyen komut listesi veya izleme sınırını aşan D3D12 kuyrukları ilgili NR oturumunu karantinada tutabilir. Aynı arka uçta güvenle yeni oturum açılamıyorsa oyunu yeniden başlatmak gerekir. Sağlıklı bir model hazırlığının Busy sonucu aynı durum değildir.
- Metadata hatasından sonra eski liste, kendi başarılı sıfırlaması gözlenene kadar güvenilir sayılmaz. Yeni kayıt kuşağındaki düzgün listeler toparlanabilir. Bu süre içinde güncel derinlik bulunmayabilir.
- Derinlik yönü öğrenme eşiği korunur. Yeni kaynak veya yeniden açılma sırasında eski görüntü/istatistik güncelmiş gibi kullanılmaz.
- Deneysel OpenGL/Vulkan çocuk sunumunda kopya, XeFG/XeLL kapatma veya ortak kılavuz tüketimi güvenle emekli edilemiyorsa ilgili kaynaklar tutulur. Aynı üreticiyi kullanan NR/kılavuz yolu da engellenebilir. Süreçte tek Vulkan çocuk köprüsü bulunduğundan karantina yeni swapchain/cihaz için de yeniden bağlanmayı önleyebilir. Bağımsız asıl oyun sunumu ayrı bir yoldur.
- Native ANR Vulkan kontrol/kapatma reddi güvenle çözülemiyorsa gerçek sunum yapılmış gibi başarı verilmez. Oyunun bu hataya tepkisi oyun kabulü gerektirir.

## Sunum ve sağlayıcı sınırları

- DO_NOT_WAIT isteğinde isteğe bağlı DXGI menü aşaması atlanır. Bütün sunumları bu bayrakla yapan oyunlarda ilgili menü çizilmeyebilir; INI ayarları kullanılabilir. Bu değişiklik bütün NR, köprü, ekran görüntüsü veya sürücü beklemelerini kaldırmaz.
- FSRFG'nin geç mutex yolu ve DX11→DX12 dış köprüsünün hazırlık/kopya beklemeleri ayrı kalır. Seçili Present testlerinden bütün uygulama için beklememe garantisi çıkarılmaz.
- Daniel'in özel hostunda native WAS_STILL_DRAWING sonrasındaki bekleyen kare ve tekrar hazırlama davranışı fiziksel kabul gerektirir. Aynı kaynağa kanıtsız tekrar SDK dispatch eklenmez. Daniel/Reflex kapanış reddi kaynakları koruyarak yeniden denenir.
- XeSS yalnız aynı çağrıda gerçekten verilen, uygun cihaz/format/boyutlu kılavuzları kullanır. Oyunun sağlamadığı gerçek motion/depth üretilmiş sayılmaz. Birden çok fiziksel GPU'nun eşzamanlı kabulü yapılmamıştır.
- MFG Unlocker 1.7.2'nin deneysel NVIDIA standalone XeMFG yolu ve yeni host-provider entegrasyonları AMD için etkin ve doğrulanmış özellik olarak sunulmaz. DLL export uyumu oyun kabulünün yerine geçmez.
- Agility dosya denetimi, mevcut DLL'nin bütün sürücü/Windows birleşimlerinde çalışacağını kanıtlamaz. Vulkan overlay hata kontrolleri de kaybolan cihazı yeniden yaratmaz; kayıp gerçek sonuç olarak iletilir.

## Dağıtım ve tarihçe

Daniel hostu ve özel model otomatik kurulmaz. Kullanıcının dosyaları korunur; değiştirilmemiş NeuralHub 0.10.0-pre.1 arşivi isteğe bağlı ektir. İki eski tanı shader'ının özgün GLSL dosyaları ve özgün özel 2.1 ağacının son bölümü erişilebilir değildir; doğrulanmış kurtarma tabanı ve bilinen shader başlıkları kaynak arşivinde korunur. Bu tarihsel sınırlar `SOURCE-RECOVERY.md` içinde kayıtlıdır.

## Dar hata düzeltmelerinin sınırı

Vulkan overlay, başarısız idle sonucunda kullanılma ihtimali olan kaynakları korur. Mevcut çekirdekte genel bir Vulkan device-destruction bildirimi yoktur; oyunun cihazı dışarıdan yok edip sonra eski handle üzerinden overlay temizliği istemesi bu düzeltmeyle kapsanmış sayılmaz. Yeni swapchain, eski kaynaklar korunurken yanlışlıkla hazır olarak yayımlanmaz.

Native barrier tekrar koruması aynı aktif dizi adresi ve eleman sayısıyla gözlenen iletim zincirini kapsar. Diziyi yeniden oluşturan veya isteği bağımsız komut listelerine çatallayan her üçüncü taraf wrapper için genel kabul iddiası yoktur.
