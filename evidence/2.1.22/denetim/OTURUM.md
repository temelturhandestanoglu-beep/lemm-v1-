# 2.1.22 günlüklerini çevrimdışı inceleme

Oyunu kapatıp aynı oturumun günlüklerini yerel bir klasöre kopyalayın. DX9 için `OptiScaler64` içindeki dosyaları kullanın. Her işlemde yeni bir çıktı dizini seçin.

```sh
python3 -IB tools/oturum222.py ./gunlukler --out ./sonuc
python3 -IB tests/lemmylevni2/oturum222_test.py
```

Ana günlükteki derleme önekini doğrulamak için ilk komuta `--sha 63312fbb6eed0e4ce8f803119dc171c88f5ac9be` eklenebilir. Bu seçenek ana günlükte son derleme başlığını zorunlu kılar. Kısa kayıt öneki tam paket kimliğini tek başına ispatlamaz.

* `OZET.md` kaynakları, eşleşmeleri ve bulguları özetler. `bulgular.json` her alarmın sabit kimliğini, kuralını, eşiğini, süresini, örnek sayısını, nedenini ve bağlamını içerir. Süre bilinmiyorsa `null` yazılır.
* `zaman.csv` dosyasında kaynak satırı, kimlikler, saat tabanı ve olaya özgü sayaçlar bulunur. `local` gün içi saat, `tick` açılıştan beri ms, `steady` uygulamanın tekdüze saati, `qpc` sayaç frekansıyla ms'ye dönüştürülmüş QPC değeridir. Pencerenin yazıldığı an tek tek karelerin zamanı sayılmaz. Saat tabanları birbirinden çıkarılmaz.
* Çıkış kodu 0 işlenen kanıtta alarm yok, 1 alarm var, 2 girdi veya çıktı hatası anlamına gelir. Eksik isteğe bağlı günlükler ve döndürülmüş kopyalar ayrı gösterilir. Yalnız döndürülmüş dosya, boş girdi, sıfır kullanılabilir örnek, yarım satır, hatalı bilinen pencere veya denetlenen kimliklerde yinelenen örnek başarı vermez. Örneğin aynı Mochizuki oturum ve kare numarası, aynı DX9 yardımcı nesli veya aynı aktarım ucu, oyun, nesil ve kimlik aralığı iki kez kullanılamaz. Kimlik taşımayan her mesaj bu denetimden geçmez. UTF-8, satır sonu ve satır başına en fazla 64 KiB gerekir. Çözümleyici dosyaları bellekte tutar. Kısa ve ilişkilendirilebilir oturumları seçin.
* Oyun içinde yeni toplama yapılmaz. Ham ileti, adres ve dosya yolları rapora kopyalanmaz. PID içeren çıktıları ve ham günlükleri özel tutun. Çıktıların hiçbiri tek başına ürün hatası, fiziksel kart ölçümü veya yayın onayı sayılmaz.

## Kayıtların anlamı

| Kaynak | Kullanılan kanıt ve sınır |
|---|---|
| OptiScaler.log | Son yükleme başlığı, `currentPid`, `LemmyCreate217`, menü ve ayar değişimleri, `LemmyTrace220`, `LemmyCompare221`, `LemmyFrame213`, `LemmyHitch217`, OpenFG Present ve AMD durma koruması. Başlangıç ve ayar değişiminden sonraki ilk 2 s ile menü ayrı tutulur. 213 için mevcut pencere sınıflaması uygulanır. |
| OptiScaler.crash.log | `Fault222.h` eklemeli günlük kullanır. `exception` yakalanmış olabilecek ilk şans istisnasıdır. Tek başına ölümcül çıkışı kanıtlamaz. Aşağıda tarif edilen satır, PID ve tick bağı olmadan eski veya bağlanamayan olay yeni oturuma yazılmaz. |
| mochizuki_nr.log | Ana kayıt varsa tek bir başlangıç, aynı çalışma dizini ve ±2 s eşleşmesi gerekir. ACO satırı veya Vulkan başlangıcı ile ağırlık yolu kullanılabilir. Ayrı tek dosyada model kimlikleri kendi çalışma zamanı oturumunda değerlendirilir. `LemmyModel220` fallback ve active kayıtlarını, `LemmyTiming220` giriş ve kaynak kimliğini ayırır. Tahsis öncesi basılan yerel kullanım ve bütçe tam zaman serisi değildir. |
| amd_bridge.log | Tick ve iş parçacığı kaydı ayrı kalır. İş parçacığı numarasından süreç veya oturum çıkarılmaz. Durma mesajı ana günlükteki aynı olayla toplanmaz. |
| dx9-host.log ve dx9-x86.log | Ana kayıt varsa oyun ve yardımcı PID çifti ile ilk 5 s içinde benzersiz açılış aranır. Tek başına yardımcı günlüğünde son başlangıç kullanılır. Ana veya yardımcı kaydıyla birlikte vekil başlangıcından 5 saniye dolmadan tek eşleşen yardımcı gerekir. Vekilde PID yoktur. Belirsiz vekil ayrı gösterilir. Vekil tek başınaysa son bölümü kendi içinde okunur. Yüzey nesli, çözünürlük, aktarım yolu ve 2 s içindeki zaman eşleşmesi yalnız adaydır. `host leaving` işlem çıkış kodunu kanıtlamaz. |
| dx9-transfer.log | `DX9Span217` ve `DX9Frame217` verileri ayrı saklanır. Oyun, nesil, kare ve QPC frekansı ortak olmalı. Uçların örtüşen süreleri toplanmaz. Ana oturum bağı aday düzeyindedir. Aynı kimliği tekrar kullanan kayıtlar ayrılmalıdır. |

## Alarm eşikleri

| Kimlik | Karar |
|---|---|
| OT01 | Bağımsız süreç kaydında doğrulanmış ölümcül çıkış |
| OT02 | Aktif aşamada en az 5 s yanıt alınamaması veya OpenFG Present beklemesi |
| OT03 | Aygıt kaybı bildirimi veya bağlı aygıt günlüğü |
| OT04 | Bekleyen işi varken en az 5 s tamamlanma artmayan kuyruk veya ürünün AMD GPU durma koruması |
| OT05 | Kapanış isteğinden en az 5 s sonra aynı yardımcı hâlâ canlı |
| OT06 | Aynı akışta art arda üç uygun R veya C. U ve G kayıp kanıtı sayılmaz. Sahne, ızgara, ısınma ve yeniden etkinleşme diziyi keser. OutputWatch için en az dört hata ve 250 ms gerekir. NR Present kendi başarı kaydından sonra en az üç çağrıda sonuç bulunmadığını bildirebilir. Süre ancak aynı bölümdeki uygun geri dönüş kaydından alınır. |
| OT07 | Aynı çalışma zamanı oturumunda açıklanmış geri dönüş olmaksızın istekten farklı etkin model |
| OT08 | Üç uygun karede sıfır üretim veya 120 gerçek örnekte sıfır üretim, sıfır bilinmeyen ve XeFG etkinlik ya da OpenFG kuyruğa teslim kanıtı |
| OT09 | Bağımsız gözlemle kullanıcı girdisi olmadığı doğrulanmış etkin ayar değişimi |
| OT10 | Bilinen girişten ikiden fazla geride kaynak kimliği. Kaynağı sıfır olan örnekten yaş çıkarılmaz. |
| OT11 | 30 s içinde üç yeniden başlatma. İlk açılış sayılmaz. |
| OT12 | Isınmadan sonra özel RAM en az altı örnekte kesintisiz artarak en az 60 s içinde en az 32 MiB büyümüş. Bu bir inceleme işaretidir. |
| OT13 | Etkin çağrı aralığı 50.000 µs üzerinde. Çağrı aralığı, gösterilen kare aralığı veya giriş gecikmesi yerine kullanılamaz. |
| OT14 | Bağlı ilk şans istisnası. Çıkış kanıtı ayrıca aranır. |
| OT15 | DX9 vekilinde bağlantı kaybı veya yardımcı günlüğünde DLL yükleme, bağlantı, kopya veya boyut değişimi hatası, başarısız Present HRESULT değeri ya da sıfır dışı kapanış bildirimi. Bu son satır işletim sisteminden alınan çıkış kodunun yerini tutmaz. |
| OT90 | Eksik, çelişkili ya da geçersiz kanıt |

## İsteğe bağlı bağımsız olaylar

Kurulumda her kanıt bulunmaz. Yalnız önceden doğrulanmış harici ölçümler için aynı dizinde `olaylar.jsonl` okunabilir. Örnek iki kuyruk kaydı aşağıdadır.

```jsonl
{"session":8,"pid":210,"t_ms":13000,"phase":"active","event":"queue","provider":"XeFG","generation":2,"pending":1,"completed":12}
{"session":8,"pid":210,"t_ms":18000,"phase":"active","event":"queue","provider":"XeFG","generation":2,"pending":1,"completed":12}
```

Her satırda pozitif sayısal `session`, `pid`, aynı açılışın artan `t_ms` değeri, `event` ve `phase` zorunludur. Aynı süreç ve akışta farklı olay türleri ayrı değerlendirilir. `active` ölçümün uygun olduğunu belirtir. `startup`, `pause`, `scene`, `fallback` ilerleme kurallarından ayrılır. Çökme ve aygıt kaybı bu aşamalarda da kaydedilir. Bilinçli hata deneyi `test` ile işaretlenir. Sayılar negatif olmayan tam sayıdır.

| event | Zorunlu ek alanlar |
|---|---|
| crash, device, restart | Ek alan yok. Sırasıyla doğrulanmış çökme, aygıt kaybı veya yeniden başlatma olayı gerekir. |
| fault | `journal_line` kaynak dosyada 1 tabanlı ilk olay satırı. Yalnız ölçülen süreç sırasında yeni eklendiği bağımsız kayıtta doğrulanan satır kullanılmalı. PID ve tick birebir karşılaştırılır. |
| stall, host | `duration_ms`. host için ayrıca istemci PID değeri `game`. Yalnız gerçekten o teste ait ve hâlâ yaşayan yardımcı bildirilir. |
| queue | `provider`, `generation`, `pending`, `completed` |
| nr | `provider`, `generation`, `frame`, `state` (N, R, C, G, U) |
| fg | `provider`, `generation`, `frame`, `generated`. Yalnız seçili, desteklenen ve üretime uygun fırsatlar kullanılır. |
| origin | `provider`, `generation`, `frame`, `input`, `source_id` |
| model | `requested`, `current`, `state` (fallback veya active) |
| settings | `state` (user veya no_input) |
| memory, gap | Sırasıyla `private_mib` veya `gap_us` |

## Sınama kapsamı

İkinci incelemede altı bozuk DX9 örneği ilk okuyucudan geçti. Eksik DLL, sıfır dışı kapanış, başarısız Present, yarım Present, yinelenen Present ve tamamlanamayan kopya. Artık bu kayıtlar reddediliyor. Yardımcı 1, 600, 1200 ve sonraki 600'ün katlarında örnek yazıyor. Kapanış özeti varsa sayaç ve örnek dizisi tutarlı olmalı. `OptiScaler.previous.log` döndürülmüş dosya olarak ayrılıyor.

İlk 119 sentetik senaryoda beklenen 64 bulgunun 64'ü yakalandı. Bunların 27'si kanıt reddi, 37'si olay alarmıydı. Bu örneklerde yanlış alarm ve kaçan bulgu sayıları sıfırdı. Testler gerçek günlük biçimlerinden oluşturulan örnekleri ve bağımsız olay şemasını birlikte kapsar. İşlem çıkışı, girdisiz ayar kayması, yardımcı sürecin kapanması ve tam özel RAM eğimi için oyun günlükleri tek başına yeterli değildir. Gerçek oyuncu oturumlarında yakalama oranı ölçülmedi.


### Ek karşı örnekler

[144 senaryonun tamamı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/2dbac4eb/tests/lemmylevni2/oturum222_test.py) eski 9c61ca27 okuyucusunda da denendi. Beklenen 83 kural çıktısından 16 tanesi eksikti, 5 fazladan çıktı vardı. Bu sınıflandırmada hatalı kural hem beklenen kuralın eksikliği hem beklenmeyen kuralın varlığı olarak kaydedilir. 18 senaryonun sonucu yanlıştı. Ardından yardımcıda on açık hata iletisi, vekil kopuşu, aygıt kaybı, eski vekil, aynı kare/nesil/aralık ve yeniden başlatma sayacı denetlendi. [Yardımcının bildirdiği neden](../../../tools/dx9-x86/host.cpp#L334-L340) ve [vekil yanıtı](../../../tools/dx9-x86/bridge.h#L1394-L1399) aynı kodla ve 2 saniye içinde tek eşleşme veriyorsa bir OT03 üretilir. Diğer uç zaman serisinde kalır.

Bu kümede 83/83, bunların 52’si olay ve 31’i kanıt reddi. Beklenmeyen 0, kaçan 0. OT02 için uygulama 5 saniyeden kısa iki erken raporla yetinirse donma süresi hesaplanamaz. Bu durumda süreyi ayrıca ölçen olay gerekir. Eşleşmeyen duvar saatleri ve belirsiz günler genel bir oturum kimliği sağlamaz.

### Son görüntüde NR kaybı

[PresentExperimental.h](../../../OptiScaler/dlssnr/amd/PresentExperimental.h#L1497-L1530) başarılı bir sonuçtan sonra art arda en az üç sonuçsuz çağrıda özet yazabilir. Bu olay, ana günlüğün etkin bölümündeyse OT06 üretilir. Sonuç geri geldiğinde programın bildirdiği çağrı sayısı ve süre aynı alarma eklenir. Tek başına geri dönüş mesajı başlangıcın hangi aşamada olduğunu kanıtlamaz.

Sekiz ek örnek içinde ilkinde geçerli başka kanıtla birlikte bu özet eski okuyucuda 0 döndürüyordu. Yeni testler eşik altını, eksik metni, yinelenen mesajı, açılışı ve toparlanmayı da kapsıyor. Birden fazla bulgu bir senaryoya ait olabilir. Toplam 152 örnekte 55 olay ve 35 kanıt reddi beklenip 90/90 yakalandı. Bu kümede yanlış alarm 0 ve kaçan 0.
