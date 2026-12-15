LEMMYLEVNI   /   RX 9070 XT   /   ASD KARŞILAŞTIRMA TESTİ 2
Windows 11 24H2 veya daha yeni, x64

Bu kit yalnızca sentetik bir DirectX 12 testi çalıştırır. Oyun açmaz, mod
kurmaz ve oyundaki takılmayı veya FPS'yi ölçmez. Lemmylevni kurulu olmak
zorunda değil. Sonucun bilinmiyor çıkması da yararlı bir bulgudur.

1. ZIP'e sağ tıkla ve Tümünü Ayıkla'yı seç. Önceki kitten ve oyunlardan ayrı, boş bir klasör kullan.
   TEST-BASLAT.exe, OKU.txt ve Veri klasörü bir arada kalsın.
2. İnternete bağlıyken TEST-BASLAT.exe'yi normal kullanıcı olarak aç.
   Veri içindeki lab.exe'yi elle çalıştırma. Yönetici izni gerekmez.
3. Aşağıdaki paket koşullarını kabul ediyorsan E yazıp Enter'a bas.
   Test bitene kadar pencereyi açık bırak. İlk çalıştırma en değerlisi.
4. Sonuç aynı klasöre ASD-SONUC-2.txt adıyla yazılır. Dosya zaten varsa
   numaralı yeni bir dosya oluşturulur. Ekranda belirtilen tek metin
   dosyasını, başarısız olsa bile, bu sohbete gönder. Tekrar çalıştırma.
   Program hiçbir sonucu kendiliğinden yüklemez.

Neler çalışır?

• Microsoft DirectX 12 araçları resmî NuGet'ten indirilir (yaklaşık 36 MB).
  Önce kurulu AMD derleyicisi aranır. Gerekiyorsa ve sürücü uyumluysa
  AMD'nin NuGet paketi de indirilir (yaklaşık 51 MB). Sabitlenmiş SHA-256
  özetleri eşleşmeden araçlar çalıştırılmaz.
• Üç ayrı sentetik shader seti vardır. Her set için 8 ve 128 grafik
  kaydıyla iki önbellek oluşturulur. Yalnızca test programında, süreli
  ve salt okunur oturum kullanılır. Kalıcı ASD kaydı açılmaz.
  Normal kapanışta kendi geçici klasörünü temizler.
• Üç setin her birinde aynı 128 grafik durumu üç ayrı süreçte oluşturulur.
  Dosya kapsamları ilk sette 128, 8, 0, ikinci sette 8, 0, 128 ve üçüncü
  sette 0, 128, 8 olur. 0 durumunda ek PSDB dosyası kullanılmaz.
  Üç setin shader kodları birbirinden ve ilk kitten farklıdır.
  Sürücü önbelleği temizlenmez. Özellikle aynı setin ikinci ve üçüncü
  ölçümünde sürücü ilk çalışmadan kalan verileri yeniden kullanabilir.
• Her grafik durumunun işlemci tarafındaki oluşturma süresini ölçer.
  Sayaçlar çelişirse isabet bilinmiyor olarak işaretlenir. Geçerli
  süreler korunur ve sıradaki ölçüme geçilir. Bir dosyanın açılması
  veya süre farkı tek başına önbellek isabeti sayılmaz.
• Uyumlu cihaz yoksa başka karta geçilmez. Cihaz dosya oturumunu
  desteklemiyorsa yalnızca kontrol ölçümü denenir.
• Raporda Windows derleme numarası, ekran kartı modeli, derleyici ve ABI
  bilgileri, dosya özetleri, hata kodları, PSO sayaçları ve süreler yer alır.
  Hesap adı, kişisel dizinler, oyunlar ve sürücü dosyaları istenmez.

Resmî paketler ve kullanım koşulları

Microsoft.Direct3D.D3D12 1.621.0
https://www.nuget.org/packages/Microsoft.Direct3D.D3D12/1.621.0/License
AMD.ASDCompilerPlugin 32.0.32029.2010 (gerektiğinde)
https://www.nuget.org/packages/AMD.ASDCompilerPlugin/32.0.32029.2010/License
https://gpuopen.com/advanced-shader-delivery-compiler/

Bu bağımsız araştırma kiti dijital olarak imzalanmadı. Güvenlik ayarlarını
değiştirme. Kitin kaynak kodu ve önceki deneyler
https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/arastirma/asd/asd
