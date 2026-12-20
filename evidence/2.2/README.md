# Lemmylevni 2.2 · Yayın ve test kaydı

20 Aralık 2026 · [Lemmylevni-2.2-Tam-Kurulum.zip](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.2/Lemmylevni-2.2-Tam-Kurulum.zip) · [Sürüm sayfası](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.2)

| Kayıt | Doğrulanan değer |
|---|---|
| Etiket, kaynak ve geliştirme dalı | `lemmylevni-2.2`, `kaynak/2.2`, `work/lemmylevni-2.2` → [8c747e7a8a5c932aa93c804cdf5f04defe63a5f1](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1) |
| Windows derlemesi ve testler | [50653627786](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50653627786) · [Yayın ve teslim doğrulaması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50657226349) |
| Arşiv | 438.434.680 bayt · 1.609 dosya · tek giriş `KUR.bat` |
| ZIP SHA-256 | `5241967f519e155b5288c122d2826bf1a65f3634c8ff70b3bf748bf98355f605` |
| SHA256SUMS.txt SHA-256 | `b2309975f178d694eb89acff0b2e656ba4c879d61f1ffa7fd19ac0cd11e9eeae` |
| OptiScaler.dll SHA-256 | `8fd8012e12cc5aa2c7f59cc442079816fff7b6db9c28463e9702aab49ee5cd51` |
| LemmyAmdMfg.dll SHA-256 | `d6643fc7bf8aef60c94839714e68ce49594845380b98eabfa5b872076a5cdd44` |
| LemmyFsr402.dll SHA-256 | `e6843252f58b0341a0d80f6a20bc0d840643ee95bc48c22cac08745344577bb6` |

20 Aralık 2026 saat 20.58’de (TSİ) ana sürüm olarak yayımlandı. Yayın öncesi denetlenen taslak tek bir kurulum dosyası içeriyordu. Yayından sonra indirme bağlantısı ayrıca sınandı. Yalnızca bu kod kaydı ve başarılı test çalışması için kullanılan tek seferlik başlatıcı kaldırıldı.

## Test kapsamı

| Sınama | Sonuç ve kapsam |
|---|---|
| Kaynak ve geriye uyumluluk | 34/34 temel test geçti. Aynı testler değiştirilmemiş OpenNR 0.7.1 üzerinde beklenen 0/34 sonucunu verdi. Son kodun temiz kopyasında 16 önceki grup yeniden sınandı. |
| Yerel tekrar | AMD, kuyruk, kare süresi, HUD, pencere, Mochizuki ve keskinlik gruplarının her biri üç tur geçti. Sonrasında 10 ek regresyon testi geçti. Adres ve tanımsız davranış kontrolleri açıkken yerel ortamın izleme kısıtı nedeniyle LeakSanitizer kapatıldı. |
| Keskinlik | Bir turda hata denetimli ve yüksek optimizasyonlu derlemelerin her biri 7.211.008 kararı doğruladı. İkinci aşamada mükerrer keskinleştirme görülmedi. |
| AMD ve XeFG | Her turda sahte kaynaklarla AMD için 1 milyon kuyruk adımı, 2.000 boyut geçişi ve 42 tahsis hatası sınandı. XeFG için 100.000 kapatma ve geri dönme çevrimi ile 700.000 kılavuz denemesi geçti. Çarpan sayaçları monitörde gösterilen kare hızını kanıtlamaz. |
| Windows ve grafik | AMD DLL ayrı süreçlerde kayıp, geçersiz ve doğrulanmış sağlayıcıyla sınandı. Windows x64 ve x86 derlemeleri geçti. D3D12 WARP üzerinde 1440p ve 4K renk koşulları, 96 karelik referans deneyi ve 7.536 karelik koruma varyantı geçti. Bunlar sentetik karelerdir. |
| Kurucu | 2.1.17 üzerinden geçiş, ilk kurulum, profil koruma, hatadan dönüş, onarım ve kaldırma Windows PowerShell 5.1 ile sınandı. Hem ana testte hem de yayın sırasında 210 kurucu kontrolünün tamamı geçti. İki turda da 44 ayrı bozuk paket reddedildi. |
| Arşiv | Önceki tam kurulumla karşılaştırıldığında 2.454 dosya aynı, 14 değişti, 4 eklendi, hiçbiri silinmedi. Kurucu 863 yinelenen kopyayı doğrulanmış dosyalardan oluşturur. 2.088 NR dosyası, iki model ve 32 yeniden kullanım gölgelendiricisi korundu. |

Yayındaki ZIP, GitHub’ın bildirdiği SHA-256 değeriyle doğrulandı. Ayrı bir ortamda aynı derleme çıktıları ve 2.1.17 kullanılarak oluşturulan arşivle 1.609 dosya tek tek, açılmış baytları üzerinden karşılaştırıldı. Yollar, tekil adlar, CRC, dosya özetleri, AMD bileşen çifti, 32 bit bağlantı DLL’leri ve 64 bit yardımcı süreç ayrıca denetlendi.

### Ek stres sınamaları

Bu iki deneme 2.2 kaynak koduyla, yalnızca yerel sınama girdileri genişletilerek yapıldı. Tablodaki duraklamalar ve hatalar özellikle üretildi. Gerçek oyunlarda gerçekleşme oranı çıkarılamaz.

**AMD MFG.** [Kuyruk testinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tests/lemmylevni2/cadence22_amd.inc) 32.000 boyut geçişi ve 16 milyon işlem denendi. 32 bit xorshift (13, 17, 5), başlangıç 0x21907022. Her adımda ilk değerin 5’e bölümünden kalan 2’ye eklenerek çarpan belirlendi. 2× üzerinde ikinci değer altı yuvadan birini seçti. Son değerin 7’ye bölümünden kalan 0, 1 veya 2 ise sırasıyla askıya alma, üretimsiz sunum veya sunum hatası denendi. Kalan dört değer normal üretim yolunu seçti. Her adım sonunda beklenen tüketim sırası, boş kuyruk ve canlı yüzey sayısı doğrulandı.

| Çarpan | Askıya alma | Üretimsiz | Hata yolu | Normal üretim |
|---|---:|---:|---:|---:|
| 2× | 456.569 | 456.897 | 457.278 | 1.828.597 |
| 3× | 456.611 | 457.521 | 456.207 | 1.827.723 |
| 4× | 456.328 | 457.140 | 456.281 | 1.830.929 |
| 5× | 458.178 | 456.829 | 457.032 | 1.830.085 |
| 6× | 457.590 | 458.170 | 457.090 | 1.826.945 |
| **Toplam** | **2.285.276** | **2.286.557** | **2.283.888** | **9.144.279** |

**NR geçişleri.** [Cronos için yazılan kaynak ömrü deneyinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tests/lemmylevni2/cronos216.py) 1’den 16’ya kadar i değerleri için 0x9e3779b9 × i işleminin alt 32 biti başlangıç alındı. Her başlangıçta 500 oturum ve her oturumda 2.000 karar sınandı. 16 milyon kararda önceki yüzey takımı 5.858.475 defa kullanıldı ve 10.141.525 defa atlandı. 695.113 kez boyut değişti. Bütçe bilinmediğinde veya yetersiz olduğunda, boyut değiştiğinde ve doğal 4K durumunda kullanılamayacak yüzeylerin temizlendiği denetlendi. Deney fiziksel oyunu başlatmaz.

**İkili uyumluluk.** 20 Windows dosyasının mimarisi ve dışarı sunduğu adlı işlevler incelendi. 2.1.17’den gelen 18 dosya korundu. Yeniden derlenenler arasında kaybolan işlev adı, sıra numarası değişikliği ya da ek statik DLL bağımlılığı görülmedi. Ayrı AMD kitaplığı yedi dış işlev, 4.0.2 çekirdeği beş işlev sunuyor. Bu denetim çalışma sırasında dinamik yüklenen her bileşeni kapsamaz.

**Kaynak biçimi.** [Depo genelindeki ayrı biçim kontrolü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50653627800) eski satırlardaki uyuşmazlıklardan dolayı kırmızı. 2.1.17 ile aynı kural seti korundu. clang-format 22.1.8, değişen C++ satırlarında ek düzenleme önermedi. Mevcut zamanlama denetimi 142 kaynağı doğruluyor.

## 16 başlığın sonucu

2.1.17 kaynak ağacındaki hataları yeniden üretmek için oyun görüntüsü, ekran kartı ve sürücü gerektirmeyen durumları ayırdık. Bir grafik sürücüsünü taklit eden test, komut sırasını ve kabul edilen veriyi kontrol edebilir. Yeni bir karenin ekranda doğru göründüğünü kanıtlayamaz.

| No. | İnceleme | 2.2 kararı ve kanıt |
|---|---|---|
| 1 | Eski GPU sinyali | [Bekleme denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/evidence/2.2/queues.md) hedef 2 iken 1 sonucunun yeterli sayıldığı hatayı doğruladı. Hedeften küçük bir değer artık tamamlanma sayılmıyor. |
| 2 | Aygıt kaybı ve zaman aşımı | Kayıp aygıtın en büyük sayaç değeri başarı sayılmıyor. İki sanal kuyruk ayrı ayrı üç saniye iş beklerken ortak üst sınır beş saniye kaldı. Bu süre yalnız boşaltma deneyi içindir. |
| 3 | DX11 köprüsü ve kaynak ömrü | [Kuyruk sahipliği](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/hooks/FgQueues22.h) denetimi tamamlanmamış işi erken bırakmıyor. 20.000 yenilemede yanlış başarı görülmedi. Her kareye yeni bekleme eklenmedi. |
| 4 | NR hareket alanı | [Doku deneyi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/evidence/2.2/mochi.md) 216 girişte daha önce kaybedilen 60 geçerli bölgeyi geri kazandı. Kabul edilen 65 kopya kaynakla bire bir eşleşti. Geçersiz alanlar reddediliyor. |
| 5 | FSR keskinlik isteği | [Keskinlik testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/evidence/2.2/sharp.md) oyun keskinliği kapatmışken kalan sayısal değerin yeniden etkinleştirildiğini gösterdi. Artık kapalı seçim korunuyor. İkinci aşamanın aynı görüntüyü tekrar keskinleştirmesi önlendi. |
| 6 | NR geçmişi ve geçiş | [Geçmiş denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tests/lemmylevni2/mochi22.py) 65.536 değişken başlangıç konumunda geçmişi, 64 geçersiz girişi ve 64 geri dönüşü izledi. Zorunlu sahne temizliği duruyor. Hareket bölgesinin başlangıcı sıfırdan farklıysa bu konumu okuyamayan eski düzeltme aşaması atlanıyor. |
| 7 | Çarpana göre gecikmiş kare | [Ekran süresi analizi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/evidence/2.2/cadence.md) kaynak FPS, çarpan ve ekran tavanını ayırıyor. Örnek 22 ms aralık, 30×2 için 1,5 kat eşiğinin altında, 30×4 için üstünde. Bekleme noktaları ve kayıtlı sınırlar korunuyor. |
| 8 | Siyah HUD’suz doku | [XeFG tanılama](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/evidence/2.2/hud.md) aynı karede son renk ve HUD’suz renk örneklerini karşılaştırıyor. İki karanlık görüntü veya tek logo kesin boş doku sayılmıyor. İsteğe bağlıdır. |
| 9 | Yarı saydam HUD | Doğrulanmış alfa ve uygun ayrı arayüz kaynağı varsa XeFG’ye iletiliyor. Oyunların çoğunda böyle bir kaynak garanti edilemez. Hatalı alfa ve eşleşmeyen renkler reddediliyor. Varsayılan kapalı. Bu XeFG etiketleri AMD’ye gönderilmiyor. |
| 10 | Streamline başlatması | [Eşzamanlı yükleme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/evidence/2.2/windows.md) aynı işi iki kez başlatabiliyordu. 512 çakışan başlangıç, 128 farklı API çifti ve başarısızlıktan toparlanma sınandı. |
| 11 | Yardımcı pencere ve menü | [D3D11 ve DXGI](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tests/lemmylevni2/windows22.py) küçük yardımcı yüzeyi gerçek pencereden ayırıyor. 0×0 istekleri gerçek boyutla denetleniyor. İki milyon değişen pencere kararında menü sahipliği sınandı. |
| 12 | Çarpan, çözünürlük ve bellek | [OpenFG ve AMD MFG](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/evidence/2.2/cadence.md) başarısız büyümeleri geri alıyor. AMD’de 42 tahsis hatası, 2.000 yeniden boyutlandırma ve kapanış başarısızlığı denendi. Eski kaynaklar tamamlanmadan bırakılmıyor. |
| 13 | Üretimin durması ve geri dönmesi | [Ortak kare sayımı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/framegen/IFGFeature.cpp) AMD için son gönderilen grubu okuyor. İstek 6× iken üretici 2×’e düşerse hesap bunu izliyor. Sürücünün monitöre gerçekten sunduğu sayı ayrıca ölçülmeli. XeFG, OpenFG ve AMD için [ayrı üretim testleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tests/lemmylevni2/cadence22.py) var. |
| 14 | Hareket izi, halo ve renk | [4K sentetik karşılaştırma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/evidence/2.2/hud.md) derinlik adayında ters dönüşte hatalı örnekleri 255.096’dan 228.517’ye düşürdü, hızlı dönüşte 286.419’dan 300.819’a çıkardı. Genel sonuç kötüleştiği için bu filtre açılmadı. Parlak alanları doğrudan kırpan yöntem 18 olumlu ayrıntıyı da kaybetti. |
| 15 | Etkin üreticiyi anlama | [Menü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/menu/menu_common.cpp) istek ile çalışan çıkışı ayırıyor. Eksik yükseltici, beklenen sunum zinciri, kapalı seçenek, geçiş ve standart FSR FG’ye dönüş için ayrı durumlar var. [Kurucu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/evidence/2.2/installer.md) eski profili açık seçim olmadan değiştirmiyor. |
| 16 | Aynı karede ağ işlemini paylaşma | [İki Mochizuki planı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/evidence/2.2/mochi.md) üzerinde 65.536 kare başına kararlı Hızlı 2,00 yolunda 65.537, her 256 karede sıfırlamada 65.792, gerçek iki geçişte 131.072 ağ çağrısı kaydedildi. Bunlar komut taklidindeki sayılardır. Gerçek iki geçişin ara sonuçlarını paylaşma deneyi kalite kanıtı bekliyor. |

## Dört kaynaktan alınan kararlar

- [NoExcuse-FG v1.5.7.9](https://github.com/versodv/noexcuse-fg/releases/tag/v1.5.7.9) içindeki sorun bildirimleri karşılaştırma için incelendi. Entegrasyon [v1.5.5.1 MIT](https://github.com/versodv/noexcuse-fg/tree/795c5c85e5bbc1c87328dd7a438d011c8e6ba51e) kaynağından üretiliyor. [Yerel uyarlama](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tools/amd-mfg) ayrı AMD çekirdeğini, sağlayıcı kimliğini, sıradaki kareleri ve bellek ömrünü denetliyor. Yeni sürümün Anti-Ghost veya HUD kodu alınmadı.
- [NoExcuse-SR v2.1.3](https://github.com/versodv/noexcuse-sr/releases/tag/v2.1.3) sürümlü menü arayüzü ve keskinlik davranışı için karşılaştırıldı. İkinci bir yükseltici veya haricî menü kurulmadı. Kendi FSR girişlerinde ve iki aşamalı yolda düzeltme yapıldı. FSR 4.1.2 önceliği korundu.
- [Janblade v0.1.43](https://github.com/janblade/OptiScaler-F5-DLSSNR-Multipass/releases/tag/v0.1.43) üzerinden tamamlama denetimi, hareket dikdörtgeni ve pencere davranışı incelendi. F5Low’ın giriş beklemesini taşıyan değişiklik ayrı bir kare üreticisiyle ilgili. Mevcut XeFG gecikme ayarlarına uygulanmadı.
- [ShyVortex v0.10.16](https://github.com/ShyVortex/OptiScaler-NR-PreSR-MFG/releases/tag/v0.10.16) üzerinden Streamline, devre dışı kalma bilgisi ve işlem paylaşımı değerlendirildi. NVIDIA çekirdeklerine bağlı işlem paylaşımı AMD Vulkan ağına doğrudan uygulanmadı.

## RX 9070 XT için seçim

- **Yükselticisiz eski oyunlar ve 32 bit köprü** için XeFG yolunu koruyun. Black Flag Hızlı 2 Geçiş 2,00 seçimini güncelleme sırasında değiştirmek gerekmez.
- **Doğrudan DX12 ve oyun içi yükseltici** kullanan 64 bit Windows 11 oyunlarında AMD MFG deneysel olarak seçilebilir. KUR.bat ile AMD MFG seçimi kare üretimini açar, yükseltici girişini seçer ve NR sırasını yükseltme öncesine alır. NR kapalıysa kendiliğinden açmaz. Home menüsü 2×–6× ve dinamik DFG içindir. Oyunun ikinci bir FG yolunu eşzamanlı açmayın.
- **Sınırlamalar** arasında model ve ara yüzeylerin ortak bellek maliyeti var. 4K’da piksel başına 8 baytlık 24 ek AMD yüzeyinin yalnız görüntü verisi 1.518,75 MiB tutabilir. Bu teorik boyut, gerçek kullanım ölçümü değildir. 6× varsayılan yapılmadı. Günlük 60 Hz kullanımda 30×2 ile kaynak kare süresi yaklaşık 33,3 ms kalır.
- **Oyun kabulü açık.** Fiziksel Radeon ile geçişte kararlılık, görüntü, HDR, HUD, giriş gecikmesi, FPS ve VRAM doğrulanmadı. Kare çarpanının doğru sayılması bu sonuçların yerine geçmez.

## Geliştirme kayıtları

[2.1.17 ile dosya karşılaştırması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/lemmylevni-2.1.17...8c747e7a8a5c932aa93c804cdf5f04defe63a5f1) · 91 dosya

- [5ed22e7ea](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/5ed22e7eacced753f1c51075394d4e64fca6c5bd) · Derlemede MIT AMD MFG kaynağını sabitle, özel FSR 4.0.2 yüklemesini Windows üzerinde sına
- [f26797cb0](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/f26797cb077dc8ad766d10578fd2da3d22655a59) · GPU işinin tamamlanmasını doğrula, DX11 ve FG kuyruklarının ömrünü koru
- [e2996df6f](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/e2996df6fbeea589eab3d01898332f85be3caedf) · FSR keskinlik bayrağını koru, ikinci keskinleştirmeyi, çift başlatmayı ve pencere yarışını engelle
- [277915f0e](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/277915f0eeb07b3c17163ca1346a0452ac58144e) · AMD MFG 2×–6× çıkışını yalıt, XeFG arayüzünü doğrula ve OpenFG bellek hatalarını toparla
- [7316e1729](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/7316e1729a013fad0adcaa81833c65589a18e820) · Kayık hareket alanını doğru örnekle, geçmişi tek kez sıfırla ve çift geçiş kararlarını ölç
- [e7809f7d2](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/e7809f7d2e9f4cf970ff112ab14f676be0b64d2d) · AMD MFG için doğal DX12 ve aygıt kontrolü, kurucu seçimi, iptal ve bağlam koruması
- [9ebe1bcdf](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/9ebe1bcdfa25133ec1b414e1acb846b753931128) · AMD kapanışı ve yeniden boyutlandırmada canlı işleri koru, gerçek çarpana göre gecikmiş kareleri ayır
- [7621d27a7](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/7621d27a7dffd0a779c823ad0e99597c9c500c9e) · Tam paketi 2.1.17 üzerinden doğrula, AMD yükleme ve geri almayı Windows sınamalarına ekle
- [b9aa1281c](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/b9aa1281cfb7c4124d93be536941e55f882877a7) · Geçmişsiz kopyada aynı kaynak kilidini doğrula, altı AMD metnini Türkçeleştir ve değişen satırları biçimlendir
- [cb05f9ed4](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/cb05f9ed458fa0c6195e0e443ffd78e9e42cf1bb) · MIT metnini kaynak özetine sabitle ve paket bozma denetimlerini genişlet
- [8c747e7a8](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1) · AMD sunum sayısını tüm sayaçlara aktar, başarısız üretimi ayır ve XeFG ile ortak engel durumunu göster

<details>
<summary>Değişen dosyalar</summary>

- [.github/workflows/lemmylevni-2.yml](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/.github/workflows/lemmylevni-2.yml)
- [OptiScaler.ini](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler.ini)
- [OptiScaler/Config.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/Config.cpp)
- [OptiScaler/Config.h](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/Config.h)
- [OptiScaler/State.h](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/State.h)
- [OptiScaler/dllmain.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/dllmain.cpp)
- [OptiScaler/dlssnr/AmdMfg22.inl](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/dlssnr/AmdMfg22.inl)
- [OptiScaler/dlssnr/AmdMfgHost22.h](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/dlssnr/AmdMfgHost22.h)
- [OptiScaler/dlssnr/AmdMfgPolicy22.h](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/dlssnr/AmdMfgPolicy22.h)
- [OptiScaler/dlssnr/HudEvidence22.h](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/dlssnr/HudEvidence22.h)
- [OptiScaler/dlssnr/HudProbe22_Dx12.h](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/dlssnr/HudProbe22_Dx12.h)
- [OptiScaler/dlssnr/amd/AmdBridge.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/dlssnr/amd/AmdBridge.cpp)
- [OptiScaler/dlssnr/amd/AmdPreSr.h](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/dlssnr/amd/AmdPreSr.h)
- [OptiScaler/dlssnr/amd/Foveation.h](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/dlssnr/amd/Foveation.h)
- [OptiScaler/dlssnr/backend/MochizukiBackend.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/dlssnr/backend/MochizukiBackend.cpp)
- [OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrApi.h](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrApi.h)
- [OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrControls.h](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrControls.h)
- [OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp)
- [OptiScaler/dlssnr/person/PersonPartition.h](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/dlssnr/person/PersonPartition.h)
- [OptiScaler/dlssnr/person/PersonShader.h](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/dlssnr/person/PersonShader.h)
- [OptiScaler/framegen/IFGFeature.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/framegen/IFGFeature.cpp)
- [OptiScaler/framegen/IFGFeature.h](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/framegen/IFGFeature.h)
- [OptiScaler/framegen/ffx/FSRFG_Dx12.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/framegen/ffx/FSRFG_Dx12.cpp)
- [OptiScaler/framegen/ffx/FSRFG_Dx12.h](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/framegen/ffx/FSRFG_Dx12.h)
- [OptiScaler/framegen/openfg/OpenFG_Pacer.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/framegen/openfg/OpenFG_Pacer.cpp)
- [OptiScaler/framegen/xefg/XeFG_Dx12.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/framegen/xefg/XeFG_Dx12.cpp)
- [OptiScaler/framegen/xefg/XeFG_Dx12.h](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/framegen/xefg/XeFG_Dx12.h)
- [OptiScaler/hooks/D3D11_Hooks.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/hooks/D3D11_Hooks.cpp)
- [OptiScaler/hooks/DxgiFactory_Hooks.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/hooks/DxgiFactory_Hooks.cpp)
- [OptiScaler/hooks/DxgiFactory_WrappedCalls.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/hooks/DxgiFactory_WrappedCalls.cpp)
- [OptiScaler/hooks/FG_Hooks.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/hooks/FG_Hooks.cpp)
- [OptiScaler/hooks/Fence22.h](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/hooks/Fence22.h)
- [OptiScaler/hooks/FgQueues22.h](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/hooks/FgQueues22.h)
- [OptiScaler/inputs/FSR2_Dx11.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/inputs/FSR2_Dx11.cpp)
- [OptiScaler/inputs/FSR2_Dx12.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/inputs/FSR2_Dx12.cpp)
- [OptiScaler/inputs/FSR2_Vk.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/inputs/FSR2_Vk.cpp)
- [OptiScaler/inputs/FSR3_Dx12.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/inputs/FSR3_Dx12.cpp)
- [OptiScaler/inputs/FfxApiExe_Dx12.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/inputs/FfxApiExe_Dx12.cpp)
- [OptiScaler/inputs/FfxApi_Dx12.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/inputs/FfxApi_Dx12.cpp)
- [OptiScaler/inputs/FfxApi_Vk.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/inputs/FfxApi_Vk.cpp)
- [OptiScaler/inputs/FsrSharpness.h](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/inputs/FsrSharpness.h)
- [OptiScaler/menu/i18n/keys.inl](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/menu/i18n/keys.inl)
- [OptiScaler/menu/i18n/tr.inl](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/menu/i18n/tr.inl)
- [OptiScaler/menu/menu_common.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/menu/menu_common.cpp)
- [OptiScaler/menu/menu_overlay_dx.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/menu/menu_overlay_dx.cpp)
- [OptiScaler/proxies/Streamline_Proxy.h](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/proxies/Streamline_Proxy.h)
- [OptiScaler/resource.h](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/resource.h)
- [OptiScaler/upscalers/IFeature_Dx12.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/upscalers/IFeature_Dx12.cpp)
- [OptiScaler/upscalers/IFeature_Vk.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/upscalers/IFeature_Vk.cpp)
- [OptiScaler/upscalers/fsr31/FSR31Feature_Dx12.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/upscalers/fsr31/FSR31Feature_Dx12.cpp)
- [OptiScaler/with_dx12/dx11_with_dx12_sc.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/with_dx12/dx11_with_dx12_sc.cpp)
- [OptiScaler/with_dx12/dx11_with_dx12_sc.h](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/with_dx12/dx11_with_dx12_sc.h)
- [OptiScaler/wrapped/wrapped_swapchain.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/OptiScaler/wrapped/wrapped_swapchain.cpp)
- [evidence/2.2/cadence.md](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/evidence/2.2/cadence.md)
- [evidence/2.2/hud.md](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/evidence/2.2/hud.md)
- [evidence/2.2/installer.md](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/evidence/2.2/installer.md)
- [evidence/2.2/mochi.md](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/evidence/2.2/mochi.md)
- [evidence/2.2/queues.md](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/evidence/2.2/queues.md)
- [evidence/2.2/sharp.md](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/evidence/2.2/sharp.md)
- [evidence/2.2/windows.md](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/evidence/2.2/windows.md)
- [lemmylevni/KUR.bat](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/lemmylevni/KUR.bat)
- [lemmylevni/Kur.ps1](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/lemmylevni/Kur.ps1)
- [lemmylevni/OKU.md](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/lemmylevni/OKU.md)
- [tests/lemmylevni2/amd22.py](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tests/lemmylevni2/amd22.py)
- [tests/lemmylevni2/auto_cont217.py](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tests/lemmylevni2/auto_cont217.py)
- [tests/lemmylevni2/baseline217.py](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tests/lemmylevni2/baseline217.py)
- [tests/lemmylevni2/cadence22.py](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tests/lemmylevni2/cadence22.py)
- [tests/lemmylevni2/cadence22_amd.inc](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tests/lemmylevni2/cadence22_amd.inc)
- [tests/lemmylevni2/cadence22_native.inc](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tests/lemmylevni2/cadence22_native.inc)
- [tests/lemmylevni2/cronos216.py](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tests/lemmylevni2/cronos216.py)
- [tests/lemmylevni2/hud22.py](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tests/lemmylevni2/hud22.py)
- [tests/lemmylevni2/input217.py](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tests/lemmylevni2/input217.py)
- [tests/lemmylevni2/installer_test.ps1](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tests/lemmylevni2/installer_test.ps1)
- [tests/lemmylevni2/mochi22.py](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tests/lemmylevni2/mochi22.py)
- [tests/lemmylevni2/paket215_bozuk.py](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tests/lemmylevni2/paket215_bozuk.py)
- [tests/lemmylevni2/queues22.py](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tests/lemmylevni2/queues22.py)
- [tests/lemmylevni2/run.py](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tests/lemmylevni2/run.py)
- [tests/lemmylevni2/sharp22.py](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tests/lemmylevni2/sharp22.py)
- [tests/lemmylevni2/timing_review217.py](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tests/lemmylevni2/timing_review217.py)
- [tests/lemmylevni2/windows22.py](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tests/lemmylevni2/windows22.py)
- [tests/lemmylevni2/xefg_rejection.py](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tests/lemmylevni2/xefg_rejection.py)
- [tools/PACKAGE_RELEASE.ps1](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tools/PACKAGE_RELEASE.ps1)
- [tools/amd-mfg/NOTICE.md](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tools/amd-mfg/NOTICE.md)
- [tools/amd-mfg/check_windows.py](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tools/amd-mfg/check_windows.py)
- [tools/amd-mfg/prepare.py](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tools/amd-mfg/prepare.py)
- [tools/amd-mfg/queue.patch](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tools/amd-mfg/queue.patch)
- [tools/display217.py](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tools/display217.py)
- [tools/lemmylevni-tam-paket.py](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tools/lemmylevni-tam-paket.py)
- [tools/renodx217.py](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tools/renodx217.py)
- [tools/uninstall-amd-presr.ps1](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tools/uninstall-amd-presr.ps1)
- [tools/zip-denetim.py](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8c747e7a8a5c932aa93c804cdf5f04defe63a5f1/tools/zip-denetim.py)

</details>
