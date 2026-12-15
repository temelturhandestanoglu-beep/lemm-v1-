LEMMYLEVNI   /   RX 9070 XT   /   ASD TESTİ
Windows 11 24H2 veya daha yeni, x64

Bu kit yalnızca sentetik bir DirectX 12 testi çalıştırır. Oyun açmaz, mod
kurmaz ve oyundaki takılmayı veya FPS'yi ölçmez. Lemmylevni kurulu olmak
zorunda değil. Sonucun bilinmiyor çıkması da yararlı bir bulgudur.

1. ZIP'e sağ tıkla ve Tümünü Ayıkla'yı seç. Oyundan ayrı bir klasör kullan.
   TEST-BASLAT.exe, OKU.txt ve Veri klasörü bir arada kalsın.
2. İnternete bağlıyken TEST-BASLAT.exe'yi normal kullanıcı olarak aç.
   Veri içindeki lab.exe'yi elle çalıştırma. Yönetici izni gerekmez.
3. Aşağıdaki paket koşullarını kabul ediyorsan E yazıp Enter'a bas.
   Test bitene kadar pencereyi açık bırak. İlk çalıştırma en değerlisi.
4. Sonuç aynı klasöre ASD-SONUC.txt adıyla yazılır. Dosya zaten varsa
   numaralı yeni bir dosya oluşturulur. Ekranda belirtilen tek metin
   dosyasını, başarısız olsa bile, bu sohbete gönder. Tekrar çalıştırma.
   Program hiçbir sonucu kendiliğinden yüklemez.

Neler çalışır?

• Microsoft DirectX 12 araçları resmî NuGet'ten indirilir (yaklaşık 36 MB).
  Önce kurulu AMD derleyicisi aranır. Gerekiyorsa ve sürücü uyumluysa
  AMD'nin NuGet paketi de indirilir (yaklaşık 51 MB). Sabitlenmiş SHA-256
  özetleri eşleşmeden araçlar çalıştırılmaz.
• Geçici dizinde 8 ve 128 sentetik grafik kaydı için PSDB oluşturulur.
  Sadece test cihazında, işlem süresiyle sınırlı, salt okunur dosya
  oturumu denenir. Kayıt defterine ASD kaydı eklenmez. Kapanışta testin
  kendi geçici klasörü temizlenir. Zorla kapatma temizliği engelleyebilir.
• Uyum varsa her biri ayrı süreçte dokuz ölçüm alınır. Üç turda dosya
  kapsamları sırasıyla 128 / 8 / 0, 8 / 0 / 128 ve 0 / 128 / 8 olur.
  Her birinde aynı 128 grafik durumu oluşturulur. 0 ek PSDB olmadığı
  anlamına gelir. Normal sürücü önbelleği temizlenmez ve test sırasında
  ısınabilir. Bu yüzden süreler soğuk önbellek performansı sayılmaz.
• Sürücü dosya oturumunu desteklemiyorsa yalnızca kontrol ölçümü denenir.
  Başka bir ekran kartına otomatik geçilmez. unknown, isabet veya ıskalama
  sayılmaz. Dosyanın açılması tek başına önbellek isabeti değildir.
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
