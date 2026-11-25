# Lemmylevni 2.3.8.2 doğrulama sınırları

Son ürünün derleme, CPU ve kurucu kabulü aynı kaynak kimliğine bağlı
paket ve teslim makbuzlarından okunur; koşullar **OLCUM.md** içindedir.
Test edilen kod koşulu ile gerçek oyun sonucunun kapsamları ayrıdır. Fiziksel RX 9070 XT
üzerinde FPS, kare zamanı, gecikme, görüntü kalitesi ve monitör sunumu
henüz bu sürüm için kanıtlanmış değildir.

F5 + FG için başlangıç hazırlığı ile sürekli FPS kaybı ayrı sorunlardır.
Geçici kılavuz kesintisinde kaynak ömrünün korunması, geçersiz kılavuzun
kabul edileceği anlamına gelmez. Yabancı aygıt/kare, resize ve yaşam döngüsü
sınırları ayrıca denetlenir. XeFG'nin hazırlık sonucu kendi bağlamında
raporlanır; başka sağlayıcının çalıştığı oturumdan Daniel MFG'nin başarılı
başlangıcı çıkarılamaz. Daniel değişiklikleri sınırlı aşama tanısı ve doğru
DLL yükleme hata kodunu sağlar; capability veya sticky-failure kapıları
gevşetilmemiştir. HostReady, modelin GPU'da çalıştığını göstermez.

Black Flag Resynced kayıtlarında Daniel NR'nin gerçek kayıt yolunda
başarısızlık ve düzenli uzun çağrı aralıkları görülür. İptal edilmiş
pre-SR slotunun motor geçişini bekletmesi kaynakta yeniden üretilip
düzeltilmiştir; o iptal olayının bu oyun oturumunda gerçekleştiği eski
kayıtta gösterilmediği için bütün donmaların aynı nedenle oluştuğu iddia
edilmez. İlk model hazırlığının süresi ile GPU işinin tamamlanması ayrı
gözlemlerdir.

Daniel'in hiç gönderilmeyen hazırlık dispatch'i kaldırılmıştır. Bu
onarımın üretim fonksiyonlarıyla CPU regresyonu ve sabit host üzerinden
statik protokol incelemesi vardır. Eski logda görülen yaklaşık 0,64
saniyelik aralıkların tamamının bu tek mekanizmadan kaynaklandığı veya
gerçek oyundaki bütün NR model geçişlerinin sorunsuz olduğu bu kanıtla
kesinleştirilmez. Taşıyıcının hazırlanması gerçek NR çıktısı değildir.

Gerçek/üretilmiş kare rolü, üretici kanıtı yokken yalnız çarpan veya tekrar
eden kimlikten kesinleştirilmez. Bilinmeyen rol bilinmeyen kalır. Özel rol
adaptörleri yalnız doğrulanmış paket DLL'lerini kabul eder; yeni Streamline
adaptörü D3D12 yoluna aittir. Vulkan handle'ı bu DXGI sözleşmesine sokulmaz.
2.3.8.2 kare rolü düzeltmesinin CPU regresyonları ile fiziksel Anti-Lag 2
gecikme ölçümü ayrı kabul kapsamlarıdır; fiziksel gecikme kazancı iddiası
yoktur.

Daniel hızlı geçişler mevcut, kullanıcı tarafından seçilen yaklaşık
filtredir. Normal ağ geçişleriyle aynı görüntü iddiası taşımaz. Kapalı Fast,
seçili model, kalite, normal geçiş sayısı ve NR çözünürlüğü bu düzeltmelerin
gizli performans ayarı yapılmaz. Filtrenin sRGB/SDR, kare kimliği ve kaynak
ömrü koşulları korunur. INI'nin yazılıp geri okunması, gerçek vendor hostun
aynı anda o ağı kullandığına dair fiziksel ölçüm değildir.

KUR dosya işlemlerini ve model indeksini sınar. Hostun Windows'ta ilk kez
hazırlanması ve ağırlıkların GPU'da açılması ayrı çalışma ortamı gerektirir.
Açık DataPath içinde eksik model kaydı ilgili işlevi engeller. Daniel NR
0.10.0-pre.1 hostunu ister; açık seçilmiş 0.9.0-pre3 yalnız FG içindir.

Eski oyunların FSR final-image yolu gerçek sahne derinliği ve görüntüden
tahmin edilen hareketi kullanır; derinlik yoksa dispatch yapmaz. HUD içeren
son görüntüden hesaplanan hareket, oyun motorunun kendi vektörleri değildir.
API ve sağlayıcı sınırları **FG-UYUMLULUK.md** dosyasında açıklanır.
