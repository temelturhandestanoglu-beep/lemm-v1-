# A6 — Streamline etiket envanteri günlükleri

Birinci üretim denemesi hedefli Linux CPU doğrulamasını geçti. Uygulama tabanı `24056b60840f4a2479d25fdcc382086dc06c5a49`, ağaç `aae8b603ac49dc63088125a69f9979092788d568`. Sabit RED tabanı `b885f390ef6a8266ad364555c2e809855eb46ef7`, ağaç `b937e4c86efee330409c3d29990e09e9afa860a1`.

## Uygulama

- `OptiScaler/hooks/Streamline_Hooks.cpp:499–524` günlük durumunu gerçek `RRTagSource` ve sayısal Streamline etiket tipi için ayrı saklar. `:561–573` ilk gözlemi, format veya iki boyut çiftindeki değişimi hemen yayımlar. Geometri sabitken bir satır için aynı anahtarın son satırından en az 10.000 ms geçer. Adres, ad, durum, viewport ve extent başlangıcı tek başına bu kararı tetiklemez. Somut kaynağın temizlenmesi yakalanan format ve boyutları sıfırlar. İki ardışık boş kaynak temsili aynı geometriyi taşır.
- Her çağrı mevcut tip bazlı envanterin son gözlemini, sayaçlarını, sıralamasını ve generation değerini günceller. Ortak RR karşılaştırıcısı, kaynak yakalama, RR retention, hook yönlendirmesi ve envanter okuyucuları kaynak düzeyinde eşittir. Günlüğün içeriği, cleared gösterimi ve çözünürlük sınıflandırması korunur.
- `:596–609` tüm Streamline snapshot partisi için süreç çapında ayrı bir 10.000 ms bütçe uygular. Bütçeyi ayırma ve envanteri kopyalama aynı kilit kapsamındadır, günlük çağrıları kilit dışındadır. `:805–812` mevcut envanter reseti anahtarların ilk gözlemini tekrar açar ve snapshot bütçesini korur. Resetin hemen ardından istenen snapshot önceki sürenin kalanını bekleyebilir.

## RED ve GREEN

Aynı beş senaryo her çalıştırmada 54 kontrol yürüttü. RED 1.1.5 üretim nesnelerinden, kaynak değişikliği öncesinde derlendi. RED'deki 30 geçen kontrolün tamamı GREEN'de de geçti.

| Kontrol | 1.1.5 RED | İlk üretim denemesi |
| --- | --- | --- |
| Adı ve durumu farklı iki eş geometrili tampon, 600 kare ve tam 10.000 ms | 600 satır | 2 satır |
| Son periodic satırdan 1 ms sonra boyut değişimi | 601 toplam | 3 toplam, yeni native ve effective boyutlar satırda |
| 9.999 ms içinde yalnız işaretçi değişimi, 600 kare | 1 satır, son adres ve 600 güncelleme doğru | Aynı |
| Tek eksende native/effective boyut ve yalnız format değişimi | Her değişim gözlemlendi | Her değişim hemen bir satır. 64 bit native genişlik korunuyor |
| Geometri sabitken ad, durum ve diğer alanlar | Süreden önce ek satır | Son satırdan +9.999 ms sessiz, +10.000 ms bir satır, +10.001 ms sessiz. Tüm metadata envanterde güncel |
| Tek tipin üç Streamline kaynak yolu ve aynı kaynağın ikinci tipi | İlk SetTagForFrame ve EvaluateFeature satırları eksik. Bir kaynak değişimi başka kaynağa sızıyor | Üç kaynak ve ikinci tip ayrı bütçeye sahip. Kamuya açık iki kayıt, tip sayaçları 8/3 ve generation 11 |
| Snapshot, sıfır saatinden başlayıp aynı tick'te reset dahil | 9 başlık, 20 kayıt satırı | 0, 10.000 ve 20.000 ms'de 3 başlık, 9 kayıt satırı. Son parti reset sonrası güncel envanteri alıyor |

Fixture gerçek `CaptureSLResourceTag`, ad okuma ve tip/kaynak biçimleme gövdelerini, ortak RR karşılaştırıcısını, envanter probe/getter/snapshot/reset gövdelerini ve RRNGX getter'ını derliyor. Streamline tipleri ile vendored fmt ve magic_enum gerçek. Sınırlar Linux C++ sınıf kabuğu, iki aşamalı ANSI GetPrivateData ve GetDesc sağlayan D3D12 nesneleri, monotonic `GetTickCount64` girdisi ve biçimlendirilmiş satırı kaydeden günlük alıcısı. Beklenmeyen wide-name dönüşümü süreci durdurur. Günlük alıcısı gerçek getter'ı yeniden çağırır. Reset kontrolü için RRNGX depolaması tohumlanır, reset ve getter gerçek gövdelerden yürür. Gerçek hook çağrı yollarının mevcut regresyonları canonical yaprakta ayrıca çalıştı.

## Komut ve kanıt

Çalışma dizini `/workspace/lemmylevni-src`. Python çağrılarında `PYTHONDONTWRITEBYTECODE=1`. `$proof` mutlak `/tmp/lemmylevni116-evidence/A6` dizinidir.

| Komut | Sonuç |
| --- | --- |
| `python3 tests/test_sl_tag_inventory116.py --baseline --out "$proof/pinned-red"` | Hazırlık derlemesi 1. Gerçek Streamline başlığı ve CPU shim aynı HRESULT adını farklı tanımladı. Yinelenen shim tanımı kaldırıldı. İşlevsel kontrol çalışmadı ve ürün kodu henüz düzenlenmemişti. |
| `python3 tests/test_sl_tag_inventory116.py --baseline --out "$proof/pinned-functional-red"` | GCC 14.2.0 C++20/UBSan derleme 0, çalışma 1. Beş senaryo, 30 geçen ve 24 başarısız kontrol. |
| `python3 tests/test_sl_tag_inventory116.py --out "$proof/production-attempt-1-green"` | Derleme 0, çalışma 0. Beş senaryo, 54/54, stderr boş. |
| `python3 tests/xefg_streamline_input_140.py` | 0. Mevcut test yaprağı ve eklenen A6 54/54 kontrolü geçti. İş akışındaki 4. grubun bu yaprağı kullanılıyor. 53 canonical grup kimliği aynı. |
| `git diff --check` ve yeni fixture satır sonu denetimi | 0. |

`source-equality.json` içinde 36/36 eşitlik var. Ortak RR karşılaştırıcısı, Capture, getter, üç hook ve RR probe tam gövdeleri, eski günlük karar satırları çıkarılmış kamuya açık envanter güncelleme bloğu, mevcut log biçimleri, overlay ve dispatch tüketicileri, fixture giriş header'ları ve workflow dosyaları bu denetimde yer alır. Üretim değişikliği tek CPP'ye sınırlı. Mevcut XeFG assertions korunuyor. A6 çağrısı yaprağın sonuna, yaprak başarılı olursa çalışacak biçimde eklendi. Upstream portu, yeni ilerleme sarmalayıcısı ve ikili eklemesi yok.

| Değişen kaynak veya fixture | SHA-256 |
| --- | --- |
| `OptiScaler/hooks/Streamline_Hooks.cpp` | `80267eb4521e64c1235007feb3ca5edd176e2860af82317c0103f2450f5b7494` |
| `tests/xefg_streamline_input_140.py` | `a26380e81f2d19a957259f7ac8dd4b177c8ce86e713ce628152ccb94c0b13443` |
| `tests/sl_tag_inventory116.cpp.in` | `d88823ca09224b668cb9c845074ebe5d3704305148e29e2260fcbe2d41b9a10d` |
| `tests/test_sl_tag_inventory116.py` | `a542849a25859f0d254f5433e99ed4d9477e9b366897d503b87d9084107b012f` |

Ham hedefli kanıt 23 dosyada toplam 344.697 bayt. Üretilen test ikilileri kaldırıldı, kaynak türetimleri ve ham JSON/günlükler duruyor. `docs/superpowers/evidence/2026-12-01-116/A6/targeted.json` 59.221 bayt, SHA-256 `dfefea484704d224d71bde66e68e068a836de54fd4e6114bb5d217ad207ab65e`. Yalnız sürüm kanıtında yer alacak özgün RED stdout `/tmp/lemmylevni116-evidence/A6/pinned-functional-red/runtime.stdout.log` yolunda korunuyor. Dosya 182.144 bayt, SHA-256 `9ae1fc9ab5db6c829fe7eb36984d8b7f1ca97646f5f1848a74905ece058a0d23`.

Tam 53 grup CPU kabulü, commit ve yayın denetleyiciye ait. Windows, fiziksel GPU ve Black Flag oyun çalışması yürütülmedi. Linux fixture, oyundaki 49 bin satırın gerçek nedenini ölçmez.
