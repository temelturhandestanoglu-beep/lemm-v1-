# Lemmylevni 1.4.1

Bu paket, doğrulanmış 1.4.0 kaynakları üzerine yeniden uygulanan düzeltmelerin kurulum paketidir. Yeni derlenen x64 OptiScaler DLL'i ve x86 köprü DLL'leri dahildir. Mochizuki tek NR motorudur; mevcut MFG Unlocker 1.7.0.1145, XeFG 1.3.1.78, XeLL 1.3.2.10 ve `XeFGFlipQueue=off` korunur.

## Kurulum

1. Tam ZIP'i yeni bir klasöre çıkar ve oyunu kapat.
2. **KUR.bat** dosyasını aç, oyunun asıl EXE dosyasını seç.
3. Mevcut ayarları koruma ve kullanmak istediğin NR/XeMFG seçimini kurucudan yap.

**GERI-AL.bat** önceki kuruluma dönmek, **KALDIR.bat** kurulumu kaldırmak, **TANI.bat** tanılama kaydı almak içindir. Ayrıntılar `KULLANIM.md` dosyasındadır. Eski dosyaların üzerine elle DLL kopyalamak yerine kurucuyu kullan; yedekleme ve geri alma kaydını kurucu oluşturur.

NR için geçerli yerel model kaynağı gerekir. Desteklenen `nvngx_dlssnr.dll` dosyan varsa **KUR.bat** ile aynı klasöre koyabilirsin. Geçerli önceden seçilmiş kaynak bulunduğunda yeniden seçim istenmez. Kapalı model DLL'i ve ağırlıkları bu pakete dahil değildir.

## 1.4.1 düzeltmeleri

- **Derinlik:** DX9 x86, DXGI x86 ve DX11 x64 yollarında önceki kareden kalan derinlik verisi yeni kareye gönderilmez. Rota kararlılığı için mevcut 30/120 kare davranışı korunur.
- **Fast Passes:** Tek gerçek ağ değerlendirmesi yapılan yöntemde kişi koruması mevcut doğru görüntüyü seçer. Saklanan çoklu geçiş ayarı bu korumayı atlatmaz.
- **MFG:** SDK ayar işlevi geç kullanılabilir hale geldiğinde aynı seçili çarpan yeniden iletilir. Kullanıcının seçimi değiştirip geri alması gerekmez.
- **Kurucu:** Yeni kurulumda DLL'nin EXE adıyla seçilmesi ve geçersiz PE yürütme rolü reddedilir. x86 grafik API'si ile seçilen proxy'nin eşleşmesi kontrol edilir. Mevcut kurulumun geri alma/kurtarma yolu eski kayıtların doğrulamalarını korur.

Mochizuki çalışma zamanı, modeller, shader dosyaları ve MFG Unlocker değiştirilmedi. FSR entegrasyonu sonraki ayrı çalışmadır.

## Doğrulama ve sınırlar

Windows ikilileri çapraz derlendi. Kaynak davranış testleri, CPU testleri, yazılım Vulkan ve Linux üzerinde PowerShell kurulum/dosya işlemleri test edildi. Genel test toplayıcısının 82 grubunda 81 grup tamamen geçti; diğer grubun çalıştırılan kontrolleri geçti, aktif görünüm kontrolü yazılım Vulkan'ın 128 bayt push-constant sınırı nedeniyle atlandı. Ayrıntılı sonuçlar teslim edilen Test-Raporu ve Test-Kanitlari dosyalarındadır.

Fiziksel Windows, RX 9070 XT ve oyun içinde çalışma; FPS, görüntü kalitesi, 4K60 TV kare aralığı ve gecikme ölçümü yapılmadı. E-Day çökmesine ilişkin çözüm bu sürümle doğrulanmadı. Bu paket geliştirme sürümüdür.

İsteğe bağlı `NR_GRAPH_ARGS=--lazy-images` tanılama yolunda Fast görüntü yeniden bağlama konusu açıktır. Varsayılan yol bu seçeneği kullanmaz.

## Kaynak geçmişi

Taban kaynak revizyonu `715a1d4b574fa1b2feb14a74dda4a3bddb13c8bd` olan 1.4.0'dır. Önceki oturumun kaybolan `6e51fc98693d824717fbe5b7bc1ab143f09f03b2` revizyonu kurtarılamadı. Bu paket o kayıp dosyalarla eşdeğerlik iddia etmez; yukarıdaki düzeltmeler doğrulanmış tabana yeniden uygulanmıştır. Teslim edilen kaynak ve derlenen bileşenlerin revizyonları `BUILD-INFO.json` içindedir.
