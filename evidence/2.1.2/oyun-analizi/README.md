# Lemmylevni 2.1.2 · Call of Duty World at War

Aralık 2026 · RX 9070 XT · 2560 × 1440 SDR · DX9 x86 · [Kaynak `93a4820`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/93a482092afdccdf755eb90e1071276b0b96eb03)

**Oturumda hem FidelityFX hem de F5 kullanıldı.** XeFG çarpanı 3× → 2× → 4× → 3× sırasıyla değişti. Oyuncu 3× ve 4× ayarlarındaki tepkiyi olumlu değerlendirdi. Giriş gecikmesi doğrudan ölçülmedi. Görüntüdeki izin hangi aşamada oluştuğu ve siyah seviyesinin ne kadar değiştiği bu kayıtlardan belirlenemiyor.

## Kaynak kare hızı

Köprü günlüğünde çoğunlukla her 600 karede bir sayaç kaydı var. Aşağıdaki dört satırda başlangıç ve bitiş sayaçlarının farkı geçen süreye bölündü. Ara kareler bu hesaba katılmadı.

| Seçili yol | Aralık süresi | Sayaç farkı | Kaynak kare/sn | Ortalama aralık |
|---|---:|---:|---:|---:|
| 2×, FidelityFX, tek geçiş | 109,869 sn | 7.200 | 65,53 | 15,26 ms |
| 4×, FidelityFX, iki geçiş | 17,629 sn | 600 | 34,03 | 29,38 ms |
| 4×, F5, iki geçiş | 35,855 sn | 1.200 | 33,47 | 29,88 ms |
| 3×, F5, iki geçiş, yeniden kullanım | 37,491 sn | 1.800 | 48,01 | 20,83 ms |

**Karşılaştırma sınırı** · Menü, sahne, yük, NR geçiş sayısı ve yeniden kullanım ayarı değişti. İki 4× aralığındaki farkı yalnız hareket motoruna bağlamak mümkün değil. Son 3× aralığında Frame Reuse da etkindi. Aralık ortalamalarından tek karedeki en uzun bekleme, monitöre ulaşan FPS veya 30 taban FPS ile 2× akıcılığı çıkarılamaz.

## Oturumun akışı

| Kayıt | Bulgu |
|---|---|
| OptiScaler · 1, 244, 296, 297, 388 | XeFG 1.3.1, XeLL 1.3.2 ve 2× üzeri zamanlama kancası yüklendi. |
| DX9 x86 · 2, 8 | 32 bit D3D9 tam ekran isteği kenarlıksız pencereye çevrildi. Oyun 2560 × 1440 görüntüyü paylaşımlı bellek üzerinden iletti. |
| DX9 host · 4, 39 | Yardımcı işlemin son kayıtlı kare sayacı 20.400. Örneklerde sunum aralığı 1. |
| OptiScaler · 390, 427, 560, 633 | Seçimler sırasıyla 3×, 2×, 4× ve 3×. [Çarpan](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/93a482092afdccdf755eb90e1071276b0b96eb03/OptiScaler/framegen/xefg/XeFG_Dx12.cpp#L17) ara kare sayısına bir eklenerek hesaplanıyor. |
| OptiScaler · 72, 586, 587 | Başlangıçta FidelityFX Optical Flow seçiliydi. Bir menü açılışından yaklaşık dört saniye sonra F5 hazırlandı. Isınmada sentetik derinlik kaydedildi ve XeFG yeniden etkinleşti. |
| Mochizuki · 33, 70, 73, 78 | NR derinlik biçimi DXGI 0. F5 hazırlığından yaklaşık 33 saniye önce NR iki geçişe çıktı. Daha sonra Frame Reuse mod 2 ve iki karelik döngü kaydedildi. |
| INI · 391, 1968, 2018–2020, 2045, 2090 | Son profil 3×, F5, Mochizuki Temporal, Frame Reuse mod 2, özgün model ve iki NR geçişini gösteriyor. |

### Son profil neyi gösterir?

İki takip raporu aynı oturumu yeniden inceleyerek şu ayrımları doğruladı.

- **Hareket motoru** · *FidelityFX ve F5, 1440p* incelemesinde başlangıçtaki `LegacyFlowEngine=0` değeri FidelityFX ile, son INI’deki `1` değeri F5 ile eşleştirildi. [Ayar tanımı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/e4651ad1566324eed3e90ca842978ee93b05f0df/OptiScaler/Config.h#L508) ve [motor seçimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/e4651ad1566324eed3e90ca842978ee93b05f0df/OptiScaler/dlssnr/amd/PresentExperimental.h#L665) bu yorumu destekliyor. F5 oturumun yalnızca bir kısmında kullanıldı.
- **Frame Reuse** · *Lemmylevni 2.1.2 SDR ölçümü ve XeFG ara kare deneyi* ilk kayıtta Frame Reuse’un kapalı, saklanan ayarda ise mod 2 ile açık olduğunu doğruladı. 4× bölümünün büyük kısmı mod 2 kaydından önce gerçekleşti. Bu oturumda sonradan eklenen pasif SDR sayaçları bulunmuyordu.

### Gecikme ve renk

[Deneysel E4 derlemesi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/48988055521), incelenen çekirdeğin derleme damgasından sonra başladı. [E4 paketleme kodu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/9e646f829d9e07571339341cbda979b306fd0c4f/tools/latency-release/package.py#L27) normal ve deneysel kurulumlarda farklı dosyalar seçiyor. İndirilen ZIP ile 32 bit vekilin kesin kimliği bilinmiyor. Olumlu tepki değerlendirmesini E4’ün VRR veya uyarlamalı bekleme deneyine bağlayacak kanıt yok. Profil yedeği son INI ile eşleşiyor. Ayrı bir 4× profili saklanmamış.

INI’nin 2280–2287. satırlarındaki sekiz görüntü koruma anahtarı `auto` değerinde. [Varsayılanlar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/93a482092afdccdf755eb90e1071276b0b96eb03/OptiScaler/Config.h#L498) ve [görüntü koruması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/93a482092afdccdf755eb90e1071276b0b96eb03/OptiScaler/dlssnr/amd/GoruntuKoruma.h#L525) birlikte değerlendirildiğinde son profilde ton, renk, HUD koruması, koruma filtresinin zamansal seçeneği, gölge, hale, 8×8 ve dither devre dışıydı. Mochizuki’nin kendi zamansal işlemi açıktı. RenoGuard ayrı bir ayardır. Giriş, NR sonucu ve son görüntünün aynı ana ait örnekleri olmadığı için renk değişimi ölçülemedi.

### Uyarılar

52 adet `Frame count jumped too much` uyarısının tamamı ilk ısınma veya XeFG açma ve kapama kayıtlarına en fazla 125 ms uzaklıktaydı. [Sayaç kontrolü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/93a482092afdccdf755eb90e1071276b0b96eb03/OptiScaler/framegen/IFGFeature.cpp#L41) fiziksel sunum sayısını ölçmediği için buradan 52 kare kaybı sonucu çıkmaz. OptiScaler günlüğünün 210 ve 211. satırlarında FSR 4 ön ayar seçimine ilişkin iki hata da görüldü. Bu yükseltmesiz oturumda söz konusu kayıtlarla görüntüdeki iz arasında bir bağ gösterilemedi.

## Kaynak kodun gösterdiği olası etkenler

1. [D3D11 köprüsü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/93a482092afdccdf755eb90e1071276b0b96eb03/OptiScaler/with_dx12/dx11_with_dx12_sc.cpp#L552) son görüntü yolunu çağırıyor. [Render](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/93a482092afdccdf755eb90e1071276b0b96eb03/OptiScaler/dlssnr/amd/PresentExperimental.h#L1312) derinlik girdisi olarak `nullptr` geçiriyor. [Derinlik yüzeyi 0,5 ile dolduruluyor](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/93a482092afdccdf755eb90e1071276b0b96eb03/OptiScaler/dlssnr/amd/PresentExperimental.h#L885).
2. [F5](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/93a482092afdccdf755eb90e1071276b0b96eb03/OptiScaler/dlssnr/amd/F5Flow.cpp#L178) yalnız gerçek derinlik gelince bir derinlik girdisi bildiriyor. [Yeni açılan arka planı düzeltme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/93a482092afdccdf755eb90e1071276b0b96eb03/OptiScaler/legacy_motion/motion/TrustMask_Dx12.cpp#L621) iki karede de derinlik istiyor. Ayarın açık olması tek başına bu işlemi çalıştırmıyor.
3. F5 [hareketi yarım genişlik ve yükseklikte](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/93a482092afdccdf755eb90e1071276b0b96eb03/OptiScaler/legacy_motion/motion/OpticalFlow_Dx12.cpp#L310) hesaplıyor. [Derinliğe dayalı yüzey seçimi kapalıysa](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/93a482092afdccdf755eb90e1071276b0b96eb03/OptiScaler/legacy_motion/motion/TrustMask_Hlsl.h#L368) doğrusal örnekleme ile tam boyuta taşıyor. Oyun çözünürlüğü korunuyor. Kenarda iki farklı yüzeyin hareketi karışabilir. F5'in mevcut sabit bölge kontrolü de var. Yeni aday yalnız tam çözünürlükte kalan hatayı hedefliyor.
4. [NR hareket girdisi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/93a482092afdccdf755eb90e1071276b0b96eb03/OptiScaler/dlssnr/amd/PresentExperimental.h#L923) ve [XeFG’ye giden hareket](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/93a482092afdccdf755eb90e1071276b0b96eb03/OptiScaler/with_dx12/dx11_with_dx12_sc.cpp#L598) aynı kaynaktan geliyor. NR’nin kullandığı yüzeyi yerinde değiştirmek riskli.

Oyun görüntülerini eşleştirmeden izin NR çıkışında mı yoksa XeFG’nin ürettiği ara karelerde mi başladığı anlaşılamıyor. Sabit arayüz ile hareketli sahnenin katkıları da ayrıştırılamadı.

## Ayrı çalışma · İşlemci benzetimleri

Aşağıdaki sonuçlar kontrollü sayısal deneylere ait. Bu deneylerde WARP, gerçek F5 gölgelendiricileri, XeFG, fiziksel GPU ve oyun çalıştırılmadı. Yüzdeler oyunda görülen iz miktarını ölçmüyor.

### Sabit yazı ve HUD kenarları

İlk denemede ekranın aynı noktasında değişmeyen pikselleri seçmek, kayan tekrarlı desenlerde yanlış kilitlenme yarattı. Son yöntem altı ardışık değişimsiz karşılaştırma, çevrede hareket, iki yönde sabit kontrast ve aynı çevrede 0,7 pikseli aşmayan mevcut bir hareket örneği arıyor. Yakındaki önceden sabit pikseller değiştiğinde 33×33 alanda yedi adım boyunca müdahaleyi kesiyor. Kabul edilen pikselde yalnız FG hareketini sıfırlamayı modelliyor. Renk karıştırmıyor.

| Kontrol | İlk değer | Son değer |
|---|---:|---:|
| 105 sentetik dizide sabit HUD üzerinde yanlış hareketi 1 pikseli aşan örnek | 816.242 | 679.667 |
| Bunların opak temel HUD alt kümesi | 127.050 | 89.534 |
| Yarı saydam katman | 127.050 | 127.050 |
| Bir piksel kalınlığındaki çizgiler | 11.592 | 11.592 |
| Tekrarlı hareketli ızgarada yanlış müdahale, yakın hareketsiz örnek şartı eklenmeden önce ve sonra | 33.792 | 0 |
| Ayrı üç 3B dizide sabit HUD üzerinde yanlış hareketi 1 pikseli aşan örnek | 23.744 | 21.656 |

İlk deney 256×144 yapay parlaklık dizilerini, iki desen ailesini ve kayan ızgara karşı örneğini içeriyor. İlk hareket alanı 2×2 ortalama ve doğrusal büyütmeyle oluşturuldu. Ayrı 480×272 oda deneyinde [N3 işlemci blok eşlemesi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/93a482092afdccdf755eb90e1071276b0b96eb03/arastirma/n3-hareket/n3_prototip.py#L210) kullanıldı. Sabit HUD üzerinde 1 pikselden büyük hareket hatası gösteren örnek sayısı sırasıyla %16,73 ve %8,79 azaldı. Son koşullarda HUD dışında değiştirilen örnek yoktu. Bu sayılar oyundaki ghosting yüzdesini ölçmüyor. Yarı saydamlık, ince çizgiler ve yeni açılan arka plan için bu yöntem yeterli değil.

### Hızlı dönüşte kamera hareketi

Sadece komşu renklere göre düzeltme 624 kontrollü durumda denendi. Tekrarlı şeritli 48 örneğin 40'ında görünür sınırdaki ortalama hata yükseldi. Ayrıca mevcut hareket alanından tek başına kamera tahmin etmek hızlı dönüşte yeterli eşleşme bulamadı. İki yöntem de elendi.

Diğer yöntem, sentetik dizinin son iki kaynak görüntüsünden seyrek eşleşmeler buluyor, kamera dönüşünü kestiriyor, mevcut hareketi ancak yeni tahmin bölgeyi daha iyi açıklıyorsa değiştiriyor. Yalıtılmış değişiklikleri engellemek için 3×3, 5×5 ve 9×9 çevre desteği istiyor. Bu işlemci deneyinin GPU maliyeti bilinmiyor.

| Deney | Önce | Bölge destekli aday |
|---|---:|---:|
| Hızlı dönüşte arka plan hareket hatası | 24,42 px | 17,26 px |
| Ani yön değişiminde arka plan hareket hatası | 29,54 px | 20,57 px |
| Yavaş dönüşte arka plan hareket hatası | 0,52 px | 0,52 px |
| Ayrı 12 dizide kısmen hatalı hareket girdisi, ortalama arka plan hatası | 1,33 px | 1,26 px |
| Aynı 12 dizide 3× için hesaplanan 1 px üstü ara konum hatası | %3,025 | %2,874 |
| Aynı 12 dizide 4× için hesaplanan 1 px üstü ara konum hatası | %3,049 | %2,898 |

3× ve 4× satırlarında doğrusal hareket varsayıldı. Her ara konum için uç nokta hatası, o konuma kadar geçen sürenin iki kaynak kare arasındaki süreye oranıyla çarpıldı. Sonuç 1 piksel eşiğiyle karşılaştırıldı. XeFG’nin iç algoritması burada çalışmıyor. Büyük kazanç, zayıf blok eşlemesinin zorlandığı özel sahnelerde. Ayrı sınamada başlangıç hareketi zaten iyiyken düzeltme devreye girmedi. Hareketli nesneler ve HUD için bu adaydan genel kazanç çıkmadı.

**Kararlılık nedeniyle bekletildi.** İzlenebilir sabit dünya noktalarında art arda gelen iki karede hareket tahmin hatasının değişimi ölçüldü. 1.313.856 karşılaştırmada zayıf blok girdisinde 1 pikseli aşan toplam sıçrama 527.588’den 482.244’e düştü, ancak önceden eşik altında olan 1.278 örnekte yeni aşım doğdu. Kısmen hatalı girdide toplam 127.044’ten 121.393’e düştü ve 4 yeni aşım oluştu. Daha sıkı çevre desteği ve önceki kare doğrulaması bütün girdilerde sorunu gidermedi. Bu ölçüt görsel titreşim riskini sınar. Gerçek sunum süresini ölçmez.

## Raporun değerlendirmesi

- **Sabit HUD** · Deneydeki ilk aday yalnızca sabit arayüz kenarlarında, XeFG’ye verilen hareketi ayrı bir yüzeyde düzeltmeyi hedefliyordu. NR ve Frame Reuse için özgün hareketin korunması, geçişlerde geçmişin sıfırlanması ve veri yokken özgün kılavuza dönülmesi önerildi.
- **Hızlı dönüş** · Arka plan düzeltmesi bazı örneklerde yeni zamansal sıçramalar ürettiğinden aday bekletildi. Bu sonuç, hareketli dünya ayrıntılarının veya ince çizgilerin korunduğunu göstermiyor.
- **Seçim testi** · Çevrimdışı 3.600 adet 2× çağrısı ek hesaplama olmadan aynı veriyi döndürdü. 256 koşuldan yalnızca iki tanesinde, uygun 3× ve 4× yollarında aday seçildi. [Kilit listesindeki](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/93a482092afdccdf755eb90e1071276b0b96eb03/tests/lemmylevni2/fg-korunan.txt) on dosyanın Git özetleri eşleşti. Çalışma sırasında ürün ayarları ve kaynak kodu değiştirilmedi.

Takip çalışmalarındaki WARP ve sentetik sahne ölçümleri ayrı deneylerdir. Bunlardan bu RX 9070 XT oturumuna bir iyileşme yüzdesi aktarılamaz. Görsel karşılaştırma için aynı sahnede NR sonrası kaynak karelerle üretilen ara karelerin eşleştirilmesi, akıcılık ve tepki için ayrıca sunum aralıkları ile giriş gecikmesinin ölçülmesi gerekir.
