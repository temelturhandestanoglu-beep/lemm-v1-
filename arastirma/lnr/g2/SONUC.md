Neverball 1.6.0, Linux X11/Xvfb, Mesa llvmpipe (fiziksel kart yok), 320×180 → 384×216 → 320×180, G2-F 391 ile gerçek fizik ve otomatik girdiler altında 1.801,000 saniye oynanış. G2 901,190 saniye açık, 899,810 saniye kapalı.<br>
Yerel araştırma kopyası `.work/portable/neverball-g2` ve [eğitilmiş model](models/fast.g2). Bu dizinde `python3 g2.py play --virtual --offline` ile otomatik sınama, X11 masaüstünde `python3 g2.py play --offline` ile etkileşimli oyun. **F3** açar ve kapatır. İlk kurulum ve kaldırma [README](README.md) içinde.

# LNR G2 araştırma sonucu

## Kararlar

**Canlı çalışma GEÇTİ**. İzinli açık kaynak oyun kopyasında fizik, yön ve kamera girdisi, hareketli sahne, HUD ve aynı kareye uygulanan eğitimli ağ birlikte yürüdü. Varsayılan etkileşimli pencere 800×600. Süre ve X11 kanıtları sanal ekran üzerindedir. **Oynanabilir aday KALDI**. 1080p ve 1440p için 60 gerçek FPS ve 16,667 ms p99 birlikte sağlanmadı. Fiziksel gölge, doku, hale, iz ve kırpma kararları da topluca geçmedi. **Silver ÖLÇÜLMEDİ**. **RX 9070 XT ÖLÇÜLMEDİ**. Windows istemcisi, gerçek ekran ve insan tercihi sınanmadı.

## Sekiz araştırma hedefi

|Hedef|Karar ve kanıt|Sonuç ve açık kalan|
|---|---|---|
|1. Kapasite|GEÇTİ · [eğitim](evidence/training.json), [ağırlıklar](models/)|G2-S8, S16 ve S32, 835, 2.819 ve 10.243 parametre. İki 3×3 evrişimle 5×5 alan. F ayrı, hafif oyun adayı. Geniş ağların tam kalite kabulü açık.|
|2. Izgara ve hale|Faz GEÇTİ, iki yönlü kenar KALDI · [faz](docs/faz.md), [hale](docs/hale.md), [ikiz deneyi](docs/ikiz.md)|16 konum ve tam dönemde S32 ve F iç farkı sıfır. Açık ve koyu kenar artığı kaldı.|
|3. Yeni veri|Üretim GEÇTİ · [ray2](docs/veri.md), [Cycles kontrolü](evidence/cycles.json), [kümeler](evidence/exam/manifest.json)|Işın izlenen ortak kesişim, farklı aydınlatma ve yüzey tepkileri, nesnesiz ikiz. 16 eğitim, 4 geliştirme, 8 sınav dizisi. Cycles küçük kontrol. Eğitim verisi ray2, gerçek yüz veya ticari oyun verisi yok.|
|4. Altı grup|Ölçüm GEÇTİ, ortak kalite KALDI · [malzeme tabloları](evidence/tablolar.md), [olaylar](docs/olaylar.md)|Metal ortalamada iyileşti. Taş ve ten benzeri yüzeylerde yeni A1 daha düşük hata verdi. Yüz kimliği ÖLÇÜLMEDİ.|
|5. Renk denetimi|GEÇTİ · [Ek A](evidence/ek-a.txt), [ray2](models/color.json), [oyun](evidence/game-train.json)|Ayrı eğitimden 3×3 matris ve üç ofset. Sınavda yeniden uyarlama yok. Renk düzeltmesi tek başına yeni hedefleri açıklamıyor.|
|6. Silver|ÖLÇÜLMEDİ · [eksik kayıt](evidence/silver.json)|Aynı X için doğrulanmış R ve R2, ayrıca gerçek çalışma kanıtı yok. Görünüm yakınlığı belirsiz.|
|7. Hareket ve HUD|KALDI · [ölçer](docs/olcum2.md), [sabit içerik](docs/hareket.md), [geçmiş](docs/temporal2.md)|Hareketli alanların içerik farkı ayrıldı. Yaş 1 izi, ters iz, titreşim ve maske eksikliği sürüyor. Gerçek oyun sahnesi HUD çiziminden önce işleniyor.|
|8. Performans|Sayısal eşlik GEÇTİ, yazılım hızı KALDI, RDNA 4 ÖLÇÜLMEDİ · [Vulkan](docs/vulkan.md), [GL](docs/gl-aktarma.md), [kip sabitleme](laboratuvar/spec/README.md)|Hassasiyet, şerit, bileşim ve bellek denemeleri kayıtlı. Yazılım sürücüsünde tutarlı hız kazancı yok. Yarım çözünürlüğe veya FP8'e geçilmedi.|

## A · Kapsam ve bütünlük · GEÇTİ

Birinci nesil başlangıcı `2b92ae57395e234bce435fd1881e79f4f3779360`. Eski kilit `8e3c848ea4e5f1422c4365191a5d1a4861c76504`. G2 sınav kilidi `d8a6cc4b1949b44f7f47e7a2bf49a36b11a927a6`. [A1 denetiminde](evidence/a1-final.json) 189 dosya ve modlar korundu. Kaynaklar, örnek veri ve dört karelik CPU çıktısı eşleşti. Vektör dosyası özeti `e959c3201cea380f6734988d61cdbbb835b9b36859a28950bdb9149d7263c16e`. A1 testlerinde 43/43, atlanan yok. G2 eklenmiş anlık kopyada çalıştırıldı. Ek A'da renk denetimi eski azalmanın %95,37'sini açıkladı, A1 sekiz dizinin yedisinde daha iyiydi. Eski sınav G2 için kör sayılmadı.

## B · Eğitilen ağ ve çalışan motor · GEÇTİ

Fiziksel ağlar ve kontroller için 35 çalışma, oyun için üç model × üç tohum. 391, 947 ve 2027 tekrarları birlikte raporda. 391 önceden seçildi. Ana çalışma başına 400 Adam adımı, 4×24² örnek, toplam 921.600 piksel konumu. Öğrenme eğrileri [ray2](evidence/learning.json.gz) ve [oyun](evidence/game-curves.json.gz) altında. Ray2 eğitiminde 384 kare, Neverball eğitiminde 16 bölümden 48 ayrı fizik anı. F yalnız RGB görür. Girdi ile dört komşunun farkından hesaplanan üç özellik, 3→8→1 ReLU ağı, kanallar arasında paylaşılan 41 etkin değer. [184 bayt ağırlık](models/fast.g2) kimliği `40bc2bbcfb988dd12b98b6fe6f70606e9e9dd7f938b66237513aeed417ec4d26`. Düz yüzeyde düzeltme sıfır. G2-F oyun kenarındaki örnekleme hatasını azaltmayı öğrenir. G2-S32'nin hedefi fiziksel ışık dağılımıdır.

[Parametre etkisi](docs/etkinlik.md) kontrolünde F için 41/41, S32 için en az 3.478/10.243 değerin çıktıya etkisi gözlendi. Her tensör ayrı sınandı. Daha fazla gözlenmemiş olması kalanların etkisiz olduğunu göstermez.

G2-F için [FP32 ve karma hassasiyet](evidence/vulkan-v3.json), [1201 karelik tekrar](evidence/vulkan-fast-chain.json) ve [oyun gövdesi](docs/oyun-yolu.md) aynı ağırlık kimliğine bağlı. Son katman için C++ CPU ve Vulkan FP32 eşleşti. Karma FP16 son çıktı hatası 0,000318'in altında. Sürücü lavapipe. Oyunda OpenGL shader'ı çalışır. Bağımsız CPU ve Vulkan yürütücüleri çevrimdışı doğrulama sağlar. Oyun herhangi bir A1, R, Sade, geçmiş kare veya başka bir ağ çağırmaz.

## C · Öğrenilmiş katkı · Küçük görüntüde MAE GEÇTİ, ortak kalite KALDI

**Fiziksel T**. Sekiz ayrı aile, tekrar tabanı sıfır. HUD dışı MAE ham 0,050172, eski A1 0,043840, eğitimden renk 0,050768, yeni veride A1 0,036574, yalnız piksel ağı 0,037619, S32 0,033929. S32'nin yeni A1'e göre kazancı için %95 eşli aralık [0,000968, 0,004239]. En kötü aile spiral'de 0,001568 geriledi. 0,001 üst sınırı geçilemedi. Doku 0,018262 ile yeni A1'in 0,017600 değerinden kötü. Gölge hatası 0,020188, tek pikselde 0,021947. Gölge kazancının alt sınırı 0,000195, ancak bazı ailelerde gerileme sınırı aşıldı. F'nin fiziksel MAE değeri 0,051717. Bu yüzden genel ışık veya geniş bağlam başarısı ilan edilmedi.

**Neverball T**. Karşılaştırma aynı fizik ve kameranın iki eksende iki kat boyutta tekrar çizimidir. Doğrusal 2×2 alan ortalaması kullanıldı. RGB8 kodlarında X=D=B, T=U, Z=P. [32 ayrı geometri](evidence/exam-game-audit.json.gz) ve [sekiz kilitli bölüm](evidence/exam-game.json.gz). 320×180'de ham 0,004120 → canlı 0,003873, kenar 0,023675 → 0,021926, doku 0,004352 → 0,004016. Oyun rengi 0,004774, yeniden eğitimli A1 0,004179, yalnız piksel 0,004186, sabit %25 komşu karışımı 0,004533. S32 bu hedefte 0,020241'e çıktı. F sekiz bölümün sekizinde hamdan daha yakındı. Bölüm kümeli 4000 örnekte hamdan kazancın %95 aralığı [0,00010610, 0,00043149]. En küçük kazanç map-ckk/02'de 0,00004434. Bu, tek oyundaki küçük görüntü için örnekleme ölçümüdür. Kırpma denetimleri ayrıca geçilmedi. İnsan tercihi ve başka oyunlara aktarım sınanmadı.

**Eşit hassasiyet tanısı.** Ana sınav canlı Y'yi kaydedilmiş sRGB8 üzerinden, renk ve yeni A1'i FP32 olarak puanladı. Aynı 24 anı [sRGB8'e eşleyip](docs/hassasiyet.md) tekrar hesapladık. F için 0,003873, oyun rengi 0,004720, yeni A1 0,004129, piksel ağı 0,004123. Yeni A1'e göre kazanç aralığı [0,00011337, 0,00044004]. Canlı ve çevrimdışı F, 4.147.200 kanalın beşinde yalnız bir kod ayrıldı. F'nin kırpması 0,002645, rengin 0,002151, yeni A1'in 0,004314, piksel ağının 0,004498, sabit karışımın 0,000871 oldu. Renge ve sabit karışıma göre en kötü bölümdeki gerileme 0,001497 ve 0,004535. Yöntemlerin hassasiyetini eşitlemek iki karşılaştırmanın sıralamasını değiştirdi. Kırpma kararı **KALDI**. Önceki kayıtlar ve eşikler aynı kaldı.

**Çözünürlük tanısı.** Önceden görülen sekiz bölümün yeni oturumları, aynı G2-F ve tam boyutta işleme. Her bölüm üç fizik anı. 1080p'de MAE [0,00101237 → 0,00093317](evidence/resolution-1920.json.gz). Sekizinde de azaldı. Kazanç için %95 aralık [0,00002607, 0,00015265]. Alt sınır 0,0001'i aşmadığından bu ölçekte katkı koşulu **KALDI**. 1440p'de [yedi geçerli bölüm](evidence/resolution-2560.json.gz) 0,00077356 → 0,00071458. Sekizinci bölümde bir yükleme anında kenar desteği yoktu. Yeni bir kör sınav veya eksik bölüm için telafi yapılmadı. Kalite **BELİRSİZ**. Farklı çözünürlükler aynı anda çekilmedi.

[Teorik sınır tanısı](docs/erisim.md) 1080p'de her konumda gerçek T'yi bilen seçicinin, ağın izin verdiği aralıkta bile 0,00051904 hataya inebileceğini gösterdi. T oyun sırasında kullanılamaz. Bu sayı bir model başarısı değildir. Tek başına düzeltmenin aralığı, gözlenen kalite sınırını açıklamıyor.

**Doğal çözünürlükte yeniden eğitim KALDI.** Ayrı [1080p geliştirme deneyi](docs/olcek.md) sekiz eğitim bölümü ve başka sekiz geliştirme bölümü içerdi. İki yeni ağ aynı 391 başlangıcı ve 400 adımla eğitildi. Deneyde eğitim çözünürlüğünü değiştirdik. Ayrı oturumlarda kameralar ve fizik anları da değişebildi. Hedef, yüksek örnekli oyun çizimiydi. Sekiz küçük eğitim bölümüyle MAE 0,00098797, sekiz büyük bölümle 0,00095737. Aynı geliştirme verisinde ham 0,00106699, kurulu F 0,00096511. Yeni büyük modelin hamdan kazancının %95 alt sınırı 0,00005723, kurulu F'den 0,00000033. Bu ölçekte yeniden eğitim tek başına yeterli olmadı. Aday oyun kopyasına taşınmadı.

## D · Faz GEÇTİ, iki yönlü hale ve iz KALDI

A1'de ilk ayrışma 4×4 blok ortalamasında. Eski gri basamakta hizalı koyu 0,0037593, iki pikselde açık 0,0083466. Tam dönemde fark sıfır. Geniş taramada A1 iç faz tepe 0,048939, yeniden eğitimde hizalı 0,062435 ve serbest 0,073318. Blok çıkınca ve kayan ortalamada iç faz sıfır. S32 ve F de sıfır. **Kenar sorunu sürüyor.** 18 basamakta plato hatası çıkarıldıktan sonra en yüksek açık ve koyu artık A1'de 0,019898 / 0,035065, S32'de 0,105489 / 0,030212, F'de 0,183714 / 0,183714. F konveks birleşimdir. Basamağın karşı yanından taşınan enerji iki işaretli hata üretir. Bunlar fiziksel renk aralığı dışına çıkış demek değildir.

Eski dizi 2→3 ile yeni yüzey 2→3 ayrı. [Enjekte edilen 0,07 olayı](evidence/measure2-v2.json) eski seçimde kaçtı, yeni ölçer doğru yüzeyde buldu. Örtülme sonrası ikizler, doğrulanmış geometrik yaş, hareket, derinlik ve hedefin kendi ışık değişimi kullanıldı. İlk sütun parlaklık, diğerleri eski renk yönü ve ters yöndeki doğrusal bileşenlerdir.

|Yol|surface_jump23|Yaş 1 ileri|Yaş 1 ters|Yaş 2 ileri|Yaş 2 ters|
|---|---:|---:|---:|---:|---:|
|A1|0,045493|0,002885|0,000124|0,000108|0,000066|
|Yeni A1|0,045051|0,003111|0,000562|0,000096|0,000083|
|S32|0,047730|0,009241|0,004394|0,000717|0,000296|
|G2-T öğrenilmiş, doğru akış|0,045419|0,008702|0,005075|0,005536|0,002846|
|F|0,042109|0,009166|0,000382|0,000107|0,000112|

Geçmişsiz modellerde aynı karedeki komşu renkler iz ölçüsünü yükseltebilir. [Deneyde](docs/hale.md) özdeş 5×5 bölgelerde fark sıfırdı. Öğrenilmiş geçmiş titreşimi 0,018754'ten 0,016159'a düşürdü, ancak yaş 2 iki yönlü iz arttı. Canlı yola taşınmadı. [İkiz cezası](docs/ikiz.md) geliştirmede her iki izi azalttı, koyu tepe iki katı geçti. Bunlar ek tanılardır.

[İnce çizgi tanısında](docs/profil.md) bir analitik aile ve 10.080 kesit için F'nin en yüksek konum, genişlik ve geçiş farkları sırasıyla 0,00778, 0,01434 ve 0,04385 piksel. S32 için 0,51575, 0,66755 ve 1,33385 piksel. S32 karşı ışıklı telin 192 geçişini kaybetti. Tanı sekiz bağımsız aile şartını sağlamaz. F için genel şekil koruma **BELİRSİZ**.

## E · Malzeme ve renk koruması KALDI, arayüzün bilinen maskesi GEÇTİ

Kilitli fiziksel hedefte S32 sabit / hareketli kazanç 0,4954 / 0,5008, enerji 0,4214 / 0,4367. F aynı hedefte −0,0018 / −0,0019. Sabit içerik tam piksel kaydırıldığında S32 ve F'nin hizalanmış çıktısı değişmedi. [Aynı X ve farklı hareket](docs/hareket.md) deneyinde G2-T'nin hatalı akışla kanal farkı 0,055838 oldu. Salt hızdan kaynaklanan bir kayıp gösterilmedi. Eşitlik güçlü etki kanıtı değildir.

S32 kroma 0,009700, yeni A1 0,009680. Koyu titreşim 0,008029 ve 0,006621. S32 siyah sapması +0,009178. Ek kırpılan kanal oranı 0,003340. HUD hatası sırasıyla maskesiz, otomatik ve bilinen maskede S32 için 0,080302 / 0,037193 / 0, F için 0,028445 / 0,000270 / 0. F'nin HUD çevresindeki fiziksel hatası 0,056281. Otomatik maske gerçek oyun kabulü sayılmadı. Oyunda sahne işlemi HUD çiziminden önce. İlk oyun sınavında farklı hassasiyetli ölçümde kırpma ham 0,004487, F 0,002645, renk 0,000911. Aynı bit derinliğindeki ölçüm C bölümündedir. Kırpma cezası [geliştirme deneyinde](docs/kirpma.md) yeterli kazanım vermedi.

|Doğrusal RGB MAE|Yeni A1|S32|F|
|---|---:|---:|---:|
|Ten benzeri|0,018995|0,019472|0,033609|
|Saç|0,030951|0,028777|0,042212|
|Kumaş|0,012728|0,012385|0,016438|
|Metal|0,126076|0,111229|0,172589|
|Taş|0,022822|0,024312|0,045497|
|Bitki|0,017919|0,017860|0,027567|

Bunlar kontrollü örnekler. Gerçek yüz kimliği, bütün saç ve kumaş yapıları veya tüm oyun olaylarını temsil etmez. [Olay testleri](docs/olaylar.md) ayrı tanıdır. Örnek sayıları, her alt gruptaki ölçüler, p95, alan, sönme ve aile farkları [tablolar](evidence/tablolar.md), [ham ölçümler](evidence/exam/rows.json.gz) ve [eşli kararlar](evidence/exam/paired.json.gz) içinde.

## F · Gerçek oyun ve sunum · GEÇTİ

Yalnız [Neverball 1.6.0](docs/oyun-kaynak.md) sınandı. Diğer oyunlar için doğrulanmış yerel kopya ve izinli bağlantı yoktu. İlk derlemede çevrimdışı olay sembolü eksikti. İlk açılışta derleme gecikmesi kısa yön girdisini kaçırdı. Ön renk tamponu okuması siyah döndü. Oynanıştan önce ısınma ve sunumdan sonra ayrı X11 penceresini okuma eklendi. İlk eş hedef, framebuffer yönü yüzünden aynı boyutlu çizimde 34 kod ayrıldı. Yön doğrulandıktan sonra yeniden çizimler kabul edildi. [İlk hatalar](evidence/failures.md) silinmedi.

G2-F rengi `hud_paint` öncesinde işler. Gerçek oynanışta hem iç SDL olayları hem özel Xvfb içinde [etkileşimli başlatıcının tuşları](evidence/interactive.json) kullanıldı. 800×600 easy ve fence için göstergede 0c6de46b, kapalı → açık → kapalı → açık ve ilerleyen işlenmiş kare. Tanıda aynı anda giriş X, işlem Y, HUD sonrası Z ve takas sonrası pencere P kaydedildi. [Paketli kontrol](evidence/packaged-toggle.json) ve [temiz tekrar](evidence/clean.json) aynı SHA-256 kimliğini taşıyor. Kapalı ve sıfır modelde hiçbir RGB kodu değişmedi. Etkinken bağımsız tahmin en çok bir kod ayrıldı ve düzeltilmiş pikseller HUD sonrasında kaldı. Aynı merkez RGB için komşuya göre ayrı düzeltmeler çıktı. [Eksik, bozuk ve uyumsuz modeller](evidence/game-fail-safe.json) etkinleşmedi. Ham karşılaştırma ve görüntüler yalnız yerelde.

Yükleme denemesinde map-mym/circuit2 1440p, 68. sunum ve 2.511. fizik adımı. Oyuna yeniden girildiği anda fizik ilerlemeden X, Y ve T siyah, HUD görünür, Z=P. Siyah bölge modele gelmeden vardı. [Önceden belirtilen ayrı tekrar](docs/gecis-plan.md) aynı üç örnekleme anında geçerli renkler verdi. İlk dışlama korunuyor. Her yüklemede siyah geçiş olmayacağı güvencesi **BELİRSİZ**.

## G · Canlı çalışma GEÇTİ, oynanabilir aday KALDI

[Son kurulum, 91 test ve geri alma](docs/temiz.md), [44 eğitimin tekrarı](evidence/clean-replay.json) ve [oyun izi](evidence/soak-fast.json) doğrulandı. Debian 13 x86-64, OpenGL uyumluluk profili ve Xvfb. Kullanıcı profili, ürün, kişisel oyun veya A1 yeniden yapılandırılmadı. Etkin ve kapalı oturumlarda grafik seçenekleri aynı, duvar saati ve kamera ilerlemesi birebir aynı değil. Bu nedenle görsel farklar farklı oturumlar arasında çıkarılmadı. Sunum sayısı gerçek FPS sayılmadı.

## H · Silver Optimized Quality ve Sade V3 güç 2.00 · ÖLÇÜLMEDİ

LNR-R1 doğrulayıcısı A1 kaynağının sabit kimliğini arar. [Eksik on dosya ve etkin çalışma şartları](evidence/silver.json) otomatik bildirilir. Profil, iki yuva, ACO, optimized=1, fallback kapalı, pass_path=7, FG kapalı ve bağımsız R2 kanıtı elde edilmedi. Sabit ve hareketli R benzerliği, doygunluk, gölge ve görünüm tercihinde üstünlük **ÖLÇÜLMEDİ**. Gerçek R ile fiziksel hedefin çeliştiği bölgeler **BELİRSİZ**. F'nin düz yüzeye ışık eklememesi, karanlık alanda dalgalanma ve S32'nin kenar hataları bağımsız T tanılarıdır.

## I · Yazılım hızı KALDI, RX 9070 XT ÖLÇÜLMEDİ

RX 9070 XT'de gerçek FPS, p99, gecikme, VRAM, güç, kararlılık ve yeniden başlatma **ÖLÇÜLMEDİ**. Linux yazılım sonuçları aşağıdadır. 4 vCPU kotası, Mesa 25.0.7 llvmpipe, vSync 0, FG kapalı, uygulama FPS sınırlayıcısı eklenmedi. Arkada başka oyun koşuları, derleme ve öğrenme de çalıştı. Sistem yükü çiftler boyunca sabit tutulamadı. Açık/kapalı oranından donanım maliyeti çıkarılamaz.

[On iki koşu](evidence/performance.json), [anonim kare dizileri](evidence/performance.frames.gz) ve [tüm tekrarlar](evidence/tablolar.md) aynı ağırlık ve G2 ikilisine dayanıyor. A kapalı, B açık. İki çözünürlüğün her birinde AB/BA/AB sırasıyla üç çift, ayrı süreçler, ilk 120 oynanış sunumu hariç. Her koşuda 1.005–1.171 farklı fizik adımı ve 120,57–538,28 saniye etkin ölçüm. FPS için aynı fizik adımı en fazla bir kez sayıldı. Süre ve tepe değerlerinin her sütunu üç tekrarın ortancasıdır.

|Boyut|G2|Gerçek FPS|p50 ms|p95 ms|p99 ms|En uzun kare ms|
|---|---|---:|---:|---:|---:|---:|
|1920×1080|Kapalı|7,210|118,878|251,825|346,309|638,659|
|1920×1080|Açık|3,607|233,951|511,628|672,255|1.062,912|
|2560×1440|Kapalı|4,368|201,381|414,132|557,255|759,345|
|2560×1440|Açık|2,080|427,277|722,739|936,877|1.190,506|

12.494 etkin sunum aralığının tümü 16,667 ms sınırını aştı. Her koşu tek sürekli aşım kümesi. İşlem atlaması ve kaydedilmiş GL hatası yok. G2 çağrısının CPU tarafındaki ortanca süresi açık üç tekrarda 1080p'de 103,49–152,45 ms, 1440p'de 210,88–275,90 ms. Kopyanın GL damgaları sırasıyla 13,63–21,83 ve 31,19–40,13 ms. F tek çizim geçişinde model ile bileşimi birleştiriyor. Çizim damgalarının sıfıra yakın değerleri bu sürücüde işlerin ayrıştırılması için yeterli değil. Damgalar CPU süresine eklenmedi. G2 kapalıyken bile oyun bütçeyi aşarken model değişimiyle tek başına 60 FPS beklenemez. [Giriş dönüşümü tablosu](docs/gl-aktarma.md) ve [Vulkan kip sabitleme](laboratuvar/spec/README.md) tekrarlanabilir bir hız kazancı vermedi.

Uzun tanıda G2-F ile 1.801,000 saniye etkin oynanış, 73.137 oyun sunumu, 30.069 işlenmiş ve 43.068 kapalı. 91 bilinçli geçiş, 129 yeniden giriş, 1.503 geçiş sunumu ve 2 boyut değişimi. 320×180 → 384×216 → 320×180. Etkin işlem atlaması ve bildirilen GL hatası sıfır. İlk sürecin ardından fence'te yeni oturum, 63 gözlem, son ekran farkı sıfır. Ayrıca [ayrı S8 oturumu](evidence/soak-s8.json) 1.801,167 saniye ve 91 geçiş tamamladı. Bu iki kanıtın model ve ikili kimlikleri birbirinin yerine kullanılamaz. Uzun kayıt boyunca ekran piksellerinin tamamı geri okunmadı. Tek tek her karede bozukluk olmadığını bu sayaçlardan kesinleştiremeyiz.

**Uzun kayıt denetimi GEÇTİ.** İlk F koşusundaki RSS artışı +8.920 KiB idi. Yalnız tanı yolunda kapanışa kadar biriken satırları [sabit 393.216 baytlık iki bloklu kayıtla](docs/bellek.md) değiştirdik. Etkileşimli yolda zaten kayıt yok. [Ayrı 30 dakika](evidence/bounded-30.json) boyunca 98.571 satır kayıpsız, 96.671 oynanış sunumunun 40.563'ü işlenmiş ve 56.108'i kapalı. 91 durum değişimi, 129 yeniden giriş, 2 boyut değişimi, hata ve atlama sıfır. Yeni oturumda 64 ekran örneği eşleşti. RSS artışı +2.284 KiB, son 60 saniye −4 KiB. Bu Linux sistem belleğidir. VRAM için sonuç vermez.

## J · Kalan engeller ve sonraki deney

**ENGELLİ — oyun kabulü tamamlanmadı.** Çalışan Linux istemcisi, eğitilmiş ağırlıklar ve temiz kurulum testleri korunuyor. Dar F ağı örnekleme hatasını küçük çözünürlükte ölçülebilir biçimde azaltıyor. Geniş S32 ışık hedefinin ortalama hatasını düşürse de bazı bölgelerde iz ve hale büyüyor. İki ağın başarıları tek bir model çalışıyormuş gibi birleştirilemez. Bugünkü kanıtla aynı F'nin yalnız daha hızlı kartta çalıştırılması görsel kabul için yeterli görünmüyor.

**ÖLÇÜLMEDİ** olanlar fiziksel RX 9070 XT, eşlenmiş Silver R ve R2, doğrudan girişten ekrana gecikme, fiziksel VRAM davranışı, insan tercihi, doğrulanmış yüz kimliği, Windows ve diğer oyunlar. [Erişilebilen ortamda](evidence/start.json) donanım çizim düğümü ve özel fiziksel ekran yok. Yazılımsal X11 ve Vulkan ile oyun ve sayısal doğrulama yapıldı. Bu ortamın sonucu donanım kararına dönüştürülmedi. Kayıt dışı yeni bir oyuna veya kullanıcı verisine erişim varsayılmadı.

**İlk sonraki deney** aynı modelle [RX 9070 XT üzerinde kapalı/açık performans](docs/yerel-kart.md). Kart, sürücü ve ekran doğrulanıp dış yük sabitlendikten sonra 1080p ve 1440p'de AB/BA/AB. Her koşuda ilk 120 oynanış sunumu sonrası en az 1.000 farklı fizik adımı ve 120 saniye, en az 60 gerçek FPS ve en çok 16,667 ms p99. Bütçe karşılanırsa yalnız o karttaki hız engeli kalkar. Sonraki kalite seçimi bağımsız yeni sınav gerektirir. Bu adım Silver kabulü sağlamaz.

**Araştırma dalı.** [Uzak dalda doğrulanan ilk G2 kaydı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/15ce778ddfacd59819ab61003b168aaeb7e36d05) eğitim, model, motor, oyun bağlantısı, başarısız deneyler ve 12 performans koşusunu içeriyor. [Araştırma dizinindeki](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/arastirma/lnr/arastirma/lnr/g2) güncel kayıt için `python3 g2.py continue` yerel ve uzak kimlikleri karşılaştırır. [Devam durumu](state.json) son kanıt commit'ini içerir. Raporu ve denetim dosyalarını da içeren son kimliği `git rev-parse HEAD` verir. [Dosya denetimi](evidence/checksums.json) kendi dosyası hariç tüm izlenen G2 dosyalarının SHA-256 özetlerini taşır. Yalnız G2 dosyaları, küçük ağırlıklar ve anonim sonuçlar paylaşılır. Oyun varlıkları, oyun ikilisi, kullanıcı profilleri ve görüntüler paylaşılmaz. Ana ürün, PR, etiket ve sürüm yayını kapsam dışındadır.
