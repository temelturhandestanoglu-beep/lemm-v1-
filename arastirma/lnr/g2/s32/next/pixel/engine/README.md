# Piksel motoru ve gerçek oyun denemeleri

Bu dizin yalnız araştırma istemcisinin kodunu ve anonim sayılarını içerir. GNU/Linux denemesinde Neverball 1.6.0'ın 284c53808bd5fc29bc31f4adc6a55583f58d693f revizyonu, ayrı SDL2 profili ve çevrimdışı özel Xvfb kullanıldı. Masaüstü, kişisel oyun, ağ hizmeti ve ses kullanılmadı. Mesa llvmpipe 25.0.7, OpenGL 4.5 uyumluluk bağlamını CPU üzerinde yürüttü. Oyun görüntüleri, ses, SDK, çalıştırılabilir dosyalar ve ham izler bu dizine alınmaz.

## Tek aday ve tek geçiş

`native_pixel.sources(model, label)` ağı yeniden yükler, tam bayt eşitliğiyle tekrar kodlar, C++ ve GLSL üretir. Oyun açılışında dosya uzunluğu, her bayt, LNG3 kimliği, sürüm, genişlik, adet, biçim, FNV-1a, sonluluk ve mutlak üst sınır denetlenir. Uyuşmazlıkta pencere başlığı ve günlük hata verir, uygulama kapalı kalır. SHA-256 etiketi tek başına yetmez. Derlemede aynı bayt dizisi ayrıca istemci içine sabitlenir.

Başlık 48 bayt, küçük uçlu `<4s11I`. LNG3, sürüm, genişlik, FP32 sayısı, yük sağlama değeri ve `1,709,1,0,32,3,3`. Her doğrusal katmanda önce satır-major [çıkış,giriş] ağırlıklar, sonra bias gelir. V15'te 1.277'şer sayıdan iki uzmanı sırasıyla 24→12 ve 12→1 seçici takip eder, toplam 2.867. V16 küresel karşılaştırma denetimi oyuna aktarılmaz. V17–21'de `w` genişliği 12, 16, 24 veya 32'dir. Katman başlangıçları FP32 biriminde 0, 25w, w²+26w, w²+38w+12. Son iki katsayı gölge düzeltmesidir. V20 ve w=24 için toplam 1.502 sayı. V18 doğrudan düzeltme, V19/21 üç ayrı karar, V20/21 serbest ek düzeltme kullanır.

Oyun beyaz nokta ve ton eşlemesini değiştirmeden HUD öncesi sRGB8 kodlarını aynı karede doğrusal Rec.709 RGB'ye çözer. FP32 özellikler, yerel karar ve düzeltme tek GLSL geçişinde hesaplanır. Düzeltilen renk [0,1] aralığına kırpılır ve sRGB8 kodlanır. Alfa X'ten korunur. Geçmiş, hareket birikimi, üretilen kare ve öğretmen yoktur. Normal oyunda bir RGBA8 dünya kopyası ve ekrana bir çizim bulunur. 2560×1440 boyutunda yalnız bu kopya 14,0625 MiB tutar. Bu değer fiziksel VRAM ölçümü değildir. Boyut sabitken yeni ara tensör veya CPU okuması yoktur. Açılışta shader derleme ve bir ısınma çizimi vardır.

`cpu MODEL W H [normal|layers|zero|one|mean|shuffle|off]` her kare için yukarıdan aşağı, satır-major H×W×3 doğrusal RGB FP32 küçük uçlu stdin girişi alır. Varsayılan stdout aynı biçimdedir. V17 ve sonrasında center, near, far, nosupport, noshadow, nores seçenekleri vardır. layers sırası özellikler, doğrudan kol, diğer kol, kırpılmamış karar, karar, düzeltme, kırpılmamış çıktı, son çıktı ve V17 sonrasında ek düzeltmedir. Kanal sayıları V15 için 27/3/3/1/1/3/3/3, diğerleri için 27/3/3/3/3/3/3/3/3. Başlangıç 0'dır. Tek kanallı karar son biçimde üçe yayılarak gözlenir.

## Tekrarlama

Komutlar g2 kökünden mevcut araştırma Python ortamı, önceden doğrulanmış salt okunur oyun SDK'sı ve yeni, boş çıktı adları ile çalışır. Derleme için PyTorch ve C++17 gerekir. Yüklü oyunun kendi çalışması öğretmen, Python ya da PyTorch kullanmaz. Uygulama komutu kullanıcı adına pencere açar, diğer oyun tanıları yalıtılmış ekran ister.

```sh
export PYTHONPATH="$PWD/s32/next/pixel:$PWD/s32/next:$PWD/s32:$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
PY=../.work/fresh/bin/python3
M=s32/next/pixel/models/p07m.lnr
W=.work/pixel/engine/.tmp
mkdir -p "$W"
"$PY" -B -m engine.play_pixel install p07m
"$PY" -B -m engine.play_pixel verify p07m
"$PY" -B -m engine.play_pixel diagnose p07m --level easy
"$PY" -B -m engine.play_pixel play p07m --height 1440 --level easy
"$PY" -B -m engine.play_pixel rollback p07m
"$PY" -B -m engine.parity_pixel "$M" p07m "$W/parity.json"
"$PY" -B -m engine.lifecycle "$M" p07m "$W/cycle"
"$PY" -B -m engine.windows "$M" p07m "$W/new-win.zip" >"$W/new-zip.json"
"$PY" -B -m unittest engine.test_engine engine.test_monitor audit.test_audit
```

Doğrulamada seçilen klasör `engine.runner.install` dönüşüdür. Aynı kaynaklar tekrar kurulduğunda bu yol değişmez. `python -m engine.high_pixel KURULUM YENI_CIKTI` aynı ağırlık, filtre, CPU ve değiştirilmiş ölçüm kancasıyla yüksek çözünürlük testini yürütür. Ham yüksek çözünürlük örnekleri Linux memfd'de kalır. Özel Xvfb gerektirir. Tanıda ekran paylaşımı yoktur.

## Ölçülen ve eksik kalanlar

* P01, P06 ve P07m için dört farklı sentetik gerilim karesinde CPU, PyTorch ve Mesa GLSL ara tensörleri ikili karşılaştırıldı. Katmanlar arasındaki en yüksek p99 2,3842×10⁻⁷, en büyük mutlak hata 9,5368×10⁻⁷, dış kenarda 4,7684×10⁻⁷. RGB8 tepe 0. Gözlem çıktısı RGBA32F, ekran yolu ayrı RGBA8. GL alt satırdan okunur ve y yönü ters çevrilir. Sayıların en kötü koordinatları, alfa ve ilk eşik aşımı parite JSON dosyalarındadır. Bağımsız C++ el hesabı üç kararı, taşmayı, gölge desteğinin yokluğunu, biçim ve sonluluk hatalarını sınar.
* Her pikselin gerçek çevresi en çok 30 piksel uzanır. 30 piksel çevre payıyla dört karoyu birleştirmek üç modelde de tam kare ile özdeşti. 33×39 bağımsız kırpmada P01/P06/P07m doğrusal renk farkları sırasıyla 0,543556, 0,103526 ve 0,103317 tepeye çıktı. Kırpma sonrasında komşuluk değiştiği için aynı sonuç varsayılmamalı.
* X, Y ve Z aynı bağlamda dünya, işlenmiş dünya ve HUD bileşimidir. P, yalnız özel pencerenin takas sonrası X11 RGB okumasıdır. P alfa baytı yapay 255'tir. X ve Y alfası ayrıca karşılaştırılır. X=D=B ve çift çizilmiş T=U denemeleri 24, 60 ve 160'ıncı oyun karelerindedir. 1, 2, 3, 7, 24, 41, 53, 60, 160 ve son oyun karesinde tam CPU, çerçeve kenarı, köşe, merkez ve 32 piksel çizgileri denetlenir. F3 ilk kez 7, sonra 41 ve 53'te görünür. Y ve Z'nin eşit kaldığı merkezde 64 piksel şartı uygulanır. Yarı saydam HUD altında Y ile Z farkı hasar sayılmaz. HUD sınıflarına ve hareketli nesnelere ayrı semantik maske uygulanmadı. Ekran ve fiziksel gecikme ölçülmedi.
* P01, P06 ve P07m ilk easy turunda aday başına 168 oyun karesinin 150'si etkin, atlama sıfır, CPU en fazla bir RGB8 kod farklı. En uzun etkin hareket sırasıyla 5,2824, 4,5790 ve 9,6807 saniye. Düşük çözünürlük 320×180. Bu ağır tanının süreleri performans kararı için kullanılamaz. İlk ve yüksek çözünürlüklü günlüklerde Neverball'ın `default` ve `mtrl/default` doku uyarıları görüldü. Seçilen SDK değişmedi.
* İlk seçim karıştırma denemesinde ters sıra C++ ile PyTorch farkını 0,0659'a çıkardı. 391 tohumlu ileri sıralı değişimle düzeltildi. Ortak gövde ilk C++ üretiminde yerel v ad çakışmasıyla derlenmedi. Çıkış dizisi heads oldu. İlk hatalı dosya turunda kesik model güvenli kapandı ama 1 s koşulu nedeniyle son kare kaydı eksik kaldı. 8/9 reddedildi. Aynı yedi olgu 72 oyun karesinde durdurularak tekrarlandı. Her biri dokuz örnekte X=Y ve Z=P RGB sağladı. Modelin kasıtlı sıfırlanması ile sıfır modelin ayrıca derlenip gerçekten uygulanması ayrı deneylerdir.

## Windows ve bağımsız ölçüm

Kullanıcı adımları KULLANIM.md içindedir. `windows.py` ZIP dışa aktarımında eski protokolün bağımsız doğrulayıcısını korur. Yeni planın kuralları, kimlikleri ve paket SHA'sı değiştiğinde eski mühür geçmez. A ve B her boyutta AB / BA / AB sırasındadır. İlk 120 gerçek sunum dışarıda tutulur. Aynı fiziğin tekrarı ayrı kare sayılmaz. Tekrarlanan süre FPS paydasında kalır. Yüzde birlik en yavaş grup yukarı yuvarlanır. Sıfır kayıp denemesi A'ya göre B'de FPS ve 1% low düşüşünü, p99 ve en uzun süre artışını, eşik üstü süre sayısı ve kümelerindeki artışı, doğrudan ölçülmüş girişten ekrana gecikme artışını her çiftte ayrı reddeder. Eşik toleransı 0. Gerçek WGL/DXGI eşleşmesi, AMD kimliği, harici izleyici, VRAM örnekleri ve bağımsız oturum incelemesi olmadan fiziksel kabul ve sıfır kayıp sonucu yoktur. `watch.json` oturum başlamışken bağlayıcı bilgileri verir. Harici ölçüm dosyalarını kendimiz onaylamıyoruz.

P07m arşivi yeni Türkçe ve boşluklu klasörde Zig 0.13.0 ile Linux üzerinde x86_64-windows-gnu olarak çapraz derlenip bağlandı. Çıkan dört PE dosyasının makine türü ve DLL bağımlılıkları sorgulandı. Stok ikilide aday yok, bağlı istemcide model baytları ve aday özeti var. Linux PowerShell 7 yalnız betik ayrıştırma, komut listesi ve kaynak SHA'larını ölçtü. Yeni ikinci klasörde gerçek çapraz PE dosyaları ve Windows başlatıcısının Python fonksiyonlarıyla çevrimdışı yerleştirme, sahiplik, geri alma, tekrar yerleştirme ve bozuk girdiler denendi. Herhangi bir PE çalıştırılmadı. P06 yalnız ön kaynak ZIP denemesidir. Windows PowerShell 5.1, WGL ön tamponu, RX 9070 XT, fiziksel hız, giriş gecikmesi, GPU/kuyruk zamanı, VRAM ve iki uzun oturum ölçülmedi.

Çapraz kontrol için aynı g2 kökünde önce `s32/next/win/cross_check.py` aracına sırasıyla ZIP, sabit Windows uyarlamasına uygun Neverball kaynak ağacı, Linux Zig, Windows SDK, yeni derleme dizini, özel Zig önbelleği ve `--package` ile package.json SHA-256 verilir. `ps_parse.ps1` parametresi açılmış arşivin LNR.ps1 yoludur. Bağımsız ikinci kontrol `python -I -B s32/next/pixel/engine/zip_check.py ZIP DISA_AKTARIM_JSON PS_CIKTISI DERLEME/cross.json YENI_SONUC_JSON` ile yapılır. Yalnız yerelde üretilmiş ve SHA'sı bilinerek doğrulanmış araştırma arşivleri içindir.

## Son yerel tur

P07m için dört yeni süreçte easy → fence → easy → maze kontrolü, ardından çevrimdışı yeniden kurulumdan sonra easy yapıldı. Her turda 168 oyun karesinin 150'si etkin. En uzun etkin bölümler sırasıyla 4,9072, 8,1341, 5,8170, 8,5233 ve 5,3540 saniyedir. Sıfır ağırlıklı ayrı kurulumda da etkin uygulama sayısı 150 ve X=Y. Paylaşılan kurulum kilidi açıkken geri alma reddedildi. Kaldırma sonrasında ayrı özgün oyunda iki farklı ekran çıktısının yalnız özeti saklandı. Bu stok kontrolünde kısa test süreci sonlandırıldı. Araştırma istemcisinin normal turları oyun çıkışıyla tamamlandı. Yeniden kurulum aynı oyun, CPU, ağırlık ve kaynak SHA-256 değerlerini verdi.

Yüksek çözünürlüklü tanıda ilk oyun karesi geçiş beklenmeden başlatıldığında 1440p'de solma 0,998 ve en büyük kanal 1 oldu. Tam sıfır tekrarlanmadı. Devamındaki etkin örnekler aynı fizik adımında kaldı. Bu tur başarısızdır. Geç küçültmede dördüncü oyun karesinde Z 2560×1440, P 320×180 olduğundan fark geçersiz ve null. Beşinci kare tekrar eşleşti. İki olumsuz tur da saklandı.

Ayrı ölçüm kancası geçişi bekledi. Neverball bir saniyelik üst sınırı aşan fizik sürelerini reddettiğinde 12 ms bekleyerek bir sonraki gerçek adımın ilerlemesine fırsat verdi. Kaybolan zamanı oynanışa katmadık. 1080p ile 1440p doğrudan açılışta üçüncü oyun karelerinin tamamı CPU ile karşılaştırıldı. Tepe 1, dört köşe ve merkez 0. Yüksek kontrastlı 11.579 ve 16.711 pikselde tepe sırasıyla 0 ve 1. Diğer etkin örneklerde 30 piksel çevreli 96×96 merkez kontrol edildi. İki ayrı turda 320×180 → hedef → 320×180 → duraklatma → geri dönme → hedef izlendi. İlk dönen kareler 30 ve 23'tü. Hedef boyutların her biri için aynı bağlam korundu. En uzun tanı aralığı çözümlü boyut geçişlerinde sırasıyla 3,211 ve 3,650 saniye düzeyindedir. Gerçek zamanlı kullanım kanıtı yoktur. 1080p ile 1440p arasında doğrudan geçiş, bağlamın kaybolup yeniden kurulması ve işletim sistemi odağının gidip gelmesi ayrıca doğrulanmadı.

P12 için yalnız yeni 320×180 easy tanısı yapıldı. 168 oyun karesinin 150'si etkin, uygulama kaçırma 0, üç F3 geçişi, 776 fizik adımı, kesintisiz en uzun etkin süre 5,7385 saniye, merkezde en az 8.486 görünür piksel ve tam çerçeve RGB8 tepe farkı 1. P07m Windows arşivi ve yüksek çözünürlük kanıtları P12'ye aktarılmaz.

`python -B -m unittest engine.test_evidence` sayısal izden etkin süreleri, çerçeve ve aday bağını, sıfır ağ ve geri alma kontrolünü, boyut uyuşmazlığının reddini, Linux ve Windows'taki ortak filtre ile pin dosyalarının özdeşliğini yeniden sınar. Özel görüntü pikselleri yeniden üretilemediği için yayımlanan sayısal gözlemler bağımsız kabul değildir.
