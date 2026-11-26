# 1.03 rc1 açık sınırları

Bu dağıtım stabil final kabulü taşımaz. Raporda istenen Windows/RX 9070 XT, üç oyundaki karşılaştırma, gerçek ekran sınıflandırması, her oyunda 60 dakika koşu ve sürücü/TDR denetimi burada çalıştırılmadı. Fiziksel FPS kazancı, ghosting giderilmesi, beklenmeyen tek kare oranının %1 altında olması ve her normal Present'in 100 ms altında kalması doğrulanmış değildir.

NeuralHub v0.10.0-pre.1 kapalı vendor hostu kendi compute hazırlığını ilk gerçek Present içinde açar. Kontrolümüzdeki NGX Init, NR model/PSO ve geometri hazırlığı işçiye taşınmıştır. Vendor içindeki bu son başlangıç yolu için desteklenen model-ready/pre-open API bulunmadı. Sahte Present veya özel RVA çağrısı eklenmedi.

Daniel'in taşıyıcısı süreç genelinde tek etkin bağlam sunar. İlk canlı kaynak sahibi korunur; ikinci kaynak veya cihaz, ana kaynağın hazırlığını bozmak yerine gerçek kareyi geçirir. Gerçek sahip güvenle emekli olduktan sonra devir yapılabilir. Mochizuki kaynakları ayrı ve sınırlı bağlam yuvaları kullanır. Eski D3D11 köprüsünün ortak geçiş dokusu da ilk canlı kaynağa bağlı kalır. Bu davranış, vendor'ın eşzamanlı bağımsız Daniel bağlamlarını desteklediği anlamına gelmez.

Streamline resource-state alanları API çağrısının beyan ettiği durumdur; bağımsız bütün barrier'ları izleyen bir sürücü trace'i değildir. Adapter descriptor nesli, kapalı SDK'nın tüm özel descriptor heap nesillerini kanıtlamaz. SDK başarılı dönüşü veya vendor sunum sayacı fiziksel ekranda gösterilmiş kare sayısı değildir.

Eski sağlayıcıların dış command-list ve private queue kullandığı bazı kopyalarda bütün üretici/tüketici kullanımını gözlemek mümkün değildir. Yaşa bakarak serbest bırakma yerine sınırlı karantina uygulanır. Böyle girdilerde bellek, canlı cihazın ömrü boyunca tutulabilir ve baskı sınırında etkilenen yeni tahsis reddedilebilir. Bu koruma her legacy ring yazımının veya her shader helper descriptor'ının tam fence dönüşümünü tamamladığı anlamına gelmez. Ayrıntılı kapsam raporu bu farkı gösterir.

Yerel oyun motion/depth görünümü yalnız gerçek kaynak, exact kimlik, doğru lifetime ve kullanılabilir biçim kanıtıyla çizilebilir. ONLY_NOW kaynağına callback bittikten sonra yalnız AddRef tutuldu diye yeniden erişilemez. Kaynağı olmayan veya geçersiz görünüm eksik veri olarak kalır.

100/250/1000 ms sentetik gecikmeler, düşük güven ve host ölümü CPU sınırlarında test edilir. Bu testlerden fiziksel sürücü davranışı çıkarsanmaz. WARP aracı derlenmiş olması Windows'ta çalıştığı anlamına gelmez.
