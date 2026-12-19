# Lemmylevni 2.1.16 · Dört oyunda RX 9070 XT ölçümleri

**19 Aralık 2026 · Radeon RX 9070 XT · 26.12.1 · 2560×1440 · [1a44bfe](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/1a44bfe290282808d79ccdfa20b86d04b3a36e81)**

[Ölçüm tabloları](olcumler.json) · [Sürüm testleri](../README.md) · [2.1.15 oyun analizi](../../2.1.15/oyun-analizi/README.md) · [Oyun arşivi](../../README.md)

**En belirgin sonuç Cronos’ta.** Oyun renk biçimini 74 kez değiştirdi. Mochizuki’nin tamponu yeniden kullanma sayacı en az 64’e ulaştı. İlk iki ölçüm penceresinin ardından 16.421 NR kayıt çağrısının tamamı 2 ms’nin altında kaldı. DX9 oyunlarında en uzun ölçülen aktarım adımı yüzeyi kilitlemekti. Renk korumaları açıkken incelenen 22 karenin tamamında kenarlardaki parlaklık taşması azaldı.

Oyuncu dört oturumun ardından genel deneyimini çok olumlu değerlendirdi. Oturumlar normal oynanıştan geliyor. Aynı sahne ve ayarlarla önceki sürüme dönülmedi. Bu nedenle aşağıdaki değerler sürümler arası FPS kazancını, giriş gecikmesini veya her ayrıntının korunduğunu göstermez.

## Oturumlar ve NR süresi

| Oyun | OptiScaler kayıt aralığı | NR yolu ve ağ boyutu | XeFG | GPU örneği | Ortalama | Tepe |
|---|---|---|---|---:|---:|---:|
| Call of Duty 2 | 22:50:24–23:00:25 | DX9 köprüsü · 2560×1440 | 2× ve kapalı | 50.612 | 9,588 ms | 508,011 ms |
| Assassin’s Creed Black Flag Resynced | 23:00:55–23:03:27 | DX12 · yükseltme öncesi 2128×1200 | 2× | 5.708 | 6,443 ms | 70,006 ms |
| Cronos The New Dawn | 23:03:32–23:12:05 | DX12 · yükseltme öncesi 1708×960 | 4× → 3× | 17.008 | 4,652 ms | 12,507 ms |
| Call of Duty World at War | 23:12:11–23:15:00 | DX9 köprüsü · 2560×1440 | 2× ve kapalı | 11.428 | 9,684 ms | 33,140 ms |

Tabloda D3D12 zaman damgalarıyla ölçülen NR yolunun tamamı yer alıyor. Bu aralığa ağın yanında aktarım, koruma ve kuyruk beklemeleri de girebilir. Başlatma, menü ve ayar geçişleri dahil. Tepe süreleri ekranda görülen donma süresi olarak yorumlanamaz. Oyunların iş yükleri ve ölçüm aralıkları farklı.

Dört oyunda da Mochizuki tek geçiş çalıştı. Black Flag’de `CC_SILVER_AARDWOLD`, diğerlerinde `CC_SILVER_AARDWOLD_OPTIMIZED` kullanıldı. ACO önbelleğinde sırasıyla 33, 31, 32 ve 33 isabet kaydedildi, kaçırma yoktu. Ağlar tablodaki sırayla 1,2 / 1,2 / 1,3 / 1,4 saniyede hazır oldu. Her iki DX12 oyunu FSR 4.1.2 sürücü sağlayıcısını otomatik seçti.

## Cronos The New Dawn

### Biçim değişimlerinde ne oldu?

Oyun 1705×960 etkin görüntüyü 1708×960 yüzeyde işledi. DXGI 10 ve 26 biçimleri için aynı RGBA16F ağı kullanıldı. 75 tampon kaydında 74 geçiş var. Günlük iki yavaş tampon ayırma çağrısı gösteriyor. İlki 5,54 ms, ikincisi 9,42 ms sürdü. İlk yeniden kullanım 23:05:22,486’da, 64’üncü 23:11:35,387’de kaydedildi. Sayaç her isabette yazılmadığından kesin toplam bilinmiyor.

| CPU’da NR komutlarını kaydetme | Çağrı | En az 2 ms | En uzun |
|---|---:|---:|---:|
| İlk iki rapor, iki tampon biçiminin ilk kullanımı dahil | 638 | 2 | 122,959 ms |
| Kalan 26 rapor | 16.421 | 0 | 1,888 ms |

[2.1.15 oturumunda](../../2.1.15/oyun-analizi/README.md) 29 biçim geçişi ve başlangıç dışında 61 yavaş kayıt çağrısı vardı. Bu oturumda iki tampon hazır olduktan sonra aynı tür uzun çağrı tekrarlanmadı. Bu bulgu belirli bir takılma kaynağıyla ilgili. Diğer kare aralığı sıçramaları aşağıda ayrıca gösteriliyor.

### NR ve XeFG

- Açılışta 80 köprü çağrısı NR çıktısı vermedi. Ağ hazırlanırken geçen bu dönemin ardından ilk sonuç 23:04:53,978’de geldi. RenoDX aşamasında giriş yerinde okundu ve köprü sonucu doğrudan aldı.
- 23:06:25’te kısayolla kapatılan NR, 23:06:26’da tekrar açıldı. İlk kapalı DX12 çağrısıyla yeniden etkinleşme arasında 1,345 saniye geçti. DX12 yeniden etkinleşme kaydından 0,561 ms sonra ilk yeni NR çıktısı kaydedildi. Ön ve son aşamadaki 65’er çağrı aynı kareleri kapsayabilir.
- Mochizuki 17.585 iş ve birer kez sayılmış 17.581 GPU zaman çifti bildirdi. Geç, geçersiz, çalışmamış ve eşleşmeyen sayaçların tamamı sıfırdı. Son 120 ölçümün medyanı **4,04 ms**, 95. yüzdeliği **4,10 ms**. Kapanıştaki üstel hareketli ortalama Vulkan ölçümünde 3,98 ms, yalnızca ağda 3,95 ms idi. Bu sayaçlar D3D12 kopyalarını kapsamıyor.
- XeFG 23:06:18’de 4×’ten 3×’e geçti. 4× için 16 rapordaki kaynak hız medyanı **36,0 FPS** (35,9–36,1), 3× için 69 raporda **43,6 FPS** (38,2–48,4). Bunlar `real frame` alanından geliyor. Son raporda zamanlayıcıya 20.219 çağrı yapılmış, ret sayısı sıfır. Üretilen karelerin ekrandaki hızı ölçülmedi.

## Assassin’s Creed Black Flag Resynced

XeFG’nin ihtiyaç duyduğu hareket ve derinlik verileri, 438 eksik çağrının ardından 463’üncü karede geri geldi. Geçmiş sıfırlandı. NR 74 sonuçsuz başlangıç çağrısından sonra 23:01:18,364’te çıktı verdi. İlk yapılandırmada Frame Reuse mod 1, iki karelik döngü ve 560 MiB çalışma alanı kaydedildi. RenoDX girişi yerinde okudu, sonucu çıkış yüzeyine yazdı.

Menü açıkken iki ayar iletildi. Hangi değerlerin değiştiği günlükte yok. Son 40 iş parçacığı raporunda 2.403 GPU örneğinin ortalaması **7,784 ms**, en yükseği **8,126 ms** oldu. 11 örnek en az 8 ms sürdü. Son iki XeFG giriş penceresindeki 2.409 aralığın hiçbiri 50 ms’yi aşmadı. Bu pencerelerin 99. yüzdelik üst sınırları 27 ve 28 ms idi.

## Call of Duty 2 ve World at War

### DX9 aktarımı

Her iki oyunda da proxy ve host aynı sayıda 600 karelik özet üretti. Aşağıdaki süreler CPU tarafındaki çağrıların geçen süreleridir. Host ve proxy farklı aşamalarda çalıştığı için sütunlar toplanmamalı.

| Oyun | Aktarım | Okuma çağrısı | LockRect ort. / tepe | LockRect > 1 ms | Satır kopyası | Host gönderimi |
|---|---:|---:|---:|---:|---:|---:|
| Call of Duty 2 | 52.200 | 0,007 ms | 4,295 / 35,815 ms | 52.168 | 0,613 ms | 0,780 ms |
| World at War | 11.400 | 0,004 ms | 4,015 / 82,779 ms | 10.799 | 0,618 ms | 0,677 ms |

`GetRenderTargetData` sonrasındaki `LockRect` çağrısı ortalamada satır kopyasının 7,0 ve 6,5 katı sürdü. Bir sonraki incelemede yüzeyin ne zaman okunabilir hâle geldiğini ölçmek öncelikli. Bu sayaç, kilitleme süresinin ne kadarının doğrudan GPU beklemesi olduğunu ayıramıyor. Host sütunu `UpdateSubresource` çağrısını ölçüyor. İki uçta da `invalid=0` ve `dropped=0`. İkinci sayaç gönderilemeyen ölçüm özetlerini gösterir, oyun karesi kaybını ölçmez.

### Kaynak kare hızı ve ayar geçişleri

| Oyun | XeFG 2× açık, menü kapalı | Medyan | Aralık | Host sunum aralığı ayarı |
|---|---:|---:|---:|---:|
| Call of Duty 2 | 25 pencere | 72,00 FPS | 49,36–72,80 | 0 |
| World at War | 5 pencere | 65,78 FPS | 62,18–66,39 | 1 |

Ardışık iki host kaydının arasındaki 600 kare geçen saniyeye bölündü. İki uçta da menü kapalı ve FG açık olmalı. Arada menü, XeFG veya NR kısayolu değişen pencereler ve OptiScaler günlüğü sonrasındaki aralıklar çıkarıldı. Özellikle World at War örneklemi küçük.

- **Call of Duty 2** oyununda XeFG 22:52:12–22:52:42 arasında kapalıydı. 22:56:06’dan sonra kapalı kaldı. NR kısayolla iki kez kapatılıp açıldı. Frame Reuse kayıtlarında 22:56:13’te mod 0, 22:56:42 ve 22:59:42’de mod 1 görünüyor. 508,011 ve 432,812 ms’lik GPU tepeleri ilk iki mod kaydıyla aynı ölçüm pencerelerine denk geldi. Nedeni kare bazında doğrulanamadı. Host günlüğü 23:00:39’a kadar sürdü.
- **World at War** oyununda XeFG 23:13:28’de kapandı ve 23:14:29’da geri geldi. Bu sırada host kare sunmaya devam etti. NR kısayolu 23:14:23–23:14:25 arasında kapalıydı. Son iki host örneğinde XeFG yeniden açık.

## Renk ve ayrıntı

İki DX9 oyununda 8 bit SDR için 25 karşılaştırma var. Her birinde oyun görüntüsü, ham NR ve koruma sonrası çıktı aynı 36.864 noktada ölçüldü. İki başlangıç karesinde eski siyah ve açık renk korumaları kullanıldı. Bir karede eşleme alanı eksikti. Aşağıda yalnız `levelMatch=1` kaydı olan **22 kare ve 811.008 örnek noktası** var.

| Oyun | Kare | Kaynağa ortalama OKLab uzaklığı, NR → çıktı | Kenar noktası | Parlaklık taşması, NR → çıktı | Değişim |
|---|---:|---:|---:|---:|---:|
| Call of Duty 2 | 18 | 0,03594 → 0,03595 | 49.604 | 2,079 → 2,011 | −%3,26 |
| World at War | 4 | 0,02387 → 0,02380 | 24.089 | 1,734 → 1,676 | −%3,35 |

Kenar taşması, kaynak görüntüdeki 5×5 komşuluğun parlaklık aralığını aşan miktardır. Yalnız aralığı 40 kod değerinden geniş noktalar sayıldı. Her karede ortalama taşma azaldı. Genel renk uzaklığı iki oyunda da çok az değişti. Aynı anda hale koruması, zamansal koruma ve dither açıktı. `levelMatch=1` bir ayar değeri. Gerçekte hangi piksele ne kadar düzeltme uygulandığı kaydedilmedi. Sonuç yalnızca ton eşlemeye bağlanamaz.

| Son görüntü eksi oyun, 0–255 parlaklık ölçeği | Koyu | Orta | Parlak |
|---|---:|---:|---:|
| Call of Duty 2 | +2,45 | −3,58 | −10,30 |
| World at War | −1,60 | +1,38 | −20,17 |

Bantlar kaynağın parlaklığına göre belirlendi. 32 ve altı koyu, 192 ve üzeri parlak. World at War’da 4.593 parlak noktanın 4.454’ü tek kareden geldi. İki oyunda da ham NR’den son görüntüye geçerken genel ortalama parlaklık yaklaşık 0,024 kod azaldı. Kaynakla farkın çoğu ham NR aşamasında zaten vardı. Bu özetlerle ince doku kaybı, hareketli izler, 10 bit SDR veya 4K oyun kalitesi değerlendirilemez.

## Uzun aralıklar ve hata kayıtları

| Oyun | XeFG girişinde 50 ms üstü / toplam | NR çağrılarında 50 ms üstü / toplam | OptiScaler hata / uyarı satırı |
|---|---:|---:|---:|
| Call of Duty 2 | 16 / 19.981 | 23 / 50.656 | 2 / 44 |
| Black Flag Resynced | 10 / 5.542 | 138 / 4.582 | 8 / 58 |
| Cronos | 47 / 17.134 | 44 / 17.024 | 20 / 66 |
| World at War | 8 / 6.639 | 11 / 10.520 | 2 / 40 |

XeFG girişleri ile NR çağrıları ayrı ölçüm dizileridir. Sayılar toplanamaz. Özellikle Black Flag’de bazı NR olayları XeFG girdileriyle eşleştiriliyor. Bağımsız NR dizisinde kalan uzun aralıklar tek başına ekranda takılma kanıtı sayılmaz. Cronos’ta 47 uzun XeFG aralığının 42’si ilk pencerede. Call of Duty 2 ve World at War’daki yaklaşık 30 ve 60 saniyelik XeFG boşlukları FG’nin kapalı olduğu dönemle örtüşüyor.

Her oyunda FSR 4 model oluşturma çağrısı ve önayar seçimiyle ilgili iki hata satırı görüldü. DX12 oyunlarında sonradan sürücü sağlayıcısı devreye girdi. Diğer hata satırları Streamline güncelleme, Denoiser ve Cronos’ta DeepDVC başlatma işlemleriyle ilgiliydi. İncelenen güncel kayıtlarda aygıt kaybı veya bellek tükenmesi bildirimi bulunmadı. Günlükler tek başına her karede kesintisiz görüntüyü doğrulayamaz.

## Veri kapsamı ve yeniden hesaplama

16 dosya incelendi. Dört OptiScaler günlüğündeki sürüm ve kaynak kimliği eşleşti. Birden çok oturum içeren Mochizuki, AMD köprü ve DX9 host dosyaları son başlatma, işlem eşleşmesi ve zaman sırasına göre ayrıldı. İki DX9 aktarım günlüğü ilgili host ile eşleştirildi. İki kurulum kaydında da AMD pre-SR ve Mochizuki seçiliydi. Black Flag’de INI oluşturuldu, Cronos’ta korundu. Kişisel dizinler, işlem kimlikleri ve ham günlükler paylaşılmadı.

[olcumler.json](olcumler.json) içindeki tabloların ilk satırı sütun adlarını verir. Saatler oyun bilgisayarının yerel saatidir. Boş alan ölçümün bulunmadığını gösterir.

- `Perf212` içinde her aşama için `n × avg_us` toplamını o aşamanın toplam örnek sayısına, ardından 1.000’e bölerek milisaniye ortalaması bulunur. Özetler iş parçacığı başınadır. `slow` eşiği CPU’da 2 ms, GPU’da 8 ms’dir. Yuvarlanmış sürelerden hesaplanan ortalamalar yaklaşık değerlerdir.
- `LemmyFrame213` içinde her `series` ayrı toplanır. DX9’da `NR-present-call`, DX12’de `NR-SR-call` kullanıldı. `XeFGPacing` içindeki hızların medyanı çarpan başına alındı.
- `DX9Transfer216` içinde proxy ve host aynı aktarımları iki uçtan gözler. `DX9Host` satırları menü ve anahtar geçişleriyle birlikte süzüldü.
- `LemmySDR` tablosunda `in` oyun görüntüsü, `nr` ham NR, `out` son görüntüdür. Ortalamalarda renk için `n`, taşma için `edgeN`, her parlaklık bandı için o bandın nokta sayısı ağırlık olarak kullanıldı.

[NR süre sayacı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/1a44bfe290282808d79ccdfa20b86d04b3a36e81/OptiScaler/dlssnr/Performance212.h) · [Kare aralıkları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/1a44bfe290282808d79ccdfa20b86d04b3a36e81/OptiScaler/dlssnr/FrameEvents213.h) · [SDR ölçümü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/1a44bfe290282808d79ccdfa20b86d04b3a36e81/OptiScaler/dlssnr/amd/PassiveSdr.h) · [DX9 sayaçları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/1a44bfe290282808d79ccdfa20b86d04b3a36e81/tools/dx9-x86/Transfer216.h)
