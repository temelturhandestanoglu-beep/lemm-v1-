# Lemmylevni 2.1.23

## Kurulum ve güncelleme

1. Oyunu kapatın. Kişisel ayarlarınızı yedekleyin. ZIP’in tamamını oyunun dışında boş bir klasöre açın.
2. **KUR.bat → 1 · Kur / güncelle** ile oyunun asıl EXE dosyasının bulunduğu klasörü seçin. 2.1.19–2.1.22 ve test sürümlerinden geçerken de bu adımları kullanın.
3. 32 bit oyunda istenirse grafik API’sini seçin. 64 bit oyunda önerilen bağlantı dosyasını Enter ile kabul edin. Başka bir mod kullanıyorsa farklı bir ad seçin.
4. Mochizuki ve XeFG için NVIDIA dosyası gerekmez. OpenFG veya OpenSR kullanmayacaksanız ilgili soruları Enter ile geçin.
5. Oyunda **Insert** ile menüyü açın. Seçimlerin kalıcı olması için **Ayarları kaydet** düğmesine basın.

Kurucu, paket listesinin dışındaki eski dosyaları oyun klasörüne taşımaz. Eksik veya bozuk dosya uyarısı alırsanız ZIP’in tamamını yeni bir klasöre açın. 32 bit oyunda API değiştirdiğinizde kurucu önceki köprüyü yalnızca kayıtlı dosyayla içeriği eşleşiyorsa kaldırır. Başka bir moda ait dosyayı değiştirmeden önce o modun kurulumunu kontrol edin.

İki standart Mochizuki modeli dahildir. Temiz kurulumda NR klasöründe 793 dosya bulunur. Güncelleme eski ağırlık ve shader dosyalarını yalnızca önceki kurulum kaydı ve doğrulanmış içerik eşleşirse kaldırır. Değiştirilmiş dosyaları saklar. 32 bit oyunların 64 bit bileşenleri `OptiScaler64` altına kurulur.

## Onarım ve kaldırma

- Yarım kalan işlemden sonra oyun kapalıyken aynı klasörü yeniden seçin. Kurtarma sırasında çakışma bildirilirse yedekleri saklayın.
- **KUR.bat → 2 · Mochizuki modellerini onar** seçeneği eksik veya bozuk modelleri yeniler. Aynı sürümde kayıtlı OPTIMIZED dosyalarını da denetler.
- **KUR.bat → 3 · Kaldır** seçeneği kayıtlı kurulumu kaldırır. 32 bitte kullanıcı yedeklerini geri yükler. Değiştirdiğiniz dosyalar korunur. Yedek klasörlerinin adı 32 bitte `Lemmylevni-yedek-*`, 64 bitte `backup-amd-presr-*` ile başlar.

## Görüntü ayarları

**Insert → NR → Ağ** altında Small ve Silver seçenekleri bulunur. Temiz kurulum standart Small ve Gerçek geçişler ile başlar. RX 9000 serisinde OPTIMIZED için ACO gerekir. İlk kullanımda ağırlıklar yerel olarak hazırlanır. Gerekli dosyalar eksikse aynı ailenin standart ağına dönülebilir.

Mevcut Sade 2,00 görünümünü korumak için kendi ağ ve geçiş seçiminizi değiştirmeyin. **Orijinal** elle yaptığınız ayarları korur. Yeni ayarlar ilk kurulumda kapalıdır.

| Ayar | Etkisi |
|---|---|
| Dengeli Sinema ve Full N | Dengeli Sinema kontrast değişimini yumuşatır. Full N renk ve doku katkısını artırır. Profil gücü yalnız seçili profile uygulanır. |
| Hale koruması | Açık veya kapalı. NR’nin koyu dış hatlar boyunca eklediği ince ışık çizgisini geri alır. Oyunun kendi ışığı, NR’nin yüzeylerin içindeki ışığı ve çok ince nesneler kalır. Gerçek aşamalarda, Sade’de ve Ekstrapolasyon’da aynı kural çalışır. 2.1.22’nin **Çift taraflı** seçeneği kaldırıldı: haleyi azaltmıyor, açık renkli duvarlara ışık ekliyordu. Onu kullanan profillerde Hale koruması açık gelir. |
| Ten ve parlaklık koruması | Modelin ten maskesini kullanır. Sonraki kareleri de etkileyebilir. |
| Yükseltme sonrası otomatik ayrıntı | İşlem noktasını yükseltme sonrası seçip kaydedin ve oyunu yeniden başlatın. Ayrıntı kararlılığı Otomatik olmalı. Geçerli hareket verisi gerekir. Yükseltmesiz 32 bit son görüntü yolunda çalışmaz. |

Ayrı elle görünüm ayarlarında hale sürgülerini değiştirdiyseniz Orijinal bu değerleri korur. Hale korumasını açık ve kapalı kıyaslarken sürgüleri sabit tutun. Profil gücünü sıfırlamak bağımsız korumaları kapatmaz.

### Titreşim filtresi (Boiling Filter)

**NR → Gelişmiş → Mochizuki → Zamansal** altında yer alır. Varsayılan 0,00 ile kapalıdır. Sabit bir sahnede NR kaynaklı titreşim varsa önce 0,20 gücü deneyin. Kalıcı olması için ayarları kaydedin. Kaydırıcıyı sıfıra getirmek veya yanındaki sıfırlama düğmesini kullanmak filtreyi kapatır.

Hareket verisi yoksa uygulanmaz. Özellikle hızlı kamera dönüşlerinde kenarları ve ince ayrıntıları kontrol edin. Güç arttıkça iz veya yumuşama görebilirsiniz. Filtre iki ek GPU işlemi ve altı doku kullanır. Komşu değerleri aynı piksel grubunda paylaşır. Sıfır güçte filtre için hesaplama gönderilmez. Gecikmeli kare yeniden kullanımını sınırlayabilir.

### Hareket izi azaltma (#503)

**NR → Gelişmiş → Mochizuki → Zamansal** altında Titreşim filtresinin yanındaki kutuyu işaretleyin. Varsayılan olarak kapalıdır. Kalıcı olması için **Ayarları kaydet** düğmesine basın. Kutuyu temizlemek ve yeniden kaydetmek seçimi kaldırır.

Yalnızca Silver Optimized çalışırken, zamansal geçmiş ve derinlik kullanımı açıkken etkilidir. Güncel hareket verisi ve oyundan gerçek derinlik gerekir. Filtre, hareket eden bir nesnenin arkasında yeni görünen yüzeylerde NR etkisini birkaç kare azaltır. Sade 2,00 değerini değiştirmeden aynı kamera hareketini önce tek başına, sonra Titreşim filtresi 0,20 ile deneyin. Ayrıntı kaybı veya parıldama görürseniz kutuyu kapatın.

Bir ek GPU işlemi ve üç doku kullanır. Güncel kare gerektiği için gecikmeli kare yeniden kullanımını sınırlayabilir. Modeli veya gecikme ayarlarını kendiliğinden değiştirmez.

### Kişi koruması

**Standart kurulumda bu seçenek kapalıdır.** KUR.bat, kişi algılama yardımcısını, ONNX Runtime’ı ve kişi modellerini kurmaz. Mochizuki model onarımı da bu dosyaları yüklemez. Program bunları internetten indirmez. Kişi koruması olmadan Sade 2,00, ten ve pozlama ayarlarınızı kullanabilirsiniz.

**İsteğe bağlı yerel kurulum**

1. Oyunu kapatın. Eşleşen 2.1.23 kaynak ağacında, Visual Studio’nun x64 geliştirici komut isteminde `tools\build-person-worker.cmd` çalıştırın. Windows SDK ve C++20 destekli MSVC gerekir. Komut yalnızca `exports\release-local\person-model\person-worker.exe` üretir.
2. Oyunun kullandığı 64 bit OptiScaler DLL’sinin yanında `person-model` klasörünü oluşturun. Standart 64 bit kurulumda bu klasör oyunun EXE dosyasıyla aynı dizinde, 32 bit köprü kurulumunda `OptiScaler64\person-model` altında bulunur. Yardımcıyı buraya kopyalayın.
3. Kullanım hakkınız olan CPU x64 `onnxruntime.dll` dosyasını (C API 23 veya üstü, referans 1.23.2) ve seçtiğiniz modeli aynı klasöre yerleştirin. ONNX Runtime için uyumlu Microsoft Visual C++ x64 çalışma zamanı da gerekir. Sistemde yoksa Microsoft’un uygun yeniden dağıtılabilir paketini kullanın. Yerel CRT kurulumu için kaynak ağacındaki `third_party/onnxruntime/README.md` listesine ve lisansına uyun. Oyunun DLL dosyalarını değiştirmeyin.
4. Oyunu başlatıp **Insert → NR → Gelişmiş → Mochizuki → Kişi koruması** altında modeli seçin. **Kişi dosyalarını tekrar kontrol et** ile dosya durumlarını okuyun. Korumayı açıp **Ayarları kaydet** düğmesine basın. Dosyayı onardıktan sonra yeniden kontrol edin. Yeniden kontrol ve model değişimi önceki maskeyi bırakır, yeni sonuç gelene kadar görüntüye eski maske taşınmaz.

| Seçim | Gereken dosya | Lisans |
|---|---|---|
| PP-HumanSeg, varsayılan | `pphumanseg.onnx` | Apache-2.0 |
| YOLO11n-seg | `yolo11n-seg.onnx` | AGPL-3.0 |
| YuNet, yalnız yüzler | `yunet.onnx` | MIT |

Yardımcı GPL-3.0, ONNX Runtime MIT kapsamındadır. Microsoft çalışma zamanı kendi yeniden dağıtım koşullarına tabidir. Kaynak sürümlerini, boyutları ve SHA-256 değerlerini kaynak ağacındaki `third_party/onnxruntime/README.md` ile karşılaştırın. Yalnızca seçilen model gerekir. Yerel kullanım, dosyaları başkasına dağıtma izni vermez. Dağıtım yapacaksanız ayrı lisans, bildirim ve varsa karşılık gelen kaynak kod sağlama koşullarını inceleyin.

**Ne zaman çalışır?** Yalnız yükseltme öncesinde, güvenilir hareket ve derinlik verisiyle çalışır. Yükseltme sonrası ve son görüntü yolunda istek oluşmaz. Sade, kişi koruması için tek geçiş sayılır. Kişi gücü 1,00 ve ayrıntı 1,00 iken maske de kapalıysa işlem etkisizdir. Denemek için yalnız kişi gücünü geçici olarak 0,80 yapabilir veya maskeyi gösterebilirsiniz. Bu, Sade 2,00 gücünden bağımsızdır. Birden çok gerçek geçiş varsa maskeli alanda ilk geçişin sonucu korunur.

**Hazır** mesajı yardımcı sürecin modeli yüklediğini gösterir. Son örnekte geçerli maske uygulandığında ayrıca bildirilir. Geç, yanlış boyutlu veya eski modele ait bir maskeyle koruma uygulanmaz. Dosyalar okunabildiği hâlde süreç duruyorsa x64 mimarisini, model ve yardımcı sürümlerini ve Visual C++ çalışma zamanını kontrol edin. Bu bileşen kullanıcı tarafından kurulduğu için kaldırırken yalnız kendi eklediğiniz dosyaları silin.

## Geçiş modu

**Insert → NR → Geçiş modu** listesinden bir yöntem seçin. Kalıcı olması için **Ayarları kaydet** düğmesine basın. Temel görünümde Gerçek geçişler, Sade ve Ekstrapolasyon yer alır. Önceden seçtiğiniz gelişmiş yöntem de etkinse görünür. Yedi yöntemin tamamı gelişmiş görünümde bulunur.

| Seçenek | Nasıl çalışır? | Ayar |
|---|---|---|
| **Gerçek geçişler** | Temiz kurulumun varsayılanıdır. Model her karede seçtiğiniz sayıda art arda çalışır. | Başlangıçta 1, karşılaştırma için 2 |
| **Sade** | İki aşamayı sırayla yeniler. | 1,00–3,00. 2,00 önceki görünümü korur. |
| **Ekstrapolasyon** | Tek geçişte oluşan değişikliği güçlendirir. Hareket sırasında Sade’de iz görürseniz karşılaştırın. | 1,00–3,00. İlk düzenlemeden sonra Sade ve Ekstrapolasyon ayrı hatırlanır. |
| **Geri besleme** | Hareketle hizalanan önceki değişimi kullanır. | 1,00–8,00. Gelişmiş menüde hale sınırı ve ince ayrıntı bulunur. |
| **Karma** | Güncel karedeki değişimle hareket geçmişini birlikte kullanır. | 1,00–8,00. Hale sınırı ve ince ayrıntı Geri beslemeden bağımsızdır. |
| **Düzenleme gücü** | Modelin mevcut karede yaptığı değişikliği doğrudan ölçekler. Ek hareket vektörü gerektirmez. | 0,00–4,00. 1,00 modelin kendi etkisidir. |
| **Dönüşümlü** | Eski birinci ön ayarı kullanır. Her aşamanın ayrı geçmişi vardır. İlk karede ve sıfırlamada aşamaların tümü, sonra her karede sıradaki aşama çalışır. | 2–8 geçiş. Varsayılan 3. Yüksek değerler bellek kullanımını ve ilk kare maliyetini artırabilir. |

Geri besleme, Karma ve Dönüşümlü için geçerli hareket vektörü yoksa o karede tek normal geçiş çalışır. Hızlı yöntemlerde kare yeniden kullanımı durur. Gerçek geçişlere döndüğünüzde kaydettiğiniz tercih yeniden geçerlidir.

Eski ortak güç değeri ilk düzenlemeye kadar iki yöntemde de kullanılır. Örneğin Sade’yi 2,00 ve Ekstrapolasyonu 2,60 yapıp kaydederseniz Sade’ye döndüğünüzde değer 2,00 olur. İki yöntemin tekrar son etkin değeri kullanması için gelişmiş geçiş ayarlarında **Ortak güce dön** düğmesine basıp kaydedin.

Önceki sürümlerde seçtiğiniz Sade, Ekstrapolasyon ve Gerçek geçişler korunur. Eski profillerde saklı hızlı yöntemler kendiliğinden açılmaz. Ortak Hızlı menüde yoktur. Menüye bakmak seçimlerinizi değiştirmez.

## OpenFG, XeFG ve OpenSR

- **OpenFG** için `nvngx_dlssg.dll`, **OpenSR** için `nvngx_dlss.dll` gerekir. İkisi de paketin dışındadır. KUR.bat istediğinde 64 bit, 310.x veya daha yeni kendi dosyanızın yolunu girin. Kurucu dosyayı kabul etse de çalışma zamanı daha yeni sürüm isteyebilir.
- **Insert → FG → Gelişmiş → Düşük gecikme** bölümünde OpenFG için sürücü yanıtını kontrol edin. Kabul edilen bir istek, fareden ekrana gecikmenin azaldığını kanıtlamaz. 4×–6× takılma koruması bazı koşullarda sürücü beklemesini geçici olarak kapatabilir.
- **Insert → FG → Gelişmiş → XeFG → Sahne değişimi algılama** seçeneğinde Otomatik, yüklü XeFG sürümünün varsayılanını korur. Elle seçimi 0,70 ile başlar. Duyarlılık 0 ile 1 arasındadır. Değer yükseldikçe XeFG kesmeleri daha kolay algılar ve hızlı dönüşlerde de ara kare üretimini atlayabilir. Kaydedip oyunu yeniden başlatın. Otomatik’e dönmek için aynı adımları izleyin. Desteklenmeyen veya kabul edilmeyen bir eşik menüde bildirilir.
- **Eski oyunlarda gecikmeyi azalt** 32 bit oyunlarda hem OpenFG hem XeFG ile kullanılabilir. Varsayılanı kapalıdır. Oyun, sonraki kareyi NR için bekleyeceği süre kadar geç başlatır. Boş süre yoksa devreye girmez. OpenFG menüsü kapandığında zamanlama yeniden ölçülür.
- **Kenar hareketini onar (test)** yalnız kare üretimine gönderilen hareket kopyasını değiştirir. Eski DX9 oyunlarından gerçek derinlik veya nesne hareketi elde etmez.
- **Ara karelerde sabit HUD’u geri yükle** XeFG için deneyseldir. Tekrarlayan dünya desenleri arayüz sanılıp donuk görünebilir.

- OpenSR 0.1.6 için yerel Vulkan yolu ayrı seçilir. L veya M ağırlıkları bulunmazsa kullanılabilen K modeli denenir. Menüde kayıtlı tercihinizi ve çalışan modeli ayrı görebilirsiniz. OpenFG 0.1.5 desteklenmeyen sürücü biçiminde devre dışı kalır.

### Yükseltmesiz NR ile OpenFG

**FG → Gelişmiş** bölümünde giriş olarak **OptiFG**, çıkış olarak **OpenFG** seçin. Son görüntü seçimini ve gerekirse `OptiScaler.ini` dosyasında `[FrameGen]` bölümünü denetleyin. NR kutusunu tek başına değiştirseniz bile uyumsuz bir seçim, kaydetmeden önce bildirilir. **Ayarları kaydet** ile kaydedin, oyunu yeniden başlatın ve **Etkin ayarlar** altında oturum yoluna bakın. Seçilen yol, ara kare üretiminin doğrulandığı anlamına gelmez.

| Yol | Gereken seçim |
|---|---|
| DX12 veya DX11 → DX12 köprüsü | `OpenFGFinalImage=true` ve Mochizuki |
| 32 bit oyunun 64 bit DX12 yardımcısı | `OpenFGFinalImage=auto` yeterlidir. Açıkça kapatırsanız bu izin verilmez. |
| Vulkan Native | `OpenFGVulkanNative=true`. `OpenFGFinalImage` Otomatik veya Kapalı kalabilir. Uyumlu aygıt ve hesaplama kuyruğu gerekir. |
| Vulkan’da DX12 çocuk penceresi | `OpenFGVulkanFinalImage=true`, `OpenFGFinalImage=true` ve Mochizuki. Native önce denenir. |
| Doğrudan DX9, DX9 → DX12 köprüsü veya OpenGL | Son görüntüde OpenFG desteklenmez. Desteklenen sunum biçiminde XeFG kullanılabilir. |

Yükseltici çalışırken Vulkan’da `OpenFGVulkan=true` veya `OpenFGVulkanNative=true` gerekir. OptiFG ve normal FSR FG çıkışı yükseltmesiz NR ile kullanılamaz. Oyun kendi DLSSG girişini sağlıyorsa OpenFG sağlayıcısı oyunun üretim anahtarını izler. HUD yeniden birleştirme seçimi bağımsızdır.

## Ölçüm ve önce/sonra

**Ölçüm** ile başlatın. Menü kapandıktan sonra 3 saniye bekleyin ve 90 saniye aynı sahneyi oynayın. Ölçüm’e tekrar basarak durumu görebilir, iptal edebilir veya sonucu kopyalayabilirsiniz. Üreticinin bildirdiği kareler monitörde görülen kare sayısını garanti etmez. 32 bit oyunlarda ölçüm yardımcı sürece aittir.

**NR → Önce / sonra çizgisi** özgün görüntüyü solda, işlenmiş görüntüyü sağda gösterir. Çizgiyi menü açıkken sürükleyin. Kare ve renk eşleşmesi doğrulanmazsa menü sebebini belirtir ve tam görüntü korunur. İki araç da başlangıçta kapalıdır.

## Oyun menüsü

**Insert** ile açın. NR, yükseltme, kare üretimi ve görüntü sayfalarında **Temel** ve **Gelişmiş** aynı görünüm tercihini paylaşır. Daha önce Gelişmiş kaydettiyseniz sade görünüme geçmek için Temel’i seçip ayarları kaydedin. Geniş pencerede sayfaların adı, dar pencerede NR / UP / FG / IMG / UI / ADV kısaltmaları görünür.

- **NR** sayfasında model, yoğunluk, stil ve geçiş kontrolleri bulunur. Pozlama ile model çözünürlüğü Temel görünümde Görüntü başlığındadır. F5 ayrıntıları ve deneysel HUD koruması için Gelişmiş’i seçin.
- **FG** içinde çarpan ve FPS sınırı korunur. XeFG hata ayıklama, zamanlama, gecikme ve VSync ayarları için Gelişmiş’i seçin.
- **IMG** etkin yükselticiye göre keskinlik veya doku ayarlarını gösterir. Teknik seçenekler Gelişmiş görünümündedir. Bağlantılar ve bileşen göstergeleri soldaki ADV sayfasına taşındı.

## NR sürekliliğinin kapsamı

**Insert → NR → Gelişmiş → Performans ve gelişmiş → Otomatik NR süreklilik koruması** seçeneğiyle denetleyin. Kalıcı olması için **Ayarları kaydet** düğmesine basın. Yeni profilde veya `[DlssNr]` bölümünde `MochizukiContinuity=auto` ise özellik otomatik çalışır. Anahtar yoksa da aynı varsayılan geçerlidir. Seçeneği açmak NR’yi veya kare yeniden kullanımını kendiliğinden açmaz.

**Eski kurulumlarda** eski kurucunun yazdığı `false` ile elle kapatılan ayar aynı görünür. Kurucu ikisini de korur. Açmak isterseniz menüde kutuyu işaretleyip kaydedin veya oyun kapalıyken `OptiScaler.ini` içinde `MochizukiContinuity=auto` yazın. `true` ile de tüm güvenlik denetimleri sürer.

- Koruma yerel DX12’de yükseltmeden önce, dinamik çözünürlük Otomatik ve zamansal işleme açıkken çalışabilir. 32 bit DX9 köprüsü ve yükseltmesiz NR kapsam dışındadır.
- Desteklenen geçişler yükseklik, genişlik veya her iki boyutun yaklaşık aynı oranda küçülmesi ve geri dönüşüdür. İki boyut da küçülür ve yeni boyut 30 saniye sürerse koruma kararı normal dinamik çözünürlük yönetimine bırakır. Hareket vektörlerinin işleme veya çıkış çözünürlüğünde geldiği doğrulanmalı ve biçimleri RG16F olmalıdır. Giriş değiştiğinde önceki geçişe ait geçmiş yeniden kullanılmaz.
- Kare yeniden kullanımı açıksa tek yönlü modlar desteklenir. Gerçek geçişlerde bölünmüş mod tek ağ geçişi gerektirir. Sade ve Ekstrapolasyon, kare yeniden kullanımı kapalıyken veya kayıtlı tek yönlü mod beklemedeyken sürekliliği kullanabilir. Çift yönlü modlar seçiliyse koruma devreye girmez. Uyumsuz ayarlarınız otomatik değiştirilmez.
- Karar kaynak kareleri kullanır. 30 FPS oyunda 2× kare üretimi, korumaya saniyede 30 yeni kaynak kare verir. GPU süresi, bellek payı, hazır ağ veya girişler uygun değilse koruma geri çekilir. Oyun NR girdisi göndermiyorsa bu aralık doldurulamaz. Büyük bir ağın korunması GPU süresini veya bellek kullanımını artırabilir.

Günlükteki `NR continuity: selected` satırı seçeneğin durumunu gösterir. `enter`, `leave` ve `bypass` satırları korumanın ne zaman başladığını, sonlandığını veya neden atlandığını gösterir.

## Yükseltmesiz görüntü ve renk koruması

Yükseltmesiz görüntü için diğer seçeneklere **Insert → NR → Gelişmiş → Model → Lemmylevni görüntü koruması (eski oyunlar)** yoluyla ulaşabilirsiniz. Bu korumalar NR’den sonra ve kare üretiminden önce çalışır. Oyunu yeniden başlatmadan açıp kapatabilirsiniz.

- **Ton ve renk eşleme** için kaydırıcıyı artırın. Filtre, NR’nin değiştirdiği ışığı ve rengi bölge bölge düzeltir. İnce ayrıntıyı korumayı hedefler. Yüzde sıfırda kapanır. Yükseltmesiz 8 bit SDR veya tam aralıklı olduğu doğrulanmış 10 bit SDR (Rec.709, gama 2,2) gerekir.
- **Ton sadakati (0–1)** NR’nin kaydırdığı siyah seviyesini ve genel parlaklık dengesini oyunun kendi karesine geri çeker. NR'nin ince ayrıntısı kalır.
- **Renk sadakati (0–1)** aynı işlemi doygunluk ve renk tonu için yapar.
- **HUD koruması (0–1)** kamera hareket ederken hiç değişmeyen arayüz piksellerine (harita, cephane, yazı) oyunun kendi pikselini koyar.
- **Dither (bantlaşma önleme)** gökyüzü, sis ve karanlık geçişlerde basamaklanmayı önler.
- **Sabit bölgelerde titreşim azaltma (deneysel)** durağan dokulardaki titreşimi azaltır. Aşağıdaki sahne seçeneklerinden en az biri 8 bit SDR görüntüde etkinse, filtre ani değişimde eski karenin izini keser. HUD koruması da yer değiştiren bir arayüz kenarının eski konumunu bırakır.
- **Sahneye göre siyah seviyesini koru (deneysel)** NR’den sonra açılan ya da kararan düz, koyu alanları kaynağa doğru düzeltir. Sınır 5 tondur. 3×3 alandaki ortalama kayma 12 tonu geçerse komşu renkler de hesaba katılır.
- **Parlak bölgeleri ve renkleri geri kazan (deneysel)** seçildiğinde parlaklık kaybı düşükken düzeltme en fazla 10 seviyedir. Düz ve parlak bölgelerde yerel kayıp 24 seviyeyi aşarsa üst sınır kademeli olarak 26 seviyeye çıkar. Renk düzeltmesinin üst sınırı 7 seviyedir.

Ton veya renk kayması görürseniz önce Ton ve renk eşlemeyi tek başına deneyin. Sadece koyu veya parlak bölgelerde sorun varsa ilgili sahne ayarını seçin. Sahne ayarları yükseltme, gecikmeli kare kullanımı ve uygun olmayan renk kodlaması sırasında atlanır. Yükseltmesiz 8 bit SDR yolunda çift yönlü kare yeniden kullanımı eski bir görüntü döndürebiliyorsa ton, renk ve hale düzeltmeleri de o karede atlanır. Kayıtlı seçimleriniz değişmez.


## Bilinen sınırlar

Sade’de çok koyu yüzey açıldığında birkaç kare açık gri şerit, ani ışık değişiminde renk izi görülebilir. OpenSR ilk seçildiğinde kısa bir duraklama olabilir. Yazılım testleri fiziksel karttaki FPS, gecikme ve iz miktarını ölçmez.

[Geçmiş sürüm notları ve eski oyun testleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/dd839d9acdb689e766eead7059a1ec4104eaaed1/lemmylevni/OKU.md)
