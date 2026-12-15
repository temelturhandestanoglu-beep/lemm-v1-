LEMMYLEVNI   /   RX 9070 XT   /   ASD ÜÇLÜ İLK ÇAĞRI TESTİ 5
Windows 11 24H2 veya üstü, x64   •   AMD Radeon RX 9070 XT

İlk çalıştırmanın sonucunu sakla. İkinci kez çalıştırırsan sürücünün önceki
denemeden hatırladığı shader’lar sonucu değiştirebilir. Önbelleği temizleme.
Bu test oyun açmaz, mod kurmaz ve oyun içindeki kare süresini ölçmez.

Nasıl çalıştırılır?

1. ZIP’i boş, yerel ve eşitlenmeyen bir klasöre tamamen ayıkla.
   Örneğin %LOCALAPPDATA%\ASD5 kullanılabilir. TEST-BASLAT.exe, OKU.txt ve
   Veri klasörü bir arada kalsın.
2. İnternete bağlıyken TEST-BASLAT.exe’ye çift tıkla. Normal kullanıcı
   olarak aç. Yönetici olarak çalıştırma. Veri içindeki programları
   ayrı ayrı başlatma.
3. Aşağıdaki lisans koşullarını ve geçici test kaydını kabul ediyorsan
   E yaz ve Enter’a bas. Temizlik tamamlanana kadar pencereyi açık bırak.
4. Ekranda belirtilen ASD-SONUC-5.txt dosyasını veya numaralı kopyasını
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

Aynı uygulamada 32 grup karşılaştırılır. Her grupta benzer işi farklı
sabitlerle yapan üç shader çifti vardır. İlk iki küme için bilgisayarında
iki ayrı AMD önbellek dosyası derlenir. Ardından yalnız biri rastgele seçilir
ve Windows’a geçici olarak kaydedilir. Üçüncü kümenin önbelleği hazırlanmaz.

• Seçilen küme ile yalnız derlenen küme arasındaki fark, kayıtlı dosyanın
  ek katkısını sınar.
• Yalnız derlenen küme ile hiç hazırlanmayan küme arasındaki fark, yerel
  derlemenin tek başına etkisi olup olmadığını sınar.

Her çift için dört grafik durumu denenir. Toplam 384 çağrı tek ölçüm
sürecinde yapılır. Sıra gruplar arasında dengelenir. Ekranda her kümenin
32 ilk çağrısının ortanca süresi ve en az 4 milisaniye süren çağrı sayısı
gösterilir. Birim µs, yani saniyenin milyonda biridir.

Oyun içinde takılmanın ne ölçüde değişeceği bu testten anlaşılamaz.
Ham sayaçlar tutarsız çıksa bile süreler saklanır. İsabet oranı hesaplanmaz.

K3 satırları ortak kayıt ve temizlik kodundan, K5 satırları üçlü ölçümden
gelir. K5 TRIAL satırında selected kayıtlı, other yalnız derlenmiş kümedir.
bank=2 hiç hazırlanmayan küme, slot=0 ilk çağrıdır. K3 FINAL apps=0 ile
K3 CLEAN temporary_directory_removed=1 satırları testin kendi kaydının ve
geçici klasörünün kaldırıldığını gösterir.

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
