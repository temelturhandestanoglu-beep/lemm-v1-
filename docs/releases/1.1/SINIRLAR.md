# 1.1 Base R5 — doğrulanan kapsam ve açık koşullar

## Oyun ve donanım sonucu

Bu paketin hazırlanması sırasında gerçek Windows, fiziksel AMD GPU ve oyun çalıştırılmadı. Derleme, CPU davranış testleri, hata enjeksiyonları, yazılımsal Vulkan ile çalışabilen kontroller ve gerçek kurucu işlemleri ayrı kanıtlardır. Bunlar gerçek sürücü kabulünün yerine geçmez. `stable_release_accepted`, `windows_gpu_verified` ve ölçülmemiş performans alanları bu yüzden `false` kalır.

## Kaynak yolları

Bu paket resmî v0.1.0-hotfix'in seçilmiş Mochi düzeltmelerini taşır. Bütün upstream paket bileşenlerinin değiştirildiği anlamına gelmez: OpenRR ve yeni OptiScaler nightly sağlayıcı düzeni, Linux/standalone kurucu değişiklikleri ve Documents'a otomatik kök taşıma bu alımın parçası değildir. Paketlenen embedded native yolun hareket bariyeri ayarı mevcut doğru host okuyucusundan gelir. Hotfix'in süreye dayalı eski kaynak bekletmesi yerine ürünün mevcut gerçek GPU tamamlanma denetimi korunur.

Hotfix’in yeni boyut normalizasyonu ve çıktı alt dikdörtgeni için oluşturma izni şartı alınmadı. Gerçek yerel host gövdeleriyle yapılan karşılaştırmada, izin alanı eksikken çıktı konumunu sıfırlamak ve canlı `ExtendedLimits` yerine diskteki ayarı okumak mevcut davranışı bozuyordu. Önceki sürümde de bulunan, ters boyutların varsayılan ayarla yorumlanmasındaki ve değerlendirme sırasında boyut alanları eksik kaldığında kullanılan boyut geçmişindeki host/native farkları bu alımda çözülmüş sayılmaz.

Mochi 0.1.0 resmî yolu ile Lemmylevni uyumluluk yolu aynı anda yeni GPU işi kabul etmez. Yol veya yapısal ayar değişirken eski işin tamamlanması beklenir. Doğrulanmış canlı uyumluluk kontrolleri mevcut oturumun sonraki kare ayarına alınır. Tamamlanması ispatlanamayan kaynak serbest bırakılmaz; geçiş bekleyebilir veya açık bir hata gösterebilir. Sadece kare sayısı ya da geçen süre, GPU tamamlanması sayılmaz.

Native çekirdek, etkin çalışma dönemi boyunca host tarafından doğrulanmış tek bir ayar kopyasını okur. Dosya düzenlemesi ve model kısayolu yeni dönemi talep eder; önceki GPU işi devam ederken yeni model araya alınmaz. Doğrulanmış model ve shader dosyaları o dönem boyunca değiştirmeye karşı açık tutulur.

Resmî katman, Frame Reuse ve Passthrough ayarlarının çalışma yolu açıkça belirtilir. Uyumluluk yoluna özel Neural Detail tercihi korunur; desteklemediği resmî yolda uygulanmış gibi gösterilmez. Eski Experimental ve INT4 Mixed seçenekleri R2'de kaldırılmıştır; aynı ailedeki resmî modele yapılan göç ayrı bir davranış değişikliğidir.

Yeni dört sekmedeki denetimler ayar isteğini kaydeder. Resmî çalışma yolunun etkinleşmesi, oyunun gerekli hareket/derinlik girdilerini verdiği veya seçilen yöntemin o karede çalıştığı anlamına gelmez. Canlı giriş/çalışma durumu resmî pencerenin Engine data ve Status bölümlerindedir. 1.04 ile kaynak ve paket eşitliği, yeni çekirdeğin fiziksel oyunda aynı sürede çalışacağı iddiası değildir.

## Resmî işlevlerin kendi koşulları

- Frame Reuse, resmî kaynağın desteklediği Present yolunda, geçerli hareket verisi ve eşlenmiş gecikmeli girdilerle çalışır. Interleaved ile birlikte kullanılamaz. Kaynağın desteklemediği ReShade yolu bu pakette destekleniyor diye sunulmaz.
- D3D12, D3D11 ve Vulkan yolları oyunun sunduğu kaynaklara, kaynak durumlarına ve sürücü yeteneklerine bağlıdır. Eksik girdiler sessizce uydurulmaz.
- Bazı resmî ayarlar oyun yeniden başlatılmasını gerektirir. Arayüzdeki bu gereksinim kaldırılmamıştır.
- Resmî optimize INT4 düzeyleri korunur. Eksik, bozuk veya yanlış hash taşıyan seçili ağırlık kullanılmaz.
- F5'in önceki kararsız yolları korunmuştur. Resmî ekran görüntüsü F5'i devralmaz.

## NR sürekliliği ve tanılama sınırı

R5, native HUD/UI kaynak eşleşmesi ve ana/native XeFG SDK kabulü üzerinde çalışır. Pozitif uyarının kabul edilmesi, interpolasyonun gerçekten üretildiği anlamına gelmez; son sunum durumu ve kare sayısı ayrı izlenir. Frame Reuse varsayılan olarak kapalı kalır. Frame Reuse'a özel düzeltmeler kapalı kullanımın genel F5 veya Daniel NR sorunlarını çözmüş gibi yorumlanmamalıdır.

R4'ün yüksek hassasiyetli ACO taşıyıcısı ve native Frame Reuse düzeltmeleri kaynak/API düzeyinde yeniden üretilen hatalara dayanır. Kontrollü sağlayıcı cevapları, gerçek XeFG DLL'sinin kabulü değildir. Kaynak testinde ayrıca açık bir sıra sorunu yeniden üretilmiştir: isteğe bağlı UI kaynağı ilk kez sabitler gönderildikten sonra gelirse, önceden gönderilmiş reset kararı bu geç girdiyi kapsayamaz. Zorunlu hareket/derinlik geçmişinin düzeltilmesi bu ayrı UI durumunu çözmüş sayılmaz. Geç gelen HUD/UI girdileri için eksiksiz kabul iddiası yoktur. Fiziksel sürücünün kuyruk davranışı ayrı doğrulama ister. Düzeltmeler bekleme bütçesini, model çözünürlüğünü veya genel kare üretimi varsayılanını değiştirmez.

R4'te açık kalan aynı doku yuvasına ait farklı kimliklerin reset kaydını ezmesi R5'te tam ID takibiyle düzeltilmiştir. Takip en çok 256 bitmemiş fallback kimliği tutar; sınır aşılırsa bağlam açıkça iptal edilene veya kapanana kadar reset sürer. Yeni ve eski reset kaydının callback sırasında karışması da sürüm kimliğiyle engellenir. Bu kapasite koşulu kalıcı FPS kazancı iddiası değildir. Başarılı sabit çağrısına ait kare hiçbir zaman Present edilmez veya iptal edilmezse, o kare için ayrılan sınırlı rehber yuvası bağlam temizlenene kadar korunabilir; bu, daha sonraki yakalamaları atlatıp resetli karelere yol açabilir. Sadece geçen süre veya kare sayısı, GPU tamamlanması kabul edilerek koruma kaldırılmaz.

R2 oturumunda NR atlamaları ve aynı modelin yeniden kurulması görüldü; kullanıcı oyunu kendisi kapattığını belirtti. R3, CPU testlerinde yeniden üretilen gereksiz oturum kapatma ve FFX kaynaklarını tekrar oluşturma davranışlarını düzeltir. R2'nin son bölümündeki bütün rehber retlerinin nedeni eski kayıttan tek tek belirlenemez. Yeni dışa aktarım gözlemi bekleyen GPU işini kimlik ve kaynak hatalarından ayırır. Fence kontrolü, zaman bütçesi, çözünürlük ve model kalitesi değiştirilmez.

İlk altı FFX ısınma dispatch'i, sahne/kaynak kesintileri ve gerçek GPU gecikmeleri sırasında güvenli gerçek-kare kullanımı sürer. CPU başarısı, fiziksel oyunda hiç NR kesintisi olmayacağının kanıtı değildir.


İlk 1.1 paketinin RX 9070 XT / AMD 26.11.2 kaydı, eksik h16 grade-accel taşıyıcısı sonrasında `vkCreateComputePipelines` capture çağrısında erişim ihlalini gösterir. R2 aynı hesaplama için mevcut taşıyıcıya yönelir. CPU API testleri ve gerçek shader/ACO dosyalarının arayüz-splice testleri bu değişikliğin kapsamını doğrular; gerçek AMD sürücüsündeki oyun çalıştırmasının yerine geçmez. İlk kayıtta ağ pipeline hazırlığı 51,48 saniye, ikinci kayıtta 0,18 saniyedir: mevcut ağ önbelleği çalışmaktadır. R2'nin hız etkisi bu iki eski sürüm ölçümünden hesaplanmaz.

Ürün arayüzündeki aşama süresi, tamamlanma, model kimliği, Fast ve önişleme tanılaması ürün davranışı olarak değerlendirilir. Eski çekirdeğin özel araştırma amaçlı `MZ_STAGE_DUMP`, `MZ_SEQ` ve `NR_RDNA3_SYNC` iç izleme yollarının varlığı, kullanılmayan shader başlıklarını pakete koyarak taklit edilmez; bunlar 0.1.0 ürün entegrasyonunun çalışır özellik listesine dahil edilmez.

Her testin hangi yürütme ortamını kapsadığı ve neyi çalıştırmadığı, kendi sonuç dosyasında belirtilir. Bir menünün veya kaynak dosyasının bulunması tek başına özellik kabulü değildir.
