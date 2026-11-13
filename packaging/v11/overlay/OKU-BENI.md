# Lemmylevni 1.1

**Geliştirme teslimi.** Çekirdek, Mochizuki çalışma zamanı ve x64 yardımcı host
bu teslimin kaynaklarından Windows için çapraz derlenmiştir. Gerçek Windows
kurulumu, RX 9070 XT ve oyun üzerinde kabul testleri tamamlanmamıştır.
Bu paket kararlı sürüm veya ölçülmüş FPS/gecikme kazanımı olarak sunulmaz.

Başlangıç dosyası: **KUR.bat**.

Bu teslimde yeni: **Kaynak ayrıntısını koru** seçeneği, Mochizuki'nin işlenmiş
sonucundaki yerel parlaklık ayrıntısını aynı karenin kaynak görüntüsüyle
karşılaştırır ve ayrışan ince yapıya sınırlı bir düzeltme uygular. Modelin renk
oranları korunur. Seçenek başlangıçta kapalıdır; ilk uygulama yalnız yerel
DirectX 12 Present yolunda, doğrulanmış SDR kodlamasıyla çalışır. Diğer yollar
ve HDR için etkin destek iddiası yoktur. Yeni model, ek ağ geçişi veya LUT
değildir; yüz kalitesi ve hareketli görüntü kazanımı henüz ölçülmemiştir.

Film renk ve ton 33³ LUT'u, kullanıcı katmanları ve düzenlemeyi koruyan geri
alma önceki teslimden korunur. Lecram/ShortFuse kapalı ikilileri eklenmemiştir;
gösterimle aynı görünüm iddia edilmez. Önceki iptal edilmiş
Doğal/Sinematik/Yoğun NR önayarları eklenmemiştir.

Kurulum, mod seçimi, model hazırlama, bileşen güncelleme, önceki sürüme dönüş
ve destek sınırları için **KULLANIM.md** dosyasını okuyun.
Gerçek oyun karşılaştırmasının koşulları **NR-GORSEL-KABUL.md** dosyasındadır.

Tek sinir ağıyla görüntü işleme motoru Mochizuki NR'dir. XeMFG bağımsız
kurulabilir. MFG Unlocker 1.7.0, XeFG 1.3.1.78 ve XeLL 1.3.2.10 korunur.
Model ağırlıkları pakete dâhil değildir; gerekirse doğrulanmış yerel model
kaynağından hazırlanır. OpenRR bu pakette desteklenmez.

Derleme ve dosya kimlikleri `BUILD-INFO.json`, dosya bütünlük listesi
`installer/critical-files.txt` içindedir. Bileşen/kurulum testleri, gerçek
Windows oyun ve GPU ölçümünün yerine geçmez. Sürümün son doğrulama kapsamı
teslimattaki **Lemmylevni-1.1-Test-Raporu.md** dosyasında açıklanır.
