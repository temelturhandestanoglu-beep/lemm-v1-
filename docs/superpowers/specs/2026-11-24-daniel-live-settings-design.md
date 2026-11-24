# Daniel NR: Opti menüsünden canlı ayarlar

## Sorun ve hedef

Kullanıcı 24 Kasım 2026'da Daniel NR'nin artık görüntü ürettiğini, fakat
Opti'deki ayarları değiştirmenin etkisiz kaldığını bildirdi. Yayımlanmış
2.3.7 kaynağı `b5159982b03b3ae060efac51284dace26d69400f`, dört Daniel
kontrolünü yalnız `BootstrapHost` sırasında özel `neuralhub.ini` dosyasına
yazıyor. Menü ve Save Settings daha sonra yalnız Opti Config/INI'sini değiştiriyor.

Hedef: kalite, geçiş sayısı, yapı ve ton değişikliklerini çalışan Daniel
oturumunun kendi ayar yoluna ulaştırmak. NR/FG sahipliği ve çalışan motor
değişmeyecek; yeni bir görüntü efekti eklenmeyecek.

## Kanıt ve sınır

- Exact NeuralHub v0.10.0-pre.1 host SHA-256:
  `2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89`.
- Aynı kurucunun manager'ındaki ayar şeması SHA-256:
  `39a8b4f144d1fe56f76ce67e561d56add6e27e9c9815db3abb43a6b7625c8dc2`.
- Şema Quality, Passes, StructureIntensity ve ToneIntensity alanlarının
  tamamını `apply: live` olarak tanımlar. Kalite Reference/Fast/Superfast,
  geçiş 1–3, yapı ve ton 0–2 sınırındadır.
- Hostun üç NeuralHub export'u başlangıç ABI/version/start içindir. Bir
  ayar setter export'u veya Daniel'e özgü FFX configure descriptor'ı bulunmadı.
- Exact hosttaki INI yenilemesinin NR tüketicisine kadar statik çağrı zinciri
  uygulama öncesinde tamamlanacak. Yalnız şemadaki `live` sözcüğü dosya
  güncellemesinin işlendiğinin kanıtı değildir.
- Kullanıcının görüntü gözlemi korunur. CPU testi gerçek model veya fiziksel
  GPU görüntü doğrulaması olarak sunulmaz.

## Davranış

1. Kalite seçimi ve sürgü düzenlemesi tamamlandığında dört normalleştirilmiş
   değer birlikte, yalnız bu oturumun mod tarafından yönetilen oyun INI'sine
   atomik yazılır. Menü çizimi kendi başına disk yazmaz.
2. Host yeniden başlatılmaz/yüklenmez; context veya GPU kaynağı UI'dan
   değiştirilmez. Başlangıçta etkinleştirilmiş NR/FG seçimi korunur.
3. Başarısız yazmada son başarıyla iletilmiş değerlerin kaydı değişmez. Menü
   başarısızlığı gösterir ve aynı isteği yeniden denemeyi sağlar. Yazı sonrası
   doğrulama belirsiz kaldıysa eski değerlere dönüş de dosyaya yeniden iletilir.
4. Host henüz NR için başlamadıysa canlı başarı bildirilmez. Seçim ilk uygun
   başlangıçta kullanılır; çalışan FG-only oturumuna NR canlı eklenmez.
5. Save Settings'in mevcut görevi korunur: Opti tercihlerini sonraki açılışa
   saklamak. Çalışan oturuma iletim ile kalıcı Opti kaydı ayrı işlemlerdir.
6. Menü ve durum tablosu seçilen değer ile son iletilen değeri ayırır. Dosyaya
   iletim, gerçek ağ geçişi ölçümü gibi gösterilmez.
7. Aktif Daniel sayfası Mochizuki dosyalarının eksik olduğunu bildiren dala
   düşmez. Mevcut dış görüntü kontrolleri ve Mochizuki davranışı korunur.

## Doğrulama ve teslim

Gerçek ImGui + gerçek DanielRuntime + gerçek özel INI kullanan CPU testinde,
aynı menü etkileşimleri önce özgün 2.3.7'de başarısız olmalı, sonra geçmelidir.
Host/Win32 sınırı kontrollüdür. Atomik yazma hatası, tekrar deneme, FG-only,
paylaşılan NR/FG ve başlangıç öncesi durumlar ayrıca sınanır. Değişen kod
bağımsız incelemeden ve sabit araç zinciriyle ürün derlemesinden geçer.
Tam paket mevcut model/eklenti içeriklerini korur; bütün yeni ürün rolleri
aynı kaynak commit'ine bağlanır ve kurulum/geri alma matrisi yeniden çalışır.
