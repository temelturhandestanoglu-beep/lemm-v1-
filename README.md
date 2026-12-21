# Lemmylevni

**AMD Radeon ekran kartlarında DLSS 5 Neural Rendering ile görüntü işleme ve ara kare üretimi. DLSS veya FSR desteği bulunmayan eski 32 bit oyunlarda da kullanılabilir. Türkçe menü ve kurulum içerir.**

Lemmylevni, [OptiScaler](https://github.com/optiscaler/OptiScaler) ve AMD Radeon kartları için geliştirilen [OpenNR OptiScaler](https://github.com/MatheusFerreiraS/OpenNR-OptiScaler) üzerine kuruludur.

- Açık kaynak [Mochizuki](https://gitlab.com/mochizuki0323/DLSSNR-AMD) motoruyla DLSS 5 Neural Rendering görüntü işlemesini AMD ekran kartlarında çalıştırır.
- Intel Xe Frame Generation (XeFG) ile ara kareler üretir. Uyumlu RX 9000 sistemlerinde AMD MFG de seçilebilir.
- Modern oyunlardaki çözünürlük yükseltme teknolojilerini ve eski oyunlar için geliştirilen görüntü işleme yöntemlerini tek pakette sunar.
<p><strong>Lemmylevni'nin geliştirme odağı eski oyunlardır.</strong></p><p><em>Call of Duty: World at War</em> gibi 32 bit DirectX 9 oyunlarında, oyunun kendi grafik menüsünde DLSS veya FSR bulunmasa bile görüntü işleme ve kare üretimi birlikte kullanılabilir.</p><p>Bu oyunlarda görüntü işleme sırasında ortaya çıkabilen renk kaymalarını, siyah seviyesindeki değişimleri, ayrıntı kaybını ve arayüz bozulmalarını azaltmak için Lemmylevni'ye eklenen görüntü koruma araçları bulunur.</p>

> **Uyarı:** Çevrim içi veya hile korumalı oyunlarda kullanmayın. Hile koruma yazılımları modu tespit edebilir ve hesabınız yasaklanabilir.
>
> Lemmylevni'nin NVIDIA, AMD veya Intel ile resmî bir bağlantısı yoktur. DLSS, FSR ve XeSS ilgili şirketlerin ticari markalarıdır.

## Lemmylevni 2.2 indir

**[Lemmylevni-2.2-Tam-Kurulum.zip](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.2-renk/Lemmylevni-2.2-Tam-Kurulum.zip)** · 418,1 MiB · Windows 64 bit

Yeni ana paketin etiketi `lemmylevni-2.2-renk`. Eski 2.2 ile dosya adı aynı. İndirme bağlantısını veya aşağıdaki SHA-256 değerini kontrol edin. İlk kurulum ve güncelleme için tek ZIP yeterli. İki Mochizuki modeli pakette. Mochizuki NR ve XeFG için ayrıca NVIDIA dosyası gerekmez.

[Kurulum kılavuzu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.2-renk/lemmylevni/OKU.md) · [Sürüm notları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.2-renk) · [Kaynak kodu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.2-renk) · [Test sonuçları](evidence/2.2-renk/README.md)

<details>
<summary>İndirilen dosyayı doğrula</summary>

Dosya boyutu 438.448.673 bayt.

SHA-256 `dae14c3e1b3cfc27561b72a86d7cb1375ec244397fed974ee980b75d94b7f6b6`

</details>

## Bu 2.2 paketinde ne düzeldi?

- **Renk ve tonlar.** Ortak Hızlı 2 Geçiş, 2.1.17’nin renk ve güç hesabını kullanıyor. Önceki 2.2 ve 2.2.1’de renk düzeltmesini 16×16 alanlar için ayrı tahmin eden işlem kaldırıldı.
- **Hareket izi.** Bir nesne çekildiğinde arkasından görünen yüzeyin eski düzeltmeyi devralması sınırlandı. Hareket eden yüzeyin rengi ve konumu önceki kareyle eşleştiğinde iki geçişin rengi korunuyor. Kamera dönerken ekranda sabit kalan nesnelerin arkasından görünen zemin ayrıca denetleniyor. Düzeltme 2,00 ve 3,00 güçte oyun adından bağımsız çalışıyor.
- **Korunan ayarlar.** Gerçek geçişler, XeFG gecikmesi, VSync, kuyruk, çarpan ve kayıtlı tercihler korunuyor. Yeni ayar eklenmedi.

**Renk testi** — Sabit görüntülerde ve düzenli kamera kaydırmada 2.1.17 ile karşılaştırılan 21.233.664 renk kanalı örneğinin tümü eşleşti. [Düz ve dokulu kartların](evidence/2.2-renk/KART.md) hızlı hareketinde renk örneklerinin merkezindeki ortalama mutlak fark 255 üzerinden en fazla 0,005 çıktı. [Kask kenarında](evidence/2.2-renk/KENAR.md) fark 2,00 güçte 0,36 ve 3,00 güçte 0,43 oldu. Tek tek piksellerde daha büyük farklar kalabiliyor.

**İz testi** — 24 sentetik sahnenin açılan yüzeylerinde toplam iz ölçümü iki güçte de 2.1.17’ye göre yaklaşık %98 azaldı. Nesnelerin kendisi de dahil tüm karede azalma yaklaşık %90. 4K deneyinde cisim aniden renk değiştirdiğinde sonraki üç karede ölçülen toplam geçmiş etkisi eski 2.2’den yüksek çıktı. Gerçek oyunlarda aynı oran doğrulanmadı.

[Sürümlerin karşılaştırması ve kask testi](evidence/2.2-renk/README.md) · [2.1.17 ile kaynak karşılaştırması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/lemmylevni-2.1.17...lemmylevni-2.2-renk)

## 2.1.17’den 2.2’ye neler değişti?

Aşağıdaki geliştirmeler bu ana pakete dahildir.

### Görüntü kalitesi

- **Hızlı 2 Geçiş** artık 2,00 ve 3,00 güçte, hareketli bir nesnenin arkasından görünen yüzeye eski rengin taşınmasını sınırlıyor. Düzeltme oyun adından bağımsız çalışıyor. Hızlı dönüşlerde bazı izler kalabilir.
- **Neural Rendering (NR)** hareket verisi görüntünün farklı bir konumundan başladığında doğru bölgeyi okuyor. Sahne değişiminde gerekli geçmiş temizliği korunuyor.
- **FSR** oyunda kapattığınız keskinleştirmeyi kapalı tutuyor. Aynı görüntüye iki kez keskinleştirme uygulanması önlendi.
- **XeFG** için boş veya siyah görüntü denetimi ve yarı saydam arayüz desteği eklendi. Bu seçenekler varsayılan olarak kapalı. Yarı saydam arayüz desteği, oyunun uyumlu ayrı bir arayüz görüntüsü sağlamasını gerektiriyor.

### Kare üretimi ve eski oyunlar

- **AMD MFG** artık **Insert → FG** menüsünde. Sabit 2×–6×, dinamik kare üretimi (DFG), değişken yenileme hızı (VRR) ve hedef FPS aynı yerden ayarlanıyor. AMD MFG etkinken çarpanı oyunu yeniden başlatmadan değiştirebilirsiniz.
- **Yükselticisi olmayan oyunlarda** AMD MFG, hareketi son görüntüden hesaplayabiliyor. DX11 ve 32 bit D3D9, D3D10/11 ve OpenGL oyunları için DX12 sunum köprüsü kullanılıyor. 64 bit D3D9 için pencereli veya kenarlıksız mod gerekiyor.
- **Cronos gibi DX12 oyunlarında** AMD MFG seçildiğinde yükseltici girişi ve kare üretimi birlikte kaydediliyor. Menü seçtiğiniz çıkışı ve gerçekten çalışan çıkışı ayrı gösteriyor.
- **Uyumluluk sınırı** — AMD MFG deneysel. Windows 11, uyumlu bir Radeon RX 9000 ve DX12 üzerinden görüntü sunumu gerekiyor. Eski oyunlarda hızlı dönüşler ve altyazılar hareket tahminini zorlaştırabilir.

### Akıcılık ve kararlılık

- **F5** arka planda hazırlanıyor. Hareket verisinin tamamı yenileniyorsa gereksiz temizleme atlanıyor. NR aynı kuyruk için iki kez beklemiyor.
- **XeFG** çarpanı değişirken ikinci kapatma ve açma işlemi kaldırıldı. Geciken karelerin hesabı kaynak FPS’i, çarpanı ve ekran sınırını dikkate alıyor.
- **GPU ve bellek yönetimi** iyileştirildi. DX11 köprüsü tamamlanmamış işleri erken bırakmıyor. Çözünürlük veya çarpan değişiminde bellek ayrılamazsa başarısız değişiklik geri alınıyor.
- **Başlatma ve pencere seçimi** düzeltildi. Streamline’ın iki kez başlaması önlendi. Küçük yardımcı pencerelerin ana oyun penceresi sanılmasına karşı denetim eklendi.

### Mevcut kurulumu güncelleme

1. Oyunu kapatın. Ayrı ton testini kurduysanız o testin **KUR.bat** dosyasında önce oyunu seçin. Ardından **İşlem numarası → 2 · Testi geri al ve özgün dosyaları geri yükle** seçeneğini kullanın. Testi uyguladığınız her oyun için tekrarlayın.
2. Yeni ZIP’i boş bir klasöre çıkarın. Yeni pakette **KUR.bat → Kur / güncelle → Mevcut ayarı veya paket varsayılanını koru** yolunu izleyin.

Windows’ta x86 ve x64 oyunlar için 2.1.17, önceki 2.2 ve 2.2.1’den güncellemeyi sınadık. Her altı denemede de ayar dosyası aynen korundu. [Paket doğrulama kaydı](evidence/2.2-renk/kurulum.md)

## Cronos’ta AMD MFG

Oyunun kendi kare üretimini kapatıp yükselticiyi açık bırakın. **KUR.bat → Kur / güncelle** adımında doğrudan DX12 ve oyun içi yükseltici için sunulan **AMD MFG** seçeneğini kullanın. Mevcut kurulumda **Insert → FG → AMD MFG** seçip kaydedebilir ve oyunu tamamen kapatıp yeniden açabilirsiniz. Uyumlu DX12 profilinde OptiScaler yükseltici girişini ve kare üretimini birlikte kaydeder.

FG ekranında etkin çıkışı kontrol edin. Günlük kaydı açıksa **OptiScaler.log** içindeki `LemmyAMD222` satırında `first_ok` ilk, `extra_ok` ise ek ara karelerin başarılı sunumlarını sayar. Bu değerler monitöre ulaşan kare sayısını ölçmez.

Cronos profiliyle menü ve kayıt testleri geçti. Fiziksel RX 9070 XT ile oyun içi performans doğrulanmadı.

[NR açıkken parlak çizgi ve hareket izi için oyun profili ayarları](evidence/2.2.2/README.md)

## Eski oyunlarda AMD MFG

**KUR.bat → 1 · Kur / güncelle → AMD MFG, eski oyunlar** seçimi, yükselticisi bulunmayan oyunlarda son görüntüden hareket hesaplar. OptiScaler menüsünde **Insert → FG** üzerinden sabit 2×–6× veya dinamik DFG seçebilirsiniz. Ayrı Home menüsü kaldırıldı.

- Uyumlu RX 9000 ve Windows 11 gerekir. Eski oyun desteği deneyseldir. Hızlı hareketlerde ve altyazılarda iz görülebilir.
- 32 bit oyunlarda 64 bit yardımcı program kullanılır. 64 bit D3D9 için **d3d9.dll** bağlantısını ve pencereli veya kenarlıksız modu seçin.
- **Mevcut ayarı koru** ile önceki çıkışınız değişmez. XeFG gecikme ayarları, Black Flag Hızlı 2 Geçiş 2,00 ve iki Mochizuki modeli korunur.

[Sekiz değişiklik ve testler](evidence/2.2.2/README.md) · [İşlem sayılarının karşılaştırması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/cd78fe0f451144da61d0c6a0559ebc48819ad0e5/evidence/2.2.2/performans.md) · [2.2.1 ile karşılaştır](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/lemmylevni-2.2.1...lemmylevni-2.2.2) · [2.2.1 arşivi](evidence/2.2.1/README.md)

<details>
<summary>2.1.17 değişiklikleri ve önceki profiller</summary>

## 2.1.17’de neler değişti?

Bu sürümde **Hızlı 2 Geçiş** tek seçenekte toplandı. Black Flag Resynced karşılaştırmasındaki görüntüyü hedefleyen başlangıç değeri **2,00**. XeFG’ye giden kamera ve hareket verilerindeki hatalar düzeltildi. Mevcut FPS sınırı, VSync, kuyruk, kare çarpanı ve düşük gecikme ayarları korunuyor.

**2.1.16’dan güncelleyenler için** · Eski profilinizde `MochizukiContinuity=false` varsa otomatik süreklilik kapalı kalır. Bu özellik için **Insert → NR → Gelişmiş → Performans ve gelişmiş → Otomatik NR süreklilik koruması** yolunu izleyip **Ayarları kaydet**’e basın. Yeni profillerde uygun koşullarda otomatik çalışır.

### XeFG, yüksek çarpanlar ve düşük kaynak FPS

- **Kamera ve derinlik** · Sonsuz görüş mesafesi kullanan oyunlarda normal ve ters derinlik hesapları düzeltildi. Aynı kare ikinci kez işlendiğinde kameranın yakın ve uzak düzlemleri yer değiştirmiyor. Daha önceki bir karenin kamera ayarı sonraki kareye taşınmıyor.
- **Kaymış görüntü alanları** · DirectX 12’de Streamline üzerinden DLSSG girdisiyle XeFG kullanırken hareket ve derinlik verileri bazen daha büyük bir dokunun içindeki küçük bir bölgede yer alıyor. Artık her bölgenin başlangıç noktası korunuyor. Geçersiz bölge reddediliyor. Bu düzeltme yanlış bölgeden okuma kaynaklı iz ve kenar hatalarını hedefliyor. Eski DX9 oyunlarının optik akış yolunda bu girişler bulunmuyor.
- **Intel XeLL** · Başarılı bekleme kaydı tam kare numarasıyla eşleştiriliyor. Böylece 64 kare önce kullanılan bir kayıt yeni karenin beklemesi olarak kabul edilmiyor.
- **AMD Anti-Lag 2** · Örneğin 5× istenip XeFG tek kareye düştüğünü ilk sunumdan önce bildirdiğinde bu kare gerçek olarak işaretleniyor. Geç gelen rapor için yeni bir bekleme eklenmedi. Birden fazla çıktı olduğunda mevcut sunum sırası sürüyor.

30 FPS tabanda 4× üretimle hedef 120 FPS olsa da oyun her 33,3 ms’de bir yeni kaynak kare üretir. Bu süre tek başına giriş gecikmesini vermez. [XeFG ve gecikme testleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/evidence/2.1.17/xefg-latency.md) ilgili veri hatalarının düzeldiğini gösteriyor. 4× ve üzerinde kalan iz miktarı veya milisaniye kazancı gerçek oyunda ölçülmedi. Reflex 2 Frame Warp eklenmedi.

### Mochizuki NR ve görüntü kalitesi

| Seçenek | Ne yapıyor? |
|---|---|
| **Gerçek geçişler** | Seçilen sayıda model geçişini aynı kareye uygular. Önceki geçiş sayısı saklanır. |
| **Hızlı 2 Geçiş** | Başlangıçta ve geçmiş sıfırlandığında iki aşamayı birlikte hesaplar. Uygun hareket verisiyle sonraki karelerde aşamaları sırayla yeniler. Hareket kesilirse eski görüntüyü atar ve güncel kareyi işler. |
| **1,00–2,00** | Birinci aşamadan iki aşamalı sonuca doğru kademeli geçiş sağlar. İki aşamanın geçmişi güncel kalır. |
| **2,00** | Ek güç işlemi atlanır. [Black Flag referansıyla](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/evidence/2.1.17/ac-lock.md) karşılaştırılan ayardır. |
| **2,00–3,00** | Son görüntüde ikinci aşamanın etkisini artırır. Üçüncü model çağrısı yapılmaz. Ek etki sonraki karelere aktarılmaz. İnce çizgilerde, koyu ve parlak alanlarda ek etki azaltılır. Hareket verisinin güvenilirliği ve desteklenen sahnelerde derinlik de hesaba katılır. |

Eski hızlı yöntemlerin kayıtları tek hızlı seçeneğe yönlendirilir. Hızlı mod sırasında Frame Reuse beklemeye alınır. Kayıtlı tercihiniz korunur. Önceden kare atlayan bir profil kullandıysanız GPU yükü artabilir. Menü son karenin nasıl işlendiğini ve süreklilik korumasının yakın zamanda devreye girip girmediğini gösterir.

**Eski oyunlarda renk ve izler** · Yükseltmesiz 8 bit SDR’de parlak kenar koruması ve ton/renk eşleme birlikte açıksa komşu piksellerdeki renkler de dikkate alınır. Maskelenmiş HUD pikselleri yerel renk işlemine girmez. Zamansal koruma da açıksa ters dönüşte kaybolan ayrıntının ve silinen parlak kenarların önceki kareden geri taşınması azaltılır. Bu ek işlem 10 bit ve HDR’ye uygulanmaz. [Renk testleri ve sınırları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/evidence/2.1.17/renk-opt.md)

### Geçişler, bellek ve takılmalar

- **Ara sahne ve dinamik çözünürlük** · Uygun DX12 girişlerinde yükseltmeden önce yatay, dikey ve orantılı küçülme sırasında hazır NR ağı korunabilir. Hareket alanı değişirse eski geçmiş sıfırlanır. Hareket geçersizse güncel kare tek başına işlenebilir. Renk alanı hatalıysa oyun görüntüsü korunur. HDR pozlama kaydında farklı komut kuyruklarına ait tamamlanma sinyalleri ayrılır.
- **VRAM yönetimi** · Sık tekrarlanan uyumlu biçim değişimlerinde tek yedek tampon setinin üst sınırı bütçe uygunsa 200 MiB’den 256 MiB’ye çıkabilir. Bu alan baştan ayrılmaz. Bellek daralınca GPU’nun kullanmayı bitirdiği yedek bırakılır. Hızlı modda kullanılmayan dört tam boy doku çıkarıldı. Hareket verisi kısaca kesilirse ayrılmış dokular bütçeye göre daha uzun tutulabilir.
- **Vulkan** · Uyumlu görüntü görünümleri ve değişmeyen kaynak bağlantıları yeniden kullanılır. GPU’nun kullanmakta olduğu kaynaklar değiştirilmez. Deneysel RenoDX disk önbelleği kapalı gelir. [Bellek politikası](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/evidence/2.1.17/lifetime.md) · [Yeniden kullanım](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/evidence/2.1.17/bridge-reuse.md)
- **İlk kullanıma hazırlık** · Desteklenen Windows sistemlerinde modun etkin görüntü korumaları arka planda hazırlanır. Hazırlık gecikirse olağan oluşturma yolu kullanılır. Hızlı geçişte uygun işlem hatları da önceden hazırlanabilir. Oyunun kendi shader arşivine dokunulmaz. ASD bu sürüme dahil değildir.
- **32 bit DirectX 9** · Uygun bir tam karenin okunması, önceki karenin 64 bit yardımcı süreçten yanıtı beklenirken başlayabilir. Ortak belleğe yalnız doğrulanmış yanıttan sonra yazılır. Kısmi görüntü, boyut değişimi veya aygıt kaybında önceki sıra korunur. [Aktarım testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/evidence/2.1.17/dx9-opt.md)

### FSR, tanılama ve kurulum

- **FSR 4** · Otomatik seçimde 4.1.2 önceliği korunur. Sürücüyle bağlam kurulamazsa uygun SDK sağlayıcısı bir kez denenebilir. Elle seçilmiş sağlayıcı değiştirilmez. Menü bir önayarı etkin göstermek için modelin oluşturulduğunu ve ilgili işlemin başarıyla tamamlandığını doğrular. [Sağlayıcı denetimleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/evidence/2.1.17/fsr-opt.md)
- **Ölçüm** · 50 ms’yi geçen aralıklar ve oturumun ilk 30 saniyesi ayrı incelenebilir. Farklı iş parçacıklarındaki NR çağrıları ile XeFG girişleri doğrulanmış kimliklerle eşleştirilir. Kaynaktaki araçlar [PresentMon kaydıyla karşılaştırma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/evidence/2.1.17/display.md), [uzun kare analizi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/evidence/2.1.17/olcum.md) ve [yerel oturum geçmişi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/evidence/2.1.17/gecmis.md) sunar.
- **Tek kurucu** · İlk kurulum, güncelleme, model onarımı ve kaldırma için `KUR.bat` kullanılır. İki Mochizuki modeli pakettedir. Yenilenen üç RenoDX dosyası kaynak kodundan yeniden derlenip karşılaştırılır. 32 ve 64 bit kurulum ile sürüm yükseltme sonrasında dosyaların içerikleri doğrulanır.

[2.1.17 test sonuçları ve bilinen sınırlar](evidence/2.1.17/README.md) · [2.1.16’ya göre kaynak değişiklikleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/lemmylevni-2.1.16...lemmylevni-2.1.17) · [Önceki sürümler](DAL-ENVANTERI.md)

</details>

## Ne işe yarar?
### Görüntü işleme (NR, Neural Rendering)
<p>Oyunun çizdiği görüntü bir yapay sinir ağı tarafından yeniden işlenir.</p><p>Model, sahnedeki aydınlatmayı, yüzey ayrıntılarını, renkleri ve parlaklık dağılımını yeniden yorumlar.</p><p>Örneğin bir duvarın yüzeyindeki ayrıntılar, bir karakterin kıyafetindeki dokular veya gölgede kalan nesnelerin görünümü değişebilir.</p>
<ul><li>Görüntü üzerindeki etkinin gücünü ayarlayabilirsiniz.</li><li>Farklı modelleri ve görüntü stillerini deneyebilirsiniz.</li><li>Oyunun özgün renklerini ve parlaklık dengesini koruyabilirsiniz.</li><li>Tek tuşla NR'yi açıp kapatarak aynı sahneyi karşılaştırabilirsiniz.</li></ul>

Sonuç oyuna, sahneye ve kullanılan ayarlara göre değişir.
### Ara kare üretimi (FG, Frame Generation)
<p>Ekran kartı, oyunun çizdiği karelerin arasına yeni görüntüler ekler.</p><p>Amaç kamera hareketlerini ve nesnelerin ekrandaki hareketini daha akıcı göstermektir.</p>

| Oyunun çizdiği FPS | Çarpan | Teorik ekran FPS'si |
|---:|---:|---:|
| 30 | 2× | 60 |
| 30 | 3× | 90 |
| 30 | 4× | 120 |
| 60 | 2× | 120 |
<p>Bu değerler matematiksel örneklerdir. Gerçek performans sonuçlarını göstermez. Çarpanı artırmak gecikmeyi azaltmaz. Çıkış 144 Hz ile sınırlıysa oyun saniyede 2× ile en fazla 72, 4× ile en fazla 36 gerçek kare çizer.</p><p>Kare üretimi oyun motorunun çalışma hızını aynı oranda artırmaz. Tepki süresi, oyunun ürettiği gerçek karelerden ve kullanılan görüntü işleme yöntemlerinden etkilenir.</p>

### Eski oyun köprüsü
<p>Birçok eski oyun 32 bit çalışır. Mochizuki NR, XeFG ve AMD MFG 64 bit bileşenler kullanır.</p><p>OpenNR'den gelen oyun köprüsü bu iki ortam arasında bağlantı kurar.</p>
<ul><li>Oyunun çizdiği görüntüyü 64 bit yardımcı programa aktarır.</li><li>Görüntü işleme ve kare üretimini burada gerçekleştirir.</li><li>İşlenmiş görüntüyü oyunun penceresinde gösterir.</li></ul>

Desteklenen 32 bit grafik arayüzleri:
<ul><li>DirectX 9</li><li>DirectX 10</li><li>DirectX 11</li><li>OpenGL</li></ul>

Bu yöntem sayesinde oyunun kendi yükseltme teknolojisine sahip olması gerekmez.
## Özellikler
### NR — Görüntü işleme
Lemmylevni 2.1.7'den itibaren tek NR motoru olarak Vulkan tabanlı Mochizuki kullanır.
#### Modeller
| Menüdeki model | Açıklama |
|---|---|
| `CC_SMALL_FP8` | Varsayılan, daha yeni ve işlem yükü düşük model. |
| `CC_SILVER_AARDWOLD` | Önceki model. Farklı bir görüntü sonucu isteyenler için alternatif. |

Her iki modelin de RX 9000 serisine yönelik optimize edilmiş seçenekleri bulunur.
<ul><li><code>CC_SMALL_FP8_OPTIMIZED</code></li><li><code>CC_SILVER_AARDWOLD_OPTIMIZED</code></li></ul>
<p>Optimize edilmiş seçenekler ACO desteği gerektirir. ACO, ekran kartının çalıştıracağı işlemleri önceden derleyen bir teknolojidir.</p><p>Bu seçenekler mevcut iki modelden hazırlanır. Dört ayrı model indirmeniz gerekmez.</p>

#### Görüntü ayarları
<ul><li><strong>Yoğunluk:</strong> Modelin görüntü üzerindeki etkisini ayarlar.</li><li><strong>Stil:</strong> Standart, doğal ve sinematik görüntü seçenekleri sunar.</li><li><strong>Geçiş sayısı:</strong> Modelin aynı görüntüyü kaç kez işleyeceğini belirler.</li><li><strong>Pozlama:</strong> Modelin sahneyi hangi parlaklık seviyesinde değerlendireceğini belirler.</li><li><strong>Model çözünürlüğü:</strong> NR işleminin kullandığı görüntü boyutunu ayarlar.</li><li><strong>RenoDX renk birleştirmesi:</strong> Modelin oluşturduğu değişiklikleri oyunun özgün parlaklık ve renk bilgileriyle birleştirir.</li></ul>

#### Görüntünün işlenme aşaması
<ul><li><strong>Yükseltmesiz NR:</strong> Oyunun tamamlanmış görüntüsünü işler. Eski oyunlarda kullanılan yöntemdir.</li><li><strong>Yükseltmeden önce NR:</strong> Uyumlu oyunlarda görüntüyü çözünürlük yükseltme işleminden önce işler.</li><li><strong>Yükseltmeden sonra NR:</strong> Uyumlu DirectX 12 oyunlarında yükseltilmiş görüntü üzerinde çalışır.</li></ul>

#### Geçiş modu

**Gerçek geçişler** seçilen işlem sayısını her kareye uygular. **Hızlı 2 Geçiş** hareket verisiyle çalışırken iki aşamayı dönüşümlü yeniler. Geçiş gücünün başlangıç değeri **2,00**. Bu seçenek açıkken kare yeniden kullanımı beklemeye alınır. Gerçek geçişlere dönünce uyumlu kayıtlı tercih tekrar kullanılabilir.

#### Kare yeniden kullanımı (Frame Reuse)
<p>Modeli her karede baştan çalıştırmak yerine önceki NR sonuçlarını hareket bilgisi yardımıyla yeni karelere taşır.</p><p>Dört çalışma yöntemi bulunur:</p>
<ul><li>Çift yönlü, bölünmüş işlem</li><li>Tek yönlü, bölünmüş işlem</li><li>Tek yönlü, tek kare</li><li>Çift yönlü, tek kare</li></ul>
<p>Bölünmüş yöntemler modelin hesaplamasını birden fazla kareye dağıtır.</p><p>Çift yönlü yöntemler komşu karelerin sonuçlarını kullanır ve görüntüyü geciktirebilir. Tek yönlü yöntemler tamamlanmış son NR sonucunu kullanır.</p><p>Deneyseldir. Hareket verisi gerektirir. Bazı yöntemler kare üretimi ve diğer görüntü seçenekleriyle birlikte çalışamaz.</p>

#### Hareket motorları
Oyunun hareket verisi sağlamadığı durumlarda görüntüler arasındaki değişimden hareket tahmin edilir. Bu yönteme optik akış denir.

| Motor | Açıklama |
|---|---|
| FidelityFX Optical Flow | OpenNR'den gelen varsayılan hareket motoru. |
| F5 | Kamera hareketini, sabit arayüzü ve hareket sırasında açığa çıkan arka planı ayrıca değerlendiren alternatif yöntem. |

F5 başlatılamazsa FidelityFX kullanılır.
#### Foveated NR
<p>Görüntünün merkezini tam yoğunlukta işler. Kenarlara doğru NR'nin hesaplama yoğunluğunu azaltır.</p><p>Hafif, orta ve güçlü seçenekleri bulunur. Deneyseldir ve varsayılan olarak kapalıdır.</p>

#### Parlak kenar halelerini azalt

NR sayfasında, Mochizuki model seçiminin yanında yer alır. Oyunun görüntüsü ile NR sonucunu karşılaştırıp sonradan beliren parlak çizgileri azaltmayı hedefler. Uyumlu yükseltme öncesi ve sonrası yüzeylerde ve yükseltmesiz SDR yolunda kullanılabilir. Temiz kurulumda kapalıdır.

#### Otomatik NR süreklilik koruması

Yerel DirectX 12 oyunlarında yükseltmeden önceki NR aşamasını kullanır. Dinamik çözünürlüğün otomatik olması, zamansal işlemenin açık olması ve hareket verisinin doğrulanması gerekir. DX9 köprüsünü ve yükseltmesiz NR’yi kapsamaz.

- Yeni profillerde otomatiktir. Güncellemede eski `MochizukiContinuity=false` değeri korunur.
- Tek yönlü Frame Reuse desteklenir. Bölünmüş yöntemde tek gerçek ağ geçişi gerekir. Çift yönlü mod seçildiğinde koruma devreye girmez.
- Kare hızı değiştiğinde son 32 geçerli aralık tutarlı olmalıdır. İki boyutta küçülme 30 saniye sürerse karar normal dinamik çözünürlük yönetimine bırakılır.
- Süre veya bellek yetmezse koruma geri çekilir. Oyunun NR girdisi göndermediği aralıkları dolduramaz.

#### Kısayollar
| Tuş | İşlev |
|---|---|
| Insert | Mod menüsünü açar ve kapatır. |
| Numpad 5 | NR'yi açar ve kapatır. |
| F6 | NR uygulanmış ekran görüntüsünü kaydeder. |
### Görüntü koruması — Eski oyunlar

<p>Lemmylevni'de geliştirilen görüntü koruma katmanı, oyunun kendi karesiyle NR sonucunu karşılaştırır.</p><p>NR'den sonra ve kare üretiminden önce çalışır.</p><p><strong>Menü konumu:</strong> Insert → NR → Gelişmiş → Model → Lemmylevni görüntü koruması</p>

| Özellik | Ne işe yarar? |
|---|---|
| Ton ve renk eşleme | Bir RGB kanalı bütün piksellerde aynı yönde hatalıysa kanala ortak bir düzeltme uygular. Doğru bir piksel o kanalı korur. |
| Eski renk düzeltmelerini kapat | Önceki profilden kalan ton, renk, siyah ve parlak alan işlemlerini kapatır. |
| Karşılaştırma için tek kare kaydet | Uygun 8 bit SDR karede oyun, ham NR ve sonuç görüntülerini yerel olarak kaydeder. |
| HUD koruması | Harita, cephane göstergesi ve yazılar gibi sabit arayüz öğelerini korur. |
| Dither | Gökyüzünde, siste ve karanlık geçişlerde görülen renk basamaklarını azaltır. |
| Sabit bölgelerde titreşim azaltma | Hareketsiz yüzeylerdeki görüntü dalgalanmalarını azaltmayı hedefler. |

Temiz kurulumda görüntü koruması kapalıdır. Eski profillerdeki renk tercihleri yeni eşleme seçilene kadar korunur. Eşleme için yükseltmesiz 8 bit SDR veya tam aralıklı 10 bit Rec.709 SDR (gama 2,2) gerekir. Frame Reuse kullanılırken kaynak kare doğrulanamazsa eşleme atlanır.

Karşılaştırma için `%LOCALAPPDATA%\Lemmylevni\Kareler` altındaki yeni klasörden `karsilastir.html` dosyasını açın. Görüntüyü geciktiren Frame Reuse veya foveation etkinken karşılaştırma kaydı alınmaz.

### Kare üretimi
#### Intel XeFG
Tek bir gerçek kare için birden fazla ara kare üretebilir.

| Çalışma yöntemi | Kodun desteklediği çarpan |
|---|---|
| 32 bit oyun köprüsü | 2×–8× |
| DirectX 12 | 2×–8× |
<p>8× fiziksel ekran kartında denenmedi.</p><p>Kullanılabilen üst sınır donanıma, sürücüye ve çalışan XeFG bileşenine bağlıdır.</p>
<ul><li>Seçilen çarpan kaydedilir.</li><li>Otomatik seçimde çalışan çarpan menüde gösterilir.</li><li>Desteklenen durumlarda dinamik çarpan kullanılabilir.</li><li>FPS sınırı, kare zamanlaması ve VSync ayarları bulunur.</li></ul>

#### Ara karelerde sabit HUD'u geri yükle
<p>HUD, oyunun harita, yazı ve durum göstergelerinden oluşan arayüzüdür.</p><p>Bu deneysel özellik, sabit ve opak arayüz parçalarını ayrı bir katman olarak XeFG'ye gönderir.</p><p>Ara karelerde arayüz bulanıklığını azaltmayı hedefler. Yalnız 32 bit oyun köprüsünde ve açıldığı oturum boyunca çalışır.</p>

#### AMD MFG (deneysel, 2×–6×)

Windows 11 ve uyumlu RX 9000 sistemlerinde OptiScaler iki giriş yolunu yönetir. Aynı anda ikinci bir kare üreticisi çalıştırmayın.

| Oyun | Kurucuda seçilecek çıkış |
|---|---|
| 64 bit DX12 ve yerleşik yükseltici | AMD MFG. Oyun içi yükselticiyi de açın. |
| Yükselticisiz DX12 veya DX11 | AMD MFG, eski oyunlar |
| 32 bit D3D9, D3D10/11 veya OpenGL | AMD MFG, eski oyunlar. 64 bit yardımcı otomatik kurulur. |
| 64 bit D3D9 | AMD MFG, eski oyunlar. d3d9.dll ile pencereli veya kenarlıksız çalıştırın. Özel tam ekran ve FLIPEX desteklenmez. |
| Doğrudan 64 bit Vulkan veya OpenGL | XeFG |

**Insert → FG** sayfasında etkin çıkışa bakın. Bağlı AMD sağlayıcısında çarpan canlı değişir. Çıkış veya giriş yolu değiştiğinde oyunu yeniden başlatın. Ekranda gösterilen son kare grubu, monitörde görülen FPS ölçümü değildir.

Eski oyunlarda AMD ön denetimi başarısızsa işlem XeFG ile yeniden denenir. Çalışan sunum zinciri içinde sağlayıcı değiştirilmez. Hatalı veri geldiğinde oyun kendi kareleriyle devam edebilir. Daha önce NrBackend=off ayarladıysanız XeFG'nin hareket hesaplayabilmesi için NrBackend=mochizuki gerekir. NR kapalı kalabilir. Modern yükseltici yolunda standart FSR FG devreye girebilir.

4K’da yüksek çarpan ek görüntü belleği gerektirir. [Bellek hesabı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.2-renk/evidence/2.2/cadence.md) · [Kurucunun değiştirdiği ayarlar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.2-renk/evidence/2.2.1/installer.md)

#### AMD FSR Frame Generation
<p>Uyumlu oyunlarda AMD'nin kare üretimi teknolojisini kullanır.</p><p>2× kare üretimi sunar. Yükseltmesiz NR ile OptiFG kullanılırken bu seçenek devre dışıdır.</p>

#### OpenFG
DLSS Frame Generation işlemlerini AMD ekran kartlarında çalıştırmaya yönelik alternatif kare üretimidir.
<ul><li>2×–6× çarpan seçenekleri bulunur.</li><li>Kullanıcının kendi <code>nvngx_dlssg.dll</code> dosyasını gerektirir.</li><li>DirectX 12 dışındaki çalışma yöntemleri deneyseldir.</li></ul>

### Çözünürlük yükseltme
OptiScaler, oyunun desteklediği yükseltme teknolojisini başka bir yükselticiyle kullanmanıza imkân verir.
<ul><li>AMD FidelityFX Super Resolution (FSR)</li><li>Intel Xe Super Sampling (XeSS)</li><li>NVIDIA DLSS girişleri</li><li>OpenSR</li></ul>
<p>Uyumlu DirectX 12 oyunlarında, FP8 destekleyen ekran kartları için otomatik FSR seçimi sürücünün sunduğu FSR 4.1.2 veya daha yeni 4.x sürümlerine öncelik verir.</p><p><strong>OpenSR</strong>, DLSS Super Resolution modellerini AMD kartlarda çalıştırmaya yönelik isteğe bağlı bir yükselticidir.</p><p>K, L ve M ön ayarlarını destekler. Kullanıcının kendi <code>nvngx_dlss.dll</code> dosyasını gerektirir. Kullanılabilen ön ayarlar dosyanın sürümüne bağlıdır.</p>

### Kurulum ve bakım
Türkçe kurucu bütün işlemleri `KUR.bat` üzerinden gerçekleştirir.
<ul><li>Oyunun 32 veya 64 bit olduğunu algılar.</li><li>Gerektiğinde kullanılan grafik arayüzünü sorar.</li><li>Değiştireceği dosyaları yedekler.</li><li>Mevcut kurulumun üzerine güncelleme yapabilir.</li><li>Eksik veya bozuk Mochizuki modellerini onarabilir.</li><li>Kurulum kaydına göre modu kaldırabilir.</li></ul>

64 bit güncellemelerde değişmemiş dosyalar SHA-256 ile tanınır. Aynı dosyaların tekrar yedeklenmesi önlenir.
### Menü ve kayıtlar
Türkçe menü iki görünüm sunar.
<ul><li><strong>Temel:</strong> Sık kullanılan görüntü işleme, yükseltme ve kare üretimi ayarları.</li><li><strong>Gelişmiş:</strong> Ayrıntılı görüntü, performans, zamanlama ve deneysel seçenekler.</li></ul>
<p>FPS göstergesinde kare hızı, NR işlem süresi, ekran kartı, işlemci ve sistem belleği bilgileri görüntülenebilir.</p><p>Donanım göstergeleri varsayılan olarak kapalıdır.</p>

#### NR süreleri

OptiScaler.log içindeki `NR perf per thread` satırları, NR etkin olduğu sürece iş parçacığı başına yaklaşık 15 saniyede bir yazılır. Her grupta çağrı sayısı, ortalama ve en uzun süre (mikrosaniye), ardından eşiği aşan çağrı sayısı yer alır. İç içe ölçümleri toplamayın. GPU süreleri gecikmeli gelebilir. `NR cache` satırı model önbelleğinin nasıl kullanıldığını gösterir.

#### Uzun kare aralıklarını okuma

`LemmyHitch217` kayıtları 50 ms üzerindeki aralıkların uçlarını izlemek içindir. İsteğe bağlı ayrıntılı kayıtta `LEMMY_217_TRACE=1` kullanılır. Aynı oturumun PresentMon verileriyle karşılaştırma kaynak kodundaki `tools/display217.py` aracıyla yapılabilir.

`LemmyFrame213` yaklaşık 30 saniyelik etkinlik pencerelerini özetler. Önce `series` alanına bakın. `XeFG-input` üretime giren oyun karelerini, `NR-…-call` ilgili NR çağrılarını izler. Ayrı satırları toplamayın. `over50ms` 50 ms’yi aşan aralıkların sayısıdır. `gap_us` en uzun aralığı mikrosaniye cinsinden verir. Örneğin 30 FPS tabanda olağan kare aralığı yaklaşık 33.333 µs’dir. GPU süreleri yaklaşık değerlerdir. Bu kayıtlar ekrandaki FPS’yi ve giriş gecikmesini ölçmez.

#### Pasif renk ölçümü
Lemmylevni, NR açıkken belirli aralıklarla üç görüntüyü karşılaştırır.
<ul><li>Oyunun özgün karesi</li><li>NR uygulanmış görüntü</li><li>Görüntü korumasından sonraki sonuç</li></ul>

İlk 15 saniyeden sonra 30 saniyede bir ölçüm yapılır. Sonuçlar görüntüyü değiştirmeden `OptiScaler.log` dosyasına yazılır.

| Kayıt | İçerik |
|---|---|
| `LemmySDR` | Siyah seviyesi, parlaklık, renk ve görüntü koruması ölçümleri |
| `LemmySR` | Oyunun kullandığı yükseltme bağlantıları |
| `LemmyNR` | Desteklenen durumlarda ekran kartı belleği kullanımı |
## Diğer modlardan farkı
| Özellik | OptiScaler | OpenNR OptiScaler | Lemmylevni |
|---|---|---|---|
| FSR, XeSS ve DLSS bağlantıları | Var | Var | Var |
| AMD kartta Mochizuki NR | Yok | Var | Var |
| 32 bit eski oyun köprüsü | Yok | Var | Var |
| Yükseltici olmadan NR | Yok | Var | Var |
| RenoDX renk birleştirmesi | Yok | Var | Var |
| Lemmylevni'nin sekiz seçenekli görüntü koruması | Yok | Yok | Var |
| 32 bit XeFG sabit HUD katmanı | Yok | Yok | Var |
| F5 hareket motoru | Yok | Yok | Var |
| Üç aşamalı pasif renk ölçümü | Yok | Yok | Var |
| Mochizuki süreklilik koruması | Yok | Yok | Var |
| Türkçe oyun içi menü | Yok | Var | Var |
| Türkçe kurulum, model onarımı ve kaldırma | Yok | Yok | Var |
<p><em>Karşılaştırma tarihi: 15 Aralık 2026. Tablo incelenen kaynak sürümlerini kapsar.</em></p><p>Mochizuki, görüntü işleme motorunu sağlar. OpenNR bu teknolojiyi OptiScaler'a ve eski oyun köprüsüne bağlar.</p><p>Lemmylevni ise bu altyapıyı eski oyunlardaki görüntü sorunlarına yönelik düzeltmeler, alternatif hareket tahmini, arayüz koruması ve Türkçe kurulum araçlarıyla genişletir.</p><p>2.1.7 sürümünden itibaren tek NR motoru Mochizuki'dir.</p>

## Hangi kart ve oyunlarda denendi?

### Lemmylevni 2.2 · Güncel ana paket

[Renk, iz ve kurulum ölçümleri](evidence/2.2-renk/README.md) · [Windows ve Linux denetimleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50859334837) · [Yayın ve indirme doğrulaması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50870043203)

Hareketli yüzey deneylerinde yazılımsal Vulkan ve iki farklı filtre kullanıldı. RX 9070 XT üzerinde bu paketle oyun görüntüsü, FPS ve giriş gecikmesi ölçülmedi.

Önceki test kayıtları [eski 2.2](evidence/2.2-ana/README.md), [2.2.1](evidence/2.2.1-ana/README.md), [ilk 2.2](evidence/2.2/README.md), [ilk 2.2.1](evidence/2.2.1/README.md) ve [2.2.2](evidence/2.2.2/README.md) raporlarında korunuyor.

### Lemmylevni 2.1.17

[Otomatik testler](evidence/2.1.17/README.md) Windows kurulumunu, 2.1.16’dan yükseltmeyi, CPU, D3D12 WARP ve yazılımsal Vulkan sonuçlarını kapsar. Bu sürüm için yeni fiziksel ekran kartı testi yok.

### Lemmylevni 2.1.16

RX 9070 XT’de 2560×1440 çözünürlükte Call of Duty 2, World at War, Black Flag Resynced ve Cronos oynandı. [Dört oyunun analizinde](evidence/2.1.16/oyun-analizi/README.md) NR süreleri, XeFG kaynak kare hızları, DX9 aktarımı ve SDR renk ölçümleri yer alıyor. Uçtan uca giriş gecikmesi ve önceki sürüme göre FPS kazancı ölçülmedi.

[Windows kurulum ve sürüm testleri](evidence/2.1.16/README.md) 32 ve 64 bit kurulumu, 2.1.15’ten yükseltmeyi, CPU, WARP ve yazılımsal Vulkan sonuçlarını kapsıyor.

### Lemmylevni 2.1.15

Windows kurulum testleri geçti. Görüntü koruması testinde 1.220 kare 2.1.14 ile birebir eşleşti. [Ölçüm koşulları ve sınırlar](evidence/2.1.15/README.md)

<details>
<summary>Önceki sürümlerin oyun ve test sonuçları</summary>

### Lemmylevni 2.1.3
| Test ortamı | Bilgi |
|---|---|
| Ekran kartı | AMD Radeon RX 9070 XT |
| Çözünürlük | 2560 × 1440 |
| Oyun | Call of Duty: World at War |
| Grafik arayüzü | DirectX 9, 32 bit |
| Oyun süresi | 38 dakika |

XeFG oturum boyunca açık kaldı. Çarpan değişikliklerinde sorun kaydedilmedi. Deneysel HUD katmanı üç dakika çalıştı. Oturumda çökme kaydı bulunmadı.
### Lemmylevni 2.1.4
<ul><li>World at War'da pasif renk ölçümü çalıştı.</li><li>Exodus Demo'da NR son görüntü üzerinde çalıştı. Yükseltme bağlantısının etkin olduğu doğrulanamadı.</li></ul>

### Lemmylevni 2.1.10

- [Windows derlemesi ve testler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49769545308) kapsamında 32 ve 64 bit temiz kurulum, 2.1.9’dan güncelleme, model onarımı ve kaldırma sınandı. Tam pakette 142 kontrol geçti. İki mimaride de güncelleme ve onarım sonrasında testteki `OptiScaler.ini` dosyası bayt bayt aynı kaldı.
- WARP ile 1440p ve 2160p görüntü testleri yapıldı. Sekiz sentetik kask örneğinin tamamında kenardaki fazla parlaklık azaldı.
- Bu sürüm için fiziksel ekran kartında oyun performansı, giriş gecikmesi ve görüntü kalitesi ölçülmedi.

### Lemmylevni 2.1.11

- [Windows derlemesi ve testleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49900232399) kapsamında 32 ve 64 bit ilk kurulum, 2.1.10’dan geçiş, onarım ve kaldırma dahil 142 kontrol geçti.
- WARP üzerinde 1440p ve 2160p karşılaştırmaları, sekiz kask örneği ve 72 ek kenar testi geçti. [Test raporu](evidence/2.1.11/README.md) deney koşullarını ve 2.1.10 ile farkları açıklıyor.
- Fiziksel ekran kartında 2.1.11’in FPS, takılma, giriş gecikmesi ve görüntü kalitesi ayrıca ölçülmedi.

### Lemmylevni 2.1.12

- [Windows derlemesi ve testleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49911313251) kapsamında 32 ve 64 bit temiz kurulum, 2.1.11’den güncelleme, onarım ve kaldırma dahil 142 kontrol geçti.
- WARP’ta 1440p ve 2160p kontrolleri geçti. Ayrı testlerde 108 sentetik yüzey, kamera dönüşü, sabit arayüz ve hareketli parçacıklar karşılaştırıldı. [Ölçüm raporunda](evidence/2.1.12/README.md) tek piksellik keskin kenarlarda kalan parlaklık da yer alıyor.
- Fiziksel RX 9070 XT’de ve gerçek oyunlarda 2.1.12’nin kare süresi, giriş gecikmesi ve görüntü kalitesi ölçülmedi.

### Lemmylevni 2.1.13

- [Derleme ve testler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49927390615) içinde 32 ve 64 bit temiz kurulum, 2.1.12’den güncelleme, onarım ve kaldırma dahil 142 kontrol geçti.
- WARP’ta 1440p ve 2160p karşılaştırmaları yapıldı. [Ölçüm raporu](evidence/2.1.13/README.md) hareket, HUD, hale ve 10 bit SDR deneylerini ayrı ayrı ele alıyor.
- Fiziksel RX 9070 XT’de ve gerçek oyunlarda FPS, giriş gecikmesi, mikro takılma veya görüntü kalitesi ölçülmedi.

### Lemmylevni 2.1.14

- [Windows kurucu testleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50130490235/job/154587609169) ve [yayın denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50136608554) geçti. 32 ve 64 bit kurulumlarda 2.1.13’ten yükseltme sırasında mevcut INI dosyası bayt düzeyinde korundu.
- [Sürüm raporunda](evidence/2.1.14/README.md) beş görüntü boyutu, 605 karelik hareket ve derinlik karşılaştırması, 30×2, 36×4, 48×3 ve 72×2 benzetimleri ile fiziksel kartta sınanmayan yollar yer alıyor.

</details>

### Ekran kartı uyumluluğu
| Ekran kartı | Durum |
|---|---|
| RX 9000 serisi | Ana hedef. RX 9070 XT için 2.1.16 ve önceki sürümlere ait oyun kayıtları mevcut. |
| RX 7000 serisi | Deneysel çalışma dosyaları mevcut. Bu paketle gerçek kart doğrulaması yapılmadı. |
| RX 6000 serisi | Deneysel çalışma dosyaları mevcut. Bu paketle gerçek kart doğrulaması yapılmadı. |
| Diğer ekran kartları | Doğrulanmadı. |

64 bit Windows gereklidir. 32 bit oyunlarda da görüntü işleme için 64 bit yardımcı program çalışır.
## Kurulum
1. Oyunu kapatın. ZIP dosyasının tamamını oyun klasörü dışında boş bir klasöre çıkarın.
2. **KUR.bat** dosyasını açın ve **1 · Kur / güncelle** seçeneğini kullanın.
3. Oyunun çalıştırılabilir dosyasının bulunduğu klasörü seçin.
<p>Oyun içinde <strong>Insert</strong> tuşuyla menüyü açın. Görüntü işleme için <strong>NR</strong>, kare üretimi için <strong>FG</strong> sayfasını kullanın.</p><p>Onarım ve kaldırma işlemleri için kurulum paketini saklayın.</p>

[Ayrıntılı kurulum kılavuzu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.2-renk/lemmylevni/OKU.md)

## Bilinen sınırlar

- AMD MFG için 2×–6×, seçilebilir çarpan aralığıdır. Ekranda gerçekten görülen hız sürücüye, kare zamanına ve ekran sınırına bağlıdır.
- Yeni eşleme 8 bit veya doğrulanmış 10 bit SDR gerektirir. Eski sahne seçenekleri yalnız desteklendikleri biçimlerde çalışır. Parlak kenar filtresi ayrıca desteklenen doğrusal yüzeylerde çalışabilir. Bu testler tam HDR uyumluluğunu doğrulamaz.
- Sabit HUD katmanı çit ve fayans gibi tekrarlayan desenleri arayüz sanabilir.
- Kare yeniden kullanımı bazı görüntü işleme seçeneklerinin devre dışı kalmasına neden olabilir.
- NR'nin ekran kartına getirdiği yük oyuna, modele ve ayarlara göre değişir.
- Çarpanı artırmak gecikmeyi azaltmaz. Ekranda gösterilen kare sayısı ekran yenileme hızıyla sınırlıysa (VSync açık ya da FPS sınırı ekran hızında), oyunun çizdiği gerçek kare sayısı en fazla ekran hızı ÷ çarpan olur. Örneğin 144 Hz ekranda 2× ile en fazla 72, 4× ile en fazla 36 gerçek kare çizilir.
- Her oyunda bütün özelliklerin birlikte çalışacağı garanti edilmez.

## Kullanılan projeler ve teşekkürler
Lemmylevni, aşağıdaki projelerden ve geliştiricilerin çalışmalarından yararlanır.

| Proje | Katkısı | Lisans |
|---|---|---|
| [OptiScaler](https://github.com/optiscaler/OptiScaler) — cdozdil ve katkıcılar | Yükseltme, kare üretimi, menü ve oyun bağlantıları | GPL-3.0 |
| [OpenNR OptiScaler](https://github.com/MatheusFerreiraS/OpenNR-OptiScaler) | AMD NR altyapısı ve 32 bit oyun köprüsü | GPL-3.0 |
| [Mochizuki DLSSNR-AMD](https://gitlab.com/mochizuki0323/DLSSNR-AMD) — mochizuki0323 | Vulkan tabanlı NR motoru | MIT |
| [DLSSNR-RDNA3](https://github.com/mauri870/DLSSNR-RDNA3) — mauri870 | Deneysel RDNA3 çalışma altyapısı | MIT |
| [NoExcuse-FG v1.5.5.1](https://github.com/versodv/noexcuse-fg/tree/795c5c85e5bbc1c87328dd7a438d011c8e6ba51e) — versodv | [AMD MFG uyarlamasının temeli](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.2-renk/tools/amd-mfg/NOTICE.md) | MIT (bu sürüm) |
| [OpenFG](https://github.com/OpenNeuralRendering/OpenFG) | Alternatif kare üretimi | GPL-3.0-or-later |
| [OpenSR](https://github.com/OpenNeuralRendering/OpenSR) | Alternatif çözünürlük yükseltme | GPL-3.0-or-later |
| [OptiScaler-F5-DLSSNR-Multipass](https://github.com/janblade/OptiScaler-F5-DLSSNR-Multipass) — janblade | Optik akış, sahne kesimi ve hareket güven maskesi | GPL-3.0 |
| DLSS5-Feeder — Jean-Laurent ROUZIES ve NIGos | F5'in yararlandığı algoritmalar | MIT |
| [Dagherbou/OptiScaler_DLSSNR](https://github.com/Dagherbou/OptiScaler_DLSSNR) | İlk DLSS-NR entegrasyonu | GPL-3.0 |
| [wilsjo2/OptiScaler-DLSSNR-PreSR-Multipass](https://github.com/wilsjo2/OptiScaler-DLSSNR-PreSR-Multipass) | Yükseltme öncesi çoklu NR geçişleri | GPL-3.0 |
| [MatheusGViana](https://github.com/MatheusGViana/dlss-5-amd-project) | AMD bağlantısı ve erken entegrasyon çalışmaları | Belirtilmemiş |
| [TheAutomatic](https://github.com/TheAutomatic/dlss-5-amd-project) | OpenNR'nin yararlandığı AMD bağlantısı ve işlem zamanlaması çalışmaları | Belirtilmemiş |
| Kien | Erken entegrasyon çalışmaları | MIT |
| [OptiScalerDp4aUnlock](https://github.com/Coldwood1026/OptiScalerDp4aUnlock) — Coldwood1026 ve YiBoF | XeFG çoklu kare üretimi ve zamanlama | GPL-3.0 |
| burak113/OptiScaler | FSR Ray Regeneration entegrasyonu | GPL-3.0 |
| [RenoDX](https://github.com/clshortfuse/renodx) — clshortfuse | NR sonucunun oyun renkleriyle birleştirilmesi | MIT |
| PEQHUB/RenoDX-DLSS5-Generic | Renk ve parlaklık birleştirme yöntemleri | MIT |
| [FoveatedDLSS5](https://github.com/maximedgoulet/FoveatedDLSS5) | Görüntü merkezine öncelik veren hesaplama yöntemi | MIT |
| [NRLive](https://github.com/Caliel666/NRLive) | FPS göstergesindeki donanım bilgileri | GPL-3.0 |
| AMD FidelityFX SDK | FSR yükseltme ve kare üretimi | SDK lisansları |
| [AMD Display Library](https://github.com/GPUOpen-LibrariesAndSDKs/display-library) | Ekran kartı sensörleri | MIT başlık dosyaları |
| Intel XeSS SDK | XeSS, XeFG ve XeLL | Intel Simplified Software License |
| Microsoft DirectX Agility SDK | DirectX 12 çalışma bileşenleri | Microsoft lisansı |
| Dear ImGui | Oyun içi kullanıcı arayüzü | MIT |
| FreeType | Yazı tipi işleme | FTL |

Bu projelerin geliştiricilerine ve katkıda bulunan herkese teşekkürler.
## Lisans
<p>Lemmylevni, OptiScaler ile aynı GPL-3.0 lisansını kullanır.</p><p>Mochizuki NR kodu MIT, F5 optik akış kodu GPL-3.0 lisanslıdır.</p><p>Diğer bileşenlerin lisans ve atıf belgeleri kaynak kodunda ve kurulum paketindeki <code>Licenses</code> klasöründe bulunur.</p>

[GPL-3.0](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.2-renk/LICENSE) · [Mochizuki MIT](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.2-renk/third_party/mochizuki/LICENSE) · [F5 lisansı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.2-renk/OptiScaler/legacy_motion/LICENSE)
## Geliştirme
[Geliştirme dalı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/work/lemmylevni-2.2-renk) · [Kaynak kodu (2.2)](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/lemmylevni-2.2-renk) · [Araştırmalar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/lemmylevni-2.2-renk/arastirma) · [Testler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50859334837) · [Proje geçmişi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ana/DAL-ENVANTERI.md)
