# Lemmylevni 1.04 — yayınlanmamış çalışma

**Teslim engelli.** Kullanıcının “bunları çözmeden bir şey çıkarma” talimatı geçerlidir. Son teslim edilen sürüm 1.03 rc1'dir. Bu kaynak dalındaki düzeltmeler yeni bir ürün teslimi veya sürüm adayı onayı oluşturmaz. Güncel öncelikler XeMFG açılınca yaşanan sunum hızı düşüşü ve Black Flag Resynced'de Daniel Dispatch istisnasıdır. 27 Kasım yeni günlükleri Mochi'nin hazır çalıştığını ve Space Marine'de ANR yolunun girdileri işlediğini gösterir. F5 akıcılığı kullanıcının isteğiyle öncelikten çıkarılmıştır. Güncel durum `UNRELEASED-LOG-FIXES.md` içindedir.

Bu çalışma, 1.03 rc1 üzerine rapordaki kaynak ömrü, gönderim, başlangıç ve derleyici hata yollarını düzeltir. Tam NR paketi ve tek KUR girişi korunur. Fiziksel Windows/RX 9070 XT oyun kabulü tamamlanmamıştır. Aşağıdaki kurulum bilgileri paket sözleşmesini açıklar; bu dal için yeni paket yayımlandığı anlamına gelmez.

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
- Emekli swapchain sahibi yeniden Claim/Present/Frame üretemez; bekleyen GPU kaynakları kanıtlı tamamlanmaya kadar korunur.
- ACO push aralığı sürücüye ulaşmadan denetlenir. Desteklenen base FP8 modellerinde derleyici uyumsuzluğu, aynı ayarlarla tek bir native derleyici yeniden denemesine izin verir.
- İlk Daniel NR çağrısı ayrı ölçülür. İzlenen GPU kopyalarının tepe belleği, yenileme ve ret sayaçları tanılamaya eklendi.

FG sağlayıcı değişimi yeniden başlatma gerektirir. Desteklenen mevcut canlı NR geçişi korunur. Ayrıntılar 1.04-YENILIKLER.md, RAPOR-KAPSAMI.md ve KNOWN-LIMITATIONS.md içindedir. Önceki 5910e77 kaynağının iç derleme/kurucu doğrulamaları bu sonraki dalın tam paket veya fiziksel kabul sonucu değildir. Bu dal için başarılı teslim makbuzu oluşturulmamıştır.
