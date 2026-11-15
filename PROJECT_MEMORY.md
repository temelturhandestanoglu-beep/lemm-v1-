# Lemmylevni — proje hafızası

## Güncel teslim: Lemmylevni 1.6.2

Kayıt tarihi: 2026-11-15. Mustafa'nın onayladığı geliştirme, kapsamlı test, tam ana paket ve proje hafızası kaydı tamamlandı.

**Son teslim 1.6.2 tam ana pakettir.** OptiScaler menüsünün sol üstündeki sabit `Lemmylevni 1.4.0` kaldırıldı. Başlık artık `OptiScaler/resource.h` içindeki ortak `VER_FORK_VERSION` tanımını kullanır; bu pakette **Lemmylevni 1.6.2** görünür. Sonraki sürümde ortak tanım değişince menü başlığı da değişir. Gerçek derlenmiş DLL'de yeni başlık var, eski başlık yok.

**Fiziksel oyun FPS sonucu: bilmiyorum.** Bu oturumda Windows grafik sürücüsü, RX 9070 XT ve Black Flag çalıştırılmadı. ANR/XeFG'de 120→60–70 FPS düşüşünün tamamen bittiği, sabit 120 FPS, yüzde 1 düşük FPS, giriş gecikmesi veya sıfır ghosting kanıtlanmış değildir. `fps_gain_verified=false` ve fiziksel GPU/oyun doğrulaması false kalır.

### Teslim dosyaları

- [1.6.2 tam ana paket ZIP](https://chatgpt.com/library?file_id=libfile_fde3_f-e7dd51c6aea8819195f0e6fc65a27ba1_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) — 293.885.490 bayt.
- [1.6.2 tam kaynak ZIP](https://chatgpt.com/library?file_id=libfile_fde3_f-f0d5c51d25c88191be096b170cbd32db_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) — 282.622.625 bayt.
- [1.6.2 ayrıntılı test raporu](https://chatgpt.com/library?file_id=libfile_fde3_f-0682f9b988a88191a3b7df4673cc5e07_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal).
- [1.6.2 test kanıtları ZIP](https://chatgpt.com/library?file_id=libfile_fde3_f-65a38860ff2c8191b1b2e7e21cf7e210_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) — 13.412.942 bayt.
- [SHA-256 kontrol listesi](https://chatgpt.com/library?file_id=libfile_fde3_f-56c4c5f87a708191ac9e33caf66bf43f_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal).

### Kesin kimlik

| Öğe | Değer |
| --- | --- |
| Kaynak commit | `20e9b2814b85f09ac7ac3ee329950aef7f94acc7` |
| Kaynak ağacı | `04b4ca23615be466842e9daa658c1f4ec2343561` |
| Kaynak dosyası | 8.335 |
| Kanonik kaynak manifest SHA-256 | `52bf51ea28e4e5e1cb1096bdf684758873f27242a12756ae6e8343cf37e038dd` |
| Ana ZIP SHA-256 | `03a2fa490ed24da1eef50b295dd02820cced37deeeba0f45e3d06925ee08ed71` |
| Kaynak ZIP SHA-256 | `df81da8dc80331c3ef5cbe4ea96516baa57bdc959db405ac44d3b5bd626516c6` |
| Test raporu SHA-256 | `d2e1d691ad47507cce942537e9e8636e6e3d3f34be8be1cf5a17cc4bb744750e` |
| Kanıt ZIP SHA-256 | `40280f77f14ac0981b614526af494251585d7f248e1a4c8c7db9744fd569b6ef` |
| Çekirdek DLL SHA-256 | `3f7e40679bb3f99e271d6b5a60aa71a8cb82f4bc09e02a65d6a4cac915351cb1` |

Ana ZIP, `Lemmylevni-1.6.2/` altında 1.956 dosyalı tam kurulumdur; 1.169 çalışma dosyası kaydı doğrulandı. Kaynak ZIP bütün izlenen kaynağı ve kimlik kayıtlarını taşır; Git geçmişi veya bütün dış SDK/derleyici kurulumları içerdiği iddia edilmez. Kod geliştirme dalı `feat/lemmylevni-1.6.2` olarak korundu; bu hafıza yazısı üretim kaynaklarının GitHub'a yüklendiği anlamına gelmez.

### Yapılan değişiklikler

- ANR ve XeFG'nin ortak DX11→DX12 köprüsünde kaynak slotu ile allocator seçimi ayrıldı; kaynak okunma fence'i ayrıca korunuyor. Ortak 5 ms istenen event bekleme bütçesi duvar saati veya FPS garantisi değildir.
- Geçici hata/Deferred gerçek cihaz kaybından ayrıldı; sağlıklı NR durumu korunuyor. Yeni x64 host ile üç x86 proxy birlikte derlendi. Ertelenen veya gizli sunum, görünür başarılı sunum sayılmıyor.
- Derinlik yakalama geçici hatadan sınırlı aralıklarla yeniden deneniyor. FSR Canvas için dış yazıcı, main/post okuyucuları, copy tamamlanması ve belirsiz teardown yaşam süresi düzeltildi.
- Resmi ANR B18 addon seti 21 dosyanın tamamıyla eklendi. Upstream D24 düzeltmesi, R32 kullanan F5 düşüşünün kanıtlanmış nedeni olarak sunulmuyor. Devralınan NR/model/runtime bileşenlerinin eski gerçek kökenleri korunuyor.
- FPS düşüş kaydı 512 kaynak kare ve tek sınırlı olayı bellekte tutuyor; kare başına dosya I/O'su veya ikinci SDK sayaç sorgusu eklemiyor. Receipt zamanı, seyrek örnek ve XeFG hata bilgisi inceleme bulguları düzeltildi.
- Küçük XeFG kılavuzları yalnız uygun mevcut nrFirst/FSR yolunda isteğe bağlı. `[XeFG] LegacyNativeGuides=false` varsayılan; fiziksel görüntü eşdeğerliği/FPS kazancı ölçülmedi. `[Menu] FrameDropTraceEnabled=true` varsayılan.
- Menü sürümü ortak tanıma bağlandı; Türkçe katalog ve dinamik durum metinleri denetlendi.

### Tamamlanan doğrulama

**215/215 geniş regresyon komutu**, **5/5 son kaynak Windows çapraz derlemesi**, **33/33 gerçek paket kurulum senaryosu ve 77 PowerShell işlemi** geçti. Kurulum 8 tam yaşam döngüsü ve 25 hedefe yazmadan ret senaryosu içerir. Ana ZIP CRC'si ve 1.956 üyenin SHA-256 değeri mühürlü envanterle eşleşti; kanıt arşivinin CRC ve dosya manifesti de doğrulandı.

Alt kapsam: F5 sürekliliği 136 kontrol/132 senaryo satırı; Canvas 25 senaryo +5 negatif kontrol; FPS kaydı 2 optimize derleme +8 negatif kontrol; native kılavuz şaderi 21 sahne. Interleaved Stage, Fast Single, NR renk ve RenoDX SDR yazılım Vulkan yolları geçti. Interleaved gerçek Stage + sabit ağ kullanır; tam model/GPU performans kanıtı değildir. CPU/şader/komut sayıları birbirine eklenmez. Kaynakta uygulaması bulunmayan 2 tarihî kurucu testi uygulanamaz olarak ayrı kaydedildi.

İlk `be69f45` tam koşumu 207/215 geçti; 8 başarısızlık gizlenmedi. Yedi test dosyasındaki altı arayüz/AST fixture uyumsuzluğu düzeltildi; eksik üç tarihî helper girdisi kesin 1.5.6 manifestlerinden doğrulandı ve görev ortamına pytest 8.3.5 eklendi. Üretim kodu değiştirilmeden test uyumu incelendi; beş ikili yeni `20e9b281` pininden yeniden derlendi ve geniş koşum tamamen tekrar edildi. Bağımsız bütün dal ve dar ek incelemelerde açık Critical/Important/Minor bulgu 0.

`BUILD-INFO.json` içindeki `installer_tested=false` paket mühürleme anına aittir; sonradan mühürlü dosya değiştirilmedi. Tamamlanan kurulumun ayrı kanıtı, test ZIP'indeki `installer/results.json` ve bu rapordur. Diğer yollar: `final-regression/results.json`, `build/`, `research/`, `MANIFEST.json`.

### Devam ve kullanım

Ana ZIP'in tamamını çıkar; oyun kapalıyken `KUR.bat` ile Black Flag için `AC4BFSP.exe` seç. Yükseltmede aynı kurulum modu kullanılır. `GERI-AL.bat` önceki kuruluma döner, `KALDIR.bat` kaldırır. Kalan açık kabul, gerçek Windows/oyun/ayar birleşiminde ANR ve XeFG için aynı sahnede FPS/frametime ve görüntü ölçümüdür. Düşüş sürerse mevcut tanılama ZIP'ine eklenen FPS düşüş kaydı kullanılabilir; kayıt kendiliğinden gönderilmez.

Bir sonraki çalışmada başlangıç olarak bu 1.6.2 ana/kaynak/kanıt dosyalarını kullan; eski 1.6.1 çıktısını yeni sürüm diye yeniden adlandırma. Bu GitHub hafıza güncellemesinin commit'i, yukarıdaki üretim kaynak commit'inden ayrıdır.

---

## Tarihsel kayıt: 1.6.1

## Devam noktası: 1.6.1 tam ana paket

Kayıt tarihi: 2026-11-15. Kullanıcının Notion ve GitHub'a proje hafızası olarak kaydetme isteği üzerine hazırlanmıştır.

Son teslim **Lemmylevni 1.6.1 tam ana paket**tir. Ana hedef, Black Flag'in x86 DXGI host yolunda F5 hareket motoru kullanılırken hem ANR FG hem XeFG/XeMFG tarafında bildirilen 120 → 60–70 FPS düşüşünü araştırmak ve saptanan ortak kod hatalarını düzeltmektir.

**Doğrulanan sonuç:** iki FG'ye taşınan ortak F5 geçmiş sıfırlama regresyonu üretim kodundan çıkarılan testte yeniden üretildi ve giderildi.  
**Açık kalan sonuç:** kullanıcının fiziksel ekran kartında gerçek oyun FPS'si ölçülmedi. Sabit 120 FPS, yüzde 1 düşük FPS, giriş gecikmesi, ekrana ulaşan gerçek kare sayısı ve ghosting başarısı doğrulanmış sayılmaz.

### Kalıcı teslim ve kayıt bağlantıları

- [1.6.1 ana paket ZIP](https://chatgpt.com/library?file_id=libfile_fde3_f-c1691214f84c8191b49cf6f5a3f7ead0_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal)
- [1.6.1 ayrıntılı test raporu](https://chatgpt.com/library?file_id=libfile_fde3_f-0981087245fc819180e9962fa165f7fa_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal)
- [Notion — Proje hafızası ve ana arşiv](https://app.notion.com/p/414ce7dda3a881f1a7e3f615d6df4925)

ZIP iki üst klasör içerir: `Lemmylevni-1.6.1` ana kurulum ve `Dogrulama-1.6.1` test kanıtları/kaynak farkı. Geçici sandbox yollarını kalıcı indirme adresi sayma; yukarıdaki kayıtları kullan.

## Teslim kimlikleri

| Öğe | Değer |
| --- | --- |
| Ürün sürümü | 1.6.1 |
| Derlenen kaynak commit'i | `a554452c33ac4dd804044c3d55a72f2ed1c43239` |
| Derlenen kaynak ağacı | `0a7427c4851a564106debb3b6d8120dfb516122a` |
| ZIP adı | `Lemmylevni-1.6.1-Ana-Paket.zip` |
| ZIP boyutu | 296.472.587 bayt |
| ZIP SHA-256 | `39c0fc4af209a08205e3fe01a48a324570357f98718eb61ca5c980a0a03458ec` |
| Test raporu SHA-256 | `fcac5d6e1cad9deab5ab2282c8311303b20f8fc51c5e2fbd79bfd083109bcc0d` |
| Çekirdek DLL SHA-256 | `02c587bb4ebc0f4becb1702a385fe16ba74340a8874c08b642ccafe28a1c4c6e` |
| x86 DXGI proxy SHA-256 | `66ce7d9582bdd9bae91839f04fd3552776639867eb66c85c387d8833b093eba5` |

Bu sayfanın GitHub commit'i bir dokümantasyon kaydıdır. Yukarıdaki kaynak commit'i, teslim edilen derlemenin ayrı kimliğidir. Bu kayıt hazırlanırken GitHub API'si `a554452c33ac4dd804044c3d55a72f2ed1c43239` için commit bulamadı. Ana paketin üretim kaynaklarının veya ikili dosyalarının GitHub'a yüklenmiş olduğunu bu belgeye bakarak varsayma.

## 1.6.1 değişiklikleri

### Ortak F5 sürekliliği

Kılavuz kalite uyarısı ile FG geçmişinin gerçekten geçersizleşmesi ayrıldı. Dar DXGI host yolunda kaynak, nesil/epoch, boyut, fence, ardışık kare kimliği ve geçerli hareket gönderimiyle süreklilik kanıtlanınca geçmiş korunur. Gerçek sahne kesmesi, kaynak değişimi, eksik/geçersiz hareket, eski/gelecek kare ve kanıtlanmamış gönderim hâlâ sıfırlanır. Hedef dışı nonhost politika korunur. F5 shader aritmetiği değiştirilmedi.

10 ısınma karesinden sonra sayılan, her beş karede bir yumuşak düşük güven uyarısı içeren 600 kaynak karelik tekrarda:

| Gerçek üretim yolu | Reset işaretli kare | Resetlenmeyen kare |
| --- | ---: | ---: |
| Eski 1.5.6 kontrolü | 0 | 600 |
| Düzeltme öncesi 1.6.0 ortak host yolu | 360 | 240 |
| 1.6.1 ANR FG host yolu | 0 | 600 |
| 1.6.1 XeFG host yolu | 0 | 600 |

Sabit 30 kaynak FPS ve dört kat üretim varsayımı altında yüzde 60 reset, 120 yerine 66 FPS üretebilen koşullu bir mekanizmayı açıklar. Bu hesap ve tablo **oyun FPS ölçümü değildir**. Eski karşılaştırma kaynakları `05abee7494090103347efba5734f842704eb3d91` ve `97eb6b78cc574204874f2310f0e4f7d8e6e2e11f`; son sonuç gerçek final 1.6.1 kaynaklarına bağlıdır.

### XeFG/XeLL beklemesi

Pipelined x86 DXGI hostunda atlanan beklemenin kare kimliği işlenmiş olarak kaydedilir; sonraki SIMULATION_START aynı kare için SDK beklemesini yeniden eklemez. Açık FPS sınırları, TV sahipliği ve hedef dışı yollar korunur. INI okuma işlevi bir kez dinamik çözülür; bulunamazsa normal bekleme yolu kullanılır. Yeni statik private-profile API-set import bağımlılığı kaldırılmıştır.

### ANR kaynak yaşam döngüsü

Kısa kılavuz kaybında kaynaklar korunarak üretim duraklar. Devam için güncel etiketler, sabitler ve token kabul edilmelidir. Uzun kesinti, sağlayıcı değişimi ve kapanışta emeklilik doğrulanır. Başarısız SDK kapatma veya GPU tamamlanma kanıtında belirsiz kareye teslim onayı verilmez. Bu testlerde SDK/GPU sınırları kontrollü nesnelerle temsil edilmiştir.

### Köprü, tanı ve Türkçe

x86 DXGI proxy güncel MSAA derinlik örneği seçimi kaynağından yeniden derlendi. Kılavuz/NR GPU süreleri mevcut tamamlanmış sorgular üzerinden ayrılabilir; ölçülmeyen FG süresi sıfır gösterilmez. Kurucu telemetri tercihine zorla müdahale etmez. Mevcut 2717 Türkçe katalog girdisi korunarak kanonik kayıt ve kapsam eksikleri tamamlandı.

## Son doğrulama kanıtları

| Alan | Sonuç |
| --- | --- |
| Geniş regresyon | Final commit'te 198 benzersiz test/derleme komutu; 198 geçti, kaynak değişmedi |
| F5 | 33 durum × 2 rota × 2 sağlayıcı = 132 koşu; 136 kontrol geçti |
| XeLL | 23 durum; hedefte 1200 karede 0 SDK sleep ve 2400 işaretçi |
| Shader | SwiftShader yazılım Vulkan; 906 pozitif dispatch, 157.760.468 piksel; üç bozuk kontrol yakalandı |
| Çekirdek derlemesi | 276 üretim çeviri birimi temiz Windows hedefli derleme; 1357 export ve 72 normal + 5 delay import modülü/sembolleri baseline ile eşleşti |
| x86 DXGI | 20 kaynak girdisi, 21 export, dört stdcall sözleşmesi; 552 MSAA scalar düzeni ve ayrı HLSL→SPIR-V kontrolü |
| Tam kurucu | 16/16 vaka; 43 gerçek PowerShell komutu: 33 normal başarı, 10 beklenen payload reddi |
| Paket | 1711 manifest dosyası, 1169 runtime rotası, paket/kaynak önce-sonra hashleri ve ZIP CRC doğrulandı |

Shader simülasyonunun test edilen iki kaynak dosyası final 1.6.1 ile byte düzeyinde aynıdır; önceki çalıştırmalar yeni çalıştırılmış gibi sayılmadı. Kurucu testleri x64, x86 D3D9 ve x86 D3D11/DXGI yerleşimlerinde gerçek paket baytlarını kullandı. Sentetik oyun PE'leri çalıştırılmadı. INI değişiklikleri, model sentinel verisi ve oyun verileri doğrulandı.

Kaynağı artık bulunmayan `test_anr_installer` ve `test_stability_installer_1472` ayrı `not_applicable` kayıtlarıdır; geçti sayılmadılar.

### İlk başarısızlıkların kaydı

İlk geniş koşum 182 başarı/16 başarısızlık verdi. Fixture/çıkarma arayüzleri, eksik tarihî kurucular, araç/asset girdileri ve Türkçe katalog sorunu ayrıştırıldı. Son 198 komut final kaynakta baştan çalıştırıldı; eski kısmi sonuçların toplamı değildir.

İlk gerçek tam paket kurulum turunda geri alma sonrası yeniden yükseltmenin kalıcı yedek kopyası uyuşmadı. Canlı preflight 1241 kayıtla eşleşirken yedekte 49 yol eksik ve dört dizinin türü farklıydı. Bütünlük kontrolü canlı değiştirmeden durdu. Aynı paket ve assertion'lar daha geniş geçici alanda sekiz lifecycle komutunu geçti; son 16 vaka da değişmemiş depo test kaynaklarıyla baştan çalıştırıldı. Dosya sistemi, konum ve kapasite birlikte değiştiğinden **ENOSPC kesinleşmiş kök neden değildir**. İlk hata ve A/B kanıtları korunur.

## Kurulum ve bileşen kökenleri

1. Oyunu kapat ve ZIP'i çıkar.
2. `Lemmylevni-1.6.1/KUR.bat` çalıştır; Black Flag için `AC4BFSP.exe` seç.
3. Mevcut kurulumda aynı modla devam et. Menü/günlük ürün sürümü `1.6.1-lemmylevni` olmalıdır.
4. Önceki sürüme dönüş `GERI-AL.bat`, kaldırma `KALDIR.bat`.

Ana paket çekirdek, kurucu, x86 köprü ve FG bağımlılıklarını içerir. NR model ağırlıkları ayrıca paketlenmedi; mevcut model dosyaları ve INI ayarları korunur. Kullanıcının F5/NR seçimi, model, çarpan ve telemetri tercihleri kurulumla zorla değiştirilmez.

Yeni çekirdek ve x86 DXGI proxy aynı final commit'ten derlendi. Devralınan helper, NR tekrar aracı ve Mochizuki runtime için kayıtlı kaynak girdileri/binary kimlikleri eşleşti; eski derleme kökenleri yeniden etiketlenmedi. Bütün SDK/CRT transitif girdileri ve bütün vendor kaynakları kanıtlanmış sayılmaz.

## Kaynak farkı ve sonraki devam

`Dogrulama-1.6.1/kaynak-yamasi/1.5.7-to-1.6.1.patch` doğrulanan yerel 1.5.7 temelinden final kaynak ağacını birebir yeniden oluşturdu.

- Temel yerel commit: `1afacb4185ef17443d5e5d8bad5eef8989e9a60f`.
- Patch SHA-256: `9db59b844fa2ecdd44e427c47fd09ac55b9c42d3456f53bb06f21841625e77e2`.
- Kayıtlı uzak envanter ile yerel temel ağacın 8215 yaprak girdisi aynı; tree kimlikleri aynı değildir.
- Bu yama bir tam bağımsız kaynak arşivi değildir; doğru temel gerekir.
- Önceki üretim kodu yayınlama girişimi otomatik onay denetimince engellendi. Bu proje hafızası kaydı, kullanıcının sonraki açık Notion/GitHub kayıt isteğine dayanır.
- Yeni çalışmaya başlamadan bu kayıt, Notion proje hafızası ve teslim raporundaki kaynak/binary kimlikleri esas alınmalı.
- Gerçek Windows/GPU/oyun ölçümü yapılmadan `fps_gain_verified=false` veya `windows_gpu_verified=false` değiştirilmemeli. Diğer sürümlerin CI/WARP sonuçları bu 1.6.1 binary'sine otomatik taşınmamalı.
