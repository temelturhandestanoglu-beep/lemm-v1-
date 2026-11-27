# Lemmylevni 1.04 rc2 — Daniel NR deneme adayı

Bu adayın odağı Daniel'in aralıklı NR çıktısıdır. Kullanıcı 27 Kasım 2026 tarihli son geri bildiriminde XeFG ve diğer yolların çalıştığını bildirdi. Taban, kullanıcıya teslim edilmiş **1.04 rc1 / fab212075782a749a39608a410ffc29a0f935253** kaynağıdır.

Daniel daha önce, GPU'ya gönderilmiş önceki işin tamamlanmasını görmeden yeni kareyi kaydetmiyordu. Bu aday aynı kuyrukta en fazla üç ayrı çalışma alanı tutar. Her işin girdileri, gerçek host kopya kaynağı, çıktı dokusu ve descriptor'ları kendi producer + effects tamamlanma işaretine kadar korunur. Normal kayıt yoluna CPU fence beklemesi eklenmez. Güncel kare kanıtı olmayan eski NR çıktısı yeni kareye taşınmaz.

Kullanıcının rc1 Black Flag günlüğünde son Daniel süreci 1.922 kaydı ve GPU ilerlemesini tamamlıyor; sorun hiç başlamama değil, süreklilik. Yeni adayın gerçek oyundaki süreklilik sonucu henüz ölçülmedi. Kaynak düzeltmesi, kontrollü kuyruk/ömür testleri ve gerçek oyun sonucu ayrı kanıtlardır. Kesin kaynak ve doğrulama kimlikleri `SOURCE_REVISION.txt`, `BUILD-INFO.json` ve `TEST-SONUCLARI.json` içindedir.

## Kurulum

1. ZIP'in tamamını ayrı bir klasöre çıkarın.
2. KUR.bat ile oyunun gerçek EXE dosyasını seçin.
3. Kurucu mevcut kurulumu ve yükseltme/yedekleme işlemini yönetir. Farklı sürümlerin DLL'lerini elle karıştırmayın.
4. Geri almak için GERI-AL.bat kullanın. KALDIR.bat modun kurduğu dosyaları kaldırır.

Teslim edilmiş 1.04 rc1'den rc2'ye güncelleme, geri alma ve yeniden uygulama gerçek önceki paketin byte kimliğiyle doğrulanır. Mevcut INI, özel model yolları, bağımsız NR profilleri, Fast ve Reset Warm-up tercihleri korunur. Model, kalite, render çözünürlüğü ve pass sayısı otomatik düşürülmez.

## rc2 kapsamı

- Üç slot doluysa, bir kayıt henüz gönderilmemişse veya nesil değişiyorsa yeni Daniel işi güvenli biçimde ertelenir.
- Model, boyut, cihaz ve kuyruk değişimi bütün canlı işleri bekler; Signal hatası ve aygıt kaybında belirsiz kaynaklar bırakılmaz.
- Daniel FG hostu da etkinse önceki tek iş sıralaması korunur. XeFG seçimi bu koşulu açmaz.
- Dönüşüm kaynakları arka planda hazırlanır; bütün alanların bellek hesabına dönüşüm çıktıları da katılır. Bellek yalnız bir veya iki tam alana yetiyorsa o kapasite kullanılır; kalite düşürülmez.
- Günlük, havuz doluluğunu, gönderilmemiş işi ve nesil geçişini gerçek kayıt hatasından ayırır.

## rc1 tabanından korunan değişiklikler

- FSR4 özel otomatik pozlama, ayrı fiziksel Data/Exposure yuvaları ve gerçek Execute sırasında sıralanan temporal geçmiş kullanır. Geçerli kuyruk senkronizasyonunda eski listenin replay edilmesi başka kaydın Data/Exposure yuvasını kullanmaz; tamamlanması kanıtlanamayan hata sınırları KNOWN-LIMITATIONS.md içinde açıklanır.
- AE hazırlığı başarısızsa desteklenen mevcut renk/çıktı yolu gerçek kareyi üretir. Eksik veya eski exposure başarılı FSR girdisi olarak sunulmaz. SDK güncellemesi atlanırsa yalnız sonraki başarılı FSR güncellemesinde bir kez history reset uygulanır; normal akışın reset davranışı korunur.
- Proxy factory ve swapchain dönüşümleri yeni COM sahibini tutmadan eskisini bırakmaz.
- Aynı gönderimin hook katmanlarından iletilmesi tek sayılır; gerçekten farklı iç içe gönderimler korunur.
- Açık query, predication, render pass ve güvensiz bundle durumlarında NR split uygulanmaz; sonraki güvenli kayıtta toparlanır.
- XeFG/XeLL yarım başlangıcı, export denetimi ve ReShade gerçek aygıt eşlemesi sertleştirildi.
- XeFG sunum sahipliği pacing ve yerel mutex beklemesinden sonra alınır. Aynı canonical owner üzerindeki SDK işlemi ve fiziksel Present ayrı rollerle yürür; yeniden giriş ve generation doğrulamaları korunur.
- Daniel'in iç içe komut gönderimleri ortak recursive gönderim kilidiyle sıralanır. Son rc1 saha kaydında Daniel GPU işleri tamamlanmaktadır; rc2 sürekliliği ayrıca doğrulanmalıdır.
- Emekli swapchain sahibi yeniden Claim/Present/Frame üretemez; bekleyen GPU kaynakları kanıtlı tamamlanmaya kadar korunur.
- ACO push aralığı sürücüye ulaşmadan denetlenir. Desteklenen base FP8 modellerinde derleyici uyumsuzluğu, aynı ayarlarla tek bir native derleyici yeniden denemesine izin verir.
- İlk Daniel NR çağrısı ayrı ölçülür. İzlenen GPU kopyalarının tepe belleği, yenileme ve ret sayaçları tanılamaya eklendi.

FG sağlayıcı değişimi yeniden başlatma gerektirir. Desteklenen mevcut canlı NR geçişi korunur. Ayrıntılar 1.04-YENILIKLER.md, RAPOR-KAPSAMI.md, UNRELEASED-LOG-FIXES.md ve KNOWN-LIMITATIONS.md içindedir. Önceki kaynaklara ait sonuçlar yeni adayın doğrulaması yerine kullanılmaz; adayın teslim kaydı kendi kaynak ve arşiv kimliğine bağlıdır. Aday teslimi fiziksel oyun kabulü anlamına gelmez.
