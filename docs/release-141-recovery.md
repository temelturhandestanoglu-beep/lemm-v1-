# Lemmylevni 1.4.1 kurtarma sürümü

Doğrulanmış taban: 715a1d4b574fa1b2feb14a74dda4a3bddb13c8bd. Kaynak ZIP SHA-256: 2a1ef9860740ce9a0d7c745c67fa2b4129b926d1ed322e1447139c734889ca63.

Önceki oturumun 6e51fc98693d824717fbe5b7bc1ab143f09f03b2 revizyonlu 1.4.1 dosyaları kurtarılamadı. Bu sürüm o revizyonla eşdeğerlik iddia etmez; doğrulanmış 1.4.0 üzerine aşağıdaki düzeltmeler yeniden uygulandı.

- Üç derinlik yolunda yalnız güncel karede elde edilmiş veri gönderilir; 30/120 karelik rota histerezisi korunur.
- Fast tek geçişte kişi koruması gerçek değerlendirme sayısına göre mevcut sonucu seçer.
- OpenGL/Vulkan MFG isteği, SDK setter'ı kullanılabilir olduğunda aynı ayar değişmeden de iletilir.
- DLL'nin EXE adıyla kurucuya verilmesi ve yürütülebilir PE bayrağı eksikliği reddedilir.
- 32-bit grafik API ve proxy eşleşmesi kurulumdan önce doğrulanır.

Mochizuki model/runtime ve shader dosyaları değiştirilmedi. MFG Unlocker 1.7.0, XeFG/XeLL ve x86/x64 taşıma mimarisi korunuyor. FSR entegrasyonu ayrı sonraki çalışmadır.

Kanıt kapsamı: CPU davranış testleri, üretim gövdesi testleri, yazılım Vulkan, Windows çapraz derleme ve kurulum dosya işlemleri. Fiziksel Windows/RX9070XT/oyun çalıştırması yoktur. Evrensel uyumluluk, FPS kazancı veya E-Day düzeltildi iddiası yoktur.

Bilinen ayrı sınır: isteğe bağlı NR_GRAPH_ARGS=--lazy-images tanılama yolunda Fast görüntü yeniden bağlama incelemesi açık. Varsayılan üretim yolu bu tanılama seçeneğini açmaz.
