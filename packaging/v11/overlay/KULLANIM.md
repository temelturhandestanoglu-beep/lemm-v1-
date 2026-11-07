# Lemmylevni 1.1 kullanım kılavuzu

Bu çıktı **geliştirme teslimidir**. Yeni Windows ikilileri çapraz derlendi;
gerçek Windows kurulumu ve oyun/GPU kabulü tamamlanmadı. Doğrulama kapsamı
teslimattaki test raporunda, kaynak ve dosya kimlikleri `BUILD-INFO.json`
dosyasında kayıtlıdır.

## Başlangıç

Paketi ayrı bir klasöre çıkarın ve **KUR.bat** dosyasını açın. Oyun çalışırken
kurulum, güncelleme, kaldırma ve geri alma yapılmaz. Oyunun asıl EXE dosyasını
seçin; oyun başlatıcısı farklı bir klasörde bulunabilir.

KUR.bat aynı giriş noktasından kurulum/yükseltme, bileşen bilgileri, bileşen
güncelleme, önceki sürüme dönüş, ilk yedeği geri yükleme, kaldırma ve yarıda
kalan işlemi kurtarma seçeneklerini sunar. **GERI-AL.bat** önceki sürüme dönüşü,
**KALDIR.bat** kaldırmayı doğrudan açar.

İlk kurulumdan önce mevcut dosyalar yedeklenir. Yedek klasörünü
`lemmylevni-h024-history` oyun klasöründe tutun. Bu klasör doğrulanmış ilk
dosyaları, işlemden önceki sürümleri ve kesinti kurtarma kayıtlarını içerir.
Yedekleri elle silmek geri alma ve kaldırma işlemlerini engeller.

Türkçe karakter ve köşeli parantez içeren dosya yolları desteklenen yol işleme
sözleşmesinin parçasıdır. Dosya sistemi bağlantıları ve yeniden yönlendirilmiş
yönetilen dosyalar güvenli kurulum için reddedilir.

## Bağımsız çalışma modları

| Seçim | Sinir ağıyla görüntü işleme | XeMFG |
|---|---|---|
| Mevcut ayarları koru | Önceki tercih korunur; temiz kurulumda açık | Önceki tercih korunur; temiz kurulumda kapalı |
| Yalnız sinir ağıyla görüntü işleme | Mochizuki NR açık | Kapalı |
| Yalnız XeMFG | Kapalı; NR modeli gerekmez | Açık |
| İkisi birlikte | Mochizuki NR açık | Açık |

Yalnız XeMFG modunda son görüntüyü alan ortak yol açık tutulur. Bu seçim geçerli
hareket verisi veya gerçek ara kare üretildiği anlamına gelmez. Oyundaki tanılama
panelinden SDK kabulünü, hareket verisini, üretilen/sunulan kareleri ve engel
nedenini ayrı ayrı izleyin. Ölçülemeyen bir değer başarı sayılmaz.

Mod değişimi kalite tercihini, model seçimini veya kayıtlı MFG çarpanını
sıfırlamaz. Oyun içindeki değişiklik yeniden başlatma gerektiriyorsa menüdeki
uyarıyı izleyin. Kurucu dosya değiştirirken oyun kapalı olmalıdır.

## Yerel NR modelleri

Paket NVIDIA model ağırlıklarını veya kapalı model DLL dosyalarını dağıtmaz.
NR seçildiğinde var olan yerel FP8/INT4 dosyaları SHA-256 ile doğrulanır.
Eksik model varsa desteklenen, size ait yerel NVIDIA NR model DLL dosyasını
seçin. Model çıkarıcı yalnız bu yerel kaynağı okur; ayrı bir NR sağlayıcısı
kurulmaz veya yüklenmez.

Kayıtlı model tercihi korunur. FP8 modeli hazırken klasik model bulunmaması,
FP8 kullanımını gereksiz yere durdurmaz. INT4 için doğrulanmış klasik model ve
gerekli yardımcı dosyalar aranır; eksik dönüştürme sonucu kurulmaz. Model
hazır değilse NR kurulumu oyun dosyaları değiştirilmeden durur. Yalnız XeMFG
kurulumu model hazırlamaya bağlı değildir.

Dosya hazırlığının başarılı olması GPU çıkarımının, ACO yolunun veya oyun
görüntüsünün doğrulandığı anlamına gelmez.

## Bileşenler ve sürüm bilgileri

**Bileşen sürümleri** seçeneği OptiScaler çekirdeği, Mochizuki çalışma zamanı,
MFG Unlocker, XeFG SDK, XeLL SDK, sinir ağı modelleri ve 32 bit köprülerin
sürümünü, kayıtlı SHA-256 kimliğini ve diskteki doğrulama durumunu gösterir.
Eksik/bozuk/mimarisi yanlış dosyalar ayrı hata olarak bildirilir. OpenRR bu
pakette uygulanmış bir modül değildir ve **Desteklenmiyor** olarak gösterilir.

Bir bileşen birden çok dosyadan oluşabilir. Bileşen kimliği, sıralanmış göreli
dosya yolları ile her dosyanın SHA-256 kimliğinden hesaplanır. Ayrıntılı dosya
kimlikleri çalışma zamanı altındaki `OptiScaler/components.json` kaydındadır.
Bu JSON dosyasını elle değiştirmeyin.

## Güvenli bileşen güncelleme

KUR.bat içinden **Bileşen güncelle** seçin ve ayrı bir klasördeki
`component-update.json` bildirimini gösterin. Bildirimdeki her dosyanın boyutu,
SHA-256 kimliği, mimarisi, DLL dışa aktarma sözleşmesi ve bileşen bağımlılıkları
denetlenir. Güncelleme yalnız seçilen bileşenin sahip olduğu dosyaları değiştirir.
INI ayarları, model kaynak kaydı ve MFG kullanıcı ayarları güncelleme yükü olarak
değiştirilemez. Tüm paketi yeniden kurmak gerekmez.

Bu 1.1 serisinde MFG Unlocker **1.7.0**, XeFG **1.3.1.78**, XeLL **1.3.2.10**
ve üç x86 proxy doğrulanmış dosyalara sabitlenmiştir. Çökme işçisi önceki
teslimde mevcuttu; x64 yardımcı host bu teslimin kaynak kimliğiyle yeniden derlenmiştir;
tam kaynak ve SHA-256 kimliği paket bildirimiyle eşleşmek zorundadır.
Aynı sürümün doğrulanmış dosyaları
onarılabilir; farklı sağlayıcı sürümü bu uyumluluk sözleşmesiyle kabul edilmez.
Yeni ABI veya yeni dosya yerleşimi ayrıca geliştirme ve doğrulama gerektirir.

Yerel ZIP veya doğrudan HTTPS indirmesi de desteklenir. İkisinde de beklenen
SHA-256 zorunludur. Dosya önce `.partial` olarak tamamlanır; hash eşleşmeden
arşiv açılmaz. Eksik indirme, arşiv dışına çıkan yol, bağlantı, yinelenen dosya
adı ve aşırı boyut reddedilir. HTTPS yönlendirmeleri otomatik izlenmez; doğrudan
dosya adresi kullanın. Otomatik bir üçüncü taraf sürüm deposu tanımlı değildir.

SHA-256 dosya bütünlüğünü gösterir. Yayıncı kimliğini veya gerçek Windows/GPU
uyumluluğunu tek başına kanıtlamaz. ABI ve dışa aktarma kontrolü de oyun testi
yerine geçmez.

## Yeni NR kompozisyonu: kaynak ayrıntısını koru

**Kaynak ayrıntısını koru**, aynı karenin kaynak görüntüsü ile Mochizuki'nin
işlenmiş sonucunun küçük komşuluklardaki parlaklık yapısını karşılaştırır.
Kaynakta bulunan ince yapı model sonucunda kaybolmuş veya tersine dönmüşse
sınırlı bir düzeltme uygular. Renk kanallarına ortak bir kazanç uygulandığı
için modelin doğrusal renk oranları korunur. Bu işlem kaynakta olmayan ayrıntı
üretmez; kaynaktaki gürültü veya tırtıklı kenarı da koruyabilir. Daha belirgin
etki, daha iyi görüntü olarak kabul edilmemelidir.

Seçenek NR sayfasında bulunur ve varsayılanı **Kapalı**dır. Başlangıç gücü
**0.75**; izin verilen aralık **0–1**'dir. Kapalı veya sıfır güçte önceki NR
sonucu doğrudan devam eder. Mevcut ayar dosyalarında yeni anahtarların
bulunması gerekmez. Türkçe görünüm profillerine dâhildir; **Ayarları Kaydet**
ile sonraki açılışa taşınabilir. Teknik INI anahtarları `[DlssNr]` bölümündeki
`NrSourceDetail` ve `NrSourceDetailStrength` alanlarıdır.

İlk uygulama yalnız **yerel DirectX 12 Present** yolunda, güncel model işi
ve SDR/sRGB kodlaması doğrulandığında etkinleşir. Float doku biçimi tek başına
bu doğrulama değildir. HDR, bilinmeyen renk kodlaması, API köprüleri, Vulkan
ve yükseltici öncesi/sonrası yollar bu özelliği uygulamaz. İşleme yolu,
pozlama, model, geçiş, Fast veya MFG tercihi seçeneği açınca değiştirilmez.
Desteklenmeyen bir yolda kutunun açık olması hesabın çalıştığını göstermez.

İşlem mevcut model sonucu ve varsa artık görüntü sabitlemesinden sonra,
LUT'tan önce uygulanır. Yeni bir zamansal geçmiş, ağ çalıştırması veya toplam
GPU süre sayacı eklemez. Mevcut zamansal işlemler kendi ayarlarına göre devam
eder. Kaynakların tamamlanma kanıtı alınamıyorsa ilgili işleme bağlamı yeniden
kullanılmaz; belirsiz işi tamamlanmış göstermek yerine işlem durdurulur.

Gerçek kalite değerlendirmesi için Film dâhil **bütün LUT katmanlarını**
kapatın ve XeMFG'yi kapalı tutun. Aynı koşullarda NR kapalı, önceki NR ve bu
seçenek açık NR durumlarını ayrı kaydedin. Sabit ve hareketli görüntü için
ayrıntılı kayıt tablosu **NR-GORSEL-KABUL.md** dosyasındadır. Bu pakette gerçek
Windows/RX 9070 XT/oyun karşılaştırması yapılmış değildir.

## Mevcut Film renk ve ton LUT'u

Önceki teslimde eklenen özgün **33³** renk tablosu görüntünün renk ve tonlarını
değiştirir. Tablo doğrudan çekirdeğe gömülüdür; ayrıca dosya indirmeniz veya kullanıcı
LUT klasörünüzü değiştirmeniz gerekmez. Yeni NR modeli veya Lecram'ın dosyası
değildir. Lecram/ShortFuse gösterimindeki yüz, doku ve ışık değişikliklerinin
birebir eşlendiği iddia edilmez.

1. Oyun içindeki NR sayfasında **NR Sonrası LUT** bölümünü açın.
2. **Film renk ve ton LUT’unu ekle** düğmesine basın. Yeni katman listenin
   sonuna eklenir; mevcut katmanlarınız, sıraları ve genel açık/kapalı tercihi korunur.
3. Genel anahtar kapalıysa **LUT zincirini etkinleştir** kutusunu açın.
   Bu kutu listedeki bütün açık katmanları etkinleştirir.
4. Yeni katmanın **Güç** değeri başlangıçta **0.75** olur. **0** bu katmanı
   atlar, **1** tam dönüşümü uygular; aradaki değerler karışımdır.
5. Karşılaştırma için yalnız Film katmanının **Katman açık** kutusunu değiştirin.
   NR modeli, geçişler ve XeMFG sabit kalsın. Bu bir renk karşılaştırmasıdır;
   LUT'u kapatmak NR ağını durdurmaz.
6. Sonraki açılışta da kullanmak için **LUT ayarlarını kaydet** düğmesine basın.

En fazla dört katman kullanılabilir. Dolu yığında veya Film zaten ekliyken yeni
kopya oluşturulmaz. **Film eklemesini geri al**, yalnız bu oturumda eklenen ve
sonradan düzenlenmemiş Film katmanını kaldırır. Kuvvet, girdi, açık/kapalı
durumu veya sıra değişikliği yaptıysanız bu katman size ait kabul edilir;
otomatik geri alma onu silmez. İsterseniz katmanın **Kaldır** düğmesini
kullanabilirsiniz. Tam görünüm profili yüklemek eski ekleme geri alma kaydını
sonlandırır. Diğer kullanıcı katmanlarına yapılan düzenlemeler korunur.

### Renk uzayı ve destek sınırı

Film tablosu **SDR/sRGB** için hazırlanmıştır. Normal son görüntü SDR yolunda
başlangıç seçimi **Görüntü değerleri (dönüşüm yok)** olur. Yalnız gerçekten
doğrusal Rec.709 girdi kullanan bir yolda **Doğrusal Rec.709 görüntü / sRGB LUT**
seçilmelidir. Float doku biçimi tek başına doğrusal renk anlamına gelmez.

HDR/PQ veya bilinmeyen kodlama mevcut koruma gereği atlanır; HDR ayarınız
kendiliğinden değiştirilmez. LUT, mevcut mimaride geçerli NR sonucu sonrasında
çalışır; NR kapalıysa bağımsız renk filtresi çalıştırmaz. LUT alanının dışındaki
değerler tablo sınırına sıkıştırılır. Yeni GPU süre sayacı eklenmemiştir.

Ton eğrisi nötr grileri, siyah/beyaz uçlarını ve gri rampasının sırasını korur;
renk doygunluğu renk bölgesine göre ölçülü değiştirilir. Yüz tanıma, yeniden
ışıklandırma, ayrıntı üretme veya uzamsal keskinleştirme yapmaz. Gerçek
RX 9070 XT/oyun görüntüsü, kalite tercihi ve performans etkisi doğrulanmamıştır.

`LUT-Ornekleri/Lemmylevni_Film_33.cube`, aynı tablonun isteğe bağlı veri
kopyasıdır. Gömülü görünümü kullanırken bu dosyayı ayrıca katman olarak eklemek
aynı dönüşümü iki kez uygular. Kendi LUT'unuz gibi kullanmak isterseniz etkin
host yanındaki `LUTs` klasörüne elle koyup **Yeniden Tara** seçebilirsiniz;
yerleşik görünüm için bu işlem gerekmez.

Eksik veya bozuk etkin kullanıcı LUT'u hazırlanamazsa son geçerli görüntü
yığını ve ayarlar korunur. Kaydetme hatasında önceki INI dosyası korunur;
ekranda geçici olarak uyguladığınız görünümün kalıcı kaydı yapılmış sayılmaz.

## Mochizuki görünüm profilleri ve karşılaştırma

Oyun menüsündeki **Görünüm profilleri** bölümünde Türkçe adla kaydetme,
yükleme, dışa aktarma ve önceki ayarlara dönme bulunur. Profiller çekirdeğin
yanındaki `Profiller` klasörüne, dışa aktarılan dosyalar `Profiller/Disa-Aktar`
altına yazılır. Başka oyundan alınan profil dosyasını `Profiller` içine koyup
**Profilleri yenile** düğmesiyle listeleyebilirsiniz. Dosya model veya LUT
ağırlıklarını içermez. Etkin model/LUT eksikse profil uygulanmaz ve mevcut
seçimler korunur.

Profil; model, Fast, görünüm, zamansal işleme, LUT ve odaklı işleme ayarlarını
kapsar. Çalışma modu, sağlayıcı, DLL yolu ve oyunun hareket/derinlik kalibrasyonu
değiştirilmez. Yükleme anında uygulanır; ağ/Fast ayarları dosyaya yazılır.
Host ve LUT seçimlerinin sonraki açılışta da korunması için kendi
**Ayarları Kaydet** ve **LUT ayarlarını kaydet** düğmelerini kullanın.

Her LUT katmanının **Katman açık** anahtarı kuvvetten bağımsızdır. Kapatılan
katmanın dosyası, kuvveti ve sırası korunur. Genel LUT anahtarı bütün katmanları
geçici olarak etkisizleştirir. Bu yolun mevcut SDR kapsamı korunur; HDR LUT
doğrulaması tamamlanmış değildir.

**Model Sonucunu Göster**, mevcut Mochi/RenoDX görüntü zincirindeki bir
karşılaştırma önayarıdır. Etkin kalan işlemler menüde gösterilir. Tekrar
basıldığında yalnız sonradan değiştirmediğiniz alanlar önceki durumuna döner.
Bu önayar yeni kaynak ayrıntısı seçeneğini de geçici olarak kapatır; sonradan
yaptığınız düzenlemeyi geri alırken ezmez. Ham ağ tensörü veya işlem görmemiş
görüntü iddiası taşımaz. Görüntü katkısını kapatmak ağ çalışmasını durdurmakla
aynı değildir.

## Tanılama ve çökme kaydı

**Ayarlar → Türkçe tanılama raporu** bölümündeki düğme, çekirdeğin yanındaki
`Lemmylevni-Raporlar` klasörüne tek ZIP oluşturur. Günlükler, ayarlar, tam
dosya kimlikleri ve mevcut ölçüm kanıtları boyut ve süre sınırlarıyla toplanır.
Kişisel adlar ve klasör yolları maskelenir; ZIP kendiliğinden gönderilmez.
Ölçüm kaydı kapalıysa eksik değerler ölçülmüş gibi doldurulmaz. Bellek
dökümleri ZIP'e eklenmez.

Çökme kaydının dosya işleri ayrı bir işçide yürütülür. Güvenli modül ömrü için
çekirdek süreç boyunca yüklü kalır; oyun çalışırken DLL boşaltıp yeniden
yüklemek desteklenmez. Güncelleme veya kaldırma öncesinde oyunu ve yardımcı
hostu kapatın. Çökme kaydının gerçek Windows davranışı ayrıca doğrulanmalıdır.

## Geri alma ve kurtarma

**Önceki sürüme dön**, en son başarılı bileşen güncellemesinden ya da
yükseltmeden hemen önceki dosyaları geri getirir. Ardışık güncellemelerde her
işlem bir önceki sürüme döner. Güncel kullanıcı ayarları korunur. Güncellemeden
sonra değiştirilmiş bir bileşen dosyası varsa üzerine yazılmaz; çakışan yol
gösterilir. Dosyayı ayrıca yedekleyip beklenen sürümü geri koyduktan sonra
işlemi yeniden deneyin.

İlk kurulumdan önce etkin bir sürüm yoksa önceki sürüme dönüş, ilk kurulumdan
hemen önceki yedeği geri getirir. **İlk kurulum öncesine dön** her zaman ilk
işlem öncesindeki bütün yönetilen dosyaları geri yükler. **Kaldır** eski
kurulum kayıtları da doğrulanarak asıl oyun dosyalarına döner. Bu iki işlem
sonrasındaki kullanıcı dosyaları işlem yedeğinde tutulur.

İşlem yarıda kesilirse sonraki kurulum/güncelleme/geri alma komutu önce
`pending.json` kaydını denetler ve tamamlanmamış işlemi geri alır. Ayrıca
**Yarıda kalan işlemi kurtar** seçeneği vardır. Yedek veya günlük doğrulaması
başarısızsa bilinmeyen dosyaların üzerine yazılmaz.

## API ve mimari sınırı

Tablodaki girişler **kaynakta bulunan çalışma yollarını** gösterir. Bütün
satırlarda gerçek Windows, GPU ve oyun kabulü henüz doğrulanmamıştır.
Kurucu yerleşiminin başarılı olması bu kabulün yerine geçmez.

| Oyun yolu | NR | Yalnız XeMFG / birlikte | Temel koşul |
|---|---|---|---|
| x64 DirectX 9 | Kaynakta yol var | Kaynakta koşullu yol var | DX9→DX12 köprüsü; MFG için pencere/kenarlıksız pencere gerekir |
| x64 DirectX 10 | Kaynakta yol var | Etkin köprü doğrulanmadı; destek iddiası yok | D3D10 aygıtı mevcut DX11→DX12 MFG köprüsünden dışlanır |
| x64 DirectX 11 | Kaynakta yol var | Kaynakta koşullu yol var | D3D11↔D3D12 paylaşımı, biçim ve fence kabulü |
| x64 DirectX 12 | Kaynakta yol var | Kaynakta koşullu yol var | XeFG kabulü, geçerli kaynaklar ve sunum zinciri |
| x64 OpenGL | Kaynakta yol var | Kaynakta koşullu yol var | GL↔D3D köprüsü ve ayrı yardımcı sunucu |
| x64 Vulkan GPU paylaşımı | Kaynakta yol var | Kaynakta koşullu yol var | Uygun kuyruk/paylaşım, tek swapchain ve bu yoldaki yükseltici kısıtları |
| x64 Vulkan CPU okuma geri dönüşü | Kaynakta yol var | Bu geri dönüş yolunda yok | CPU okuma geri dönüşü yalnız NR için |
| x86 DirectX 9 | Proxy→x64 host yolu var | Host üzerinden koşullu yol var | Sabit d3d9.dll ve x64 D3D11 yardımcı host |
| x86 DirectX 10/11 | Proxy→x64 host yolu var | Host üzerinden koşullu yol var | Sabit dxgi.dll ve x64 D3D11 yardımcı host |
| x86 OpenGL | Proxy→x64 host yolu var | Host üzerinden koşullu yol var | Sabit opengl32.dll ve x64 D3D11 yardımcı host |
| x86 DirectX 12 / Vulkan | Yok | Yok | Taşıyıcı uygulanmamış; seçim reddedilir |

Mevcut otomatik MFG denetimi `XeFG_Dx12` ve onu kullanan köprülerde uygulanmıştır.
OpenGL/Vulkan'ın ayrı yardımcı sunucuları mevcut elle seçilen çarpan düzenini
korur. x86 host son görüntüyü taşır; oyun motorunun gerçek derinlik/hareket
verisini taşıdığı varsayılmaz. Optik akıştan tahmin edilen hareket ve gerçek
derinlik yokken kullanılan sentetik derinlik, motorun gerçek rehber verisi
olarak etiketlenmez.

x64 DX9 için `d3d9.dll`, OpenGL için `opengl32.dll`, DX10/11/12 için DXGI
girişi kullanılır. x64 Vulkan yükleme girişi aşağıdaki koşullara tabidir.

32 bit EXE'nin API'si kesin belirlenemiyorsa kullanıcı DX9, DX10/11 veya OpenGL
yolunu açıkça seçer. 64 bit EXE'de birden çok grafik yolu veya Vulkan yükleme
girişi varsa kurucu seçim ister. Vulkan için yalnız gecikmeli import yeterli
değildir; uygun yükleme girişi yoksa kurulum reddedilir. Çekirdek dosyası
`vulkan-1.dll` adıyla kurulmaz. Hiç grafik API kaydı bulunamayan
oyunlarda dinamik yükleme olasılığı nedeniyle mevcut DXGI yerleşimi korunur
ve yükleme yolunun doğrulanamadığı gösterilir. Aynı EXE SHA-256 kimliğine ve
aynı yerleşime sahip doğrulanmış eski kurulum, yalnız bu kestirim nedeniyle
engellenmez; bu yükseltme API/GPU desteği kanıtı değildir.

İsteğe bağlı `LemmylevniPresentationObserver.exe` pakette varsa native
çekirdeğin yanında kurulur; 32 bit oyunlarda konumu `OptiScaler64` klasörüdür.
Yardımcı program pakette yoksa temel kurulum devam eder ve gözlemci bileşeni
kurulu gösterilmez. Dosyasının bulunması gerçek sunum ölçümü yapıldığı
anlamına gelmez; ölçüm oyun içinden ayrıca başlatılır.

Yanlış API'yi elle seçmek ilgili oyunun desteklendiği
anlamına gelmez. Desteklenmeyen yola başarılı kurulum etiketiyle destek
garantisi verilmez.

## Komut satırı

Aşağıdaki yollar örnektir; gerçek oyun ve paket yolunu kullanın. Teknik
parametre ve INI anahtarlarının adları çevrilmez.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\installer\h024\install.ps1 -Target 'D:\Oyun [Türkçe]\Game.exe' -Mode mfg
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\installer\h024\install.ps1 -Target 'D:\Oyun [Türkçe]\Game.exe' -Action status
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\installer\h024\install.ps1 -Target 'D:\Oyun [Türkçe]\Game.exe' -Action update -UpdatePath 'D:\Güncelleme'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\installer\h024\install.ps1 -Target 'D:\Oyun [Türkçe]\Game.exe' -Action rollback
```

ZIP için `-UpdatePath 'D:\Bilesen.zip' -UpdateSha256 '<64 haneli SHA-256>'`,
HTTPS için `-UpdateUri 'https://sunucu.example/Bilesen.zip' -UpdateSha256
'<64 haneli SHA-256>'` eklenir. Yerel model kaynağı `-ModelDll`, hazırlanmış
model klasörü `-Models`, model kaynak kaydı `-ModelSource` ile belirtilebilir.

Kurucunun metinleri `installer/tr-TR.json` dosyasında merkezî olarak yönetilir.
Dil dosyası yüklenemediğinde tek sabit Türkçe kurtarma iletisi kullanılır.
Windows'un standart dosya seçme penceresindeki sistem düğmeleri ve lisansların
özgün metinleri işletim sistemi/üçüncü taraf kapsamındadır; çevrilmiş gibi
gösterilmez. Paketin kendi başlıkları, açıklamaları, seçenekleri ve hata
iletileri Türkçedir.
