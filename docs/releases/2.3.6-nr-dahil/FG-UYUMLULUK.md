# ANR, Daniel MFG ve XeMFG — oyun yolu ve doğrulama

Bir oyunun eski veya yeni olması tek başına uyumluluğu belirlemez. Grafik API'si, 32/64 bit mimarisi, görüntünün hangi köprüden geçtiği, motorun aldığı hareket/derinlik bilgisi ve doğru sunum kuyruğu belirleyicidir. Bu tablo kaynakta uygulanmış yolları gösterir. Fiziksel oyun testi sonucu değildir.

| Oyun yolu | ANR B20 | Daniel MFG | XeFG / XeMFG |
| --- | --- | --- | --- |
| D3D12 x64, oyunun kendi FG girdisi | Native NGX veya uygun Streamline / FSR FG girişi üzerinden yol var | Native NGX veya OptiScaler'ın uygun FSR/FG girişi üzerinden yol var | Uygun Streamline, FSR FG, XeFG veya yükseltici girdisi üzerinden yol var |
| D3D12 x64, OptiScaler yükseltici girdisi | Geçerli hareket, derinlik ve sabitlerle DLSSG/Custom yolu var | Geçerli hareket, derinlik, host ve modelle DLSSG/Daniel yolu var | Geçerli kaynaklar ve SDK kapasitesiyle yol var |
| D3D9 x64 | D3D12 sunum köprüsü ve kılavuz üretimi koşuluyla | D3D12 sunum köprüsü, host ve model koşuluyla | D3D12 sunum köprüsü ve kılavuzlar koşuluyla |
| D3D11 x64 | Uyumlu D3D11→D3D12 köprüsü/girdisiyle | D3D11→D3D12 köprüsü, host ve modelle | D3D11→D3D12 köprüsü ve kılavuzlarla |
| D3D9/DXGI/OpenGL x86 | Ayrı x64 yardımcıdaki D3D11→D3D12 yoluyla | Ayrı x64 yardımcıdaki D3D11→D3D12 yoluyla | Ayrı x64 yardımcıdaki D3D11→D3D12 yoluyla |
| Native Vulkan x64 | Kaynakta Streamline Vulkan yolu var; doğru kuyruk ailesi ve kaynak koşulları gerekiyor | Native Vulkan Daniel FG uygulanmamış | Ana XeFG SDK yolu D3D12; Vulkan final-image için ayrı deneysel köprü var |
| OpenGL/Vulkan x64 final-image çocuk sunumu | Bu rota ANR/DLSSG seçimini açmıyor | Bu rota Daniel seçimini açmıyor | Ayrı deneysel D3D12 çocuk sunum yolu; ana DXGI düzeltmelerinin kanıtı bu yola otomatik taşınmaz |
| D3D10 x64 | Bu pakette D3D10 NR menü yolu, genel ANR FG desteği olarak sunulmuyor | Daniel FG sunumu uygulanmamış | D3D10 NR menü yolu, genel XeMFG desteği olarak sunulmuyor |

32 bit oyunlara takılan proxy, sağlayıcının 32 bit çalıştığı anlamına gelmez: kareler ayrı 64 bit yardımcıya taşınır. D3D10 x86'nin DXGI taşıması ile D3D10 x64'nin yerel yolu bu yüzden aynı kapsam değildir.

## Daniel NR ile birlikte kullanım

Daniel NR, kare üretiminden ayrı seçilir. Yalnız NR için doğrulanmış `[nr]`, yalnız Daniel FG için doğrulanmış `[fg]` kaydı gerekir. Birlikte kullanılacaksa iki kayıt aynı NeuralHub veri dizininde bulunmalıdır. Windows/WARP üzerinde kontrollü listelerle iki D3D12 kuyruğunda iki yönde sıralama denendi. Gerçek oyun içinde aynı host ve iki kullanıcı modeliyle görünür kare üretimi ayrıca doğrulanmalıdır.

2.3.6'da F5'in doğrulanmış toparlanma karesinde genel native ANR/Daniel yoluna gönderilen yinelenen reset kaldırıldı. Bu düzenleme ayrı native XeFG kesme yoluna uygulanmaz. XeFG + AntiLag2 kullanırken aynı grupta özgün ve üretilmiş kare rollerinin ters etiketlenebildiği biliniyor. ANR oyun kaydındaki hız farkı bu deneyden XeFG'ye genellenemez.

## Görüntü ve gecikme

Kare üretimi, oyunun gerçekten çizdiği kareler arasına ek kareler yerleştirir. Çarpanın yüksek olması tek başına kumanda/fare gecikmesinin düşük olduğu anlamına gelmez. Düşük temel FPS, zayıf hareket/derinlik, arayüz katmanı ve HDR/VRR birleşimleri ayrıca oyun üzerinde ölçülmelidir. Eski oyunun optik akıştan üretilen kılavuzları, oyun motorundan alınmış doğru kılavuzlarla eşdeğer kabul edilmez.

İstenen çarpan, SDK'nın kabul ettiği çarpan, kuyruğa konan kare sayısı ve ekranda gerçekten görülen kare sayısı ayrıdır. TEST çağrısı gerçek kare değildir. Başarısız veya sahibi belirsiz sunumdan olumlu performans sonucu çıkarılmaz.

## Önceki teslimden devreden doğrulama sınırları

- Üç motorun kaynak yolları, hata davranışları ve kontrollü CPU regresyonları incelendi. Modun Windows ikilileri aynı son kaynak revizyonundan yeniden üretilir; kesin sonuç ayrı teslim doğrulamasındadır.
- Fiziksel RX 9070 XT, gerçek oyunlar, tıklamadan ekrana gecikme, 1% low, ghosting ve HDR görüntüsü bu ortamda ölçülmedi. Her eski/yeni oyunda kusursuz çalışma sonucu yoktur.
- DO_NOT_WAIT sunumlarında isteğe bağlı DXGI menü çizimi ertelenir. Oyun bütün sunumlarını bu bayrakla yaparsa bu menü çizilmez; INI ayarları kullanılabilir. Önceki NR ve kaynak işlemleri korunur. Bu sınırlı değişiklik bütün eski köprüleri veya sürücü çağrılarını beklemesiz yapmaz.
- Daniel'de aynı kaynağın native `WAS_STILL_DRAWING` sonrası tekrar hazırlanmasının gerekip gerekmediği, özel hostun bekleyen kare davranışı olmadan doğrulanmadı. Tek kaynak için tekrar SDK dispatch eklenmedi. Aynı durumdaki deneme sayacı ve açık-kuyruk resize sonrası host toparlanması fiziksel oyunlarda doğrulanmamıştır.
- OpenGL çocuk XeFG yolunda geciken kopya, reddedilen kapatma ve ortak kılavuzların başka kaynaktan yazılması için sahiplik koruması bulunur. XeFG bir etiketi tutmuşken bağlamın güvenle kapatıldığı doğrulanamazsa o cihazdaki aynı ortak son-görüntü üreticisini kullanan NR/kılavuz işlemleri de oyun kapanana kadar atlanır. Oyunun kendi sunumu devam eder; başka cihazlar ve ayrı üreticiler aynı kısıta girmez. Kaynaklar belirsizlik süresince bellekte tutulur. Yalnız XeLL kapanması reddedilmiş ve XeFG başarıyla yok edilmişse kılavuzların korunması gerekmez. Bu OpenGL davranışı fiziksel GPU üzerinde doğrulanmadı.
- Deneysel Vulkan final-image yolunda süreç boyunca tek bir köprü sahibi bulunur. Ebeveyn kaynakların emekliliği doğrulanamazsa bu köprü karantinada tutulur; sonraki swapchain veya cihaz için yeniden bağlanmaz. Oyun yeniden başlatılana kadar bu deneysel Vulkan NR/XeFG yolu kullanılamayabilir. Korunan kılavuzlar aynı D3D12 cihazındaki ortak üreticiyi de engelleyebilir. Bağımsız asıl oyun sunumu ile çocuk sunumu ayrıdır; native ANR Vulkan kabul mekanizması ise başka bir yoldur.

- Native ANR Vulkan yolunda kontrol reddi ve bekleyen kapatma güvenli biçimde çözülemezse sunum başarısı üretilmez. Oyunun ret sonucundaki davranışı ayrıca doğrulanmalıdır. Normal ve XeFG için edinilen XeLL bağlamları başarısız kapanışta aktif kullanılmadan korunur; kapanış kabul edilmeden üstlerine yeni bağlam açılmaz.

## MFG Unlocker 1.7.2 kapsamı

Paket MFG Unlocker 1.7.2 resmi DLL'sini kullanır; dosya sürümü 1.7.2.19, mimari AMD64 ve export ad/sıra sözleşmesi önceki pinle uyumludur. [Resmi yayın](https://github.com/dashdogy/MFG-Unlocker/releases/tag/v1.7.2) içindeki deneysel standalone NVIDIA XeMFG, bu AMD paketinde otomatik açılan yeni bir sağlayıcı değildir. OptiScaler'da ayrı host entegrasyonu gerektiren yol, DLL güncellemesiyle tamamlanmış sayılmaz. Yukarıdaki mevcut rotaların fiziksel oyun kabulü ayrı kalır.
