LEMMYLEVNI 1.0

CYBERPUNK DÜZELTMELERİ VE 32 BİT KURULUM

1. Daniel ile XeFG/XeLL modülleri ASI'nin ilk SDK seçimi öncesinde yüklenir.
   ASI'nin oyunun eski DLL çiftine bağlanması önlenir. XeFG ve XeLL üzerindeki
   kilit açma yamalarının ikisi de MFGUnlocker.asi'ye bırakılır.
   Ortak XeLL düzeltmesi Mochi'yi de kapsar; normal ASI yöntemi korunur.
2. Native FFX kare hazırlığı, GPU işi kaydedilmeden reddedilirse sonraki
   uygun kareyi kilitlemez. Kaydedilmiş işler fence/reset kurallarıyla korunur.
3. Daniel Fast, geçerli PRE/POST ve gerçek geçiş koşullarını açıkça bildirir.
   Genel Ayarları Kaydet düğmesi Daniel Fast ayarlarını da kaydeder.
4. Çalışan FG yolu ile sonraki açılış seçimi ayrılır; gereken yeniden
   başlatma ve FSR 3.1 FG girdisinin anlamı menüde açıklanır.
5. Birleşik kurucu 32 bit DX9, DX10/11 ve OpenGL oyunlarında doğru proxy'yi
   oyun yanına, Daniel/Mochi ve normal ASI/XeFG çalışma dosyalarını
   OptiScaler64 klasörüne yerleştirir. İki motor aynı kurulumda hazırlanır.

KURULUM

Oyunu kapatın. Tam arşivi oyun dışında yeni bir klasöre çıkarın. KUR.bat
ile oyunun gerçek EXE'sini seçin; başlangıç motoru Daniel olabilir.
İki motor birlikte hazırlanır. Önceki yerel model/NeuralHub dosyalarını silmeyin.

32 bit oyunda API kesin belirlenemezse DX9, DX10/11 veya OpenGL seçimi gerekir.
Motor, Fast ve FG ayarları OptiScaler64 içindedir. 32 bit Vulkan, DirectX 8 ve
HDR için bu köprüden destek sonucu çıkarılmamalıdır. 64 bit Windows gerekir.

Bu kişiye özel dağıtımın profiles/Cyberpunk2077 dizinindeki hazır INI'ler,
gönderilen mevcut ayar dosyalarından üretilmiştir. Kurulumdan SONRA, o dizindeki
UYGULAMA.txt adımlarını izleyin. Bu profil başka oyunlar için kullanılmaz.

1.0-KULLANIM.txt kullanım ve gerçek çalışma belirtilerini açıklar.
1.0-32-BIT-KULLANIM.txt 32 bit kurulumunu ve destek sınırlarını açıklar.
1.0-DOGRULAMA.txt derleme, test ve arşiv kontrollerini listeler.
H001–H026 belgeleri geçmiş sürüm kayıtlarıdır; güncel yönergeler 1.0'dir.

Bu ortamda Windows GPU/oyun çalıştırması yapılmadı. CPU/API sınır testleri ve
temiz derleme, Cyberpunk'ta ölçülmüş FPS veya görünür Fast etkisi değildir.
