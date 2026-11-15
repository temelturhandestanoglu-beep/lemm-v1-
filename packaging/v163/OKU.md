# Lemmylevni 1.6.3 R3 — oyun testi ve sonuç raporu

Yeni kurulum, mevcut 1.6.2 kurulumu veya önceki 1.6.3 derlemesini yükseltmek için ZIP'in tamamını kullan. R3, R2 düzeltmelerini korur ve oyun içinde başlatılıp bitirilen testin sonucunu yazar; paket kimliğinde `release_build=R3` ve yeni kaynak commit'i bulunur.

1. Oyunu ve ona bağlı OptiScaler işlemlerini kapat. ZIP'in tamamını bir klasöre çıkar.
2. `KUR.bat` dosyasını çalıştır ve oyunun ana EXE dosyasını seç. Black Flag için `AC4BFSP.exe` seçilir. Mevcut kurulumu yükseltirken aynı modla devam et.
3. Oyunda menünün sol üstünde `Lemmylevni 1.6.3` görünür. ANR ve XeFG seçimi mevcut menüden yapılır.
4. Önceki kurulum sürümüne dönmek için oyunu kapatıp `GERI-AL.bat`; tam kaldırma için `KALDIR.bat` kullan.

Aynı kurucunun komut satırı:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\installer\h024\install.ps1 -Target "D:\Oyunlar\Black Flag\AC4BFSP.exe" -Action install -Mode auto
```

32 bit oyunun D3D9, DXGI veya OpenGL proxy DLL'i oyun köküne; 64 bit yardımcı host, çekirdek ve çalışma dosyaları `OptiScaler64` klasörüne yerleşir. Kurucu seçilen EXE ve mimariyi doğrular. Mevcut INI ayarları, kullanıcı model dosyaları ve kaydetme dosyaları yükseltme/geri alma akışında korunur. Eksilmiş paket çalışma dosyalarını onarmak için aynı paketle `KUR.bat` yeniden çalıştırılır.

## Bu sürümün değişiklikleri

- R3'te `Oyun testini başlat` ile `Testi bitir ve sonucu yaz` arasındaki kayıtlar için toplam sayaçlar tutulur. Sonuç menüde ve tanılama ZIP'indeki `SONUC.txt` dosyasında görünür; `Rapor.json` sayısal kanıtı taşır. F5 geçersiz hareket kararı, aynı karede reset isteği, köprü hata aşaması, kaynak/SDK hız düşüşü ve sağlayıcının sunum kanıtı ayrı değerlendirilir. Eksik veya değişen test koşulları temiz sonuç olarak gösterilmez.
- R2'de ANR sunum ölçümü gerçek Present çağrısından sonraki SDK sorgusunun sonuna kadar izlenir. Çakışan çağrılar aynı son kare grubunu iki kez sayamaz; bu aralıkta `Ölçülemedi` gösterilir ve temiz akışta ölçüm yeniden başlar. SDK hatasından sonraki 200 ms bekleme ve günlük sıklığı korunur. Bu sayaç düzeltmesi belirli bir oyun FPS kazancı iddiası taşımaz.
- F5 hareket üretimindeki `SmoothRegion` ortalaması düzeltilir. Hareketli komşuların ağırlığı kullanıldığında yalnız aynı komşuların hareket toplamı bölünür. Çok küçük hareketten büyük ve geçersiz vektör üretilebilen pay/payda uyuşmazlığı giderilir. Mevcut güvenlik ve reset eşikleri korunur.
- ANR'nin SDK kare adedi her sahip `Present` grubundan biriktirilir; 200 ms aralık yalnız oranı yayınlamak içindir. Son grubun adedini uzun bir pencerenin toplamı gibi yorumlayan hesap düzeltilir. Oyun FPS ve SDK sunum FPS ayrı satırlarda gösterilir. Geçersiz, eksik veya eskimiş SDK kanıtı başarı veya sıfır FPS olarak doldurulmaz.
- F5 kılavuz tanısı hedef hareket, ham hareket, confidence ve mask hatalarını ayrı sayaçlarla gösterir. Aynı piksel birden fazla hata sınıfına girebilir; toplam invalid piksel sayısı yine birleşimdir.
- x64 çekirdek, x64 yardımcı host ve üç x86 proxy aynı nihai kaynak sürümünden yeniden derlenir. Taşıma kaynak davranışı değişmez. NR runtime ve ANR B18'in 21 dosyalı sağlayıcı seti 1.6.2'deki baytlarını ve derleme kökenini korur.

SDK sunum FPS, sağlayıcının bildirdiği karelerden hesaplanır; bağımsız ekran tarama ölçümü değildir. Bu sürümün fiziksel Windows/RX 9070 XT oyun oturumunda belirli FPS kazancı veya bütün düşüşleri giderdiği doğrulanmamıştır.

## İsteğe bağlı XeFG kılavuzları

`FSR yükseltmede küçük XeFG kılavuzları (deneysel)` seçeneği varsayılan olarak kapalıdır. Yalnız FSR yükseltmesinin zaten etkin olduğu `nrFirst` yolunda, eşleşen düşük boyutlu hareket/derinlik kılavuzlarını kullanır. Hareket vektörü ölçeği bu boyutlara uyarlanır; çıkış ve NR çözünürlüğü korunur. Bu seçenek ANR'a uygulanmaz.

INI karşılığı:

```ini
[XeFG]
LegacyNativeGuides=false
```

## Oyun testini yapma

1. Oyunu aç, deneyeceğin sağlayıcıyı (XeFG veya ANR), F5 ve diğer görüntü ayarlarını seç. Oynanabilir sahnede yükleme bittikten sonra başla.
2. Menünün gelişmiş bölümündeki `Türkçe tanılama raporu` alanını aç ve `Oyun testini başlat` düğmesine bas. Bu düğme FPS düşüş kaydını açar.
3. Menüyü kapat. En az 60 saniye, tercihen 2–3 dakika sorunun yaşandığı sahnede oyna. Kamera hareketi ve daha önce düşüş görülen bölüm teste dahil olsun. Test sırasında sağlayıcıyı, FG/F5/NR açma-kapama durumunu veya XeFG çarpanını değiştirme. İzlenen bu koşullardaki değişiklik raporda ayrıca belirtilir; diğer grafik ayarlarını da karşılaştırma için sabit tut.
4. Menüye dönüp `Testi bitir ve sonucu yaz` düğmesine bas. Bu işlem ölçüm toplamlarını dondurur ve yerel tanılama ZIP'ini oluşturur. Menüde görünen rapor yolunu kopyalayabilirsin.
5. ZIP'i açıp önce `SONUC.txt` dosyasını oku. Sorunu değerlendirmek için ZIP'in tamamını paylaş; `Rapor.json` ve günlükler ayrıntılı kanıtı içerir. Dosya kendiliğinden gönderilmez.
6. Diğer sağlayıcı için ayarları değiştirip ayrı bir test başlat. Mümkünse aynı sahne, çözünürlük ve grafik ayarlarını kullan.

32 bit Black Flag kurulumunda rapor genellikle `OptiScaler64/Lemmylevni-Raporlar` altında oluşur. Geçerli konum menüdeki rapor yoludur. Normal 64 bit kurulumda klasör çekirdek DLL'in yanındadır. ZIP yazımı başarısız olursa tamamlanan ölçüm bellekte tutulur; oyunu kapatmadan raporu yeniden oluşturabilirsin.

## Sonucu yorumlama

`SONUC.txt` gözlenen belirtileri ve kayıt kapsamını söyler. Test kısa, yarıda kesilmiş, ayarları değişmiş veya ölçümleri eksikse karar eksik kalır. Sorun görülmemesi yalnız bu test aralığı için geçerlidir; gelecekte FPS düşmeyeceği veya görüntünün kusursuz olduğu anlamına gelmez.

XeFG çoklu kuyruk sayısı sağlayıcının bildirimidir. Bağımsız sunum gözlemcisi açık ve geçerliyse en fazla iki saniye genişliğindeki son geçerli işletim sistemi gözlem penceresi ayrıca gösterilir; pencerenin gerçek yaşı ve zamanları raporda bulunur. Bütün test boyunca fiziksel ekran ölçüldüğü söylenmez. ANR'nin SDK FPS'si kaynak FPS'ye bölünerek kesin ara kare sayısı üretilmez. `InvalidMotion` ve reset aynı karede bulunursa birliktelik yazılır; bu tek başına bütün FPS kaybının nedenini kanıtlamaz.

Tek veya sıfır kare bildiren SDK grupları ya da tek başına reset istekleri, nedenleri bilinmiyorsa nötr olay olarak raporlanır. Bu olaylar otomatik olarak arıza sayılmaz, fakat üzerlerine olumlu temiz-test etiketi de konmaz. Bütün olaylardan sonra 32 kare toplanmadan test bitirilirse rapor toplamanın kapandığını ve gerçekten kaç sonraki kare alındığını ayrı gösterir.

Otomatik son-kare kaydı varsayılan olarak açıktır. En fazla son 512 kare ve bir düşüş olayı, bütün-test sayaçlarından ayrı tutulur. CPU bekleme süresi GPU çalışma süresi olarak yorumlanmaz.

```ini
[Menu]
FrameDropTraceEnabled=true
```

`OLCUM.md` test kapsamını; `BUILD-INFO.json`, `TEST-SONUCLARI.json`, `evidence/1.6.3/` ve `installer/release-manifest.json` kaynak, derleme ve dosya kimliklerini açıklar. 1.6.2'den devralınan belgeler `Tarihsel/1.6.2/` içindedir.
