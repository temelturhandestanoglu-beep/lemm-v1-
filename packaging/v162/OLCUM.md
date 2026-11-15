# 1.6.2 doğrulama ve ölçüm kapsamı

## Paket ve kaynak kimliği

Tam paket, teslim edilmiş 1.6.1'in 1713 dosyalı doğrulanmış ağacından hazırlanır. Temel ZIP SHA-256:

`39c0fc4af209a08205e3fe01a48a324570357f98718eb61ca5c980a0a03458ec`

1.6.1'in kayıtlı tarihsel kaynak commit'i `a554452c33ac4dd804044c3d55a72f2ed1c43239` ile yerelde yeniden kurulan `ce4962b976ecfcc4136c77c9dff8f26957b12607` farklı commit kimlikleridir; doğrulanmış kaynak ağacı ikisinde de `0a7427c4851a564106debb3b6d8120dfb516122a` değerindedir.

Bu sürümün paketleme kapısı, aynı nihai temiz kaynak commit'inden beş ayrı taze ikili gerektirir: x64 çekirdek, x64 yardımcı host ve x86 D3D9/DXGI/OpenGL proxy DLL'leri. PE mimarisi, rolü, korunmuş export ABI'si, kaynak kapanışı ve derleme raporu her ikili için denetlenir. Çekirdeğin tamamı temiz derlenir; ortak sürüm başlığı ile gerçek DLL içindeki sürüm banner'ı ve menü adı eşleşmelidir. Proxy kurulum pinlerinin üçü de güncellenir.

Çekirdek kaynak listesi `evidence/1.6.2/core-source-manifest.json` içindedir. Kaynak manifestinin kanonik JSON özeti derleme raporundaki önce/sonra özetleriyle eşleştirilir. NR runtime, şader/model varlıkları ve diğer devralınan bileşenler önceki gerçek derleme kökenlerini korur; bu dosyalara yeni kaynak derlemesi atfedilmez. Önceki belgeler ve metadata `Tarihsel/1.6.1` altındadır.

## B18 sağlayıcı seti

Resmi addon ZIP SHA-256:

`6dfce1ce2240f6ce8d820a7eb66b4d7d349655e9238c30df820297d70b9963f3`

B18 sağlayıcı DLL SHA-256:

`c60669b2cc04921181ef06a7575d243ba5b08638b121f7abd4861bc1d2d41a12`

Adapter paketi SHA-256:

`20c034b695f1d8fcce32d8e0738680fa4a039bd1aa0c41ca49939e3c894d9744`

Kilit, 19 çalışma dosyası ve 2 lisans/sürüm belgesinin tamamını tanımlar. Kurulum yolu `OptiScaler/custom/Apex Neural Rendering FG/dlssg/` olarak kalır. Streamline'ın ayrı standart `nvngx_dlssg.dll` dosyası kendi kimliğini korur. Upstream addon/full kurucuları çalıştırılmaz. B18'deki D24 düzeltmesi, R32 kullanan F5 yolundaki FPS düşüşünün kök nedeni olarak gösterilmez.

## Hangi kanıt neyi gösterir?

| Kanıt | Gösterdiği | Kapsam sınırı |
|---|---|---|
| Üretim metodu/politikası testleri | Allocator seçimi, kaynak slotu, erteleme, cihaz sağlığı, derinlik retry/lifetime ve durum sürekliliği | Gerçek Windows sürücüsünün zamanlamasını ölçmez |
| API sınırında çalıştırılan fixture/replay | Üretim dallarının kontrollü hata ve başarı koşullarındaki davranışı | GPU veya oyun çalıştırması değildir |
| SPIR-V/SwiftShader testleri | Sınanan şaderlerin yazılımsal dispatch ve görüntü/vektör sözleşmeleri | Fiziksel Radeon FPS veya görüntü eşdeğerliği kanıtı değildir |
| Temiz Windows çapraz derlemesi | Nihai kaynağın PE çıktısı, mimarisi ve export ABI'si | Windows'ta çalıştırma testi değildir |
| PowerShell kurulum matrisi | Gerçek paket baytlarıyla işlemler, kurulum yolları, geri alma ve reddetme | Oyun EXE fixture'ları çalıştırılmaz |
| Bellekteki düşüş kaydı | Ölçülmüş kaynak aralığı, CPU beklemesi ve mevcut SDK gözlemi | CPU süresi GPU süresi değildir; SDK sayacı bağımsız ekran FPS ölçümü değildir |

Nihai regresyonların komut, exit code ve log SHA-256 kayıtları `TEST-SONUCLARI.json` ile `evidence/1.6.2/regression/` içindedir. Tam kurulum matrisi paket hazırlandıktan sonra ayrıca çalıştırılır. `BUILD-INFO.json` içindeki `release_validation.installer_tested=false` paketleme anındaki durumu belirtir; gerçek kurulum sonucu ayrı `test_install.py` çıktısındaki `results.json` ile değerlendirilir. Başarılı derleme veya CPU testi, kurulum testinin yerini tutmaz.

## Tam kurulum matrisi

`packaging/v162/test_install.py` 33 senaryo tanımlar: x64 ile x86 D3D9/DXGI/OpenGL'de temiz kurulum ve 1.6.1'den yükseltme; aynı senaryolar içinde tekrar kurulum, gerçek yükseltmeyi geri alma, yeniden yükseltme, eksik çalışma dosyasını onarma ve kaldırma. Kullanıcı INI değişiklikleri, model dosyaları ve ilgisiz oyun dosyaları karşılaştırılır. Tam kurulu çalışma envanteri mühürlenmiş manifest ile eşleştirilir.

Negatif senaryolar eksik/bozuk core, helper, runtime, SR, üç x86 proxy ve ANR sağlayıcı/adapter dosyalarını kapsar. Yedi karışık sürüm senaryosu, eski 1.6.1 ikilisinin veya B16 sağlayıcı/adapter dosyasının 1.6.2 paketine geri konmasını reddetmelidir. Ret işlemleri hedef oyuna yazmadan sonuçlanmalıdır.

Bu belgede testlerin çalışmış olduğu varsayılmaz; teslim raporundaki gerçek sonuç dosyaları esas alınır. Fiziksel Windows, oyun ve RX 9070 XT oturumu olmadan 120 FPS'den 60–70 FPS'ye düşüşün tamamen giderildiği, belirli FPS kazancı veya sıfır ghosting doğrulanmış sayılmaz.
