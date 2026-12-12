# Lemmylevni 2.1.2 • XeFG E4

Bu sürüm yalnız 32 bit D3D9, DXGI ve OpenGL köprüsü için deneysel bir seçenek ekler. Varsayılan kurulum ve oyun profilleri aynıdır.

- Normal kurulum veya geri dönüş için oyun kapalıyken **KUR.bat** çalıştırın. Aynı API'yi ve mevcut motoru koruyun.
- Deneysel köprü için **DENEYSEL-KUR.bat** çalıştırın. Oyunda **Insert → Neural / NR → Lemmylevni | XeFG gecikme (deneysel)** bölümünü açın. Ayarlar yalnız o host oturumu boyunca geçerlidir. Host yeniden başlarsa tekrar kapalı gelir.
- **Asama kaydi** yalnız süre ve durum kaydeder. Tuş, metin veya görüntü saklamaz. Bunu kapatmanız iki deneyi de durdurur.
- **Uyarlamali giris beklemesi** yalnız tek iş parçacığında gözlenen GetAsyncKeyState veya GetKeyboardState sorgularından hemen önce, boş zaman varsa çalışır. E4 yalnız ölçülen çevrim en az 30 ms ve yanıtta kalan boşluk en az 20 ms olduğunda, istikrarlı bir dizi sonrasında en fazla 0,8 ms bekler. Daha kısa çevrimlerde bekleme yapmaz. Diğer giriş yollarında, menüde, düzensiz karelerde, düşük bekleme payında, dinamik MFG veya algılanan sınırlayıcı varken pasif kalabilir. DirectInput veya Raw Input kullanan bir oyunda gerçek örnekleme anı farklı olabilir.
- **VRR denemesi** ayrı bir seçenektir. FreeSync'in etkin olduğunu doğrulamaz. Pencereli, tearing destekli zincirde zorlanmış VSync ayarı yoksa interval 0 ister. Yırtılma olabilir. İki deney aynı anda açılamaz.
- E4 ile ayrı D3D9 kare kaydı vekili birlikte kurulmaz. Standart paketteki kare kaydı seçeneği korunur. Geri dönüşten sonra eski CSV dosyaları kullanıcıya aittir.

**Kodda doğrulandı** — Mevcut menü, bir kısayol eyleminden sonraki ilk 1.000 ms içinde ikinci kısayol eylemini engeller. İkinci Insert basışı bu sürenin içinde kalırsa menü açık kalabilir. Bu sürüm söz konusu süreyi değiştirmez.

## E4 ile düzeltilen sorunlar

**Kodda doğrulandı** — Köprü, önceki yanıt alındıktan sonraki hazırlık ve gönderim 4 ms'yi aşarsa eski bekleme kararını iptal eder. Giriş örneklenirken oyun ön planda değilse kararlılık geçmişi de sıfırlanır. Bekleme yeniden başlamadan önce 180 uygun örnek gereklidir. İki düzeltme de yalnız deneysel köprüdedir.

**Benzetimde/WARP'ta ölçüldü** — [Windows karşılaştırmasında](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/48992865451) 8, 35 ve 1.000 ms olarak modellenen gecikmelerden sonra 300 gereksiz bekleme sıfıra indi. Kontrol grubunda 100 bekleme korundu. Ön plan durumu testte benzetildi. Özetleyici, 4.096 eşleşmemiş satırda tıkanıyordu. Artık eski eşleşmeyen satırları sayıp yer açıyor. 5.000 tek taraflı satır sonrasındaki 5.120 çiftin tamamı okundu. Bozuk son satır ayrıca sayıldı.

## E4 ve kararlılık

**Benzetimde/WARP'ta ölçüldü** — E1 bazı yük değişimlerinde ek uzun aralıklar oluşturdu. E2 ilk 2.130 senaryoyu geçti, ancak ayrıca denenen düzensiz CPU ve NR sıçramalarında 7 ek uzun aralık görüldü. E4 bu senaryoları E3 ile aynı temel bekleme algoritmasıyla denetler. Önceki deneme paketleri yerine E4 kullanın.

E4 için 2.382 senaryoda 510 milyon kapalı ve 510 milyon açık kaynak karesi benzetildi. 1.272 senaryoda bekleme hiç uygulanmadı. Her grubun ilk sunumu ve aralığı tek tek karşılaştırıldı. Ek gecikme veya aralık değişimi görülmedi. Bu test bekleme kararını sınar. Köprü ve odak kesintileri ayrıca Windows üzerinde sınanır. 2×–8× çarpan, 50–360 Hz, varsayımsal 0–2 çıkış aralığı kadar erken yanıt, normalde 6 ms NR ve değişen CPU/GPU süreleri kullanıldı. Uzun aralık eşiği nominal çıkış aralığının 1,5 katı. Çıktıların aynı grup içinde eşit aralıklı olduğu varsayılıyor. Sürücü, ekran, gerçek XeFG ve giriş kaynağı bu modeli doğrulamadı. Bu karşılaştırma sabit yenilemeli sunum ve uyarlamalı giriş içindir. VRR için kazanç veya yırtılmasız görüntü garantisi yoktur.

**Kodda doğrulandı** — [26/26 kontrol ile 112 FG ve 30 F5 dosyasının korunması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/48992865451) geçti. Standart kurulum 2.1.2 dosyalarını kullanır. Deneysel kurulumun ikili dosyaları farklıdır. Menü seçeneklerini kapatmak için kayıt işaretini kaldırın. Özgün ikili dosyalara dönmek için standart kurulumu kullanın.

**Benzetimde/WARP'ta ölçüldü** — Deneyler aynı bilgisayarda oynanan oyunun yerini tutmaz.

- [D3D9 test penceresinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/48993949594) gerçek 32 bit vekil, 64 bit host, OptiScaler ve paylaşılan bellek kullanılır. Bu sınamada NR, XeFG ve gecikme deneyleri kapalıdır. Tam ekran isteği, sunum aralığı 1, cihaz kaybı, boyut değişimi, menü girişi ve host yeniden başlatma sınanır.
- [Windows'ta paralel iki 12 dakikalık koşu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/48992865422) köprüde mod değişimlerini, aralıklı geç yanıtları ve iki işlem arasındaki günlük eşleşmesini sınar. Windows süreçleri ve boru aktarımı gerçek, ön plan ve XeFG olayları benzetildi. D3D12 WARP üzerinde 257×145 görüntüde 8×8 ile 16×16 blok, geçmiş sıfırlama, etkin alan değişimi ve piksel karşılaştırması yapılır.
- [Hata ve süre testleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/48992865397) 256 iptal sonrası yeniden denemeyi, taşırılan tamponda kayıt kaybının sayılmasını ve dosya sınırında kapanmayı denetler. 2×–8× için ayrı ayrı 2.592.000 zaman örneği ve çarpan başına 2.600 kesinti sınanır. Bu sayı saniyede 30 kaynak karesi varsayımıyla çarpan başına 24 saatlik model girdisine karşılık gelir.
- [Kısa WARP karşılaştırmaları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/48992865464) HUD, gölge, hale ve zamansal değişim örneklerini de kapsıyor.

**Oyunda doğrulanmadı** — Gerçek oyundaki gecikme kazancı, kare akıcılığı, GPU davranışı ve FreeSync sonucu bilinmiyor.

## Günlüğü özetleme

İsterseniz paket klasöründeki **OZET.bat** ile bir XeFG CSV dosyası seçin. Aynı klasörde tarihli bir metin özeti oluşur. Dosya gönderilmez. Yalnız kayıt, uyarlamalı giriş ve VRR bölümleri ayrı hesaplanır. Deneyin seçilmiş olması her karede uygulandığı anlamına gelmez. “Bekleme uygulanan” sıfırsa o aralıkta giriş beklemesi yapılmamıştır. Sayaç koşulu, kaynak kodun uyarı eşiğini izler. Başlangıç ve sıfırlama da bu koşulu oluşturabilir. Bu sayı kayıp kare sayısı değildir.

## Kayıt

OptiScaler64 altında XeFG-işlemKimliği-saat.csv oluşur. Eşleştirme aynı dosyada generation ve id ile yapılır. Yazıcı 80 ms aralıkla boşaltır, 128 MiB civarında durur. Zorla kapanışta son satırlar eksik kalabilir. drops kayıp gözlem sayısıdır. t alanları ortak QPC değerleri, süre ms = 1000 × fark / hz. Sıfır damga eksik aşamadır. İki taraf farklı hızlarda yazılabilir.

| Satır | Alanlar |
|---|---|
| proxy | t0 önceki yanıt alındı, t1 gönderim başı, t2 sonu, t3–4 sonraki gözlenen giriş sorgusunun önü, t5–6 bu karenin yanıtını toplama |
| proxy | v0 mod, v1 iş parçacığı, v2 interval, v3 eşleşme, v4 uygunluk, v5 sonraki bütçe µs, v6 başka giriş iş parçacığı, v7 çıkış sayısı, v8 örtüşmeli aktarım, v9 giriş beklemesi uygulandı, v10 uyarlamalı modda ön plan doğrulandı, v11 önceki yanıt yok veya hazırlık ve gönderim 4 ms sınırını aştı |
| host | t0 istek alındı, t1–2 yanıt gönderimi, t10–14 interop kopya ve kuyruk sıralaması, t15–16 önceki NR fence denetimi, t17 mevcut GPU zaman örneği okundu, t18 NR ve kılavuz çağrısı döndü |
| host | t19 sayaç kontrolü, t20 kılavuz etiketleri, t21–22 gizli sunum, t23–24 FG sunumu, t25–29 XeFG bağlamı, tanım, VRR dalı, son bayraklar, SDK durumu |
| host | v0 mod (1 kayıt, 3 giriş, 5 VRR), v1 taşıma (1 doku, 2 bellek), v2 istenen interval, v3 yanıt durumu bitleri, v4 sonuç, v5 son okunabilen GPU NR örneği µs, v6 bit0 hazır ve bit1 NR istendi, v7 kılavuz kabulü |
| host | v8–9 StartNewFrame öncesi sayaçlar, v10 sınırlayıcı kontrolü, v11 üst 32 bit tampon sayısı ve alt 32 bit zincir bayrakları, v12 aynı biçimde son interval ve sunum bayrakları, v13 XeFG işaret kimliği, v14 bildirilen çıkış sayısı, v15 ayar değişiklik sayacı |
| host | t30 her 32 uygun karede DXGI örnekleme, t31 VRR hata anı, v16–17 son gönderim ve sunum sayaçları, v18 FG uyarı koşulu, v19 VRR sunum hatası |

DXGI farkı yalnız iki sayaç da okunabiliyorsa gösterilir. Bu değer gerçek sürücü kuyruğunun uzunluğunu vermez. Sunum başarısız olursa VRR isteği geri alınır. Kayıt hatasında denemeler devreden çıkar.

t0–t1 proxy tarafında yakalamayı da içeren aralıktır. Host t0–t10 kopya çağrısını ve sunuma girişi içerir. t24–t1 kopya denetimini ve yanıt hazırlığını içerir. GPU NR örneği gecikmeli okunabilir. Bunlar ekranın fiziksel tepki süresi değildir. İşaret kimliği XeLL Sleep zamanını kanıtlamaz. Sürücü profili, Anti-Lag, XeLL, kılavuz kaynakları, sıra derinliği ve çözünürlük değiştirilmez.

Fiziksel oyun kabulü yoktur. Bu bir deneme paketidir.
