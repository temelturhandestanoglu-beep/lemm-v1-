# 1.6.3 R3 doğrulama ve ölçüm kapsamı

## Paket ve kaynak kimliği

Tam paket, teslim edilmiş 1.6.2'nin 1956 dosyalı doğrulanmış ağacından hazırlanır: manifestin kapsadığı 1954 dosya ve iki mühür dosyası. Temel ZIP SHA-256:

`03a2fa490ed24da1eef50b295dd02820cced37deeeba0f45e3d06925ee08ed71`

1.6.2'nin kayıtlı tarihsel kaynak commit'i `20e9b2814b85f09ac7ac3ee329950aef7f94acc7` ile yerelde yeniden kurulan `fafa40b7a151dc551b1390681b8a67cde8eb950f` farklı commit kimlikleridir; doğrulanmış kaynak ağacı `04b4ca23615be466842e9daa658c1f4ec2343561` değerindedir.

Bu sürümün paketleme kapısı, aynı nihai temiz kaynak commit'inden beş ayrı taze ikili gerektirir: x64 çekirdek, x64 yardımcı host ve x86 D3D9/DXGI/OpenGL proxy DLL'leri. PE mimarisi, rolü, korunmuş export ABI'si, kaynak kapanışı ve derleme raporu her ikili için denetlenir. Çekirdeğin tamamı temiz derlenir; ortak sürüm başlığı ile gerçek DLL içindeki sürüm banner'ı ve menü adı eşleşmelidir. Proxy kurulum pinlerinin üçü de güncellenir.

Çekirdek kaynak listesi `evidence/1.6.3/core-source-manifest.json` içindedir. Kaynak manifestinin kanonik JSON özeti derleme raporundaki önce/sonra özetleriyle eşleştirilir. Taşıma kaynak davranışı aynı kalır; dört taşıma ikilisi yeni kaynak kimliğiyle taze üretilir. NR runtime, şader/model varlıkları ve diğer devralınan bileşenler önceki gerçek derleme kökenlerini korur. Önceki belgeler ve metadata `Tarihsel/1.6.2` altındadır.

## Değişmeyen B18 sağlayıcı seti

Resmi addon ZIP SHA-256:

`6dfce1ce2240f6ce8d820a7eb66b4d7d349655e9238c30df820297d70b9963f3`

B18 sağlayıcı DLL SHA-256:

`c60669b2cc04921181ef06a7575d243ba5b08638b121f7abd4861bc1d2d41a12`

Adapter paketi SHA-256:

`20c034b695f1d8fcce32d8e0738680fa4a039bd1aa0c41ca49939e3c894d9744`

Kilit, 19 çalışma dosyası ve iki lisans/sürüm belgesinin tamamını tanımlar. Kilit ve 21 dosyanın baytları 1.6.2 ile aynıdır. Kurulum yolu `OptiScaler/custom/Apex Neural Rendering FG/dlssg/` olarak kalır. Streamline'ın ayrı standart `nvngx_dlssg.dll` dosyası kendi kimliğini korur. Upstream addon/full kurucuları çalıştırılmaz. B18'deki D24 düzeltmesi, R32 kullanan F5 yolunun kanıtlanmış nedeni olarak gösterilmez.

## Hangi kanıt neyi gösterir?

| Kanıt | Gösterdiği | Kapsam sınırı |
|---|---|---|
| R3 oyun testi ve karar motoru | Başlat/bitir sınırları, 512 kareden uzun oturum toplamları, F5/reset ve SDK kanıtının ayrılması, eksik veride olumlu sonuç verilmemesi, ZIP içeriği | Kontrollü CPU girdileri gerçek oyunun FPS veya görüntü kalitesi testi değildir |
| Present-packet replay ve çıktı oranı testleri | Her sahip Present grubunun bir kez sayılması, pencere oranı, hata/stale/reset davranışı | Sağlayıcının gerçek oyunda üreteceği kare adedini ölçmez |
| R2 Present-interval testleri | Gerçek Present ve sonraki sorgu aralığının birlikte izlenmesi; çakışmanın ölçümü geçersizleştirmesi, temiz akışta toparlanma ve hata beklemesinin korunması | Kontrollü SDK/clock sınırları kullanır; gerçek SDK maliyeti veya FG performansı ölçümü değildir |
| Gerçek SmoothRegion/CameraFuse/Smooth gövdeleriyle test | Sonlu girdiden büyüyen hareketin yeniden üretimi, düzeltilmiş ortalama, konveks sınır ve sağlam kontrol örnekleri | Fiziksel Radeon FPS veya görüntü eşdeğerliği kanıtı değildir |
| Exact HLSL ile yazılım Vulkan dispatch'i | Gerçek FP16 texture, örnekleme ve grup bariyerleriyle aynı aritmetik sonucun yeniden üretimi | DXC/SPIR-V yoludur; uygulamanın SM5 shader'ının veya fiziksel GPU'nun yürütümü değildir |
| Microsoft D3DCompile SM5 derlemesi ve gömülü bytecode kimliği | Uygulamanın kullandığı Smooth dizisinin güncel kaynaktan tekrar üretimi; aynı baytların teslim DLL'de bulunması | Shader modeli cs_5_0 olarak kalır; D3D12 sürücü yürütümü veya FPS ölçümü yapılmaz |
| F5 şader/politika/readback testleri | Invalid sınıfları ve birleşim sayacı; sağlam hareket ve güven kapısı davranışı | Yazılımsal veya fixture dispatch sürücü zamanlamasını ölçmez |
| Önceki köprü, derinlik ve lifetime regresyonları | Allocator seçimi, erteleme, cihaz sağlığı, kaynak ömrü ve durum sürekliliği | Gerçek Windows sürücüsünde performans ölçümü değildir |
| Temiz Windows çapraz derlemesi | Nihai kaynağın PE çıktısı, mimarisi ve export ABI'si | Windows'ta çalıştırma testi değildir |
| PowerShell kurulum matrisi | Gerçek paket baytlarıyla işlemler, kurulum yolları, geri alma ve reddetme | Oyun EXE fixture'ları çalıştırılmaz |
| Bellekteki düşüş kaydı | Ölçülmüş kaynak aralığı, CPU beklemesi ve mevcut SDK gözlemi | CPU süresi GPU süresi değildir; SDK sayacı bağımsız ekran FPS ölçümü değildir |

Nihai regresyonların komut, exit code ve log SHA-256 kayıtları `TEST-SONUCLARI.json` ile `evidence/1.6.3/regression/` içindedir. Paketleyici önceki 1.6.2 zorunlu testlerini ve yeni Present-packet, CPU/yazılım Vulkan SmoothRegion, gömülü SM5 kaynak kimliği, F5 safety, output-rate, overlay ve 1.6.3 paketleyici kapılarını ister. Ayrı negatif kontrollerin beklenen hatası kaydedilebilir; zorunlu pozitif testi beklenen hata diye yeniden etiketlemek kabul edilmez.

Tam kurulum matrisi paket hazırlandıktan sonra ayrıca çalıştırılır. `BUILD-INFO.json` içindeki `release_validation.installer_tested=false` paketleme anındaki durumu belirtir; gerçek kurulum sonucu ayrı `test_install.py` çıktısındaki `results.json` ile değerlendirilir. Başarılı derleme veya CPU testi, kurulum testinin yerini tutmaz. R3 paketleme kapısı `test_game_test_report` pozitif regresyonunu da zorunlu tutar; R2'nin `test_dlssg_present_intervals` dahil önceki kapıları korunur.

## Tam kurulum matrisi

`packaging/v163/test_install.py` 31 senaryo tanımlar: x64 ile x86 D3D9/DXGI/OpenGL'de temiz kurulum ve 1.6.2'den yükseltme; aynı senaryolar içinde tekrar kurulum, gerçek yükseltmeyi geri alma, yeniden yükseltme, eksik çalışma dosyasını onarma ve kaldırma. Kullanıcı INI değişiklikleri, model dosyaları ve ilgisiz oyun dosyaları karşılaştırılır. Tam kurulu çalışma envanteri mühürlenmiş manifest ile eşleştirilir.

R3 teslim doğrulaması, aynı üretim kurulum koşucusunu `base_version='1.6.3'` ile ayrıca çağırır. Teslim edilmiş R2'den R3'e dört rota üzerinden yükseltme, eski çekirdek baytlarına geri alma, yeniden yükseltme, onarma ve kaldırma kontrol edilir. Bu dört ek vaka, 31 senaryolu temel matristen ayrı raporlanır; aynı ürün sürüm numarası güncellemenin atlanmasına gerekçe olamaz.

## Oyun testinin karar kapsamı

Oturum sayaçları başlatma ve bitirme arasındaki, kayda ulaşmış host Present çağrılarını kapsar. Sayaçlar 512 kare halkası taşınca silinmez. Başlatmadan önce uçuşa giren veya bitirme sonrasında kayda gelen çağrı bitmiş teste eklenmez. Kaynak/sağlayıcı nesli, FG/F5/NR açma-kapama bayrakları, XeFG'nin CPU tarafında bilinen istenen/kabul edilen interpolasyon sayıları ve dinamik mod isteği izlenir. Bu koşullardaki değişiklik, zaman boşluğu ve kayıt kayıpları ayrıca gösterilir. Diğer oyun/görüntü ayarlarının tümünün sabit kaldığı otomatik doğrulanmış sayılmaz. Kaynak hızı aynı nesildeki zaman ve kaynak sıra farklarından hesaplanır; tutulan kayıt sayısı oyun FPS'si yerine konmaz.

`SONUC.txt` ile `Rapor.json.oyun_testi` aynı değerlendirmeyi taşır. Köprü hatası veya F5 geçersiz hareket kararı gözlenmişse kısa/eksik testte de bu bulgu yazılır. Olumlu ifade yalnız en az 60 saniye ve 300 kayıtla yeterli, bitmiş ve sabit koşullu gözlem için kullanılabilir; bu süreler tanı politikasının asgari kapsamıdır, performans garantisi değildir. Kök neden kanıtlanamadığında rapor bunu belirtir.

Sunum gözlemcisi otomatik başlatılmaz. Varsa hedefi eşleşmiş PresentMon kopyasının üretim ve son-olay yaşları rapor düğmesine basıldığında gerçek QPC/frekans ile yeniden denetlenir; UI cache yaşı tek başına yeterli değildir. Saat doğrulanamaz veya veri eskimişse olumlu OS hükmü yoktur. Geçerli sonuç, en fazla iki saniye genişliğinde ayrı bir gözlem penceresidir; bitiş anından tam iki saniye geriye veya bütün oturuma uzandığı söylenmez. F5 reset sayımı aynı kayıttaki karar ve reset isteğinin birlikteliğidir; GPU resetinin tamamlanması veya nedensellik ölçümü değildir.

Negatif senaryolar eksik/bozuk core, helper, runtime, SR, üç x86 proxy ve ANR sağlayıcı/adapter dosyalarını kapsar. Beş karışık sürüm kontrolünde, baytları farklı eski 1.6.2 çekirdek/host/proxy ikililerinin 1.6.3 paketine geri konması reddedilmelidir. Aynı kaynak ve araçlarla yeniden derlenen taşıma ikilisi birebir aynı çıkarsa ayrı bir eski ikili olmadığı için kontrol `applicable=false`, `byte_identical_to_baseline=true` olarak kaydedilir; ret veya PowerShell işlemi yapılmış sayılmaz. Ret işlemleri hedef oyuna yazmadan sonuçlanmalıdır. ANR sağlayıcı/adapter 1.6.2 ile aynı olduğu için bunlar karışık sürüm diye reddedilmez; matrisin ön kontrolü 21 ANR dosyasının tamamını her iki pakette sabit kilide karşı doğrular.

Bu belgede testlerin çalışmış olduğu varsayılmaz; teslim raporundaki gerçek sonuç dosyaları esas alınır. Fiziksel Windows, oyun ve RX 9070 XT oturumu olmadan 120 FPS'den 60–70 FPS'ye düşüşün tamamen giderildiği, belirli FPS kazancı veya sıfır ghosting doğrulanmış sayılmaz.
