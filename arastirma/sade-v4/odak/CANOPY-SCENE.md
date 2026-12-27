# Canopy · Koyu kayada hareket ve renk bulaşması

Bu kayıt 20. serinin bağımsız 3,00 CPU sınavı için yalnız girdileri ve ölçüm bölgelerini sabitler. [Üreteç](canopy_scene.py) ve [altı test](test_canopy_scene.py) hiçbir V3 veya V4 yöntemini, görüntü hedefini ya da sonuç kaydını yüklemez.

- İçerik SHA-256 özeti `db3eba9fcfc67d4e282850051b1abe3376a2cfbdba15bf5c2699f76d28f64035`
- Üreteç SHA-256 özeti `db07973f4f747e31d416468aa684639c53775bc0a201a1928c2fe24f0e28cd55`

## Neyi ayırıyoruz?

Küçük bir karakter, koyu ve damarlı kaya duvarı boyunca ilerler. Saç telleri ve öndeki bitkinin ince yaprakları pikselin yalnız bir bölümünü kaplayabilir. Kamera yavaşlar, kısa bir süre sabit kalır, düşük genlikte titreşir ve ters yönde yeniden harekete geçer. Yumuşak gölge duvar boyunca ilerlemeyi sürdürür. Bu nedenle sabit bir ekran noktasında görüntünün değişmesi tek başına hata sayılmaz.

Aynı hareketin üç eş kaydı vardır. Karşılaştırıcı her dizinin geçmişini ayrı tutmalıdır.

| Akış | Girdi | Diğer akışla ilişkisi |
| --- | --- | --- |
| `event` | Duvar, karakter ve bitki | Giysi ve yaprak uçlarında RGB (139, 50, 24) |
| `hue` | Aynı sahne ve hareket | Yalnız aynı boyalı parçalar RGB (26, 74, 119) olur |
| `wall` | Kaya ve gölge | Karakter ve bitki çıkarılır. Açık merkezler diğer iki girişle birebir eşleşir |

İki boyanın farkı (113, −24, −95). Bunun (2126, 7152, 722) ile iç çarpımı sıfırdır. Böylece 0,2126 / 0,7152 / 0,0722 katsayılarıyla hesaplanan parlaklık kısmi kaplamada da korunur. Bu eşitlik kodlanmamış girdi için geçerlidir. Sonradan kanal başına yuvarlama eşitliği bozabilir. Yalnız renk kanallarında değişen bir komşuya duyarlı yöntemler ayrıca incelenebilir.

**En sıkı eş renk denetimi** `hue_remote` bölgesidir. Merkezde ve yatay veya dikey birer piksellik en çok üç adımla erişilebilen bütün komşularda güncel iki girdi aynıdır. Bu alan içinde `hue_departed`, bir kare önce aynı ekran noktasının üç adımlık çevresinde boya bulunan 6.168 merkezi seçer. Çıktıların karşılaştırılacağı hedef yalnız bu güncel çevreyi kullanıyorsa, o bölgede iki hedefin de eşliği ayrıca doğrulanmalıdır. Daha geniş bir çekirdekte bu sonuç kendiliğinden geçerli olmaz.

## Geometri ve zaman

Referans düzlem 36 × 24 birimdir. 45 × 30 çözünürlükte iki eksen 1,25 ile ölçeklenir. Her pikselin 4 × 4 eşit alt hücresinde merkez örneği alınır. Önden arkaya sıralama bitki, karakter ve duvardır. On altı görünür renk doğrudan ortalanır. Komşu ekran pikselleriyle veya önceki kareyle yumuşatma uygulanmaz. Karakterin gövdesi, kolu, bacakları ve iki saç teli aynı hareketi izler. Üç ince sap ve dönüşümlü yapraklar yatayda 1,625, düşeyde −0,375 birime kadar hareket edip geri döner.

- Karakter konumu (6,5, 10,25) noktasından (27,5, 9,5) noktasına 8/15 saniyede ilerler.
- Kamera ilk 3/15 saniyede (0,75, −0,25) noktasına gelir. Bu bölümde normalize süre u için konum çarpanı u(2−u) kullanılır. Sonraki 1/15 saniyede kamera bekler. Karakter ve bitki hareket etmeye devam eder.
- 2/15 saniye boyunca titreşim ötelemesi her karede ±(0,109375, 0,0625) arasında değişir. Yeniden başlarken titreşim kalkar, kamera 2/15 saniyede (−0,5625, 0,3125) daha ötelenir ve durur. Tüm kamera adımlarında iki bileşen de yarım pikselden küçüktür.
- Kaya duvarının düz şeridi karakterin arkasındadır. Gölgenin eğimli sınırı 12,5’ten 16,5’e ilerler. Geçiş genişliği 4,5 birimdir. Sınırlanmış mesafe a için ışık çarpanı 1 − 0,625 a² (3 − 2a) olur. Gölge duvarın hareket vektörünü değiştirmez.

Kare indisleri sıfırdan başlar. Kesme yoktur. İlk sıfır hız karesi `halt`, ondan sonraki sabit bölüm `final` içindedir.

| Kare/s | Isınma | Fren | Bekleme | Titreşim | Yeniden başlama | Duruş | Sabit |
| ---: | --- | --- | --- | --- | --- | ---: | --- |
| 30 | 0–3 | 4–9 | 10–11 | 12–15 | 16–19 | 20 | 21–23 |
| 45 | 0–3 | 4–12 | 13–15 | 16–21 | 22–27 | 28 | 29–33 |

İki boyut, iki hız, iki rehber, iki ağ vekili adı (`wide`, `fine`) ve iki başlangıç fazı 32 koşul verir. Bir akışta 928 kare ve 1.027.296 piksel, üçünde toplam 3.081.888 piksel vardır. Isınma kareleri bu toplama dahildir. Ölçümde ilk dört kare ve dıştaki beş piksel çıkarılır. 5 × 5 alanın tümü bu sınırda kalacaksa merkez yedi piksel içeride olmalıdır.

## Rehber ve güven

Düzlemlerin ekran konumuna eklenecek ötelemeleri 1/128 piksele yuvarlanır. Duvar için kamera, karakter ve bitki için kamera eksi nesne ötelemesi kullanılır. Hareket vektörü, güncel düzlem konumundan önceki konumu çıkararak bulunur. Bileşenler x, y sırasındadır. Önceki rastere erişmek için güncel ekran adresine vektör eklenir.

`exact` en fazla alt hücreyi kaplayan görünür düzlemi izler. Eşitlikte öndeki düzlem seçilir. Kısmi kaplamada tek vektör birden çok yüzeyi aynı anda izleyemez. `broken` aynı ekran noktasındaki bir kare eski hareketi çeyrek piksele yuvarlar ve 4 × 3 piksel karo gruplarının yedide birinde sıfırlar. `event` ve `hue` rehberleri eşittir. `wall` her konumda duvar rehberini kullanır.

Ortak güven alanı 3 × 4 piksel karolarda 0, ¼, ½, ¾ ve 1 değerlerini alır. Renk ve yüzey kimliği güveni etkilemez. Isınma ve son sabit bölümde güven tamdır. Güven sıfırsa önceki gözlemlerin katkısı kesilir. Bu alan gerçek oyun içi güven kestiriminin doğruluğunu sınamaz.

## Gerçek merkez değişimi

Aynı ekran noktasında art arda iki karede de duvar tamamen açıksa önceki görüntü, güncel görüntü ve **güncel kamera konumunda önceki gölgeyle hesaplanan** yardımcı duvar karşılaştırılabilir. Önceki görüntü ile yardımcı duvar arasındaki fark kamera ötelemesini, yardımcı duvar ile güncel görüntü arasındaki fark gölgenin ilerlemesini verir. Bu sıra sabittir. Değişim eşiği en büyük mutlak kanal farkında 10⁻¹⁰ koddur.

| Maske | Merkez | Açıklama |
| --- | ---: | --- |
| `camera_only` | 47.880 | Yalnız kamera adımı rengi değiştirir |
| `shadow_only` | 12.344 | Yalnız gölge adımı rengi değiştirir |
| `both_change` | 78.320 | Her iki adımda da değişim vardır |
| `constant` | 207.080 | İki gerçek girişte merkez rengi aynıdır |
| `still_near` | 11.136 | Sabit merkezde güncel dört komşudan en az birinde boya vardır |
| `still_far` | 177.552 | Sabit merkezde güncel dört komşunun hepsi açıktır |
| `coverage_change` | 52.912 | Karakter ve bitkinin toplam kaplaması değişmiştir |

İlk üç maske, görünür duvarda kamera ve ışığın sıralı etkilerini ayırır. `constant` doğrudan uç görüntüleri karşılaştırır. `coverage_change` kısmen örtülü alanları da içerir. Yardımcı duvar hiçbir yönteme girdi olarak verilmez.

## Fiziksel açılma ve ince yapı

Her satır dört fiziksel dizinin 32 koşuldaki tekrarlarını içerir. Alt kümeler örtüşebilir.

| Maske | Merkez | Açıklama |
| --- | ---: | --- |
| `all`, `valid` | 425.600 | İç merkezler, geçişlerin tamamı geçerli |
| `clear` / `covered` | 353.584 / 72.016 | Duvar tamamen açık / en az bir alt hücre örtülü |
| `figure` / `plant` | 27.072 / 45.672 | Karakter / bitki görünür |
| `hair` / `overlap` | 9.112 / 352 | Görünür saç / bitkinin karakteri örttüğü alt hücre var |
| `thin` / `border` | 26.704 / 66.568 | 1–4 / 1–15 alt hücre örtülü |
| `track` | 28.848 | Boyalı alt hücre var |
| `near` / `flat` | 69.992 / 115.472 | Açık duvarda ön plan komşusu / gölgesiz düz şerit |
| `hue_near` / `hue_far` | 31.840 / 321.744 | Açık duvarda dört komşuda boya var / yok |
| `hue_remote` / `hue_departed` | 223.576 / 6.168 | Üç adımda boya yok / önceki karede vardı |
| `reveal` / `hide` | 8.736 / 9.144 | Açılmış / kapanmış duvar |
| `actor_reveal` / `plant_reveal` | 5.344 / 3.392 | Önceden yalnız karakter / en az bir bitki örneği |
| `flat_reveal` / `flat_trail` | 3.872 / 4.560 | Karakterin açtığı düz şerit / yakın geçmişte karakter olan açık ekran merkezi |
| `open0`, `open1`, `open2` | Her birinde 7.464 | Art arda üç kare açık kalan duvar alanı |
| `motion` / `brake` / `pause` | 340.480 / 127.680 / 42.560 | Nesne hareketi / kamera freni / kamera beklemesi |
| `jitter` / `restart` | 85.120 / 85.120 | Kamera titreşimi / yeniden hareket |
| `halt` / `final` / `final_wall` / `last` | 17.024 / 68.096 / 56.320 / 17.024 | İlk duruş / sabit / sabit açık duvar / son kare |
| `missing` / `partial` / `full` | 44.752 / 134.112 / 246.736 | Sıfır / kısmi / tam güven |

`reveal` ve `hide` için güncel pikselin duvar üzerindeki 16 alt noktası önceki karedeki geometriyle yeniden sınanır. `flat_reveal` fiziksel açılma anında yalnız karakter tarafından örtülmüş, şimdi RGB (24,5, 28, 35) olan merkezleri seçer. `flat_trail` aynı düz renkte, dört komşusu açık ve önceki üç kareden en az birinde aynı **ekran konumunda** karakter görülen merkezleri seçer. Bu iki maske farklı soruları yanıtlar.

Üçlülerde ilk açılmanın aynı 16 duvar noktası sonraki iki karede açık kalmalıdır. Ayrıca en yakın raster merkezi iç sınırda ve tamamen açık olmalıdır. Eşit uzaklıkta büyük koordinat seçilir. Bu merkezi kullanmak, gerçek konumdan her eksende en çok yarım piksellik sapma getirir.

### Önceki rasterden ön plan karışması

Seçilen rehberin gösterdiği önceki konumda karakter ve bitkinin toplam kaplama oranı çift doğrusal örneklenir. Yalnız güncel açık merkezler sayılır. Oranın pozitif olması, önceki karedeki bir katkının mutlaka çıktı hatası üreteceği anlamına gelmez.

| Maske | Doğru | Bozuk |
| --- | ---: | ---: |
| `other` ön plan payı var | 18.212 | 8.576 |
| `same` yalnız duvar | 158.580 | 168.216 |
| `full_other` tam güvende pay var | 9.060 | 4.280 |
| `partial_other` kısmi güvende pay var | 6.924 | 3.140 |
| `flat_other` düz duvarda pay var | 4.332 | 2.304 |
| `hue_other` önceki boyanın payı var | 7.916 | 2.896 |

## Arayüz ve doğrulama

[Ridge](RIDGE-SCENE.md) ile aynı temel çağrı biçimi kullanılır. Tüm diziler salt okunurdur. Her akışa yalnız kendi RGB dizisi, seçili tek vektör alanı ve ortak güven verilir. Diğer görüntüler, kimlikler, kaplama oranları, gölge bilgisi ve maskeler değerlendirme içindir.

~~~python
import canopy_scene as scene
images, guides, trust = scene.inputs(36, 24, 30)
x = images["event"]
mv = guides["event"]["broken"]
_, _, masks, per_guide, labels = scene.layers(36, 24, 30)
~~~

~~~sh
source /workspace/scratch/env.sh
taskset -c 1 python3 -B canopy_scene.py
taskset -c 1 python3 -B test_canopy_scene.py
~~~

İlk komut boyutları, hızları, alan yollarını, şekilleri ve dizi değerlerini özetler. Maskeler bir bayt, sayılar küçük uçlu sekiz bayt olarak işlenir. İkinci komut geometri, zamanlama, renk eşliği, komşu desteği, maskeler ve bilineer örneklemeyi denetler. Bu aşamada performans veya görüntü kalitesi sonucu yoktur.
