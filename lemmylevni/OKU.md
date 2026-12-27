# Lemmylevni 2.1.21

## Kurulum ve güncelleme

Oyunu kapatın ve ZIP’in tamamını oyun klasörünün dışında boş bir klasöre açın. **KUR.bat → 1 · Kur / güncelle** ile önceki kurulumun oyun klasörünü seçin. 2.1.20 Test 1, 2 veya 3 kullanıyorsanız da bu işlemi yapın. Önceki ayarlarınızı yedekleyin. Eski ZIP’in üzerine dosya kopyalamayın.

## 2.1.21 görüntü seçenekleri

**Insert → NR → Gelişmiş** altında görüntü profilini seçin. Orijinal, elle yaptığınız görünüm ayarlarını korur. Dengeli Sinema parlak ve koyu bölgelerdeki değişimi azaltır. Full N, renk ve ince ayrıntı katkısını artırır. İki profilin de gücü ayarlanabilir. Sade ile birlikte kullanılabilirler.

Çift taraflı hale azaltma ve ten koruması ayrı ayrı açılır. Çift taraflı hale açıkken aynı etkiyi iki kez uygulamamak için dış parlak kenar filtresi devreden çıkar. Ten koruması modelin işlediği renkleri ve sonraki kareleri etkileyebilir. Yükseltme sonrası otomatik ayrıntı için işlem noktasını yükseltme sonrası seçip kaydedin ve oyunu yeniden başlatın. Ayrıntı kararlılığı Otomatik olmalı. İşlev yalnız geçerli hareket verisiyle çalışır.

Yeni seçenekler ilk kurulumda kapalıdır. Varsayılan görüntüye dönmek için Orijinal’i seçin ve yeni üç kutuyu kapatın. Bir bakım işlemi yarım kaldıysa oyun kapalıyken KUR.bat üzerinden aynı klasörü tekrar seçin. Kurtarma bir çakışma bildirirse yedekleri silmeyin.

## Geçiş modu

**Insert → NR → Geçiş modu** listesinden bir yöntem seçin. Kalıcı olması için **Ayarları kaydet** düğmesine basın. Temel ve gelişmiş menüler aynı seçimi gösterir.

| Seçenek | Nasıl çalışır? | Ayar |
|---|---|---|
| **Gerçek geçişler** | Temiz kurulumun varsayılanıdır. Model her karede seçtiğiniz sayıda art arda çalışır. | Başlangıçta 1, karşılaştırma için 2 |
| **Sade** | İki aşamayı sırayla yeniler. Sade’ye özel parlak kenar korumasını kullanır. | 1,00–3,00. 2,00 önceki görünümü korur. |
| **Ekstrapolasyon** | Tek geçişte oluşan değişikliği güçlendirir. Hareket sırasında Sade’de iz görürseniz karşılaştırın. | Sade ile ortak güç ayarı, 1,00–3,00 |
| **Geri besleme** | Hareketle hizalanan önceki değişimi kullanır. | 1,00–8,00. Gelişmiş menüde hale sınırı ve ince ayrıntı bulunur. |
| **Karma** | Güncel karedeki değişimle hareket geçmişini birlikte kullanır. | 1,00–8,00. Hale sınırı ve ince ayrıntı Geri beslemeden bağımsızdır. |
| **Düzenleme gücü** | Modelin mevcut karede yaptığı değişikliği doğrudan ölçekler. Ek hareket vektörü gerektirmez. | 0,00–4,00. 1,00 modelin kendi etkisidir. |
| **Dönüşümlü** | Eski birinci ön ayarı kullanır. Her aşamanın ayrı geçmişi vardır. İlk karede ve sıfırlamada aşamaların tümü, sonra her karede sıradaki aşama çalışır. | 2–8 geçiş. Varsayılan 3. Yüksek değerler bellek kullanımını ve ilk kare maliyetini artırabilir. |

Geri besleme, Karma ve Dönüşümlü için geçerli hareket vektörü yoksa o karede tek normal geçiş çalışır. Hızlı yöntemlerde kare yeniden kullanımı durur. Gerçek geçişlere döndüğünüzde kaydettiğiniz tercih yeniden geçerlidir.

2.1.18, 2.1.19 ve 2.1.20 test sürümlerinde seçtiğiniz Sade, Ekstrapolasyon ve Gerçek geçişler korunur. Eski profillerde saklı hızlı yöntemler kendiliğinden açılmaz. Ortak Hızlı menüde yoktur. Menüye bakmak seçimlerinizi değiştirmez.

## 2.1.20’de diğer yenilikler

- DX11 köprüsü, paylaşım hatasında geçici dokuyu bırakır. Önceki GPU işi tamamlanmadan aynı belleğe yeniden yazmaz. Boyut değişikliğindeki iki kopya beklemesi aynı beş saniyeyi paylaşır.
- INSERT menüsünde bitmemiş çizimlerin kaynakları korunur. Menü çizimi durursa klavye ve fare kontrolü oyuna döner.
- **KUR.bat → Onar**, kurulumla aynı Mochizuki sürümünde 232 OPTIMIZED dosyasını da denetler. Yalnız kurulum kaydındaki bozuk veya eksik dosyaları yeniler. Değiştirilen bozuk kopyalar yanlarında “.invalid-” ekli adlarla tutulur. Eski bir kurulumda önce yeni paketi kurun.
- Süre kayıtlarında ölçülen model ve geçişler ayrılır. 32 bit oyunlarda gecikme denemesiyle uygulanan bekleme ayrı raporlanır. Ayrıntılı geçiş kaydı için oyun işlemini LEMMY_220_TRACE=1 ile başlatabilirsiniz. Normal kullanımda bunu açmanız gerekmez.

DX11 ile DX12 arasındaki köprü artık eski bir GPU sinyalini yeni kopyanın tamamlandığı şeklinde yorumlamıyor. Kopya doğrulanamadığında pencere boyutu değiştirilmeden oyun bilgilendiriliyor. Önceki bekleme süresi sınırı korundu.

INSERT menüsü, aynı sunum kuyruğunun farklı arayüzlerini artık tanıyor. Gerçekten farklı ya da doğrulanamayan kuyruklarda çizim engelleniyor. Bu durumu günlükte “INSERT skipped” ile arayabilirsiniz.

Yeni bir Windows DXGI zincirinde 10 bit RGB kullanan oyun renk bildirimini yapmazsa, yalnız tam aralıklı SDR çıkışı doğrulandığında ve HDR zorlanmadığında son görüntüde NR çalışabilir. Ton ve renk eşlemesi hâlâ oyunun açık SDR bildirimini gerektiriyor. DX11’de 10 bit görüntü işlenemediğinde, SDR’ye dönüşte eski kare geçmişi temizleniyor.

### Mochizuki ve eski oyunlar

Mochizuki **v0.1.2-alpha-hotfix** (`abefa733`) düzeltmeleri bu pakete dahildir. Small ve Silver OPTIMIZED ağları, ton eşleme ve kare üretimi ayarları korunur.

- Cihaz kaybında tamamlanmamış GPU işi başarılı sayılmaz. Eski cihaza ait bekleme ve önbellek kayıtları temizlenir.
- DX11’de oyun koşullu çizim kullanırken de kare kopyası alınır. Geçersiz hareket ve derinlik verileri kullanılmaz.
- 10 bit renk bilgisi her sunum zinciri için ayrı izlenir. DX12 menüsünde çizimden önce doğru komut kuyruğu denetlenir.
- Eski DX9 oyunlarında Lemmylevni’nin kendi köprüsü kullanılır. Ayrı bir DXVK kurulumu gerekmez.

- Eski 64 bit kurulumlarda kaldırıcı, kurulum kaydında adı yazan proxy DLL’sini sürüm bilgisi OptiScaler olduğunu doğruladığında kaldırır. Böylece dosya yeniden kurulumu engellemez.
- OpenSR, DX12’de bir veya iki karelik geçersiz görüntü boyutunu tolere eder. Üçüncü ardışık geçersiz karede FSR’ye geçer.
- 32 bit oyunlarda gecikme azaltma açıkken kare süresi 12 ms altına düştüğünde ön deneme beklemesi temizlenir. Geçiş yöntemleri ve güç ayarları korunur.

## Önceki sürümde yapılan değişiklikler

- **RX 9000 için hızlı ağlar.** ACO açıkken **Insert → NR → Ağ** altında Small veya Silver ağının **OPTIMIZED** sürümünü seçebilirsiniz. İlk seçimde kurulu modelden hazırlanan bu ağlar NR süresini kısaltmayı hedefler. Görüntü, varsayılan CC_SMALL_FP8 veya standart Silver’dan biraz farklı olabilir ve oyuna göre değişebilir.
- **Eski oyunlarda koyu ton basamakları.** **SDR siyah düzeyini geri yükle** ayarı (**Insert → NR → Gelişmiş → Kompozisyon**) **Otomatik** konumundayken siyaha yakın yerleri blok blok değil piksel piksel düzeltir. Daha önce **Her blok** seçtiyseniz yeni kuralı görmek için **Otomatik**’e dönün. Koyu kumaşta ve kolda görünen basamaklı lekeler azalır. Aydınlıkla karanlığın karıştığı sahnelerde siyahlar öncekinden biraz daha koyu, oyunun kendi siyahına daha yakın görünür. **Her blok**, **Yumuşak** ve **Kapalı** aynı kalır.
- **Ekstrapolasyon’da siyah.** Oyunun tam siyahı, yanındaki koyu tondan parlak çıkmaz. Karanlık sahnelerde parlak yazı ve ışık çevresindeki gri veya yeşilimsi hale azalır.
- **Eski oyunlarda gecikmeyi azalt.** 32 bit oyunlar için yeni seçenektir ve kapalı gelir. **Insert → FG → Gelişmiş → Düşük gecikme** altındadır. XeFG ile de OpenFG ile de kullanılabilir. Oyun yeni karesine, yalnız NR’yi bekleyeceği süre kadar geç başlar. Fareyi ve tuşları o kadar geç okur. Boşta süresi olmayan oyunda bir şey yapmaz. Oyunun kendi anlık takılmaları daha belirgin olabilir. Öyle olursa kapatın.
- **Çökme ve pencere düzeltmeleri.** OpenFG’de 3× ve üstü çarpanda kare üretimi dosyasını çökertebilen hata giderildi. Klasöründe iki Streamline dosyası bulunan oyunlardaki açılış çökmesi giderildi. Eski oyunlarda tam ekrandan çıkan pencere kendi boyuna döner, menü açıkken oyun kolu son konumunda kalır. HDR bilgisi takas zinciri yenilenince eskisinden taşınmaz.
- **OpenFG 0.1.4** ve **OpenSR 0.1.5** sürümlerine geçildi. İkisi de isteğe bağlıdır.
- Gecikme, VSync, kuyruk, FPS sınırı ve kare çarpanı ayarları korunur.
- **Ölçüm sınırı.** Testler yazılımsal grafik sürücülerinde ve gerçek NR modeliyle çizilmiş sahnelerde yapıldı. Gerçek ekran kartında FPS, gecikme ve görüntü henüz denenmedi.

## 2.1.18 değişiklikleri

- **Parlak kenar halelerini azalt** Sade’de karakterle arka plan arasındaki ince beyaz çizgiyi azaltır. Geniş, yumuşak ışımayı gidermez. Diğer yöntemler önceki süzgeci kullanır.
- **Ton ve renk eşleme** NR’nin değiştirdiği ışık ve rengi bölge bölge düzeltir. NR’nin eklediği ince ayrıntıyı korur. Yalnız yükseltme kullanmayan SDR oyunlarında çalışır. World at War ve Call of Duty 2 buna örnektir.
- **Kenar hareketini onar (test)** hareket verisi vermeyen eski oyunlarda XeFG’nin silah, nişangâh ve altyazı çevresinde yaptığı hataları azaltmayı hedefler. Yalnız kare üretimine gönderilen hareket verisini düzeltir.
- Bu üç ayar temiz kurulumda kapalıdır. **OpenFG 0.1.3** ve **OpenSR 0.1.4** de isteğe bağlıdır. OpenFG’yi artık 32 bit oyunlarda da kare üretimi menüsünden seçebilirsiniz. Ayarı kaydedip oyunu yeniden başlatın.
- Açılışta, çıkışta ve bazı DX11 oyunlarında görülen çökme nedenleri giderildi. FSR 4 bellek sızıntısı ve kaydedildiği hâlde geri gelmeyen dört ayar düzeltildi. Bazı Streamline oyunlarında NR yalnız sol üst köşeye uygulanıyordu. Bu sorun da düzeltildi.
- Gecikme, VSync, kuyruk, FPS sınırı ve kare çarpanı ayarları korunur.

**Bilinen eksikler.** Çok koyu bir yüzeyin önünden karakter veya silah çekildiğinde Sade’de yaklaşık üç kare açık gri şerit kalabilir. Ani ışık değişimlerinde duvarda birkaç kare açık veya yeşilimsi leke görülebilir. OpenSR ilk seçildiğinde oyun yaklaşık dört saniye donabilir.

## Kurulum ve güncelleme

1. Oyunu kapatın. ZIP dosyasının tamamını oyun klasörünün dışında, boş bir klasöre çıkarın. Eski kurulum paketiyle karıştırmayın.
2. **KUR.bat** dosyasını açın. İlk kurulumda ve önceki sürümün üzerine kurarken **1 · Kur / güncelle** seçeneğini kullanın.
3. Oyunun kendi EXE dosyasının bulunduğu klasörü seçin. Birden fazla aday varsa oyunu başlatan dosyayı seçin. Kurucu 32 veya 64 bit olduğunu otomatik belirler.
4. OpenFG ve OpenSR için kendi NVIDIA dosyalarınızı eklemek istemiyorsanız Enter ile atlayın. Mochizuki ve XeFG için bu dosyalar gerekmez.
5. 32 bit oyunda kurucu gerekirse grafik API’sini sorar. 64 bit oyunda önerilen bağlantı dosyasını Enter ile seçebilirsiniz. Başka bir mod o dosyayı kullanıyorsa farklı bir ad seçin.

**2.1.18’e dönmek için** oyunu kapatın. 2.1.18 paketinin KUR.bat dosyasını çalıştırıp aynı oyunu seçin.

**64 bit güncellemede** değişmemiş dosyalar SHA-256 ile tanınır. Aynı dosyaların tekrar yedeği alınmaz. Daha önce oluşturulmuş yedekler korunur. 64 bit kaldırma sırasında yeni kurucunun eklediği model ve bağımlılıkların içeriği doğrulanır. Sonradan değiştirilmiş dosyalar ile eski kayıtlarda kimin kurduğu belirsiz modeller ve bağımlılıklar korunur.

**İki Mochizuki modeli dahildir.** Aynı içeriğe sahip 863 ACO ve INT4 dosyasını kurucu paketteki doğrulanmış kopyadan gerekli dizinlere yazar. Kurulum için ZIP içeriğini el ile oyuna kopyalamayın. Kurulumdan sonra NR dizininde 2.324 dosya bulunur. 32 bit D3D9, D3D10, D3D11 ve OpenGL oyunlarında 64 bit bileşenler `OptiScaler64` altına kurulur. 64 bit kurulumda ikinci bir sihirbaz açılmaz. Kaldırma ve onarım için bu paketi saklayın.

- **2 · Mochizuki modellerini onar** ile eksik veya bozulmuş modelleri paketten yenileyebilirsiniz.
- **3 · Kaldır** ile kurulum kaydına göre modu kaldırabilirsiniz. Önce oyun klasörünü ve işlemi doğrulayın. 32 bit kurulumda ilk kurulum öncesi yedeklenen dosyalar geri yüklenir. 64 bit kurulumda yedek klasörleri korunur. 32 bit yedekler `Lemmylevni-yedek-*`, 64 bit yedekler `backup-amd-presr-*` altındadır.
- **4 · Çıkış** hiçbir işlem yapmadan kapatır.

## Oyun menüsü

**Insert** ile açın. NR, yükseltme, kare üretimi ve görüntü sayfalarında **Temel** ve **Gelişmiş** aynı görünüm tercihini paylaşır. Daha önce Gelişmiş kaydettiyseniz sade görünüme geçmek için Temel’i seçip ayarları kaydedin. Geniş pencerede sayfaların adı, dar pencerede NR / UP / FG / IMG / UI / ADV kısaltmaları görünür.

- **NR** sayfasında model, yoğunluk, stil ve geçiş kontrolleri bulunur. Pozlama ile model çözünürlüğü Temel görünümde Görüntü başlığındadır. F5 ayrıntıları ve deneysel HUD koruması için Gelişmiş’i seçin.
- **FG** içinde çarpan ve FPS sınırı korunur. XeFG hata ayıklama, zamanlama, gecikme ve VSync ayarları için Gelişmiş’i seçin.
- **IMG** etkin yükselticiye göre keskinlik veya doku ayarlarını gösterir. Teknik seçenekler Gelişmiş görünümündedir. Bağlantılar ve bileşen göstergeleri soldaki ADV sayfasına taşındı.

## 2.1.17 değişiklikleri

- **Vulkan kaynakları** uygun karelerde aynı görüntü görünümlerini ve bağlama kümelerini yeniden kullanır. Deneysel disk önbelleği kapalıdır. Ekran süreleri çevrimdışı olarak kaynak depodaki araçlarla incelenebilir.
- **XeFG** sonsuz görüş mesafesini normal ve ters derinlikte doğru hesaplar. D3D12 Streamline yolunda hareket ve derinlik dokularının kullanılan bölümü sol üst köşeden başlamadığında başlangıç konumu korunur.
- **XeLL** eski bir beklemenin kaydını yeni karenin kaydı saymaz. **Anti-Lag 2** için XeFG tek kareye düştüğünü ilk sunumdan önce bildirirse bu kare gerçek olarak işaretlenir. Rapor beklenmez. Çoklu sunum sırası, FPS sınırı ve gecikme ayarları korunur.
- **Test kapsamı** Bu değişiklikler otomatik testlerden geçirildi. RX 9070 XT üzerinde yeni sürümle oyun içi gecikme, FPS ve gölgelenme miktarı ölçülmedi. Frame Warp eklenmedi.
- **NR süreklilik koruması** yeni kurulumlarda otomatik çalışır. Uygun DX12 oyunlarında ara sahne veya çözünürlük geçişi sırasında hazır ağ korunabilir. Önceden kaydedilmiş `MochizukiContinuity=false` ayarı güncellemede kapalı kalır. Açmak için aşağıdaki [NR sürekliliğinin kapsamı](#nr-sürekliliğinin-kapsamı) bölümüne bakın.
- **VRAM yönetimi** sık tekrarlanan uyumlu biçim geçişlerinde bir yedek tampon seti tutabilir. GPU işi bitmişse ve yeterli bellek varsa tek yedeğin üst sınırı 200 MiB’den 256 MiB’ye çıkabilir. Bellek daralırsa önce kullanılmayan yedek bırakılır ve bütçe yeniden ölçülür.
- **Arka planda hazırlık** desteklenen Windows sistemlerinde etkin görüntü korumalarının işlem hatlarını (PSO) ilk kullanımdan önce hazırlamayı dener. Zamanında bitmeyen işler için normal oluşturma yolu kullanılır. Wine ve Proton’da bu hazırlık atlanır. Oyunun kendi shader derleme süreci değişmez.
- **Kare süreleri** için 50 ms’yi aşan aralıklar ve ilk 30 saniyelik başlangıç dönemi ayrı izlenebilir. GPU zaten tamamlamışsa gereksiz bekleme kurulmaz. XeFG, gecikme, VSync, kuyruk ve çarpan ayarları korunur.

Karşılaştırma yaparken oyunu başlatmadan önce `LEMMY_217_ADAPTIVE_VRAM=0` ortam değişkeniyle yedek sınırını 200 MiB’ye döndürebilir, `LEMMY_GUARD_WARMUP=0` ile arka planda hazırlığı kapatabilirsiniz. Otomatik davranışa dönmek için ilgili değişkeni kaldırıp oyunu yeniden başlatın.

## 2.1.16 değişiklikleri

- **Mochizuki NR** uygun RenoDX geçişlerinde iki tam yüzey kopyasını atlar. 3840×2160 boyutlu 32 bit bir yüzeyde kare başına 126,56 MiB okuma ve yazma işi azalır. Bu değer bellek kullanımındaki veya FPS'deki değişimi göstermez. Farklı boyutlarda gerçek işlem yüzeyi esas alınır.
- **Görüntü koruması** HUD hesabında daha az ortak bellek kullanır. Uygun BGRA8 karelerde gereksiz son çizim ve uyumlu RenoDX önbellek isabetlerinde tekrar bellek ayırma işlemi kaldırıldı.
- **Deneysel DX9 doğrudan okuma** varsayılan olarak kapalı. Uygun paylaşımlı bellek yolunda bir ara kopyayı atlar. Desteklenmeyen biçimlerde eski yöntem sürer. Normal kurulumda ayar değişikliği gerekmez.
- **Ayrıntı korumasının sınırı** RGB basamaklarını korumak algılanan kontrastın her zaman aynı kalacağını garanti etmez. Karma sahnelerde yerel düzeltme deneyi bir piksel değiştiğinde uzaktaki renkleri de etkileyebildiği için oyun sürümüne alınmadı. Frame Warp bu sürümde yok.

- **Eski profillerde** ton, renk, siyah ve parlak renk ayarları eski güçleriyle ve desteklendikleri biçimlerde çalışmaya devam eder. Yeni eşlemeye geçmeden bunları kapatmak için **Eski renk düzeltmelerini kapat** düğmesini kullanın. Kaydırıcıyı değiştirirseniz yeni tercihiniz öncelik kazanır. INI’deki eski satırlar 2.1.15’e dönüş için saklanır. Önceki bir geliştirme paketinde sayısal `LemmyLevelMatch` kaydedildiyse sıfır dahil bu değer geçerlidir.
- **Frame Reuse** gecikmiş NR karesini gösterirken yeni eşleme yalnızca o karenin kaynağı doğrulanırsa çalışır. Kaynak bulunamadığında o karede kaynak gerektiren düzeltmeler atlanır ve menüde uyarı görünür.
- **Karşılaştırma için tek kare kaydet** aynı menüde bulunur. Bir kez bastığınızda oyun, ham NR ve son görüntü bilgisayara kaydedilir. Oyun arayüzü de görünür. Dosyalar gönderilmez. Windows Gezgini'nde `%LOCALAPPDATA%\Lemmylevni\Kareler` yolunu açın. Yeni alt klasörde `karsilastir.html` ile üç görüntü arasında geçiş yapın. Yükseltmesiz 8 bit SDR gerekir. Foveation ve görüntüyü geciktiren kare yeniden kullanımıyla kayıt yapılmaz. Tek seferlik okuma ve kayıt ek yük oluşturabilir.
- **Cronos ve benzer DX12 oyunlarında** aynı boyuttaki iki uyumlu renk biçimi arasında geçerken GPU'nun tamamladığı bir tampon seti yeniden kullanılabilir. Yeterli bellek varsa tahmini en çok 200 MiB ek set tutulur. Bellek baskısında, ağ değiştiğinde veya 60 saniye kullanılmadığında bırakılır.
- **32 bit DX9 köprüsünde** sistem belleğinden geçen karelerin okuma, kilitleme, kopyalama ve yükleme çağrı süreleri `OptiScaler64/dx9-transfer.log` dosyasına her 600 aktarımda bir yazılır. Ölçümü kapatmak için `OptiScaler64/OptiScaler.ini` içindeki `[Dx9X86]` bölümünde `TransferTiming=0` kullanın. Bu süreler giriş gecikmesini göstermez.
- **XeFG kapanışı (upstream OptiScaler #1296).** Eski oyun köprüsünde (D3D9 ve 32 bit DX11) swapchain bırakılırken XeFG'nin swapchain'ine olan referans önce bırakılır; XeFG bağlamı pencere veya çözünürlük değişiminde ve kapanışta düzgün yok edilir.
- **32 bit DX10/DX11 köprüsü (Black Ops II gibi).** Oyun Present sırasında koşullu çizim (predication) açık bırakırsa kareyi alan kopyalar artık atlanmaz; oyunun ayarı kopyadan sonra geri konur.
- Gecikme ayarları, VSync, kuyruk, FPS sınırı, kare çarpanı ve modeller değişmedi.
- **Ölçüm sınırı** Gerçek ekran kartında oyun testi yapılmadı. Oyun içi FPS, kare süresi ve giriş gecikmesi ölçülmedi. Eşlemeyi açmak GPU’ya ek iş yükler.

## 2.1.15 değişiklikleri

- **Ölçüm.** Mochizuki'nin GPU süresi her ölçüm çifti için bir kez sayılıyor. Henüz dönmemiş, geçersiz veya hiç çalışmamış bir kayıt artık önceki süreyi yeniden saydırmıyor. Günlükte kayıt, kabul edilen, geç kalan, geçersiz ve çalışmamış ölçüm sayıları ayrı yazılıyor. Yeni ağda istatistik penceresi sıfırlanıyor.
- **D3D12 ölçümü.** NR'nin D3D12 GPU süresi günlüğe yalnız GPU'nun bitirdiği listeden giriyor. Süreklilik kararına giden değer 2.1.14 ile aynı kaldı.
- **Görüntü koruması.** Etkin karede değişmeyen sekiz D3D12 görünümü her set için bir kez yazılıyor. Bu yalnız koruma açıkken işlemci işini azaltır.
- Görüntü, gecikme ayarları, VSync, kuyruk, FPS sınırı, kare çarpanı, modeller ve kullanıcı ayarları değişmedi. Mevcut ayarlar güncellemede korunur.
- **Ölçüm sınırı:** Testler işlemcide, WARP'ta ve kurulum testlerinde yapıldı. Gerçek ekran kartında FPS, kare süresi ve gecikme ölçülmedi.

## 2.1.14 değişiklikleri

- NR'nin yükseltmesiz (Present) yolunda aynı görüntü daha az GPU işiyle üretilir. Hareket kılavuzu yalnız gerektiğinde, yapay derinlik doku başına bir kez temizlenir. 8 bit görüntüde (RGBA8 ve BGRA8) Optical Flow kareyi kopyasız okur. RGBA8 ve 10 bit SDR'de son birleştirme tek kopyadır. Ton ve renk kapalıyken HUD koruması daha hafif bir blok geçişi kullanır. Kişi koruması kapalıyken her karede hazırlık yapılmaz.
- Değişen her yol testlerde 2.1.13 ile bit düzeyinde aynı görüntüyü ve aynı kare üretimi kılavuzlarını verir. Kazanç gerçek ekran kartında ölçülmedi; büyük olasılıkla küçüktür.
- BGRA8 görüntüde son çizim, NR'nin yanıtını okumadan önce doğru kaynak durumuna alır (D3D12 doğrulamasının bulduğu eski bir uyumsuzluk). Görüntü değişmez.
- HUD koruması geçmişini yeniden başlattığı karede (ilk kare, çözünürlük değişimi, uzun bekleme, sıfırlama) henüz yazılmamış önceki kareyi okumaz. Hafif HUD geçişi yapılamazsa koruma kapanmaz, aynı karede tam blok geçişi çalışır. Görüntü değişmez.
- 32 bit köprü (Black Ops II gibi 32 bit DX11 oyunlar dahil) oyundan yalnız rengi alır; derinlik yapaydır. Bu yol da testlerde 2.1.13 ile aynı kılavuzları verdi.
- Gecikme ayarları, VSync, kuyruk, FPS sınırı, kare çarpanı, modeller ve görüntü ayarları değişmedi. Mevcut ayarlar güncellemede korunur. ASD bu pakete eklenmedi.
- **Ölçüm sınırı:** Testler işlemcide, Windows'un yazılımsal grafik işlemcisi WARP'ta ve kurulum testlerinde yapıldı. Gerçek ekran kartında FPS, kare süresi ve gecikme ölçülmedi; WARP sonuçları oyun performansı değildir.

## 2.1.13 değişiklikleri

- Eski oyunlarda D3D9 kopya sorgusu yeniden kullanılır. D3D9, D3D10 ve D3D11 köprüsü aynı işi beklerken sürücüye daha az gönderim isteği iletir. Bitişik satırlar tek seferde kopyalanır.
- XeFG, görüntü biçimi değişince eski tampon kaydına takılmaz. Aynı geçiş için yinelenen bekleme istekleri birleştirilir. 10 karelik koruma süresi aynıdır. Hareket veya derinlik verisi kesilip geri geldiğinde geçersiz geçmişin taşınması önlenir.
- Mochizuki model hazırlığında yinelenen dosya açmaları ve büyük geçici kopyalar azaltıldı. İptal edilen işlerde GPU kaynakları kullanım bitene kadar korunur.
- 8 bit SDR’de ince parlak kenarlar, duman önündeki parçacıklar ve hareketli ayrıntıların HUD sanılması için düzeltmeler yapıldı. 10 bit SDR denemesi yalnız testlerde. HDR işleme yolu aynı kaldı.
- Günlükteki `LemmyFrame213` satırları uzun kare aralıklarını gösterir. GPU süreleri sorgu yuvasına göre eşleştirilen yaklaşık değerlerdir. NR çağrı aralığı, ekranda gösterilen kare hızı veya giriş gecikmesi ölçümü değildir.
- Gecikme ayarları, VSync, kuyruk, FPS sınırı ve kare çarpanı korunur. ASD ve oyunun shader derlemesine müdahale bu paketin dışındadır.

## 2.1.12 değişiklikleri

- **NR sürekliliği.** Oyun 60 ile 30 FPS arasında geçiş yaptıktan sonra yeni hız kararlı hâle gelirse süreklilik denetimi son 32 geçerli aralığı kullanır. Ani düşüşte GPU yükü ve kare süresi sınırları geçerlidir. Kapanan veya GPU korumasıyla durdurulan NR zorla açılmaz.
- **Görüntüye dönüş.** Uygun yükseltme öncesi işlemlerde art arda çıktı kaybı tespit edilirse bir sonraki uygun denemede eski geçmiş temizlenir. Yükseltmesiz yolda bildirim gelmediyse yeni çıktı boyutu veya biçimi üç kez doğrulanır. GPU hâlâ kullanıyorsa eski kaynaklar bırakılmaz.
- **Model ve bellek.** Mochizuki önbellek kullanımındaki gereksiz işlemler azaltıldı. Bellek hesabı, girişten büyük olabilen hareket ve çıkış yüzeylerini de dikkate alır. Eski tamponlar serbest kalınca yeterli alan açıldıysa kullanılabilir model korunur.
- **İşlemci.** Modun beş ek görüntü programı paket hazırlanırken derlenir. Durum mesajları için ayrılan alan yeniden kullanılır. OptiScaler.log içindeki NR perf satırı etkin iş parçacığının sürelerini yaklaşık 15 saniyede bir özetler. İç içe ölçümler toplanmamalıdır. Gecikmeli GPU ölçümü, o sırada kaydedilen CPU zirvesiyle aynı kareye ait olmayabilir.
- **Görüntü.** Parlak kenar koruması eğri yüzeyler, ince çizgiler ve küçük parlamalar için iyileştirildi. Yükseltmesiz 8 bit SDR sahne koruması, yön değişiminde kalabilen renk izlerini ve hareketli ayrıntıların bıraktığı HUD maskelerini hedefler.
- **Ayarlar.** İşlemci, önbellek ve bellek düzeltmeleri otomatik çalışır. Görüntü ve süreklilik seçenekleri önceki tercihlerinizi izler. Gecikme, VSync, FPS sınırı, kuyruk ve çarpan ayarları korunur. Oyunların kendi shader derleme sürecine müdahale edilmez. ASD eklenmedi.

## 2.1.11 değişiklikleri

- Kısa ara sahne geçişlerinde siyah bantların aynı ölçüde ikinci kez belirmesi, hazır NR ağının devreden çıkmasına yol açabiliyordu. Geçiş süresi, GPU bütçesi ve kare ritmi uygunsa aynı ağ kullanılmaya devam eder. Koruma için mevcut süreklilik seçeneği kullanılır.
- Tekrarlayan Streamline kayıtları azaltıldı. Kaynak değişiklikleri ve eksik bağlamalar izlenmeye devam eder. NR kapandığında nedenini ve yeniden görüntü ürettiği anı ayırt etmek kolaylaştı.
- Mochizuki hazırlanırken büyük geçici bellek kopyaları ve model kilidine erişim azaltıldı. İlk modele hızla dönüldüğünde artık seçili olmayan model devreye alınmaz. Uyumlu bir model çalışıyorsa yetersiz VRAM nedeniyle reddedilen geçişte gereksiz bekleme önlenir.
- Yükseltmesiz SDR görüntü korumasında ani parlaklık ve HUD değişimlerinde eski kare katkısı kesilir. Renk doygunluğu özgün görüntüye göre düzeltilir. İsteğe bağlı hale koruması, bazı orta şiddetteki parlak kenarları da algılar.
- 2.1.10 ile aynı iki model ve ayarlar kullanılır. Gecikme, VSync, FPS sınırı, kuyruk ve kare çarpanı değişmez. Mevcut ayarlar güncellemede korunur. ASD bu pakete eklenmedi.

## 2.1.10 değişiklikleri

- **Kare üretimi.** XeFG geçersiz bir çarpan isteğini reddederse son geçerli değer korunur. Aynı değer için en az bir saniye sonra yeniden deneme yapılır. Bu sırada oyun bekletilmez. Oyun görüntü zincirini yeniden oluşturduğunda seçilen çarpan tekrar kontrol edilir. XeFG kendini kapatan bir hata verirse yeni görüntü zinciri kurulana kadar yalnızca oyunun çizdiği kareler gösterilir.
- **NR ve bellek.** Sahne geçişlerinde ve yükseltici değişiminde, ekran kartının hâlâ kullandığı kaynaklar erken bırakılmaz. Geç tamamlanan işlerin temizliği takip edilir. Aynı kuyruğun iki defa hazırlanması önlenir.
- **Kask ve nesne kenarları.** Hale koruması, NR'nin eklediği parlak çizgileri azaltırken özgün görüntüdeki yansımaları, ince çizgileri ve arayüzü korumayı hedefler. Bu düzeltme saçla veya tek bir oyunla sınırlı değildir.
- **Takılmalar.** Görüntü korumasında kullanılan beş gölgelendirici önceden derlenir. Oyunun kendi gölgelendiricilerinin derlenmesinden kaynaklanan takılmalar devam edebilir.
- **Eski oyunlar.** 32 bit köprü, pencere boyutu veya piksel biçimi değiştiğinde yeni görüntü tamponunu doğrular. Uyuşmayan kareleri kopyalamaz.
- **Kurulum.** Dosya doğrulaması ve yarıda kalan güncellemelerin geri alınması geliştirildi. Kilitli dosya yüzünden kaldırma tamamlanamazsa yeniden denemek için kurulum kaydı korunur.
- Deneysel süreklilik koruması açıkken DX12 FSR girişinde yeni bağlamın hazırlanma süresi ayrı ölçülür. Uyumlu dikey geçişte yalnızca o karedeki hazırlık süresi hesaba katılır. Oyunun kare süresi uzadıysa, son GPU ölçümleri güvenli değilse veya kaynaklar değiştiyse normal yol korunur. Günlükteki `NR continuity: selected` satırı seçimi, `enter` ve `bypass` satırları geçiş kararını gösterir.
- Uygun 8 bit eski oyunlarda, bellek ve ayrı derleme kuyruğu yeterliyse yeni Foveation ayarı hazırlanırken önceki ağ güncel görüntüleri işler. Hazırlık sırasında eski bir kareyi tekrar göstermez.
- Streamline üzerinden XeFG kullanırken eksik ve geç gelen kare işaretleri için kaynak kontrolleri eklendi. Gecikme, VSync, kuyruk ve çarpan ayarları değişmedi.
- Siyah seviyesi koruması tam siyah alanlarda tek tonluk kalıntıyı temizler. Parlak bölge ve renk koruması, zamansal filtre veya renk geçişi yumuşatma ile birlikte kullanıldığında özgün renk yönünü dikkate alır.
- Türkçe menüde kalan İngilizce etiket, açıklama ve durum metinleri düzeltildi. Aynı giriş uyarısı, durum değişmedikçe sürekli yazılmaz.
- Bu sürüm henüz fiziksel ekran kartında oyun içinde doğrulanmadı.

## 2.1.9 değişiklikleri

- Eski oyunlarda tek siyah seviyesi ayarı kaldı. Varsayılan kapalıdır. Eski profilde açıkça seçilen sahne ayarı önceliklidir. Bu seçim yoksa eski gölge ayarı devralınır. İki yöntem üst üste çalışmaz.
- Ton ve renk için 16×16 bloklar kullanılır. Önceki 8×8 seçeneği kaldırıldı. Menüden ayarları kaydedince eski iki anahtar temizlenir. HUD veya sabit alan koruması gerekmediğinde kullanılmayan işlem adımları atlanır.

- Yükseltmesiz NR, zaman aşımından sonra eski görüntü geçmişini temizler. Bekleyen çözünürlük değişimini bir kez işler. NR kapatılırsa GPU işi tamamlanmış ağ kaynaklarını serbest bırakabilir.
- XeSS için ikinci bellek alanı ayrılamadığında ilk alanın iki kez serbest bırakılması önlendi.
- Hareket ve derinlik kaynaklarına ait sabit D3D12 tanımlayıcıları kaynaklar değiştiğinde hazırlanır. Komut gönderiminde kullanılmayan bir kayıt ve ona ait kilit kaldırıldı.
- Mevcut deneysel siyah seviyesi koruması, koyu dokulardaki ince ayrıntıları korumak için aynı bölgedeki pikselleri birlikte değerlendirir. Varsayılanı kapalıdır. Gecikme, VSync, kuyruk ve çarpan ayarları korunur.

## 2.1.8 değişiklikleri

- Kare yeniden kullanımı, modu ve tekrar sayısı yalnızca Model bölümünden ayarlanır. Hızlı modun ek ayarı yoktur. İkinci ve sonraki geçişlerde birinci geçişi kullanan alanlar gizlenir.
- NR kısayolunu Arayüz sayfasındaki tuş atamalarından değiştirin. Görüntü sayfasındaki Mipmap Bias hesaplayıcısı sonucu gösterir. Elle ayarlamak için ana kaydırıcıyı kullanın.
- Gelişmiş görünümde süreklilik koruması açıkken çakışan bir ayar varsa tek bir açıklama görünür. Yükseltmesiz NR’de Foveation ile kare yeniden kullanımı arasındaki kısıt da ilgili ayarların yanında görünür. Bu açıklamalar ayarları değiştirmez. Uyarı olmaması korumanın o anda devrede olduğu anlamına gelmez.
- Temel görünümde geçiş sayısını değiştirirken diğer yöntemlerin ayarları korunur. Menüye bakmak profilinizi sıfırlamaz.
- On ayarda varsayılan değeri elle seçmek artık otomatik seçimden ayrı kaydedilir. Önceki sürümün otomatik olarak yazdığı bir değerin aslında elle seçilip seçilmediği geriye dönük anlaşılamaz.
- Özel Foveation değişikliklerinde aynı boyutlu fakat farklı örnekleme haritaları ayrılır. D3D12 beklemesi bittiğinde kare tamamlanması yeniden kontrol edilir. Sürücünün sunduğu FSR FG sürümleri değiştiğinde menü geçersiz konuma erişmez.
- Yeni NR motoru veya model eklenmedi. XeFG çarpanı, gecikme, VSync ve kuyruk varsayılanları değişmedi. Yeni sürümün fiziksel ekran kartındaki oyun performansı henüz ölçülmedi.

## NR sürekliliğinin kapsamı

**Insert → NR → Gelişmiş → Performans ve gelişmiş → Otomatik NR süreklilik koruması** seçeneğiyle denetleyin. Kalıcı olması için **Ayarları kaydet** düğmesine basın. Yeni profilde veya `[DlssNr]` bölümünde `MochizukiContinuity=auto` ise özellik otomatik çalışır. Anahtar yoksa da aynı varsayılan geçerlidir. Seçeneği açmak NR’yi veya kare yeniden kullanımını kendiliğinden açmaz.

**2.1.16’dan geçişte** eski kurucunun yazdığı `false` ile elle kapatılan ayar aynı görünür. Kurucu ikisini de korur. Açmak isterseniz menüde kutuyu işaretleyip kaydedin veya oyun kapalıyken `OptiScaler.ini` içinde `MochizukiContinuity=auto` yazın. `true` ile de tüm güvenlik denetimleri sürer.

- Koruma yerel DX12’de yükseltmeden önce, dinamik çözünürlük Otomatik ve zamansal işleme açıkken çalışabilir. 32 bit DX9 köprüsü ve yükseltmesiz NR kapsam dışındadır.
- Desteklenen geçişler yükseklik, genişlik veya her iki boyutun yaklaşık aynı oranda küçülmesi ve geri dönüşüdür. İki boyut da küçülür ve yeni boyut 30 saniye sürerse koruma kararı normal dinamik çözünürlük yönetimine bırakır. Hareket vektörlerinin işleme veya çıkış çözünürlüğünde geldiği doğrulanmalı ve biçimleri RG16F olmalıdır. Giriş değiştiğinde önceki geçişe ait geçmiş yeniden kullanılmaz.
- Kare yeniden kullanımı açıksa tek yönlü modlar desteklenir. Gerçek geçişlerde bölünmüş mod tek ağ geçişi gerektirir. Sade ve Ekstrapolasyon, kare yeniden kullanımı kapalıyken veya kayıtlı tek yönlü mod beklemedeyken sürekliliği kullanabilir. Çift yönlü modlar seçiliyse koruma devreye girmez. Uyumsuz ayarlarınız otomatik değiştirilmez.
- Karar kaynak kareleri kullanır. 30 FPS oyunda 2× kare üretimi, korumaya saniyede 30 yeni kaynak kare verir. GPU süresi, bellek payı, hazır ağ veya girişler uygun değilse koruma geri çekilir. Oyun NR girdisi göndermiyorsa bu aralık doldurulamaz. Büyük bir ağın korunması GPU süresini veya bellek kullanımını artırabilir.

Günlükteki `NR continuity: selected` satırı seçeneğin durumunu gösterir. `enter`, `leave` ve `bypass` satırları korumanın ne zaman başladığını, sonlandığını veya neden atlandığını gösterir.

## 2.1.7 değişiklikleri

- **Tek NR motoru Mochizuki.** Eski motor seçimleri Mochizuki'ye taşınır. NR'yi daha önce kapattıysanız kapalı kalır. Önceki kurulumdan kalan mod dosyaları için kurucu günlüğünü ve yedeği koruyun.
- **2.1.7’de deneysel süreklilik koruması** varsayılan olarak kapalıydı. Güncel davranış yukarıda açıklanıyor.
- Uyumlu DX12 oyunlarında yükseltmeden önce, genişlik sabitken görüntü yüksekliği küçülürse hazır ağı kullanmayı dener. İki geçişte de sahne geçmişini temizler. Önceki kareyi göstermez. Video oynatılırken oyun NR girdisi göndermiyorsa bu yöntem o aralığı dolduramaz.
- İlk sürümde dinamik çözünürlüğün Auto, zamansal işlemenin açık ve Frame Reuse’un kapalı olması gerekiyordu. İlk kapsam doğrusal R11G11B10 veya RGBA16F renk, RG16F hareket ve standart Foveation ayarlarıdır. Kişi koruması, özel ön işleme, özel Foveation, jitter düzeltmesi veya uyumsuz ayarlar kullanıldığında normal yol korunur. Ayarlarınız otomatik değiştirilmez.
- Koruma en son 32 geçerli süre örneğini, Foveation ızgarasının uyumunu ve bellek payını denetler. Ara sahne daha düşük bir FPS değerine kilitlenirse koruma bunu yük artışı olarak yorumlayıp devreye girmeyebilir. İkinci model yüklemez. Büyük ağın açık kalması, daha küçük modele geçmeye kıyasla işlem süresini ve o sahnedeki bellek kullanımını artırabilir. Ölçümler kötüleşirse koruma geri çekilir. Gerçek oyunda FPS, VRAM ve kesintisiz geçiş garantisi yoktur. Çekirdeği ve Mochizuki çalışma dosyasını birlikte güncelleyin.

## 2.1.6 kararlılık güncellemesi

- **FSR seçimi.** DX12'de doğal FP8 desteği olan kartlarda otomatik seçim, sürücü listesinde varsa FSR 4.1.2 veya daha yeni bir 4.x sürücü sağlayıcısına öncelik verir. Daha önce elle bir sürüm seçtiyseniz seçiminiz korunur. Otomatik seçime dönmek için **FFX Upscaler → Auto** seçin. Model ya da önayar doğrulanamadığında menü bunu bildirir. Bu durum tek başına FSR 3'e geçildiğini göstermez.
- **Mochizuki NR.** Yeni model için yeterli bellek yoksa uyumlu eski model korunur. Yeni model yüklenemezse eski modelle devam edilebilir. Tek Vulkan kuyruğunda yükleme sırasında NR geçici olarak durabilir. Yeni ayar ancak model hazır olduğunda devreye girer.
- **Çözünürlük geçişleri.** DX12'de yeni yükseltici etkinleştiğinde önceki FFX kaynaklarının bırakılması ertelenir. Uygun komut kuyruğu bulunduğunda GPU işlemlerinin tamamlandığı da kontrol edilir.
- **XeFG.** Kare numarası gelen DX12 Streamline girişlerinde derinlik ve hareket vektörleri ayrı denetlenir. Eksik veriden sonra geçerli bir çift geldiğinde veya görüntü boyutu değiştiğinde hareket geçmişi sıfırlanır.
- **Bellek takibi.** Doğrudan DX12 yolunda bir yükselticiyle birlikte son görüntü üzerinde çalışan Mochizuki NR kapatıldığında son kare tamamlanınca ağ serbest bırakılır. `OptiScaler.log` içindeki `LemmyNR` satırları, ölçüm mevcutsa oyun işleminin yerel bellek kullanımını gösterir.

## 2.1.5'ten gelen özellikler

- **Yükseltme bağlantısı.** Doğrudan DX12 kullanan bir oyunda 30 saniye boyunca etkin yükseltici algılanmazsa Neural ve yükseltme sayfalarında uyarı görünür. Oynanış sırasında oyunun DLSS, FSR veya XeSS seçimini kontrol edin. Bağlantı daha sonra kurulursa günlük bunu da bildirir.
- **Teşhis kaydı.** `OptiScaler.log` içindeki `LemmySR` satırları NGX, FidelityFX API, FSR 2 ve FSR 3 isteklerini ayırır. Bir istek başka bir girişten çevrilmiş olabilir. Bu satırlar oyunun menüsündeki tercihi tek başına kanıtlamaz. Ölçeklemesiz NR, yükseltici olmadan da son görüntüyü işleyebilir. Exodus Demo'daki bağlantı sorununun giderildiği henüz doğrulanmadı.
- **10 bit SDR ölçümü.** Pasif renk ölçümü artık tam aralıklı Rec.709 SDR kullanan RGB10 görüntüleri de destekler. HDR kapsam dışındadır. Günlükteki `LemmySDR` satırında `bits=8` veya `bits=10` yazar. Analiz aracı iki grubu ayrı tutar ve orta tonlar ile parlak bölgeleri ayrıca raporlar.
- **Parlak bölgeler.** 8 bit SDR için “Parlak bölgeleri ve renkleri geri kazan” seçeneği, çevresiyle birlikte belirgin biçimde kararan parlak alanları daha güçlü düzeltir. Bu deneysel seçenek varsayılan olarak kapalıdır. 10 bit ölçüm desteği bu düzeltmeyi 10 bit görüntülerde açmaz.

## 2.1.4'ten gelen özellikler

- **XeFG çarpanı artık kaydedildiği gibi açılır.** 2.0.6'dan beri menüde 2X seçilse bile ayar dosyasına "auto" yazılıyordu. World at War gibi 32 bit köprüdeki oyunlarda auto 3X demek olduğu için oyun her açılışta 3X ile başlıyordu. Seçtiğiniz çarpan artık olduğu gibi kaydedilir.
- **Menü gerçek çarpanı gösterir.** Çarpan hiç seçilmemişse (auto) kaydırıcı artık "Auto (3X)" gibi gerçekte çalışan değeri gösterir. 2X'i doğrudan seçebilirsiniz.
- **Renk ölçümü (her zaman açık, görünmez).** NR açıkken ilk 15 saniyeden sonra her 30 saniyede bir kareyi ölçer. Oyunun kendi karesi, NR'nin cevabı ve ekrana giden kare aynı noktalarda karşılaştırılır: siyah seviyesi, parlaklık, renk, renk tonu, hale ve bantlaşma. Sonuç `OptiScaler.log`'a `LemmySDR` satırı olarak yazılır.
  - Görüntüyü değiştirmez, beklemez ve ayrı bir GPU gönderimi yapmaz. Her karede GPU işi eklemez; 30 saniyede bir tek kareye küçük bir ölçüm işi eklenir.
  - Menüde ya da INI'de ayarı yoktur. Bir hata olursa o oturum için kendini kapatır ve günlüğe yazar.
  - Ölçüm 8 bit ve desteklenen 10 bit SDR görüntülerde aynı 0–255 ölçeğini kullanır.
  - Sizin bir şey yapmanız gerekmez. Bir oturumdan sonra `OptiScaler.log` dosyasını gönderirseniz renk seçeneklerinin işe yarayıp yaramadığı bu satırlardan okunur (geliştirici aracı: `arastirma/renk/pasif/review.py`).

## 2.1.x'te yeni (2.0.6'ya göre)

Hepsi kapalı gelir. Yalnız eski oyunlardaki "Upscaling olmadan NR" yolunda ve 8 bit SDR görüntüde çalışırlar.

### Görüntü ve renk koruması

**Parlak kenar halelerini azalt** seçeneği NR sayfasında Mochizuki model seçiminin yanındadır. NR’nin eklediği parlak çizgileri hedefler. Uyumlu yükseltme öncesi ve sonrası görüntülerde de çalışır. Temiz kurulumda kapalıdır.

Yükseltmesiz görüntü için diğer seçeneklere **Insert → NR → Gelişmiş → Model → Lemmylevni görüntü koruması (eski oyunlar)** yoluyla ulaşabilirsiniz. Bu korumalar NR’den sonra ve kare üretiminden önce çalışır. Oyunu yeniden başlatmadan açıp kapatabilirsiniz.

- **Ton ve renk eşleme** için kaydırıcıyı artırın. Düzeltme, aynı karedeki farklı bölgelerin ışık ve renk kaymasına ayrı ayrı uygulanır. Yüzde sıfırda kapanır. Yükseltmesiz 8 bit SDR veya tam aralıklı olduğu doğrulanmış 10 bit SDR (Rec.709, gama 2,2) gerekir.
- **Ton sadakati (0–1):** NR'nin kaydırdığı siyah seviyesini ve genel parlaklık dengesini oyunun kendi karesine geri çeker. NR'nin ince ayrıntısı kalır.
- **Renk sadakati (0–1):** Aynısını doygunluk ve renk tonu için yapar.
- **HUD koruması (0–1):** Kamera hareket ederken hiç değişmeyen arayüz piksellerine (harita, cephane, yazı) oyunun kendi pikselini koyar.
- **Dither (bantlaşma önleme):** Gökyüzü, sis ve karanlık geçişlerde basamaklanmayı önler.
- **Sabit bölgelerde titreşim azaltma (deneysel)** durağan dokulardaki titreşimi azaltır. Aşağıdaki sahne seçeneklerinden en az biri 8 bit SDR görüntüde etkinse, filtre ani değişimde eski karenin izini keser. HUD koruması da yer değiştiren bir arayüz kenarının eski konumunu bırakır.
- **Sahneye göre siyah seviyesini koru (deneysel):** NR'den sonra açılan ya da kararan düz, koyu alanları kaynağa doğru düzeltir. Sınır 5 tondur. 3×3 alandaki ortalama kayma 12 tonu geçerse komşu renkler de hesaba katılır.
- **Parlak bölgeleri ve renkleri geri kazan (deneysel):** Parlaklık kaybı düşükken düzeltme en fazla 10 seviyedir. Düz ve parlak bölgelerde yerel kayıp 24 seviyeyi aşarsa üst sınır kademeli olarak 26 seviyeye çıkar. Renk düzeltmesinin üst sınırı 7 seviyedir.

Ton veya renk kayması görürseniz önce Ton ve renk eşlemeyi tek başına deneyin. Sadece koyu veya parlak bölgelerde sorun varsa ilgili sahne ayarını seçin. Sahne ayarları yükseltme, gecikmeli kare kullanımı ve uygun olmayan renk kodlaması sırasında atlanır. Yükseltmesiz 8 bit SDR yolunda çift yönlü kare yeniden kullanımı eski bir görüntü döndürebiliyorsa ton, renk ve hale düzeltmeleri de o karede atlanır. Kayıtlı seçimleriniz değişmez.

### Kare üretimi (XeFG)

- **Ara karelerde sabit HUD'u geri yükle (deneysel):** 32 bit köprüdeki oyunlarda Insert → NR → Gelişmiş sayfasında, "Yükseltmesiz NR" açıkken "Hareket motoru" satırının altındadır.
  - Sabit ve opak arayüz parçalarını ayrı bir katman olarak XeFG'ye verir; ara karelerde HUD bulanıklaşmaz.
  - Yalnız açıldığı oturum için çalışır.
  - Tekrar eden dünya desenleri (çit, fayans) arayüz sanılıp ara karelerde donuk kalabilir.

### Kararlılık

- F5 hareket motorundaki gölgelendirici kaynaklı çökme düzeltildi. Varsayılan motor FidelityFX'tir; F5'i seçmediyseniz bu değişiklik sizi etkilemez.

## Kaldırılanlar

2.1.x test paketlerindeki şu özellikler 2.1.3'te koddan, menüden ve kurulumdan tamamen çıkarıldı:

- **Deneysel hareket düzeltmeleri:** Kenar ve ters dönüş düzeltmesi, H1, FidelityFX kenar genişletme, hareketli nesne koruması ve çift yönlü doğrulama. Yazılım GPU'sundaki ölçümlerde ara kare izlerini %1–2'den fazla azaltmadılar.
- **Kör oyun testi ve sonuç toplama aracı.**
- **Pasif SDR renk ölçümünün menü seçeneği ve test zamanlaması.** Ölçümün kendisi 2.1.4'te ayarsız olarak geri geldi.
- **Kare kaydı sürümü:** Direct3D 9 için araştırma köprüsü ve NR kare çiftleri.
- **Gecikme deneyleri** (E1–E4) ve modelsiz güncelleme paketi.

## Korunanlar

- OpenNR 0.7.2 kare üretimi çekirdeği ve isteğe bağlı HUD düzeltmesi korunur. 2.1.6'daki XeFG kontrolleri Streamline girişinde çalışır.
- F5 hareket motoru (Smooth düzeltmesi dışında), Mochizuki Frame Reuse, Mochizuki 0.1.1-alpha-hotfix düzeltmeleri, Türkçe kurucu.
- Gecikme, VSync ve kuyruk ayarları 2.0.6 ile aynı. Çarpanın varsayılanı da aynı; yalnız seçtiğiniz çarpan artık doğru kaydedilir.

## OpenFG ve OpenSR (isteğe bağlı)

OpenFG `nvngx_dlssg.dll`, OpenSR `nvngx_dlss.dll` dosyasına ihtiyaç duyar. İkisi de NVIDIA'nındır ve pakette yoktur. `KUR.bat` sorduğunda dosyanın ya da klasörünün yolunu yazın veya dosyayı pencereye sürükleyin; Enter atlar. Dosya 64 bit olmalı ve sürümü 310.x ya da üstü olmalıdır. Kaldır seçeneği kurucunun eklediği kopyaları da kaldırır.

## Test durumu

- **2.1.6.** Windows WARP testinde 4K çıkış sabitken 2558×1439 ve 1920×1080 arasında beş dakikada 177.945 geçiş ve 533.835 piksel denetimi tamamlandı. Cronos'taki çökmenin giderildiği ve NR kapatılınca geri kazanılan VRAM miktarı fiziksel ekran kartında henüz doğrulanmadı.

- **GitHub CI:** Derleme, birim testleri (çarpanın kaydedilip geri okunması dahil), kurulum ve kaldırma (Windows PowerShell 5.1, Direct3D 9 yolu dahil). Yazılım GPU'su (WARP) üzerinde görüntü koruması (sahne seçenekleri dahil), renk ölçümü (sayaçlar işlemci karşılığıyla, ölçüm açıkken ve kapalıyken çıktı baytları aynı) ve F5 hareket motoru testleri. WARP gerçek ekran kartı değildir.
- **Gerçek kart, 2.1.3:** RX 9070 XT, 1440p, Call of Duty: World at War, 38 dakika. XeFG oturum boyunca açık kaldı; 8 açma ve 7 kapama başarılı. HUD katmanı 3 dakika çalıştı, çarpan değişimlerinde sorun çıkmadı. Görüntü korumasının deneysel seçeneklerinin çoğu açıktı. Çökme kaydı yok.
- **Gerçek kart, 2.1.4:** World at War kaydında 11 pasif renk örneği bulundu. Exodus Demo kaydında son görüntüde NR çalıştı, ancak etkin yükseltme bağlantısı doğrulanamadı.
- **2.1.5:** WARP üzerinde dört sentetik parlak yüzeyde sırasıyla 26, 26, 26 ve 23 seviye geri kazanıldı. Bu değerler oyun ölçümü değildir. Gerçek kartta görüntü kalitesi, gecikme ve GPU maliyeti henüz ölçülmedi.
