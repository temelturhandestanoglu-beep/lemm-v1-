# Odak • Sade V4 3,00

## 36. tur · Artım yönü

[Spar, Yard, Jib](SPAR36-PLAN.md) aynı ölçümün bir renk sınırından uzaklaşırken nasıl taşınacağını sınar. [Minimaks tanısı](MODEL36.md) ayrı bir CPU hesabıdır.

## 35. tur · Açılan çizgi ve sahne geçişi

[Mast, Davit, Cleat sonuçları](MAST35.md) · [Cut bağımsız sonucu](CUT35.md) · [Rapor üreticisi](durum35.py). Güç 3,00 için 52 koşul, 12 ayrı Drift koşulu ve iki ağdaki sahne kesimi farklı tablolarda. `python3 -B durum35.py /workspace` ile HTML ve CSV oluşturulur.

**V3 kullanımda.** [İlk Drift sonucu](DRIFT34.md) Pinion için 12 koşulun 3'ünde dalgalanmanın arttığını gösterdi. [405 çizgi merkezi](DRIFTLOSS35.md) ve [ilk görünür kare](WIRETRACE35.md) kaybın yerini açıklıyor. [Mast deneyi](MAST35-PLAN.md), [Drift tekrarı](DRIFTRERUN35.md) ve yalnız Pawl'ın aday olduğu [Cut](CUT33-PLAN.md) ayrı çalışmalardır. [İlk Cut günlük hatası](CUTFIX35.md) ayrı kaydedildi.

## 29–34. turlar · 3,00

- [Rudder, Skeg, Tiller](RUDDER34.md) koyu fren enerjisini düşürdü fakat sıçramaları artırdı. [Fren denetimi](BRAKECHECK34.md) · [Pawl seçimi](SELECT34.md).
- [Pawl, Ratchet, Axle](PAWL33.md) ve [yeni taşma](HALOCHECK33.md). 52 koşullu önceki raporu [report33.py](report33.py) üretir. [Heddle](HEDDLE32.md) Pinion'a göre net 158 sıçramayı giderdi, aynı konumlarda 499 yeni olay da var.
- [Pinion](PINION31.md), [Drift ön kaydı](DRIFT30.md), [Weft](WEFT30.md), [Harbor](HARBOR30.md), [NVIDIA kıyasının kapsamı](REFSCOPE30.md) ve [Plait grubunun reddi](PLAIT29.md). İlk sınamalar daha sonraki yöntemler için geliştirme verisidir.

## 28. seri · Shuttle ve koyu çizgi kenarları

**V3 kullanımda.** [Shuttle](SHUTTLE28.md) 44 geliştirme koşulunda 487.668 merkezde, ilk altı görünür karenin V3’e göre toplam iz hatasını %74,04, zamansal RMS’i %34,43 ve renk RMS’ini %46,48 düşürdü. Her merkez aynı ağırlıkta. Üç hata da Tenon'a göre 28 koşulda azaldı, 16 koşulda değişmedi. V3 sabitken 11.303 sıçrama var. Tenon'a göre 137 olay giderildi, o ölçütte yeni olay yok. İki levhanın önünden geçtiği dört çapraz desen koşulunda iki modelin RGB8 izleri birebir aynı. Sıradaki sorun [koyu zeminde renkli çizgi komşuluğu](BRAKE28.md). Phaseveil'de zemin ve kamera sabit. [Hareketli kamera sınavı](HARBOR28.md) ayrı.

[İlk iki geçiş](ONION28.md) · [Geliştirme verileri](evidence/review28.json) · [Ayrı CPU deneyi](UMBER28.md) · [Üç sayfalık ilerleme raporunun üreticisi](progress28.py). Odak klasöründe `python3 -B progress28.py /workspace` HTML ve CSV üretir. HTML yazdırma stili A4 için. Umber ve Shuttle farklı yöntemlerdir. Ölçümler ekran kartı süresi ve oyun doğrulaması sağlamaz.

## 27. seri · Hareket sonrasındaki ilk iki geçiş

**V3 kullanımda.** [Rivet, Latch ve Tenon](RIVET27.md) ile [parlama ve gölge tekrarı](RIVETFENER27.md) tamamlandı. Tenon, Filament'e göre ilk 36 koşuldaki renk sıçramalarını 10.500'den 9.494'e, sekiz ek koşulda 2.060'tan 1.946'ya indirdi. İkinci grupta farklı yerlerde 12 yeni sıçrama var. Aynı grupta Rivet'in Filament'e göre yeni sıçraması yok ama V3'e göre 1.951 sıçraması var. Sırada ilk iki geçişteki renk kestirimi var. Bu 44 koşul geliştirme verisi.

## Filament · 27. seri

**V3 kullanımda.** Güç 3,00. [36 geliştirme koşulundaki seçim](CREST26.md) ile [ilk kez görülen 8 ışık ve gölge koşulunu](FENER27.md) ayrı tut. Filament her iki grupta ortalama iz, dalgalanma ve renk hatasını her koşulda V3'ün altına indirdi. Geliştirme grubunda 10500, ayrılmış sınavda 2060 yeni renk adımı kaldı. Yeni sınavda 961 taşma işareti var. Yerel kayıplar, [sabit NVIDIA karşılaştırması](STILL27.md) ve eksik donanım doğrulaması nedeniyle geçiş yok. V3 kaynakları, kuyruk, FPS, FG ve senkronizasyon ayarları aynı.

- [Bağımsız seçim yöntemi](SELECTION27.md), [girdi ve fiziksel adresler](LANTERN27.md), [koşucu](LANTERNRUN27.md), [karar kaydı](evidence/selection27.json) ve [ayrılmış sınavın sonucu](evidence/lantern27_score.json). Ayrılmış sınav yalnız ilk Filament ölçümü içindi. Artık bu sekiz koşul geliştirmeye açılabilir.
- [Temiz eş ve kenar denetimi](CLEAN27.md), [kırmızı sıçramasının ölçülmüş nedeni](PROBE26.md), [ince çizgi ve renkli yama tanısı](WIREPROBE26.md) ve [hareketli çizgideki geçişler](evidence/wirejump27.json).
- [İlk adres hatası](FOOTPRINT26.md). Domain ve Accord'un ilk sonuçlarını karşılaştırma için kullanma. [Doğrulanmış yeni ölçümler](LOCAL26.md) ve [Echo'nun ilk sınavı](SCOREBLIND26.md) eski günlüklerden ayrıldı.
- [Sonlu artım](FINITE26.md), [yüzey geometrisi](STRUCTURE26.md), [merkez kestirimi](RIDGE26.md), [yüzeyden alınan karşı katkı](LINK26.md) ve [kaynaklar](RESEARCH26.md).
- [Rivet, Latch ve Tenon ön kaydı](RIVET27-PLAN.md) ve [ışık koşullarını tekrarlama yöntemi](RERUNLANTERN27.md). Bağımsız sınavdaki puanları yeni modellere aktarma.

## 24. seri · İlk iki açık kare ve gözlem güveni

[Son deney](WEIGHTSTATS.md) · [Ön kayıt](PAIRWEIGHT-PLAN.md) · [Ölçüm öncesi düzeltme](PAIRWEIGHT-ERRATUM.md) · [Yerel ölçümler](evidence/weightstats.json) · [Derleme maliyeti](evidence/responsecost.json)

**V3 kullanımda.** Variance, iki vekil ağda da koyu dokudaki iz ve dalgalanmayı azalttı. Düz 60 koşulunda dalgalanma %95,43 ve %46,08 arttı. İkinci ağda altı açık yaşın mutlak hatasının %99,97’si ilk ikisinde. Bu yöntemin NVIDIA veya RX 9070 XT doğrulaması yok. Öncelik ilk açık karedeki eksik gözlemin hangi verilerle ayırt edilebildiğini sınamak.

## İki katkıyı birlikte çözme

[Ön kayıt ve denklemler](CENTERLINE-PLAN.md) · [Sonuçlar ve kayıplar](CENTERSTATS.md) · [Ölçüm kaydı](evidence/centerstats.json) · [Ham RGB8 doğrulaması](WALLREADER.md)

**3,00’da V3 kullanımda.** Geçmiş açılmadan önce ve sonra aynı iki değişkenli denklemi kullandık. Balance, iki ağın koyu dokulu yürüyüşünde izi V3’e göre %85,02 ve %70,96 düşürdü. Dalgalanma ilk ağda %33,05 azalırken ikinci ağda %1,09 arttı. Düz 60’ta dalgalanma iki ağda da kayıp. Bunlar yerel yazılımsal Vulkan ölçümleri. Aynı yüzeydeki en kötü 5×5 bölgede zaman ve renk hatası ayrıca görülüyor. Aşağıdaki asıl CI serisi ve 91 adayın sayısı değişmedi.

## 24. seri için ilk açık kareler

[Karar, yeni sonuçlar ve tekrar](PREP24.md) · [Duvar koşulunun sınırı](WALLSPAN.md) · [İlk açık kareler](EARLYCONTRAST.md) · [Yedi seçenekli alt sınır](PATHLIMIT.md) · [Derlenmiş renk hesabı](REFLECTVK.md)

İkinci ağın düz 60 koşulunda yalnız geçmişi geçersiz olan merkezlerdeki iz V3’ün altı yaştaki toplamından %38,71 fazla. Erken müdahale izi azaltsa da düz duvardaki dalgalanmayı artırdı. 3,00 araştırması sürüyor. V3 kullanımda.

## 23. seri · İki renk ekseni

[Özet ve karar](ORCHARD.md) · [Tekrar komutları](ORCHARD-REPLAY.md) · [Kayıplar](evidence/orchard_regressions.json) · [CI çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52076094567)

**V3 kullanımda kalıyor.** İki ayrı ağda Olive, Cherry, Plum ve Quince elendi. Plum koyu dokudaki izi %43,90 ve dalgalanmayı %6,08 azalttı. Düz duvarda iz %33,94 ve dalgalanma %44,42 arttı. 288 ayrılmış bölgede N3 ortalaması iyileşti, N1 kötüleşti. Geçmiş kontroller dahil 46 işte 379.776 yazılımsal Vulkan karesi ve 91 V4 adayı izlendi. Gerçek RX 9070 XT, hareketli NVIDIA verisi, oyun, FPS ve gecikme doğrulaması eksik. 3,00 geçmedi.

### 24. seri için araştırma

[Kamera duruşundaki sabit hata](PAIRERROR.md) temiz girişte de sürüyor. [Yön düzeltmesi](ORBITFIT.md) eğitimdeki 105 karşılaştırmayı geçti. [72 ayrı durumda](HELDFIELD.md) ortalamayı iyileştirse de 46 durumda kaybetti. [Tek kanallı adımlar](GUARDPROBE.md) Q renk duyarlılığını ayırdı. [Yansımanın sınırı](ORBITBAND-PLAN.md) bu zayıflığa yönelik. [Karşı fazdaki ışık](RETURNLIGHT-SCENE.md) hareket sınavı için ayrıldı.

## 22. seri · Çift geçiş

[Özet ve karar](BOUGH.md) · [Tekrar komutları](BOUGH-REPLAY.md) · [Tüm kayıplar](evidence/bough_regressions.json) · [CI çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52071386931)

**V3 kullanımda kalıyor.** 87 V4 adayı, V3 ve Shield ile aynı kayıtlarda izleniyor. Bu serinin iki 8.256 karelik çalışmasıyla 44 CI işinde kontroller dahil 363.264 yazılımsal Vulkan karesi ölçüldü. Aspen koyu dokuda izi %42,75 ve dalgalanmayı %5,14 düşürdü. Düz duvarda dalgalanma %13,23 arttı. NVIDIA karşılaştırmasında her iki hedefte de üstünlük sağlanamadı. [Çit ve karakter sınavında](LATTICEWALL.md) dört adayın da duruşta 32 koşulda kaybı var. Fiziksel GPU, oyun, FPS, gecikme ve hareketli NVIDIA ölçümleri eksik.

### 23. seri için araştırma

- [Açılma ve ışık ayrımı](BOUGHSURFACE.md). [İki yerel destek](PAIRSUPPORT.md) ve [beş noktada ışık](LIGHTCOHERENCE.md) ikinci ağdaki duvar kaybını azalttı. İlk ağda kayıp devam ediyor. [Yüzey düzeni tanısı](EXPOSUREPAIR-PLAN.md) iki ek hipotezi tanımlar.
- [Ortak parlaklık](SHIFTBAND.md) ve [kesin erişim aralıkları](SHIFTREACH.md). İki uçta da en yakın renk farkı korunursa aynı kanalda ters hareket için 619 büyük RGB adımı zorunlu. Bu sınır yalnız incelenen model, kutu ve giriş kümesinde geçerli.
- [İki eksenli renk](FORKEDAXIS.md) ve [96 bölgede en büyük kayıplar](REGIONTAIL.md). İki eksen ve ağırlık 1 ile her eğitim kontrolü geçildi. N3'te 62 bölge yine geriledi. [İki dönüşlü kamera sınavı](LOOPSHADE-SCENE.md) a35f932 ile ayrıldı. Bu veri henüz aday seçiminde ve ölçümünde kullanılmadı.

### 23. seri · İlk iki bulgu

- [Yerel yüzey düzeni](EXPOSUREPAIR.md) ile sınanan iki değişiklikte ilk ağın düz duvar dalgalanması giderilemedi. Birinci tanı aydınlanmadaki yararın büyük bölümünü tutarken dokudaki ek yararın çoğunu kaybediyor. Bu iki tanı V4 adayı olarak sayılmadı.
- [Aynı geçmişle iki farklı olay](PRELIGHT.md) eski girişe bakarak hareketi ayırmanın sınırını gösteriyor. Üçüncü gözlem, tek yönlü ışık geçişinden sonra duvara dönüşü ayırırken bir parlamanın bitişini yanlış sınıflandırabiliyor. Geçmiş tamponu ve gecikme ayarları değişmedi.

## 21. seri · İlk kare

[Özet ve karar](GLADE.md) · [Tekrarlama komutları](GLADE-REPLAY.md) · [Gerilemeler](evidence/glade_regressions.json) · [21. seri GitHub çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52064585406)

**V3 kullanımda.** 83 V4 adayı incelendi. 42 CI işinde denetimler dahil 346.752 yazılımsal Vulkan karesi ölçüldü. Beech koyu düz duvarda izi %30,58 azalttı, dalgalanmayı %0,65 artırdı. [Prism](PRISM.md) karakter ve ışığı ayırdı. [NVIDIA sabit kareleri](GLADEENERGY.md) hiçbir stilde iki hedefin birlikte iyileşmediğini gösterdi. 3,00 geçişi reddedildi. Gerçek oyun ve RX 9070 XT ölçümleri eksik. 2,00 ve 1,00 bekliyor. Sürüm yayımlanmadı.

## 22. seri öncesi · Parlaklık ve geçerli geçmiş

- [İlk kare düzeltmesi](GLADESURFACE.md) kapanırken duvarda ek hata oluşuyor. [İki farklı eğri](ENERGYCURVE.md) bu hatayı düşürdü, ışık kazancını da azalttı. Base ağın düz duvarında düzeltme zaten sıfır. Geçerli geçmişteki dalgalanma ayrı inceleniyor.
- [Ortak renk kodu](SPRIGJOINT.md) eğitimde üç stildeki sınırları korudu. P bir kod oynadığında saklanan renk sıçraması sıfıra indi, mutlak RGB sıçraması 388’e yükseldi. [Yeni yürüyüş ve duruş sahnesi](LATTICEWALL-SCENE.md) seçimden önce donduruldu. Eğitim bu girdiyi kullanmıyor.

### 22. seri için yeni bulgular

[Geçerli geçmiş](STILLPAIR.md) ve [adım sınırlaması](PAIRLIMIT.md) ayrı 576’şar karede ölçüldü. İki ağda sekiz koşulun tamamında yarım aktarım, iz ve dalgalanma ortalamalarında V3’ü geçti. Koyu doku ve ani ışıkta en kötü yerel geçişler hâlâ daha yüksek. Bir kod sınırı ilk geçişi iyileştirirken hatayı sonraki karelere taşıyabiliyor. İlk açılma ve daha sonraki geçerli geçmişi ayrı izle.

[Renk adımındaki iki hata](SPRIGPHASE.md) · [İki örnekte ortak parlaklığın sınırı](SLOPEBOUND.md) · [130 terim](SLOPEFAMILY.md) · [Sekiz renk eğrisi](PIGMENT.md) · [Çapraz kanallar](CROSSLEAF.md) · [Kutu ve saklama](CROSSSTEP.md).

[Altı yeni modelin](CROSSROOM.md) üçü 105 eğitim denetiminden geçti. [Tek kod adımlarında](ROOMSTEP.md) ve [48.960 geçişlik tam aralık taramasında](CODEWALK.md) üçü de V3 sabitken yeni sıçramalar üretti. İlk tam aday seçilmedi. Ayrılmış sahneler bu ölçümlerle karıştırılmamalı.

Sıradaki çalışma, iki geçişin renklerini ve ortak parlaklığı birlikte sınırlarken P eğimine ve RGB saklama payına nasıl yer ayrılabileceğini araştıracak. Kısa bir model için maliyet sayımı gerekecek. Geçerli geçmişteki iki katkının hedefleri birden değiştiğinde yönü ve geçmişin geçerli olduğu süreyi ayırt edebilecek gözlemleri incele. Yeni aday sabitlenmeden Latticewall puanlarını kullanma. Eski kayıtları, 20. serinin toplayıcısını ve 21. serinin kaynak özetlerini koru.

## 20. seri tamamlandı · 3,00 geçişi reddedildi

[İlk bakış ve sayılar](CROWN.md) · [Tekrarlama komutları](CROWN-REPLAY.md) · [Tüm gerilemeler](evidence/crown_regressions.json) · [20. seri GitHub çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52060236856)

**V3 kullanımda.** Elm koyu dokuda hem iz hem dalgalanmayı azalttı. Düz duvarda dalgalanma %16,79 arttı. Tek bir V4 yöntemi bütün ölçütleri birlikte karşılamadı. [NVIDIA sabit görüntüleri](CROWNENERGY.md), [Canopy hareket sınavı](CANOPY.md), [sayısal eşlik](CROWNPARITY.md) ve [çizgi adımları](ROUNDPATHS.md) ayrı değerlendirildi. 79 V4 adayı, 40 CI işi, tekrarlar dahil 330.240 yazılımsal Vulkan karesi. Donanım onayı, 2,00 ve 1,00 denemeleri bekliyor. Sürüm yayımlanmadı.

Önceki yerel kontrol farkı [sürücü deneyiyle](LAVASTUDY.md) ayrıldı. [Yeni 5.280 karelik tekrar](FITMATCHED.md) eski ret kaydını koruyor. [Fiziksel ölçüm denetimi](CAMPAIGN.md) birden fazla koşulda aynı adayı, farklı yakalamaları ve eksiksiz planı sınar.

## 21. seri öncesi · İlk karenin iki farklı nedeni

- [Yeni yüzey ve güven](FRESHTRACE.md) ile [araştırma notunun](SURFACE-RESEARCH.md) ardından [iki müdahale](FRESHGATE.md) denendi. Geçmişin geri geldiği anda düzeltmeyi durdurmak kaybı azalttı. İlk karede aynı düzeltme açılan duvara zarar verdi, koyu yüzeyde aydınlanmayı iyileştirdi. İlk kararı ayıracak bağımsız gözlem gerekli.
- [Renk yönünü koruyan üç eğitim](WEDGEFIT.md) iki bütçede de kayıt sonrası X alt sınırını karşılayamadı. [Yuvarlama tanısı](ROUNDPATHS.md) Elm’de FP16 adımını atlayınca renk sıçramalarının kaybolmadığını gösterdi.
- Sıradaki çalışma ilk karede iki katkının ortak parlaklık değişimi ve renk uyuşmazlığıyla açıklanan parçalarını ayıracak. 3,00 için yeni tam aday seçilmeden önce bağımsız hareket sahnesi sabitlenecek. Önceki kayıpları ve ölçüm sınırlarını koru.

## Önceki kayıtlar · 19. seri

## Son tamamlanan kayıt · 19 seri ve 75 aday

**Dört aday 3,00 düzeyinde elendi. V3 korunuyor.** [Taşınan renk](GROVE.md) serisinde Willow, yeni [Ridge sınavında](RIDGE.md) 32 koşulun tamamında genel RGB ve zamansal hatayı düşürdü. Düz koyu yüzeydeki sekiz Vulkan koşulunun tamamında dalgalanma arttı. Jasper’ın 74 yeni çizgi sıçramasından 60’ı kalktı, 48 yeni konum bozuldu. [NVIDIA 3,00](GROVEENERGY.md) hatası da arttı. [Sayısal ölçümde](GROVEPARITY.md) Larch’ta tek FP16 farkı bulundu. RX 9070 XT üzerinde gerçek oyun ölçümleri eksik. 2,00 ve 1,00 açılmadı.

[Komutlar ve CI kayıtları](GROVE-REPLAY.md) · [Kayıplar](evidence/grove_regressions.json) · [Literatür ve kaynak incelemesi](GROVE-RESEARCH.md)

## 20. seri · Renk büyüklüğü ve geçerli geçmiş

- [Giriş rengi](CHROMAGATE.md) yaklaşımı önceden doğru olan yüz binlerce renk farkını azalttı. [Güven değişimi](SUMSHIFT.md) tek başına yeni sıçramalar oluşturabiliyor.
- [Renk farkı normunun korunması](ROTBOUND.md) ve [yasal aralıkta dik yön](TANGENTBOX.md) daha iyi bir çözüm için teorik alan gösterdi. [Sınırlı öğrenme](TANGENTFIT.md) yedi aşamada etki koşullarını sağladı. N3 eğitim hatası V3’ün gerisinde kaldığından bu dört çözüm elendi.
- [Yerel Vulkan gözlemi](OCCUPANCY.md) iki ağda 95.508 hareketle açılan merkezde sıfır boşluk buldu. [Dalların etkisi](FITRETURN.md) ayrı değerlendirildi. Tanı koşularını aday sayısına veya CI toplamına ekleme.
- [Sector’ın parlaklık payı](SECTORPROBE.md) ve [30 birleşimin gerçek çıktıları](COMPONENT.md) tek bir bileşeni sabit tutmanın N1, Q ve saklanmış renk üzerindeki bedelini gösteriyor. Yeni deneyde parlaklık ve renk doğrultusunu birlikte çöz.
- [Canopy](CANOPY-SCENE.md) girdisi f3ee51a ile sabitlendi. Bütün adayları ve katsayıları sabitlemeden bu üç eş akışı puanlama. İşlemci testindeki tek güven değerinin GPU’da geçerlilik ve çevre desteğini ayrı ayrı temsil edemediğini unutma.

## Önceki kayıt · 18 seri ve 71 aday

**3,00 geçmedi. V3 korunuyor.** [Renk yönü](LOCK.md) deneyinde Jasper düz koyu duvardaki sekiz ve dokulu koyu yüzeydeki dört yazılımsal Vulkan koşulunun tamamında ortalama izi ve dalgalanmayı azalttı. Buna rağmen 192 çizgi koşulunda 74 yeni renk adımı, [Fern](FERN.md) sınavında 32 duruş kaybı ve [ayrılan NVIDIA bölgelerinde](LOCKENERGY.md) %4,96 daha yüksek N3 hatası var. Gerçek donanım ölçülmedi. 2,00 ve 1,00 bekliyor. [Komutlar, CI kayıtları ve çevrimdışı rapor](LOCK-REPLAY.md) · [Kayıplar](evidence/lock_regressions.json) · [Kaynak araştırması](RESEARCH.md).

## 19. seri · Renk değişiminin ve parlaklığın ayrı izlenmesi

- [Ortak yuvarlama](CELL.md) 74 olayı 16’ya indirdi, ama sekiz sorunsuz konumu bozdu. [Yerel kayıtlar](CELLLINES.md) hangi adreslerin değiştiğini gösteriyor. [Q’nun bir kodluk hareketinde](QSTEPS.md) çift duyarlıkta bile tamsayı, yasal aralık ve özdeşlik ayrı sınırlamalar getiriyor.
- [Sabit giriş rengi](COLOURFLOOR.md), [basit Q katsayısı](ANCHORBOUND.md) ve [ortak parlaklık sınırı](GREYBOX.md) incelendi. [Terim seçimi ve eğitim](SPARSEGREY.md) 96 bölgeyle sınırlı. Bu kayıtlar 18. serideki Jasper sonuçlarına eklenemez.
- [19. seri planı](GROVE-PLAN.md) 8 ve 16 terimde renk onarımını ayırıyor. [Ridge sınavı](RIDGE-SCENE.md) 02b0d0f kaydında, hiçbir yöntem çalıştırılmadan sabitlendi. Bütün adaylar ve eşikler sabitlenene kadar bu veriden puan üretme. [Mevcut güven kanalı](TRANSPORTCOST.md) bit düzeyinde kayıpsız ek işaret saklayamıyor.

## 18. serinin başlangıç notu · Renk farklarını ve etkinin alt sınırını birlikte korumak

[İlk tanı](QUANTGUARD.md) yarı güvende P bir kod değiştiğinde Mica’nın 52.860 / 47.990 yeni adımını 0 / 0’a indirdi. V3’ün renk farkının sabit olduğu alt küme ölçüldü. Q değiştiğinde 376 / 431 adım kaldı. Tam güvende Q etkisi 1,93268 ile 1,94’ün altında. Yöntem reddedildi. Sonraki hesapta merkez ile son sınırlamayı birlikte çöz. Çıktıdan sonra yapılan müdahalelerin renk ve ayrıntı maliyetini ayrıca denetle. Önce 96 eğitim bölgesinde bütün koşulları sabitle. 18. seri için henüz derlenmiş yeni bir aday yok.

[Karşılıklı komşuluk](AXISFIT.md) tek başına her üç stilde N1 ve N3’ü birlikte iyileştirmedi. [Yanlış yüzeyi ayırt etme](CONFIDENCE.md) deneyinde hareketle taşınan girdi daha iyi sıralama sağladı. İzin verilen kaynaklardan hızlı harekette bu bilgiyi ek okuma olmadan edinme ihtimalini denetle. Karşılaştırmada güncel RGB aynı kalırken farklı yüzey gelen ve aynı yüzeyde gölge değişen örnekler ayrılmalı. Bu amaçla [Fern](FERN-SCENE.md) yeni sınavı sabitlendi. Adaylar sabitlenmeden bu sınavda sonuç üretme. Driftwall artık bilinen karşı örnektir.

## Önceki kayıt · 17 seri ve 67 aday

**3,00 geçmedi. V3 kullanımda kalıyor.** [Karşı katkı](SUPPORT.md) deneyinde Mica düz koyu yüzeyde ortalama izi %46,85, dalgalanmayı %24,19 ve ani ışık hatasını %52,63 azalttı. 90 Hz’de gerileme, 192 çizgi koşulunda 94 yeni renk adımı, N1 ve son duruşta kayıp var. Donanım ölçümleri eksik. 2,00 ve 1,00 bekliyor.

[34 iş, 280.704 yazılımsal Vulkan karesi ve 253 test](SUPPORT-REPLAY.md) · [Ana deney planı](SUPPORT-PLAN.md) · [Eğitim](SUPPORTFIT.md) · [Sabit görüntüler](SUPPORTENERGY.md) · [Dönen kasnak ve gölge](DRIFTWALL.md) · [Sayısal doğrulama](SUPPORTPARITY.md) · [Kayıplar](evidence/support_regressions.json) · [Fazların ilk tanısı](SHARE.md) · [Hata alt sınırı](ORACLEBOUND.md)

## Önceki kayıt · 16 seri ve 63 aday

**3,00 geçmedi. V3 kullanımda kalıyor.** [Kanal kontrastı](SPECTRUM.md) deneyinde Iris 18 ışık koşulunun 16’sında izi azalttı. Ortalama hata %45,67 düştü. Düz koyu yüzeyde dalgalanma %6,58 arttı. N3 uzaklığı 4,05875’ten 4,13123’e çıktı. 192 ince çizgi koşulunda 70 yeni renk adımı kaldı. Bu aday ve diğer üçü reddedildi.

[32 iş, 264.192 yazılımsal Vulkan karesi ve 204 test](SPECTRUM-REPLAY.md) · [Sabit görüntü](SPECTRUMENERGY.md) · [Hareketli gölge](CHASE.md) · [Yuvarlama](SPECTRUMROUND.md) · [Parite](SPECTRUMPARITY.md) · [Eğitim](SPECTRUMFIT.md) · [Plan](SPECTRUM-PLAN.md)

### Ön araştırma · Üç stil ve tek katsayı takımı

[Üç stil için ortak çözümün sınırları](STYLEBOUND.md) 96 eğitim bölgesinde ölçüldü. Üç ek eşit sınır ve 20 bileşen için tek katsayı takımının yetersizliği kayıtlı matrislerde doğrulandı. 32 ve 44 boyutta çözüm var. Bu tanı son sınırlamayı ve hareketi içermiyor. Yeni aday eklenmedi. Sıradaki çalışma, P değişiminde renk farklarını koruyarak X ve Q’dan daha iyi bir merkez kestirmek.

## Önceki kayıt · 15 seri ve 59 aday

**3,00 geçmedi. V3 kullanımda kalıyor.** [Tek katkı deneylerinde](GAP.md) Galena düz koyu yüzeyde ortalama izi %46,85 ve dalgalanmayı %24,19 azalttı. Ortalama ışık hatası V3’ten %1,20 düşük, fakat 18 koşulun beşinde kayıp var. 192 çizgi koşulunda 256 yeni renk adımı görüldü. Dört yeni yöntemin de son duruş ve N1 hatası yüksek. 2,00 ve 1,00 bağımsız değerlendirmeye açılmadı.

[30 iş, 247.680 yazılımsal Vulkan karesi ve 152 test](GAP-REPLAY.md), [ışıkta ilk kare](GAPTRACE.md), [eğitim](GAPFIT.md), [deney planı](GAP-PLAN.md), [renk adımları](GAPPROBE.md), [214.990.848 sabit kanal karşılaştırması](GAPENERGY.md), [yeni saç ve ışık sahnesi](GLINT-SCENE.md), [32 koşulun ölçümleri](GLINT.md), [43.200 kare kamera](evidence/long_gap.json) ve [15. seri ret nedenleri](evidence/gap_regressions.json).

Sonraki araştırmada aynı sabit tahmini kullanmaya devam etmek N1 sorununu koruyacak. Yalnız 96 eğitim bölgesinde her stil için ayrı renk ve etki kısıtlarını birlikte çöz. Sabit merkezin rengi ile geçmiş düzeltmesini son RGB sınırında birlikte incele. Birinci karede tek katkı ile ikinci ve üçüncü karede geçerli geçmiş ayrı sınanmalı. 90 Hz düz koyu yüzeyi koru. Glint artık bilinen bir karşı örnek. Yeni mimari için yeni bir bağımsız sınav sabitle.

## Önceki kayıt · 14 seri ve 55 aday

**V3 kullanımda kalıyor.** [Duyarlılık deneyinde](NULLSPACE.md) Helium 3,00 düz koyu yüzeyde ortalama izi %46,85 ve dalgalanmayı %24,19 düşürdü. Aynı yöntem ani ışıkta %27,87 daha yüksek hata verdi. Orta parlaklıkta iki karelik parlama sonrasında ilk kare hatası 5,76’dan 11,67 koda çıktı. İnce çizgilerde 470 yeni renk adımı var. N1 arttı, N3 toplu olarak azalsa da 288 bölgenin 204’ünde arttı. 3,00 geçmedi.

[28 yazılımsal Vulkan işi ve denetim](NULL-REPLAY.md), [eğitim](SENSITIVITY.md), [etki ve NVIDIA](NULLENERGY.md), [32.768 bağımsız merkez](NULLPROBE.md), [son sınır](PROJECTION.md), [iki katmanda açılma](NULLVEIL.md), [18 ışık durumu](evidence/nulllight.json), [geçmiş etkisi](evidence/nullparts.json), [ışık payı](evidence/nullgap.json), [43.200 kare](evidence/long_nullspace.json), [kayıplar](evidence/nullspace_regressions.json).

Sonraki modelde ışık değişiminden sonra geçmişin kullanılabilirliğini ölç. Yalnız tek katkı bilindiğinde tam merkezin çıkışını kestir. Geçmiş düzeltmesindeki ortak kanal ve renk tepkilerini ayrı sına. Önceki sınavları eğitimde kullanma. Modeli ve yeni sınavı sonuçları okumadan sabitle. 2,00 ve 1,00 bağımsız değerlendirmeleri 3,00 geçene kadar bekleyecek.

## Önceki kayıt · 13 seri ve 51 aday

**3,00 geçmedi. V3 korunuyor.** [Bant serisinde](BAND.md) Ellipse’in ortalama iz ve dalgalanma hataları koyu düz yüzeyde %48,54 ve %21,32, koyu dokuda %36,48 ve %16,43 azaldı. Aynı adayda 90 Hz koşulunda iz ikinci ve üçüncü karede büyüdü. Ani ışık hatası %10,75 yükseldi. 192 çizgi koşulunda 474 yeni renk adımı var. Ölçümler işlemci ve yazılımsal Vulkan sonuçlarıdır. [Tekrar ve veri kaynağı](BAND-REPLAY.md).

[İlk üç kare](evidence/bandtail.json), [43.200 kare](evidence/long_band.json), [yarı saydam katmanlar](VEIL.md), [tek kod hassasiyeti](BANDSTEPS.md), [renk yönü](CALIBRATION.md), [bölgesel etki](BANDENERGY.md), [sayısal ret](BANDPARITY.md), [toplama sırası](BANDORDER.md) ve [13. seri kayıpları](evidence/band_regressions.json). Önceki kayıtlar korunuyor.

Sonraki araştırmada P değişirken Q sabit olduğunda, karşıt renk duyarlılığı yüksek yönleri parlaklık yönlerinden ayır. Eğitim için yalnız 96 bölgeyi kullan. İkinci ve üçüncü karede hatanın büyümesini ve sönmesini ayrı denetle. Daha önce ölçülen açılma, kafes ve yarı saydam akışlar artık bilinen karşı örnekler. Yeni mimari sabitlendikten sonra ayrı bir sınav üret. Gerçek NVIDIA hareket karşılaştırması ve fiziksel RX 9070 XT deneyi hâlâ eksik.

## Önceki kayıt · 12 seri ve 47 aday

**V3 kullanımda kalıyor.** [Yerel kestirim deneyinde](FLOW.md) Axial, düz koyu yüzeyde ortalama izi %38,65 ve dalgalanmayı %12,95 azalttı. Dalgalanma sekiz koşulun üçünde arttı ve 192 çizgi koşulunda 496 yeni renk adımı görüldü. [47 adayda en az bir gerileme](evidence/flow_regressions.json) kaydedildi. 3,00 geçmedi. Ürün ve oyun ayarları değişmedi.

[24 iş ve 198.144 yazılımsal Vulkan karesi](FLOW-REPLAY.md), [72 yeni akış ve zemin karşı deneyi](LATTICE.md), [120 kısmi açılma tekrarı](FLOWREPEAT.md), [işlemci ve Vulkan sayısal karşılaştırması](FLOWPARITY.md), [ayrı bölgelerde son etki](FLOWENERGY.md), [eğitim içi çapraz denetim](TRANSFERCV.md). Bir sonraki modelin eğitiminde bu sınavları kullanma.

## Önceki kayıt · 11 seri ve 43 aday

**V3 kullanımda kalıyor.** [Merkez ve renk tepkisi](MERKEZ.md) 10. ve 11. serinin karşılaştırmasını, [tekrar adımları](MERKEZ-REPLAY.md) tüm doğrulamayı içerir. Ürün değişmedi, sürüm yayımlanmadı. İki araştırma serisi, 22 GitHub Actions işinin toplam 181.632 yazılımsal Vulkan karesine dahil. 3,00 henüz geçmedi. Diğer iki güç düzeyi bağımsız değerlendirmeye açılmadı.

Ochre yedi hareket ve ışık ortalamasında V3’ü geçti. Buna karşılık koyu düz duvarda sekiz koşulun beşinde dalgalanma arttı. N1 görüntü hatası ve yeni renk adımları da arttı. [120 yeni akışta](UNSEEN.md) ve [iki katkı da güncelken](SYNCED.md) sınadık. Yeni mimaride öncelik koyu yüzeyin tam güncel renk cevabını düzeltmek. Önceki iki seriyle [bölgesel etki](TONALENERGY.md), [sayıların tutarlılığı](TONALPARITY.md), [açılma ve gölge](CONTACT.md), [işaretin çıkarılması](JOINTDIAG.md), [43.200 kare uzun hareket](JOINTLONG.md) ve [176 akış](SURFACE-CPU.md) karşılaştırmalarını koru.

## Önceki kayıt · İlk dokuz seri

**V3 kullanımda kalıyor.** Dokuz serideki 35 adayın her birinde [ölçülmüş bir gerileme](evidence/all_regressions.json) var. 1,00 ve 2,00 yalnız kilit kontrolü olarak çalıştı. Bağımsız değerlendirmeleri 3,00 geçişinden sonra yapılacak. Üründe veya ayarlarda değişiklik yok.

## Dokuzuncu serinin sonucu

Dokuzuncu seride Combined, düz koyu yüzeydeki ortalama izi %3,87 ve koyu dokudaki ortalama izi %17,52 azalttı. Aynı yüzeylerdeki dalgalanma sırasıyla %3,07 ve %6,31 arttı. Düz yüzeyde sekiz koşulun dördünde iz de arttı. Tek Witcher 3 sahnesinde N3 hatası %16,61 azaldı, N1 hatası %23,49 arttı. [Ölçümler ve uç değerler](INVARIANCE.md). Bu bulgulardan sonra [ayrı yüzey sınavının](SURFACE.md) kapsamı belirlendi.

## Settle örneğinde açılmanın ilk üç karesi

Tek bir adayın aynı testlerdeki sonuçları aşağıda. Küçük değer daha iyi. Sayılar örnekler üzerindeki ortalama hatalardır. Birimleri ve örnekleri farklı satırları toplamayın.

| Deney | Ölçüm | V3 | Settle |
|---|---|---:|---:|
| İşlemci, iki nesneyle 192 açılma | İlk üç karede iz | 2,5067 | 0,7670 |
| Aynı diziler | Dalgalanma | 3,8641 | 1,1730 |
| Yazılımsal Vulkan, düz koyu yüzey | İz | 0,09646 | 0,13528 |
| Aynı yüzey | Dalgalanma | 0,07458 | 0,13137 |
| Yazılımsal Vulkan, koyu doku | İz | 0,82018 | 0,68502 |
| Aynı doku | Dalgalanma | 0,64926 | 0,70580 |
| Witcher 3, 288 bölge | NVIDIA üçüncü çıktı hatası | 4,05875 | 3,35388 |
| Aynı bölgeler | NVIDIA ilk çıktı hatası | 7,61032 | 9,15277 |

[İki nesneli açılmada](RETURNING.md) üçüncü karede V3’ün temizlediği 130 koşulda Settle iz bıraktı. [Saç ve yapraklarda](RECOVERY-LONG.md) ilk açılma iyileşse de hiç kapanmamış yüzeyde 64 koşulun 60'ı kötüleşti. [Düz koyu yüzeyde](evidence/all.json) sekiz Vulkan koşulunda da dalgalanma arttı. [Tek sahnedeki JPEG karşılaştırmasında](STILLS.md) N3 için 70 bölgede hata arttı. N1 ve N3 ayrı hedefler. Bunlar eşlenmiş hareketli oyun çekiminin yerini tutmuyor.

## Hangi sonuç neyi gösteriyor?

- [Tekrar adımları ve kaynak kayıtları](REPLAY.md). Dokuz seri, iki vekil, 18 kabul edilmiş GitHub Actions kaydı ve yinelenen kontroller dahil 148.608 yazılımsal Vulkan karesi. [Yerel iki kaydın](LOCAL.md) V3 sonuçları arşivle birebir uyuşmadığı için puana katılmadı.
- [Sabit görüntü](STILLS.md), [renk bulaşması](TRANSFER.md), [yuvarlama](QUANT.md) ve [geçici değişimler](GRAD.md). 192 çizgi koşulunda sıfır yeni adım ölçülen Arc, genişletilmiş 2.304 koşulda renk karşılaştırmasında 72, boş yüzey karşılaştırmasında 126 yeni adım üretti.
- [Tarihsel değişim](INNOVATION.md), [eksik katkı](RESIDUAL.md), [ilk üç kare](RECOVERY.md), [iki nesneli bağımsız sınav](RETURNING.md), [uzun hareket](LONG.md). 43.200 karelik kamera dizileri üç seri için aynı. Tekrarlar bağımsız örnek sayısını artırmaz.
- [Gözlemin sınırı](SCOPE.md). Merkez bilgileri çakışan 1.024 çiftin 656’sında üç geçişli vekilin RGB8 cevabı farklıydı. Bu gözlem yalnız bu vekillere ve bu girdilere ait. Geçmişin kullanılabilirliğini ve aynı karedeki ölçümün güvenilirliğini ayrı sınamak gerekiyor.
- [Kaynak taraması](RESEARCH.md) ve [ilk deney planı](PLAN.md). Derlenmiş Settle için 674 okuma, 131 yazma ve 15 bariyer aynı kaldı. Statik matematik işlemi 10.754’ten 10.832’ye çıktı. Bunlar süre ölçümü sağlamaz.

Gerçek NVIDIA görüntü eşlemesi ve RX 9070 XT oyun deneyi eksik. Ortalama ve düşük yüzdelik FPS, kare süreleri, mikro takılma, giriş gecikmesi ve uzun oyun kararlılığı doğrulanmadı. Şimdiki sonuçlardan fiziksel GPU maliyeti veya sürüm kararı çıkarılamaz.

## Açılma sonrası inceleme

[Karşılıklı komşu desteği](PAIRS.md) dört ek CPU adayında renk ve tepe hatalarını birlikte çözemedi. [İkili Vulkan işaretçileri](GATE.md), düz koyu yüzeyde ilk açık karede Settle için gereken geçmişin hiçbir örnekte geçerli olmadığını gösterdi. Bu ayrım bir sonraki hesapta geçerli geçmiş gerektirmeyen ayrı bir açılma terimini sınamayı mümkün kılıyor.

[Açılma serisi](OPENING.md) geçmişi geçersiz olan yüzeylerde aynı karedeki artışlardan eksik olanı kestirdi. Dört adayın tamamında düz koyu zeminin dalgalanması 8/8 koşulda arttı. [Eğik yarıklarla eklenen yerel sınavda](DIAGONAL.md) yine 8/8 kayıp var. Bu sınavdaki 1.536 kare CI toplamına dahil edilmedi. [En kötü konumlar](WORST.md) kamera, yaprak ve iki nesneli açılma deneylerinde ayrı incelendi. Örneğin Settle’ın 42.480 karede RGB hatası azalsa da kamera duruşunda V3’ün renk farkı sabitken bir pikselde 20 kodluk renk sıçraması oluştu.

## Dokuzuncu serideki bulgular

[5.983.618 eşlenmiş piksel geçişinde](ATTRIBUTION.md) son artışa girmeden önceki ve sonraki renk farklarını ayırdık. Radial için 46.002 olayın 45.389'unda girişteki adım bir kodu aşmıyordu. [Toplam serisi](INVARIANCE.md), aynı ham toplamın iki faz arasında nasıl bölündüğünden bağımsız bir yanıt üretti. Buna karşılık 65.536 çiftte aynı RGB8 değerinin farklı kesirleri dört yöntemde de iki veya üç kodluk yeni renk adımlarına yol açtı. Simetrik sınırı etkinleştirmeyen örnekler bile her adayın olaylarının %96'dan fazlasını açıklıyor. Çözüm için yalnızca sınırı değiştirmek yeterli görünmüyor.

Bir sonraki deneyde iki hatayı ayır. Birinde yüzey doğru ve yalnız alt kod düzeyinde gürültü var. Ötekinde aynı merkezde farklı malzeme açığa çıkıyor. İlk durumda kararlı kalması gereken renk farkı, ikinci durumda tek karede değişebilmeli. Renk farkından bağımsız bir yüzey göstergesi olarak mevcut yeniden izdüşüm ve merkez girişinin önceki kareye göre değişimi incelenebilir. İşlemde bulunmayan renk geçmişini var sayma. Sıcak başlangıç, ilk geçiş ve duruşu ayrı say. Şimdiye kadar kullanılan sahnelerin tamamı yeni seçimler için geliştirme verisi sayılmalı. Yeni bir sınavı önceden dondur ve eski gerileme ölçülerini koru.
