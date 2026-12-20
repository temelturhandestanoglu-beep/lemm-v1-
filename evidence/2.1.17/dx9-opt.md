# DX9 ortak bellekte aynı kareyi daha erken okumak

20 Aralık 2026 · Karşılaştırma temeli `4b70075`

Call of Duty 2'nin 2560×1440, FG kapalı oturumunda 22 tam penceredeki 13.200 aktarımın 13.199'unda `LockRect` 1 ms'yi geçti. Pencere ortalamalarından hesaplanan yaklaşık süreler kilitte 3,95 ms, CPU kopyasında 0,62 ms ve host yükleme çağrısında 0,76 ms. Bunlar eski sürümün farklı aşamalardaki süreleri. Bu ölçümler ne kadarının aynı anda yapılabileceğini göstermiyor.

## Sıra ve sahiplik

[32 bit D3D9 vekili](../../tools/dx9-x86/proxy.cpp) bir önceki kare için host yanıtı beklenirken yeni karenin `StretchRect` ve `GetRenderTargetData` çağrılarını başlatıyor. Kaynak ve hedef yalnız oyun sürecindeki mevcut D3D9 yüzeyleri. [Köprü](../../tools/dx9-x86/bridge.h) önceki kare kimliğini ve sunum sonucunu doğruladıktan sonra `LockRect`, ortak belleğe kopya, kilidin bırakılması ve yeni kareyi gönderme işlemleri sürüyor. Fazladan kare tamponu, bekleme, iş parçacığı, GPU sorgusu veya kuyruk yok. Host yanıtı başarısız olursa ortak bellek değişmiyor ve erken okuma bilgisi aynı Present sonunda siliniyor.

Bu sıra yalnız etkin ve boyutları değişmeyen, aynı aygıt ve pencereye ait, tam kare sistem belleği yolunda varsayılan olarak kullanılır. İlk kare, kısmi dikdörtgen, paylaşılan GPU dokusu, doğrudan okuma, yeniden kurma, aygıt kaybı ve `Pipelined=false` eski sırayı korur. Karşılaştırma için `OptiScaler64/OptiScaler.ini` içindeki `[Dx9X86]` bölümüne `OverlapReadback=0` eklenebilir. Değer aktarım yüzeyleri kurulduğunda okunur. Gecikme, VSync, kare çarpanı, `Pipelined` varsayılanı ve host ayarları aynı kaldı.

[Ölçüm](../../tools/dx9-x86/Transfer216.h) her 600 geçerli aktarımda `early` ile erken başlatılanların sayısını, `before_lock_us` ile yalnız bu örneklerde okuma çağrısının dönüşünden kilide girişe kadarki ortalama, en yüksek süre ve 1 ms üzeri sayıyı verir. Bu aralık host yanıtı ile köprü kontrollerini içerir. `lock_us` yalnız kilit çağrısıdır. Erken başlatılan işin ne kadarını sürücünün kilide kadar gerçekten yürüttüğü bilinmiyor. Tek başına `lock_us` düşüşü bir performans kazancı kanıtlamaz.

## Doğrulama

- [Sıralama ve piksel testi](../../tests/lemmylevni2/dx9_overlap217.py) gerçek `Bridged` çağrı bloğu, `Bridge::Present`, `Bridge::Answer` ve D3D9 `Stage` kodunu sahte sürücü ve host ile çalıştırdı. `--ref 4b70075` önceki yanıtı okumadan önce özel kopyayı başlatmadığı için beklenen sırada başarısız oldu. Adayda 4.096 ardışık yeni kare, satır dolgusu, kısmi görüntü sınırları, ayar kapalıyken önceki sıra, ortak doku, doğrudan okuma, hatalı yanıt, cihaz kaybı, okuma ve kilit hataları geçti.
- Aynı testte 64 yapay zamanlama durumu geçti. Sürücü işi hemen başlatabiliyorsa yanıt ve kopya beklemeleri örtüşebildi. İşi kilide kadar erteleyen sürücü modelinde kazanç sıfır kaldı. Bu sonuç, üretim kodundaki çağrı sırasını sınar.
- [Sayaç testi](../../tests/lemmylevni2/dx9_transfer216.py) 300 erken ve 300 normal okumalı pencerede 3 ms sentetik ara süreyi 50 µs kilit ve 300 µs kopyadan ayırdı. Geçersiz saat, sıfırlama, kapalı tanılama, geciken yazı ve kuyruk reddi denetlendi.
- [Doğrudan okuma](../../tests/lemmylevni2/bridge_wait216.py), [400.000 kopya bekleme modeli](../../tests/lemmylevni2/bridge213.py) ve [24.000 host yeniden kurma geçişi](../../tests/lemmylevni2/bridge_rebuild.py) geçti. Yerel Linux ortamında ASan ve UBSan kullanıldı. LeakSanitizer bu ortamda iş parçacıklarını izleyemediği için sızıntı kontrolü kapatıldı.
- [Windows x86 testi](../../tests/bridge_wait216_win.cpp) düz D3D9'da hem 1440p hem 4K için sekiz karede ortak belleğin erken değişmediğini ve teslim edilen tüm piksellerin güncel olduğunu denetleyecek şekilde genişletildi. Windows testi yerelde çalıştırılmadı. RX 9070 XT oyun kazancı, uçtan uca girdi gecikmesi ve gerçek sürücü örtüşmesi ölçülmedi.

Aynı sahnede ısınma sonrası açık ve kapalı koşullar karşılaştırılırken önceki host yanıtı zaten hazırsa kazanç çok küçük kalabilir. Değerlendirme için kaynak kare aralıkları, uzun kareler ve uçtan uca gecikme birlikte izlenmeli.

## Aynı 2.1.17 adayında ek ölçümler ve kısmi kopya

Tam boy kaynak dikdörtgeni açıkça verilmiş ve hedef dikdörtgeni boşsa standart tam kareyle aynı erken okuma koşulları uygulanır. Kısmi hedefte yeni okuma erkene alınmaz. Başarılı bir önceki kopya varsa, hedef geçerli ve kısmi ise ve dikdörtgenli StretchRect başarılı olduysa yalnız o alanın baytları ortak belleğe kopyalanır. İlk karede veya tam kareye dönüşte bütün görüntü kopyalanır. GetRenderTargetData ve host yüklemesi tam karedir. Bu değişiklik kısmi sunumun CPU kopyasını daraltır. LockRect için sürücü maliyetinde ölçülmüş azalma yoktur.

- TransferTiming=0 saat okumalarını kapatır. Varsayılan 1 her 600 geçerli aktarımda mevcut özetle birlikte p95/p99/en yüksek süreyi ve pencerenin ilk tamamlanmış karesini kaydeder. Kısa bir karşılaştırma için 2 seçilirse tamamlanan karelerin satırları da aynı işçiden yazılır. Ayrı bir bekleme, iletişim alanı veya yeni kuyruk eklenmez.
- Vekilin süresi ilk kopya çağrısı öncesinde başlar, doğrulanan yanıt alınınca biter. Host süresi yükleme çağrısı öncesinde başlar, Present dönüşünün ardından kopyanın tamamlandığı gözlendiğinde biter. Bu ikinci an kopyanın donanımda tam bittiği anı göstermez. Vekil bir önceki kare yanıtını alırken sıradaki özel okuma başlamış olabilir. Süreler toplanmaz.
- Eski özet son kare tamamlanmadan yazıldığı için ilk pencerede tipik olarak 599 tam kare bulunur. Sonraki pencereler bir önceki aktarımın tamamlanmasıyla başlar. Kapanışta kısmi pencere için yeni bir bekleme yapılmaz. Yoğun diskte eski sınırlı işçi yeni pencereyi düşürebilir.
- [İnceleme aracı](../../tools/trace217.py) için `python tools/trace217.py dx9-transfer.log` komutu kullanılır. Araç oyun PID'si, yüzey nesli ve kaynak kare kimliğini birlikte doğrular. Eksik taraf, tekrarlanan kimlik, sıralama hatası veya farklı saat frekansı varsa bağ kurmaz. Yüzdelik karşılaştırması için 2 kullanılmalı ve her koşulun günlüğü ayrı tutulmalıdır. Sonuçlar CPU süreleridir. Ekran ve giriş gecikmesi bu ölçümün dışındadır.

[Üretim sayacı ve ayrıştırıcı deneyi](../../tests/lemmylevni2/dx9_transfer216.py) ters sırada verilen 599 çifti doğru eşleştirdi. Geçersiz kimlikler, farklı nesiller, saat bozulmaları ve üst üste binen yanıt alma ile erken okuma denendi. Tam kaynak dikdörtgeni ve ardışık kısmi alanlar [sıra ve piksel testine](../../tests/lemmylevni2/dx9_overlap217.py) eklendi.
