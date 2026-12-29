# Sabit dış yüzeyde NR profili, model ve hareket geçişleri

## Deney ve sınırları

Başlangıç `780a74201156f2295a0f7774d1ee16286f46c2bd`. İlgili ürün kodu `3dfe22ae59c20866a02a05496720c6e11a3a685c` ile aynı. Tanı betikleri ekli değildi. Bildirilen dört sorunlu boyut ve CPU deneylerinin girdileriyle bağımsız tekrar yapıldı. Diğer dokuz boyut bu denetim için seçildi. [Önceki sekiz düzeltme turu](GRID-DERINLIK.md) ve [eski CoD2 kaydı](COD2.md) ayrı karşılaştırmalardır.

`tests/lemmylevni2/foveation210.py`, `grid222.inc` ve `grid_audit222.inc` gerçek ürün işlevlerini C++20 ile derler. Profil boyutu `Foveation.h` içindeki Preset ve MakeGrid'den gelir. Present seçimi, ana bilgisayarın HoldPresentGrid çağrısı, çalışma zamanı dışa aktarımı, SelectGrid, DrsExtent, EnsureFrameNetwork, olağan EnsureNetwork, hareket tercihi ve kaynak kimliği birlikte sınanır. D3D nesneleri, saat, işlemci iş parçacığı, Vulkan gönderimi, VRAM sayacı ve ağ kurulumunun donanım tarafı benzetimdir. Başarı şartı, uygun ortamda gerçek karar yolunun hedef anahtarı kurulum noktasına ulaştırması, beklenen boyut, biçim, model ve geçerli kare kimliğinin eşleşmesidir. Sürekli eski boyutta kalmak testin başarısız olmasına neden olur. Aşağıdaki sayılardan kullanıcı hata oranı, gerçek oyun FPS'i, piksel eşliği veya fiziksel gecikme çıkarılamaz.

## Bulgu kayıtları

| Kimlik ve etki | İlk başarısız örnek | Sonuç ve kapsam |
|---|---|---|
| G1 · Yüksek, profil uygulanmıyor | 1920×1080 Orta → Güçlü seçilince 1536×960 → 1216×768 için 100.000 eski girdi, 0 başlatma ve 0 kurulum. 624 koşulda 32 ret | 624/624 hedef kuruldu, 0 sonuçsuz çağrı. Dört ek çözünürlükte 192/192 kuruldu. |
| G2 · Yüksek, model seçimi uygulanmıyor | İkinci çağrıda INT4 kapatıldığında üç durumun her birinde 99.999 kez eski anahtar kaldı | Üçü de istenen anahtarı kurdu. Eski ağda geçici çalışma ve tek kuyruk aşağıda ayrıldı. |
| G3 · Yüksek, hareket değişiminde NR kaybı | 2560×1440 → 2240×1344 hazırlığında 68. çağrıda jitter hizası değişince RG32F ve RG16F başlangıçlarında ayrı ayrı 69/136 ret | İki yönde 0/136. İki sabit kontrol yine 0/136. Değişiklik 1–137 arasındaki her çağrıya taşındı. Son biçim ve kurulum doğrulandı. |
| G4 · Yüksek, hazırlığı iptal ederken kayıp | İlk G3 onarımından sonra, hareket biçimini değiştirip B hazır olmadan A’ya dönünce iki yön toplamı 272/272 ret | 0/272 ret. İptal edilmiş B atıldı, aynı boyutta yeni bir ağ başlatılmadı. |
| G5 · Yüksek, hareketi yeniden açarken kayıp | Zamansal geçmiş kapalıyken başlatılan geçişte geçmişi açınca, hareket kaynağı önceden yokken veya önceki boyutta RG16F/RG32F tamponu korunmuşken 408/408 ret | 0/408 ret. Yeni vektörler uygun yeni tamponlarla devrede, eski girdiden görüntü tekrarı yok. |

Bu beş kayıt yazılım deneyinde düzeltildi ve doğrulandı. Fiziksel oyun koşulu ölçüm bekliyor.

## Kök neden ve onarım

**G1.** Sabit dış yüzeyde açık profil seçimi, en-boy oranı farkı 0,02 altında olduğunda bir oyun DRS adımı gibi reddediliyordu. Eşik eski API için korundu. Kare bilgili yolda uygun profil seçildiğinde, tam boyut, biçim ve hazır aday eşleşirse otomatik DRS başlangıcı yenilenir. Aksi halde eski DRS kaydı korunur. Gerçek yeniden tahsis, kısmi görüntü ve eski API için olumsuz kontroller DRS 0/1/2 ile çalışır. Hazırlanmakta olan veya geri çekilmiş aday başlangıcı değiştiremez.

13 dış boyut 1280×720, 1366×768, 1600×900, 1920×1080, 2048×1152, 2560×1440, 2560×1600, 3440×1440, 3840×1600, 3840×2160, 4096×2160, 5120×2880 ve 1680×1050. Her biri 12 yön, DRS kapalı veya otomatik ve RGBA8 veya BGRA8 ile denendi. Başlangıçta 1920×1080 Orta ↔ Güçlü, 2048×1152 Hafif ↔ Orta, 2560×1600 Hafif ↔ Güçlü ve 3840×2160 Hafif ↔ Orta takıldı. Üretim boyut hesabıyla aynı eşiğe takılacak ek çiftler 1920×1200, 2560×1080, 1280×800 ve 1536×864 için bulundu. Bunların da tüm yönleri denendi.

**G2.** Önceki `Serves` yalnız boyut ve rengi eşleştiriyordu. İsteğe bağlı profil ertelendiğinde artık tam ağ anahtarı değişmişse mevcut olağan model kabulü çalışır. İki farklı hedefin bellek retleri birbirinin bekleme süresini silemez. İkisi de sığmadığında 100.000 güncel çağrıda iki başlangıç bütçe sorgusu yapıldı. Bütçe kademeli yükseldiğinde önce eski boyutta istenen model, ardından istenen yeni boyut kuruldu. Yeniden deneme sınırının bir milisaniye öncesi ve tam sınır sınandı. Kalıcı reddin nedeni LemmyGridDecision220 kaydında ve olağan ağ günlüğündedir. Adayın seçilmesi etkin ağ kanıtı olarak kullanılmaz.

| G2, 100.000 çağrı | Yeni isteğe göre önceki anahtarın kaldığı çağrı | Kabul | Sonuçsuz |
|---|---:|---:|---:|
| Önceki oran reddi, uygun bellek | 4 | 100.000 | 0 |
| Tek Vulkan kuyruğu | 2 | 99.998 | 2 |
| Yalnız aynı boyuta yetecek bütçe | 2 | 100.000 | 0 |

Tek kuyrukta isteğe bağlı iç boyut değişimi ertelenir. Bağımsız model değişikliği aynı kuyruğu kullanan olağan hazırlık yolundan geçer. Benzetimde işin bitişi dördüncü çağrıya ayarlandı. Bu nedenle iki çağrı hazırlık yanıtıdır, bu sırada önceki çıktı gösterilmiş gibi sayılmadı. Gerçekte kaç çağrı süreceği ölçülmedi.

**G3–G5.** Yükseltmesiz Present için kamera kayması sıfır olsa da hizalama işlemi vektör dokusunu RG16F'den RG32F'ye çevirir. Eski ağda çalışan her çağrı o anki oyunun vektörlerini kabul edilmiş biçimde alır. `MochizukiBackend::Record` başarılı PrepareFrame sonrasında gerçek dönüşümü izler, aynı boyutta hareketsiz kare önceki tampon bilgisini kaybetmez. Yeni biçim başarılı boyut değişiminde alınır. Hiç hareket tamponu bulunmuyorsa aktif hazırlık sırasında ilk tahsis ertelenir. Önceki profile dönüşte çalışma zamanı eski boyutta sürdürme kararını, iptal edilen derlemenin sonucu atılana kadar korur. Sürekli durum sorgusu, yeni CPU–GPU beklemesi veya kullanıcı ayarı yazma eklenmedi. Ortak Sade, yön, FG ve gecikme hesabı değiştirilmedi.

## Tekrar

```sh
for seed in 222 927081 734968; do
  LEMMY_AUDIT_SEED=$seed python3 -IB tests/lemmylevni2/foveation210.py || exit 1
done
```

Mevcut CI çağrısı varsayılan 222 tohumu ile çalışır. ASan ve UBSan açık. Her tohum 256 yeni olay sırası üretti. Profil, kapatıp açma, model, jitter, kilit reddi, iptal ve üçüncü hedef için sırasıyla 25.450, 25.337 ve 25.947 geçici girdi güncel kaldı. 137 ileri ve 141 ters INT4 sınırı, önceki 276 hazırlık çağrısı, 900 boyut değişimi ve 135.450 korunan çağrı da geçti. Aynı döngünün kareleri bağımsız istatistiksel örnek sayılmadı.
