# Oyun shader arşivlerinden DX12 ve AMD ön hazırlığına

16 Aralık 2026 · [Kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/40554e430e796f5f104b944c05b5f72b5520db3a/asd/engine) · [Windows ve Linux](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49800956056) · [Ölçüm kayıtları](kanit/49800956056-arsiv.txt) · [Araştırma günlüğü](RAPOR.md)

**Arşiv okuma doğrulandı. Gerçek bir oyunda ilk karşılaşma takılmasının ne kadar azaldığını henüz bilmiyoruz.** İki Unreal Engine projesinin dört arşivini iki kez açtık. Her iki okumada aynı sayıları elde ettik. Ayrı bir uygulamada DX12 grafik durumlarını kurduk ve AMD derleyicisinin çıktısını doğruladık. Oyunlardan okunan programları derleyiciye veya sürücüye vermedik. Çalışma `arastirma/asd` dalında. Ürün, dağıtılan kurucu, gecikme, VSync, kuyruk ve kare üretimi ayarları değişmedi.

## 1. Gerçek arşivler

| Sabitlenmiş proje dosyası | Shader haritası | Shader kaydı | Sıkıştırılmış | Gömülü RTS0 |
|---|---:|---:|---:|---:|
| [Plunder Party SM5](https://github.com/University-for-the-Creative-Arts/Team_4_Plunder_Party/blob/09593fa235db81f15bbc295a766f57bc75492a07/Plunder_Party/Saved/Cooked/Windows/Plunder_Party/Content/ShaderArchive-Plunder_Party-PCD3D_SM5-PCD3D_SM5.ushaderbytecode) | 125 | 1.478 | 1.475 | 0 |
| [Plunder Party SM6](https://github.com/University-for-the-Creative-Arts/Team_4_Plunder_Party/blob/09593fa235db81f15bbc295a766f57bc75492a07/Plunder_Party/Saved/Cooked/Windows/Plunder_Party/Content/ShaderArchive-Plunder_Party-PCD3D_SM6-PCD3D_SM6.ushaderbytecode) | 126 | 2.709 | 2.709 | 0 |
| [GenomeTracker SM5](https://github.com/AudreyC888/GenomeTracker/blob/841bdc44c49b2a7b547c20dab13a6a2cbf34b227/Saved/Cooked/Windows/Genome_Tracker/Content/ShaderArchive-Genome_Tracker-PCD3D_SM5-PCD3D_SM5.ushaderbytecode) | 126 | 1.497 | 1.495 | 0 |
| [GenomeTracker SM6](https://github.com/AudreyC888/GenomeTracker/blob/841bdc44c49b2a7b547c20dab13a6a2cbf34b227/Saved/Cooked/Windows/Genome_Tracker/Content/ShaderArchive-Genome_Tracker-PCD3D_SM6-PCD3D_SM6.ushaderbytecode) | 126 | 3.057 | 3.057 | 0 |
| Toplam | 503 | 8.741 | 8.736 | 0 |

[Okuyucu](engine/cooked.py) açık dosya biçimindeki v2 arşivlerini destekliyor. [Mevcut tablo denetimini](engine/ue_inputs.py) kullanıyor. Harita kimliklerini her projenin kendi `ShaderAssetInfo` verisiyle birebir karşılaştırıyor. Kaynak tablolarını ve varsa giriş noktası adlarını okuyup programın başladığı konumu hesaplıyor. Program parçalarının boyutlarını, shader aşamasını, modelini, DXIL veya SM5 kod başlığını ve sondaki ek alanları denetliyor. Her programın SHA-256 özetini ayrı alıyor. Bu denetimler programın çizim sonucunu doğrulamaz. 8.741 sayısı dosyalardaki toplam kayıt sayısıdır. Tekil program veya takılma sayısı olarak yorumlanamaz.

İki proje 213 SM5 ve 122 SM6 kimliğini paylaşıyor. Ortak kimliklerin aşamaları ve program özetleri de eşleşti. Dört yabancı harita denemesi reddedildi. Ayrıca [üç farklı projeden](MOTOR-GECIS.md) 5.863 grafik ve hesaplama kaydını modeline uygun iki arşivle karşılaştırdık. Commandos ve ActionRoguelike için tüm shader referansları bulunan kayıt çıkmadı. **weirdplace2'nin 642 kaydının 48'inde bütün referanslar GenomeTracker arşivinde vardı.** Bu iki proje farklı. Salt kimlik eşleşmesine güvenmek, bu örnekte %7,48 oranında yanıltıcı aday üretiyor.

Arşivlerde gömülü DX12 kök imzası parçası bulunmadı. Aynı oyun derlemesiyle doğrulanan tam grafik kaydı ve güvenilir bağlama profili de yoktu. Dolayısıyla gerçek oyunlar için bu aşamada üretilen PSO sayısı **0**. Arşivdeki shader, motorun kullandığı kök imzasını, giriş düzenini, renk ve derinlik biçimlerini tek başına belirlemiyor. Şifreli paketler, IoStore ve diğer sürümler kapsam dışında.

## 2. Kontrollü kayıtlarla grafik durumlarının oluşturulması

[Üretici](engine/graphic.py) iki özgün vertex ve pixel shader çiftini DXC ile derliyor. Kök imzasını ayırıyor. Programları v2 yapısında paketleyip yeni okuyucudan geçiriyor. Aşama ve program özeti önceden bilinen listeyle uyuşursa [v28 kayıtlarından](ue28.py) ve o sürümün profilinden tam DX12 grafik durumunu kuruyor. WARP ve AMD bu ortak kaynağı kullanıyor. Bu yol ham, kontrollü zarflarla denendi. Sıkıştırılmış gerçek oyun arşivlerinden ürün kurucusuna otomatik aktarım yok.

[Bağımsız C++ referansı](engine/graphic_warp.cpp) her tanımı cihaz oluşturulmadan önce doğruladı. İki renk biçimi, 1× ve 4× örnekleme, iki karıştırma ayarı ve derinlik açık veya kapalı kombinasyonları sınandı. D24 ve D32 profillerinde 32'şer isteğin tamamı hazırlanabildi. Bir pixel shader çıkarılınca 16 hazır durum kaldı, diğer 16 istek uygulamanın normal yolundan karşılandı. **96/96 çizim karşılaştırması ve 393.216 piksel eşleşti.** Altı bozuk veya yanlış profilli girdi reddedildi.

## 3. Kurulum sırasındaki AMD derlemesi

[DXGI denetimi](engine/amd_install_probe.cpp) tek ve uyumlu RX 9070 XT arıyor. Üretici, cihaz, ad, sürücü, adaptör ailesi ve desteklenen ABI aralığı denetleniyor. Uygun hedef bulunamazsa [hazırlama işlevi](engine/amd_install.py) işlem yapmıyor. [Windows deneyinde](engine/amd_install_ci.py) kart kimliği benzetildi. Gerçek Agility SDK 1.621.0 ve AMD 32.0.32029.2010 çevrimdışı derleyicisi `AMD_NAVI48:gfx1201` hedefiyle çalıştı. Dosyalar geçici dizinde tutuldu. Sistem kaydı, fiziksel GPU isabet testi ve dağıtılan kurucuya bağlantı yapılmadı.

İki tam kurulum adayında 32 grafik ve dört hesaplama durumu vardı. Derinlik profili değiştirilince DX12 tarafında 36 durumun 20'si ortak kaldı. AMD derleyicisi ise 36'sında da aynı anahtarları ve değerleri üretti. Bu yüzden tekrarları tam DX12 kayıtları üzerinden ayırıyoruz.

Bağımsız üretici 20 durumun hazır olduğu bir AMD PSDB dosyası oluşturdu. Seçici kurulum bu dosyanın kaynağını, kapsamını ve özetini doğrulayıp kalan 16 durumu derledi. **Bu adımda derlenecek durum sayısı %55,6 azaldı.** İlk 20 durumu üretmenin maliyeti daha önce ödenmişti. İki dosyanın anahtar, tür ve değer özeti kümelerinin birleşimi tam derlemenin 72/72 değerine eşit çıktı. Dosyalar fiziksel olarak birleştirilmedi. Aynı kurulum ikinci kez çağrıldığında yeni derleme yapılmadı.

Saklanan kayıt, derleme sürümüne, araçlara, adaptöre, ABI'ye, sürücüye ve tam durum listesine bağlı. Kaynak kaybolmuş, değişmiş veya bekleyen yazı içeriyorsa hazır kabul edilmiyor. Derleme sırasında kaynak değişirse kısmi çıktı yayımlanmıyor. Bu kontrol laboratuvarın güvendiği üreticiden gelen kaydı kullanır. Üçüncü taraf bir PSDB'nin içindeki durumları dosya adından çıkarmaz.

## 4. Oyun motoruyla aynı işin yapılmasını önleme

[Ortak hazırlık kaydı](engine/ownership.h) her cihaz ve oluşturma dönemi için ayrı tutuluyor. Uygulama aynı durumu hazırladığını veya hazırlayacağını açıkça bildirdiğinde yardımcı geri çekiliyor. [WARP deneyi](engine/ownership_warp.cpp) 0, 7 ve 12 çakışmalı üç senaryoda toplam çağrıyı 55'ten 36'ya indirdi. **19 tekrar önlendi, düşüş %34,5.** İş zamanında bitmezse görüntüyü bekletmeme önceliği var. Zorlanmış geç kalma denemesinde 12 yerine 13 çağrı gerekti. Bildirim vermeyen ticari motorlarda aynı oranda tasarruf gösterilmedi.

## 5. İşlemciye göre hazırlık

[Denetleyici](engine/cpu.h) sistem ile uygulama yükünü [Windows sayaçlarından](engine/cpu_warp.cpp) en az 100 ms arayla okuyor. Sistemin doluluk oranı %50'nin altındaysa en çok 6, %50–69 aralığında 3, %70–84 aralığında 1 iş seçiyor. %85 ve üzerinde ya da süreç tek başına %75'e ulaşınca yeni iş başlatmıyor. Ölçüm eksik veya geçersizse hazırlık duruyor. Artış için iki uygun örnek gerekiyor. Yakın geçmişteki 3–5 yükleme süresinin en kısasının en az %25'ini boş bırakacak şekilde tahmin yapıyor. Başlamış sürücü çağrısını kesmiyor. Bu eşikler deneysel. Kısıtlı işlemci maskesi ve birden çok işlemci grubunda canlı ölçüm kullanılmıyor.

Her çalışmada dört koşul aynı sırayla 144'er kez yürütüldü. Her ziyarette yedi istekten biri uygulamada zaten hazır. Kalan altı istek için koşul başına 864 fırsat var. Tabloda 144 ziyaretin çizim komutlarını gönderene kadarki **toplam süresi** yer alıyor. Son sütun, geçerli sayaç ölçümlerinin bütün ölçümlere oranını gösteriyor.

| WARP işi | Hazırlıksız (ms) | Sabit üst sınır (ms) | Otomatik (ms) | Otomatik hazır | Geçerli ölçüm |
|---|---:|---:|---:|---:|---:|
| [1](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49798839063/job/153425365234) | 553,45 | 449,10 | 466,14 | 642/864 | 7/8 |
| [2](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49799044625/job/153426077317) | 651,96 | 539,76 | 555,72 | 671/864 | 8/9 |
| [3](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49799562890/job/153427867320) | 548,38 | 435,58 | 454,38 | 630/864 | 6/7 |
| [4](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49799817420/job/153428723898) | 524,44 | 430,30 | 449,37 | 624/864 | 6/7 |
| [5](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49800487472/job/153431059123) | 630,33 | 504,41 | 526,89 | 666/864 | 7/8 |
| [6](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49800956056/job/153432684332) | 638,49 | 504,55 | 525,04 | 666/864 | 7/8 |

Her ölçüm için aynı çalışmadaki iki değerin oranını aldık. Aşağıdaki farklar altı oranın ortancasıdır. İşlemci sayacı tüm uygulamanın veya ilgili iş parçacığının harcadığı çevrimleri verir.

| Otomatik hazırlığın etkisi | Hazırlıksız koşula göre | Sabit üst sınıra göre |
|---|---:|---:|
| Gönderime kadar toplam süre | −%16,09 | +%4,19 |
| Deneyin toplam süresi | −%11,69 | +%2,11 |
| Süreç işlemci çevrimleri | −%3,14 | −%0,73 |
| Yardımcı iş parçacığının çalıştığı çevrimler | Yardımcı yok | −%24,30 |
| Arka planda oluşturulan durum sayısı | Hazırlık yok | −%22,70 |

**Düşük yükte sabit hazırlık bu denemelerin altısında da daha hızlıydı.** Otomatik seçim işin bir kısmını ilk kullanıma bıraktı. Canlı çalışmalarda yüksek yük eşiğine ulaşılmadı. Yüksek baskıyı ayrıca yapay sayaçlarla oluşturduk. Her çalışmadaki 24 yüksek yük ziyaretinde yeni hazırlık başlatılmadı. Kısa örnekleme, sabit koşul sırası, sanal işlemciler ve yazılımsal görüntü işleme nedeniyle bu yüzdeler oyun performansına taşınamaz. Özellikle %0,73 fark, aynı miktarda kalıcı toplam işlemci kazancını kanıtlamaz. FPS, fiziksel VRAM ve kare süresi dağılımı ölçülmedi.

## Tekrar üretim ve sınırlar

- [Son iş akışı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49800956056) ve [iş tanımı](../.github/workflows/asd-engine.yml) Windows Server 2022 WARP, Windows Server 2025 AMD ve Ubuntu 24.04 denetimlerini içeriyor. Yerelde ve CI'da `python -B -m unittest discover -s asd/engine -p 'test_*.py'` komutuyla 73 test çalıştı. Linux üzerinde ASan ve UBSan, ayrıca yerelde TSan kullanıldı. 12.000 eşzamanlı talep 3.000 yayına dönüştü. Yanlış veya eski sonuç sıfır. Yük politikası 100.000 pencere ve 12 hatalı sayaç senaryosunda sınandı.
- Çevrimdışı gerçek arşiv deneyi CI dışında, Linux x64 ve SSE4.2 ile iki kez çalıştı. `python3 -I -B asd/engine/cooked_lab.py GİRDİ_DİZİNİ` komutu [sabit dosya boyutlarını ve SHA-256 özetlerini](engine/cooked_lab.py) doğruluyor. Girdi dizininin `plunder`, `sm5`, `genome`, `genome5` alt dizinleri sırasıyla Plunder Party SM6, Plunder Party SM5, GenomeTracker SM6 ve GenomeTracker SM5'e ait. Tablodaki sürümlerde `ShaderArchive-….ushaderbytecode` dosyası `archive.bin`, aynı dizindeki karşılık gelen `ShaderAssetInfo-….assetinfo.json` ise `meta.json` adıyla kullanıldı. [Önceki üç kaydın](engine/cache_audit.py) sabitlenmiş kopyaları girdi dizininde `rogue.bin`, `com.bin`, `weird.bin` adlarıyla yer alıyor.
- `decoder` alt dizininde [pyooz'un sabitlenmiş sürümünden](https://github.com/q3k/pyooz/tree/fde8c264d0bbcee36d9836cb1895c02861783d4e) üç C++ kaynak dosyası ve iki başlık kullanıldı. Yerel çözümleyici geçici olarak derleniyor. Dört sabit örnek dışında çalıştırılmadı. Harici çözümleyici, oyun dosyaları ve derlenmiş kod depoya eklenmedi. Bu aşamada genel bir sıkıştırılmış arşiv desteği dağıtılmıyor. Ayrı bir yapay girdi deneyinde 50.000 mutasyonun 49.890'ı reddedildi, 110'unda aynı program döndü. Değişmiş program kabul edilmedi.
- [İlk AMD denemesinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49799044625) çıktı boyutu sınırı araç dosyasına da uygulanınca doğrulama durdu. Araçların özetini parça parça alacak şekilde ayırdık. Çıktı sınırı 128 MiB olarak kaldı. [İkinci denemede](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49799562890) D24 ve D32 için ortak PSDB anahtarı sayısını 20 beklemek hataydı. [Sonraki doğrulamada](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49799817420) tam durumları SODB'de, üretilen değerleri PSDB'de ayrı ayrı karşılaştırdık. [Arşiv bağlantısı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49800487472) ve son doğrulama bu ayrımı koruyor.

### Kod değişiklikleri

- [cec80552](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/cec80552cdd6567eeaed5e22830f4f5ca13da39d) Grafik tanımları, çalışma sırasında iş paylaşımı ve işlemci ölçümü
- [0363f0f9](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/0363f0f96ba74f3fd9053e24542659a7ac658fa1) AMD seçimi ve kurulum deneyi
- [487fbb08](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/487fbb08b0f84e8273d931c3117903d90da58b45) Büyük AMD eklentileri için akışla özet alma
- [5e4f8f22](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/5e4f8f22e3db8e1b4313bc3f38423629d69bf063) Kaynak kimliği ile derlenmiş içeriği ayrı doğrulama
- [4025b9b2](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/4025b9b2968d21d59a28b766c1acce7b7bcf1647) Arşiv okuyucusu ve kontrollü DX12 bağlantısı
- [40554e43](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/40554e430e796f5f104b944c05b5f72b5520db3a) Doğrulanmış mevcut önbellekle eksik durumların seçimi

[Değişen 18 dosya](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/5e57ea3d1971d140d9a538b5518ddf01311a9cde...40554e430e796f5f104b944c05b5f72b5520db3a) yalnızca `asd/engine` ve araştırma iş akışı altında.

### Entegrasyon kararı

Bir sonraki kanıt, aynı oyun sürümü için uygulamanın gerçek DX12 durum listesiyle eşleşen bir SODB veya arşiv, PSO kaydı ve bağlama profili birlikteliği. Öncelik, varsa oyunun hazır sağladığı ve sürümle doğrulanabilen girdiyi kullanmak. Ardından fiziksel kartta sürücünün gerçekten önbelleği kullandığını ve ilk karşılaşmadaki uzun karelerin azaldığını ölçmek gerekiyor. Kapalı bir motordan hazırlık bilgisi alınamazsa o oyun için doğrulanmış tekrar önleme oranı bilinmiyor. Bu veriler olmadan genel otomatik etkinleştirme veya oyun paketi uygun görülmedi.
