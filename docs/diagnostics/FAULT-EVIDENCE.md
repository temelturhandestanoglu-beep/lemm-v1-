# HF6 işlem kanıtı

Çekirdek ilk kez `getGpuInfo` içinde dosya açmayı dener. Normal konum çekirdek DLL'inin yanındaki `Tani`, ikinci konum `%TEMP%\Lemmylevni-Tani` dizinidir. Dosya adı `Lemmylevni-PID-süreçDoğumu-yakalama.lmvd` biçimindedir. Süreç doğumu Windows FILETIME değeridir. Yakalama kimliği bu süreçteki tek haritanın başlangıç QPC değeridir. Menü açılamadığında dosya doğrudan kopyalanabilir. Çevrimdışı çözüm için Python 3, betik ve yanındaki sürümlü JSON sözlüğü yeterlidir.

```sh
python tools/read-fault-evidence.py yakalama.lmvd --out tani
python tools/read-fault-evidence.py yakalama.lmvd --bridge-log dxgi-x86.log --out tani
```

`SONUC.txt` özeti, `Rapor.json` kimliği, kapsamı, açık girişleri, saklanan dönüşleri, olayları, hataları ve köprü gözlemlerini içerir. Çözücü tanınmayan veya kesilmiş başlıkta hata kodu 2 döndürür ve reddetme nedenini yazar. Bozuk ya da sözlükte bulunmayan tek yuva, `coverage.unreadable` altında görünür. Diğer geçerli yuvalar okunabilir.

## Kanıtın anlamı

- Açık giriş, belirli iş parçacığında çağrıya girildiğini ve yayımlanmış bir dönüş bulunmadığını gösterir. CPU veya GPU kilitlenmesi, sürücü hatası ve kapalı SDK'nın iç nedeni bu gözlemden belirlenemez.
- Açıkça kaydedilmiş sonuç alanı yalnızca çağrı yerindeki gerçek API dönüşünü taşır. HRESULT için başarı yüklemi `SUCCEEDED(hr)` olabilir. `WAIT_TIMEOUT`, `WAIT_FAILED` ve `GetLastError()` ayrı verilerdir. `Deferred` beklenen ertelemeyi taşır. İlk fırsat istisnası veya döküm alınması tek başına ölüm kanıtı vermez.
- Son başarılı dönüş ve gerçek hazırlama/gönderim/tamamlama kilometre taşları ayrı türlerdir. Başarılı kayıt, görüntünün doğru olduğunu veya GPU'nun çalışmayı bitirdiğini göstermez. 50 ms ve üzerindeki dönüşler CPU QPC farkıyla seyrek geçmişe eklenir. Olağan kısa başarılar yalnızca yeniden kullanılabilir canlı yuvalarda kalır.
- Hata havuzu, bilinen alan maskesi ve bilinen **bütün değerleri** eşit olan kimlik için saklanan ilk gözlemi tutar. Boş kimlik ayrı çağrı kimliği kullanır. Bilinmeyen alan başka bir değere eşlenmez. Sonraki erteleme önceki hatanın sonucunu değiştirmez. Çok yazarlı sıralama nedensel ilk hata sırası değildir. Kayıp ve havuz doluluğu ilk gözlem iddiasını sınırlar.
- Bir dosyanın kopyasının bütün yuvaları aynı anda örneklediği bilinmez. Her yuva doğrulanır. Birbirini izleyen işlem gözlemleri farklı anlara ait olabilir. Süreç kapatıldıktan sonra kopyalama yeni yazımları ortadan kaldırır. CLI bu durumu yalnızca dosya baytlarından ispatlayamaz.
- Köprüde aynı IPC satırında süreç PID'si (`hostPid`), doğumu (`hostBirth`), oturum, nesil ve kare bulunmalıdır. Verilen kaynak revizyonu da uyuşmalıdır. Eski HF2 satırları süreç doğumu ve PID içermediğinde yalnızca kısmi eşleşme sayılır. Yakındaki PID satırı, zaman yakınlığı, `host termination requested` ve `terminal=0` başarılı öldürme kanıtı değildir. Yerel sert süre aşımı, kabul edilen sonlandırma isteği ve gözlenen süreç çıkışı ayrı sonuçlardır. SDK iç nedeni bilinmiyor.
- İşçi başlamadan önceki çağrılar, kayıp yuvalar ve SDK ikilisinin görülmeyen iç adımları bilinmiyor. Windows dosya önbelleği süreç öldürülünce yayımlanmış bankayı koruyabilir. Güç kesilmesine, disk hatasına veya işletim sistemi sayfa gecikmesine karşı süre veya kalıcılık garantisi yoktur. Veriler yereldir.

## Kayıt ekleme

`FaultEvidenceSites.def` dosyasına daha önce kullanılmamış bir kimlik, kalıcı ad, bileşen, göreli kaynak yolu ve işlem eklenir. Mevcut satırın anlamını değiştirmeden `python tools/read-fault-evidence.py --sync-sites` çalıştırılır. Çözücü ile eşlik eden JSON birlikte dağıtılır. Biçimin değişmesi yeni sürüm okuyucusu ve eski yakalamaların geriye uyumluluk testini gerektirir. Kaynağın tam derleme revizyonu veya `unknown` her dosyanın başlığındadır.

```cpp
namespace FE = Lemmylevni::Diagnostics::FaultEvidence;
FE::Correlation identity{};
identity.valid = FE::Correlation::RequestGeneration;
identity.requestGeneration = request.generation;
FE::Details entry{};
entry.valid = FE::Details::Expected;
entry.expected = expectedValue;
FE::Scope scope(site, FE::EvidenceClass::ExternalSdk, identity, entry);
const HRESULT hr = originalCall();
scope.Returned(FE::ResultDomain::HResult, static_cast<uint32_t>(hr), SUCCEEDED(hr));
return hr;
```

İşçi oluşturulurken bilinen kimliği değer olarak kopyalayın. Bir alanın sıfır olması geçerli değeri temsil edebilir. Geçerlilik bitini yalnızca gözlenen alan için ayarlayın. Nesne etiketi süreç ve sahip nesliyle sınırlıdır. `Finish` son ayrıntılardaki geçerli alanları girişteki alanlarla birleştirir. Kapsam açık sonuç olmadan kapanırsa normal yıkım `NoResult`, istisna ile yığın çözülmesi `Unwound` üretir. Kayda almak için yeni bir GPU/SDK çağrısı, sorgu, bekleme veya dosya yazımı yapılmaz.

## Sürüm 1 yerleşimi

Tüm sayılar little-endian. Saklama sözcüğü her desteklenen mimaride kilitsiz 32 bit atomiktir. 64 bit değer düşük, sonra yüksek sözcükle yazılır. Kesin alan ve bit sıraları `tools/fault-evidence-schema-v1.json` içindedir.

| Ofset (bayt) | İçerik |
| ---: | --- |
| 0 | Hazır işareti, `0x44564d4c` |
| 4 | 61 sözcüklü değişmez başlık. Son sözcük sağlama toplamı |
| 248 | Sıra sayacı, kayıp bayrakları, düşürülenler, üzerine yazılan geçmiş, ilk-hata yazıcı sahipliği |
| 268 | 64 canlı yuva |
| 28172 | 256 seyrek geçmiş yuvası |
| 139788 | 16 saklanan ilk hata yuvası |
| 146764 | 64 canlı çağrının yazma sahipliği |
| 147020 | Seyrek geçmiş sıra sayacı |
| 147024 | 256 geçmiş yuvasının son rezervasyon numarası |
| 148048 | Dosya sonu |

Her yuva 436 bayttır. Yazıcı, yayımlanan etiket ve yuva kimlik tuzu ilk üç sözcüktür. 53 sözcüklü bankalar yuva içinde 12 ve 224. baytlarda başlar. Etiket `(invocation << 1) | bank` değeridir. Sıfır henüz kayıt olmadığını gösterir. Sağlama toplamı, 32 bit sözcükler üzerinde `h = (h XOR word) * 16777619 mod 2^32` ile hesaplanır. Başlangıç `2166136261 XOR salt` değeridir. Başlık tuzu sıfırdır. Kayıt tuzu başlık toplamı ile bire dayalı fiziksel yuva sırasının XOR'udur. Sağlama toplamı bozulmayı tanımaya yardım eder. Kimlik doğrulaması sağlamaz.

Canlı yuva girişte ayrılır, eşleşen tam çağrı numarasıyla kapanır. Eski veya çift End yeni çağrıyı kapatamaz. Yazıcı önce kullanılmayan bankayı doldurur, sonra tek atomik sözcükle yayımlar. Önceki banka bu sürede okunabilir. Okuyucu en çok üç deneme yapar. Kesilmiş bir yazımın yerinde önceki geçerli kayıt ve eksik güncelleme işareti bulunabilir. Bilet için en çok sekiz CAS, sayaç için üç CAS, canlı yuva için 64 aday, hata için 16 aday denenir. Geçmiş yazıcısı tek adaya sahiptir. Sıra numarası `0x7fffffff` sınırını aşınca yeniden kullanılmaz. Seyrek geçmişin kendi rezervasyon numarası vardır. Geciken yazıcı daha yeni rezervasyonu ezemez.

| Kayıp biti | Anlamı |
| ---: | --- |
| 1 | Canlı yuva bulunamadı |
| 2 | Geçmiş yazıcısı çakıştı veya rezervasyon eskidi |
| 4 | Hata havuzu dolu |
| 8 | Aynı anda başka hata saklanıyordu |
| 16 | Bilet tükendi veya sınırlı sayıdaki CAS denemesi sonuçsuz kaldı |
| 32 | Eski veya yinelenmiş End |
| 64 | Tutarsız kayıt veya kullanılamayan saat/iş parçacığı |
| 128 | En az bir sayı artırımı sınıra veya çekişmeye takıldı. Sayaçlar alt sınırdır |

`ReadSnapshot` için rapor işçisi büyük `Snapshot` nesnesini öbekte ayırır. Hazır olmayan, durdurulmuş veya arızalı kayıtçı false döndürür. `Availability`, `CapturePath` ve `RetentionIncomplete` raporlama tarafında okunur. Yol boşsa başarılı bir yerel yakalama bilinmiyor. Kayıtçı yükleyici kilidinde beklemez. Stop yeni kabulü kapatır. Önceden başlamış tekil bir yazıcı bitirebilir. Paylaşılmış görünüm süreç ömründe kalır. Sadece bu görünüm sınırları içindeki `EXCEPTION_IN_PAGE_ERROR` kaydı kapatır.

Bakım dizin başına en çok 256 aday adı inceler. Uygunluğu, ürün başlığı, kaynak kimliği, gerçek dosya boyutu, yuva toplamları, özgün dosya adı ve süreç doğumu doğrulanan bitmiş yakalamalardan en yeni 16'sını tutar. Canlı, PID'si başka sürece geçmiş, sınıflandırılamayan, erişilemeyen, yeniden ayrıştırma noktası olan veya biçimi yabancı dosyalar silinmez. Silmeden önce aynı dosya tanıtıcısı üzerinde tekrar doğrulanır. Tamamlanamayan bakım rapora yansır.

## Gelecek sürüm geçidi

`python3 -B tests/test_fault_evidence_hf6.py --out <dizin>` gerçek üretim kayıt kodunu, eşzamanlı yazıcıları, kilitlenmiş girişin korunmasını, sıra ve yuva tükenmesini, yanlış kimlikleri, bozuk biçimi ve yazım sırasında SIGKILL alan Linux çocuğunun dosyasını sınar. Ham kayıtlar ve komutlar çıktı dizininde tutulur.

Windows x64 geliştirici komut ortamında `tests/fault_evidence/windows.ps1` doğrudan çekirdek kayıtçısını, LastError korumasını, erken durdurmayı, iki konumun da erişilememesini, süreç doğumunu, SEH filtresini ve gerçek Windows çocuk sonlandırmasını sınar. Ayrı x86 ve x64 başlık tüketicileri çekirdek nesnesi olmadan bağlanmalıdır. Çapraz derleme, Linux süreç sonlandırması ve fiziksel Windows çalıştırması ayrı kanıtlardır.
