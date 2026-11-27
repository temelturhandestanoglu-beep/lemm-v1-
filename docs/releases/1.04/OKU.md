# Lemmylevni 1.04 rc1 — deneme adayı

**Kullanıcı talebiyle hazırlanmış deneme adayı.** Kullanıcının 27 Kasım 2026 tarihli “O zaman çıkar madem bakalım düzelmiş mi.” talimatı bu adayın teslimine izin verir. Önceki sürüm 1.03 rc1'dir. XeMFG açılınca yaşanan sunum hızı düşüşü ve Black Flag Resynced'de Daniel Dispatch istisnası için kaynak düzeltmeleri vardır; yeni adayın oyun içi FPS ve NR görüntü sonucu henüz ölçülmemiştir. 27 Kasım günlükleri Mochi'nin hazır çalıştığını ve Space Marine'de ANR yolunun girdileri işlediğini gösterir. F5 akıcılığı kullanıcının isteğiyle öncelikten çıkarılmıştır. Güncel inceleme `UNRELEASED-LOG-FIXES.md` içindedir.

Bu aday, 1.03 rc1 üzerine rapordaki kaynak ömrü, gönderim, başlangıç ve derleyici hata yollarını düzeltir. Tam NR paketi ve tek KUR girişi korunur. Fiziksel Windows/RX 9070 XT oyun kabulü tamamlanmamıştır; stabil final onayı yoktur. Paketin kesin kaynak kimliği ve aynı kaynağa bağlı derleme/test sonuçları `SOURCE_REVISION.txt`, `BUILD-INFO.json` ve `TEST-SONUCLARI.json` içinde yer alır.

## Kurulum

1. ZIP'in tamamını ayrı bir klasöre çıkarın.
2. KUR.bat ile oyunun gerçek EXE dosyasını seçin.
3. Kurucu mevcut kurulumu ve yükseltme/yedekleme işlemini yönetir. Farklı sürümlerin DLL'lerini elle karıştırmayın.
4. Geri almak için GERI-AL.bat kullanın. KALDIR.bat modun kurduğu dosyaları kaldırır.

1.03'ten yükseltme, geri alma ve yeniden uygulama gerçek önceki paketin byte kimliğiyle doğrulanır. Mevcut INI, özel model yolları, bağımsız NR profilleri, Fast ve Reset Warm-up tercihleri korunur. Model, kalite, render çözünürlüğü ve pass sayısı otomatik düşürülmez.

## Bu sürümde

- FSR4 özel otomatik pozlama, ayrı fiziksel Data/Exposure yuvaları ve gerçek Execute sırasında sıralanan temporal geçmiş kullanır. Geçerli kuyruk senkronizasyonunda eski listenin replay edilmesi başka kaydın Data/Exposure yuvasını kullanmaz; tamamlanması kanıtlanamayan hata sınırları KNOWN-LIMITATIONS.md içinde açıklanır.
- AE hazırlığı başarısızsa desteklenen mevcut renk/çıktı yolu gerçek kareyi üretir. Eksik veya eski exposure başarılı FSR girdisi olarak sunulmaz. SDK güncellemesi atlanırsa yalnız sonraki başarılı FSR güncellemesinde bir kez history reset uygulanır; normal akışın reset davranışı korunur.
- Proxy factory ve swapchain dönüşümleri yeni COM sahibini tutmadan eskisini bırakmaz.
- Aynı gönderimin hook katmanlarından iletilmesi tek sayılır; gerçekten farklı iç içe gönderimler korunur.
- Açık query, predication, render pass ve güvensiz bundle durumlarında NR split uygulanmaz; sonraki güvenli kayıtta toparlanır.
- XeFG/XeLL yarım başlangıcı, export denetimi ve ReShade gerçek aygıt eşlemesi sertleştirildi.
- XeFG sunum sahipliği pacing ve yerel mutex beklemesinden sonra alınır. Aynı canonical owner üzerindeki SDK işlemi ve fiziksel Present ayrı rollerle yürür; yeniden giriş ve generation doğrulamaları korunur.
- Daniel'in iç içe komut gönderimleri ortak recursive gönderim kilidiyle sıralanır. Gerçek hostun ilk NR çıktısının başarıyla üretildiği henüz ölçülmemiştir.
- Emekli swapchain sahibi yeniden Claim/Present/Frame üretemez; bekleyen GPU kaynakları kanıtlı tamamlanmaya kadar korunur.
- ACO push aralığı sürücüye ulaşmadan denetlenir. Desteklenen base FP8 modellerinde derleyici uyumsuzluğu, aynı ayarlarla tek bir native derleyici yeniden denemesine izin verir.
- İlk Daniel NR çağrısı ayrı ölçülür. İzlenen GPU kopyalarının tepe belleği, yenileme ve ret sayaçları tanılamaya eklendi.

FG sağlayıcı değişimi yeniden başlatma gerektirir. Desteklenen mevcut canlı NR geçişi korunur. Ayrıntılar 1.04-YENILIKLER.md, RAPOR-KAPSAMI.md, UNRELEASED-LOG-FIXES.md ve KNOWN-LIMITATIONS.md içindedir. Önceki kaynaklara ait sonuçlar yeni adayın doğrulaması yerine kullanılmaz; adayın teslim kaydı kendi kaynak ve arşiv kimliğine bağlıdır. Aday teslimi fiziksel oyun kabulü anlamına gelmez.
