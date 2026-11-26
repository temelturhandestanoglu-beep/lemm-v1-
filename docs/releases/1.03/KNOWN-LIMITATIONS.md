# 1.03 rc1 açık sınırları

Bu dağıtım stabil final kabulü taşımaz. Raporda istenen Windows/RX 9070 XT, üç oyundaki karşılaştırma, gerçek ekran sınıflandırması, her oyunda 60 dakika koşu ve sürücü/TDR denetimi burada çalıştırılmadı. Fiziksel FPS kazancı, ghosting giderilmesi, beklenmeyen tek kare oranının %1 altında olması ve her normal Present'in 100 ms altında kalması doğrulanmış değildir.

**Özel FSR4 otomatik pozlamanın normal çoklu-list ilerlemesi açık kalmıştır.** Lineer renkli bu yol tek temporal history/exposure kaynağı kullanır. Önceki oyun listesi replay edilebilirken farklı listedeki yazma güvenli kabul edilmez. İki/üç listeli normal kullanımda da işlem reddedilebilir; boş veya eski pozlama ile SDK dispatch yapılmaz. D3D12 NGX üst girişi bu sonucu `NVSDK_NGX_Result_Fail` olarak oyuna döndürür. Doğrulanmış gerçek-kare fallback'i yoktur ve oyunun bu hataya tepkisi ölçülmedi. Bu durum yalnız donanım kabulü eksikliği değildir; gerçek queue/Execute/replay sırasını taşıyan ek temporal tasarım gerektirir. Bu yol için stabil güncelleme iddiası yoktur.

NeuralHub v0.10.0-pre.1 kapalı vendor hostu kendi compute hazırlığını ilk gerçek Present içinde açar. Kontrolümüzdeki NGX Init, NR model/PSO ve geometri hazırlığı işçiye taşınmıştır. Vendor içindeki bu son başlangıç yolu için desteklenen model-ready/pre-open API bulunmadı. Sahte Present veya özel RVA çağrısı eklenmedi.

Daniel'in taşıyıcısı süreç genelinde tek etkin bağlam sunar. İlk canlı kaynak sahibi korunur; ikinci kaynak veya cihaz, ana kaynağın hazırlığını bozmak yerine gerçek kareyi geçirir. Gerçek sahip güvenle emekli olduktan sonra devir yapılabilir. Mochizuki kaynakları ayrı ve sınırlı bağlam yuvaları kullanır. Eski D3D11 köprüsünün ortak geçiş dokusu da ilk canlı kaynağa bağlı kalır. Bu davranış, vendor'ın eşzamanlı bağımsız Daniel bağlamlarını desteklediği anlamına gelmez.

Streamline resource-state alanları API çağrısının beyan ettiği durumdur; bağımsız bütün barrier'ları izleyen bir sürücü trace'i değildir. Adapter descriptor nesli, kapalı SDK'nın tüm özel descriptor heap nesillerini kanıtlamaz. SDK başarılı dönüşü veya vendor sunum sayacı fiziksel ekranda gösterilmiş kare sayısı değildir.

Gözlenen native/proxy kayıtlar ve dönüştürülen shader yardımcıları gerçek gönderim, descriptor/CB değişmezliği ve tekrar gönderim ömrüyle korunur. Buna rağmen dış command-list'in gözlenmeyen arayüzü veya kamuya açık tüketim sözleşmesi bulunmayan private vendor işi tamamlandı sayılamaz. Yaşa bakarak serbest bırakma yerine sınırlı karantina ve etkilenen işte ret uygulanır. Böyle girdilerde bellek, canlı cihazın ömrü boyunca tutulabilir ve baskı sınırında etkilenen yeni tahsis reddedilebilir.

Sınırlı havuzlar bütün oyunların kuyruk derinliğine sınırsız yetişme vaadi değildir. Oyun çok sayıda kapanmış listeyi yeniden gönderilebilir halde tutarsa helper descriptor/çıkış havuzu dolabilir. Kaynaklar korunur; ilgili işlem reddedilir. Ortak takip tablosunda 512 yuva, dönüştürülen yardımcı çıkış havuzlarında dört yuva vardır. Boş kayıt bilgisi geri kazanılabilir; canlı GPU işi atılmaz. Orijinal helper referanslarını ayrı işçi bırakır, ancak kapalı SDK içindeki her native COM çağrısının bloklamadığı iddia edilmez.

Reddedilen her işlem yalnız bir ek FG karesinin atlanması anlamına gelmez. Zorunlu upscaler büyütme/çıktı geçişinde tam boyut, format, cihaz ve state eşleşmesi varsa güncel gerçek girdi kopyalanabilir. Boyut değiştiren zorunlu dönüşüm yapılamıyorsa tam çıktı başarıyla üretildi denmez; NGX hata sonucu oluşabilir. Geçici ret, kullanıcının OutputScaling veya RCAS ayarını kendiliğinden kapatmaz.

Canlı selector'da inşası/Dispatch çağıranı bulunmayan eski `DlssNr_Dx12` private NGX yolu, kaynak yaratmadan ve tarihsel yaşa göre bırakma koduna ulaşmadan açık nedenle reddedilir. Bu eski sınıfın özel tüketim sözleşmesi tamamlandı sayılmamıştır. Aktif pre-SR StageInputSurface, AmdBridge ve Daniel/Mochizuki NR yolları bu retle kapatılmaz.

Yerel oyun motion/depth görünümü yalnız gerçek kaynak, exact kimlik, doğru lifetime ve kullanılabilir biçim kanıtıyla çizilebilir. ONLY_NOW kaynağına callback bittikten sonra yalnız AddRef tutuldu diye yeniden erişilemez. Kaynağı olmayan veya geçersiz görünüm eksik veri olarak kalır.

100/250/1000 ms sentetik gecikmeler, düşük güven ve host ölümü CPU sınırlarında test edilir. Bu testlerden fiziksel sürücü davranışı çıkarsanmaz. WARP aracı derlenmiş olması Windows'ta çalıştığı anlamına gelmez.
