# Lemmylevni 2.0 — Daniel MFG ve ANR durumu

21 Kasım 2026 • İncelenen kaynak revizyonu `0682aaf702b94386e37fbe94720b37cd69c7f7ad`

**Daniel NeuralHub v0.10.0-pre.1 için D3D12 çoklu kare üretimi (MFG) entegrasyonu kaynakta var.** Bu entegrasyon son FSR düzeltmelerinden önce de vardı. Son çalışmada değişen davranış, FSR algılamasının sonradan gelen boş sorgularda korunması, kurulu kancaların özgün işlevlerini çağırabilmesi ve başarısız bir kanca kurulumunun menüde başarı gibi görünmesinin önlenmesidir. Daniel sürümü ve ANR sürümü bu düzeltmeler sırasında değişmedi.

## Daniel yolu kaynakta nasıl bağlı?

Oyun D3D12 kare üretimi istediğinde çekirdek ayrı Daniel sağlayıcısını seçiyor. Başlangıçta host DLL’inin boyutu ve SHA-256 özeti denetleniyor. DLL’in bildirdiği sürümün v0.10.0-pre.1 dosya kimliğiyle ve sunduğu arayüzün beklenen ABI ile eşleşmesi gerekiyor. İçe aktarılmış FG modeli için de dosyanın özeti, veri dizinindeki `index.ini` kaydıyla karşılaştırılıyor. Önceki v0.9.0-pre3 hostu için de ayrı dosya kimliği tanımlı. Böylece hangi sürümün başlatıldığı dosya adından tahmin edilmeden belirlenebiliyor. Arama, özel dizin ayarı yoksa çekirdeğin yanındaki DanielMFG klasörünü ve mevcut NeuralHub kurulumunun kayıtlı yollarını kullanıyor. Standart paket özel hostu veya modeli içermiyor. Bağlantı kurulamazsa Daniel seçimi hata veriyor. [Host sözleşmesi](../../source/OptiScaler/framegen/nvngx/DanielHostContract.h) · [Başlangıç ve model kontrolü](../../source/OptiScaler/framegen/nvngx/DanielRuntime.cpp)

Sağlayıcı, NGX üzerinden kare üretimi özelliğini oluşturma, değerlendirme ve bırakma çağrılarını hosta iletiyor. Kullanılabilir üst sınırı hostun bildirdiği `DLSSG.MultiFrameCountMax` değerinden okuyor. Örneğin 4× isteği, bir kaynak kare için üç ara kare istenmesi demek. CPU testinde sahte hosta 6.000 kaynak kare girişi verildi. Test, 2×–6× isteklerinde ara kare sayısının ve her ara karenin sıra indeksinin doğru iletildiğini, çözünürlük değiştiğinde yeni ölçülerin ve sıfırlama bilgisinin taşındığını denetliyor. [Daniel sağlayıcısı](../../source/OptiScaler/framegen/nvngx/Nvngx_Daniel.cpp) · [Kapasite sorgusu](../../source/OptiScaler/framegen/nvngx/DanielNgxBridge.h) · [Oyun akışı CPU testi](../../source/tests/daniel_game_flow.cpp.in)

**RX 9070 XT’de gerçekten kaç ara karenin ekrana ulaştığı henüz doğrulanmadı.** D3D12 tarafında çekirdek, sunum zincirini oluşturulduğu cihazın doğrudan komut kuyruğuyla eşleştiriyor. Gerçek özel host ve modelle ilk `Present` çağrısında bu eşleşmenin kurulması, görüntünün doğru sunulması, kare zamanlaması ve FPS kazancı oyun üzerinde açık kalan kontroller. Testte sayılan 18.003 `Evaluate` çağrısı, hosta gönderilen istekleri ölçüyor. [Sunum kuyruğu eşleştirmesi](../../source/OptiScaler/framegen/nvngx/DanielSwapchainInterop.cpp) · [Derleme kaydındaki doğrulama durumu](../../source/packaging/v20/build.py)

D3D9 ve D3D11’den D3D12’ye geçen köprülerle mevcut x86 host taşıma yolu kaynakta bağlı. Native Vulkan kare üretimi, 64 bit Vulkan/OpenGL son görüntü sunumu ve 64 bit D3D10’da Daniel üzerinden sunum için hâlâ kod gerekiyor. [Desteklenen yollar](../../source/packaging/v20/OKU.md)

## ANR FG B20

21 Kasım kontrolünde resmi ANR projesinin güncel sürüm bağlantısı, **19 Kasım 2026 saat 12.40.35 UTC** tarihinde yayımlanan `FG-V.B20` sürümüne yönlendi. Projenin paket kaydı B20’ye sabitlenmiş. Pakette kullanılan 30 çalışma dosyası resmi dağıtımla karşılaştırıldı. Bu karşılaştırma dosya kimliğini doğruluyor. Oyun içindeki görüntü kalitesi ve performans ayrı ölçüm gerektiriyor. [Resmi B20 sürümü](https://github.com/apex-compute/ANR/releases/tag/FG-V.B20) · [Paketin sürüm kaydı](../../source/packaging/v20/anr-b20.json)

B20 eklentisinin SHA-256 özeti `750885d982b0e58e815004da698999f3b85f20c84a28c33cc15ae54e555f70ae`.
