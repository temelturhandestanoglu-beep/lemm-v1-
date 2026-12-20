# Lemmylevni 2.1.17 · Kaynak ve doğrulama

## Birleştirilmiş aday

İlk 2.1.17 adayı `4b70075` üzerine eklendi. Bu dal bir yayımlama veya etiket oluşturmaz. Aşağıdaki ilk çalışmanın kayıtları tarihsel karşılaştırmadır.

- [Hızlı 2 Geçiş kararı](hizli-gecis.md) ve [iki sentetik işlevle beş yöntemin karşılaştırması](../../tests/fast217.md)
- [Vulkan ön hazırlığı, canlı geçiş ve bellek kullanımı](vulkan-opt.md), [DX9 aktarım sırası](dx9-opt.md) ve [NR ile XeFG ölçümü](olcum.md)
- [Hızlı modda süreklilik](il-cont.md), [SDR parlaklık, renk ve hareket](renk-opt.md), [FSR 4 sağlayıcıları](fsr-opt.md)
- [Tek hızlı seçenek ve çalışma durumunun menüde gösterimi](../../tests/lemmylevni2/nr_menu218.py), [eski profillerin korunması](../../tests/lemmylevni2/fast_controls217.py)

## İlk adayın kayıtları

Karşılaştırma için kullanılan sürüm [2.1.16](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/1a44bfe290282808d79ccdfa20b86d04b3a36e81). Çalışma dalı `work/lemmylevni-2.1.17`. Süreklilik genişletmesinden önce otomatik ayarlarla sınanan kod [f0040f3cf](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/f0040f3cfc53451345880d9159d83d144b4e5de6). [Dosya karşılaştırması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/1a44bfe290282808d79ccdfa20b86d04b3a36e81...f0040f3cfc53451345880d9159d83d144b4e5de6). Bu ara doğrulama için paket oluşturulmadı. Son sürümün iş akışı 2.1.16 üzerinden tam kurulum ve yükseltme denetimlerini de içeriyor.

**Karar.** 2.1.16 oyun referansı olarak kalıyor. Adayı fiziksel RX 9070 XT üzerinde çalıştırmadık. Gerçek FPS, düğmeden ekrana gecikme, oyun içi HDR parlaklığı ve UE5 kaynaklı takılma oranındaki değişim bilinmiyor. Bu sayfadaki sonuçlar kaynak, benzetim, yazılımsal grafik aygıtı ve eski günlük kontrollerinden geliyor.

## Neler değişti?

| Öncelik | Değişiklik | Olası fayda ve sınır |
|---|---|---|
| P0 | [Uzun kare kaydı](../../OptiScaler/dlssnr/Hitch217.h) | 50 ms’yi aşan kayıtlı kare aralıklarının başını ve sonunu ayrı izler. Her akışın ilk 30 saniyesini etiketler. Kayıp sayacı var. Ekrandaki son sunum süresini ölçmez. |
| P0 | [NR tamponlarının yeniden kullanımı ve VRAM bütçesi](bellek.md) | Tekrarlanan uygun 10/26 biçim çiftlerinde yeniden oluşturma azalabilir. Büyük setler için ek bellek gerekir. |
| P0 | [Dinamik çözünürlük ve önceden derlenmiş sabitleyici](drs.md) | Etkin alan küçülürken yeterli kapasitedeki geçmiş korunur. İçeriğin geçerliliği ayrıca sıfırlanır. Boş geçmişte gereksiz hareket ve derinlik örnekleri atlanır. |
| P0 | [Görüntü koruma işlem hatlarının ön hazırlığı](hazirlik.md) | İlk kullanımda hazır kök imza ve PSO nesnelerini alır. Geç kalan işlemleri ön planda beklemez. |
| P0 | [NR sürekliliği ve geçersiz girdiler](girdiler.md) | Hatalı hareket verisinde yalnız o karede uzamsal NR kullanılır. Hatalı renk alanında oyun karesi korunur. |
| P0 | [Ayar ve zamanlama denetimi](../../tests/lemmylevni2/baseline217.py) | 107 dosya 2.1.16 ile karşılaştırılıyor. NR sürekliliğinin varsayılan değeri, açıklaması, üç kurucu sürüm yazısı ve iki DX9 dosyasındaki incelenmiş değişiklikler ayrı ayrı doğrulanır. Önceki 142 dosyalık FG denetimi de geçti. Bu kümeler kesişiyor. |
| P1 | [Present bekleme yolu](../../OptiScaler/dlssnr/amd/PresentExperimental.h) | GPU tamamlamışsa bekleme kurulmaz. Başarıyla tüketilen olay yeniden kullanılır. Tamamlanmamış gerçek iş için mevcut bekleme ve süre sınırı korunur. |
| P1 | Arka plan işlerinin sınırlanması | Modül başına en fazla bir düşük öncelikli hazırlık işi, 64 ms sonra yeni adım yok. Sürücünün başlatılmış bir çağrısı daha uzun sürebilir. |
| P1 | [HDR, hareket vektörleri ve kuyruk geçişleri](girdiler.md) | Eski kuyrukta yapılan yazmanın yeni kuyruğun erken sinyaliyle tamamlanmış sayılması engellendi. Sadece çizim alanı değiştiğinde pozlamanın gereksiz silinmesi de düzeltildi. |
| P1 | Uzun oturum ve [yerel geçmiş](gecmis.md) | Bütçe daralınca yedek tahliye edilir. Oturum özetleri istenirse yerel SQLite veritabanında saklanır. |
| P2 | [DX12 kaynak oluşturma ve PSO araştırması](oyun-kaynaklari.md) | Var olan iki kaynak oluşturma yolunun süreleri ve ETW kayıtlarındaki başlangıç/bitiş çiftleri uzun karelerle eşleştirilebilir. Oyunun koduna veya shader önbelleğine müdahale edilmez. |

## Varsayılanlar ve geri dönüş

- **Genişletilmiş VRAM yönetimi otomatik.** Tek yedek için 200 MiB sınırı yalnız bütçe, tekrar ve GPU tamamlanma koşulları uygunsa 256 MiB'a çıkar. Bellek önceden ayrılmaz. `LEMMY_217_ADAPTIVE_VRAM=0` önceki 200 MiB sınırına döner.
- **Arka planda PSO hazırlığı Windows'ta varsayılan açık.** Yalnız seçili görüntü korumalarının işlem hatları hazırlanır. `LEMMY_GUARD_WARMUP=0` ile kapatılır. Wine ve Proton'da hazırlık atlanır. Oyun shader'larının kurulumda derlenmesi, ASD ve Frame Warp kapsam dışıdır.
- Otomatik çalışma için ortam değişkeni tanımlamak gerekmez. `1` de otomatik davranışı seçer. Farklı bir değer ilgili genişletmeyi kapatır. Değişiklikler için oyunu yeniden başlatın.
- Ayrıntılı ölçüm varsayılan olarak kapalıdır. `LEMMY_217_TRACE=1` ile açılabilir. Günlük yazımı süreyi etkileyebilir. Geçmiş aracı ayrı ve isteğe bağlıdır. Otomatik ayar değişikliği yapmaz.
- NR süreklilik koruması yeni kurulumda ve ayar eksikse otomatik. Kurulu profillerde kayıtlı `MochizukiContinuity=false` kapalı kalır. Menüden koruma açılıp ayarlar kaydedilebilir.
- Bellek ve girdi güvenliği düzeltmeleri, olay nesnesi kullanımı ve mevcut sabitleyicinin iç iyileştirmeleri koddadır. Sabitleyici kendiliğinden açılmaz. 2.1.16'yı bütünüyle geri almak için sabit kaynak referansı korunuyor. Gecikme politikası, XeFG çarpanı, VSync, kare sınırı, DX9 köprüsü ve kurucu ayarları değiştirilmedi.

## Ölçümlerin yorumu

- 74 geçişli Cronos zaman dizisinin gerçek boyutlarıyla yapılan benzetimde iki sürüm de 2 set kullandı. Geniş bütçe deneyinde 1440p giriş ve 4K hareket için 38 → 2, 4K renk kapasitesi de kullanıldığında 75 → 3 set görüldü. Doğal 4K girişte iki durumda da 75 set gerekti. Bunlar tahsis adetleri. FPS yüzdesine çevrilemez.
- Sabitleyici açık 600 karelik denemede doku oluşturma 401 → 3, görünüm yazma 4.200 → 2.424. Büyük doku çifti küçülen alanda bir süre daha tutulabilir.
- İlk adayda sık çözünürlük değişimi geçerli HDR örneklerini 473'ten 0'a düşürüyordu. Düzeltme ve referans 480 karenin 473'ünde aynı geçerli örneği verdi. İlk yedi karede veri beklenir. Sahne kesimi veya belirsiz kaynak durumunda eski pozlama silinir.
- Yeni günlükte başlangıç ve bitiş zamanları, CPU maliyeti, önceden toplanmış GPU süresi ve XeFG gönderim farkı ayrı alanlardadır. İç içe CPU süreleri toplanmaz. Son 16 kayıt geri dönüş için tamponda kalabilir. 128 kayıtlık kuyruk dolarsa yeni olay sayılır ve atılır. Ani kapanışta son satırlar eksik olabilir.
- Dört 2.1.16 kaydı tekrar okundu. Cronos'un XeFG girişinde ilk pencere sonrasında beş uzun aralık vardı. Bu kayıtlar 2.1.17 için FPS karşılaştırması veya motor içi neden tespiti sağlamıyor.

## Otomatik ayarların doğrulanması

[Çalışma 50544520262](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50544520262) otomatik VRAM yönetimi ve PSO hazırlığıyla geçti. Yedi iş başarılı. Üç paket ve bağımlılık işi atlandı. GitHub'a yüklenen derleme çıktısı yok. Ürün kodunda yalnız [VRAM tercihi](../../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp) ve [PSO hazırlığının etkinleşme koşulu](../../OptiScaler/dlssnr/amd/WarmWork217.h) değişti. Gecikme, kuyruk ve görüntü kalitesi ayarları aynı kaldı.

- [Kaynak ve süreklilik testleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50544520262/job/155959585481) ile [2.1.17 otomatik kullanım testleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50544520262/job/155959585198) geçti. Yerelde 52 mevcut grup ve 9 adet 2.1.17 grubu geçti. Önceki adayda iki özelliğin otomatik açılması için yazılan denetimler beklendiği üzere başarısız oldu. ASan ve UBSan kullanılan yerel testlerde ortamın ptrace kısıtı nedeniyle LeakSanitizer kapalıydı. GitHub koşusunda bu yerel ayar kullanılmadı.
- [Windows derlemesi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50544520262/job/155959585583), [D3D12 olayları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50544520262/job/155959585387) ve [hareket ve hazırlık](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50544520262/job/155959585433) geçti. WARP üzerinde açıkça kapatılmış hazırlık ile varsayılan otomatik durum karşılaştırıldı. Beş planda 50 FP16 görüntü ve 20 HUD maskesi bit düzeyinde aynı kaldı. Hazır kök imza ve PSO nesnelerinin gerçekten devralındığı denetlendi. 96 karelik sabitleyici karşılaştırması da geçti.
- [1440p](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50544520262/job/155959585444) ve [4K](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50544520262/job/155959585419) işlerinde 8 ve 10 bit renk, ince ayrıntı ve sahne geçişleri sınandı. Yerel RGB8 kimlik denemesinde 15.219.142 pikselde fark yoktu. HDR benzetiminde dört karede bir boyut değişirken 2.1.16 ve aday ilk yedi kareden sonra 473/480 geçerli örnek verdi.
- [Yeni geri alma denemesinde](../../tests/lemmylevni2/restore217.py) 200 MiB üzerindeki iki renk biçimi arasında 8.000 geri kullanım sınandı. Bunların 2.000'inde geç yürütülen iptal edilmiş listenin yeni tamponu değiştiremediği doğrulandı. Bu sayaçlı benzetimde tek piksel, kopyalama sırası ve kaynak sahibini denetliyor. Görüntü karşılaştırmaları WARP testlerine ait.
- 256 MiB boyutundaki yedek, diğer şartlar da sağlandığında kabul edildi. Sınır 16 KiB aşıldığında veya gerekli boş alan bir bayt eksik olduğunda reddedildi. Yerel karma yük denemesinde 1.024 oturumda 2.097.152 geçiş çalıştırıldı. Tohum `0x21217256`. 484.141 yedek kaydı, 187.905 geri kullanım, 188.461 bütçe nedeniyle iptal edilen geri kullanım ve 107.522 süre aşımı gözlendi. Bu sayılar farklı aşamaları ölçüyor.
- Önceki uzun testler yeniden çalıştırıldı. 10 milyon rastgele geçiş, 6 milyon değişken çözünürlüklü kare, 480 bin HDR adımı, 10 milyon bekleme ve 4.096 eşzamanlı PSO devir denemesi geçti. Hızlandırılmış 30 günlük bellek senaryosunda 2.592.000 geçişte 720 kez bütçe daraltıldı ve 720 tahliye gözlendi. Bunlar fiziksel kartta geçen süreyi veya FPS artışını ölçmüyor.

[Ayrı clang-format denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50544520337) 2.1.16 ile aynı 62 dosyada, dosya başına aynı sayıda, toplam 19.823 bildirimle başarısız. Yeni C++ satırları ek biçim uyarısı üretmedi.

### NR sürekliliği

[Köprü](../../OptiScaler/dlssnr/amd/AmdBridge.cpp) doğal DX12 yolunda, yükseltme öncesi otomatik dinamik çözünürlük ile çalışan zamansal NR için [geçişleri](../../OptiScaler/dlssnr/backend/Continuity.h) değerlendirir. Ekrana eski görüntüyü koymaz. Hazır ağla o anki kareyi işler. XeFG çarpanına, sunum zamanına ve oyun içi gecikme ayarlarına müdahale etmez.

| Denetim | Kabul koşulu |
|---|---|
| Çizim alanı | Genişlik veya yükseklik önceki değerin 2/3 ile %97 aralığına inebilir. İki eksen birden küçülürse alan en az 2/3 kalmalı, her iki eksen en az %3 küçülmeli ve ölçekler en fazla bir yüzde puan ayrılmalı. Büyütme ve oynak boyutlar korunmaya alınmaz. Kalıcı iki eksenli küçülmede 30 saniye sonra normal DRS yeniden karar verir. |
| Hareket vektörleri | Düşük çözünürlük bayrağı veya açıkça bildirilen etkin ekran boyutu gerekir. FFX etkin çıkış boyutunu bildirirse iki eksen birlikte doğrulanır. Kaynak ve hareket dokuları kendi sınırları içinde okunur. Ayrı hareket alanı, renk alanıyla aynı oranlarda küçülüyorsa özgün örnekler korunur. Farklı oranlar için yalnız mevcut DRS dönüşümü veya uyumlu merkez ağırlıklı dönüşüm kullanılabilir. |
| Frame Reuse | Yalnız ileri yönlü 1 ve 2 modları, uygun geçiş sayısı ve zaten çalışan eşleşen aşama. Bölünmüş mod tek ağ geçişi ister. Birleştirilmiş adayda iki yuvalı Interleaved için ayrı [süreklilik koşulları](il-cont.md) geçerlidir. Gecikmeli modlar uygun değil. Kırpma, kılavuz veya boyut değişiminde geçmiş sıfırlanır. Bölünmüş modda bekleyen parçaları bitirip yeni tam referansı hesaplamak geçiş karesindeki yükü artırabilir. |
| Bellek | Önceki iş kuyruğa teslim edilmiş, NR sonucu güncel kareyle eşleşmiş, ağ ve tamponlar hazır olmalı. Yedek için iki GPU zaman çizelgesinde de tamamlanma gerekir. Bütçenin %90 eşiğine en az 64 MiB mesafe aranır. Gerekirse sadece emekli yedek bırakılır ve bütçe tekrar okunur. Hazırlık öncesi belirli bir uygunluk reddinde aynı kare normal yolda bir defa denenir. |
| Otomatik seçim | Geçerli zaman örnekleri, son NR çıktısı ve kararlı kare aralıkları gerekir. Uygun olmayan ayarlar kendiliğinden değiştirilmez. Yük artışında koruma bırakılabilir. |

Yerelde [köprü deneyi](../../tests/lemmylevni2/bridge217.py) 3.200 ayar birleşimiyle çalıştı. [Frame Reuse deneyi](../../tests/lemmylevni2/reuse217.py) yedi dönem ve iki ileri yönde 28.672 kayıt kullandı. [Tampon sınırları](../../tests/lemmylevni2/keep217.py) bir milyon örnekle, [profil testi](../../tests/lemmylevni2/auto_cont217.py) 384 okuma ve kaydetme turuyla sınandı. Bunlar üretim kodunun belirli parçalarını deniyor. Gerçek kartta görüntü eşitliği veya kazanç ölçümü yok.

2.1.16 Cronos kaydında seçenek açıktı ve korumaya giriş kaydı yoktu. Aynı oturumdaki 75 tampon kaydında renk alanı 1708×960, hareket tahsisi 2560×1440 idi. 74 biçim değişimi dikey kırpma değildir. Cronos ve Black Flag profillerinde parlak kenar koruması açıktı. Dolayısıyla Windows'ta aynı ayarlarla ön hazırlığın yapabileceği iş var. Bu eski kayıtlar yeni sürümün kazancını ölçmüyor.

Sabit 30 kaynak FPS ile 600 uygun geçişin tamamı geçti. 60'tan 30'a ani düşen ayrı 600 geçişte ilk kare korumaya alınmadı. 32 kararlı kaynak aralığından sonra yeni uygun geçiş kabul edildi. 30×2 kullanımında belirleyici olan oyunun ürettiği 30 kaynak karedir.

## Otomatik ayarlardan önceki test kaydı

Yerelde 52 mevcut test grubu ile sekiz yeni grup geçti. Mevcut grupların içindeki kaynak denetimi 32/32. Ayrıca dört eski oyun oturumunu okuyan kontrol ve CPU renk denemesi çalıştı. 1×1 ile 3840×2160 arasında toplam 15.219.142 pikselde referans ile NR aynı olduğunda RGB8 kimlik denemesi sıfır kod farkı verdi. Adres ve tanımsız davranış denetimlerini kullanan yerel C++ deneylerinde ortamın ptrace kısıtı nedeniyle LeakSanitizer kapalıydı. GitHub işlerinde bu yerel istisna kullanılmadı.

Ek yük denemelerinde aynı testlerdeki döngü sayıları geçici olarak artırıldı. Ürün kodu sabit kaldı. Uzun denemeler CI'ın standart tekrar sayılarından ayrıdır.

| Test | Yük | Sonuç |
|---|---:|---|
| [Tampon değişimleri](../../tests/lemmylevni2/cronos216.py) | 5.000 oturum × 2.000 geçiş, tohum `0x531217AB` | 3.664.138 isabet, 6.335.862 normal yola dönüş. Ömür ve ayırma kontrolleri geçti. |
| [VRAM bütçesi](../../tests/lemmylevni2/budget217.py) | 720 saatlik yapay zaman, saatte 3.600 geçiş | 2.591.280 isabet, 720 baskı tahliyesi, son yedek 0 bayt. |
| [Dinamik çözünürlük](../../tests/lemmylevni2/drs217.py) | 6.000.000 kare | 3 doku oluşturuldu. 24.000.024 görünüm yazımı. |
| [Olay nesnesi](../../tests/lemmylevni2/nr_fence.py) | 10.000.000 bekleme | Başarı dizisinde bir nesne oluşturuldu. Zaman aşımı ve erken uyanma denetimleri geçti. |
| [Girdi ve HDR](../../tests/lemmylevni2/input217.py) | 480.000 pozlama adımı | Dört karede bir boyut değişirken ilk yedi kare sonrasında örnek kaybı olmadı. |
| [Hazırlık](../../tests/lemmylevni2/warm217.py) | 4.096 eşzamanlı devir | Hata, erken kapanış ve bekletilen sürücü çağrısı senaryoları geçti. |
| [Kare](../../tests/lemmylevni2/hitch217.py) ve [kaynak](../../tests/lemmylevni2/creation217.py) sayaçları | Her birine 10.000.000 eşzamanlı giriş denemesi | Kilit yarışı, taşma ve kayıp kontrolleri geçti. Bu sayı toplanan örnek adedi değildir. |

[İlk koşuda](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50539606441) Windows kılavuz testi `ResetSize` ile birlikte yeni olay temizleme yardımcısını almıyordu. Derleyici `C3861` verdi. Test şimdi üretimdeki `ClearCompletion` işlevini de alıyor. Piksel kıyasları ve başarı ölçütleri korunuyor.

[Son koşu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50540268427) · Yedi iş geçti. Üç paket veya bağımlılık üretim işi atlandı. Yüklenmiş çıktı sayısı sıfır.

- [Linux temel testleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50540268427/job/155949639905) ve [2.1.17 kaynak testleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50540268427/job/155949640172) geçti.
- [Windows x64, 32 bit köprü ve Mochizuki](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50540268427/job/155949640101) derlendi.
- [Windows olay ve kaynak denemesi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50540268427/job/155949640197) gerçek Win32 olayları ve WARP ile 4.096 bekleyen ve 4.096 önceden tamamlanmış GPU işini sınadı. İlk dizide tek nesne kullanıldı. İki geç sinyal sonraki beklemeye taşınmadı. Tüm olay tutamaçları kapatıldı. 32 doğrudan kaynak, 32 yığına yerleştirilen kaynak ve 32 hesaplama PSO'su oluşturuldu.
- [Hareket ve DRS](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50540268427/job/155949640204) için 96 karede, 51 etkin sabitleme dahil, FP16 çıkışları 2.1.16 ile aynı. Yeni gömülü programın baytları çalışma anında derlenen programla aynı. Hazırlık açık ve kapalı olduğunda 50 FP16 çıktı ve 20 HUD maskesi birebir eşleşti.
- [1440p](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50540268427/job/155949640265) ve [2160p](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50540268427/job/155949640334) renk işlerinde 8 ve 10 bit senaryoları, ince ayrıntı, karanlık dokular, HUD ve sahne geçişleri sınandı. WARP bir yazılımsal D3D12 aygıtıdır.

[Ayrı kod biçimlendirme denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50540268369) başarısız. [2.1.16 karşılaştırması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50538544801) ile aynı 62 dosyada dosya başına aynı sayıda, toplam 19.823 biçim bildirimi var. Yerel clang-format 22 ile değişen C++ satırları karşılaştırıldığında ek bildirim bulunmadı. Kilitli dosyalara biçim değişikliği uygulanmadı.

## Gerçek oyun kabulü

Aynı sürücüde ve aynı rota, çözünürlük, model, kare üretimi ve gecikme ayarlarıyla iki sürümü dönüşümlü karşılaştırmak gerekir. İlk geçiş ve tekrar geçişlerini, başlangıç penceresini ve sürekli oyunu ayrı değerlendirin. Uzun karelerin dakika başına sayısı, kaynak kare p95/p99, NR GPU süresi, tepe VRAM, görüntü kesintisi ve HDR geçişleri birlikte izlenmeli. Son sunum aralıkları için ayrı ekran sunumu kaydı gerekir. Geçici görüntü kusuru, kararsızlık veya ölçülmüş gecikme artışı bulunan deney varsayılan yapılmamalı. Donanım doğrulaması henüz yapılmadı.

## Kaynak kayıtları

- [73280da67](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/73280da67d4189565f320a197626cd30a609d25e) · Kare aralıklarını, kaynak oluşturma sürelerini ve yerel oyun geçmişini izle
- [8a39a044a](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/8a39a044ac3983f544510cedadbb3301c15a1b86) · Dinamik çözünürlükte bellek ve olayları yeniden kullan, koruma işini önceden hazırla
- [ff2f2d4a1](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/ff2f2d4a1a632d2a0610547e0f5638e0c5e2e602) · Hareket ve renk girdilerini doğrula, HDR okumasını GPU tamamlanmasına bağla
- [c2e4d5e20](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/c2e4d5e20865d030f07477b2fe509ea52b2b6895) · 2.1.16 referansını kilitle ve paketsiz 2.1.17 denetimlerini çalıştır
- [d11032d47](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/d11032d4724de390f5297e92a3afc5c4e456bfc8) · Yalnız çözünürlük değişirken HDR pozlamasını koru ve kuyruk kapanışını güvenli tut
- [d33af9071](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/d33af9071b34702ee6ba7e3baa57ac5bfd4347a0) · Kılavuz sınamasında olay temizliğini çalıştır ve WARP üzerinde geç sinyalleri doğrula
- [806f33ec6](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/806f33ec6b8ab9f4d3b4a81ec5732327b44ab448) · Otomatik VRAM yönetimi ve büyük tamponları geri alma denemesi.
- [f0040f3cf](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/f0040f3cfc53451345880d9159d83d144b4e5de6) · Çalışan korumaların arka planda hazırlanması ve kapalı referansla kıyaslanması.
