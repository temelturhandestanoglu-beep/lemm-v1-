# İsteğe bağlı Boiling Filter

Son kullanıcı talebiyle, ürün dışında yapılan [65 sahne ve güç karşılaştırmasının](DENEYLER.md) ardından eklenmiştir. Sabit [OpenNR 1.0.0](https://github.com/MatheusFerreiraS/OpenNR-OptiScaler/blob/4865ca776168f9d9ecab3a7151ba009a911f0a85/OptiScaler/dlssnr/amd/BoilFilter.h) kaynağının GPL kapsamındaki Prepare ve Filter kodu OptiScaler içinde yer alır. Mochizuki motoru, ağ, Sade shader ve Silver modelleri değişmez. Önceki deney hâlâ sabit üst kaynak başlığıyla ayrı bir işte çalışır.

## Seçim

Gelişmiş NR menüsünde Mochizuki için Zamansal bölümünü açın. **Titreşim filtresi (Boiling Filter)** gücünü 0 ile 1 arasında ayarlayın. Başlangıç ve sıfırlama 0’dır. Ayarları kaydetmek seçimi kalıcı yapar. Açıkken `[DlssNr]` altındaki `MochizukiBoilFilter` anahtarı yazılır. Kapalıyken anahtar kaldırılır. Paket INI şablonu aynıdır. Sıfırda filtre için hesaplama gönderimi, GPU doku tahsisi ve GPU sinyali yoktur. Daha önce etkinleştirilmişse kaynaklar güvenle bırakılabilecekleri zamana kadar tutulabilir.

Sabit gölgede zamanla değişen NR gürültüsünü azaltmayı amaçlar. Hareketli kenarlarda iz ve ince tellerde kontrast kaybı görülebilir. 0,20 ile 0,00 arasında aynı kamerayı karşılaştırmak uygun bir ilk sınamadır. Kullanıcının önceki kare yeniden kullanma seçimini değiştirmez. Filtre o kareye ait hareket verisi istediğinden gecikmeli cevap biçimleri filtre çalışırken kısıtlanabilir. Optik akış, filtreye gerçek nesne hareketi doğruluğu sağlamaz. NR ve kare üretimi için ortak gecikme ayarlarına müdahale edilmez.

## Sıra ve kaynak ömrü

- Yükseltici öncesinde ve sonrasında AMD köprüsü, varsa çalışma ızgarasını geri getirip kişi maskesini uyguladıktan sonra filtreyi çağırır. Sunum yolunda ağ cevabı ve geri dönüşümden sonra çalışır. Artık kararlılığı ve görüntü koruması sonradır. Filtre modelin girişine veya hareket verisine yazmaz.
- Geçerli hareket, güncel NR yanıtı ve desteklenen renk yüzeyi gerekir. Eksik hareket, uygunsuz yüzey veya geçersiz güç özgün sonucu korur. Kesme, güç veya ızgara değişimi, kapatma ve geçmiş sıfırlamasından sonraki ilk kare eski düzenlemeyi kullanmaz. Renkteki değişim hareket boyunca taşınırken oyuncunun görüntüsündeki değişimden ayrıştırılır. Alfa korunur.
- Seçildiğinde iki hesaplama geçişi ve altı özel doku kullanılır. Aynı boyutlu dokular için nominal ek maliyet 44 bayt/piksel, 2560×1440 için 154,69 MiB’dir. Fiziksel VRAM veya gecikme ölçülmedi. Boyut değişiminde tüm yeni kaynaklar hazır olmadan öncekiler değiştirilmez. Geçici tepe kullanım daha yüksek olabilir.
- Sunum bağlamı mevcut kare bitiş işaretini kullanır. Oyuna ait listede kayıt hâlâ gönderim bekliyorsa yeni filtre uygulanmaz. Gerçek liste gönderildiğinde ek bir D3D12 kuyruk sinyali yalnız etkin filtre içindir. Sekiz tanımlayıcı kümesinin yeniden kullanımında ve boyut değişiminde tamamlanma denetlenir. CPU için yeni bekleme yoktur. İşaret reddi veya beklenmeyen kuyruk değişiminde aynı bağlamda tekrar kullanım engellenir. Tamamlanması kanıtlanamayan kaynaklar süreç ömrü boyunca tutulabilir.
- Ekler yalnız OptiScaler ve test hedeflerindedir. Filtreyi denemek için NVIDIA dosyası, ayrı model, deney uygulaması veya yeni DLL gerekmez. [Silver Optimized için #503](GHOST-503.md) ayrıca açılabilir. #502 araştırması ürün dışında kalır.

## Denetimler

`boil_filter222.py` sabit HLSL’yi, 1.000 gönderimi, paralel bildirimleri, sinyal reddini ve yüzey sınırlarını denetler. `boil_pass222.py` güç ve geçmiş geçişlerini sınar. `xefg_scene_config222.py` ve `nr_menu218.py` kayıt ve menü davranışını kontrol eder. Windows hareket işi `tests/lab222/boil.cpp` dosyasını **LEMMY_BOIL_PRODUCT** ile derleyerek 13 sahne, beş seçim ve ayrıca 64 geçişte gönderim sayısını, kapalı durum eşitliğini, geçmişi, hareket kaybını ve alfayı sınar. Sabit üst kaynak deneyi ayrı çalışır. Fiziksel kartta gerçek görüntü ve maliyet kabulü gereklidir.
