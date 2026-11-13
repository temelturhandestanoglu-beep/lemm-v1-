# NR sürekliliği uygulama planı

Goal: Eski oyunların son görüntü NR yolunda çıktı kaybı ile runtime geçiş bildirimini ayırmak.
Architecture: Sabit boyutlu CPU sayaçları; Context::Frame çıkışlarını RAII ile gözlemek; Türkçe panel ve 2 saniyede bir log. GPU tamamlandı iddiası yok.
Tech Stack: C++20, Direct3D12, ImGui; Clang 20.1.2 cross build.
Spec: Kullanıcının 1.3.2 onayı; sis/patlamadaki kaybı ölç, kanıt olmadan ayar değiştirme.

- [x] Kaynak ve teslim edilen 1.3.1 tabanını oku.
- [x] Kullanıcının doğruladığı Kane ek swap chain düzeltmesini taşı.
- [x] NR sayaçlarını CPU testleriyle doğrula: giriş, sonuç ayrımı, stale, context değişimi, bounded detail.
- [x] Son görüntü Frame yolunda erken çıkışları ve kayıt/gönderim sonuçlarını izle.
- [x] Reset girdilerini kılavuz/kaynak/odaklama/NR açılışı olarak ayır.
- [x] Türkçe panel ekle; model, renk, çözünürlük, kuyruğun bekleme davranışını değiştirme.
- [ ] Tam x64 derleme; export karşılaştırması; paket bütünlüğü.
- [ ] Oyunda sis/patlama kaydı: gerçek GPU erişimi yok; kullanıcı kaydı gerekli.

Review focus: birden fazla context, kaynak boyutu değişimi, eski runtime telemetri alanları, exception/erken çıkışlar, model çıktısı olmayan gönderimler. Sayaçlar tüm oyun kareleri değil Context::Frame çağrılarıdır. Atlanan dış köprü çağrıları kapsam dışındadır. Sıfır geçiş ve bilinmeyen sonuçlar NR uygulandı sayılmaz.
