# Lemmylevni 1.03 rc1 — NR dahil

Bu paket 1.03 sürüm adayıdır. Raporun yazılım düzeltmelerini ve doğrulama araçlarını içerir. Fiziksel Windows/RX 9070 XT oyun kabulü tamamlanmadı; stabil final değildir.

Özel FSR4 otomatik pozlama yolunda farklı, hâlâ replay edilebilir oyun komut listeleri kaynak çatışması nedeniyle işlem reddine ve NGX hata sonucuna yol açabilir. Bu yolun normal çoklu-list ilerlemesi açık kod işi olarak kalmıştır; gerçek-kare fallback'i doğrulanmış değildir. Ayrıntı KNOWN-LIMITATIONS.md ve RAPOR-KAPSAMI.md içindedir.

## Kurulum

1. ZIP'in tamamını ayrı bir klasöre çıkarın.
2. KUR.bat ile oyunun gerçek çalıştırılabilir dosyasını seçin. Mimari ve DXGI/D3D9/OpenGL yönlendirmesini kurucu belirler.
3. Mevcut kurulumun yükseltme/yedekleme işlemini kurucuya bırakın. Aynı klasörde farklı sürümlerin DLL'lerini elle karıştırmayın.
4. Mevcut INI, kullanıcı model yolu ve bağımsız NR profilleri korunur. Geri alma için aynı kurucunun geri alma işlemi kullanılır.

Mochizuki, Daniel ve paket kapsamındaki tüm mevcut NR/model bileşenleri korunur. Ekler/NeuralHub-NR içindeki NVIDIA bileşenleri önceki dağıtımdaki ayrı yerleşimini korur. Oyun seçimi yapılmadan DLL'ler oyun dizinine kopyalanmaz.

## Değişen davranış

- x86 oyun aktarımı normal Present için 75 ms yumuşak ve 200 ms kesin sağlık sınırı kullanır. Geç yanıt eski kaynakları kapatabilir; yeni kare üretilmiş sayılmaz.
- NR motoru/modeli değişirken yeni iş durur, eski GPU işi ve kaynakları emekli edilir, yeni nesil hazırlanır. Yeni modelin gerçek çıktı kanıtı gelene kadar hazır bildirimi verilmez.
- F5 hareketi, güven örneği ve gerçek üretici fence'i aynı kare kimliğine göre kontrol edilir. Belirsiz veya geç girdide gerçek kareye dönülebilir.
- Present sahibi ve swapchain nesli gerçek native sınırda izlenir. İç SDK devamları ile ikinci bağımsız Present birbirinden ayrılır.
- Türkçe kare/kaynak paneli ve yedi GPU tanılama görünümü eklenmiştir. Girdisi bulunmayan görünüm eksik veri olarak gösterilir.

FG sağlayıcı değişimi yeniden başlatma gerektirir. NR değişimleri desteklenen mevcut canlı geçiş yolunu kullanır. Render çözünürlüğü, model seçimi, pass sayısı, Reset Warm-up ve Fast seçenekleri kendiliğinden düşürülmez.

Açık sınırlar KNOWN-LIMITATIONS.md, rapor eşlemesi RAPOR-KAPSAMI.md, kanıt kapsamı OLCUM.md dosyasındadır.
