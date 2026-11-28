# Lemmylevni 1.1 Base R5 değişiklikleri

## R5: XeFG kabulü ve kare eşleşmesi

- XeFG kaynak etiketleri, backbuffer, kare sabitleri ve PresentId çağrılarında pozitif SDK uyarıları başarılı kabul edilir. Geçerli UI/HUD-less bilgisi silinmez, kaynak slotu yalnız gerçek negatif hata sonucunda geçersizleşir. Görüntülenen kare sayısı ve Present durum telemetrisi ayrı anlamlarını korur.
- Native Frame Reuse sırasında constants'ın taahhüt ettiği kaynak yuvası HUD/UI dahil dört girdi için korunur. Gelecek kare bu yuvayı erken ezemez; canlı gecikme değişse de aynı hedefin girdileri ve yinelenen constants çağrısı aynı kaynak karede kalır. Sonraki kare yeni gecikmeyi kullanabilir. Kaynak kareye ait sabit veri de rezervasyonda kopyalanır; ayrı constants halkasının yeniden kullanılması bu veriyi ezemez.
- Fallback reset kayıtları dört yuvalı doku indeksinden ayrılır ve tam 32 bit present ID ile tutulur. 100 ve 104 gibi kimlikler birbirini ezmez. SDK'nın reddettiği constants çağrısı reseti tüketmez; gecikme sıfıra geçse de mevcut fallback gerçek bir reset gönderilmeden tüketilmez; callback sırasında oluşan yeni fallback veya yeniden oluşturulan bağlamın kaydı eski onayla silinmez.
- Reset takibi 256 kimlikle sınırlıdır. Kapasite aşılırsa tüketilmemiş kayıt atılmaz; açık iptal veya bağlam kapanışına kadar geçmiş sıfırlama korunur. Bu sınır GPU kaynağının tamamlandığını varsaymaz ve zaman aşımıyla kaynak bırakmaz.
- Yeni regresyonlar gerçek üretim gövdelerini CPU kontrollü SDK/D3D sınırlarıyla çalıştırır. Model, kalite, çözünürlük, geçiş, Fast, sıfır Warmup, F5 ve varsayılan kapalı Frame Reuse tercihleri değişmez.

İlk UI girdisinin başarılı constants çağrısından sonra gelmesi ayrı bir açık sınırdır. Bu turda sağlayıcı çağrıları ertelenmez veya SDK'ya körlemesine ikinci constants çağrısı yapılmaz. Başarılı kabul edilmiş fakat hiç sunulmamış bir karenin rezervasyonu yalnız mevcut Present/iptal/bağlam ömrü kurallarıyla bırakılır. Fiziksel oyun testi veya ölçülmüş FPS kazancı iddiası yoktur.

## Resmî v0.1.0-hotfix'ten seçilen düzeltmeler

- Hareket vektörü büyük bir dokunun içinde sıfır dışı X/Y konumundan başlıyorsa dört native okuma noktası doğru NGX anahtarlarını kullanır.
- Yüksek çözünürlüklü hareket alanının sınır denetimi, koordinat toplamasının taşmasına izin vermeden yapılır. Mevcut hostun boyut, çıktı başlangıcı ve canlı `ExtendedLimits` davranışı korunur.
- Sistem dışı DXGI swapchain/factory kancaları ilgili vtable yuvasına uygulanır. Ortak bir fonksiyon gövdesini kullanan ilgisiz oyun kodu aynı detour'a yönlendirilmez. Sistem DXGI/D3D kancaları mevcut ayrı yolu kullanır.
- Normal ve resmî optimize INT4 ACO listeleri, H16/HP hızlandırılmış temporal shader'lar için resmî hotfix'in `temporal_post_fp32_grade_accel.spv` taşıyıcısını açıkça seçer. SPIR-V dosyaları, ACO makine kayıtları, model verisi ve resmî varsayılan INI bu alımda değişmez.
- Paket hazırlanırken cooperative-matrix çekirdeklerinin native taşıyıcıları doğrulanır; taşıyıcısı eksik bir girdiyle sürüm oluşturulmaz.

Kaynak: [Mochi v0.1.0-hotfix](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/releases/v0.1.0-hotfix), kesin commit `c538883e79d0b13601f7ddd0d5e6e231bb619aa9`. Alınan dosya ve uyarlamalar `evidence/1.1/mochi110-hotfix.json` ile kayıtlıdır. Lemmylevni'nin host ayar sahipliği, kurucusu, sağlayıcıları ve GPU tamamlanma kayıtları korunur. OpenRR/OptiScaler nightly geçişi ve standalone kurucunun farklı klasör düzeni bu dar alımın kapsamında değildir.

## R4: ACO taşıyıcısı ve native Frame Reuse

- `NR_HPASS=1` için `temporal_post_fp32hp_grade_accel.spv` taşıyıcısı, normal ve resmî optimize INT4 yoluyla uyumlu `temporal_post_fp32_grade_accel.spv` dosyasına eşlenir. Özgün ACO kaydı, 12 bağlama noktası, 128 bayt push alanı ve iş grubu bilgisi korunur. Kullanıcının açık shader eşlemeleri önceliklidir.
- Native Frame Reuse sıfırlama kararı, gerçek depth/motion geçmişinin kare kimlikleriyle sabitler gönderilmeden önce hesaplanır. Dört yuvalı geçmişte başka kareye ait reset işareti kullanılamaz; kaynak etiketi önce veya sonra gelse de aynı kare için doğru çağrı sırası aranır.
- Sabitler gönderildikten sonra kullanılacak zorunlu rehber yuvasının gelecekteki bir kare tarafından ezilmesi engellenir. Gecikme ayarı değişse de taahhüt edilmiş kaynak kimliği korunur. Rezervasyon ilgili sağlayıcı Present'i, başarısız çağrı veya iptal/bağlam kapanışıyla yönetilir; GPU kaynak ömrü ayrıca mevcut tamamlanma kayıtlarına bağlı kalır.
- Ertelenmiş kopyalar yakalama sürümünü doğrular. İptal edilmiş veya aynı yuvada daha yeni yakalamayla değiştirilmiş bir kopya, yeni kare verisini geri ezemez.
- Testler beklenen sağlayıcı çağrısının gerçekten yapıldığını, tekil kaldığını ve doğru kareyi taşıdığını denetler. Eksik çağrı, varsayılan sıfır değeriyle başarılı kabul edilmez.
- Paket sürümü `1.1 base-r4` olarak ayrılır. Kaynak kurtarma belgesi güncel paketin kimliğine yönelir; 1.04 belgesi yeni kaynakmış gibi teslim edilmez.

R3'ün iki düzeltme öncesi kaynak ağacı karşılaştırma girdisidir. R4 sonuçları son kaynak commit'inden yeniden üretilir. R4 döneminde geç isteğe bağlı UI girdisi ve aynı yuvaya düşen fallback işareti çakışması açık kalmıştı; çakışma R5'te düzeltildi, geç ilk UI sırası açık kalır; ayrıntılar `KNOWN-LIMITATIONS.md` içindedir. Fiziksel Windows/AMD GPU oyun kabulü, F5'in bütün oyunlarda düzelmesi veya yeni FPS/açılış kazancı iddiası yoktur.

## R3: NR sürekliliği

- Aynı görüntü kaynağındaki kısa kesintiden sonra sağlıklı FidelityFX Optical Flow bağlamı ve tamponları korunur. SDK kendi geçmiş sıfırlamasını yapar; ilk altı geçersiz hareket karesi yine kare üretimine verilmez. Kaynak değişimi, başarısız veya gönderilmemiş kayıtlar için kaynak sahipliği ve yıkıcı sıfırlama korunur.
- Uyumluluk yolundaki Fast, Neural Detail ve Interleaved ayarları, dosyaya atomik yazıldıktan sonra çalışan NR oturumu tarafından okunur. Bu değişiklikler artık bütün oturumu gereksiz yere kapatmaz. Model, katman, native yol ve tanınmayan değişiklikler mevcut güvenli boşaltma sürecini kullanır. Ağın gerçek boyutu veya geçiş düzeni değişirse çalışma zamanı gerekli ağı yine oluşturabilir.
- Interleaved geçiş sayısı ve preset değişimleri, hazır karenin ayar kimliğine işlenir. Gelecekteki bir ayar, önceki işi yeniden etiketlemez.
- Rehber dışa aktarımında bekleyen üretici, kaynak/kimlik uyuşmazlığı ve sonradan ölçekleme reddi ayrı tanılanır. Kayıt, kendi kare kimliği ve yaşıyla mevcut iki saniyelik rapor aralığında tutulur; kabul kontrolleri gevşetilmez.

Bu düzeltmelerin CPU testleri gerçek üretim kodu üzerinde yürütülür. Fiziksel RX 9070 XT üzerinde R3 oyun kabulü veya ölçülmüş kesinti/FPS kazancı iddiası yoktur.

## R3: Görünür Mochi 0.1.0 denetimleri

Yeni resmî ayarlar, motor seçiminin altında başlangıçta açık bir bölümde sunulur. Ağ ve bellek, Katmanlar, Kare işleme, Present ve HUD sekmeleri gerçek INI anahtarlarına bağlıdır. Resmî Fast enum değerleri Lemmylevni uzantılarının enum değerleriyle karıştırılmaz. wilsjo2 ve RenoDX seçimleri kendi genel bölümünü veya seçilmiş gerçek LayerN bölümünü düzenler.

Ayarlar yalnız Uygula ile, kilitli ve eşzamanlı dosya değişimini denetleyen işlemle kaydedilir. Menüyü veya resmî pencereyi açmak model, kalite ya da işleme yolunu değiştirmez. İlk katman mevcut görüntü ayarlarını korur; yeni kopyalar kapalı ve ortak kısayolsuz başlar. Frame Reuse için Present/Interleaved çakışması gösterilir; menüde seçilmiş olması hareket girdisinin geldiği anlamına gelmez. Tam resmî pencere ve ileri INI düzenleyicisi korunur.

## 1.04 kararlılık referansı

1.04, Mochi ve XeMFG'nin birlikte çalışması için kaynak karşılaştırmasının başlangıcıdır. XeFG kabul/toparlanma, düşük gecikme ve kare saati kaynakları korunur. Yeni koordinatörde canlı uyumluluk ayarlarının tüm oturumu boşaltması, 1.04'ün canlı ayar davranışına uygun olarak daraltılır. Aynı kaynakta FFX bağlamını yok etme davranışı 1.04'te de bulunduğundan yalnız R2'de eklenmiş bir hata olarak sunulmaz. Daniel'e özel kaynak ve yardımcı yükler ayrıca kimlik karşılaştırmasından geçirilir.

## R2'den taşınan düzeltmeler

- `temporal_post_fp32h16_grade_accel.spv` için eksik ACO taşıyıcı eşlemesi tamamlandı. İlk 1.1 paketindeki çökme dökümü, bu eksikliğin ardından girilen pipeline capture çağrısını işaret eder. Gerçek hızlandırılmış makine kodu, 128 bayt push alanı ve 32×1×1 çalışma grubu korunur.
- Taşıyıcısı bulunmayan ACO shader'larında doğrulanmış kalıcı binary önbelleği kullanılır. Anahtar, özgün SPIR-V ile ACO kaydını, gerçek taşıyıcıyı ve cihaz/sürücü/derleme kimliğini kapsar. Vulkan'ın logical-device global key değeri de anahtara katılır; farklı etkin cihaz özelliklerinin ürettiği ikililer karışmaz. Bozuk kayıt güvenli biçimde yeniden oluşturulur.
- Eski Small Experimental ve INT4 Mixed model seçenekleri, eski ağırlık hazırlama işleri ve yalnız bu modellere ait paket verileri kaldırıldı. Geçerli resmî optimize INT4 düzeyleri korunur.
- Eski model tercihleri aynı ailedeki resmî modele taşınır. Güncel şemadaki açık resmî model ve kalite düzeyi, eski host bayrağı tarafından ezilmez.
- Model değişimi sırasında kontrol değerleri aynı kilitli kopyadan alınır. Ctrl+F11, optimize Silver için açık resmî model adını yazar; kalite düzeyi korunur. Model adı bulunmayan eski uyumluluk ayarlarında kayıtlı optimized tercihi kaybolmaz.
- Hazır ve doğrulanmış model verisi yeniden kullanılırken gereksiz delta derleyicisi başlatılmaz. Resmî modeller arasında geçiş için gereken yedi ağırlığın hazırlanması korunur.
- Yükseltme, bilinen kaldırılmış dosyaları hazırlık kopyasında temizler. Güncel resmî dosyalar, farklı içerikteki kullanıcı dosyaları, özel Fast shader'ları ve geri alma yedekleri korunur.

Bu maddeler fiziksel AMD GPU'da R2 oyun kabulü veya ölçülmüş hız kazancı iddiası değildir.

## Mochi 0.1.0

Mochizuki çekirdeği, kesin `a0b75c37f9cb78d59fee830301607f1a5f72c875` kaynağından alınmıştır. Resmî modeller, optimize kalite düzeyleri, katman zinciri, RenoDX, wilsjo2, Present/Frame Reuse, Passthrough, resmî arayüz ve tanılama kodu ürünün native adaptörüne bağlanır. Özelliklerin kontrol, parser, yürütme ve test eşlemesi `evidence/1.1/mochi110-features.json` içindedir.

Eski Lemmylevni denetimleri, aynı yeni çekirdeğe bağlı uyumluluk adaptöründe korunur. Fast/Neural Detail uzantıları, resmî Fast yöntemleriyle aynı enum gibi yorumlanmaz. Daniel'in kullandığı eski yardımcı kod ayrı tutulur.

## Geçiş ve kaynak ömrü

Mochi yolu veya ayar kuşağı değişirken yeni iş kabulü durur. Önceki kabul edilmiş işin ve GPU kaynaklarının tamamlanması izlenir. Geç kalmış hazırlık sonucu, eski seçim kuşağına aitse yeni seçim adına yayımlanmaz.

İptal veya süre aşımı, kabul edilmiş GPU yüklemesinin tamamlandığı anlamına gelmez. Bu durumda veriler erken serbest bırakılmaz. Cihaz kaybı ve tamamlanması bilinmeyen işler ayrı ele alınır.

Ayar yazımları eski editörün yeni dosyayı ezmesini engeller. INI yorumları ve kullanıcıya ait ek alanlar korunur. Yerel model dosyası seçimi hash ile doğrulanır.

Mochi katmanlarının geçici görüntü listesi büyürken bellek tahsisi başarısız olursa görüntü sahipsiz bırakılmaz. Kullanımı biten görüntünün sahipliği aktarılmadan önce tamamlanma kayıtları ve hedef listenin belleği hazırlanır. Böylece tahsis hatası kaynak kaybına veya sonraki temizlemede boş kayda erişilmesine dönüşmez.

## Korunan model davranışı

Optimized Quality'nin eski ve yeni ağırlık farkları karşılaştırılmıştır. R2'de kaldırılan Small Experimental, resmî Small FP8'e; eski INT4 Mixed, resmî Silver Aardwold'a taşınır. Resmî optimize INT4 düzeyleri, kayıtlı kalite, Fast yöntemi, geçiş sayısı, çözünürlük ve sıfır ısınma tercihi korunur.

## Kapsam

İlk 1.1 Base'ten korunan Vulkan kare üretimi düzeltmesine R5'te ana XeFG sağlayıcısının SDK sonuç kabulü düzeltmesi eklenir. HUD ayırma kapalıyken HUD düzeltmesi çalıştırılmaz; istenen HUD işlemi başarısız olursa kare üretimi sağlayıcısına başarılı hazırlık yapılmış gibi devam edilmez. Bu davranış mevcut D3D12 yoluyla eşleştirilmiştir. Yeni sağlayıcı veya özellik eklenmemiştir.

Diğer sağlayıcıların, x86 köprülerinin ve yardımcı sürecin teslim edilmiş dosyaları korunur. F5 çıkarılmaz; tam çözülmüş bir özellik olarak yeniden etiketlenmez. Vulkan HUD düzeltmesi, geçmiş F5 takılmalarının çözümü olarak sunulmaz.

Bu notlar gerçek oyun veya performans kabulü değildir. Ayrıntılı sınır ve kanıt açıklamaları `KNOWN-LIMITATIONS.md` ve `RAPOR-KAPSAMI.md` içindedir.
