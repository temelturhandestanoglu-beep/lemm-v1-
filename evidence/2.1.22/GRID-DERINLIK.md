# CoD2 iç çözünürlüğü ve DX11 #503 derinliği

Karşılaştırma kaydı `61846f325a507993dc4e08cc1cfc097a398b3105`. Buradaki sayılar, ürün kodundan derlenen yerel CPU testlerine aittir. [Eski CoD2 oturumunun](COD2.md) kaydı `decfce1` ve Sade 3,00 ile alınmıştı.

## 2 · İç boyut seçimi

Eski kayıtta DX9 x86 oyunun dış yüzeyi sabit 2560×1440 BGRA8 kaldı. 136 + 140 çağrı boyunca NR sonucu gelmeyen olay iç çalışma boyutunun 2560×1440 → 2240×1344 → 2560×1440 değişimiydi. Hareket RG32F idi. Sentetik derinlik #503 için uygun değil.

İnceleme kaydındaki yazılımda normal geçiş düzelmişti. Fakat hazırlık biten çağrıda INT4 seçimi değişirse `HoldPresentGrid` yalnız boyut ve renge bakarak yeni boyutu onaylıyordu. `EnsureFrameNetwork` farklı modeli sonradan reddediyordu. Eski ağ o sırada yeni boyuta hizmet veremiyordu. Tek değişkeni INT4 olan denemenin son çağrısında iki yönde de `held=0 served=0 discarded=1 installed=0` gözlendi.

| Hata enjeksiyonu | İlk denemede sonuçsuz | Düzeltme sonrası |
|---|---:|---:|
| 136 hazırlık ve teslim, INT4 değişimi 1–137 | 1 / 137 | 0 / 137 |
| Ters yönde 140 hazırlık ve teslim, değişim 1–141 | 1 / 141 | 0 / 141 |
| Hazır kararı ile teslim arasında derleme kilidi başka okuyucuda | Ara sürümde teslim doğrulaması kaldı | Güncel girdi ve 1 kurulum |

* `PresentExperimental.h` ve `MochizukiBackend.cpp` o kare için model bayrakları, geçiş sayısı ve kılavuz seçimlerini saklar. `MochizukiNrHoldGridFrame` aynı `RenoKey` hesabıyla model anahtarına, ilgili ayar nesline, renk biçimine, kılavuz geometrisine ve çıktı tanımına bakar. Eski iki dışa aktarım ve v1 tablosu korunur. Yeni işlevi olmayan çalışma zamanında canlı iç geçiş ertelenir. Paket testleri yeni işlevi her iki DLL'de de arar.
* Hazır, hazırlanıyor ve ertelendi ayrıdır. Hazır kararı için çalışan derleme işinin sonuçlarını bildirmiş olması gerekir. Tamamlanmış iş parçacığının mevcut `join` işlemi ilk karara taşındı. Sonradan aynı kilidi tekrar almak gerekmez. Son kabulde gerçek kaynak tanımı ve model tekrar eşleştirilir. Başarılı kurulumda mevcut `Install` yolu geçmişi yeniler ve önceki kaynağı kullanan işi korur.
* Aynı dış yüzeyde uyumlu eski ağ yeni girdiyi işlemeye devam eder. İç boyut değişimi sırasında gecikmiş sonuç seçeneği o karede kullanılmaz. Kullanıcının tercihi korunur. Bekleyen aday eskirse yalnız aday bırakılır. Yeni hareket, renk, derinlik ve çıktı tamponları için hazırlık başarısızsa çalışan dönüşüm korunur. Tek kuyruk, belirsiz veya düşük VRAM ve başlangıç hatası hazır sayılmaz. Bütçe ve OOM için mevcut yeniden deneme süreleri uygulanır. Cihaz kaybı hatası korunur.
* `foveation210.py` ve `grid222.inc` ürünün seçim, dışa aktarım, kabul ve kare kaynağı atama kodunu çalıştırır. D3D kaynakları, sürücü, saat ve çalışan derleme işi denetimli benzetimlerdir. Gönderim ancak girdi etiketi güncel kare kimliği ile eşleşirse başarılı sayılır. Her teslim ve geri dönüşte kaynak kontrol edilir. Uygun koşul geri geldiğinde son modelin gerçekten devreye girmesi de zorunludur.
* Normal akışta iki yönün 276 hazırlık çağrısı güncel girdilerle geçti. BGRA8 için 100 geçiş ve 7.100 korunan çağrı, AC4 için 900 geçiş ve 135.450 korunan çağrı geçti. Bütçe bilinmeden 2.000 çağrıda tek sorgu yapıldı, derleme başlatılmadı. Beş ayrı tahsis hatası, 14 son an uyuşmazlığı, dokuz ayar değişip geri döndüğünde yeni nesil, kozmetik ayar hareketi, iptal, üçüncü hedef, kilit, geçici devre dışı bırakma ve toparlanma sınandı.
* Dış boyut değişikliği ayrı ele alınır. Uyuşmayan eski tampon kullanılamaz. `dx9_reset222.py` içindeki Reset/ResetEx ve aynı boyutta yeni nesil dahil 4.628 denetimde hata yok. Kurulu Windows x86 köprü testi `cod2_reset222.ps1` ve `tests/installed222/cod2_reset222.cpp` ile ayrıca çalışır. WARP köprü onayı gerçek Silver modelinin çalıştığını göstermez.

## 3 · Yükseltmesiz DX11 yolu

`PresentShaders212.h` içindeki `z.Load` ham değeri R32 düzlemine kopyalar. Kaynak DSV biçimi tek başına yön belirtmez. F5'e giden kullanıcı ayarı da oyunun derinlik kuralını doğrulamaz. Önceden filtreye giden karenin varsayılan yönü ters Z yakalamalarında da normal kalabiliyordu.

`CaptureDepth` yalnız #503 istenirken yakalanan gerçek DSV ile aynı anda bağlı açık derinlik durumunu denetler. Yazma etkin ve görünüm yazılabilir olmalı. LESS veya LESS_EQUAL normal, GREATER veya GREATER_EQUAL ters Z kabul edilir. Bağlı durum yoksa, karşılaştırma yön belirtmiyorsa, yazma kapalıysa ya da derinlik yapaysa filtre geçmişi taşınmaz. Bu gözlem yakalama anına aittir. Oyunun daha önce bu yüzeye yaptığı bütün çizimlerin kaydı tutulmaz. Oyun sunumdan önce durumu değiştiriyorsa oyun üzerinde ayrıca doğrulamak gerekir.

Yalnız özel `filterFrame` kopyasına yön ve özgün DSV biçimi eklenir. `Ghost503::Prepare` yön, düzlem veya kaynak biçimi ve boyut değişiminde sürekliliği keser. Ortak NR girdisi, F5 seçimi, hareket ve standart SR'deki NGX yön bayrağı korunur. Kaynak HLSL ile gömülü DXBC aynı mevcut yön sabitini kullanır. Formül ve shader baytları değiştirilmedi.

Başlangıç sayacı 4, hareket sabit. Alt üç bit sayaç için ayrıldığından karşılaştırmada FP32 toleransı kullanıldı.

| Deneme | Eşik | Sayaç | Slang CPU, tek renk kanalı | Alfa |
|---|---:|---:|---:|---:|
| Normal 0,90 → 0,88 | 0,00603052 | 0 | 0,500000 | 0,625000 |
| Ters 0,10 → 0,12 | 0,00603052 | 0 | 0,500000 | 0,625000 |
| Aynı ters girdi, önceki hatalı yön | 0,04503050 | 3 | 0,265625 | 0,625000 |

Hatalı yön eski kodda yeniden üretildi ve testte olumsuz kontrol olarak korundu. O karede özgün renge çekme oranı 3 × 0,15625 = %46,875. `ghost_traffic.cpp` içindeki eşlenmiş testte sabit yüzeyde sayaç 3, kesmede 0 çıktı. `ghost_replay.cpp` içindeki `VerifyDepthGuide503` kaynak HLSL ve gömülü DXBC için ayrı Windows WARP denetimidir. Windows sonucu çalıştırılan işin günlüğüyle doğrulanmalıdır.

## Yerel tekrar ve sınırlar

```sh
python3 -IB tests/lemmylevni2/foveation210.py
python3 -IB tests/lemmylevni2/dx9_reset222.py
python3 -IB tests/lemmylevni2/depth503.py
python3 -IB tests/lemmylevni2/hot_capture220.py
python3 -IB tests/lab222/ghost_traffic.py
python3 -IB tests/lab222/ghost_cost.py
```

C++20 derleyici gerekir. Laboratuvarın shader testi için Slang araçları PATH içinde olmalıdır. Yukarıdaki yerel testler geçti. Geçiş testi ayrıca ASan ve UBSan kullandı. Kapalı filtre denetiminde ek dispatch, sinyal, tanımlayıcı ve bariyer sayısı sıfırdı. Bu sayaçlardan FPS veya fiziksel gecikme hesaplanamaz.

Yeni oyun kaydı ve fiziksel kart ölçümü yok. Sabit dış çözünürlükte önce Silver Optimized + Sade 2,00, sonra Sade 3,00 ile FG kapalı ve XeFG 2× ayrı ayrı sınanmalı. Girdi, köprü onayı, NR kaynağı ve çıktı kimlikleri eşleştirilmeli. Sonuçsuz çağrılar, ardışık kayıp, ilk doğru boyut, P95/P99, en uzun aralık ve 50 ms üzeri takılmalar için yeni ölçüm gereklidir. Eski oyunun sayıları veya CPU benzetimi bu hücrelere taşınmadı.
