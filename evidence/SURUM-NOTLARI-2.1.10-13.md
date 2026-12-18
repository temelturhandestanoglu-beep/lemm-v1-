# Lemmylevni 2.1.10–2.1.13 sürüm notları

18 Aralık 2026 tarihinde GitHub Releases sayfasından aktarıldı. Aşağıdaki metinler ilk yayımlandıkları biçimiyle korunmuştur. Eski ZIP bağlantıları yalnızca tarihsel kayıttır.

[Güncel sürüm](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/latest) · [Oyun analizleri ve test raporları](README.md)

## Lemmylevni 2.1.13

[Kaynak dalı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.1.13) · [Rapor](2.1.13/README.md)

**[Lemmylevni-2.1.13-Tam-Kurulum.zip](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.13/Lemmylevni-2.1.13-Tam-Kurulum.zip)**

Tek ZIP ile ilk kurulum ve güncelleme yapılabilir. İki Mochizuki modeli dahildir. Mochizuki NR ve XeFG için NVIDIA dosyası gerekmez.

> Çevrim içi veya hile korumalı oyunlarda kullanmayın.

## 2.1.13’te neler değişti?

- **XeFG geçişleri.** Oyun görüntü biçimini değiştirdiğinde eski biçim kaydı bazı tamponların sürekli reddedilmesine neden olabiliyordu. Kayıt yenileniyor. Aynı geçiş için yinelenen duraklatma istekleri birleştiriliyor. Mevcut 10 karelik güvenlik süresi korunuyor. Hareket veya derinlik verisi kesilip geri döndüğünde eski geçmişin kullanılmasına karşı koruma eklendi.
- **Eski oyunlarda işlemci yükü.** D3D9 köprüsü her karede yeni bir kopya sorgusu oluşturmak yerine mevcut sorguyu yeniden kullanıyor. D3D9, D3D10 ve D3D11 yollarında aynı işin sürücüye tekrar gönderilmesine yönelik istek sayısı azaltıldı. Satırları bitişik görüntüler tek seferde kopyalanıyor.
- **Mochizuki ve bellek.** Model hazırlığında aynı şablonun ikinci kez açılması ve fazladan kopyalanması önlendi. Büyük dosyaların doğrulaması küçük bloklarla yapılıyor. İptal edilen işlemlerin GPU kaynakları iş bitene kadar korunuyor.
- **Hareket ve renk.** 8 bit SDR’de keskin dönüşlerdeki renk izi, duman önündeki parçacıkların sabit arayüz sanılması ve tek piksel genişliğindeki eğrilerde parlak hale hedeflendi.
- **Kare aralıkları.** Günlükteki `LemmyFrame213` kayıtları 50 ms’yi aşan aralıkları, p99 ve p99,9 üst sınırlarını ve en uzun aralığın çevresindeki NR maliyetini gösteriyor. GPU süresi, sorgu yuvasına göre eşleştirilen yaklaşık bir değerdir. Ekrana ulaşan FPS veya giriş gecikmesi bu kayıtlardan çıkarılamaz.

### Ayarlar

Köprü, model ve XeFG düzeltmeleri otomatik çalışır. Mevcut ayarlar korunur. Yeni bir menü seçeneği eklenmedi.

- **Parlak kenar halelerini azalt** seçeneği NR sayfasında Mochizuki model seçiminin yanındadır.
- Eski oyunlarda **NR → Gelişmiş → Model → Lemmylevni görüntü koruması** altında **Parlak bölgeleri ve renkleri geri kazan** veya **Sahneye göre siyah seviyesini koru** seçeneğiyle birlikte kullanılan titreşim azaltma ve HUD koruması güncellendi.

Gecikme, VSync, FPS sınırı, kuyruk ve kare çarpanı ayarları aynı kaldı. ASD eklenmedi. Oyunun shader derlemesine müdahale edilmiyor. 10 bit SDR yalnız deneylerde sınandı. Yeni bir HDR modu eklenmedi. Ortak hale filtresi desteklenen doğrusal yüzeylerde de çalışır.

## Kurulum

1. Oyunu kapatın. ZIP’in tamamını oyun klasörü dışında boş bir klasöre çıkarın.
2. **KUR.bat** dosyasını açıp **1 · Kur / güncelle** seçeneğini kullanın.
3. Oyunun EXE dosyasının bulunduğu klasörü seçin. Oyun içinde **Insert** ile menüyü açın.

Eksik veya bozuk modelleri onarmak ve modu kaldırmak için aynı **KUR.bat** dosyasını kullanın. [Kurulum ve ayarlar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.1.13/lemmylevni/OKU.md)

## Test kapsamı

- Windows üzerinde 32 ve 64 bit temiz kurulum, 2.1.12’den güncelleme, ayarları koruma, model onarımı ve kaldırma dahil 142 kurucu kontrolü geçti.
- 30 FPS ×2 simülasyonunda 1 milyon kararlı karede gereksiz çarpan ayarı ve duraklama görülmedi. Ayrıca 20.000 biçim değişimi, 400.000 kopya beklemesi ve 100.000 iptal ve kaynak bırakma döngüsü sınandı.
- Windows WARP yazılımsal görüntü testleri 1440p ve 2160p’de çalıştırıldı. Ayrı sahnelerde yerel hareket, parçacık, arayüz, parlak kenar ve renk basamakları incelendi.

Bu sürüm fiziksel RX 9070 XT’de ve gerçek oyunlarda ölçülmedi. FPS artışı, aynı giriş gecikmesi veya bütün mikro takılmaların giderildiği sonucuna varılamaz.


## Dosya doğrulaması

416272997 bayt · SHA-256 `e0b362ece26ad5b1fcb6e5fefb86c8174cb6341285f2b0e7ab5d2c6124483448`

[Kaynak kodu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/b78b5356fda0624f7f3f0bdeec8029e1e37f2f0c) · [Derleme ve testler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49927390615) · [Yayın denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49931001943)


---

## Lemmylevni 2.1.12

[Kaynak dalı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.1.12) · [Rapor](2.1.12/README.md)

**[Lemmylevni-2.1.12-Tam-Kurulum.zip](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.12/Lemmylevni-2.1.12-Tam-Kurulum.zip)**

Tek ZIP ile ilk kurulum ve güncelleme yapılabilir. İki Mochizuki modeli dahildir. Mochizuki NR ve XeFG için NVIDIA dosyası gerekmez.

> Çevrim içi veya hile korumalı oyunlarda kullanmayın.

## 2.1.12’de neler değişti?

- **NR ve ara sahneler.** Oyun 60 FPS’den 30 FPS’ye geçince süreklilik denetimi son 32 geçerli kare aralığı kararlıysa yeni hızı kullanır. 30 FPS taban ve 2× kare üretiminde ölçüm oyunun çizdiği karelere dayanır. Yükseltme sırasında en az 250 ms boyunca peş peşe dört NR denemesi sonuç vermezse bir sonraki uygun denemede eski görüntü geçmişi bir kez temizlenir.
- **Eski oyunlarda görüntüye dönüş.** Çözünürlük veya biçim değişikliği bildirilmezse mod üç tutarlı görüntüden sonra yeni boyuta geçebilir. Tek kare arayla ikinci bir değişiklik olduğunda da XeFG’nin kullanabileceği eski hareket ve derinlik verileri korunur.
- **İşlemci ve model hazırlığı.** Durum metinleri için ayrılan bellek yeniden kullanılır. Modun kendi beş görüntü programı paket hazırlanırken derlenir. Geçerli Mochizuki ACO önbelleği bulunduğunda gereksiz Vulkan modülleri oluşturulmaz.
- **VRAM.** Bellek hesabı hareket ve çıkış yüzeylerinin gerçek boyutlarını dikkate alır. Eski tamponlar bırakılınca yeterli yer açılmışsa çalışan model bellekte kalır. GPU ve bellek korumaları sürer.
- **Hareket izi ve arayüz.** Yükseltmesiz 8 bit SDR’de ani kamera dönüşünde kalan renk izleri ve kaybolan parçacıkların sabit HUD sanılması hedeflendi.
- **Parlak kenarlar.** Hale filtresi orta kontrastlı eğrilerde güçlendirildi. İnce telleri ve küçük ışık kaynaklarını korumak için tek piksellik bazı keskin kenarlarda biraz daha fazla parlaklık kalabilir.

### Hangi ayarlar gerekli?

İşlemci, model, bellek ve toparlanma düzeltmeleri otomatik çalışır. Kurucu mevcut tercihleri korur. Temiz kurulumda isteğe bağlı korumalar kapalıdır.

- **Deneysel süreklilik koruması** uyumlu DX12 oyunlarında yükseltmeden önce çalışır. Kare yeniden kullanımıyla birlikte çalışmaz.
- **Parlak kenar halelerini azalt** seçeneği NR sayfasında Mochizuki model seçiminin yanındadır. Desteklenen yükseltme öncesi ve sonrası yüzeylerde de kullanılabilir.
- Eski oyunlarda **NR → Gelişmiş → Model → Lemmylevni görüntü koruması** altında **Parlak bölgeleri ve renkleri geri kazan** veya **Sahneye göre siyah seviyesini koru** seçeneğiyle birlikte kullandığınız titreşim azaltma ve HUD koruması güncellenen sahne denetimlerinden yararlanır.

Gecikme, VSync, FPS sınırı, kuyruk ve kare çarpanı ayarları değişmedi. ASD eklenmedi. Oyunların kendi shader derleme sürecine müdahale edilmiyor.

## Kurulum

1. Oyunu kapatın. ZIP’in tamamını oyun klasörü dışında boş bir klasöre çıkarın.
2. **KUR.bat** dosyasını açıp **1 · Kur / güncelle** seçeneğini kullanın.
3. Oyunun EXE dosyasının bulunduğu klasörü seçin. Oyun içinde **Insert** ile menüyü açın.

Eksik veya bozuk modelleri onarmak ve modu kaldırmak için aynı **KUR.bat** dosyasını kullanın. [Kurulum ve ayarlar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.1.12/lemmylevni/OKU.md)

## Test kapsamı

- Windows üzerinde 32 ve 64 bit temiz kurulum, 2.1.11’den güncelleme, ayarları koruma, model onarımı ve kaldırma dahil 142 kurucu kontrolü geçti.
- İşlemci testlerinde 6.000 ardışık boyut değişimi ve 10.000 bellek baskısı senaryosu geçti. Simüle edilen 256 önbellek isabetinde fazladan Vulkan modülü oluşturulmadı.
- Windows WARP üzerinde 1440p ve 2160p karşılaştırmaları geçti. Ayrı bir sentetik dönüş sahnesinde ölçülen en yüksek renk izi 255 seviyelik ölçekte 3,46’dan 0,04’ün altına indi. Üç görüntü biçiminde 108 sentetik yüzey sınandı.

Fiziksel RX 9070 XT ve gerçek oyunlarda bu sürümün FPS, mikro takılma, giriş gecikmesi ve görüntü kalitesi ölçülmedi. Doğrusal parlak yüzeylerle yapılan testler tam HDR doğrulaması sağlamaz.


## Dosya doğrulaması

416263606 bayt · SHA-256 `d5e764376bee6ec9c3b274302128d42b521448f39f73b352cac7d69c658f5242`

[Kaynak kodu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/c3ce96281a32bd9a9a12a50fd21bb0c6003599fb) · [Derleme ve testler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49911313251) · [Yayın denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49920130555)


---

## Lemmylevni 2.1.11

[Kaynak dalı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.1.11) · [Rapor](2.1.11/README.md)

**[Lemmylevni-2.1.11-Tam-Kurulum.zip](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.11/Lemmylevni-2.1.11-Tam-Kurulum.zip)**

Tek ZIP ile ilk kurulum ve güncelleme yapılabilir. İki Mochizuki modeli dahildir. Mochizuki NR ve XeFG için NVIDIA dosyası gerekmez.

> Çevrim içi veya hile korumalı oyunlarda kullanmayın.

## 2.1.11’de neler değişti?

- **NR sürekliliği.** Siyah bantlar kısa arayla ikinci kez belirdiğinde aynı NR ağı kullanılabiliyor. Bu işlem yalnızca uyumlu DX12 geçişlerinde, kare ritmi ve GPU süresi uygunsa devreye giriyor. Sabit 30 FPS ve 2× kare üretiminde karar hâlâ 30 gerçek kareye göre veriliyor.
- **İşlemci yükü ve mikro takılmalar.** Streamline her kaynak güncellemesini izlemeye devam ediyor. Aynı açma ve kapama kayıtlarını her karede yazmıyor. NR çalışma zamanı hazırken disk sorgusu, yinelenen atlama mesajlarında metin oluşturma ve aynı model için kilit alma sayısı azaltıldı.
- **Model hazırlığı.** Mochizuki modelini hazırlarken büyük geçici veri kopyaları azaltıldı. A’dan B’ye geçip hemen A’ya dönünce B arka planda tamamlansa bile A yerinde kalıyor. Uyumlu model çalışırken VRAM yetersizliğinden reddedilen geçiş artık gereksiz bir GPU beklemesine yol açmıyor.
- **Hareket izi ve HUD.** Yükseltmesiz 8 bit SDR’de sahne koruması ile titreşim azaltma birlikte kullanılırken ani değişimlerde önceki karenin etkisi kesiliyor. HUD koruması hareket eden bir kenarın eski konumunu daha hızlı bırakıyor.
- **Parlak kenar ve renk.** Hale filtresi, orta kontrastlı kenarlarda NR’nin eklediği kesintisiz parlak çizgileri de algılıyor. Renk geri kazanımı, özgün rengin yönünü dikkate alıyor.

### Hangi ayarlar gerekli?

İşlemci ve model düzeltmeleri otomatik çalışır. Önceki tercihleriniz korunur. Temiz kurulumda isteğe bağlı korumalar kapalıdır.

- **Deneysel süreklilik koruması** uyumlu oyunlarda yükseltmeden önce çalışır. Kare yeniden kullanımı ile birlikte çalışmaz.
- **Parlak kenar halelerini azalt** seçeneği NR sayfasında Mochizuki model seçiminin yanındadır. Desteklenen yükseltme öncesi ve sonrası görüntülerde de kullanılabilir.
- Eski oyunlarda **NR → Gelişmiş → Model → Lemmylevni görüntü koruması** altında **Parlak bölgeleri ve renkleri geri kazan** ya da **Sahneye göre siyah seviyesini koru** seçeneğiyle, kullandığınız titreşim azaltma ve HUD koruması yeni sahne denetimlerinden yararlanır.

Gecikme, VSync, FPS sınırı, kuyruk ve kare çarpanı ayarları değişmedi. ASD bu pakete eklenmedi. Oyun motorunun kendi shader derlemesi veya veri yüklemesi hâlâ takılma yapabilir.

## Kurulum

1. Oyunu kapatın. ZIP’in tamamını oyun klasörü dışında boş bir klasöre çıkarın.
2. **KUR.bat** dosyasını açıp **1 · Kur / güncelle** seçeneğini kullanın.
3. Oyunun EXE dosyasının bulunduğu klasörü seçin. Oyun içinde **Insert** ile menüyü açın.

Eksik veya bozuk modelleri onarmak ve modu kaldırmak için aynı **KUR.bat** dosyasını kullanın. [Kurulum ve ayarlar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.1.11/lemmylevni/OKU.md)

## Test kapsamı

- Windows üzerinde 32 ve 64 bit temiz kurulum, 2.1.10’dan güncelleme, ayarları koruma, model onarımı ve kaldırma dahil 142 kurucu kontrolü geçti.
- 100 bin sabit model çağrısında kilit alımı 200 binden 100 bine indi. Aynı NR atlama nedeninin 500 bin tekrarında ek bellek tahsisi yapılmadı.
- WARP üzerinde 1440p ve 2160p karşılaştırmaları geçti. Ayrı bir sentetik SDR testinde eski kareden kalan iz, 255 seviyelik ölçekte yaklaşık 3,4’ten 0,04’ün altına indi. Renk örneklerindeki ortalama ton hatası 11,76°’den 7,82°’ye geriledi.
- 72 sentetik yüzeyde parlak çizgi, gerçek yansıma, aydınlatma değişimi ve alfa kontrolleri geçti. Önceki sekiz kask örneği de geçti.

Bu ölçümler işlemci testleri ve Windows’un yazılımsal grafik işlemcisi WARP ile elde edildi. 2.1.11’in fiziksel ekran kartındaki kare süreleri, giriş gecikmesi ve oyun içi görüntü kalitesi ölçülmedi.


## Dosya doğrulaması

416249824 bayt · SHA-256 `533547a2b967251f7005292162ab3c52fb5368608357e2a07c6b23758b468f34`

[Kaynak kodu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/a2fa180418eae5878f8be6e240159ff23c08016c) · [Derleme ve testler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49900232399) · [Yayın denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49905600329)


---

## Lemmylevni 2.1.10

[Kaynak dalı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.1.10) · [Rapor](2.1.10/oyun-analizi/README.md)

**[Lemmylevni-2.1.10-Tam-Kurulum.zip](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.10/Lemmylevni-2.1.10-Tam-Kurulum.zip)**

Tek ZIP ile ilk kurulum ve güncelleme yapılabilir. İki Mochizuki modeli dahildir. Mochizuki NR ve XeFG için NVIDIA dosyası gerekmez.

> Çevrim içi veya hile korumalı oyunlarda kullanmayın.

## 2.1.10’da neler değişti?

- **NR ve bellek.** Sahne ve yükseltici değişimlerinde ekran kartının hâlâ kullandığı kaynaklar korunuyor. Deneysel süreklilik koruması, uyumlu DX12 geçişlerinde hazırlık süresini oyun karesinin süresinden ayrı değerlendiriyor. İlk kurulumda kapalı.
- **XeFG.** Geçersiz bir çarpan isteği reddedildiğinde son geçerli çarpan korunuyor. Aynı istek en erken bir saniye sonra tekrarlanıyor. XeFG kare üretimini durduran bir hata bildirirse yeni görüntü zinciri kurulana kadar yalnızca oyunun çizdiği kareler gösteriliyor.
- **30 FPS ×2.** Gecikme, FPS sınırı, VSync, kuyruk ve çarpan ayarları değişmedi. XeFG bağlantısında eksik veya geç gelen kare işaretleri için ek kontroller var.
- **Parlak kenarlar.** “Kenar halelerini azalt” seçeneği, kask ve diğer nesnelerin çevresinde NR’nin eklediği parlak çizgileri hedefliyor. Görüntünün kendi yansımalarını, ince çizgileri ve arayüzü korumaya çalışıyor.
- **Gölgelendiriciler.** Modun görüntü korumasında kullandığı beş gölgelendirici artık önceden derleniyor. Oyunun gölgelendiricileri için ASD bu pakete dahil değil.
- **Foveation.** Uyumlu 8 bit oyunlarda bellek ve ayrı derleme kuyruğu yeterliyse yeni ayar hazırlanırken mevcut NR ağı güncel kareleri işlemeyi sürdürüyor.
- **Eski oyunlar.** 32 bit köprü, pencere boyutu veya görüntü biçimi değiştiğinde uyumsuz kareleri kopyalamıyor. Siyah seviyesi ve renk koruması iyileştirildi.
- **Kurulum ve menü.** Yarım kalan güncellemelerin geri alınması ve dosya denetimleri güçlendirildi. Kilitli dosya yüzünden kaldırma yarıda kalırsa tekrar denenebiliyor. Menüde kalan İngilizce açıklamalar Türkçeye çevrildi.

## Kurulum

1. Oyunu kapatın. ZIP’in tamamını oyun klasörü dışında boş bir klasöre çıkarın.
2. **KUR.bat** dosyasını açıp **1 · Kur / güncelle** seçeneğini kullanın.
3. Oyunun EXE dosyasının bulunduğu klasörü seçin. Oyun içinde **Insert** ile menüyü açın.

Eksik veya bozuk modelleri onarmak ve modu kaldırmak için aynı **KUR.bat** dosyasını kullanın. [Kurulum ve ayarlar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.1.10/lemmylevni/OKU.md)

## Test kapsamı

Windows’ta 32 ve 64 bit kurulum, 2.1.9’dan güncelleme, model onarımı ve kaldırma dahil 142 kontrol geçti. Güncelleme ve onarım sonrasında ayar dosyası bayt bayt aynı kaldı. Görüntü ve hareket testlerinde Windows’un yazılımsal grafik işlemcisi WARP kullanıldı.

Sekiz sentetik kask örneğinin tamamında kenardaki fazla parlaklık azaldı. İnce çizgi ve arayüz testleri geçti. Bu testlerde Cronos’tan alınmış görüntü kullanılmadı.

2.1.10’un fiziksel kartta oyun performansı, giriş gecikmesi ve görüntü kalitesi ölçülmedi. NR sürekliliği her sahne geçişinde devreye girmeyebilir. Hale koruması isteğe bağlıdır. Yükseltmesiz 8 bit SDR görüntü için tasarlanmıştır.


## Dosya doğrulaması

416241478 bayt · SHA-256 `af331e7d1d90402a0409f087f3c16e36e6d63186b7f8817b74aa06d70f32291f`

[Kaynak kodu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/637b9f0336e16de3ee396d0020b5d48096d554e8) · [Derleme ve testler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49769545308) · [Yayın denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49775457319)

