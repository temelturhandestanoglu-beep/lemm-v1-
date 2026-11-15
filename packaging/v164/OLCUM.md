# 1.6.4 D1-preview doğrulama ve ölçüm kapsamı

Bu belge kabul ölçütlerini açıklar; çalıştırılmış testlerin sonucu teslimdeki kimliği doğrulanmış raporlardır. Daniel entegre adayının `stable_release_accepted` değeri false'dur. HostStart, NGX Init, Evaluate, GPU tamamlanması ve görünür Present ayrı aşamalardır.

## Tam paket ve köken

Tam paket, teslim edilmiş 1.6.3 R3 ağacını temel alır. Kaynak commit'i `184a076798dc398ac64a2497c640d6a561e6d72b` olur. Sabit kimlikler:

| Kayıt | SHA-256 |
|---|---|
| R3 tam ZIP | `6d76dc45c1bd7ba4cb40330c0377c9ecfb3e3dc025034782becd8df2e11e2209` |
| R3 release-manifest | `6be532e3ccf511c88146bb5a2549c4eabc59e3f60d1350d15cdfd2536f9e8036` |
| R3 critical-files | `3656bc8a70d63aa0140e3a15e92120953a5aac3c292868f5fc914ecaec8bf787` |

Paketleyici temel ağacın tüm dosya envanterini, boyutlarını ve karmalarını doğrular. R3 belgeleri, metadata ve mühürleri `Tarihsel/1.6.3` altında baytlarıyla korunur. R3'teki 1.6.2 kaynak geri yükleme öyküsü 1.6.4 kaynağı gibi yeniden adlandırılmaz; mevcut eski tarihçe korunur.

Altı taze ikili aynı nihai temiz commit'ten gelir: x64 çekirdek, x64 host, x86 D3D9/DXGI/OpenGL proxy DLL'leri ve x64 Mochizuki NR runtime. Mimari, export ABI'si, kaynak ve ikili karması, derleme tarifi ve değişmeyen kaynak doğrulanır. Çekirdeğin gerçek sürüm banner'ı ve menü adı ortak `1.6.4` başlığına uyar; upstream dosya sürümü değiştirilmez.

Core ve NR için tam snapshot'lar `evidence/1.6.4/core-source-manifest.json` ve `nr-runtime-source-manifest.json` içindedir. Kanonik JSON SHA-256, raporların önce/sonra karmalarıyla eşleşir. NR ayrıca altı birimin temiz derlendiğini, cross-builder ve Windows tarif karmalarını kaydeder. Önceki runtime'ın derleme kimliği yeni baytlara mal edilmez. NR raporu altı yeniden üretilen layout-probe header'ını ve kaynakları eksik `stage_stats`/`seq_scrub` yardımcılarının mevcut hash doğrulamalı retained-header yolunu ayrı kaydeder. Model, ACO, RenoDX ve diğer sabit varlıklar yeniden seçilmez veya üretilmez.

## ANR B18 korunur

Kilit `packaging/v163/anr-b18.json` ile aynıdır: 19 çalışma dosyası ve iki lisans/sürüm belgesi. Resmi addon ZIP SHA-256 `6dfce1ce2240f6ce8d820a7eb66b4d7d349655e9238c30df820297d70b9963f3`; sağlayıcı DLL SHA-256 `c60669b2cc04921181ef06a7575d243ba5b08638b121f7abd4861bc1d2d41a12`; adapter SHA-256 `20c034b695f1d8fcce32d8e0738680fa4a039bd1aa0c41ca49939e3c894d9744` olur. Tüm 21 dosya R3 ile aynı kalır. Standart Streamline sağlayıcısı ayrı kimliğini korur. Upstream addon kurucuları çalıştırılmaz.

## Regresyon kapıları

`REQUIRED_REGRESSIONS`, v163'ün bütün zorunlu kapılarını korur. R4 rapor ve yazılım Vulkan kurtarma testleri, 1.6.4 paketleyici, güncel kaynak/Türkçe UI/presentation observer, model kimliği, optimize klasik/gerçek INT4 üretici kimliği, NR derleme sözleşmesi, Fast durum, native Vulkan pozitif/negatif-scale wrapper ve SM5 Copy derleme kapıları ayrıca zorunludur. Her kapının nihai kaynak commit'i, komutu, sıfır çıkışı ve özgün log SHA-256 kaydı gerekir. Negatif-scale wrapper kendi içinde gerçek hatayı ve imzasını doğrulayıp sıfır döner. Zorunlu pozitif test beklenen hata diye yeniden etiketlenemez; ayrı ek negatif kontroller kendi beklenen çıkışlarını taşıyabilir.

`SONUC.txt` XeFG SDK hata/uyarı sayılarını ayrı gösterir. JSON, özgün `InvalidMotion`, onarım sayaçları, bilinmeyen gruplar ve temiz test politikası korunur. Optimize klasik FP8 yalnız mevcut `CLASSIC=2` kimliğinde raporlanır; gerçek INT4 `4` kalır. Ağ seçimi, ABI, model doğrulaması ve geçiş sayısı değiştirilmez.

| Kanıt | Gösterdiği | Kapsam sınırı |
|---|---|---|
| R4 F5 rapor/CPU/yazılım Vulkan kontrolleri | Gerçek kurtarma gövdeleri, onarım sayaçları, özgün InvalidMotion ve reset/rapor ilişkisi | Fiziksel GPU maliyeti veya oyun FPS'si değildir |
| Native Vulkan pozitif ve negatif kontrol | Native hareket yönü/ölçeği korunur; kasıtlı yanlış ölçek reddedilir | Yazılım Vulkan ve kontrollü girdiler kullanır |
| Microsoft D3DCompile SM5 ve DLL bytecode kimliği | Güncel kaynak tekrar derlenir; doğrulanmış runtime shader baytları DLL'dedir | D3D12 sürücü yürütümü değildir |
| Model üretici ve kimlik testleri | Optimize klasik ve gerçek INT4 doğru aile kimliğini üretir; doğrulama kapıları korunur | Yeni model veya görüntü kalitesi ölçümü değildir |
| Present ve karar motoru testleri | Sayaç/oturum sınırları, SDK hataları/uyarıları, bilinmeyen ve eksik kanıtın görünürlüğü | SDK FPS bağımsız ekran tarama ölçümü değildir |
| Temiz Windows çapraz derlemesi | Aynı nihai kaynak, PE mimarisi ve export ABI'si | Windows oyun yürütümü değildir |
| Gerçek PowerShell kurulum matrisi | Verilen paket baytlarıyla işlem, rota, geri alma, ayar/kullanıcı dosyası korunması ve retler | Sentetik oyun EXE'leri çalıştırılmaz |

## Kurulum matrisi

Yaşam döngüsü testleri Daniel'e ait kullanıcı runtime/model/index ve özel ayar dosyalarını da koruma envanterine alır. Testteki bu dosyalar açıkça sentinel baytlarıdır; sahte DLL çalıştırılmaz. Bunların korunması gerçek Daniel modelinin yüklenebildiğinin kanıtı değildir.

`packaging/v164/test_install.py` varsayılan olarak 36 vaka tanımlar: x64 ve x86 D3D9/DXGI/OpenGL temiz kurulum/yükseltme; eksik/bozuk core, host, runtime, SR, üç proxy ve ANR provider/adapter için 18 ret; yeniden derlenen altı bileşenin karışık sürüm kontrolleri; dört elle R4 uygulanmış R3 yükseltmesi.

R4 vakalarında önce gerçek R3 kurulur, yalnız çekirdek gerçek R4 DLL'iyle değiştirilir ve R3 makbuzları korunur. 1.6.4'e yükseltme sonrası geri alma, makbuzdaki eski R3 karmasını değil, işlem öncesindeki gerçek R4 baytlarını geri getirmelidir. R4 SHA-256: `74c548f60170a9a5987f15384177aa82b73c3f42d6d83568526fbdff40a4fc14`. Dört rota da tekrar kurulum, tekrar sonrası geri alma, yeniden yükseltme, eksik runtime onarımı ve kaldırmayı sınar. INI/ANR INI, kullanıcı model dosyaları ve ilgisiz oyun dosyaları kontrol edilir. Kaldırmanın ilk kurulum snapshot'ı politikası ve üretim kurucusunun doğrulaması değiştirilmez. Paket, temel paket ve R4 girdilerinin test sırasında değişmediği ayrıca karşılaştırılır.

Eski ikilinin baytları yeni ikiliyle aynıysa ayrı karışık sürüm girdisi yoktur: `applicable=false`, `byte_identical_to_baseline=true` kaydedilir; ret veya PowerShell işlemi sayılmaz. Farklı eski ikili hedefe yazmadan reddedilmelidir. ANR'nin 21 dosyası her iki pakette aynı kilide karşı önceden doğrulanır.

Paketleme anındaki `release_validation.installer_tested=false`, henüz ayrıca çalıştırılmamış kurulum matrisini anlatır. Teslim için gerçek `test_install.py/results.json` ve işlem günlükleri gerekir. Bu belge testlerin çalıştığı iddiası değildir; teslim raporundaki sonuçlar esastır.

## Oyun gözleminin sınırı

Daniel için üretim bootstrap, giriş hook'ları, seçim/config, provider/session, NGX export ve handle yaşam döngüsü CPU'da enjekte edilmiş Win32/host/GPU sınırlarıyla sınanır. Uzun kare dizileri, reset/resize, hata, başlangıç gecikmesi ve kapanış senaryoları simülasyondur. Native Windows sürücüsü ve NeuralHub hostu bu testlerde çalıştırılmaz. İlk Present queue eşleşmesi, GPU kaynak durumu/fence bağı, görüntü doğruluğu, gecikme ve fiziksel sunum gerçek oyunda ayrıca gözlenmelidir.

Desteksiz native Vulkan ve Vulkan/OpenGL x64/D3D10 x64 Daniel sunumları başarılı gibi raporlanmaz. Mevcut F5 yazılım Vulkan testlerinin geçmesi bu eksik Daniel yollarını uygulamaz. Aynı sahnede NR kapalı/FG kapalı; NR kapalı/Daniel; Mochi NR/FG kapalı; Mochi NR/Daniel dört kombinasyonu ayrı ölçülmeden maliyet veya FPS kazancı hesaplanmaz.

Kullanıcı R4'te Black Flag/RX 9070 XT için olumlu oyun gözlemi verdi. CoD2'de `Interleaved=3/Fast=0` sırasında düşük FPS gördüğünü, Fast Passes'e geçince düzeldiğini bildirdi. CoD2 için aynı belirti varsa Fast Passes denenebilir. Yeni Fast oturumu günlüğü olmadığı için FPS yüzdesi, sıfır reset veya bütün oyunlarda başarı sonucu çıkarılmaz. Mevcut INI ayarı yükseltmede korunur; global varsayılan değiştirilmez.

Interleaved etkinliği, normalde bir/reset sırasında üç ağ geçişi ve reset sonrası bekleme ayrı konulardır; kullanıcı gözlemi bunların tümünü ölçmez. R4 saha kayıtları tarihsel kanıttır. Yeni 1.6.4 ikilileri fiziksel oyunda sınanmış sayılmaz; belirli FPS kazancı veya sıfır ghosting iddia edilmez.
