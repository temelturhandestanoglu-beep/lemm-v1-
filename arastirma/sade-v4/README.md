# Sade V4 · İlk araştırma sonuçları

26 Aralık 2026 · [Deney ve tekrar bilgileri](TEKRAR.md) · [Ham sonuçlar](evidence/README.md) · [Önceden kaydedilen ölçütler](ON-KAYIT.md)

**V3 korunuyor.** Bu dal yalnızca deney içerir. Varsayılanlar, kurucu, kare üretimi, gecikme ayarları ve çalışma zamanının kaynakları değişmedi. İlk turda üretime aktarılabilecek bir aday çıkmadı.

| Güç | İlk turun en yararlı sonucu | Karar |
|---|---|---|
| 1,00 | Sade'nin dönüşümlü çalışmasında ikinci geçişin ilk temiz kareye denk gelmesi fark yaratıyor. Tek geçişe otomatik geçmek geçiş maliyetini yükseltebiliyor. | J daha büyük sınavda 16 piksel aralıklı sınırda hata üretti. Doğrudan geçiş ve J elendi. |
| 2,00 | F ile ilk temiz karenin ortalama hatası 2,341 → 1,414. 56 karşılaştırmada 48 iyileşme, 8 eşitlik. | Efektin başında hata ve renk artışı nedeniyle ürün adayı olamaz. |
| 3,00 | F ile aynı ölçü 2,551 → 1,639. 46 iyileşme, 9 eşitlik, 1 gerileme. | Tek kötü sahne ve 5 renk gerilemesi nedeniyle elendi. |

Bu ölçü, ışık kalkınca aynı yüzeyin hiç ışık görmemiş V3 çıktısına ortalama mutlak uzaklığıdır. Birim 8 bit RGB kodu. Örneklere eşit ağırlık verildi. Yüzde hesabı NVIDIA yakınlığını, hareket izindeki azalmayı veya genel görüntü kalitesini ölçmüyor.

## NVIDIA hedefi

[Kaydedilmiş PNG çiftleri](reference/README.md) üzerinde, aynı Tomb Raider sahnesinde 1440p’de standart Mochi ve NVIDIA'nın eş model ailesi arasındaki ortalama mutlak kanal farkı Small’da 0,566, Silver’da 0,657. Silver’da en kötü karonun ortalaması 5,298. Bu nedenle tüm resmin ortalamasıyla yüzler ve ince çizgiler hakkında karar vermedik. Aynı fotoğraftan oluşturulmuş 24 kısa sentetik dizinin özetleri başlangıç ile yerleşmiş görüntü arasında fark olduğunu gösteriyor. Mevcut Windows ağı ve Sade için oyun kabulü sağlamıyor.

[Genel çarpan ve iki renk denemesi](projection/README.md) ile [sekiz yerel kural](local/README.md) elendi. Tek geçişin yaptığı değişimi %5 artırınca 1440p’de NVIDIA'ya olan RMS uzaklığı Small'da 0,864 → 0,939, Silver'da 1,016 → 1,183 oldu. 1080p’de iyi görünen bir renk düzeltmesi yüz bölgesini ve 1440p'yi bozdu. [Ağ kimliği ve iç çözünürlük](MODEL.md) yüzünden model, güç ve işlem aşaması ayrı tutulmalı.

Orijinal NVIDIA burada bir değerlendirmelik hedeftir. 2,00 ve 3,00 Sade'nin kendi güç ayarlarıdır. [Dörtlü karşılaştırma](reference/quartet.py) aynı karede orijinal NGX, aynı aileden Mochi tek geçiş, V3 ve deneyi birlikte denetler. Şu an eşleşen yeni dörtlü kayıt bulunmuyor. Dolayısıyla güncel Sade'nin hangi güçte orijinal NVIDIA'ya daha yakın olduğu bilinmiyor.

## 1,00 bulgusu

[Her karede doğrudan tek geçiş](one/RESULT.md) sabit 1,00'da amaçlanan kontrolü üretti. Ancak her test işlevinde 432 yoğun geçiş karesinin 62'sinde V3'e göre daha fazla ağ çağrısı, toplam 163 ek sıfırlama oluştu. Bunun yerine araştırmada ağ girişini, çağrı sayısını ve geçmişi değiştirmeyen, yalnız görüntüye etki eden kurallar sınandı.

- C için 24 efekt örneğinde ilk temiz kare hatası 1,574 → 0,061. On iki iyileşme ve on iki eşitlik. Işık açıkken de görüntü değişti.
- [C ve E'nin ikincil sınavında](check/PLAN.md) düz stilin yeni 16–23 sahnelerinde iki işlev birleştirildi. Her iki aday da ayrı ayrı efekt sırasında 3.550, ilk temiz karede 1.700 kanal değerinde tek geçişe uzaklaştı. Eşik değişikliği koruma sağlamadı.
- [H ve I](input/PLAN.md) girdi pikselinin asıl kaynakla birebir eşleşmesini de istedi. 512 × 288'de I, yeni 24–31 örneklerinde efekt sırasında 765, ilk temiz karede 75 kanalda geriledi. H ve I derecelendirmeli stile müdahale etmedi. 384 × 216 ile mutlak kanal sayıları doğrudan kıyaslanamaz.
- Doğrudan tek geçiş referansında ağ yerine kullanılan işlevin stil bilgisi yoktur. Derecelendirmeli stil yalnız V3'ten değişim açısından denetlendi. Tek geçişe uzaklaşma sayıları düz stildendir.

### J ve K ile daha geniş çevre denetimi

[Son iki aday](area/PLAN.md) görüntüye dokunmadan önce merkez pikselin yanında grup belleğinde bulunan dokuz güven değerini de kontrol eder. [J](area/J.patch) daha geniş alanı kapsayan altıncı seviyeyi, K dördüncü seviyeyi kullanır. Hızlı hareket, başka stil ve varsayılan dışı yoğunluklarda müdahale amaçlanmaz. Güç 1,00'dan 1,50'ye giderken düzeltmenin ağırlığı azalır. Tek geçişe yönlenme veya yeni ağ çağrısı yapılmaz.

512 × 288'de iki test işlevi, 36 sahne ve dönüş sırası birleşimi, düz stil. Her aday için 72 karşılaştırma. K'nın değişiklikleri daha geniş bir bölgeye yayıldı, ışık açıkken 1.323 ve ilk temiz karede 274 kanalda hatayı artırdı. J, her iki durumda da 32 karşılaştırmada etki gösterdi. Diğer 40 karşılaştırmada V3'ten farkı yoktu.

| J ile ölçüm | Işık açık, iki kare | İlk temiz kare |
|---|---:|---:|
| V3'e göre değişen ve tek geçişe tam eşitlenen kanal | 9.295.568 | 9.441.412 |
| Tek geçişten uzaklaşan kanal | 0 | 0 |
| Kötüleşen R−G veya B−G farkı | 0 | 0 |
| Toplam mutlak hata V3 → J | 48.228.350 → 12.281.500 | 53.580.709 → 15.817.523 |
| Bu özel ölçümde azalma | %74,53 | %70,48 |

Etkiden önce ve ilk temiz karenin ardından fark görülmedi. 22–23 hareket denetiminde ve derecelendirmeli stilde koruma sağlandı. Kalan hata, müdahale edilmeyen pikselleri de kapsar. Bu sınavda merkez piksele verilen doğru kararı ekranın komşu pikselleriyle uyumlu hale getirmek ayrıca önemlidir. Önceden doldurulmuş paylaşımlı bellekte dokuz değer kontrol edilir. Donanım maliyeti ölçülmedi.

### J neden elendi

[Bağımsız 640 × 360 denetiminde](confirm/PLAN.md) değişen tüm 1,00 kanalları yine tek geçişe tam eşitlendi. Ancak aynı görüntüde bazı komşu pikseller V3'te kaldı. Yalnız bir tarafı değiştirilen komşuluklarda, iki piksel arasındaki geçiş tek geçişin kenarına göre sınandı. Noktasal eşitliğin çizgileri korumadığı görüldü.

| Hareket verisi | Piksel komşuluğu | Gradyan hatası artan kanal | 16 piksel sınırında olanı | En büyük hata artışı |
|---|---:|---:|---:|---:|
| Sürekli | 9.280 | 23.054 | 23.054 | 14 kod |
| Kesintili | 4.640 | 11.391 | 11.391 | 5 kod |

İki işlevin birleşiminde 34.445 kanal yönündeki kenar gerilemesinin tamamı 16 piksel sınırlarına denk geldi. Bir piksel komşuluğunda en çok üç kanal var. Bu, yapay sınavda tespit edilen çizgi riski. Bir oyunda görünürlük veya sorun sıklığı ölçülmedi. Derecelendirmeli stil, 1,50, 2,00 ve 3,00 ile hareketli kontrolün çıktıları birebir korundu. 1,25'te yöntem etkinleşti, bu güç için kaliteye karar verilmedi. J kodu yalnız deney kaydı olarak saklandı. Bu karar için ortalama hata düşüşü yeterli olmadı.

## 2,00 ve 3,00 bulguları

[Koşan figür ve duvar](lab/PLAN.md) sınavında A, 3,00'da 32 karşılaştırmanın 12'sinde iz şiddetini artırdı, hiçbirinde düşürmedi. B, 2,00'da ortalamayı yalnız 5,75693'ten 5,75635'e indirdi. Hiç kapanmamış bölgede 22, zamansal ölçüde 21 gerileme görüldü. 3,00'da da bu sayılar 15 ve 20. A ve B elendi. Yüzey ile efekt sorunu ayrı tutuldu.

[Efektin geri dönüşünde](flash/PLAN.md) D, 2,00’da 24 örneğin 22'sini, 3,00'da 21'ini iyileştirdi. Karanlıkta mavi ışık sorununu görünce [F ve G](tone/PLAN.md) parlaklık uçlarına koruma ekledi. İlk temiz kare için F'nin 2,00 kazancı %39,6, G'ninki %18,6. F ve G'de 3,00'ın ince çizgili 19. sahnesinde alternatif işlevle ortalama hata 1,833'ten sırasıyla 1,999 ve 1,971'e çıktı.

[Efekt açıkken](pulse/PLAN.md) ek denetimde görüntünün aynı ışık baştan beri açıkken işlenmiş V3 sürümü hedef alındı. 36 koşulun her biri iki işlevle sınandı. F 2,00'da ilk ışık karesinde 72 örneğin ikisinde toplam hata, sekizinde renk hatası arttı. G toplam hatayı korudu, iki örnekte renk hatasını artırdı. F 3,00'da dört, G 3,00'da iki ilk ışık karesinde toplam hata arttı. İkinci ışık karesinde her iki aday da V3 ile aynı kaldı. Tanımlı sabit alanlarda değişiklik görülmedi.

**Eleme örneği** — 2,00, F, alternatif işlev, sahne 10 ve 11. Parlak görüntü karardığında ilk efekt karesinde en az bir kanalda iki koddan fazla sapan piksel sayısı her tekrarda 0'dan 8.036'ya çıktı. 82.944 piksellik görüntüde %9,69. Aynı uyaranın iki geçiş sırası test edildi. Bu sonuç, kontrolle sayısal bir farktır. Oyunda görülen kusur oranı değildir.

## Performans ve kapsam

- [V3 dosyaları](v3.sha256) `08e6440e` tabanından. Ayrıca `work/lemmylevni-2.1.20` dalı `f9434754` kaydında il.comp, pair_boost.glsl, nr_renodx.cpp ve nr_renodx.hpp aynı Git içerik kimliklerini taşıyor. Başka dala kayıt gönderilmedi.
- Yeni deneyler toplam 68.928 kare işlemi içeriyor. Kontroller, tekrarlanan görüntüler, değişik güçler ve iki farklı deterministik işlev dahil. Yazılımsal Vulkan ile gerçek RenoDX kodu çalıştı. Ürün modeli yerine geçmişsiz iki test işlevi kullanıldı. Çözünürlükler 384 × 216, 512 × 288 ve 640 × 360. Bunlar bağımsız oyun kareleri değildir.
- F ve G için temel derlenmiş programdaki statik görüntü okuma, yazma ve bariyer sayıları V3 ile aynı, sırasıyla 173, 47, 18. Sayılan aritmetik komutlar V3’te 1.535, F’de 1.548 ve G’de 1.555. Gerçekte yürütülen talimat sayısı ve GPU maliyeti bunlardan hesaplanamaz.
- [Eğitimli model çalıştırıcısı](real/REAL.md) sürücüde alt grup doğrulamasını geçemedi. Gerçek modelle V4 çıkarımı yapılmadı. [Fiziksel performans karşılaştırıcısı](timing/README.md) 30 kaynak ve 60 sunum FPS'yi ayırır. Eldeki koşular oyun FPS'si, %1 düşük FPS, p99 kare süresi veya girişten ekrana gecikme kanıtı sağlamaz.

**Sonraki karar için gereken veri** — 1440p ve ardından 1080p, aynı kaynak kare, model, hareket verisi, sahne sırası ve sıfırlamayla gerçek NGX ve Mochi çıktıları. Hareketli karakter, ince çizgi, ateş, ani kararma ve sabit arayüz korunmalı. 1,00, 2,00 ve 3,00 ayrı sınanmalı. AMD tarafında V3 → aday → V3 fiziksel ölçümü, önce FG kapalı, sonra 30 kaynak ve 2× kare üretimiyle tekrarlanmalı. Bu veriler olmadan yeni bir güç çarpanı veya aday etkinleştirmek desteklenmiyor.
