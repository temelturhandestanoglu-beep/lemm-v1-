# ASD araştırması · Windows kaydı ve doğru önbelleğin seçilmesi

**Kısmen.** Geçici kullanıcı kaydı oluşturduk. Başka bir süreç, kurucu arayüzü üzerinden doğru SODB’yi ve üç AMD PSDB yolunu okudu. WARP üzerinde uygulamanın önbelleği otomatik olarak açtığını doğrulayamadık. Gerçek oyunlarda takılma etkisi bilinmiyor.

15 Aralık 2026 · [Windows CI](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49644102140) · [Test edilen kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/e255c01511c5f14b05f338a1f0c49bc01bbe6e92/asd) · [Ortam ve J günlüğü](kanit/49644102140-J.txt) · [K günlüğü](kanit/49644102140-K.txt) · [Ana rapor](RAPOR.md)

## Ortam

GitHub Actions, windows-2025, Windows Server 2025 Datacenter 10.0.26100, görüntü windows-2025-vs2026 20261213.340.1, AMD EPYC 9V74 80-Core Processor, Python 3.12.10, Hyper-V Video ve Microsoft WARP. İşin 26 adımı tamamlandı. Bu sayı iş akışı adımlarını ifade ediyor. Desteklenmeyen bir çağrının hata döndürmesi deney sonuçlarına dahil.

A–I deneylerinin yanı sıra J ve K aynı işte çalıştırıldı. J, C’nin sentetik veritabanlarını, K ise B’nin ürettiği dosyaları yeniden kullandı. J ve K için ek bir dış bağımlılık eklenmedi. Agility SDK 1.621.0 ve AMD eklentileri 32.0.32029.2010 ile 32.0.21045.29003 önceki SHA-256 değerleriyle doğrulandı. Kesin URL’ler ve özetler J günlüğünde, lisanslar [ana raporda](RAPOR.md) ve [NOTICE](NOTICE) dosyasında.

| Hedef | Aile | ABI |
|---|---|---|
| RDNA 4 · RX 9070 XT hedefi | AMD_NAVI48:gfx1201 | 9007201353795546 |
| RDNA 3 | AMD_NAVI31:gfx1100 | 9007201353795546 |
| RDNA 2 | AMD_NAVI21:gfx1030 | 9007200633975115 |

## J · Geçici kayıt ve ayrı süreçlerde sorgu

Bu deneyin hedefi, kurulum anında yerleştirilen bir kaydı daha sonra farklı bir işlemin bulup bulamadığını anlamak. Kurucu yazılmadı. Yalnızca laboratuvarın kendi programı için GitHub’ın geçici Windows makinesinde kullanıcı kapsamlı geçici D3DSCR kayıtları açıldı.

- C deneyindeki özgün 128 grafik PSO’sunu içeren `c-full.sodb` ve üç ayrı hedefe derlenen PSDB’ler kullanıldı. İkinci EXE için aynı shader’larla seçilen 8 PSO’luk `c-single.sodb` ve onun üç ayrı PSDB’si eklendi. Başta ve sonda sekiz dosyanın SHA-256 değerleri karşılaştırıldı.
- Aynı `lab.exe` ve aynı D3D12Core iki ayrı klasöre kopyalandı. İlk kayıt yalnız `A\lab.exe` tam yoluna bağlandı. Her test yeni bir süreç başlattı.
- Uygulama `LemmylevniASD`, motor `Lab`, iki sürüm de 1.0.0.0. Açık kimlik bildiren süreçlerin GUID’si `10ee162c-3c8b-477e-9a53-548b4876bad5`. Diğer süreçler `SetApplicationIdentity` çağırmadan cihazı oluşturdu.
- Önce cihaz sayaçlarını okuduk, 128 PSO oluşturduk ve sayaçları tekrar okuduk. Ardından D3DSCR’nin salt okunur Explorer arayüzünü cihaz üzerinden ve aynı yazılım bağdaştırıcısını işaret eden DXGI ve DXCore nesneleriyle açmayı denedik. Bu sıralama sayesinde Explorer denemesi PSO sayaçlarını etkileyemez. Varsayılan bağlantıyı elle zorlamadık.
- Kurucu tarafındaki denetim ayrı süreçte kayıt sayısını, yolu, uygulama tanımını, `default` bileşenini, SODB yolunu ve üç PSDB’nin aile ve yollarını karşılaştırdı. Aynı üç yol aile adına göre tek tek de sorgulandı.
- Geçici kullanıcı kapsamı için her çalışmada rastgele bir ad üretildi. Boş olduğu doğrulandıktan sonra ilgili yol kaydedildi. Silme işlemleri yalnızca deneye ait tam yollarla ve deneyde oluşturduğumuz istemcilerle sınırlandı. Genel silme, sistem kapsamı, hizmet, arka plan dinleyicisi veya sürücü ayarı kullanılmadı. Temizlikten sonra yeni bir süreç uygulama sayısını tekrar okudu. Deney tüm Windows kayıt defterinin bit düzeyinde karşılaştırmasını yapmıyor.

[Deney kodu](phase10.h) · [Süreç yönetimi](phase10.py) · [Hata benzetimleri](phase10_recovery.py) · [D3DSCR belirtimi](https://microsoft.github.io/DirectX-Specs/d3d/ShaderCacheRegistrationAPI.html) · [Sabit SDK arayüzü](https://github.com/microsoft/DirectX-Headers/blob/v1.621.0/include/directx/d3dshadercacheregistration.idl)

### Kurucu arayüzünden okuma

İlk kayıtta kayıt ve bileşen ekleme işlemleri 0x00000000 döndürdü. Yeni süreç tek uygulama ve tek bileşen gördü. Üç AMD ailesi için de hem liste hem tekil yol sorgusu doğruydu. Bilinmeyen aileye verilen yanıt 0x887A0002 oldu. Bu makinede uygun yerel ön derleme hedefi sayısı sıfırdı. Hedefler çevrimdışı AMD eklentilerine açıkça verilmişti.

### Aynı adlı iki dosya

A her seferinde aynı klasördeki lab.exe, bildirilen EXE lab.exe, uygulama adı LemmylevniASD ve 128 PSO’luk dosya kümesiyle başladı. İkinci kayıt B klasöründeydi ve 8 PSO’luk kümeyi kullandı. Üç alan ayrı ayrı değiştirildi. B’nin farklı adlarla denendiği kayıtlar yalnızca kayıt yönetimi deneyi için oluşturuldu. Bu kimliklerle AMD dosyaları yüklenmedi.

Her satır için yeni süreçte görünen tam yol, SODB dosyası ve üç PSDB yolu birlikte kontrol edildi. Tablodaki 128 ve 8 sayıları bu dosya kümelerini belirtir. Bunlar çalışma zamanı isabet sayısı değildir.

| No | B diskte | B bildirilen EXE | B uygulama adı | Okunan kayıt sayısı | Yol ve dosya kümesi |
|---:|---|---|---|---:|---|
| 0 | lab.exe | lab.exe | LemmylevniASD | 1 | B → 8 PSO |
| 1 | alternate.exe | lab.exe | LemmylevniASD | 1 | B → 8 PSO |
| 2 | lab.exe | alternate.exe | LemmylevniASD | 1 | B → 8 PSO |
| 3 | alternate.exe | alternate.exe | LemmylevniASD | 1 | B → 8 PSO |
| 4 | lab.exe | lab.exe | AlternateLab | 2 | A → 128 PSO, B → 8 PSO |
| 5 | alternate.exe | lab.exe | AlternateLab | 2 | A → 128 PSO, B → 8 PSO |
| 6 | lab.exe | alternate.exe | AlternateLab | 2 | A → 128 PSO, B → 8 PSO |
| 7 | alternate.exe | alternate.exe | AlternateLab | 2 | A → 128 PSO, B → 8 PSO |

**Bu SDK ve kullanıcı kapsamında, aynı kurucu adı altında uygulama adı (`pName`) aynı kaldığında dört denemenin dördünde yalnız B kaydı listelendi.** Tam yolu, dosyanın diskteki adını veya bildirilen EXE adını ayırmak iki kaydı birlikte korumadı. İlk kaydın dosyaları diskte kaldı ve içerikleri değişmedi. Kurucu görünümünde yalnız B ve B’nin dosya eşlemeleri vardı.

İkinci uygulamanın `pName` alanı değiştirildiğinde dört denemede de iki ayrı kayıt göründü. Her birinde yalnız B’yi sildikten sonra A’nın üç PSDB eşlemesini yeniden doğruladık. Ayrı bir kontrolde, A ve B aynı bildirilen kimliği korurken iki farklı kurucu adı kullandık. İki kurucu da kendi eşlemelerini okudu. İkinci kurucunun kaydını kaldırınca ilk kaydın üç yolu da doğru kaldı.

Bu deney yalnızca **kurucu arayüzünün** yeni süreçte listelediği kayıtları sınadı. Microsoft’un [uygulama süreci için tam yol üzerinden arama açıklaması](https://microsoft.github.io/DirectX-Specs/d3d/ShaderCacheRegistrationAPI.html) başka bir işlemi tarif ediyor. İşletim sisteminin iç anahtarı veya bütün SDK sürümleri için genel bir kural çıkarmıyoruz.

**Pratik sonuç** · Birden fazla oyun için tek kurucu altında tek sabit uygulama adı kullanmak riskli. Gerçek oyun kimliğini değiştirmeden her kurulum için ayrı ve kararlı bir kurucu adının kullanılabilirliği ileri testlerde değerlendirilebilir. Önceden var olan bir kayıtla karşılaşılırsa kaydın sahibi ve yol doğrulanmadan üzerine yazılmamalı. Bu yaklaşımın sürücü tarafındaki davranışı ve mağaza kurulumlarıyla uyumu bilinmiyor.

### Uygulama içinden sorgulama

A kaydı açılmadan önce A, açıkken A ve B, kaldırıldıktan sonra tekrar A çalıştırıldı. Her koşulda uygulama kimliğini bildiren ve bildirmeyen iki ayrı süreç kullanıldı. Aynı yazılım cihazının LUID’si ile DXGI ve DXCore nesnelerine ulaşıldı.

| Explorer oluşturmak için verilen nesne | Deneme | Sonuç |
|---|---:|---|
| ID3D12Device | 8 | 0x80004005 · E_FAIL |
| IDXGIAdapter | 8 | 0x80070002 · Dosya bulunamadı |
| IDXCoreAdapter | 8 | 0x80070002 · Dosya bulunamadı |

**24 denemenin hiçbirinde Explorer nesnesi oluşmadı.** Dolayısıyla `GetApplicationFromExePath` çağrısına ulaşılamadı. Günlükteki `found=0` değeri tek başına bir yol aramasının başarısız olduğunu göstermiyor. Hangi dosyanın bulunamadığı bilinmiyor. Kayıt öncesinde de aynı hatalar görüldüğünden hata kodunu AMD PSDB dosyasına bağlayamayız.

Sekiz süreçte 128’er PSO oluşturuldu. 1.024 oluşturma işleminin hepsi `NumCacheUnknown` altında sayıldı. Her süreçte hem önce hem sonra `DefaultPSDBRegistered=0` görüldü. [Microsoft sayaç tanımları](https://microsoft.github.io/DirectX-Specs/d3d/D3D12DeviceCacheStatistics.html) bu bayrak için kayıtla birlikte sürücü desteği ve uyumlu aile ile ABI gerektiriyor. WARP bir AMD hedefi bildirmedi. Buradan %0 veya %100 isabet hesaplanamaz.

## K · Kimlik, aile ve ABI

[Çevrimdışı deney](phase11.py), B aşamasındaki doğrudan üretilmiş `p2-api.sodb` dosyasının geçici kopyasını kullanıyor. Aynı 128 PSO sabit tutuldu. İlk SODB’nin ve kopyasının SHA-256 özetleri derlemelerden sonra kontrol edildi. Bir önceki B çıktısı, bu koşuda B aşamasında yeniden üretilen referanstır.

Her ailede önce SODB kimliğini kullanan otomatik ABI seçimi (`--abi 0`), ardından açıkça belirtilen ABI ve beş kimlik alanıyla aynı derleme tekrarlandı. Sonraki beş çağrının her birinde tek bir alan değişti. SODB içindeki GUID bu beş değişkenin dışında kaldı. Çıktıların uygulama ve derleyici bilgileri, anahtarları ve her anahtara bağlı iki türün değer özetleri karşılaştırıldı. Bu alanları okuyan SQLite sorguları SDK 1.621.0 için laboratuvar kontrolleridir. Gelecek sürümlerde şema değişebilir.

| Hedef | Derleme | PSO girdisi | PSDB boyutu (bayt) | Tek çağrı (saniye) |
|---|---:|---:|---:|---:|
| RDNA4 | 7 | 896 | 856.064–872.448 | 0,2993–0,3203 |
| RDNA3 | 7 | 896 | 847.872–851.968 | 0,3114–0,3281 |
| RDNA2 | 7 | 896 | 897.024–913.408 | 0,4315–0,4494 |

Toplam 21 derleme çağrısında 2.688 PSO girdisi işlendi. Tekrarlanan girdiler bu sayıya dahildir. Süreler tek bir CI çalışmasındaki çevrimdışı derleyici çağrılarına aittir. Her hedefte iki başlangıç denetiminde ve beş kimlik değişikliğinde 128/128 anahtar ile 256/256 değer aynı kaldı. Uygulama kimliği alanlarının değiştiğini hem CLI çıktısından hem de PSDB içindeki `app_id` satırından kontrol ettik. Değişkenler sırasıyla EXE adı, uygulama adı, uygulama sürümü, motor adı ve motor sürümüydü. Test verisindeki uygulama profil sürümü her defasında 0.0.0.0 çıktı.

Bu sonuç, aynı derlenmiş içeriğin farklı kimlik bilgilerine sahip dosyalarda bulunabileceğini gösteriyor. Sürücünün bunların hepsini kabul edeceği sonucu çıkmıyor. [Microsoft uygulama kimliği belirtimi](https://microsoft.github.io/DirectX-Specs/d3d/D3D12ApplicationIdentity.html) sürücülerin uygulamayı tanırken başka veriler de kullanabileceğini açıklıyor.

| Karşılaştırma | ABI eşit mi? | Ortak derlenmiş anahtar |
|---|---|---:|
| RDNA 4 ile RDNA 3 | Evet | 0/128 |
| RDNA 4 ile RDNA 2 | Hayır | 0/128 |
| RDNA 3 ile RDNA 2 | Hayır | 0/128 |

**Dosya seçiminde yalnız ABI kontrolü yetersiz.** Aynı eklenti sürümü ve aynı anahtar sayısı da bu iki aileyi ayırmaya yetmedi. RDNA 4 ve 3 için derleyici bilgilerinde yalnız `family` farklıydı. Testteki denetim, üç hedefte değiştirilen 15 kimliği ve ters verilen iki aileyi kabul etmedi. Bu 17 kararın tamamını kendi karşılaştırma kodumuz verdi. Windows sürücüsünün ret kararı olarak sayılamaz.

### AMD eklentisiyle çalışan derleme aracının hata sonuçları

| Girdi | Çıkış kodu | Çıktı dosyası |
|---|---|---|
| RDNA 2 ABI’sini kayan noktadan geçirip 9007200633975116 olarak vermek | `0x887A0002` | Yok |
| RDNA 2 ABI’sini RDNA 4’e vermek | `0x887A0002` | Yok |
| RDNA 4 ABI’sini RDNA 2’ye vermek | `0x887A0002` | Yok |
| NAVI48 ailesini RDNA 2 eklentisine vermek | `0x80070057` | Yok |
| NAVI21 ailesini RDNA 4 eklentisine vermek | `0x80070057` | Yok |

Beş olumsuz denemede de derleme işlemi çıktı üretmeden durdu. İlk üçünde araç ABI sürümünün aile tarafından desteklenmediğini, son ikisinde ise ailenin belirtilen eklentide bulunamadığını bildirdi. Ayrıntılı hata metinleri K günlüğünde. RDNA 2’nin doğru ABI’si `9007200633975115`. Tek bir sayı dönüşümü bile derlemeyi engelledi. ABI değerleri 64 bit tamsayı olarak tutulmalı. JSON kullanan ve sayıları kayan noktaya dönüştüren araçlarda ondalık metin biçimi tercih edilmeli.

## Tekrarlar ve temizlik

- [İlk çalışma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49640952223) derlemede `C2632`, `C2513` ve `C2059` hatalarını verdi. Windows başlıklarındaki `small` makrosuyla çakışan değişkeni yeniden adlandırdık. K aşamasında `unexpected input or live WAL` kontrolü erken durdu. SDK ile veritabanını kopyalamadan önce `checkpoint-db` çağrısı eklendi. Sonraki çalışmada WAL dosyası 0 bayttı ve bu işlemden sonra yoktu.
- [İkinci çalışma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49641724617) çevrimdışı K testini geçti. J hazırlığı, geçici test dizininde `not a private directory` hatasıyla durdu. Üst klasörün çözülmüş yoluyla karşılaştırmaya geçtik. Yönlendirilmiş alt klasörler hâlâ reddediliyor. İlk iki çalışmada kayıt ekleme çağrısına ulaşılmadı.
- [Üçüncü çalışma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49642608588) 26 adımı tamamladı. Tek EXE yolu için ekleme, başka süreçten okuma ve temizleme doğrulandı. WARP cihazı üzerinden `CreateExplorer` çağrısında `0x80004005` görüldü. Bunun üzerine ikinci EXE ile iki ek arayüzü kapsayan son kontrolü ekledik.
- [Dördüncü çalışma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49643502189) aynı kimliğin farklı klasörlerde iki ayrı kayıt oluşturacağını varsaydı. Her iki kayıt çağrısı da başarılı döndü. Yeni süreçte yalnız bir uygulama görünce `unexpected registered paths` hatası üretti. Kalan uygulama silindi ve başka bir süreç sıfır uygulama gördü. Son deney bu varsayımı kaldırıp hangi yolun ve hangi dosyaların saklandığını doğrudan ölçtü.
- Son çalışmada gerçek D3DSCR çağrılarından önce normal akış ve on iki hata senaryosu ayrı bir Python deneyiyle sınandı. Gerçek Windows kayıtlarına dokunmayan bu benzetimlerde son temizlemedeki ilk silme girişiminin başarısız olması da var. İkinci girişim, yerinde kalan işaretle temizliği tamamladı. Asıl deneyde `finally` bloğuna ek olarak CI’ın `always()` adımı bekleyen temizlik olup olmadığını denetledi.

## Karar

**Derleme ve uygulama kaydı için teknik kanıt var. Oyunda takılma azalması bilinmiyor.** Bu sonuçlarla Lemmylevni kurucusuna özellik veya “etkin” ibaresi eklenmemeli. Oyun önbelleği kullanmadan da bu laboratuvardaki derleme ve kayıt denetimleri geçebilir.

Sonraki belirleyici deney için ASD destekli gerçek bir AMD sürücüsü ve ona uyan bir hedef gerekir. Kendi sentetik uygulamamızın aynı 128 PSO’su ayrı süreçlerde, önce kayıtsız, sonra doğru kayıtla, ayrıca yanlış EXE yolu kontrolüyle çalıştırılmalı. Varsayılan PSDB durumu, bilinen ve bilinmeyen isabetler, ilk PSO oluşturma süreleri birbirinden ayrı değerlendirilmelidir. Önceden ısınmış sürücü önbelleğinin etkisi kontrol edilmelidir.

Bu doğrulama da tek başına oyun içi etkiyi vermez. Gerçek bir oyunda eşdeğer soğuk koşullarda tekrarlı kare süresi ölçümleri, uzun kare sayıları ve yükleme süreleri gerekir. Eksik bir SODB’nin kapsamı ile sürücünün aynı rotadaki bilinen PSO’ları bulabilmesi iki ayrı sorudur.

Fiziksel GPU, gerçek oyun, D3D12CacheListener, sürücü güncellemesi sonrası devamlılık ve Lemmylevni uyumluluğu test edilmedi. Kullanıcı bilgisayarında işlem, kurucu entegrasyonu, ürün değişikliği, sürüm ve dağıtım paketi yok. Yalnızca `arastirma/asd` dalındaki [araştırma iş akışı](../.github/workflows/asd.yml) ve `asd/` altındaki laboratuvar kullanıldı.
