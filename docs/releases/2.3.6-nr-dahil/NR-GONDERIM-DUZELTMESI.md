# 2.3.6 — Daniel NR komut gönderimi düzeltmesi

Bu paket, Daniel NR'nin yardımcı süreçteki D3D12 komut listelerini gönderirken
oluşan çökmeyi hedefler. Önceki hata dökümünde fiziksel D3D12 kuyruğuna verilen
liste bir OptiScaler `CommandListProxy` nesnesiydi. Bu gönderim yolu fiziksel
liste bekliyor, oyun listelerinin normal açılma yolunu kullanmıyordu.

NR'ye ait üç komut listesi oluşturulurken yerel kapsamda sarmalama kapatılır.
Kuyruğa gönderim, bütün liste grubunu önce denetler; mantıksal proxy, boş liste
ve beklenmeyen arayüz sorgusu sonucu saptanırsa gruptan hiçbir listeyi göndermez. Oyun
komut listelerinin sarmalanması ve F5 yolu korunur.

## Paketin kaynağı

Çekirdek, x64 yardımcı süreç, üç x86 proxy, Mochizuki NR çalışma zamanı ve
Daniel taşıyıcısı aynı yeni Git kaynağından yeniden derlenir. Paket içindeki
`SOURCE_REVISION.txt`, kaynak envanteri, derleme kayıtları ve CPU sonuçları bu
tek kaynağı tanımlar. Önceki ikililere yeni kaynak etiketi verilmez.

Daniel NR/FG seçimini koruyan önceki kurucu düzeltmesi aynı iki PowerShell
dosyasına, aynı doğrulanmış baytlarla uygulanır. Auto güncelleme ve onarım,
modern Daniel profilinin INI dosyasını korur. NVIDIA NR model kaynağı ile
lisansları `Ekler/NeuralHub-NR` altında pakete dahildir. Model dosyası oyun
dizinine kendiliğinden kopyalanmaz; mevcut içe aktarma akışı kullanılır.

## Doğrulamanın kapsamı

Dağıtım reçetesi önce standart paketin kaynak, yedi derleme, CPU, tarihsel
bağımlılık ve mühür denetimlerini uygular. Ardından yalnızca kayıtlı NR/model,
belge, metadata ve iki kurucu dosyası değişikliğine izin verir.

Teslim ZIP'i ancak son paket üzerinde 34 kurucu senaryosu ve x64/x86 etkin
Daniel NR/FG geçişleri tamamlanınca oluşturulur. Geçişler önceki teslimi kurar,
gerçek test INI baytlarını kaydeder, Auto güncelleme, geri alma, yeniden
uygulama ve kaldırma boyunca bu baytları doğrular. x64 ayrıca temiz kurulum
ve onarım çalıştırır. Her PowerShell komutunun çıktısı teslim kanıtında
saklanır. ZIP yeniden açılarak dosyaların tamamı denetlenir.

Bunlar sentetik oyun dosyalarıyla kurulum ve paket denetimleridir. Kurulum
başarısı veya D3D12 yazılım aygıtı denemesi, kullanıcının GPU'sunda oyun içi
Daniel NR görüntü üretiminin doğrulandığı anlamına gelmez. Fiziksel GPU ve
oyun çalıştırma alanları teslim kaydında ayrı tutulur.
