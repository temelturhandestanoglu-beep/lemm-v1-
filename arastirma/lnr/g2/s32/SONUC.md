# G32 sonuçları

**Ara teslim.** Neverball 1.6.0, Debian 13 x86-64, Mesa 25.0.7 llvmpipe, özel X11 ekranı. G32 gerçek oyun sahnesini işliyor. Görüntü, hız ve ürün koşulları sağlanmadı. [Deneme ve kaldırma](README.md) · [Devam](DEVAM.md)

Ana adayın SHA-256 değeri `6d1486568826a21e54b4f2e0cd16f349b11158f278bf8927685f654833756afe`. Linux paket kimliği `44691c09514f6d4b5d1c46c5af08d8cf51c44991d5bb2d5c0f8f3afcc7d9da0e`. Windows kaynak paketi aynı ağırlığı içeriyor. Bağımsız Windows oynanışı ölçülmedi.

|İş emri|Karar|Dayanak|
|---|---|---|
|A Koruma|GEÇTİ|A1 189 ve G2 263 dosya. [Başlangıç](evidence/start.json), [G2 tekrar](evidence/legacy-tests.txt), [özgün S32](evidence/replay.json)|
|B Model|KALDI|Eğitim ve gerçek yükleme doğrulandı. Yeniden eğitilmiş A1, F ve tek piksel denetimleri karşısında gerekli kazanç kanıtlanamadı. [Eşli farklar](evidence/blind.json)|
|C Görüntü|KALDI|Çizgi kaybı, malzeme, gölge, doku, karanlık titreşimi ve etkinin zayıflaması. [Ölçüm](evidence/blind-metrics.json.gz), [bilinen sahneler](docs/gerileme.md)|
|D Canlı oyun|GEÇTİ|[Easy](evidence/play-g32-easy.json), [fence](evidence/play-g32-fence.json), [pencere ve menü](evidence/lifecycle32.json), [hatalı modeller](evidence/controls-g32.json), [temiz kurulum](evidence/clean.json)|
|E Oynanabilir aday|KALDI|B ve C kaldı. İki hedef boyutta sürekli fizik, sunum, hız ve dayanıklılık birlikte gösterilemedi. [Yazılım tanısı](evidence/software.json.gz)|
|F Silver|ÖLÇÜLMEDİ|Doğrulanmış bağımsız R/R2 yok. [Eksik dosyalar ve ayarlar](evidence/silver-g32.json)|
|G Windows ve RX 9070 XT|ÖLÇÜLMEDİ|[Çapraz derleme](evidence/g32-pe.json) var. Yerel çalışma, fiziksel kart, VRAM ve girişten ekrana gecikme açık.|
|H Teslim|GEÇTİ|Linux kaynak teslimi. [Kurulum döngüsü](evidence/clean.json), [kesinti](evidence/resume-check.json), [arşiv ve devam](evidence/handover.json) doğrulandı. Windows çalışma kabulü G satırında ayrı.|

## Oyun ve geri alma

İlk G2 başlatıcısında istenen S32 yerine F kullanılıyordu. Yeni istemci adayı hem dosyanın SHA-256 değeriyle hem yerel ikiliye sabitlenmiş tüm ağırlık baytlarıyla sınar. [İlk hata](evidence/wrong-model.json) korunuyor. Yanlış sürüm, yanlış genişlik, değiştirilmiş, eksik, kısa, sıfır ve iki farklı geçerli modelde sekiz kez ham görüntüye güvenli dönüş görüldü. Sıfır ağın bağımsız CPU çıktısı X ile aynıydı.

|320×180, iki ayrı süreç|Oynanış (s)|Sunum|Etkin / kapalı|F3 geçişi|Kaçırılan|En az F'den farklı görünür merkez pikseli|
|---|---:|---:|---:|---:|---:|---:|
|easy|8,0043|137|83 / 18|3|0|7.855|
|fence|8,0401|148|101 / 18|3|0|7.175|

İki bölümde toplam 16,0444 s. Başlangıç, yükleme ve menü geçişleri oynanış sayılmadı. Isınma sırasında derleme ve ilk hazırlık easy'de 6,83 s sürdü. Deneme gerçek yön ve kamera girdileriyle yapıldı. Her bölümde 63 özel kayıt, kapalı X=Y, 3 etkin ve 3 kapalı seçili karede bağımsız CPU en çok 1 kod, Z=P. Her iki oturumun 16 girdi olayı ve sırasıyla 714 ile 707 son fizik sayacı var. FG kapalı. LNR, HUD çizilmeden önce çalışır. Dünya ve HUD karışımı sonrası ekran kontrolü mevcut. Her yarı saydam HUD öğesini ve diğer oyunların silah, yüz, yazı veya menülerini bağımsız maske ile kanıtlamıyor.

Geçici ve boş bir kaynak ağacı yalnız doğrulanmış upstream, tree ve indirme önbelleği ile hazırlandı. Hazır istemci, oluşturulmuş SDK, kullanıcı profili, eğitim kontrol noktası veya veri kümesi taşınmadı. Aynı sistem Python ortamı kullanıldı. Kurulum → 17,50 s gerçek oyun → kapatma → kaldırma → değiştirilmemiş istemcide iki ayrı kare → yeniden kurma → 8,25 s gerçek oyun. Her iki paketin, ana paketin ve yeniden eğitilen ağırlığın kimlikleri eşleşti. İnternet üzerinden sıfırdan indirme ve başka bir bilgisayar ayrıca doğrulanmadı. Etkin oturum kilidi ayrı sınandı. Başarısız dört pencere denemesi [korundu](evidence/lifecycle32-failures.json).

## Eğitim ve seçim

Başlangıçtaki 10.243 parametreli S32 ve G2-F korundu. G32'de iki 3×3 ve bir 1×1 evrişim var. İlk katmandaki 16 filtre çifti gri girdide eşit yanıt verir. İkinci katmanda bu yanıtların farkı kullanılır. Altı tensörde gradyan görüldü, iki sıfır ofset sabit tutuldu, dördünün değerleri değişti. Katmanların katkıları bağımsız sınandı. Her katsayının ayrı etkisi doğrulanmadı. Önceki optimizer yeni veriye taşınmadı.

[Light32](docs/isik.md) 16 eğitim dizisi, 8 geliştirme ve 8 yeni sınav geometrisi içeriyor. 96×64, her biri 24 kare, nesnesiz ikiz, malzeme etiketleri ve fiziksel aydınlatma bileşenleri. Kontrollü özgün çizici ve şekiller kullanıldı. Tek yansımalı yaklaşık ışın izleme, paylaşılan malzemeler ve stilize büst var. Gerçek insan yüz kimliği veya ikinci bir oyun veri kümesi bulunmuyor.

391 ana tohum, 947 ve 2027 tekrar. [21 ana koşu](evidence/learning.json.gz) ve [9 eşli filtre koşusu](evidence/opponent.json.gz) 400 adım, her adım 4×24² yama. Adam 0,001. İlk dört kareyle hızlı izleme seçim kararı vermedi. Seçim tüm geliştirme dizilerini ve önceden belirlenmiş kusur sırasını kullandı. [Kural](docs/cift-on-kayit.md) · [Sıralama](evidence/selection.json) · [Kilit](lock.json)

|Yöntem|Geliştirme FP32|Kör FP32|Kör sRGB8|Temel fark|
|---|---:|---:|---:|---|
|Ham / sıfır|0,021191|0,021682|0,021763|Değişim yok|
|İlk A1|0,043976|0,044592|0,044611|Donmuş karşılaştırma|
|Yeni A1|0,020536|0,020946|0,021044|Aynı veride eğitim|
|Tek piksel|0,021003|0,021437|0,021515|Komşu kullanmıyor|
|G2-F|0,021067|0,021533|0,021603|Yalnız kontrol|
|Özgün S32|0,055456|0,064728|0,064738|Eski ışık verisinde güçlü, yeni dağılımda zayıf|
|N32|0,042171|0,058369|0,058401|Nötr kimlik kaybı|
|L32|0,020184|0,020757|0,020861|Yeni veride serbest ince ayar|
|fresh|0,019697|0,020230|0,020326|Sıfırdan eğitim, gri ve çizgi kaybı|
|P32|0,021098|0,021532|0,021640|Nötr altuzay|
|Student8|0,021118|0,021619|0,021744|8 kanal, 835 parametre, kendi öğretmeni|
|E32|0,021038|0,021501|0,021581|Eş filtre ve çizgi cezası|
|**G32**|**0,020934**|**0,021395**|**0,021497**|Ön kayıtlı tanı adayı|

Her hücre eşli doğrusal Tışık RGB MAE. T sabit kalır. sRGB8 sütununda girdi ve çıktı eşit kodlanır. Sahne başına 64 geçerli piksel ve 8 geometri, ailelere eşit ağırlık. 2027 tohumlu 4.000 bootstrap örneği. FP32'de ham eksi G32 ortalaması 0,0002873, %95 aralık [0,0001171, 0,0004753]. sRGB8'de 0,0002667 [0,0000899, 0,0004617]. Tekrar farkı 0. En kötü G32 FP32 ailesi bottle 0,039617. Aile ortalamalarının p95'i 0,037069. Yeniden eğitilmiş A1 karşısında en kötü gerileme fountain 0,001582. Geçerli destek ve eksik alanlar [aile kayıtlarında](evidence/blind.json.gz), [özetlerde](evidence/blind.json) ve [ölçüt farklarında](evidence/blind-metrics.json.gz). Klasik, rastgele, 12 katsayılı renk, yapısal budama ve U32 de bu tablolara dahildir. Kör sonuçlardan yeni bir kazanan seçilmedi.

## Görüntü kusurları

* Gri basamakta kırpma öncesi tepe hatası 0,2972345 → 1,36×10⁻⁸. Beyaz piksel 96 → 0. 18 basamakta açık/koyu artık tepe değerleri 0,10549 / 0,03021 → 0,02289 / 0,00177. P1'de 192 kayıp geçiş geri geldi. 10.080 kesitte FP32 konum, genişlik ve geçiş farkları 0,03785 / 0,07091 / 0,06816 px. Eşit kodlamalı sRGB8'de son değer 0,16747 px. Ayrı sekiz çizgi ailesinde 1.374 kayıp kenar, 140 fazla kenar, 684 tam şerit kaybı. [Profil verisi](evidence/shape-g32.json.gz)
* G32 kontrol kliplerinde ortalama düzeltme özgün S32'nin yalnız 0,04862 katı. [Parlaklık sabitken kroma tepkisi](evidence/contrast-g32.json). Gri düzeltmeyi genelleşmiş başarı saymadık. [Geniş alan](docs/alan.md) taş ağırlıklı kazanç ve saç/metal kaybı getirdi. [Karma eğitim](supplement/karma.md) eski alanı iyileştirirken yenide geriledi. [Q32](supplement/q32.md) kodlama deneyi de kaldı.
* Kör G32 FP32 ilk iki yaşta ileri/ters ortalamalar 0,000281 / 0,000217 ve 0,000046 / 0,000062. 2→3 aynı yüzey sıçraması 0,018361. Hareketli hata 0,021926, sabit hata 0,021214. Koyu titreşim 0,019910. Ten benzeri, saç, kumaş, metal, taş ve bitki hataları 0,012961 / 0,006686 / 0,014722 / 0,047068 / 0,023711 / 0,014542. [Bilinen ray2 gerilemesinde](docs/gerileme.md) G32 sarmal kaybı 0,006885. Geçmiş kullanılmadı. Yeni yüzeyde komşu renk sızıntısı görülebiliyor. Tüm gerçek nesne ve hızlarda iz sönmesi kanıtı yok.
* Gerçek oyun Törnek, G32 easy/fence 0,008308 / 0,008253. Aynı X üzerinde özgün S32 0,031560 / 0,031420, ham 0,006182 / 0,006219, F 0,005965 / 0,005910. Easy'de 4×4 blok ortalaması ve artık MSE sırasıyla hamda 0,0001078 / 0,0010171, G32'de 0,0001206 / 0,0010096. Düşük frekans hatası büyürken ayrıntı hatası biraz azaldı. Her bölümün üç anında X=D=B, T=U, Z=P. Sadece iki bölüm var. Örnekleme sonucu ışık değişiminin amaçlanan kısmını veya Silver mesafesini kanıtlamaz. [Easy](evidence/target-g32-easy.json) · [Fence](evidence/target-g32-fence.json)

## Ölçek ve maliyet

10.176 MAC/piksel, 1080p'de 21,10 GMAC, 1440p'de 37,51 GMAC. İkinci evrişim 9.216 MAC. Sekiz ara hedef ve giriş kopyası için teorik 261 ve 464 MiB. Bunlar VRAM ölçümü değildir. OpenGL'de 8 çizim tamponu, 8 renk eki, 32 örnekleyici görüldü. FP32 PyTorch ve C++ en büyük farkı 3,87×10⁻⁷, C++ ile Vulkan FP32 eşliği tam. İki 1.201 karelik dizide geçmiş veya gelecek etkisi yok. [Karma FP16 ve katman sınamaları](docs/parity32.md). FP16 oyun yolunda kullanılmadı. Vulkan ayrı yürütücüdür.

Kısa, kayıtsız, çakışmasız yazılım koşuları aşağıda. Bunlar ilk 120 sunum dolmadan bitti. **Isınma sonrası ölçüm karesi sıfır.** Her açık koşuda bir başlangıç ve üç etkin oynanış sunumu var. İki çözünürlükte aynı aktör yolu korunamadı. Değerleri FPS tahmini veya hızlandırma oranına çevirmeyin.

|G32, llvmpipe|Farklı fizik adımı|Oynanış s|Başlangıç ms|Kısa dizinin p99 ms|RSS KiB|
|---|---:|---:|---:|---:|---:|
|1920×1080 kapalı|11|1,030|8.141|100,5|486.004|
|1920×1080 açık|1|6,137|10.307|2.326,9|485.552|
|2560×1440 kapalı|7|1,064|13.132|158,4|715.032|
|2560×1440 açık|1|11,518|10.987|4.127,8|715.180|

Aynı yazılım denetiminde Student8'in 1440p açık bölümü 2,331 s, 3 ayrı adım. Öğrencinin P1 kaybı ve görünüm gerilemesi var. G32'ye ait değildir. [12 kısa denemenin tüm kareleri](evidence/software.json.gz) CPU, kopya, özellik, bileşim, RSS, takılmalar ve ayrı sayaçları içerir. Neverball ana döngüsünde bir saniyeyi aşan zaman aralıkları normal fizik güncellemesine girmiyor. Bu koşullarda iki uzun kabul kaydının, 1% low ve ikili hız karşılaştırmasının güvenilir biçimde elde edilmesi mümkün olmadı. Gerçek kart, uçtan uca gecikme ve iki 1.800 saniyelik kayıt eksik. Ölçülmüş VRAM veya Silver hız oranı yok.

[Doğrudan 1080p](evidence/large-g32-1920.json) ve [1440p](evidence/large-g32-2560.json) açılışta birer farklı fizik adımı görüldü. Hedef örnekte görünür düzeltme yok. Başarısız denemeler tutuldu. Önceki circuit2 kaydındaki 68. sunum, 2.511. adımda siyah giriş X aşamasında vardı. [Aynı girdinin çevrimdışı tekrarı](evidence/transition-g32.json) G32'nin bu karanlık kareyi değiştirmediğini, kaydedilmiş bir sonraki örnek 177'de 2.277.727 piksele etki ettiğini gösteriyor. Aradaki ilk geçerli kare bilinmiyor.

Küçük pencerede girip gerçek görüntü alanını büyütünce farklı sonuç alındı. Canlı küçültmede ikinci büyük karenin sunum farkı 255'e ulaştı. [1080p](evidence/resize-g32-1920.json) · [1440p](evidence/resize-g32-2560.json). Ayrı bir duraklatmalı dönüşte [1080p](evidence/pause-g32-1920.json) 1.345.643, [1440p](evidence/pause-g32-2560.json) 2.371.457 görünür piksel değişti. Her boyutta tek örnek, CPU farkı en çok 1, Z=P. Bu kayıtlar uzun oyun ve otomatik boyut geçişi kabulü sağlamaz.

## Denetlenebilir sınırlar

İlk A1 testleri 43/43, önceki G2 91/91. Yeni Linux ve özel ekran 55, Windows kaynak paketi 9, pencere 2 ve uzun oturum mantığı 9 olmak üzere [75 test](evidence/tests-linux.txt). Windows testleri Linux üzerinde yerel paket mantığı ve sentetik kayıtları sınadı. Windows x64, RX 9070 XT, kullanıcı oyunları, özel karakterler, gerçek yüz korunumu, fiziksel sunum, ikinci oyun, sürücü ve gecikme doğrulanmadı. Gerçek Silver ölçümü veya algısal benzerlik yüzdesi yok. Hiçbir sonuç ürün aktarımı veya sürüm izni vermez.
