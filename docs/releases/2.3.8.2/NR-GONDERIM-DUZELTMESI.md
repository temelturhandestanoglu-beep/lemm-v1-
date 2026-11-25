# Daniel NR başlangıç ve gönderim

2.3.7'den gelen özel Daniel FFX kopya yolu, hostun native komut nesnesi
sahipliği ve ilk Present kuyruk keşfi korunur. Daniel NR, seçilen FG
sağlayıcısından bağımsız olarak aynı aygıta ait DIRECT kuyruk ilişkisini
oturum başında doğrular.

2.3.8.1'de hızlı filtre doğrulanmış Daniel çıktısını, o karenin kaynak ve
istek kimliğiyle eşleştirir. Ayar isteği eşleşme kurulmadan değişirse o
karede filtre atlanır. Yükseltme öncesi yol açık sRGB aktarım bilgisi,
Present yolu doğrulanmış swapchain SDR durumu ister. İşlem ayrı çıktı
üretir ve geçici GPU kaynakları mevcut backend fence ömrüne bağlıdır.
Durum bildirimi hosta yazılan geçiş isteğini ve filtre kararını gösterir.
Fiziksel model çalıştırma ve ekran sunumu ayrı gözlem gerektirir.

Kurucu mevcut Daniel INI, kullanıcı model kayıtları, `DataPath` ve
`RuntimePath` değerlerini korur. Model içe aktarma adımları
`DANIEL-KURULUM.md` dosyasındadır.

2.3.8.2'de Daniel hazırlığı yalnız taşıyıcı bağlamını, boyut/format/aygıt
uyumunu ve gerekli kaynakları hazırlar. Önceki hazırlık yolu gerçek bir
host dispatch'ini GPU'ya hiç gönderilmeyecek listeye kaydedip atıyordu.
Public çağrının host içindeki ilerleme ve geçmiş yan etkilerinin geri
alındığına dair bir sözleşme yoktu. Bu deneme kaldırılmıştır.

Hazırlığın başarılı olması modelin çalıştığı anlamına gelmez. Gerçek
karedeki `RecordOwned` kaynak değişimi, host çağırıcısı, kare/bağlam/kuyruk
kimliği, boyut ve kopya denetimlerini korur. GPU tamamlanması kendi fence
kanıtını ister. Pahalı kaynak veya bağlam hazırlığı başarısız olursa aynı
backend 500 ms bekler; başarılı önbellek hazırlığı geciktirilmez.

Ayrıca hiç gönderilmemiş ve başarılı Reset/Release ile iptal edilmiş
pre-SR kaydı, tam iptal kanıtı varken motor geçişini süresiz bekletmez.
Gönderilmiş veya durumu belirsiz işin kaynak ömrü bu yolla kısaltılmaz.

Daniel günlükleri istenen
NR/FG slotunu, varlık doğrulamasını, DLL yüklemesini, HostStart'ı ve ilk
oluşturma/çalıştırma aşamalarını ayırır. Yerel GPU sıralama reddi ile native
hata ayrı görünür; kayıt bütçesi sınırlıdır. HostReady yalnız host
başlangıç aşamasıdır, modelin GPU'da çalıştığı anlamına gelmez.

Daniel MFG başlangıç veya etkinleşme onarımı bu değişikliklerden
çıkarılamaz. Yetenek, aygıt/feature ömrü ve kalıcı hata kapıları korunur.
Çalışan Daniel NR oturumu Daniel MFG için ayrı kanıt yerine geçmez. Paket
kabul makbuzlarının kapsamı **OLCUM.md** dosyasındadır.
