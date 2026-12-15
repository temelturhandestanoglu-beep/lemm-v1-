LEMMYLEVNI   /   RX 9070 XT   /   ASD İLK ÇAĞRI TESTİ 4
Windows 11 24H2 veya üstü, x64   •   AMD Radeon RX 9070 XT

İlk çalıştırmanın sonucunu sakla. İkinci kez çalıştırırsan sürücünün önceki
denemeden hatırladığı shader’lar sonucu değiştirebilir. Önbelleği temizleme.
Bu test oyun açmaz, mod kurmaz ve oyun içindeki kare süresini ölçmez.

Nasıl çalıştırılır?

1. ZIP’i boş, yerel ve eşitlenmeyen bir klasöre tamamen ayıkla.
   Örneğin %LOCALAPPDATA%\ASD4 kullanılabilir. TEST-BASLAT.exe, OKU.txt ve
   Veri klasörü bir arada kalsın.
2. İnternete bağlıyken TEST-BASLAT.exe’ye çift tıkla. Normal kullanıcı
   olarak aç. Yönetici olarak çalıştırma. Veri içindeki programları
   ayrı ayrı başlatma.
3. Aşağıdaki lisans koşullarını ve geçici test kaydını kabul ediyorsan
   E yaz ve Enter’a bas. Temizlik tamamlanana kadar pencereyi açık bırak.
4. Ekranda belirtilen ASD-SONUC-4.txt dosyasını veya numaralı kopyasını
   bu sohbete gönderebilirsin. Kayıt bulunamasa da sonuç değerlidir.
   Program sonuçları otomatik olarak göndermez.

Geçici kayıt ve temizlik

• Kit, Windows’un D3DSCR arayüzünde yalnızca mevcut kullanıcı ve kendi
  geçici lab.exe kopyası için kayıt oluşturur. Oyunların kayıtlarına ve
  sürücünün önbellek ayarlarına dokunmaz. Sürücü önbelleğini temizlemez.
• Her kayıt denemesinden sonra kendi kaydını kaldırır ve ayrı bir işlemde
  kontrol eder. Güç kesintisi veya zorla kapatma temizliği yarıda bırakabilir.
• Bu durumda test klasörünü silmeden veya taşımadan aynı Windows hesabıyla
  TEST-BASLAT.exe’yi yeniden aç. Program önce yarım kalan kaydı temizlemeyi
  dener. Yalnızca temizlik için aynı klasörde Komut İstemi’ni aç ve çalıştır

      TEST-BASLAT.exe --temizle

  Temizlik doğrulanmazsa test klasörünü koru. Kayıtları elle silme.
  Kurtarma, testin ilk klasörüne ve geçici dosyalarına ihtiyaç duyar.
  Bunlar silinirse yarım kalan kayıt otomatik olarak temizlenemeyebilir.

Ne sınanıyor?

Tek bir ölçüm sürecinde 32 karşılaştırma yapılır. Her grupta benzer işi
yapan iki yeni shader çifti var. Bir çiftin dört grafik durumu önceden
derlenen dosyaya eklenir. Diğer çiftin dört durumu dosyanın dışında kalır.
16 grupta önce hazırlanan çift, kalan 16 grupta önce kontrol çifti denenir.

Toplam 256 çağrı ölçülür. Her çiftin ilk çağrısı ayrı değerlendirilir.
Ekranda bu ilk 32’şer çağrının ortanca süresi ve en az 4 milisaniye süren
çağrı sayısı gösterilir. Birim µs, yani saniyenin milyonda biridir.
İlk çağrıların kısalması oyunlardaki takılmanın çözüldüğünü göstermez.
Sayaçlar tutarsızsa süreler ve ham sayaçlar inceleme için saklanır.
İsabet yüzdesi hesaplanmaz.

Günlükte K3 ile başlayan satırlar ortak kayıt ve temizlik kodundan,
K4 satırları yeni karşılaştırmadan gelir. arm=0 dosyaya eklenen grubu,
arm=1 kontrol grubunu gösterir. slot=0 ilk çağrıdır. Ölçüm sonunda
"K3 FINAL apps=0" ve "K3 CLEAN temporary_directory_removed=1" satırları
testin kendi kaydını ve geçici klasörünü kaldırdığını gösterir.

İndirmeler ve lisanslar

Microsoft DirectX araçları resmî NuGet’ten indirilir (yaklaşık 36 MB).
Gerekirse AMD derleyicisi de NuGet’ten indirilir (yaklaşık 51 MB).
İndirilen paketler kullanılmadan önce SHA-256 özetleri doğrulanır.

Microsoft.Direct3D.D3D12 1.621.0
https://www.nuget.org/packages/Microsoft.Direct3D.D3D12/1.621.0/License

AMD.ASDCompilerPlugin 32.0.32029.2010
https://www.nuget.org/packages/AMD.ASDCompilerPlugin/32.0.32029.2010/License
https://gpuopen.com/advanced-shader-delivery-compiler/

Bu bağımsız araştırma kiti dijital olarak imzalanmadı. Güvenlik ayarlarını
değiştirme. Kitin kaynak kodu ve araştırma raporları aşağıdaki adreste.
https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/arastirma/asd/asd
