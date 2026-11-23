# 2.3.6 — Daniel NR ilk sunum bağlantısı

Daniel NR başka bir FG motoruyla birlikte seçildiğinde, host'un ilk sunumda
gereksindiği fiziksel swapchain oluşturma kuyruğu tanıtılmıyordu. Bağlama yolu
yalnız Daniel FG seçimine bağlıydı. Yeni ortak koşul, oturum açılırken seçilmiş
Daniel NR motorunu da kapsar. Böylece XeFG veya başka bir FG motorunun seçili
olması Daniel NR'nin bu bağlantısını kapatmaz.

Bağlama için modelin hazır olması beklenmez; ilk swapchain modelin asenkron
başlatılmasından önce oluşabilir. Menüde değiştirilip yeniden başlatılmayı
bekleyen NR seçimi mevcut oturumun sahipliğini değiştirmez. Yalnız doğrulanmış
host içinden gelen çağrıya, aynı aygıta ait gerçek DIRECT kuyruk verilir.
Yabancı çağıranların native sonuçları, COM referans ömrü, yeniden deneme ve
resize sırasında eski kuyruğun iptal edilmesi korunur.

Son kullanıcı loglarında Daniel NR + XeFG oturumu doğrulanmış NR çıktısı
üretmezken sonraki Mochizuki oturumunda model geçişleri görülür. Bu loglar
Daniel'in özel host tanısını içermediğinden, ilk sunum bağlantısı hatasının
oyundaki bütün olası nedenleri açıkladığı ileri sürülmez.

## Önceki gönderim düzeltmesi korunur

Önceki hata dökümünde fiziksel D3D12 kuyruğuna verilen
liste bir OptiScaler `CommandListProxy` nesnesiydi. Bu gönderim yolu fiziksel
liste bekliyor, oyun listelerinin normal açılma yolunu kullanmıyordu.

NR'ye ait üç komut listesi oluşturulurken yerel kapsamda sarmalama kapatılır.
Kuyruğa gönderim, bütün liste grubunu önce denetler; mantıksal proxy, boş liste
ve beklenmeyen arayüz sorgusu sonucu saptanırsa gruptan hiçbir listeyi göndermez. Oyun
komut listelerinin sarmalanması ve F5 yolu korunur.

## Paketin kaynağı

Çekirdek, x64 yardımcı süreç, üç x86 proxy, Mochizuki NR çalışma zamanı ve
Daniel taşıyıcısı aynı yeni Git kaynağından yeniden derlenir. Paket içindeki
`SOURCE_REVISION.txt`, kaynak envanteri, derleme kayıtları ve CPU sonuçları bu
tek kaynağı tanımlar. Önceki ikililere yeni kaynak etiketi verilmez.

Daniel NR/FG seçimini koruyan önceki kurucu düzeltmesi aynı iki PowerShell
dosyasına, aynı doğrulanmış baytlarla uygulanır. Auto güncelleme ve onarım,
modern Daniel profilinin INI dosyasını korur. NVIDIA NR model kaynağı ile
lisansları `Ekler/NeuralHub-NR` altında pakete dahildir. Model dosyası oyun
dizinine kendiliğinden kopyalanmaz; mevcut içe aktarma akışı kullanılır.

## Doğrulamanın kapsamı

CPU regresyonu gerçek bağlama, launch seçici ve factory yardımcı kodunu
çalıştırır. Önceki kaynakta hata veren sekiz NR vakası düzeltmeyle geçer;
toplam 53 vaka AddressSanitizer ve UndefinedBehaviorSanitizer altında denetlenir.
Windows testi gerçek WARP swapchain'ini host başlamadan önce oluşturur;
ilk Present üzerinden host'un kuyruk bulmasını ve sonraki başlatma aşamasını
karşılaştırır. Host dışındaki native GetDevice çağrısı yine E_NOINTERFACE
döndürmelidir. Bu testte NVIDIA modeli yoktur; WARP üzerinde model çıkarımı
başarısı ölçülmez.

Dağıtım reçetesi önce standart paketin kaynak, yedi derleme, CPU, tarihsel
bağımlılık ve mühür denetimlerini uygular. Ardından yalnızca kayıtlı NR/model,
belge, metadata ve iki kurucu dosyası değişikliğine izin verir.

Teslim ZIP'i ancak son paket üzerinde 34 kurucu senaryosu ve x64/x86 etkin
Daniel NR/FG geçişleri tamamlanınca oluşturulur. Geçişler son gönderilen
e529249 teslimini kurar,
gerçek test INI baytlarını kaydeder, Auto güncelleme, geri alma, yeniden
uygulama ve kaldırma boyunca bu baytları doğrular. x64 ayrıca temiz kurulum
ve onarım çalıştırır. Her PowerShell komutunun çıktısı teslim kanıtında
saklanır. ZIP yeniden açılarak dosyaların tamamı denetlenir.

Bunlar sentetik oyun dosyalarıyla kurulum ve paket denetimleridir. Kurulum
başarısı veya D3D12 yazılım aygıtı denemesi, kullanıcının GPU'sunda oyun içi
Daniel NR görüntü üretiminin doğrulandığı anlamına gelmez. Fiziksel GPU ve
oyun çalıştırma alanları teslim kaydında ayrı tutulur.
