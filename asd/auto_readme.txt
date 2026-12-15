LEMMYLEVNI   /   RX 9070 XT   /   ASD OTOMATİK YÜKLEME TESTİ 3
Windows 11 24H2 veya üstü, x64   •   AMD Radeon RX 9070 XT

Bu testte Windows’un önceden derlenen shader dosyasını (PSDB) kendiliğinden
bulup kullanıp kullanamadığını araştırıyoruz. Test uygulaması dosyayı
kendisi seçmez. Oyun çalıştırılmaz, mod kurulmaz, FPS veya oyun içindeki
takılmalar ölçülmez. Lemmylevni’nin kurulu olması gerekmez.

Nasıl çalıştırılır?

1. ZIP’i boş, yerel ve eşitlenmeyen bir klasöre tamamen ayıkla.
   Örneğin %LOCALAPPDATA%\ASD3 kullanılabilir. TEST-BASLAT.exe, OKU.txt ve
   Veri klasörü bir arada kalsın.
2. İnternete bağlıyken TEST-BASLAT.exe’ye çift tıkla. Normal kullanıcı
   olarak aç. Yönetici olarak çalıştırma. Veri içindeki programları
   ayrı ayrı başlatma.
3. Aşağıdaki lisans koşullarını ve geçici test kaydını kabul ediyorsan
   E yaz ve Enter’a bas. Temizlik tamamlanana kadar pencereyi açık bırak.
4. Ekranda belirtilen ASD-SONUC-3.txt dosyasını veya numaralı kopyasını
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

Üç ayrı sentetik shader setinin her birinde 128 grafik durumu var. Aynı
adlı test uygulaması farklı klasörlerden çalıştırılır. Doğru dosyanın,
başka shader’larla hazırlanan dosyanın ve kayıtsız durumun sonuçları
karşılaştırılır. Önceki testlerden kalan veriler süreleri etkileyebilir.
Tek başına kısa süre veya başarılı bir kayıt, PSDB isabetini kanıtlamaz.
Sonuç Windows sürümüne, ilgili hizmetlerin ve sürücünün desteğine bağlıdır.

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
