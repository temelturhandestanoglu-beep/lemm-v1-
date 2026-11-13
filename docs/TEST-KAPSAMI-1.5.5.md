# 1.5.5 test kapsamı ve açık kabul koşulları

Öncelik: stabilite ve mevcut davranışın korunması. XeMFG ve ANR ayrı,
birbirine alternatif FG çıkışlarıdır; aynı kareye üst üste uygulanmaz.
Mevcut kurulumun otomatik yükseltilmesi kullanıcı ayarlarını korumalıdır.

Bu belge sonuç yerine geçmez. Aynı commit için `release-tests.json`, derleme
raporları ve `windows-installer-155` çıktısı birlikte okunmalıdır. Kaynak kodun
değişmemiş olması tek başına oyunda regresyon bulunmadığını kanıtlamaz.

| Alan | Otomatik kontrol | Fiziksel doğrulama |
|---|---|---|
| XeMFG | Başlatma/kapatma hataları, toparlanma, proxy uygunluğu, kare kabulü, kuyruk/sahiplik, Present/Present1; kilit hatasını bilerek üreten negatif kontroller | Eski ve yeni oyunlarda aç/kapat/yeniden aç, çözünürlük ve kuyruk değişimi, uzun oturum |
| ANR | Sağlayıcı export/handle ömrü, seçim ve ayar roundtrip; OptiScaler, yerel FSR ve DLSS girdileri | RX 9070 XT üzerinde gerçek kare üretimi, gecikme ve görüntü |
| Yerel FSR FG | 3.0 adapterı ve 3.1/4 ortak DirectX 12 API; reset, kamera, ölçek, sürüm zinciri, aktif/eski/yabancı context yönlendirmesi | Her desteklenen oyun/SDK sürümünde gerçek render verisi |
| NR | Kare kabulü, eski/yeni Info ABI, gerçek runtime tamamlanma kimliği, reset nedenleri, Fast/HUD/profil sözleşmeleri, kayıt/replay kimliği | Hasar, sis, patlama, yükleme ve menü geçişlerinde NR devamlılığı |
| Derinlik | Güncel guide/grid/state/ters-Z seçimi, depth-stencil dönüşüm kararı, bounded kaynak ömrü ve submit/reset/fence sahipliği | Oyun kaynağının gerçekten güncel içeriği, sürücü/GPU üzerinde kaynak geçerliliği |
| Eski oyun FSR | Mevcut policy/native guard/adapter ve SDK context/dispatch testleri; bağımlılık yokken güvenli davranış | Oyuna özgü iç render ölçeği, gerçek depth/motion ve görüntü kalitesi |
| Eski oyun köprüsü | x86 biçim/wire sözleşmesi; köprü kaynaklarında değişiklik denetimi | DX9/DX10/DX11 oyun → x64 host → D3D12 yolu |
| Paket | Aynı commit ve DLL hashleri, arşiv bütünlüğü, eksik/bozuk payload reddi, gerçek PowerShell kurulum/yükseltme/geri alma | Kullanıcının gerçek oyun klasörü ve Windows ortamı |
| Windows bağımlılıkları | ANR ve Streamline'ın sekiz vendor DLL'sinde gerçek LoadLibrary/export kontrolü; VC++ kurucu yolu | Sağlayıcı Init/Evaluate ve gerçek GPU desteği |
| Performans/görüntü | Sabit kayıt/model/ayar kimliği, AB/BA, kullanıcı tanımlı HUD/ten ROI ve Interleaved karşılaştırma aracının testleri | Gerçek eski modelle aynı kayıt üzerinde ölçüm ve görsel kabul |

CPU testlerindeki grafik API sınırları test doubles kullanır. SwiftShader ile
yapılan sentetik Vulkan zamanlama kontrolü fiziksel GPU/model çıkarımı değildir.
Windows DLL yükleme testi, sağlayıcının FG özelliğini başlatmaz. Derleme başarısı
oyun başarısı olarak yazılamaz. LeakSanitizer bu test ortamında kapalıdır;
ASan/UBSan kontrollerinin bunu da kapsadığı iddia edilmez.

Yerel Vulkan FSR FG giriş adapteri eklenmedi. Eski oyunlara evrensel FSR desteği
ve gerçek iç render verisi adaptörleri tamamlanmış sayılmaz. Kullanıcının PC'sine
bu oturumda erişimi olmadığından fiziksel kabul satırları açık kalır.

`release_ready=false` olan doğrulama adayı bitmiş sürüm değildir. Fiziksel oyun,
uzun oturum ve gerçek model görüntü/performans kabulü kapanmadan tamamlanmış
1.5.5 yayımlanmamalıdır.
