# Lemmylevni 1.0 · Üç oyun kaydının analizi

**İncelenen sürüm** · `1.0 final-lemmylevni`, kaynak revizyonu `caadef6a`. Aynı sürüm numarası farklı derlemelerde kullanıldı. Bu rapor yalnızca belirtilen revizyonu kapsıyor.

Üç oyun oturumunda dört sorun gözlendi. Warhammer’da F5 ve XeFG kesintileri sürdü. Black Flag Resynced’de Daniel NR komut kaydı sırasında istisna oluştu ve Streamline’dan gelen veriler XeFG’nin kabul koşullarını karşılamadı. Özgün Black Flag’te ANR’den XeFG’ye geçiş sırasında yardımcı süreçten kare yanıtı (ACK) alınamadı. Daniel MFG’nin başlatıldığı ve ardından başarısız olduğu bu oturumlarda doğrulanamadı.

## Ölçüm kapsamı

1.0 için 22 dosya (1.686.806 bayt) incelendi. 2.3.8.2 sürümünden iki eski ana günlük karşılaştırmada kullanıldı. Üç yeni ana günlük de aynı 1.0 kaynak revizyonunu bildiriyor. İnceleme mevcut kayıtlara ve kaynak koduna dayanıyor. Bu rapor için yeni derleme veya oyun testi yapılmadı.

Kısaltmalar özgün kayıtlardaki satır numaralarını izlemeyi sağlar. Zaman çizelgeleri oyuna ait ana OptiScaler kaydının başlangıcından geçen süreyi gösterir. Yardımcı kayıtlar ana kayıttan daha uzun sürebilir. Ham günlükler, dosya adları, yerel saatler ve süreç kimlikleri çıkarıldı.

| Kısaltma | Kayıt | Ana günlük süresi |
|---|---|---:|
| W | Warhammer · OptiScaler | 2 dk 50,291 sn |
| R | Black Flag Resynced · OptiScaler | 47,872 sn |
| O | Özgün Assassin’s Creed IV Black Flag · OptiScaler | 3 dk 52,278 sn |
| X | Özgün oyun · x86 DXGI köprüsü | — |
| H | Özgün oyun · 64 bit yardımcı süreç | — |
| T | Aynı yardımcı sürecin kare üretimi kaydı | — |
| Aux | Resynced ile eşleştirilen yardımcı NR kaydı | — |

Kaynak dosyalarının satır numaraları 1.0’ın yukarıdaki revizyonuna aittir.

## Bulguların özeti

| Oyun / yol | NR | FG | Açık sorun |
|---|---|---|---|
| Warhammer, son görüntü üzerinden NR | Daniel dış arayüz çıktı kabulü · daha sonra Mochizuki model ve tamamlanma kanıtı | XeFG 2× üretiyor · Mochizuki evresindeki tam pencerelerde sunumların %28,10'u tek kareli | Güncel/sonlu F5 hareketinin güven eşiğinde reddedilmesi ve reset/recovery davranışı |
| Black Flag Resynced, native pre-SR | Daniel hostu ve kuyruk hazır · sahipli komut kaydı tekrarlayan istisna ile iptal | Modern Streamline kaydı kabul edilmiyor · 2.126 raporlanmış sunumun tamamı hazırlıksız/atfedilemez | NR kayıt istisnası ve bundan ayrı FG giriş kabul engeli |
| Özgün Black Flag, x86 DXGI→x64 host | Mochizuki 453 gerçek iş · ardından Daniel dış arayüz çıktı kabulü | XeFG 2×/3× · ardından ANR/DLSSG üretimi var | ANR→XeFG canlı dönüşü çevresinde ACK ilerlemesi duruyor · yaklaşık 30 s sonra native fallback |

“Dış arayüz çıktı kabulü” ile Daniel’in dış arayüzünden gelen doğrulanmış çıktının komut yoluna alınması kastediliyor. Bu kayıttan modelin içeride kaç kez çalıştığı veya görüntünün monitöre ulaştığı an çıkarılamıyor. SDK kare grupları yalnızca kuyruğa alınan kareleri gösteriyor.

## 1. Özgün Black Flag · Canlı geçişte yanıt kaybı

### Çalıştığı kanıtlanan bölüm

Özgün oyunun 32 bit süreciyle 64 bit yardımcı süreç arasında 2560×1440 boyutunda bir renk dokusu paylaşıldı. Yardımcı süreç ilk sunumu tamamladı. `OptiScalerDx9Host.exe` adı oyunun D3D9 kullandığını göstermez. Bu oturumda x86 DXGI/D3D11, x64 host ve D3D11→D3D12 yolu vardır. Son dönemsel kayıtta yardımcı süreç 9.600 başarılı sunum bildirdi. Oturum sonundaki toplam sunum sayısı ve FG’nin ürettiği kare sayısı bu satırdan çıkarılamıyor. [X 10–18 · H 1,5,24 · O 476]

Başlangıç motoru Mochizuki. Ağ yaklaşık 17. saniyede hazır oluyor. Model kabulü ve consumer fence üzerinden tamamlanma kanıtı var. Daniel ayarı 00:24,182 anında uygulanıyor. 00:24,985 örneğinde Mochizuki hâlâ etkin, 00:26,977 örneğinde Daniel dış arayüz çıktı yolu kabul edilmiş. Mochizuki'nin yaklaşık 35. saniyedeki kapanış satırı eski motorun temizlenmesidir. Daniel'in o anda başladığı anlamına gelmez. [O 46, 470, 530–544 · Mochizuki günlüğü 29, 49]

Son NR özeti `calls=10001, real=453, zeroPass=69, unknown=8579, off=900, skipped=0`. **8.579 kayıtta iç model çalışması ölçülememiş.** Kaynak, kabul edilmiş ve görüntüye uygulanmış Daniel dış arayüz çıktısını özellikle `SubmittedUnknown` sayar. İç model işi bu arayüzden ölçülmez. Dört normal sınıfın toplamı 10.001 çağrıyı verir. Son olumlu dış arayüz çıktısı 03:50,976829 anında kaydedildi. [O 1871–1875 · `OptiScaler/dlssnr/amd/PresentExperimental.h` 1848–1884 · `OptiScaler/telemetry/NrContinuity.h` 102–114]

Oyun derinliği de taşınıyor. 00:17,899 anında aktarım başlıyor. 12 ms sonra D3D12 geçişi doğrulanıyor. Son tazelik penceresi 3.600/3.600 kare. Hareket görüntüden tahmin ediliyor. Oyun motorundan hareket vektörü veya jitter alındığı doğrulanmadı. [X 24–26,56 · O 476,1874]

### XeFG'nin üretimi

Aşağıdaki tabloda yalnızca tek bir evre içinde başlayıp biten SDK rapor pencereleri yer alıyor.

| Evre | Sunum | Ara kareli | Tek kareli | Ara kareli oranı | SDK kuyruk / sunum |
|---|---:|---:|---:|---:|---:|
| Daniel NR + XeFG 2×, 00:28,169–01:30,761 | 3.048 | 2.962 | 86 | %97,18 | 1,972 |
| XeFG 3×, F5 istatistik evresi, 01:32,758–01:52,854 | 773 | 749 | 24 | %96,90 | 2,938 |
| XeFG 3×, kılavuz değişimi sonrası, 01:54,850–02:32,991 | 1.548 | 1.472 | 76 | %95,09 | 2,902 |

İki ara kare isteği 01:31,588 anında kabul edilmiş. Karşılığı üç toplam karelik gruplardır. İki 3× evresinde kuyruk toplamları sırasıyla `749×3+24=2271` ve `1472×3+76=4492`. SDK hata sayısı sıfır. Bu değerler tek tek sahnelerin görüntü doğruluğunu veya gerçek ekran FPS'sini ölçmez. [O 557–1241 içindeki toplu sayımlar · özellikle 915–923]

02:35,426 anında ANR/DLSSG'ye canlı geçiş tamamlanıp kaydedilmiş. `HOST-FG-LIVE status=3 iniSaved=true`. ANR başlangıçta bir ara kare ister. 02:43,385 anında ikiye çıkarılır, 02:44,819 sonrasında üçlü gruplar görülür. Son örnekte de `group=3, samples=10, frames=30, reason=Ready` vardır. Bu aralıklı ANR örneklerinden eksiksiz oturum başarı oranı çıkarılmadı. [O 1460,1511,1547,1559,1877]

### Geçişteki olaylar

| Geçen süre (dk:sn) | Olay |
|---|---|
| 03:49,303730 | Daniel FG sonraki açılış için kaydedilmiş · o anda aktif sağlayıcı hâlâ Custom / Apex Neural Rendering FG |
| 03:51,153839 | ANR/DLSSG son olumlu üçlü kare grubu |
| 03:51,750127 | XeFG'ye dönüş isteği kabul edilmiş |
| 03:52,278006 | `nv.sl.dlss_g.thread.pacer` flush zaman aşımı |
| 04:04,754 / 04:05,736 | Aynı host içindeki diğer worker'lar kayıt yazmayı sürdürüyor |
| 04:21,758 | x86 tarafında `no answer to a frame` · native fallback seçilmiş |

[O 1869,1877–1879 · T 301–302 · X 62–63]

XeFG isteği ile ACK kaybı arasındaki **30,007873 saniye**, kaynakta tanımlı **30.000 ms** yanıt sınırıyla güçlü biçimde uyumlu. Host ancak `Present`, paylaşımlı kare kopyası tamamlama kontrolü ve `presentBoundary` dönüşünden sonra ACK gönderir. Tamamlanmış ikinci bir `HOST-FG-LIVE` kaydı yoktur. `selection accepted=true` yalnız isteğin kabulünü gösterir. [Kaynak · `tools/dx9-x86/dx9_wire.h` 18 · `bridge.h` 1098–1110 · `host.cpp` 442–474 · `OptiScaler/framegen/HostFgSwitchSettings.h` 87–120]

Pacer uyarısından **13,458 saniye sonra aynı süreçte worker hâlâ çalışıyor**. Dolayısıyla “host o anda çöktü” sonucu desteklenmiyor. Kesin bulgu geçerli kare yanıtının alınamaması. Canlı sağlayıcı değişiminin sunum/temizleme yolunda ilerleyememesi güçlü çıkarım. Hangi çağrının veya kilidin ilerlemeyi engellediği bilinmiyor. Aynı dış hata I/O hatası, süreç çıkışı veya bozuk ACK için de kullanılabildiğinden, tek hata metni bunları ayırmıyor. [T 301–302 · `dx9_wire.h` 174–202,235–238]

Geçiş kodundaki **1 saniyelik bekleme sınırı yalnız native Present mutex'ini alma döngüsüne uygulanıyor**. Bundan önceki senkron SDK kapatma, sonraki kaynak bırakma ve swapchain `Release` çağrılarının tümünü sarmıyor. Bu yüzden kodda bu sınırın bulunması, sağlayıcı değişiminin bir saniyede döneceğini garanti etmiyor. Hangisinin bu oturumda dönmediğini günlük ayırmıyor. [Kaynak · `OptiScaler/with_dx12/dx11_with_dx12_sc.cpp` 1232–1250,1287–1302 · `OptiScaler/framegen/dlssg/DLSSG_Dx12.cpp` 1183–1216 · `DLSSG_Common.cpp` 126–133]

## 2. Black Flag Resynced · Daniel NR komut kaydı başarısız oldu

Bu oturumda `NrBackend=daniel`, NR açık ve pre-SR seçili. Daniel dosya/host doğrulaması geçiyor. Runtime yüklenmiş, NR arayüzü hazır, gerçek DIRECT yürütme kuyruğu bulunuyor ve ayarlar yazılıp geri okunuyor. Dolayısıyla burada gözlenen yol, eksik runtime veya hiç bulunamayan queue aşamasında kalmıyor. [R 21–27,139–162,509–510,977]

Ana günlükte on kez yinelenen hata aşağıdaki alanlarla özetlenebilir.

```text
Daniel NR pre-SR kayıt iptali
API sonucu=0x00000000, dispatch kabulü=false
Daniel NR: kaynak hazırlama veya kayıt başarısız
```

[R 1035,1212,1368,1549,1665,1728,1794,1861,1930,1998]

Kaynakta son mesaj yalnız `DanielNrBackend::RecordOwned` içindeki `catch(const std::exception&)` dalından geliyor. Çağıranın uyarı koşulu, sahipliği alınmış producer komut listesinin atılmasını gerektiriyor. Hata kayıt sahipliği kurulduktan sonra ve dispatch'in normal dönüş sonucu saklanmadan önce oluşuyor. [Kaynak · `OptiScaler/dlssnr/backend/DanielNrBackend.cpp` 396,438–439,489–503 · `OptiScaler/dlssnr/amd/AmdBridge.cpp` 642–654]

**`0x00000000` bu kayıtta çağrının başarısını doğrulamıyor.** Sonuç alanı başlangıçta zaten sıfır. Kabul bayrağı false. Normal dönüş sonucu gerçekten kaydedilmiş olsaydı sıfır dönüş koduyla kabul bayrağı true olacaktı. [Kaynak · `NrFrameReceipt.h` 13–15 · `DanielNrBackend.cpp` 438–439]

Gözlenen iptal dalında gönderilmemiş NR komutları atılır ve güncel oyun renginin güvenli kopyası SR girişinde kalır. Bu, menüde NR açık görünürken Daniel'in işlenmiş çıktısının kullanılmamasını açıklar. [Kaynak · `PreSrGameSubmission.h` 356–363 · `AmdBridge.cpp` 642–682,724–730]

Kesin istisna nedeni ve HRESULT bilinmiyor. `catch` istisna metnini yazmıyor. Kaynak hazırlama içindeki ilk kullanım RGBA16F doku tahsisi görünen adaylardan biri. Host bind/dispatch çağrısından normal dönüş öncesi gelen istisna da aynı imzayı üretebilir. Güncel pre-SR renk dokusunun format/flags bilgisi yok. Bu kayıtla “format kesin yanlış”, “VRAM yetmiyor” veya “sürücü bozuk” denemez.

Yardımcı NR kaydı iki oturum içeriyor. Son bölümü güncel Resynced'e bağlamak, reset ve thread eşleşmesine dayanan güçlü bir çıkarım. Bu bölümde saklanmış 20 `record_failed` ve 106 `result_unavailable` olayı var. Günlüğe yazma sıklığı sınırlandığından bütün girişimler için hata oranı çıkarılamaz. `suppressed_enqueue_total=3175`, kayda alınmayan tanısal olayları sayar. Bu sayaçtan kayıp kare sayısı çıkarılamaz. [Aux 522–804]

## 3. Resynced'deki XeFG engeli NR istisnasından ayrı

FG giriş/çıkışı `DLSSG → XeFG`, modern Streamline 2.11.1. Context kuruluyor ve etkinleştirme başarılı oluyor. Hemen ardından adaptör `real-only: missing exact PCL/constants/resource record` diyor. 21 toplu raporda **2.126 sunumun tamamı hazırlıksız ve atfedilemez**. SDK ile kaynak ve sabit etiketleme ya da PresentId çağrılarının başladığına dair kayıt yok. [R 533–550 ve 531–2000 içindeki sayımlar · Resynced FG günlüğü 1–258]

Kaynakta `TakePresent()` ancak aynı kare/viewport/token, geçerli sabitler, uygun depth ve motion-vector kaynakları, uyumlu boyutlar ve sonlu ölçek koşulları sağlanırsa kareyi kabul ediyor. Ortak hata mesajı hangi koşulun sağlanamadığını belirtmiyor. Sırf `EvaluateState` çağrısı veya `active=true` görülmesi geçerli kare sabitlerini kanıtlamıyor. [Kaynak · `StreamlineXeFGFrame.h` 108–114 · `Streamline_Inputs.cpp` 782–826,993–1008]

1.087 `StartNewFrame` uyarısından düşen kare sayısı çıkarılamaz. Modern `Present(FrameKey)` yolu eski dispatch imlecini ilerletmiyor. Uyarı dalı imleci `frameCount−1` yapınca her iki girdide bir aynı +3 farkı oluşuyor. Bu kaynak düzeyinde bir tanı kusuru. Gerçek FG giriş engeli, bu uyarılardan bağımsız olarak yukarıdaki hazırlama ve SDK çağrı kayıtlarıyla görülüyor. [Kaynak · `IFGFeature.cpp` 38–67,142–167 · `Streamline_Inputs.cpp` 1066 · `XeFG_Dx12.cpp` 1753–1867]

## 4. Warhammer · Ara kare oranı arttı, F5 kesintileri sürdü

Mochizuki’nin etkin olduğu evredeki **23 tam SDK penceresi** incelendi.

| Ölçüm | Sonuç |
|---|---:|
| Sunum | 2.470 |
| Ara kareli sunum | 1.776 — %71,90 |
| Tek kareli sunum | 694 — %28,10 |
| `TOO_FEW_FRAMES` | 694 |
| SDK hatası / sorgu hatası / hazırlıksız / atfedilemez | 0 / 0 / 0 / 0 |
| 1/2 kare sayısı değişimi | 450 |

[W 1127–1374 içindeki toplu sayımlar]

Önceki 2.3.8.2 ve yeni 1.0'ın model çalışmaya başladıktan sonraki ilk 11 tam penceresi karşılaştırıldığında ara kareli oranı **%53,44 → %70,93**. İki sürümün yaklaşık 22 saniyelik bölümleri farklı sahnelere ait. Aynı sahnede kontrollü A/B testi yapılmadı. Aynı karşılaştırmada 1/2 geçiş sayısı 163 → 216. Daha çok ara kare üretilmiş olması, bütün dalgalanmanın bittiğini göstermiyor. [2.3.8.2 ve 1.0 · Warhammer, ilk 11 tam pencere]

### Kalan F5 davranışı

Mochizuki evresindeki 21 tam F5 güven penceresinde 2.397 girdi kaydedildi. Dağılım 1.495 Ready, 666 LowConfidence, 221 Recovering, 15 SceneCut olarak ölçüldü. Bozuk hareket, eskimiş örnek ve bozuk istatistik nedenleri bu pencerelerde sıfır. SDK ve F5 farklı zaman aralıklarını kapsıyor. Oranları doğrudan eşleştirmek yanıltıcı olur. [W 1137–1372]

Warhammer günlüğünün 1372. satırında 3.686.400 pikselin 557.416'sı güvenilmez sınıfında. Yaklaşık **%15,12**. Kaynaktaki LowConfidence eşiği **%15**. Girdiler güncel ve sonlu olsa da bu alan oranı reset/recovery yolunu tetikleyebiliyor. Hangi görüntü içeriğinin bu sonucu doğurduğu bilinmiyor. [Kaynak · `F5GuideCopy.h` 147–148 · `LegacyGuideSafety.h` 107–109]

1.0’daki düzeltme, önceki gerçek reset karesinin SDK tarafından tutulduğu doğrulanırsa bir sonraki temiz recovery girdisinin yeniden reset edilmesini önlüyor. LowConfidence sınıflandırması değişmedi. Intel'in sözleşmesinde history reset o karede interpolasyonu atlar. Mevcut kare geçmişte tutulursa sonraki kare devam edebilir. Dolayısıyla tekrarlayan resetlerin ara kare sürekliliği üzerinde doğrudan etkisi vardır. [Kaynak · `XeFGCutContinuity.h` 53–79 · `FG_Hooks.cpp` 1826–1832 · Intel XeSS-FG kılavuzu, Frame Constants]

Özgün Black Flag’teki kesintinin de aynı eşikten kaynaklandığı gösterilemedi. BridgeHost yolu `guides.bridgeReset` kullanıyor. Düşük güven tek başına aynı reset kararını vermiyor. Orada ayrıca gerçek oyun depth verisi var. Bu iki yolu ayırmadan tek genel F5 ayarı değiştirmek kanıtla desteklenmiyor. [Kaynak · `dx11_with_dx12_sc.cpp` 866–871]

### Süre maliyeti

| Tamamlanmış Mochizuki evresinin log örnekleri | Eski medyan | Yeni medyan |
|---|---:|---:|
| NR GPU aralığı | 9,223 ms | 9,259 ms |
| Kılavuz GPU aralığı | 1,254 ms | 1,227 ms |
| CPU completion/fence beklemesi | 12,998 ms | 13,062 ms |

Yeni GPU değerleri 24 dönemsel örnekten geliyor. Kayıtlar tüm karelerin dağılımını göstermiyor. NR aralığı saf model çekirdeğinin süresine indirgenemez. CPU beklemesi aynı GPU işiyle örtüşebileceği için GPU sürelerine eklenmez. Kayıtlar Mochizuki'nin NR işinin belirgin hızlandığını göstermiyor. [W 1113–1381 · kaynak `PresentExperimental.h` 1282–1300,1530–1674,1957–1965]

## 5. Daniel MFG için gerçekte ne kanıtlandı?

NR motoru ve FG sağlayıcısı ayrı seçimlerdir. Daniel NR'nin hazır olması Daniel MFG'nin açıldığı anlamına gelmez.

| Kayıt | Gerçek FG durumu | Daniel MFG hakkında kanıt |
|---|---|---|
| Warhammer | Upscaler→XeFG | Açılışta `requested_fg=0` · kayıtlı son seçim XeFG |
| Resynced | DLSSG→XeFG | Açılışta `requested_fg=0` · kayıtlı son seçim XeFG |
| Özgün Black Flag | XeFG, sonra Custom/ANR | 03:49,303730 anında **sonraki açılış için** Daniel başarıyla kaydedilmiş · aktif sağlayıcı o anda ANR |

[W 16–20,242–265 · R 16–18,126–162 · O 1869 · ilgili INI'ların 11–16. satırları]

Özgün Black Flag'in son INI'sı gerçekten `FGInput=Upscaler`, `FGOutput=DLSSG`, `FGNvngxReplacement=Daniel`. Ardından gelen XeFG seçimi canlı istek olarak sıraya alınıyor. Kaynak hedefi ancak geçiş tamamlandığında kalıcılaştırıyor. Son logda ikinci geçişin tamamlandığı görülmüyor. Bu, diskte Daniel yazarken canlı ANR kaydının bulunmasını açıklıyor. [Kaynak · `HostFgSwitchSettings.h` 72–120 · O 1460,1869,1878–1879]

Daniel MFG ile başlayan sonraki süreç bu dosyalarda yok. Bu nedenle Daniel MFG’nin üretim sonucu bilinmiyor. Seçim, kayıt ve canlı sağlayıcı durumları ayrılmalı. XeFG'ye dönüşün tamamlandığı doğrulanamıyor. İsteğin ardından geçerli kare yanıtı alınamadı.

## 6. Yanıltıcı durum göstergeleri

| Gösterge | Bu kayıtlarda doğru yorum |
|---|---|
| `unknown=8579` | Daniel dış arayüz çıktı yolunun iç model çalışması ölçülemiyor |
| Universal `route=pending`, `activeFrameGeneration=none`, sıfır wrapper sayıları | Yalnız bu gözlem yolunun durumunu gösterir. XeFG üretim kanıtıyla birlikte görülebiliyor |
| `active=true`, “Şu an çalışan” | Nominal etkin durum · kaynak kabulünü veya ek kare üretimini tek başına kanıtlamıyor |
| `selection accepted=true` | İstek kabulü · canlı geçişin tamamlandığı anlamına gelmiyor |
| `sorgu=-3` | Atfedilemeyen SDK gözlemi için uygulama tarafından da atanabiliyor ve SDK başlatma hatasını tek başına doğrulamıyor |
| `confidence=0` | İlgili tanıda geçersiz güven değeri sayacı sıfır · güven değerinin sıfır olduğu anlamına gelmiyor |
| `suppressed_enqueue_total` | Kayda alınmayan tanı olaylarını sayar |

[Kaynak · `FG_Hooks.cpp` 1819–1820 · `XeFG_Dx12.cpp` 1926–1957 · `NrFrameDiagnostics.h` 133–187]

## 7. 1.0 incelemesinin geliştirme önerileri

Bunlar 1.0 için önerilmiş çalışmalardır. Sonraki sürümlerin durumu ayrıca doğrulanmalıdır.

1. **Özgün Black Flag canlı FG geçişi.** ANR bırakma/worker flush, swapchain yeniden bağlama ve host `presentBoundary` aşamalarında hangi adımın dönmediğini ayırmak. Başarılı geçiş, başarısız geçiş ve mevcut sağlayıcının korunması ayrı sonuçlar olmalı. ACK hatası timeout/I/O/peer-exit/bozuk yanıt nedenlerini ayırmalı. 30 saniyelik sınırı artırmak ilerlemeyen işlemi çözmez.
2. **Resynced Daniel NR.** Mevcut hız sınırlandırılmış hata kaydına kayıt aşaması, `exception.what()`, işlem/HRESULT, dispatch'e girildi/döndü ve sonuç-geçerli bayrakları, gerçek giriş doku format/boyut/flags bilgisi bağlanmalı. Alt neden belirlenmeden format veya bellek ayarı seçmek spekülasyon olur.
3. **Resynced modern Streamline→XeFG.** `TakePresent()` reddetme nedenlerini ayrı sayaçlarla göstermek. Aynı örnekte token/viewport/sabitler/depth/MV eşleşmesini korumak. Eski dispatch imlecine dayanan uyarıyı modern yolun gerçek kabul/sunum durumuyla uyumlu hale getirmek.
4. **Warhammer F5.** Güncel/sonlu hareketin güvenilmez alan oranını büyüten kılavuz/mask kararını ve accepted-reset→clean-recovery devamlılığını ayrı incelemek. Gerçek düşük güven ile yalnız ek resetin maliyetini birbirine karıştırmamak.
5. **Arayüz ve tanı.** İstenen, diske kaydedilen, yüklenmiş ve üretimi gözlenmiş sağlayıcıyı ayrı belirtmek. Daniel MFG'nin sonraki açılış tercihi canlı üretim gibi gösterilmemeli. Ölçülmeyen alanlar sıfır/kapalı diye genellenmemeli.

## Ölçümlerin sınırı

Intel’in [XeSS-FG geliştirici kılavuzunda](https://github.com/intel/xess/blob/main/doc/xess_fg_developer_guide_english.md) açıklanan `GetLastPresentStatus` çağrısı sunum için kuyruğa alınan kare sayısını bildirir. Monitörde gösterilen kareler ve giriş gecikmesi doğrudan ölçülmedi. Bu tarihsel bulgular sadece incelenen oturumlar için geçerlidir.
