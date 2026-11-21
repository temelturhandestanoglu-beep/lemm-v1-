# R7 birleşik inceleme sonucu

İncelenen bütün, doğrulayıcı commit'i `304d609`, geri yükleme/rapor commit'i `a84c050` ve nihai C++/PowerShell/workflow çalışma ağacıdır. Önceki ara rapor aşağıdadır.

**Karar.** Yaşam döngüsü, iki bağımsız soak eşiği, aktif nesne kimlikleri, gerçek tanılama ve Windows çalıştırma akışı için açık kritik veya önemli statik bulgu kalmadı. Windows/MSVC bağımlı sonuç ancak gerçek süreç makbuzu ve geri yüklenmiş izin yeniden doğrulanmasından sonra verilebilir.

| Yeniden oynatma | Sonuç |
|---|---|
| Geçerli sentetik soak | 12 döngü; ilk çevrim sonrası 342.000.000 µs grup süresiyle kabul |
| Yaklaşık 4 s render ve son cycle_end alanlarında 300 s ek süre | İlk çevrim sonrası yetersiz render grubu süresinden ret |
| Son grup ve döngü sonunu birlikte 300 s kaydırma; nihai groupWorkUs toplamını da eşleme | Grup içinde 60 s ilerlemesizlikten ret |
| B'nin açılış ve tüm packet liste kimliklerini canlı A'ya eşleme | Eşzamanlı ortak komut listesinden ret |
| Nihai groupWorkUs alanını 100 µs değiştirme | Bağımsız grup süresi toplamıyla uyuşmazlıktan ret |

Testler geçici kayıt dosyalarıyla yapıldı; orijinal adres geri dönüşümlü fixture kabul edildi. C++ sürücüsü bağımsız A ve B kuyruklarını, liste ve feature sahipliğini denetliyor. Doğrulayıcı iki aktif listenin ve iki zincir için gözlenen kaynak/arka tampon kümelerinin ayrılığını denetliyor. Yeniden açılmada eski adresi kullanmak serbest. C++ ilk döngünün sonuna kadarki işi çıkarıp kaynağın ve sentetik görüntülerin üretildiği grup aralıklarının toplamında 300 s ister. İlk ve son tamamlanan döngü arasında 300 s koşulu ayrıca uygulanır. Rapor aralıkları tekrar toplar. Bu süre CPU duvar saati süresidir; fence beklemesini ve Present'i kapsar.

PowerShell artık Python uygulamasını kesin yolla seçer. Çocuk sınırları koşucu, doğrulayıcı ve raporda 180.000/420.000 ms, dış workflow adımları 5/8 dakikadır. Geri yükleyici tüm beklenen parçaları, sıkıştırılmış/ham bayt uzunluklarını ve iki SHA-256 değerini doğrular; tamamlanan aktarım geçici dizinden yayınlanır. Rapor her iki izi tekrar doğrular, aynı PID ve başarılı işlem makbuzunu arar, on tam PPM görüntüsünü ve kaynak/işletim ortamı bağlantılarını işler. D3D12 hata kapsamı tüm zincirlerin yıkımına, DXGI denetimi aygıt scope'undan sonrasına kadar uzanır. Kaynak mührünün, giriş dosyalarıyla içerik karşılaştırması CI prepare aşamasına aittir. Eski kayıtların ve tamamlanmış test paketlerinin tümü yeniden koşturulmadı.

**Küçük bulgu.** `ci/game-simulation/verify.py:127` ve R7'nin miras aldığı `present` denetimi, tek Present için bildirilen sürenin ilgili image→present zaman aralığına sığmasını sınamıyor. İki olay aynı milisaniyedeyken `wrapperUs=1.000.000` olan sentetik bir kayıt doğrulayıcıdan geçti. Bu, 300 s grup süresi toplamını veya gerçek süreç kabulünü değiştirmiyor. R7'de `wrapperUs <= (present.t - image.t + 1)*1000` üst sınırı ve dar bir negatif kontrol, olay saatindeki milisaniye yuvarlamasına izin vererek açığı kapatır. R4 sabit kalabilir. Başarısız işlemin makbuzundaki sabit `warp=true` alanı yalnız istenen yürütme modudur. Başarılı sonucu aygıt olayıyla doğrulamak gerekir ve rapor bu doğrulamayı yapar.

## İlk incelemenin kayıtları

# R7 yerel sürücü ve CI ara incelemesi

İnceleme, dört dosyalık `r7-native-review.diff` anlık kopyasına dayanır (SHA-256 `0f756ba4deb52f18125374605d828be236776510fb7c1ce05f63649b0720eac3`). Satırlar bu kopyaya aittir. İki ek bulgu çalışma ağacında sonradan görünen doğrulayıcı taslağına karşı, geçici dizinde birbirinden bağımsız sentetik verilerle sınandı. Koddaki noktalar CI sonucu değildir.

## Kritik

1. `ci/rendered-churn/run-ci.ps1:11` — PowerShell, `Python` adlı yerel fonksiyonun içindeki `& python -B @argv` ifadesini aynı fonksiyona çözer. Windows'ta fonksiyonlar harici uygulamalardan önce gelir. Kaynak kontrolleri, iki senaryonun son doğrulaması ve log aktarımı aynı hatadan etkilenir. Yardımcıya farklı bir ad verip tüm çağrıları güncelleyin veya yürütülebilir programın kesin yolunu çağırın. Komut çözümleme kuralları Microsoft Learn'in [about_Command_Precedence](https://learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_command_precedence) ve [about_Case-Sensitivity](https://learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_case-sensitivity) sayfalarında açıklanır.

## Önemli

1. `ci/rendered-churn/verify.py:116` (taslak), `ci/rendered-churn/churn.cpp:166` — Son grubun tamamlanması ile `cycle_end` arasındaki boşluk için üst sınır yok. Yaklaşık 4 saniyelik 12 döngü / 40 grup sentetik kayıtta yalnızca son `cycle_end` ve sonraki kapanış zamanlarını 300 saniye kaydırdım. Son döngünün `endUs` ve `workUs` alanlarına aynı süreyi ekledim. Tüm render ve Present kayıtları aynı kaldı. Doğrulayıcı 303,801140 saniye ve 110 mikrosaniye toplam boşluk bildirerek geçti. Duvar saatiyle ölçülen 300 saniyelik gerçek bir duraklama da işlem makbuzu kontrolünü geçebilir. Döngü başı/sonu ve grup aralarında sessiz süreyi hesaplayın, resize/yıkım/kurulum için meşru zaman aralıklarını ölçün ve uzun render ilerlemesiz süreye üst sınır koyun. Son `group.endUs` da değiştirildiğinde son Present ile grup arasındaki farkın ayrıca denetlendiğini bir testle gösterin.
2. `ci/rendered-churn/verify.py:73` (taslak), `ci/game-simulation/verify.py:115` — Aynı anda yaşayan A ile B için kuyruk ve özellik tanıtıcıları farklı olmak zorunda, komut listesi kimliği için aynı kontrol yok. B'nin `open.list` alanını ve tüm `attempt.list` alanlarını A'nın canlı liste kimliğine ayarladım. Doğrulayıcı 40 grubun hepsini kabul etti. Sürücü her nesneye ayrı liste oluşturuyor ve gerçek backend listeleri kendi bağlamından karşılaştırıyor. Doğrulayıcı da eşzamanlı sahiplerin listelerini ayırmalı. Benzer şekilde iki canlı zincire ait olan kaynak ve arka tampon kimliklerinin çakışması engellenebilir. Yıkımdan sonra veya resize ile terk edilen kaynak adreslerinin yeniden kullanımı geçerlidir.
3. `.github/workflows/lemmylevni-rendered-churn-r7.yml:23`, `ci/rendered-churn/run-ci.ps1:90` — Smoke adımı beş dakika, çocuk işlemin bekleme sınırı da beş dakika. Adım önce başladığı için dış zaman aşımı, çocuk işlemi sonlandıran ve bellekte toplanan stderr ile işlem makbuzunu diske yazan kodu kesebilir. Çocuk için 300 saniyeyi koruyup adımı örneğin altı dakikaya çıkarın. Böylece başarısız denemenin kaydı ve doğrulayıcı için zaman kalır. İşin 20 dakikalık genel sınırı ayrıca uygulanır.

## Küçük noktalar ve ölçüm sınırları

- `ci/rendered-churn/churn.cpp:207` — R4 `Device::CheckDebug`, `driver.cpp:223` satırında D3D12 callback kaydını kaldırır. Scope sonrasındaki `callbackErrors` okuması, kayıt kaldırıldıktan sonra aygıtın kendi yıkımında oluşabilecek D3D12 iletilerini gözlemleyemez. Tasarım yalnızca DXGI için yıkım sonrası denetim istiyor ve `externalObserver` bunu sağlıyor. Sonuç raporunda D3D12 kapsamasını zincirlerin yıkımına kadar, DXGI kapsamını aygıt scope'unun sonrasına kadar belirtin.
- `ci/rendered-churn/run-ci.ps1:107` dolayındaki işlem makbuzunda `warp=true` sabittir. Aygıt kurulumu öncesi başarısız olan bir işlem de bu alanı alır. Başarısız bir girişime WARP üzerinde koşmuş diye atıf yapılmamalı. Başarılı denemelerde destek `EnumWarpAdapter`, yazılım adaptörü denetimi ve `device` izinden gelir.

## Doğrulanan tasarım ayrıntıları

- `Chain::Retire`, son Present sonrasında aynı DIRECT kuyruğuna yeni fence sinyali koyar. En fazla on saniye bekler ve tamamlanma değerini kontrol eder. Ardından feature ve oturumu, swapchain'i, HWND'yi ve olay tanıtıcısını bırakır. `unique_ptr::reset` kalan C++ üye nesnelerinin ve uygulamanın kalan COM sahiplerinin ömrünü bitirir. B'nin yeni grubu ancak bu çağrılardan sonra başlar. Bunlar bir COM nesnesinin sürücü/iç sistemin her yerinde son referansının bırakıldığını veya fiziksel ekranda gösterimi ölçmez.
- B ilk kuyruk, liste ve feature kimliklerini korur. Backend her yapay görüntüde feature kayıt tablosuyla bağlamı bulur, üretim bağlama yoluyla kuyruğu tekrar çözer ve gerçek geçerli arka tamponla paketin kaynak/hedef kimliklerini karşılaştırır. A yeniden açıldığında yeni epoch alır, resize nesli 1'den başlar ve kare numarası kaldığı yerden devam eder. Bu, adres yeniden kullanımına uygundur.
- Smoke programı 12 döngü, A için 21 ve B için 19 grup üretir. 2×, 3×, 4×, 5× ve 6× için grup sayıları sırasıyla 7, 9, 10, 8, 6'dır. Toplam 157 görüntü, 117 yapay görüntü, 15 TEST probe ve 15 mutex reddi beklenir. Beş grupta ilk kaynak ve ilk yapay görüntü kaydı toplam 10 P3 dosyasıdır. Döngü 4'te yeniden açılmış A'nın yakalaması vardır. Soak'ın 300 saniyesi ilk tamamlanmış döngü ile son tamamlanmış döngü arasında, C++ steady_clock üzerinden ölçülür.
- D3D12 debug ve bilgi kuyruğu yoksa kurulum başarısız olur. Hata/bozulma filtreleri API'den tekrar okunur, D3D12 callback filtrelerden bağımsız dinler ve her iki API'nin overflow sayaçları okunur. Nihai DXGI okuması dış gözlemci üzerinden aygıt scope'undan sonra gerçekleşir. Üretimdeki Present yolları ve test backend'indeki GPU kopyaları önceki değişmez dosyalardan gelir.
- Aktarım aracı P3 metin yakalamaları ve JSON/log dosyalarının ham boyutu ve SHA-256 özetiyle sıkıştırılmış içeriği kaydeder. Derleme çıktı dizini dışarıda tutulur. Ayrı kanıt doğrulama ve tekrar oynatma zinciri, dalın nihai sürümü üzerinde ayrıca değerlendirilmelidir.

## Karar

**Şartname karşılığı.** Yerel yaşam döngüsü, yeniden açılma, render, tanılama ve sayım sıralaması tasarımla uyumlu. Mevcut süre ve kimlik doğrulayıcısındaki iki kanıt boşluğu ile smoke hata kaydı zamanlaması açık. **Uygulama kalitesi.** Python çağrısındaki kritik CI engeli giderilmeden gönderilmemeli. Windows/MSVC derlemesi, WARP çalışması, son kaynak mührü, tam geri yükleme aracı ve nihai rapor bu ara incelemede doğrulanmadı. Donanım/oyun/özel model performansı kapsam dışı. Depoya, indekse, HEAD'e ve dış hizmetlere değişiklik yapılmadı.

### İlk düzeltmelerin ardından

Çalışma ağacındaki `run-ci.ps1:11` artık `Invoke-R7Python` içinde, türü `Application` olan `python.exe` programının kesin yolunu kullanıyor. Statik incelemede kritik ad çözümleme kusuru kapanmıştır. `run-ci.ps1:91` smoke çocuğunu 180 saniyeye indirdi, workflow adımı 300 saniyede kaldı. Bu, kayıtların yazılması için 120 saniye bırakır. Başlangıçtaki süre çakışması kapanmıştır. Devam eden rapor taslağında smoke makbuzunun 300.000 ms beklenmesi yeni 180.000 ms ile eşleştirilmelidir. Oracle süre ve kaynak kimliği düzeltmeleri, nihai sürümde yeniden incelenecektir.

### Windows ilk denemesi ve koşucu düzeltmesi

44894137586 numaralı koşunun 136816043178 numaralı iş günlüğünde ilk Python yolu ile WindowsApps yolu tek bir yürütülebilir program adı olarak denenmiş. Prepare ve export aynı noktada sonlanmış; MSVC ve yerel senaryolar başlamamış. Önceki statik inceleme, `Get-Command ... -CommandType Application` ile birden çok uygulama dönebileceğini gözden kaçırdı. Artifact depolama kotası hatası ayrı bir kayıt (job.log satır 240).

Güncel `run-ci.ps1:12` çözümleme sonuçlarını `Select-Object -First 1` ile tek ApplicationInfo nesnesine indiriyor. Satır 13 o nesnenin tek `Source` yolunu çalıştırıyor. Günlükte ilk aday hosted Python 3.12.10'dur. Prepare, doğrulama ve export aynı yardımcıdan geçer. Kaynak mühründeki PowerShell dosyasının 6.868 baytı ile SHA-256 değeri çalışma ağacındaki dosyayla eşleşti. Bu değişiklik görülen hata mekanizmasını giderir. İkinci Windows koşusu çalışır durumu doğrulamalıdır. Kendi ortamımda PowerShell bulunmadığından gerçek yürütme bu kontrolün kapsamında değildir.
