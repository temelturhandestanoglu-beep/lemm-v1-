# Lemmylevni 2.1.3 · XeFG ara kare ölçümleri

**13 Aralık 2026 · Deneysel çalışma dalı · Windows D3D12 WARP · 2×**

**Karar.** Sabit ve opak HUD’un geri yüklenmesi her iki çözünürlükte ve her iki motorla ölçülebilir iyileşme sağladı. İz sayısı aynı kaldı. Hareket düzeltmelerinin hiçbiri %15 iz azaltma ve üç hassas bölgede kayıpsızlık hedefini karşılamadı. Seçenekler her oturumda kapalı başlar. Karşılaştırma için ilk tercih yalnız HUD seçeneği. 2.1.2 test paketi değişmedi.

| Motor | Çözünürlük | Sabit sette yalnız HUD ile HUD hatası | Yeni sahnede yalnız HUD ile HUD hatası | Tümünü açınca sabit sette iz sayısı |
|---|---:|---:|---:|---:|
| F5 | 1440p | −%57,70 | −%86,74 | +%0,003 |
| F5 | 4K | −%72,85 | −%92,96 | −%0,001 |
| FidelityFX | 1440p | −%75,64 | −%75,02 | −%0,075 |
| FidelityFX | 4K | −%77,33 | −%96,38 | +%0,007 |

## Testlerin gösterdiği

1. **Derinlik.** Aynı renk, hareket ve izdüşümle sabit 0,5 yerine sahnenin yüzey derinliği verildi. Geometrik vektörlerle iz sayısı 1440p’de %18,52, 4K’da %29,09 azaldı. Bu vektörleri sahne tanımından biliyoruz. Oyundaki optik akışın aynı bölgeyi izleyeceği anlamına gelmez. Ham F5 ile iz sayısı %3,12 ve %0,28, özgün FidelityFX ile %4,66 ve %2,59 arttı. F5’te 4K yeni yüzey hatası da %2,74 yükseldi. [Önceden konulan eşik](PROTOKOL-213.md) iki çözünürlükte birden geçilemedi. DX9 INTZ aktarımı ertelendi.
2. **8×8 genişletme.** Kilitli optik akış motorunun çıktısı olduğu gibi bırakıldı. Ayrı XeFG dokusunda dört komşu bloğun ağırlıkları renk kenarlarına göre ayarlandı. 1440p’de izler %0,075 azalırken ince şerit ve hareketli kenar az da olsa bozuldu. 4K’da izler %0,007 arttı. FFX64 kontrolünde 4K hareketli kenar hatası %3,21 azalırken ince şerit hatası %1,87 arttı. Aynı kontrolün yeni 4K sahnesinde genişletme tek başına HUD hatasını %16,85 artırdı.
3. **Kamera güveni.** F5’te eski kamera seçeneği 1440p’de izleri %0,90 azalttı. Bunun maliyeti ince şeritte %3,28, hareketli kenarda %0,78 ve HUD’da %0,66 artış oldu. Hareketli nesne reddi ve ters eşleşme birlikte bu kayıpları 1440p toplamında giderdi. 4K ince şerit hatası hâlâ %0,024 yüksek. Bu iki denetimin ne kattığı ayrıca eski kamera satırına göre veriliyor.
4. **HUD.** Önce oluşturulmuş ara kareye sabit pikseller çevrimdışı yerleştirildi. Sonra üründeki GPU kodu gerçek kareden ayrı bir alfa katmanı çıkardı. XeFG bu katmanı kendi ara karesine uyguladı. İki motor, iki çözünürlük, beş sahne ve iki seçenek düzeninde 40 karşılaştırmanın tamamında sunulan gri kanalın SHA-256 değeri çevrimdışı deneyle aynı çıktı. Yalnız HUD açıkken 20 sahne ve motor eşleşmesinin hiçbirinde ince şerit, hareketli kenar veya iz sayısı değişmedi. HUD dışı seçimler var. Özellikle 1440p’de uzun süre sabit kalan pano ayrıntıları da algılanabiliyor. Sayılar aşağıda.
5. **Sınırlar.** Dinamik GPU bütçesi için RX 9070 XT’de kaydedilmiş LemmyEdge süreleri bekleniyor. Mevcut süre koruması değişmedi. Kare üretimi kapalıyken iz bildirimi gelmediği için NR geçmişine dokunulmadı. Gecikme, VSync, kuyruk ve çarpan ayarları korunuyor.

### İzlerin yoğunlaştığı anlar

Ham F5’te 1440p’deki 172.107 iz örneğinin 171.078’i (%99,40) hızlı dönüş ve ters dönüş sırasında oluştu. 4K’da bu oran 541.515 / 562.795 (%96,22). İlk dönüş ve duruşta az örnek var. Bu nedenle sonraki hareket deneyinde önce hızlı dönüşte vektörün yanlış yüzeye ait olduğu bölgeleri incelemek daha anlamlı. Sabit HUD düzeltmesinin bu iki andaki izleri azaltmadığı ayrıca doğrulandı.

## Nerede ve nasıl çalışır

World at War’ın 32 bit köprüsünde **Insert → Neural → Temel → Upscaling olmadan NR → Hareket motoru** altındaki kutular. Gelişmiş görünümde **Neural → DLSS Neural Rendering** bölümünde de bulunurlar. Bunlar 2.1.3 çalışma dalına aittir. Önceki taslakta ilk kutu vardır.

| Seçenek | Kullanımı |
|---|---|
| Kenar ve ters dönüş hareket düzeltmesi (deneysel) | Önceki 2.1.2 kamera seçicisi. Koruma seçenekleri kapalıyken tek başına ölçüldü. |
| FidelityFX kenar duyarlı hareket genişletme (deneysel) | Yalnız FidelityFX. F5’e geçince devreden çıkar. |
| Hareketli nesneleri koruyan kamera düzeltmesi (deneysel) | Kendi başına kamera düzeltmesini hareketli nesne reddiyle çalıştırır. |
| Çift yönlü doğrulamalı kamera düzeltmesi (deneysel) | Önceki uçtan geri arama yapar. İki koruma seçilirse kamera adayı her iki sınamayı da geçmelidir. |
| Ara karelerde sabit HUD’u geri yükle (deneysel) | Tek başına açılabilir. Hazır bir oyun arayüz dokusu varsa ona öncelik verir. |

HUD algılayıcısı önceki gerçek karelerle en az üç kare boyunca aynı kalan keskin ayrıntıları arar. Yalnız aynı kalan piksellere doğru genişler. Başlangıç, kare atlama, kesim ve seçenek değişiminde katman geçmişini sıfırlar. Hareket dokusunu yazmaz. Arayüz için mevcut GPU komut listesi meşgulse o kare atlanır. Yeni bir CPU okuması veya beklemesi eklenmedi. Desteklenen yüzeyler tek örnekli 8 bit RGBA ve BGRA’dır. Dört tam boy GPU dokusunun nominal toplamı 1440p’de 56,25 MiB, 4K’da 126,56 MiB. Bunlar yalnız etkinleştirildiğinde ayrılır ve çekirdek kaynakları bırakılana kadar tutulur. Gerçek donanım maliyeti ölçülmedi.

## Ölçümü yorumlama

- **Ham** satırında iz sütunu eşik üstü piksel sayısıdır. Bölge sütunları 0–255 aralığında ortalama mutlak parlaklık hatasıdır. Diğer satırlar aynı motor ve çözünürlükteki ham sonuca göre **yüzde değişim** gösterir. Eksi iyileşme, artı kötüleşme demektir. İşaretli sıfırlar yuvarlanmış küçük değişimlerdir. Kabul kararı yuvarlanmamış değerlerle verildi.
- Her çözünürlükte malzeme, gürültü, sis ve karanlık dizilerinde toplam 16 ara kare puanlandı. Bağımsız pano, ince şerit, sabit HUD, hızlı dönüş, duruş ve ters dönüş aynı dizilerde. Hata toplamları örnek sayısına bölündü. Yeni siluet ve eğik şeritli beş ara kare ayrı tutuldu. [Kör sahne](holdout213.py) hareket kuralları ve çevrimdışı HUD yöntemi dondurulduktan sonra oluşturuldu. GPU’ya aktarım bu denemeden sonra yapıldı.
- İz sayacı doğru kenardan uzakta kalan düz alanlarda, kaybolan yüzey ile hedef arasında en az 32 parlaklık basamağı fark arar. Ara kare yanlış yüzeye doğru bu farkın en az yarısını taşıyorsa piksel sayılır. Bu gösterge HUD ve ince kenar sorunlarını tek başına ölçmez. [Puanlama kodu](extreme_score.py) ve [deney sürücüsü](trial213.py).
- WARP, SDK sorgusunda en çok **bir ara kare** bildirdi. Testler yalnız 2×. Özgün FidelityFX’in (3, 2) piksellik kalibrasyonunda hatası en fazla bir piksel olan iç alan oranı %0 çıktı. WARP, dört şeritli wave grupları bildirdi. Yalnız testteki 64 iş parçacıklı uyarlama %100 verdi. FFX64 ayrı bir kontrol ve ürün paketine eklenmedi. Özgün FidelityFX verisinden RX 9070 XT performansı veya iki motorun oyundaki sıralaması çıkarılamaz.
- Kaynak görüntüler sentetik gri tonlu SDR’dir. Windows deneyi ürünün HUD shader’ını, kaynak etiketleme kodunu ve değiştirilmemiş XeFG kütüphanesini kullanır. Gerçek bir oyun oturumunda menü, köprü, renkli veya yarı saydam HUD ve fiziksel kart üzerinde uçtan uca doğrulama yapılmadı. Kalite testinde hareketin mevcut GPU maliyet kesicisi kullanılmadı. Yapay işlem süresi oyundaki bütçe için kullanılamaz.

## Kanıtlar

[Her sahne ve yöntem](sahneler-213.csv) · [Her geçiş ve bölge](gecisler-213.csv) · [Dönüşlere göre izler](donusler-213.md) · [Girdi ve çıktı özetleri](dogrulama-213.csv)

[Derinlik](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49129403330) · [Genişletme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49130338654) · [Güven ve çevrimdışı HUD](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49130870162) · [Yeni sahne](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49131184294) · [XeFG HUD ve x64 derleme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49132797970) · [Kapatma kontrolü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49133307646)

[Son ürün kaynakları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/2fafc1e97b7029b206f67dba6ef7ec820489088c) · [Standart çekirdek](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49133808287) · [Genel derleme ve kurulum denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49133808273)

Toplam 336 sahne, motor, çözünürlük ve yöntem birleşiminde 1.408 geçiş puanlandı. Özdeş girdilerde aynı görüntü yeniden kullanıldı. Bunlar bağımsız 1.408 çalıştırma değildir. 66 sonuç arşivindeki bölge toplamları günlüklerle karşılaştırıldı. Doğrulama CSV’si doğrudan XeFG çıktılarının 276 özetini içerir. Diğer 60 karşılaştırma, üretilmiş görüntüye sonradan uygulanan iki çevrimdışı HUD yöntemidir.

### Kapalı durum ve test kapsamı

Malzeme sahnesinde 2.1.2 motoru ve 2.1.3 motoru ayrı derlendi. Aynı WARP düzeneğinde arayüz kodu bulunmayan kontrol ile yeni kodun kapalı durumu karşılaştırıldı. Motor vektörleri ve her denemedeki beş gerçek, dört üretilmiş karenin tüm RGBA baytları eşleşti. İkinci denemede katman açıktı ve dördüncü kaynak kareden önce kapatıldı. Sıfırdan sayılan sunumlarda yalnız 3 numaralı ara kare farklıydı. Sonraki iki gerçek ve iki ara kare tekrar aynıydı. Kapalı durum karşılaştırması 36 sunumu kapsar. Tablo, dokuz ayrı RGBA özetinin sıralı onaltılık dizisinin SHA-256 değerini gösterir.

| Çözünürlük | Motor | Windows görevi | 9 kare özeti |
|---|---|---|---|
| 1440p | F5 | [151141247423](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49133307646/job/151141247423) | `e8d57a6d4ce52c54ae478fc1b19e4a90c0885b9db722d1d9af163719034097c6` |
| 1440p | FidelityFX | [151141247754](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49133307646/job/151141247754) | `1dda904f0a860de8e9e83a23c412840f748e0ae45f12fb5d87bff025cd4c7189` |
| 2160p | F5 | [151141247740](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49133307646/job/151141247740) | `30568867b0d04b56a771b072abd0e55dddbb5d6eb5dbfc8797035f9b4283237b` |
| 2160p | FidelityFX | [151141247750](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49133307646/job/151141247750) | `0593db490d44f22d0fe43be9d2dbc10235734e206d5a32f8b5031553583d7003` |

Yeni sahnede ayrıca her çözünürlük ve üç akış yolu için 2.1.2 ile kapalı 2.1.3 hareket baytları karşılaştırıldı. Sabit setteki ölçümlerde görüntü, vektör ve derinlik girdileri SHA-256 ile eşleştirildi. Diğer görüntü ölçümleri gri kanal üzerinden yapıldı. Verilen sayılar her oyunun tüm çıktılarında bit düzeyinde eşdeğerlik garantisi vermez.

Kilitli 142 dosyanın 140’ı 2.1.2 ile aynı. `XeFG_Dx12.cpp` ve `XeFG_Dx12.h` içindeki izinli HUD eklemeleri çıkarılınca önceki dosyaların birebir içeriği kalıyor. [Kilit kontrolü](../../tests/lemmylevni2/smooth_lock.py) ayrıca yeni dosya kimliklerini sabitliyor. 26/26 yerel birim ve kaynak testi geçti. Yerel çalıştırmada LeakSanitizer kapalıydı. Türkçe menü denetimi geçti. Depo genelindeki clang-format kontrolü önceki sürümden kalan satırlarda başarısız. Yeni ürün satırları biçimlendirildi. Windows gözlemcisinin 4K zaman aşımından etkilenen denemelerde yarım sonuçlar kullanılmadı.

### Sahne bazında en önemli farklar

Tümü ham sonuca göre yüzde değişim. İlk sonuç yalnız HUD açıkken, diğer dört sonuç iki kamera koruması, varsa FidelityFX genişletme ve HUD birlikte açıkken ölçüldü.

| Boyut | Motor | Sahne | Yalnız HUD hatası | Birlikte HUD | Birlikte iz | Birlikte ince şerit | Birlikte hareketli kenar |
|---|---|---|---:|---:|---:|---:|---:|
| 1440p | F5 | Malzeme | -71,521 | -71,521 | +0,007 | -0,074 | -0,026 |
| 1440p | F5 | Gürültü | -63,115 | -63,145 | 0 | +0,007 | -0,026 |
| 1440p | F5 | Karanlık | -41,948 | -41,948 | 0 | 0 | 0 |
| 1440p | F5 | Sis | -43,454 | -43,454 | 0 | -0,078 | -0,023 |
| 1440p | F5 | Yeni | -86,744 | -86,744 | -0,060 | -0,063 | -0,016 |
| 4K | F5 | Malzeme | -77,334 | -77,329 | 0 | -0,027 | -0,003 |
| 4K | F5 | Gürültü | -65,656 | -65,659 | -1,166 | +0,054 | -0,053 |
| 4K | F5 | Karanlık | -84,349 | -84,330 | +0,004 | +0,065 | +0,031 |
| 4K | F5 | Sis | -72,114 | -72,114 | -0,001 | -0,029 | -0,018 |
| 4K | F5 | Yeni | -92,957 | -92,957 | +0,012 | 0 | -0,000 |
| 1440p | FidelityFX | Malzeme | -88,115 | -88,149 | +0,081 | +0,010 | +0,003 |
| 1440p | FidelityFX | Gürültü | -55,524 | -55,524 | 0 | 0 | 0 |
| 1440p | FidelityFX | Karanlık | -96,316 | -96,313 | -0,084 | +0,018 | +0,024 |
| 1440p | FidelityFX | Sis | -93,884 | -93,898 | -0,255 | +0,014 | +0,039 |
| 1440p | FidelityFX | Yeni | -75,025 | -75,479 | +0,008 | -0,032 | -0,015 |
| 4K | FidelityFX | Malzeme | -79,193 | -79,191 | +0,030 | -0,005 | -0,017 |
| 4K | FidelityFX | Gürültü | -35,430 | -35,430 | 0 | 0 | 0 |
| 4K | FidelityFX | Karanlık | -94,167 | -94,163 | -0,025 | 0 | +0,003 |
| 4K | FidelityFX | Sis | -89,968 | -89,967 | +0,009 | -0,180 | -0,046 |
| 4K | FidelityFX | Yeni | -96,382 | -96,053 | +0,074 | +0,030 | +0,003 |

## Sabit set

### 1440p · F5

| Yöntem | İz sayısı | İnce şerit | Hareketli kenar | HUD | Yeni yüzey | Giriş | Pano | Genel |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Ham | 172.107 | 14,4122 | 9,2917 | 2,5913 | 9,3661 | 14,8613 | 2,5849 | 3,0290 |
| Derinlik | +3,124 | -2,923 | -1,492 | -19,072 | -0,758 | +0,178 | -3,637 | -0,517 |
| Önceki kamera | -0,902 | +3,277 | +0,781 | +0,664 | -0,157 | +0,191 | -0,078 | -0,734 |
| Nesne koruması | -0,287 | +0,099 | -0,057 | +0,363 | -0,026 | +0,187 | -0,037 | -0,464 |
| Ters doğrulama | +0,002 | -0,030 | -0,044 | +0,085 | +0,019 | +0,054 | +0,000 | -0,338 |
| İki koruma | +0,003 | -0,013 | -0,023 | -0,039 | +0,020 | +0,032 | +0,002 | -0,278 |
| HUD çevrimdışı | 0 | 0 | 0 | -57,703 | 0 | 0 | -0,016 | -0,296 |
| Birlikte + HUD çevrimdışı | +0,003 | -0,013 | -0,023 | -57,712 | +0,020 | +0,032 | -0,015 | -0,574 |
| XeFG HUD | 0 | 0 | 0 | -57,703 | 0 | 0 | -0,016 | -0,296 |
| Birlikte + XeFG HUD | +0,003 | -0,013 | -0,023 | -57,712 | +0,020 | +0,032 | -0,015 | -0,574 |

Hedefi geçen ürün seçeneği yok.

### 1440p · FidelityFX

| Yöntem | İz sayısı | İnce şerit | Hareketli kenar | HUD | Yeni yüzey | Giriş | Pano | Genel |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Ham | 430.860 | 31,0090 | 15,5033 | 1,5276 | 10,9340 | 14,0425 | 5,9377 | 5,0460 |
| Derinlik | +4,662 | +0,010 | +0,012 | +1,614 | +0,047 | +0,941 | -0,022 | +0,275 |
| Önceki kamera | 0 | 0 | 0 | 0 | 0 | 0 | 0 | -0,000 |
| Genişletme | -0,075 | +0,009 | +0,011 | -0,008 | +0,008 | -0,003 | +0,018 | -0,001 |
| Nesne koruması | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Ters doğrulama | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| İki koruma | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Genişletme + iki koruma | -0,075 | +0,009 | +0,011 | -0,008 | +0,008 | -0,003 | +0,018 | -0,001 |
| HUD çevrimdışı | 0 | 0 | 0 | -75,644 | 0 | 0 | -0,002 | -0,137 |
| Birlikte + HUD çevrimdışı | -0,075 | +0,009 | +0,011 | -75,656 | +0,008 | -0,003 | +0,016 | -0,138 |
| XeFG HUD | 0 | 0 | 0 | -75,644 | 0 | 0 | -0,002 | -0,137 |
| Birlikte + XeFG HUD | -0,075 | +0,009 | +0,011 | -75,656 | +0,008 | -0,003 | +0,016 | -0,138 |

Hedefi geçen ürün seçeneği yok.

### 1440p · FFX64 kontrolü

| Yöntem | İz sayısı | İnce şerit | Hareketli kenar | HUD | Yeni yüzey | Giriş | Pano | Genel |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Ham | 105.082 | 12,4461 | 9,7925 | 1,6942 | 8,3260 | 13,7952 | 1,9214 | 2,8657 |
| Derinlik | +7,173 | -1,345 | -0,376 | -4,223 | +0,528 | +1,044 | -0,360 | +0,355 |
| Önceki kamera | +0,155 | +3,760 | +0,375 | +0,186 | -0,269 | +0,179 | +0,018 | -1,736 |
| Genişletme | +0,609 | +0,013 | -1,782 | +4,857 | -0,271 | +0,140 | -0,883 | -0,095 |
| Nesne koruması | -0,100 | +0,979 | -0,059 | +0,316 | +0,025 | +0,112 | +0,004 | -0,926 |
| Ters doğrulama | +0,007 | +1,732 | -0,078 | +0,423 | +0,053 | +0,032 | +0,021 | -0,747 |
| İki koruma | +0,006 | +0,773 | -0,031 | +0,183 | +0,006 | +0,011 | -0,007 | -0,396 |
| Genişletme + iki koruma | +0,611 | +0,775 | -1,801 | +5,026 | -0,224 | +0,160 | -0,884 | -0,486 |
| HUD çevrimdışı | 0 | 0 | 0 | -74,515 | 0 | 0 | -0,025 | -0,265 |
| Birlikte + HUD çevrimdışı | +0,611 | +0,775 | -1,801 | -72,603 | -0,224 | +0,160 | -0,913 | -0,762 |

Hedefi geçen ürün seçeneği yok.

### 1440p · Geometrik hareket

| Yöntem | İz sayısı | İnce şerit | Hareketli kenar | HUD | Yeni yüzey | Giriş | Pano | Genel |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Ham | 47.868 | 30,4252 | 9,6141 | 1,7489 | 5,0388 | 7,2097 | 1,4089 | 2,3535 |
| Derinlik | -18,520 | -86,331 | -47,774 | -16,747 | -11,414 | -0,333 | -11,233 | -2,461 |

### 4K · F5

| Yöntem | İz sayısı | İnce şerit | Hareketli kenar | HUD | Yeni yüzey | Giriş | Pano | Genel |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Ham | 562.795 | 20,8187 | 12,3250 | 3,2233 | 10,7548 | 15,0957 | 3,2514 | 3,9938 |
| Derinlik | +0,276 | -3,883 | -1,465 | +2,353 | +2,741 | +0,756 | -10,439 | -0,551 |
| Önceki kamera | +0,002 | +0,322 | -0,056 | -0,236 | +0,075 | -0,040 | +0,019 | -1,035 |
| Nesne koruması | -0,033 | +0,198 | -0,016 | -0,126 | +0,072 | -0,031 | +0,006 | -0,604 |
| Ters doğrulama | +0,000 | +0,078 | -0,071 | -0,281 | +0,042 | -0,029 | -0,010 | -0,467 |
| İki koruma | -0,001 | +0,024 | -0,024 | -0,054 | +0,047 | -0,016 | -0,003 | -0,309 |
| HUD çevrimdışı | 0 | 0 | 0 | -72,845 | 0 | 0 | 0 | -0,156 |
| Birlikte + HUD çevrimdışı | -0,001 | +0,024 | -0,024 | -72,843 | +0,047 | -0,016 | -0,003 | -0,465 |
| XeFG HUD | 0 | 0 | 0 | -72,845 | 0 | 0 | 0 | -0,156 |
| Birlikte + XeFG HUD | -0,001 | +0,024 | -0,024 | -72,843 | +0,047 | -0,016 | -0,003 | -0,465 |

Hedefi geçen ürün seçeneği yok.

### 4K · FidelityFX

| Yöntem | İz sayısı | İnce şerit | Hareketli kenar | HUD | Yeni yüzey | Giriş | Pano | Genel |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Ham | 2.116.239 | 34,0153 | 18,8399 | 4,7156 | 11,6816 | 15,7900 | 7,1965 | 7,4853 |
| Derinlik | +2,591 | -0,050 | +0,002 | -11,590 | +0,082 | +0,526 | -0,065 | +0,103 |
| Önceki kamera | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Genişletme | +0,007 | -0,040 | -0,014 | +0,093 | -0,009 | +0,002 | -0,003 | -0,000 |
| Nesne koruması | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Ters doğrulama | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| İki koruma | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Genişletme + iki koruma | +0,007 | -0,040 | -0,014 | +0,093 | -0,009 | +0,002 | -0,003 | -0,000 |
| HUD çevrimdışı | 0 | 0 | 0 | -77,332 | 0 | 0 | 0 | -0,129 |
| Birlikte + HUD çevrimdışı | +0,007 | -0,040 | -0,014 | -77,330 | -0,009 | +0,002 | -0,003 | -0,130 |
| XeFG HUD | 0 | 0 | 0 | -77,332 | 0 | 0 | 0 | -0,129 |
| Birlikte + XeFG HUD | +0,007 | -0,040 | -0,014 | -77,330 | -0,009 | +0,002 | -0,003 | -0,130 |

Hedefi geçen ürün seçeneği yok.

### 4K · FFX64 kontrolü

| Yöntem | İz sayısı | İnce şerit | Hareketli kenar | HUD | Yeni yüzey | Giriş | Pano | Genel |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Ham | 359.532 | 15,9961 | 12,7739 | 3,4228 | 8,7833 | 15,4795 | 2,0753 | 3,5773 |
| Derinlik | +7,172 | -1,512 | -0,169 | -5,106 | +0,116 | +1,597 | -0,585 | +0,368 |
| Önceki kamera | +0,083 | +0,871 | -0,064 | +2,074 | +0,047 | +0,012 | +0,021 | -1,202 |
| Genişletme | -0,278 | +1,873 | -3,210 | +2,429 | -0,105 | +0,007 | -1,250 | -0,188 |
| Nesne koruması | +0,092 | +0,495 | -0,025 | +0,002 | +0,036 | +0,005 | -0,005 | -0,519 |
| Ters doğrulama | -0,007 | +0,261 | -0,098 | +1,779 | +0,017 | -0,003 | +0,003 | -0,388 |
| İki koruma | -0,001 | +0,144 | -0,016 | +0,200 | -0,013 | -0,002 | +0,001 | -0,210 |
| Genişletme + iki koruma | -0,280 | +2,030 | -3,236 | +2,774 | -0,112 | +0,004 | -1,252 | -0,393 |
| HUD çevrimdışı | 0 | 0 | 0 | -72,567 | 0 | 0 | 0 | -0,184 |
| Birlikte + HUD çevrimdışı | -0,280 | +2,030 | -3,236 | -70,788 | -0,112 | +0,004 | -1,252 | -0,580 |

Hedefi geçen ürün seçeneği yok.

### 4K · Geometrik hareket

| Yöntem | İz sayısı | İnce şerit | Hareketli kenar | HUD | Yeni yüzey | Giriş | Pano | Genel |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Ham | 165.999 | 36,7549 | 12,4396 | 4,4467 | 5,5304 | 8,7788 | 1,7994 | 3,0206 |
| Derinlik | -29,094 | -82,500 | -41,415 | -44,526 | -1,340 | +0,021 | -17,870 | -2,502 |

## Ek katkılar

| Motor | Deney | Referans | İz sayısı | İnce şerit | Hareketli kenar | HUD |
|---|---|---|---:|---:|---:|---:|
| 1440p F5 | Nesne koruması | Önceki kamera | +0,621 | -3,078 | -0,832 | -0,298 |
| 1440p F5 | Ters doğrulama | Önceki kamera | +0,912 | -3,202 | -0,819 | -0,575 |
| 1440p F5 | İki koruma | Önceki kamera | +0,914 | -3,186 | -0,798 | -0,698 |
| 1440p F5 | Birlikte + HUD çevrimdışı | İki koruma | 0 | 0 | 0 | -57,696 |
| 1440p F5 | Birlikte + XeFG HUD | İki koruma | 0 | 0 | 0 | -57,696 |
| 1440p F5 | Birlikte + XeFG HUD | XeFG HUD | +0,003 | -0,013 | -0,023 | -0,021 |
| 1440p FidelityFX | Nesne koruması | Önceki kamera | 0 | 0 | 0 | 0 |
| 1440p FidelityFX | Ters doğrulama | Önceki kamera | 0 | 0 | 0 | 0 |
| 1440p FidelityFX | İki koruma | Önceki kamera | 0 | 0 | 0 | 0 |
| 1440p FidelityFX | Genişletme + iki koruma | İki koruma | -0,075 | +0,009 | +0,011 | -0,008 |
| 1440p FidelityFX | Birlikte + HUD çevrimdışı | Genişletme + iki koruma | 0 | 0 | 0 | -75,654 |
| 1440p FidelityFX | Birlikte + XeFG HUD | Genişletme + iki koruma | 0 | 0 | 0 | -75,654 |
| 1440p FidelityFX | Birlikte + XeFG HUD | XeFG HUD | -0,075 | +0,009 | +0,011 | -0,048 |
| 1440p FFX64 kontrolü | Nesne koruması | Önceki kamera | -0,255 | -2,681 | -0,432 | +0,130 |
| 1440p FFX64 kontrolü | Ters doğrulama | Önceki kamera | -0,148 | -1,955 | -0,451 | +0,236 |
| 1440p FFX64 kontrolü | İki koruma | Önceki kamera | -0,149 | -2,879 | -0,404 | -0,003 |
| 1440p FFX64 kontrolü | Genişletme + iki koruma | İki koruma | +0,605 | +0,001 | -1,771 | +4,834 |
| 1440p FFX64 kontrolü | Birlikte + HUD çevrimdışı | Genişletme + iki koruma | 0 | 0 | 0 | -73,914 |
| 2160p F5 | Nesne koruması | Önceki kamera | -0,035 | -0,124 | +0,041 | +0,111 |
| 2160p F5 | Ters doğrulama | Önceki kamera | -0,002 | -0,244 | -0,015 | -0,045 |
| 2160p F5 | İki koruma | Önceki kamera | -0,004 | -0,297 | +0,032 | +0,182 |
| 2160p F5 | Birlikte + HUD çevrimdışı | İki koruma | 0 | 0 | 0 | -72,828 |
| 2160p F5 | Birlikte + XeFG HUD | İki koruma | 0 | 0 | 0 | -72,828 |
| 2160p F5 | Birlikte + XeFG HUD | XeFG HUD | -0,001 | +0,024 | -0,024 | +0,008 |
| 2160p FidelityFX | Nesne koruması | Önceki kamera | 0 | 0 | 0 | 0 |
| 2160p FidelityFX | Ters doğrulama | Önceki kamera | 0 | 0 | 0 | 0 |
| 2160p FidelityFX | İki koruma | Önceki kamera | 0 | 0 | 0 | 0 |
| 2160p FidelityFX | Genişletme + iki koruma | İki koruma | +0,007 | -0,040 | -0,014 | +0,093 |
| 2160p FidelityFX | Birlikte + HUD çevrimdışı | Genişletme + iki koruma | 0 | 0 | 0 | -77,352 |
| 2160p FidelityFX | Birlikte + XeFG HUD | Genişletme + iki koruma | 0 | 0 | 0 | -77,352 |
| 2160p FidelityFX | Birlikte + XeFG HUD | XeFG HUD | +0,007 | -0,040 | -0,014 | +0,006 |
| 2160p FFX64 kontrolü | Nesne koruması | Önceki kamera | +0,009 | -0,372 | +0,039 | -2,029 |
| 2160p FFX64 kontrolü | Ters doğrulama | Önceki kamera | -0,089 | -0,604 | -0,034 | -0,289 |
| 2160p FFX64 kontrolü | İki koruma | Önceki kamera | -0,084 | -0,720 | +0,047 | -1,835 |
| 2160p FFX64 kontrolü | Genişletme + iki koruma | İki koruma | -0,279 | +1,883 | -3,220 | +2,568 |
| 2160p FFX64 kontrolü | Birlikte + HUD çevrimdışı | Genişletme + iki koruma | 0 | 0 | 0 | -71,576 |

## Görülmemiş sahne

### 1440p · F5

| Yöntem | İz sayısı | İnce şerit | Hareketli kenar | HUD | Yeni yüzey | Giriş | Pano | Genel |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Ham | 13.273 | 35,9689 | 24,4689 | 0,0686 | 18,3175 | 16,7085 | 4,8634 | 8,0312 |
| Derinlik | -1,831 | -3,355 | -0,332 | -4,011 | +0,797 | +0,184 | -0,058 | -1,547 |
| Önceki kamera | -0,068 | +3,409 | +0,623 | +0,412 | -0,004 | -0,015 | +0,048 | -0,271 |
| Nesne koruması | -0,038 | +1,878 | +0,303 | 0 | +0,007 | -0,010 | +0,034 | -0,198 |
| Ters doğrulama | -0,038 | +0,035 | +0,018 | 0 | +0,001 | 0 | -0,010 | -0,013 |
| İki koruma | -0,060 | -0,063 | -0,016 | 0 | -0,018 | 0 | +0,008 | -0,011 |
| HUD çevrimdışı | 0 | 0 | 0 | -86,744 | 0 | 0 | 0 | -0,005 |
| Birlikte + HUD çevrimdışı | -0,060 | -0,063 | -0,016 | -86,744 | -0,018 | 0 | +0,008 | -0,016 |
| XeFG HUD | 0 | 0 | 0 | -86,744 | 0 | 0 | 0 | -0,005 |
| Birlikte + XeFG HUD | -0,060 | -0,063 | -0,016 | -86,744 | -0,018 | 0 | +0,008 | -0,016 |

Hedefi geçen ürün seçeneği yok.

### 1440p · FidelityFX

| Yöntem | İz sayısı | İnce şerit | Hareketli kenar | HUD | Yeni yüzey | Giriş | Pano | Genel |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Ham | 26.482 | 52,1351 | 25,7882 | 0,2675 | 17,6943 | 17,0258 | 4,1963 | 10,9548 |
| Derinlik | +0,132 | -0,039 | -0,006 | +0,009 | -0,021 | -0,005 | +0,129 | +0,001 |
| Önceki kamera | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Genişletme | +0,008 | -0,032 | -0,015 | -0,034 | +0,040 | +0,036 | +0,061 | +0,007 |
| Nesne koruması | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Ters doğrulama | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| İki koruma | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Genişletme + iki koruma | +0,008 | -0,032 | -0,015 | -0,034 | +0,040 | +0,036 | +0,061 | +0,007 |
| HUD çevrimdışı | 0 | 0 | 0 | -75,025 | 0 | 0 | 0 | -0,012 |
| Birlikte + HUD çevrimdışı | +0,008 | -0,032 | -0,015 | -75,479 | +0,040 | +0,036 | +0,061 | -0,005 |
| XeFG HUD | 0 | 0 | 0 | -75,025 | 0 | 0 | 0 | -0,012 |
| Birlikte + XeFG HUD | +0,008 | -0,032 | -0,015 | -75,479 | +0,040 | +0,036 | +0,061 | -0,005 |

Hedefi geçen ürün seçeneği yok.

### 1440p · FFX64 kontrolü

| Yöntem | İz sayısı | İnce şerit | Hareketli kenar | HUD | Yeni yüzey | Giriş | Pano | Genel |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Ham | 10.383 | 63,3189 | 26,4879 | 0,0851 | 18,1768 | 17,4127 | 4,3973 | 5,5250 |
| Derinlik | +0,693 | -0,799 | -0,351 | -1,487 | +0,806 | -0,034 | -0,351 | -0,064 |
| Önceki kamera | +0,058 | +0,382 | +0,195 | +1,340 | +0,133 | -0,001 | +0,091 | -0,098 |
| Genişletme | -5,759 | +0,874 | -0,685 | +5,056 | -0,230 | -0,162 | +0,318 | -0,460 |
| Nesne koruması | -0,019 | +0,016 | +0,024 | -0,010 | -0,025 | +0,012 | +0,055 | -0,037 |
| Ters doğrulama | +0,029 | +0,082 | +0,040 | 0 | -0,021 | +0,000 | +0,030 | +0,003 |
| İki koruma | +0,019 | +0,036 | +0,018 | 0 | +0,005 | 0 | -0,012 | +0,002 |
| Genişletme + iki koruma | -5,779 | +0,911 | -0,687 | +5,056 | -0,237 | -0,162 | +0,330 | -0,460 |
| HUD çevrimdışı | 0 | 0 | 0 | -82,386 | 0 | 0 | 0 | -0,008 |
| Birlikte + HUD çevrimdışı | -5,779 | +0,911 | -0,687 | -81,633 | -0,237 | -0,162 | +0,330 | -0,469 |

Hedefi geçen ürün seçeneği yok.

### 4K · F5

| Yöntem | İz sayısı | İnce şerit | Hareketli kenar | HUD | Yeni yüzey | Giriş | Pano | Genel |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Ham | 68.212 | 37,9234 | 28,0568 | 0,0187 | 18,8740 | 16,7535 | 4,4480 | 7,7320 |
| Derinlik | -6,949 | -5,037 | -1,047 | +1,073 | +0,420 | -0,467 | -3,640 | -1,437 |
| Önceki kamera | -0,465 | +1,443 | +0,158 | -0,117 | +0,036 | +0,004 | +0,005 | -0,157 |
| Nesne koruması | -0,220 | +1,086 | +0,106 | 0 | +0,024 | +0,008 | +0,022 | -0,116 |
| Ters doğrulama | -0,001 | 0 | +0,000 | 0 | +0,006 | -0,002 | -0,001 | -0,005 |
| İki koruma | +0,012 | 0 | -0,000 | 0 | +0,000 | 0 | +0,002 | -0,003 |
| HUD çevrimdışı | 0 | 0 | 0 | -92,957 | 0 | 0 | 0 | -0,001 |
| Birlikte + HUD çevrimdışı | +0,012 | 0 | -0,000 | -92,957 | +0,000 | 0 | +0,002 | -0,005 |
| XeFG HUD | 0 | 0 | 0 | -92,957 | 0 | 0 | 0 | -0,001 |
| Birlikte + XeFG HUD | +0,012 | 0 | -0,000 | -92,957 | +0,000 | 0 | +0,002 | -0,005 |

Hedefi geçen ürün seçeneği yok.

### 4K · FidelityFX

| Yöntem | İz sayısı | İnce şerit | Hareketli kenar | HUD | Yeni yüzey | Giriş | Pano | Genel |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Ham | 413.097 | 55,5502 | 31,0137 | 0,0011 | 21,0894 | 18,6810 | 5,9351 | 12,7429 |
| Derinlik | -0,174 | -0,148 | -0,047 | +0,987 | +0,972 | -0,027 | +0,118 | -0,003 |
| Önceki kamera | 0 | 0 | 0 | 0 | 0 | +0,000 | 0 | +0,000 |
| Genişletme | +0,074 | +0,030 | +0,003 | +0,658 | +0,091 | -0,034 | +0,038 | -0,001 |
| Nesne koruması | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Ters doğrulama | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| İki koruma | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Genişletme + iki koruma | +0,074 | +0,030 | +0,003 | +0,658 | +0,091 | -0,034 | +0,038 | -0,001 |
| HUD çevrimdışı | 0 | 0 | 0 | -96,382 | 0 | 0 | 0 | -0,000 |
| Birlikte + HUD çevrimdışı | +0,074 | +0,030 | +0,003 | -96,053 | +0,091 | -0,034 | +0,038 | -0,001 |
| XeFG HUD | 0 | 0 | 0 | -96,382 | 0 | 0 | 0 | -0,000 |
| Birlikte + XeFG HUD | +0,074 | +0,030 | +0,003 | -96,053 | +0,091 | -0,034 | +0,038 | -0,001 |

Hedefi geçen ürün seçeneği yok.

### 4K · FFX64 kontrolü

| Yöntem | İz sayısı | İnce şerit | Hareketli kenar | HUD | Yeni yüzey | Giriş | Pano | Genel |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Ham | 53.823 | 72,2537 | 31,4307 | 0,0280 | 18,1824 | 16,7239 | 5,9069 | 5,8064 |
| Derinlik | -0,230 | -2,648 | -0,659 | +3,225 | +0,083 | +0,097 | -0,234 | -0,075 |
| Önceki kamera | +0,039 | +0,217 | +0,075 | -0,026 | +0,008 | -0,000 | +0,002 | -0,033 |
| Genişletme | -0,301 | +0,265 | +0,104 | +16,851 | -0,310 | -0,026 | +0,180 | -0,228 |
| Nesne koruması | +0,015 | -0,006 | +0,000 | +0,039 | +0,004 | +0,001 | -0,003 | -0,026 |
| Ters doğrulama | +0,004 | 0 | -0,000 | 0 | +0,001 | 0 | +0,005 | +0,000 |
| İki koruma | 0 | 0 | 0 | 0 | 0 | 0 | 0 | +0,000 |
| Genişletme + iki koruma | -0,301 | +0,265 | +0,104 | +16,851 | -0,310 | -0,026 | +0,180 | -0,228 |
| HUD çevrimdışı | 0 | 0 | 0 | -92,615 | 0 | 0 | 0 | -0,003 |
| Birlikte + HUD çevrimdışı | -0,301 | +0,265 | +0,104 | -91,679 | -0,310 | -0,026 | +0,180 | -0,232 |

Hedefi geçen ürün seçeneği yok.

## HUD algılayıcısı

| Çözünürlük | Set | Seçilen HUD örnekleri | Toplam HUD örneği | HUD dışı seçim |
|---|---|---:|---:|---:|
| 1440p | Sabit | 262.812 | 352.560 | 1.101 |
| 1440p | Yeni | 93.264 | 120.220 | 0 |
| 2160p | Sabit | 262.812 | 352.560 | 2 |
| 2160p | Yeni | 213.484 | 274.440 | 0 |
