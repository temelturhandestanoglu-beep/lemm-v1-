# Lemmylevni 2.2.0 doğrulama kapsamı

Çalıştırılmış sonuçlar, 2.2 adayının son kaynak commit’iyle eşleştirilen teslim raporları ve günlüklerdir. Özgün 2.1 Git ağacının tamamı doğrulanamadı. Ürün sürümü `2.2.0`, derleme etiketi `candidate.4`.

## Üç ayrı doğrulama katmanı

| Katman | Doğrulanan davranış | Kapsam dışında |
|---|---|---|
| CPU regresyonu | Üretim C++ gövdelerinin kontrollü SDK sınırlarında kilit, hata, sahiplik, kapanış, kamera, kılavuz, F5 ve model davranışı | Gerçek vendor hostu, sürücü ve ekran sunumu |
| Altı temiz Windows çapraz derlemesi | Son kaynak commit'i; x64 çekirdek/NR/host, üç x86 proxy; PE/export/import ve shader kimliği | Ürün DLL'lerinin Windows'ta çalıştırılması |
| PowerShell kurulum matrisi | Gerçek paket dosyalarıyla kurulum, yükseltme, onarım, tekrar, geri alma, kaldırma ve bozuk/eksik/karışık dosya reddi | Test oyun EXE'lerinin yürütülmesi |

Linux ptrace ortamında LeakSanitizer çalıştırılamazsa detect_leaks=0 kaydedilir. ASan/UBSan etkin olan derlenmiş regresyonlar ayrıca kendi günlüklerinde gösterilir. LeakSanitizer'ın kapalı olması başarılı sızıntı testi diye sunulmaz.

## Paket kimliği

Pinli kurulum tabanı 1.6.4 D1'dir:
- ZIP: f05585af1c4cb738e9bd07759c41693f2bbecce4a0672bf7b072ac024ade4691
- release-manifest: 30df893628d2aa4a115d04b14cbd88339d9afa6ff1970436f9deb58889bd2319
- critical-files: 40a4dc0e00b294539e67618f2b5dd8c2931fe258218ccff02b0e0c42231ec004

Altı yeni özel ikilinin tamamı aynı son kaynak commit'inden üretilir. Kaynak snapshot'ı build öncesi ve sonrası eşleşir. Paketleyici eski bir ikiliye yeni commit etiketi yapıştırmaz. ANR B20 arşivi ve bütün 32 dosyası ayrı doğrulanır. MFG/XeFG/XeLL için mevcut doğrulanmış sürüm pinleri ve korunan baytlar açıkça belirtilir.

Mochizuki 0.0.9 uyarlaması seçilmiş uyumlu kaynak değişikliklerinden oluşur. Yerel lmxxf ABI, model doğrulama ve kalite düzeltmeleri korunur; upstream'in bütün host/varsayılan davranışları alınmış sayılmaz.

## Yaşam döngüsü kapsamı

DO_NOT_WAIT testleri gerçek OwnedMutex ve Present/Present1 girişini kullanır: yabancı owner, aynı-thread reentry ve mutex ayarı kapalı dahil. Ret yolunda native sunum ve zamanlama/kılavuz tüketimi kontrol edilir.

D3D12 Daniel NGX kapanış testleri cihaz/canlı-handle ön doğrulaması, yerel FG temizliğinin reddi, geç host reddi ve tekrarlanan başarılı kapanışı ayırır. DX11/DX12 kaynak bırakma testleri reddedilen FG temizliğinin SR bağlamını koruduğunu denetler. Provider wrapper handle release ile SR kaynak release aynı yol değildir. Ön doğrulama bir rezervasyon sağlamaz; vendor çağrısı sırasında durum yeniden kontrol edilir. Diğer sağlayıcıların eski genel shutdown sırası bu değişiklikte yeniden düzenlenmedi.

Streamline eOk yalnız ayar kabulüdür. Ayarın sonraki Present'te uygulanması, komut kuyruğunun ilerlemesi ve GPU'nun kaynak tüketimini bitirmesi ayrı olaylardır. CPU sınır sağlayıcısında off kabulü fiziksel GPU emekliliğinin kanıtı değildir.

## Derinlik ve performans turunun kapsamı

Gerçek üretim gövdeleriyle bütün tüketiciler kapalıyken yakalama, ilk FG isteği, aynı sahipte derinlik yeniden açma, eski komut listesi kaydı, geç istatistik tamamlanması, yeni tampon kopya tazeliği ve gerekli dönüşümün sürmesi denetlenir. Daniel kontrolü başarılı tam kapanış sonrası boş çağrıları ve başarısız kapanışın yeniden denenmesini ayırır. FSR kontrolü özel ayarın kapatılması, SDK varsayılanları, kayıtlı tercihlerin korunması, ret sonrası yeniden deneme ve bağlam değişimini kapsar.

İşlem sayıları kontrollü CPU/SDK sınırlarında ölçülür. Shader değiştiğinde gömülü HLSL'nin tam baytları ayrıca gerçek SM5 derleyicisine verilir; derleme kanıtı fiziksel shader veya oyun yürütümü değildir. Nihai kaynakla eşleşen sayılar ve hash'ler ayrı teslim raporundadır.

## Önceki Vulkan ve XeLL hata turunun kapsamı

Deneysel Vulkan çocuk sunucusunun gerçek üretim gövdeleriyle GPU kopyası, SDK kapatma/yok etme ve ebeveyn kaynak sırası sınanır. Ortak üreticinin hareket/derinlik yazması da aktif okuma sahipliğiyle eşleştirilir. Native ANR Vulkan testleri ANR Custom=5 seçimiyle reddedilen açma/çarpan/Reflex, bekleyen kapatma, geri çağrı sonrası durum ve gerçek sunum sonucunun korunmasını denetler. XeLL testleri gerçek sınıf, wrapper ve üst yönetici gövdeleriyle başarısız kapanış, inaktif bekleyen sahip, yeniden deneme ve ikinci bağlamın engellenmesini kapsar.

Bunlar kontrollü SDK sınırlarıdır. Native Vulkan'da reddedilen kontrol çağrısının oyunca nasıl ele alındığı ve deneysel köprünün sürücü üzerinde toparlanması fiziksel oyun kabulüne açıktır. Daniel'e ait yeni bir native Vulkan FG yolu eklenmedi.

## Kurulum matrisi

2.2 matrisi x64 ve x86 D3D9/DXGI/OpenGL için temiz kurulumu ve pinli önceki paketlerden yükseltmeyi destekler. Bu adayın aynı sürüm tabanı, kaynak kimliği `7b63c219e046db6ba07d78cfc6395f727526dff4` olan candidate.3 paketidir. Candidate.3→candidate.4 denemesi aynı ürün sürüm numarasında yeni kaynak/ikiliye geçişi ayrıca kontrol eder. Candidate.2 ve candidate.3 teslimlerinde çalıştırılmış eski matrisler tarihsel kanıttır; bu adayın çalıştırılmış sonucu sayılmaz. Yükseltme sonrası tekrar kurulum, geri alma, yeniden yükseltme, eksik çalışma dosyasını onarma ve kaldırma aynı gerçek paket üzerinden denenir. Fiilen çalıştırılan matrisler ayrı teslim raporunda listelenir.

Kullanıcının INI tercihleri, örnek model verisi, oyun kaydı ve Daniel runtime/index/model/store dosyaları korunma envanterindedir. Bu testlerdeki model/host sentinelleri çalıştırılmayan örnek baytlardır; gerçek model yüklemesi iddiası kurulmaz.

Özel dosyalar ilk kurulumdan önce, temel kurulumdan sonra, yükseltmeden sonra ve kaldırmadan hemen önce ayrı aşamalarda eklenir. İlk kurulumun geri alınması da denenir. Kaldırmada beklenen envanter, bilinen başlangıç dosyaları ve son kullanıcı baytlarından bağımsız hesaplanır; modun çalışma dosyaları etkin dizinlerde kalmamalıdır.

Eksik/değiştirilmiş çekirdek, host, NR runtime, SR taşıyıcı, üç proxy, ANR provider/adapter ve yeni HDR programı hedef oyuna yazmadan reddedilmelidir. Altı özel bileşenin eski sürümle karıştırılması ayrıca sınanır. Bir ikili değişmemişse karışık sürüm ret testi uygulanamaz diye kaydedilir; denenmiş ret diye sayılmaz.

BUILD-INFO.json içindeki installer_tested=false paketleme anındaki durumu anlatır. Son kurulum matrisi sonuçları ayrı teslim kanıtlarıdır; paket testlerinden sonra paketin baytları değiştirilmez.

## Açık oyun kabulü

Windows11/RX9070XT üzerinde her sağlayıcı için aynı sahne ve ayarlarla NR kapalı/FG kapalı, NR açık/FG kapalı, NR kapalı/FG açık ve NR açık/FG açık ayrı ölçülmelidir. F5, pencere boyutu, minimize/geri dönüş ve kapanış da gözlenmelidir.

HostStart, NGX Init, Evaluate, GPU tamamlama ve görünür Present birbirinin yerine geçmez. Daniel için ilk swapchain/queue eşleşmesi, ANR B20'nin gerçek HDR görüntüsü, Mochi yeni okuyucu yolları ve tüm birleşimlerin gecikmesi bu ortamda ölçülmüş değildir. Paket candidate.4 olarak tanımlanır; FPS kazancı, sıfır ghosting veya bütün oyunlarla kusursuz uyum iddiası yoktur.

## 2.2 özelliklerinin ek sınırları

NR süre/epoch/sahiplik, geciken veya reddedilen GPU tamamlanması, XeSS context retry/giriş kararları ve durum gözleminin eskimesi kontrollü CPU sınırlarında sınanır. Sahte kuyruk veya test saati gerçek sürücü deneyi değildir. Bellek kazancı, model yeniden yükleme süresi, Unreal title görüntüsü ve ImGui pencere görünümü fiziksel kabul gerektirir. Aynı kaynağa bağlı gerçek sonuçlar TEST-SONUCLARI.json ve teslimin test kanıtları arşivindedir.
