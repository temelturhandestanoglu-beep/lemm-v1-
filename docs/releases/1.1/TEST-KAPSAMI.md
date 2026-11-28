# Lemmylevni 1.1 Base R5 test kanıtı

Paket kaynak, özellik eşlemesi, derleme, mevcut regresyonlar ve dosya bütünlüğü kapılarından geçmeden tamamlanmış sürüm sayılmaz. Testler geçmiş bir sürümün sonuçlarını yeni sürümün sonucu olarak kullanmaz.

## R5 hedefli regresyonlar

`test_mochi110_xefg_optional_frames.py`, gerçek native ring/constants/yaşam döngüsü gövdelerinde 76 senaryo; `test_mochi110_xefg_status.py`, gerçek native tag/UI bookkeeping gövdelerinde 16 senaryo; `test_mochi110_xefg_admission_status.py`, ana sağlayıcının kaynak/Dispatch gövdelerinde 56 senaryo içerir. Var olan 56 native reset/sahiplik senaryosu ayrıca korunur. Sayılar CPU kontrollü senaryolardır; oyun, fiziksel GPU veya vendor DLL testi sayısı değildir. Başarı sonucu güncel commit'e bağlı makine okunabilir rapordan alınır.

Yeni testler warnings/negatif hatalar, tam kare ID, sarım, reentrant SDK callback, aynı adresle bağlam yeniden kurulması, kaynak yuvasının erken ezilmesi, gecikme geçişi ve sınırlı reset takibini sınar. Geç ilk UI sırası ayrı, kabul toplamına katılmayan bilinen hata karakterizasyonudur.

## Kanıt grupları

| Grup | Gerçekten yürütülen kontrol | Kapsamadığı sonuç |
|---|---|---|
| Seçili resmî hotfix | Gerçek native NGX okuma, taşma denetimi ve DXGI kanca gövdeleri; yerel hostun mevcut boyut/orijin davranışının korunması; ortak fonksiyon gövdesi ve sistem/proxy ayrımı; normal/INT4 açık ACO eşlemeleri ve paket taşıyıcı kapsamı | Fiziksel oyun görüntüsü, OpenRR veya yeni OptiScaler nightly kabulü |
| R4 yüksek hassasiyet taşıyıcısı | Gerçek Kernel/PAL pipeline yolu, paket shader/ACO kayıtları; arayüz, eşleme önceliği ve özgün hızlandırma kaydının korunması | Fiziksel AMD shader yürütmesi veya hız kazancı |
| R4 native Frame Reuse | Gerçek kaynak etiketleme/sabit gönderme, Present, iptal ve bağlam kapanışı gövdeleri; gecikme 1/2, iki callback sırası, taşan kare kimliği, rezervasyon ve ertelenmiş kopya kimliği; başarısız/iç içe sağlayıcı çağrıları | Gerçek XeFG sağlayıcı DLL'si ve oyun sunumu; açık optional UI durumlarının çözümü |
| FFX kesinti toparlaması | Gerçek sıfırlama, dispatch, scene readback ve Signal gövdeleri; kaynak korunması, altı ısınma karesi, gönderilmemiş iş ve başarısız Signal | Fiziksel GPU görüntüsü veya toparlanma süresi |
| Canlı ayar sürekliliği | Gerçek atomik yazıcı, dosya gözlemcisi, route gate, retirement gövdeleri; Fast/Interleaved canlı geçişi ve yapısal değişim reddi | Oyundaki görsel kesinti oranı |
| Canlı ayar değerleri | Her iki belgedeki bütün tekrarlar; geçerli enum/aralık, bozuk sayılar, NaN/sonsuzluk, native yöntemlerin alternatif yazımları; UBSan ve fast-math | Sürücü üzerinde işleme |
| Resmî menü | Gerçek ImGui fare etkileşimi ve gerçek atomik ayar yazımı; sekmeler, koşullu alanlar, katman/global bağları, başarısız yayın ve eşzamanlı editör | Oyunun swapchain'inde menü çizimi veya görüntü etkisi |
| 1.04 süreklilik karşılaştırması | Mochi/XeMFG değişikliklerinin kaynak ve koşul karşılaştırması; Daniel kaynakları ve paket yükü kimlikleri | 1.04 ile R5 arasında fiziksel oyun performans eşitliği |
| Rehber tanılaması | Gerçek dışa aktarım gövdesi; geçerli/geçersiz kimlik, pending/device-lost ve post-fence ayrımı; aynı kabul ve poll davranışı | XeFG SDK'sının fiziksel sunum sonucu |
| Kaynak kimliği | Bütün resmî kaynak dosyaları, uyarlama hash'leri, kesin ürün commit'i | Çalışma anında GPU doğruluğu |
| Derleme | Ana DLL, Mochi ağ adaptörü, bütün resmî native kaynak birimleri ve bağlantı | Windows üzerinde DLL yükleme/oyun çalıştırma |
| CPU ve hata enjeksiyonu | Üretim ayar/yaşam döngüsü kodu, sahiplik, eşzamanlılık, iptal, hata ve sürüm geçişi | Fiziksel sürücünün bütün davranışları |
| Katman kaynak tahsisi | Gerçek kurulum/temizleme ve görüntü sahipliği gövdeleri; yarım tahsis, liste büyümesi, tekrar deneme ve kalan kaynak denetimi | GPU'da görüntü işleme |
| Mevcut kare üretimi | Gerçek sağlayıcı yükleyici/bağlantı kodu ve Vulkan HUD kabulü; kontrollü başarısızlık dönüşleri | Gerçek sağlayıcı DLL'si, sürücü ve oyun yürütmesi |
| Model planı | Eski/yeni derlenmiş planların boyutları, azaltma sayıları ve bütün katman kayıtları | Ağın GPU'da ürettiği görüntünün eşitliği |
| Model verileri | Yerel kaynaktan hazırlanan model ağırlıkları ve beklenen dosya kimlikleri | Görsel kalite veya FPS ölçümü |
| Shader/PAL | Resmî kayıtlar, gerçek üretilmiş komutların sözleşmesi, derlenebilir shader'lar | AMD donanımındaki tüm yürütme durumları |
| R2 shader taşıyıcısı | Gerçek accelerated SPIR-V arayüzleri ve ACO makine kodu; taşıyıcı seçimi, push ve workgroup aktarımı | RX 9070 XT üzerinde çöküşün giderildiğine ilişkin oyun kabulü |
| R2 binary önbelleği | Soğuk/sıcak çağrı, bozuk kayıt, cihaz/sürücü/derleme ayrımı, eşzamanlı yayın ve yazma hataları | Ölçülmüş fiziksel açılış süresi veya FPS kazancı |
| Eski modellerin kaldırılması | Schema110 ve eski profil göçü, resmî kalite düzeylerinin korunması, staged dosya temizliği ve rollback | Eski ve yeni modellerin görüntü bakımından eşdeğerliği |
| Kurucu | Asıl PowerShell kurucusuyla temiz kurulum, yükseltme, tekrar kurulum, geri alma, kaldırma ve bozuk paket reddi | Oyun başlatma |
| Kapsam koruması | Daniel, ANR, XeFG/MFG, yardımcı süreç ve köprü dosyalarının önceki paketle kimlik karşılaştırması | Her oyunda aynı performans |

## Raporlar

`evidence/1.1/cpu-results.json`, o kaynak commit'inin güncel CI iş akışındaki bütün test komutlarını ve çıkış kodlarını kaydeder. Komut metinleri ve günlükleri aynı dizinin `cpu/` altında bulunur. Derleme raporları kaynak manifesti ve derlenmiş dosya SHA-256 değerleriyle bağlıdır.

Kurulum raporu ayrı teslim edilir. Raporun `package_identity.critical_sha256` alanı, paketin `installer/critical-files.txt` dosyasının SHA-256 değeriyle aynı olmalıdır. Böylece test edilen paket ile kullanılan paket eşleştirilebilir. Testler bittikten sonra paket içeriği değiştirilerek eski rapor yeni dosyalara uygulanmaz.

Adres ve tanımsız davranış denetimleri, uygulanabildiği testlerde etkin kalır. Bu ortamda LeakSanitizer süreç izleme kısıtı nedeniyle çalışamadığında `detect_leaks=0` kullanımı sonuçta açıkça kaydedilir; bu koşul altında bellek sızıntısı testinden geçtiği söylenmez.

`physical_gpu_executed=false`, `game_executed=false` ve benzeri alanlar özellikle korunur. Başarılı simülasyon sayısı, gerçek oyun testi sayısı değildir.

R4→R5 yükseltme ve geri alma ayrıca yeni paket üzerinde yürütülür. Önceki R2/R3/R4 raporları tarihsel kanıttır; R5'te yeniden yürütülmüş gibi sayılmaz. Güncel kurulum matrisi ve aktif yaşam döngüsü için ayrı R5 sonuçları gerekir. Bu kurulum testleri önceden hazırlanmış, SHA-256 kimliği doğrulanmış model verilerini kullanır. Model üretimi ve girdi kökeni ayrı kanıttır; yeniden kimlik doğrulaması, modelin Windows üzerinde yeniden üretildiği anlamına gelmez.
