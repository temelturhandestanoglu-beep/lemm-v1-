# Lemmylevni 2.2 bilinen sınırlar

2.2.0 candidate.4 aday sürümüdür. Gerçek Windows oyun yürütümü, fiziksel RX 9070 XT, VRAM tasarrufu, yeniden model yükleme gecikmesi, FPS ve görüntü kalitesi ölçülmedi. Daniel hostu doğrudan çalışma dosyası olarak kurulmaz; kullanıcının mevcut dosyaları korunur. Önceki NeuralHub 0.10 yükleyicisinin değiştirilmemiş arşivi `Ekler/` altındadır; özel FG modeli paketlenmez.

- NR kapalıyken on saniye geçmesi belleğin bırakıldığı anlamına gelmez. GPU işi tamamlanmadıysa, kuyruk/liste sahipliği belirsizse, cihaz kayıpsa veya runtime bu özelliği sunmuyorsa kaynaklar korunur. Durum sayfasındaki neden bu ayrımı gösterir. F5/FG sahibi sırf NR kapandı diye bırakılmaz.
- Başarısız tamamlanma kanıtı, izlenemeyen komut listesi veya sekizden fazla farklı D3D12 kuyruğu durumunda ilgili NR oturumu kaynaklarıyla birlikte karantinada tutulur. Aynı arka uçta yeni NR oturumu açılmaz; NR'yi tekrar kullanmak için oyun yeniden başlatılmalıdır. Sağlıklı, hâlâ hazırlanan bir modelin Busy sonucu bu kalıcı karantina durumundan ayrıdır.
- XeSS düzeltmesi yalnız aynı Execute çağrısında gerçekten sağlanan uygun depth/velocity girdilerini kullanır. Oyunun vermediği derinlik veya hareket vektörü üretilmez. Otomatik Unreal scene-depth yakalama eklenmedi; aynı kare/görüntü kimliği kanıtlanamadı.
- Durum sekmesinde “kuyruğa gönderildi”, GPU'nun bitirdiği veya ekranda gösterildiği anlamına gelmez. Eski, başka model/rota/oturumdan veya kimliği olmayan gözlem güncel başarı sayılmaz. Ölçülen ekran çarpanı bilinmiyor kalır.
- FinalImage yolunda etkin pencere sahibini doğrulayacak kanıt yoksa model/rota geçmiş gözlem olarak gösterilir; güncel yöntem ve kılavuz alanları bilinmiyor kalır. Pre-SR gözlemleri etkin sahip ve rota ile eşleştirilir.
- XeSS'in iki ayrı fiziksel GPU üzerinde eşzamanlı çalışması sınanmadı. Aynı çağrıdaki kaynakların cihaz kimliğinin denetlenmesi, çekirdeğin çoklu fiziksel cihaz mimarisinin doğrulanması değildir.
- Janblade'in carryTrust shader'ı, NVIDIA F5Low ve genel ProtectMemory özelliği aktarılmadı. Bu sürüm için ghosting iyileşmesi veya FPS artışı iddiası kurulmadı.
- Kurtarılan tabandaki iki tanı shader'ının özgün GLSL dosyası (`stage_stats.comp`, `seq_scrub.comp`) erişilebilir değildi. Kaynak arşivinde bunların doğrulanmış SPIR-V başlıkları ve korunmuş shader kaydı bulunur. Tam özgün GLSL kaynağı varmış gibi sunulmaz.

## 2.1'den devralınan Present sınırları


Bu kayıt, kurtarılan iki Present düzeltmesinin kapsamını açık tutar. Aşağıdaki yollar 0682aaf tabanında da vardır; kurtarma yaması bunları değiştirmez.

- FSRFG etkin ve duraklatılmamışken FGUseMutexForSwapchain açıksa, FG_Hooks.cpp içindeki geç FG mutex yolu blocking lock kullanır. XeFG/DLSSG için sınanan erken kabul yolu FSRFG için genel bir beklememe garantisi oluşturmaz.
- Candidate.2, DO_NOT_WAIT isteğinde LocalPresent içinden çağrılan isteğe bağlı DXGI menü aşamasını atlar; bu aşamadaki global overlay kilidi ve D3D12 allocator fence beklemesine girmez. Sürekli bu bayrağı kullanan oyunlarda bu menü çizilmez; INI ayarları kullanılabilir. NR, ekran görüntüsü isteği, telemetri ve dış köprü işlemlerinin bütün beklemeleri bu değişiklikle kaldırılmış sayılmaz.
- DX11–DX12 köprüsünün daha dış Present katmanında CPU/GPU hazırlık ve kopya bekleme yolları bulunur. LocalPresent resize try_lock düzeltmesi bu dış katmanın bütün beklemelerini kapsamaz.
- LocalPresent'in fg_output_present bitiş bildirimi, başarısız native Present sonucunda da çağrılır. İlgili XeFG/FSR gecikme sayaçları ekranda gösterilen kare sayısının bağımsız kanıtı sayılmaz. Wrapper _frameCounter ise ayrıca native çağrı denemesi sayacıdır.

86 vaka; gerçek wrapper girişleri, seçili üretim gövdeleri, resize kabulü, Reflex/FPS beklemeleri, Present1 parametreleri, HRESULT ve sahiplik sınırlarını kontrollü CPU ortamında çalıştırır. Tam oyun, tam grafik hazırlığı, bütün kilitler ve sağlayıcıların gerçek GPU çalışması bu testin kapsamı değildir.

Pending-GPU probe'unun exporter/oracle testleri yalnız kaynak çıkarma ve doğrulayıcı sözleşmesini kanıtlar. Probe çalıştırılmadan native Windows/WARP sonucu doğmaz. Fiziksel RX 9070 XT, özel Daniel host/model, gerçek oyun FPS/latency ve görüntü kalitesi kabulü bu teslimde doğrulanmaz.

## Motor ve rota sınırları

`FG-UYUMLULUK.md` üç motor için API/mimari kapsamını ve açık oyun kabulünü ayırır. Kaynaktaki yolun varlığı, o yoldaki bütün oyunların sorunsuz olduğu anlamına gelmez. Önceki W1 Windows/WARP NR yaşam döngüsü sonucu tarihsel kanıttır; candidate.2/candidate.3/candidate.4 FG değişikliklerinin fiziksel kabulü olarak kullanılmaz.

## Ek Vulkan ve XeLL turunun sınırları

- Deneysel Vulkan XeFG çocuk sunumu, başarısız GPU tamamlama veya SDK yok etme sonrasında kaynaklarını ve ebeveyn sahibini koruyabilir. Güvenli emeklilik kanıtlanamayan yol tekrar kullanılmaz; aynı ortak üreticiyi kullanan NR/kılavuz işlemleri de engellenebilir. Oyunun bağımsız asıl Vulkan sunumu bu çocuk sunumdan ayrıdır. Kaynaklar ve gerekli modül süreç ömrü boyunca tutulabilir. Süreçte tek deneysel Vulkan köprüsü bulunduğu için bu karantina sonraki swapchain/cihaz için de yeniden bağlanmayı engeller; oyunu yeniden başlatmak gerekir. Bu kapsam native ANR Vulkan kabul yoluyla aynı değildir.
- Yerel ANR Vulkan yolunda reddedilen kapatmanın ardından güvenli durum sağlanamazsa native sunum çağrılmaz. Bir ret sonucu gerçek sunum, semafor tüketimi veya görüntünün bırakılması gibi gösterilmez. Oyunun bu hata sonucunu nasıl ele aldığı fiziksel kabul gerektirir; her oyunun şeffaf biçimde toparlanacağı söylenmez.
- Normal XeLL ve XeFG için edinilen XeLL sahibi başarısız kapanışta korunur, fakat aktif gecikme işi yapmaz. Aynı sahibin kapanışı başarıyla yeniden denenmeden yeni bağlam oluşturulmaz. Bu, hatalı sürücü/SDK'nın mutlaka toparlanacağını veya gecikmenin ölçülmüş biçimde azaldığını kanıtlamaz.

## Derinlik ve performans turunun sınırları

- Kontrollü çizim/SDK çağrısı sayısının azalması gerçek FPS veya gecikme ölçümü değildir. Depth dönüşümü ve GPU kaynak güvenliği için gereken işler devam eder. Önceki BO2 Test5 bildirimi tarihsel kalır; heap artışı bu turda yeniden üretilmedi.
- Derinlik yönünü öğrenme eşiği 30 kare olarak korunur. Yeniden açılma veya yeni kaynak geçişinde eski görüntü/istatistik kullanılamaz; yeniden öğrenme sırasında derinlik henüz hazır olmayabilir.
- Daniel boşta kapatma atlaması tam DLSSG ve Reflex kapatma kabulünü gerektirir. Reflex reddedilirse tekrar deneme sürer; genel kaynak bırakma sözleşmesi bu performans kontrolüyle değiştirilmez. Başarılı kapanış sonrası oyunun bağımsız Reflex açması oyuna aittir.
- FSR özel zamanlama düzeltmesi desteklenen FSR DX12/Vulkan bağlamları içindir. ANR, Daniel veya XeFG ayarını değiştirmez; kayıtlı özel değerleri silmez. Eski desteklenmeyen FSR sürümlerine yeni API çağrısı eklenmez.
- Embedded depth shader'ının gerçek SM5 derlenmesi GPU üzerinde çalıştırıldığını veya gerçek oyun görüntüsünün doğrulandığını göstermez. Son derleme kaydı ayrı teslim kanıtına bağlanır.

- İki ek eski test (`test_fg_source_timing159`, `xefg_cut_ownership_140`), hem değişmemiş candidate.3 hem bu turdaki kaynakla eksik fixture bildirimleri yüzünden derlenemedi. Başarılı test diye sayılmazlar; zorunlu CPU workflow adımlarından ayrıdırlar. Karşılaştırmalı günlükleri geliştirme kanıtında korunur.
