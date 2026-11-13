# Lemmylevni 1.5.5

KUR.bat dosyasını çalıştırıp oyun EXE'sini ve “Kur veya yükselt” işlemini seçin.
Paketi oyun klasörünün dışında yeni bir klasöre tamamen çıkarın. Oyunu kapatın.
ANR V.B15 ve gerekli Streamline dosyaları ana kurulumla birlikte kopyalanır.
x64 oyunda oyun yanına; x86 oyunda 64 bit yardımcı işlem için OptiScaler64 altına
yerleştirilir. EK-DOSYALAR klasörüne dosya koymanız gerekmez.

Streamline için gerekli Microsoft Visual C++ 64 bit çalışma zamanı da pakettedir.
Kurulu sürüm yeterliyse atlanır; eksik/eskiyse KUR.bat Microsoft imzasını denetleyip
paketteki kurucuyu başlatır. Windows yetki isteği gösterebilir. Kurucu yeniden
başlatma gerektiğini bildirirse oyunu açmadan Windows'u yeniden başlatın.

Mevcut NR/FG seçimi ve kullanıcı ayarları taşınır. Mochizuki tek NR motorudur;
eski model varsayılanı korunur. XeMFG ve ANR ayrı FG çıkışlarıdır. ANR kullanmak
için OptiScaler menüsünden ANR özel sağlayıcısını seçin. İki ayrı giriş yolu vardır:
OptiScaler FG girişi → ANR çıkışı ve oyunun yerel FSR 3.0/3.1/4 FG girişi → ANR çıkışı.
İkinci yol, oyunun desteklenen yerel FSR FG arayüzünü sağlamasını gerektirir;
birinci yolun giriş durumu bunu doğrulamaz. Her iki yol da desteklenen D3D12
kaynak/komut kuyruğu bağlantısına bağlıdır. x86 köprüsünün varlığı DX9/OpenGL'de
yerel FSR FG desteği anlamına gelmez. ANR dosyalarının kurulmuş
olması, her donanım/API/oyunda çalıştığının kanıtı değildir.
Yerel Vulkan FSR FG giriş adapteri bu sürümde bulunmaz.

NR modeli bu ZIP'te bulunmaz. Kurucu mevcut doğrulanmış modelleri kullanır veya
yerel model kaynağını ister. Yalnız FG kurulumu NR modeli gerektirmez.

Önceki kurulumdan dönmek için KUR.bat içindeki “Önceki sürüme dön” işlemini;
paket öncesindeki dosyalara dönmek için kaldırma işlemini kullanın. Kurulum ve
geri alma aynı dosya işlemi günlüğünü kullanır.

Güncel derleme ve test kimlikleri BUILD-INFO.json, TEST-SONUCLARI.json ve
installer/release-manifest.json içindedir. Önceki sürüm kanıtları Tarihsel altındadır.
Fiziksel RX 9070 XT/oyun testi, görüntü kalitesi veya FPS artışı onayı verilmez.
Eski oyunlarda evrensel FSR yükseltme adaptörü bu sürümün kapsamı değildir.
