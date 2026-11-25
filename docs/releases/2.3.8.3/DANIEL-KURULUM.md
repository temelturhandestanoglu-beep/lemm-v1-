# Lemmylevni ile Daniel NR kurulumu

1. Oyunu kapatın. Paketi oyun klasörünün dışında açın, **KUR.bat** aracını çalıştırın ve oyunun EXE dosyasını seçin. 2.3.8.2'den yükseltirken önceki kurulumda seçtiğiniz EXE'yi kullanın.
2. Kurulum tamamlanınca oyunda **Neural Rendering** sayfasını açın ve **Daniel** motorunu seçin. Gerekli çalışma zamanı ve model hazırsa NR geçişi aynı oturumda uygulanır. Menüde geçiş durumunu izleyin. **Ayarları Kaydet** düğmesi tercihi sonraki açılışa saklar.

KUR, mevcut NeuralHub **0.10.0-pre.1** hostunun dosya kimliğini doğrular. Host eksikse doğrulanmış kurulu NeuralHub Manager üzerinden çalışma zamanını hazırlar. Manager da eksikse paketle gelen özgün kurucunun ZIP ve EXE dosyalarını SHA-256 ile denetler, kurucuyu sessiz çalıştırır ve gerektiğinde Manager üzerinden dağıtımı tamamlar. Kurulumun başarı koşulu diskteki hostun beklenen kimliği taşımasıdır.

Otomatik veri yolu kullanılıyorsa KUR, mevcut geçerli NR ve FG modellerine öncelik verir. Eksik kayıt için paketteki NVIDIA **310.9.16.0** modelini kullanır. Kullanılacak dosyaları oyuna özel dizine kopyalar ve aynı `index.ini` içinde `[nr]` ile `[fg]` kayıtlarını oluşturur. Host, ilk kullanımda seçilen ağın ağırlıklarını ilgili model DLL'sinden çıkarır.

## Oyun içi ayarlar

**Daniel modeli** menüsünde **Otomatik**, **HT · Classic (eski ağ)** ve
**CC · Small (yeni ağ)** bulunur. Bu seçim hosta iletilen model ayarıdır.
Her iki ağ 310.9.16.0 kaynak dosyasından seçilebilir.

**Daniel geçiş sayısı** normal ağ tercihinizdir. **Daniel hızlı geçişler**
kapalı başlar. Özellik açık ve **Daniel hızlı geçiş kuvveti** 1,00'ın
üzerindeyse hosta bir ağ geçişi isteği yazılır ve uygun karede yaklaşık
görüntü etkisi için ek filtre uygulanır. Kuvvet 1,00–8,00 arasında saklanır.
1,00 nötrdür ve filtre çalışmaz. Kuvveti 1,00'a çekmek veya özelliği kapatmak
normal geçiş tercihinizi geri getirir.

Yükseltme öncesi filtre, açık sRGB aktarım bilgisi olan renk kaynağı ister.
Etiketsiz UNORM ve kayan noktalı kaynaklar atlanır. Present filtresi için
swapchain'in SDR olduğu doğrulanmalıdır. Filtre atlanırsa varsa doğrulanmış
Daniel çıktısı kullanılır. Özellik açık ve kuvvet 1,00'ın üzerindeyken tek
ağ geçişi isteği sürer.

Kalite, geçiş, yapı ve ton için 2.3.7'de kullanılan canlı ayar yolu korunur.
Sürgüyü bırakmak veya düzenlerken menüyü kapatmak son seçimi iletir. Hata
görünürse **Daniel ayarlarını yeniden ilet** düğmesini kullanın. Host yeni
dosyayı kendi denetim döngüsünde okur. Menü, ayarlar oturum dosyasına
yazılıp geri okunduğunda bunu bildirir. **Ayarları Kaydet** tercihleri
sonraki açılışa saklar.

## Veri yolları ve yükseltme

| Yol | İşlevi |
| --- | --- |
| `OptiScaler/DanielMFG/lemmylevni-data/` | 64 bit oyunda KUR'un oluşturduğu özel indeks ve model kopyaları |
| `OptiScaler64/OptiScaler/DanielMFG/lemmylevni-data/` | 32 bit oyunda x64 yardımcı sürecin kullandığı özel kopyalar |
| Özel dizinin üstündeki `installation.ini` | KUR'un doğruladığı otomatik 0.10 hostunun konumu |

`OptiScaler.ini` içindeki `[DanielMFG]` bölümüne açıkça yazdığınız `DataPath` ve `RuntimePath` önceliklidir. `DataPath` kullanıldığında KUR bu dizine yazmaz. Daniel NR için dizinin `index.ini` dosyasında geçerli bir `[nr]` kaydı, Daniel FG için `[fg]` kaydı gerekir. Birlikte kullanıldığında aynı host iki kaydı tek veri dizininden okur. 32 bit oyunlarda bu yollara x64 yardımcı sürecin erişebilmesi gerekir.

Otomatik seçimde KUR önceki yerel veya kayıtlı veri dizinlerindeki doğrulanmış modelleri özel indekste birleştirebilir. Dışarıdaki dosyalar ve ayarlar korunur. Açık `RuntimePath` ile seçilmiş, kimliği doğrulanmış **0.9.0-pre3** hostu Daniel FG için kullanılabilir. **Daniel NR, 0.10.0-pre.1 gerektirir.**

## Geri alma ve kaldırma

KUR, oyun kökünde bağımsız NeuralHub yükleyicisi `winmm.dll` bulunursa yalnızca aşağıdaki 96.768 baytlık kimliği tanır. Özgün dosyayı işlem günlüğüne yedekler. Vulkan için `winmm.dll` Lemmylevni'nin seçilmiş girişiyse o konuma doğrulanmış Lemmylevni vekilini kurar. Başka bir DLL aynı adı kullanıyorsa KUR onu NeuralHub yükleyicisi olarak taşımaz. Yönetilen bir hedefte kimlik çakışması varsa işlem durur.

`GERI-AL.bat` sürüm geçişini geri alır. `KALDIR.bat` özgün oyun dosyalarını geri yükler. Tanınan bağımsız yükleyici bu kapsamda geri gelir. KUR'un oluşturduğu, kimliği kurulum kaydıyla aynı özel kopyalar kaldırılır. Kullanıcının sonradan eklediği veya değiştirdiği özel dosyalar korunur. Harici model dizinleri ve kullanıcıya kurulu NeuralHub çalışma zamanı yerinde kalır.

## Dağıtılan dosya kimlikleri

| Dosya | Bayt | SHA-256 |
| --- | ---: | --- |
| `nvngx_dlssnr.dll` 310.9.16.0 | 266.424.944 | `2bc19bc09a7b89dd44f73e2ac0108fcc586e2154bdd0830f242f4f040e28789f` |
| `nvngx_dlssg.dll` 310.9.16.0 | 7.506.544 | `8d59d49b36410dd6b62fef2503a5871d347415bd85d943fa0848563a95dd50c7` |
| `neuralhub_host.dll` 0.10.0-pre.1 | 15.724.544 | `2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89` |
| Bağımsız NeuralHub `winmm.dll` | 96.768 | `79deb87b84ed00fe34cc9d848aeeb9f9e7379c0f7dc9b1cf7cec250d3abf137d` |

NR ve FG model kaynakları aynı NVIDIA dağıtımından doğrulanmıştır. [NVIDIA RTX Remix 1.6.1 x64](https://github.com/NVIDIAGameWorks/rtx-remix/releases/tag/remix-1.6.1)

## Başlangıç kayıtlarının anlamı

2.3.8.3 günlükleri NR/FG isteğini, model ve host dosyalarını, DLL yükleme
sonucunu, HostStart'ı, yetenek sorgusunu ve ilk oluşturma/çalıştırma
aşamalarını ayrı bildirir. Aşama başına en fazla sekiz durum değişimi ve
ilk iki çağrı çifti kaydedilir; ilk gerçek native çalıştırma hatası bütçe
dolsa da görünür. HostReady veya kurucunun başarılı dosya doğrulaması,
Daniel MFG'nin oyunda etkinleştiğinin kanıtı değildir. Bu sürümün kanıt
kapsamı **OLCUM.md** dosyasındadır.
