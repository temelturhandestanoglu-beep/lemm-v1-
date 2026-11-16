# Lemmylevni 1.6.4 D1-preview — Daniel entegre önizleme

Yeni kurulum ve mevcut kurulumu yükseltmek için ZIP'in tamamını kullan. Bu tam kurulum paketi R4'ün F5 kurtarma davranışını ve mevcut NR/ANR/XeFG bileşenlerini taşır. Paket sürümü `1.6.4`, ürün etiketi `1.6.4-lemmylevni`, derleme kimliği `D1-preview` olur. **Daniel'in gerçek Windows/GPU/oyun kabulü tamamlanmadığı için kararlı sürüm değildir.** CPU simülasyonları oyun FPS'si veya görüntü kalitesi sonucu sayılmaz.

1. Oyunu ve ona bağlı OptiScaler işlemlerini kapat. ZIP'in tamamını bir klasöre çıkar.
2. `KUR.bat` dosyasını çalıştır ve oyunun ana EXE dosyasını seç. Black Flag için `AC4BFSP.exe` seçilir. Mevcut kurulumu yükseltirken aynı modla devam et.
3. Oyunda menünün sol üstünde `Lemmylevni 1.6.4` görünür. XeMFG → ANR → Daniel DLSS MFG seçimi aynı menüdedir.
4. Önceki kuruluma dönmek için oyunu kapatıp `GERI-AL.bat`; tam kaldırma için `KALDIR.bat` kullan.

Komut satırı:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\installer\h024\install.ps1 -Target "D:\Oyunlar\Black Flag\AC4BFSP.exe" -Action install -Mode auto
```

32 bit oyunun D3D9, DXGI veya OpenGL proxy DLL'i oyun köküne; x64 yardımcı host, çekirdek ve çalışma dosyaları `OptiScaler64` klasörüne yerleşir. Kurucu seçilen EXE ve mimariyi doğrular. Mevcut INI, ANR INI, kullanıcı model dosyaları ve ilgisiz oyun dosyaları yükseltme ve geri almada korunur. Eksilmiş paket çalışma dosyalarını onarmak için aynı paketle `KUR.bat` yeniden çalıştırılır. Kaldırma, mevcut ilk kurulum snapshot'ı politikasını uygular.

## Bu sürümde

- Daniel DLSS MFG ayrı provider olarak eklenir. Hostun kendi NR'si kapalıdır; Mochizuki NR mevcut modun yolundan çalışır. R4 F5 shader'ı ve mevcut diğer motorların model/ağırlıkları korunur.
- Optimize klasik FP8 ağının tanılama kimliği mevcut `CLASSIC=2` ailesinde bildirilir; gerçek INT4 kimliği `4` kalır. Ağ seçimi, geçiş sayısı ve ABI yerleşimi değişmez.
- `SONUC.txt`, XeFG SDK hata ve uyarı sayılarını ayrı yazar. JSON alanları, özgün `InvalidMotion`, onarım sayaçları, bilinmeyen gruplar ve temiz test kabul koşulları korunur.
- Çekirdek, x64 host, üç x86 proxy ve Mochizuki NR runtime aynı nihai temiz commit'ten yeniden derlenir. ANR B18'in 21 dosyalı seti, shader/model/ACO/RenoDX varlıkları korunur. Derleme kimlikleri ve tam kaynak listeleri pakette bulunur.

CoD2 için kullanıcı R4'te `Interleaved=3/Fast=0` durumunda düşük FPS gördüğünü, ardından **Fast Passes** seçimine geçince düzeldiğini bildirdi. CoD2'de bu belirti varsa Fast Passes seçimini dene. Yeni Fast oturumunun günlüğü olmadığı için bu gözlemden bir FPS yüzdesi veya diğer oyunlar için başarı sonucu çıkarılmaz. Yükseltme mevcut kullanıcı ayarını korur; global varsayılan değiştirilmez.

R4'ün Black Flag/RX 9070 XT oyun gözlemi tarihsel kanıttır. Yeni 1.6.4 ikililerinin fiziksel oyunda sınandığı, belirli FPS kazancı sağladığı veya sıfır ghosting verdiği söylenmez.

## Daniel'i aynı mod menüsünden kullanma

İki giriş düzeni vardır: **Input OptiScaler → Output Daniel DLSS MFG** ve **oyunun FSR FG girişi → Output Daniel DLSS MFG**. FSR 3.0 ve ortak FSR FG girişleri ayrı kimliklerini korur. FSR FG girdisi olmayan eski oyunda o giriş seçilerek veri oluşturulamaz; mevcut OptiScaler taşıması/F5 kullanılır. Menüde bir yolun seçilebilmesi gerçek oyun kabulü değildir.

1. Mevcut resmi **NeuralHub v0.9.0-pre3 runtime ve içe aktarılmış FG model verisi** kullanılmalıdır. Ayrı NeuralHub uygulamasını veya menüsünü açmak gerekmez. Bu pakette Daniel/NVIDIA çalışma zamanı veya ek model ağırlığı dağıtılmaz.
2. Otomatik keşif önce çekirdek DLL'in bulunduğu dizindeki `DanielMFG/runtime/neuralhub_host.dll` ve `DanielMFG/data/index.ini` yollarına, sonra mevcut NeuralHub kurulumunun kayıtlı yollarına bakar. İçe aktarılmış verinin `[fg]` kaydı ve gerçek model dosyası birlikte gerekir; yalnız host DLL'i yeterli değildir.
3. Farklı konum kullanıyorsan menüde **Daniel DLSS MFG - gelişmiş yollar** altında RuntimePath için hostun klasörünü, DataPath için mevcut `index.ini` dosyasının klasörünü yaz. Dosya adını yolun sonuna ekleme. Ayarları kaydet.
4. **Daniel DLSS MFG** düğmesini seç, ayarı kaydet ve oyunu yeniden başlat. Daniel'den başka motora geçerken de yeniden başlat. İstenen ve çalışan motor ayrı gösterilir.
5. Menüdeki Daniel durumunu kontrol et. Dosya/model/ABI/başlangıç hatasında başka motor Daniel adıyla çalıştırılmaz. `Evaluate kabul edildi` CPU API sonucudur; ekranda kaç yeni kare gösterildiğinin kanıtı değildir.

Uyumlu host kimliği: 12.127.744 bayt, SHA-256 `5f807877e0a148a293fa6327c308de2ce198266004fe7bd6d5ed401ac37d3b2b`. Başka sürüm otomatik olarak kabul edilmez. Modelde `index.ini` içindeki SHA-256 gerçek dosyaya karşı doğrulanır. Özel Daniel ayarları `DanielMFG/store/settings.ini` ve `DanielMFG/neuralhub.ini` içinde oluşturulur; kullanıcının genel NeuralHub ayar dosyası değiştirilmez.

Kaynakta bağlanan yollar D3D12 ve mevcut D3D9/D3D11→D3D12/32 bit host taşımasıdır. **Native Vulkan FG, Vulkan/OpenGL x64 son görüntü ve D3D10 x64 FG için Daniel sunumu uygulanmış değildir.** Bu yollar menüde açıkça engellenir. İlk Present'te hostun doğru swapchain/queue eşleşmesini kurması ve gerçek ara kare üretmesi Windows üzerinde doğrulanmayı bekler. NR, F5, HUD ve gecikme özellikleriyle bütün kombinasyonların oyun kabulü de açık kalır.

## Oyun testi ve rapor

1. Oyunu aç, sağlayıcıyı (XeMFG, ANR veya Daniel), F5 ve görüntü ayarlarını seç. Daniel seçimini değiştirdiysen önce oyunu yeniden başlat. Oynanabilir sahnede yükleme bittikten sonra başla.
2. Gelişmiş menüdeki `Türkçe tanılama raporu` alanında `Oyun testini başlat` düğmesine bas.
3. Menüyü kapat. En az 60 saniye, tercihen 2–3 dakika sorunun yaşandığı sahnede oyna. Sağlayıcıyı, FG/F5/NR durumunu ve XeFG çarpanını test sırasında değiştirme; diğer görüntü ayarlarını da sabit tut.
4. Menüye dönüp `Testi bitir ve sonucu yaz` düğmesine bas. Bu işlem ölçüm toplamlarını dondurur ve yerel tanılama ZIP'ini oluşturur.
5. Önce `SONUC.txt` dosyasını oku. İnceleme için ZIP'in tamamını paylaş; `Rapor.json` ve günlükler ayrıntılı kanıttır. Dosya kendiliğinden gönderilmez.
6. Diğer sağlayıcı veya NR modu için ayrı bir test başlat. Aynı sahne, çözünürlük ve ayarları kullan.

32 bit kurulumda rapor genellikle `OptiScaler64/Lemmylevni-Raporlar` altında oluşur. Geçerli yol menüde gösterilendir; normal x64 kurulumda çekirdek DLL'in yanındadır. ZIP yazımı başarısız olursa tamamlanan ölçüm bellekte tutulur; oyunu kapatmadan raporu yeniden oluşturabilirsin.

Kısa, yarıda kesilmiş, ayarları değişmiş veya kanıtı eksik test olumlu temiz sonuç olarak gösterilmez. SDK sunum FPS'si bağımsız ekran tarama ölçümü değildir. ANR/Daniel SDK FPS'si kaynak FPS'ye bölünerek kesin ara kare sayısı çıkarılmaz. Daniel sayaçları ANR'den ayrıdır; olmayan ölçüm bilinmiyor kalır. `InvalidMotion` ile resetin aynı kayıtta bulunması tek başına nedensellik kanıtı değildir. SDK hataları/uyarıları ve bilinmeyen gruplar ayrıca değerlendirilir.

Otomatik son-kare kaydı varsayılan olarak açıktır; en fazla son 512 kareyi ve bir düşüş olayını tutar. Bütün test sayaçları bu halkadan ayrıdır. CPU bekleme süresi GPU çalışma süresi olarak yorumlanmaz.

`OLCUM.md` kapsamı; `BUILD-INFO.json`, `TEST-SONUCLARI.json`, `evidence/1.6.4/` ve `installer/release-manifest.json` kaynak ve dosya kimliklerini açıklar. R3 belgeleri `Tarihsel/1.6.3/` altında, daha eski geçmiş kendi dizininde korunur.
