# İncelenen mevcut sınırlar

Bu kayıt, kurtarılan iki Present düzeltmesinin kapsamını açık tutar. Aşağıdaki yollar 0682aaf tabanında da vardır; kurtarma yaması bunları değiştirmez.

- FSRFG etkin ve duraklatılmamışken FGUseMutexForSwapchain açıksa, FG_Hooks.cpp içindeki geç FG mutex yolu blocking lock kullanır. XeFG/DLSSG için sınanan erken kabul yolu FSRFG için genel bir beklememe garantisi oluşturmaz.
- LocalPresent içinden çağrılan menü çizimi global overlay kilidi ve D3D12 allocator fence beklemesi içerebilir. Kurtarılan değişiklik bu isteğe bağlı menü işini yeniden tasarlamaz.
- DX11–DX12 köprüsünün daha dış Present katmanında CPU/GPU hazırlık ve kopya bekleme yolları bulunur. LocalPresent resize try_lock düzeltmesi bu dış katmanın bütün beklemelerini kapsamaz.
- LocalPresent'in fg_output_present bitiş bildirimi, başarısız native Present sonucunda da çağrılır. İlgili XeFG/FSR gecikme sayaçları ekranda gösterilen kare sayısının bağımsız kanıtı sayılmaz. Wrapper _frameCounter ise ayrıca native çağrı denemesi sayacıdır.

86 vaka; gerçek wrapper girişleri, seçili üretim gövdeleri, resize kabulü, Reflex/FPS beklemeleri, Present1 parametreleri, HRESULT ve sahiplik sınırlarını kontrollü CPU ortamında çalıştırır. Tam oyun, tam grafik hazırlığı, bütün kilitler ve sağlayıcıların gerçek GPU çalışması bu testin kapsamı değildir.

Pending-GPU probe'unun exporter/oracle testleri yalnız kaynak çıkarma ve doğrulayıcı sözleşmesini kanıtlar. Probe çalıştırılmadan native Windows/WARP sonucu doğmaz. Fiziksel RX 9070 XT, özel Daniel host/model, gerçek oyun FPS/latency ve görüntü kalitesi kabulü bu teslimde doğrulanmaz.
