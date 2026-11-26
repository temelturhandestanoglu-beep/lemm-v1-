# 1.02 doğrulama sınırları

Black Flag Resynced'in 1.0 kaydında Daniel hostu hazırken sahipli NR komut listesinde bir C++ istisnası görülüyordu. Önceki günlük hangi alt çağrının hataya düştüğünü veya HRESULT değerini göstermiyordu. 1.02 bu ayrımı günlüğe ekler. Kontrollü bir başarısız bellek tahsisi, aynı oyunda gözlenmiş bir bellek yetersizliği tanısı değildir.

F5'in düşük güven eşiği deneysel bir seçimdir. Görüntüde hareketli HUD, ince geometri, örtülme ve ani kamera dönüşleri olduğunda doğru hareket vektörleri veya temiz ara kareler garanti edilmez. Kaynak ve kuyruk ispatı başarısız olduğunda özgün kare kullanılabilir.

Fiziksel RX 9070 XT üzerinde bu teslimle Warhammer, Black Flag Resynced veya AC IV çalıştırılmadı. Oyun içi FPS kazancı, kare süresi dağılımı, Daniel'in ekranda ürettiği görüntü ve takılmaların bütünü için donanım kabulü açıktır. Tam PowerShell kurucu matrisinin kapsamı paket teslim makbuzunda bulunur.

İlave bir yazılımsal Vulkan Daniel Fast karşılaştırmasında 37×11 ara dokudaki 814 FP16 değerden biri farklı çıktı. En büyük fark yaklaşık 0,0000019 idi. 1.0 ve 1.02 aynı girdilerle aynı sonucu verdi. Bu çalışma fiziksel cihazdaki son piksel farkını ölçmez.
