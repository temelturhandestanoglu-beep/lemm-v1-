# Lemmylevni 1.0 final · NR dahil

**Kurulum paketi** — `Lemmylevni-1.0-NR-Dahil.zip` · **517.590.435 bayt** (**493.61 MiB**).

SHA-256: `530a5cc047f62800e7becc496bb2ee840de2e563da8a1779825ab08c9029d116`.

Açılmış ürün envanteri **1.963 dosya / 859.811.391 bayt**. Kaynak, derlenen bileşenler ve kurucu aynı `caadef6a691b1e7758b3612127760f76db24d363` kimliğine bağlıdır. Kabul edilen OptiScaler.dll ürün metni `1.0 final`, sayısal ürün sürümü `1.0.0.0` olarak doğrulandı. Upstream dosya sürümü `10.0.0.1` korunmuştur.

**Yeni sürüm çizgisi:** Kullanıcının 26 Kasım 2026 kararıyla bu paket **Lemmylevni 1.0** adını taşır. Mevcut geliştirmeler korunmuştur.

Bu sürüm Warhammer’da F5 hareketi toparlandığında XeFG’nin fazladan ara kare atlamasını, Black Flag’in de kullandığı D3D12 yolunda Daniel NR’nin değişen gönderim kuyruğuna bağlanamamasını ve Daniel MFG’nin sonraki açılış için kaydedilmesiyle ilgili sorunları düzeltir. Mevcut F5, çözünürlük, model, kalite ve geçiş sayısı tercihleriyle çalışır. Paket 2.3.8.2 üzerine tek `KUR.bat` akışıyla kurulur.

## Warhammer Space Marine · F5 açıkken XeFG

**Günlükteki bulgu.** Space Marine Master Crafted Edition, `Upscaler → XeFG` yolunda 2560×1440 son görüntüden hareket tahmini kullanıyordu. 00:39:01.480 civarında XeFG 188 gerçek sunumun 96’sında tek kare bildirdi. Bu aralıkta SDK etkin, kabul edilen çarpan 2× ve hata sayısı sıfırdı. Yakındaki beş saniyelik pencerede NR 395 girdinin hiçbirini değiştirmemişti. Mochizuki’nin ilk GPU ölçümü 00:39:02 civarında geldi. Ara kare kaybı, NR’nin görüntüyü değiştirdiği bir sonuç kaydedilmeden önce de görülüyordu. `OptiScaler(20261125-214134).log`, satır 176–178, 428–431, 1361, 1365–1367, 1374–1376.

F5 güven raporlarında 1.445 düşük güven, 526 temiz toparlanma ve 64 sahne kesmesi kaydı var. Bu toplamlar SDK sunum sayaçlarından farklı zaman pencerelerine ait. Düzeltmenin kapsadığı temiz toparlanma karelerini sayılardan bire bir çıkarmak mümkün değil. Rehber hazırlığının 82 tamamlanmış GPU örneği 0,844–1,515 ms aralığında, medyan 1,232 ms. Bu süre rehber işine ait. SDK’nın ara kare üretim süresi ve ekranda gösterilen FPS ayrı ölçümler gerektiriyor. `OptiScaler(20261125-214134).log`, satır 517, 529–1510.

**Kaynakta düzeltilen davranış.** XeFG, sıfırlama işaretiyle gelen gerçek kareyi geçmişe alır ve o karede ara kare üretmez. F5’in sonraki ölçümü temiz olsa bile eski kod toparlanma durumunu tekrar sıfırlıyordu. 1.0, aynı kaynağın kesintisiz devamında önceki sıfırlamanın SDK tarafından kabul edildiği doğrulanırsa ikinci sıfırlamayı atlar. Bunun için gerçek reset biti, başarılı kaynak ve sabit etiketleri, `S_OK` ve mevcut tek SDK sorgusundan aynı sunuma bağlı, etkin XeFG durumu ile tek gerçek kare kanıtı gerekir. Düşük güvenli veya eski hareket verisinde, kesmede ve hatalı SDK sonucunda korumalar sürer. Beklenen fayda, bu koşulları karşılayan toparlanma karelerinde fazladan ara kare kaybının kalkmasıdır. Üretim yolu `PresentExperimental.h`, `menu_overlay_dx.cpp`, `XeFGCutContinuity.h` ve `FG_Hooks.cpp`.

## Black Flag Resynced · Daniel NR ve gönderim kuyruğu

**Günlükteki bulgu.** Son Black Flag oturumu Daniel hostunu NR kapasitesiyle hazırlamıştı. INI’deki `NrBackend=auto` bu derlemede Mochizuki’yi seçiyordu. 2560×1440 Mochizuki kayıtları ve NR iş numaraları bunu doğruluyor. Örneğin Mochizuki kare 4829, AMD köprüsünde GPU fence’i tamamlanan iş 4829 ile eşleşiyor. Fiziksel sunum bilgisi `unknown`. Eklemeli eski NR günlüğünde 43 `record_failed` bulunan ayrı bir bölüm var. Dosyadaki zaman ve PID bilgisi eksik olduğu için bu olayların her birinin nedeni bilinmiyor. `OptiScaler(20261125-214114).ini`, satır 467–471 ve 608–614. `OptiScaler(20261125-214120).log`, satır 157–165 ve 1572–1601. `mochizuki_nr(20261125-214114).log`, satır 270. `amd_nr_frames(2).log`, satır 2536–3544 ve 5311.

**Kaynakta düzeltilen davranış.** Daniel seçili yerel D3D12 yükseltme öncesi yolda, oyun açık kuyruk vermediğinde köprü doğrulanmış kuyruğu kullanıyordu. Oyun aynı komut listesini yeni bir kuyrukta yürütürse güvenlik kontrolü Daniel işini o karede iptal ediyordu. Sonraki kare eski kuyruğa tekrar bağlanabiliyordu. Yeni sürüm en yeni geçerli yürütme kuyruğunu kendi komut listesinden öğrenir. Kuyruk aynı cihazda, DIRECT türünde ve geçerli kaynak nesline ait olmalıdır. Daha eski, gecikmiş bir liste bu tercihi geri alamaz. Uyuşmayan mevcut kare oyunun görüntüsünü kullanır. Sonraki kareler, eski işin fence ve kaynak ömrü koşullarından geçerek doğrulanmış kuyruğa bağlanır. Auto Mochizuki’yi seçmeye devam eder. Daniel motoru menüden açıkça seçilir. Üretim yolu `AmdBridge.cpp` ve `LmxxfEvaluateCut.h`.

## İki oyun · Daniel MFG seçimi ve model keşfi

**Günlükteki bulgu.** Black Flag açılışında kare üretimi `DLSSG → DLSSG → Apex Neural Rendering FG`, Space Marine açılışında `Upscaler → XeFG` idi. Her iki Daniel hostu `requested_fg=0`, `checked_fg=0` ve `fg_ready=0` bildirdi. Bu dizilim Daniel MFG’nin o açılışta istenmediğini ve FG modelinin denetlenmediğini gösteriyor. Daniel MFG’nin NGX oluşturma ya da GPU değerlendirme hatası bu oturumlarda gözlenmedi. Space Marine günlüğü, Daniel veri dizinindeki `nvngx_dlssg.dll` dosyasının genel NGX taramasında bulunduğunu da gösteriyor. `OptiScaler(20261125-214120).log`, satır 16–19, 128–164, 188, 1260. `OptiScaler(20261125-214134).log`, satır 16–20, 174, 242–279 ve 488–489.

Black Flag INI kopyası `XeFG` çıkışını gösterirken açılış kaydı `DLSSG` çıkışıyla başlıyor. Oturumdaki sağlayıcıyı belirlemek için açılış satırlarını ve SDK çağrılarını esas aldım. RTXMFG Universal durumundaki `route=pending` ve sıfır sunum sayaçları da Universal’ın kendi izleme yoluna ait. OptiScaler, Black Flag’de ANR ile 2, 3 ve 4 karelik SDK grupları, Space Marine’de XeFG ile iki karelik gruplar kaydetmiş. `OptiScaler(20261125-214114).ini`, satır 13–16. `OptiScaler(20261125-214120).log`, satır 2037, 23158 ve 36710. `OptiScaler(20261125-214134).log`, satır 1502–1503.

**Düzeltme.** Desteklenen DirectX yolunda **Daniel DLSS MFG** tercihi, dosyalar henüz hazır olmasa da sonraki açılış için kaydedilebilir. Menü dosya durumunu ve kaydetme sonucunu ayrı gösterir. Hazır olma kontrolü düzenlenen runtime ve veri yollarını yeniden değerlendirir. Başlangıç iş parçacığı iki yolu tutarlı bir çift olarak okur. Çalışan sağlayıcı, oyun yeniden açılana kadar kendi oturumunda kalır. Yönetilen ve özel NeuralHub dizinlerindeki indeksli modeller genel NGX aramasından ayrılır. Aynı oturumda onarılan indeks sonraki DLL aramasında yeniden okunur. Dizin bağlantıları kanonik yollarla eşleştirilir. İndeks yeni bir modele yönlendirilse de çalışan hostun ilk NR ve FG model dosyaları özel rolünü korur. Aynı veya kardeş dizindeki ayrı oyun DLL’leri aramada bulunabilir. Daniel kendi model indeksini okumaya ve başlangıçta host, model ve yetenek doğrulaması yapmaya devam eder. Bu düzenlemeler seçimin kaydedilmesini ve doğru dosyanın kullanılmasını sağlar. Bu denetimler fiziksel Daniel MFG kare üretimini ölçmez. Üretim yolu `menu_common.cpp`, `DanielRuntime.cpp`, `Config.cpp` ve `Util.cpp`.

## Kurulum ve kullanım

1. Oyunu kapatın. Arşivi oyun klasörü dışında açıp `KUR.bat` ile oyunun gerçek EXE’sini seçin. 2.3.8.2’den geçiyorsanız önceki kurulumda seçtiğiniz EXE’yi kullanın. Aynı kurucu NR ve FG çalışma zamanını hazırlar ve otomatik veri yolu kullanıldığında oyuna özel `index.ini` dosyasında `[nr]` ile `[fg]` kayıtlarını oluşturur. Geçerli mevcut modeller önceliklidir.
2. **Daniel NR** için oyunda **Neural Rendering → Daniel** seçin. 0.10.0-pre.1 hostu ve `[nr]` modeli hazır olduğunda motor aynı oturumda değişebilir. Sonraki açılışta tercihi korumak için **Ayarları Kaydet** seçeneğini kullanın.
3. **Daniel MFG** için desteklenen DirectX oyununda kare üretimi menüsündeki **Daniel DLSS MFG** seçimini kaydedin, ardından oyunu tamamen kapatıp açın. Düğme `Upscaler` girişini seçer. Ayrı **Daniel – oyunun FSR FG girişiyle** düğmesi uygun D3D12 oyunlarında oyunun FSR FG girişini kullanır. Bu yolu seçerseniz oyunu yeniden açtıktan sonra oyunun FSR Frame Generation ayarını açın. Daniel MFG’den başka sağlayıcıya geçerken de oyunu yeniden açın. `[fg]` modeli bu seçime aittir.
4. Önceki kuruluma dönmek için `GERI-AL.bat`, kaldırmak için `KALDIR.bat` kullanılır. Yükseltme tercihleri, Daniel geçiş sayısını ve mevcut model dosyalarını korur. Özel model ve runtime yolu kullanan kurulumlarda ayrıntılar paketteki `DANIEL-KURULUM.md` dosyasındadır.

## Doğrulama ve kapsam

İncelenen 16 girdi dosyasının SHA-256 envanteri `input-log-manifest.json` dosyasındadır. Günlüklerin tabanı 2.3.8.2 `0971c53f3e23` sürümüdür. Kaynak regresyonları, F5’in kabul edilmiş reset geçmişini, Daniel NR kuyruk devrini ve Daniel MFG’nin seçim ile dosya keşfi sınırlarını inceler.

| Doğrulama | Sonuç |
|---|---|
| Windows hedefli yerel çapraz derleme | 7/7 bileşen geçti |
| CPU, sanitizer ve yazılımsal Vulkan iş akışı | 42/42 grup geçti |
| PowerShell kaynak ayrıştırması | 16/16 geçti |
| Tam NR-Dahil kurulum matrisi | 34 vaka değerlendirildi: 30 uygulanabilir, aynı baytlı bileşenler için 4 N/A; 82 komut |
| x64 yaşam döngüsü | 9/9 komut geçti |
| x86 yaşam döngüsü | 5/5 komut geçti |
| Ayarları koruyan yükseltme, tekrar deneme ve geri alma | x64 4/4, x86 4/4 aşama geçti |
| Ayrı INT4 argüman kontrolü | Geçti |

Kurulum, onarım, kaldırma ve geri alma kapsamında **104 gerçek PowerShell komutu** çalıştı: **82 sıfır dönüş**, **22 beklenen ret**. Beklenen retler eksik, değiştirilmiş veya karışmış bileşenleri yazmadan önce durdurur; beklenmeyen hata yoktur. Dört N/A vaka çalıştırılmış ret gibi sayılmadı. 16 kaynak ayrıştırması ve ayrı INT4 kontrolü 104 sayısına dahil değildir.

Genel ana matris tarihsel 2.3.1 tabanını da sınar. **2.3.8.2 → 1.0 geçişi** ayrı x64/x86 yaşam döngüsü ve ayar testlerinde, son teslim edilen paketin sabit kimliğiyle doğrulandı. Ayar senaryosu 2.3.8.2 → 1.0 → 1.0 tekrar deneme → 2.3.8.2 geri alma sırasını geçti. Test edilen teslim NR-Dahil sürümüdür.

Kabul edilen son çalışma `resume-01/package-execution.json` ile kayıtlıdır. İlk paketleme işleminin yürütme oturumu tamamlanmadan erişilemez hale geldi; nedeni belirlenemedi. Kısmi kayıtlar tarihsel kanıtta saklandı ve başarılı toplamına katılmadı. Aynı değişmemiş kaynak, derleme ve hazırlanmış paket doğrulanarak tam kurulum matrisi, iki mimarinin yaşam döngüsü ve son arşivleme tamamlandı.

Bu komutlar **Linux üzerindeki PowerShell** ile çalıştı; Windows hedefli bileşenler yerel çapraz derlendi. CPU testleri ve yazılımsal Vulkan kontrolleri gerçek Windows oyunu veya fiziksel GPU çalışması olarak sunulmuyor. Son bağımsız incelemede kaynak, bileşen, kurucu, arşiv ve test makbuzlarında kritik ya da önemli tutarsızlık bulunmadı. Ayrıntılar `Lemmylevni-1.0-Dogrulama.zip` içindedir.

**Kaynak ve hafıza:** Ürün commit’i `caadef6a691b1e7758b3612127760f76db24d363`; Git ağacı `636e511f7ed071f789bfbf7324652143b2944f0d`. 9.420 izlenen dosya, 492.674.550 kaynak baytı ve 267 commit’lik tam geçmiş doğrulandı. Kanonik kaynak envanteri SHA-256: `37f61ea008aaff0a9a5fe79b7c4fa32707cab3d0fe067a22a0efd46d84fbeb00`.

[Özel GitHub kaynak kurtarma kaydı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/d251bea341b3fd9a9fa430b736ff565be1aeb855/development/recovery-v100-20261126), ürün commit’inden ayrı `d251bea341b3fd9a9fa430b736ff565be1aeb855` kontrol commit’idir. 19 kontrol dosyası GitHub’dan yeniden okunup SHA-256 ile karşılaştırıldı. Oradan okunan araç ve parçalar, yeni commit’i içermeyen bağımsız 2.3.8.2 kaynak kopyasına uygulandı; yukarıdaki dosya sayısı, tam geçmiş, ağaç ve kanonik özet birebir eşleşti. Varsayılan dal değiştirilmedi.

**Bundan sonraki sürüm çizgisi 1.0’dır.** Bu kullanıcı kararı [Agent Operating Guide](https://app.notion.com/p/414ce7dda3a8816eb98df8986c870941) ve [ana proje arşivine](https://app.notion.com/p/414ce7dda3a881f1a7e3f615d6df4925) kaydedildi. 2.3.8.3 yayımlanmamış aday olarak tarihsel kalır. Eski tarihsel 1.0 sürümüne dönüş yapılmadı.

Bu doğrulama kapsamı Windows hedefli derleme, kontrollü çalışma zamanı testleri ve kurulum senaryolarıdır. Fiziksel RX 9070 XT üzerinde oyun içi FPS, gecikme, görüntü kalitesi veya Daniel sağlayıcısının gerçek kare çıktısı ölçülmedi. Sürümün doğrulanmış kazanımı yukarıdaki üç kaynak davranışıyla sınırlıdır.

## Uygulama kararları

- Kullanıcının üç düzeltme ve hazır tek paket talebiyle çalışma sürdürüldü. Ayrı uygulama alanları paralel yürütüldü; ortak sınırlar bağımsız incelemelerde denetlendi. Paralel çalışmanın riski olan arayüz uyumsuzluğu, birleşik derleme ve tam iş akışında kontrol edildi.
- Güncel logdaki Auto/Mochizuki seçimi korunarak Daniel zorla etkinleştirilmedi. Bunun sonucu, Daniel NR ve Daniel MFG için ayrı kullanıcı seçiminin geçerli kalmasıdır. Hostun hazır olması tek başına o motorun çalıştığı kabul edilmedi.
- Mustafa’nın 26 Kasım 2026 talimatıyla sürüm çizgisi **1.0** olarak yeniden başlatıldı. Bu, güncel düzeltmelerin ve özelliklerin korunduğu yeni numaralandırmadır; eski tarihsel 1.0 kaynağına dönülmedi. 2.3.8.3 yalnız yayımlanmamış geliştirme adayının adıdır. Önceki 2.3.8.2 ZIP’i ve mührü değiştirilmedi. Bu karar hem Agent Operating Guide hem ana proje arşivine kaydedildi.
- Son aynı kullanıcıya özel NR-Dahil tesliminin doğrulanmış model ve kurucu varlıkları aynı baytlarla kullanıldı. Eski 0.7 aktarım belgesinin paket bileşimi yerine son teslim kapsamı esas alındı. Yeni bir kapalı sağlayıcı edinilmedi ve herkese açık yayın yapılmadı. Bu karar, önceki tam paketin bileşimini korur; farklı paket bileşimi tercih edilirse ayrı bir dağıtım gerekir.
- Kaynak, ayrı geliştirme dalı ve özel kurtarma kaydıyla korundu. Varsayılan dala birleştirme yapılmadı. Böylece teslim edilebilir paket ile ana dalda birleştirme kararı ayrı kalır.
