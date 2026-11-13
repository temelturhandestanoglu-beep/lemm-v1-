# Aynı modelde süre ve ham çıktı karşılaştırması — 1.5.5

Bu sürüm eski modelin varsayılanını veya görüntüsünü değiştirmez. Mevcut Optimized yolu yalnız **Quality** düzeyini içerir. Balanced, Performance ve Ultra Performance için gerekli ağırlıklar/işlem yolları bu kaynakta yoktur. Quality de ReLU, sabit attention ve değiştirilmiş ağırlıklar kullanır; kayıpsız hızlandırma sayılmaz. Varsayılanı kapalı kalır. HUD katman koruması ve cilt seçenekleri birer performans kanıtı değildir.

Yeni `tools/nr-benchmark-155.py`, mevcut `NR-TEKRAR.exe` aracını ayrı süreçlerde dönüşümlü AB/BA sırasıyla çalıştırır. Python 3.11 veya üzeri gerekir; ek paket gerekmez. GPU/model hazırlığı süre ölçümünün dışındadır. Her süreç sekiz karelik aynı geçmiş sırasını yeniden kurar. Kareler tek örneklemde toplanmaz: sıfırlama/ısınma maliyeti ve sahne farkları korunarak her kare indeksi ayrı raporlanır. Bu, uzun bir oyun oturumunun kararlı durum ölçümü değildir. Isıl durum, sürücü önbelleği ve arka plan yükü yine etkili olabilir.

1. Oyunda eski modeli seçin; karşılaştırılacak normal/Fast/Interleaved seçeneklerini belirleyin ve menüdeki sekiz karelik kaydı alın. Kayıt sırasında hız ölçmeyin. Sekiz kare tek sahneyi temsil eder; hareket, kesme, karanlık sahne, HUD ve cilt için ayrı kayıtlar gerekir.
2. A ve B çalışma zamanını ayrı klasörlere koyun. Her DLL'nin **kendi yanında** `dlssnr-amd` varlık klasörü ve açık `dlssnr-amd.ini` bulunmalıdır. Mochizuki bu dizini kendisi çözer; başka bir varlık klasörü seçilmez. Varsayılan `--config-mode same` için INI içerikleri aynı olmalıdır. Aşağıdaki sınırlı Interleaved modu yalnız belirtilen iki anahtarın değişmesine izin verir.
3. Kayıtla aynı GPU modelinde, Windows üzerinde çalıştırın:

```powershell
python tools/nr-benchmark-155.py --tekrar C:/arac/NR-TEKRAR.exe --kayit C:/kayit/nr-kayit-136 --a C:/A/MochizukiNrRuntime.dll --b C:/B/MochizukiNrRuntime.dll --cikti C:/sonuc/yeni-olcum --cift 10
```

Çıktı klasörü yeni olmalıdır. Her tekrarın günlüğü ve ham çıktıları korunur. Bir tekrar başarısızsa tamamlanmış `OLCUM.json` oluşmaz. Eksik DLL/kayıt, farklı model/girdi, normal modda farklı geçiş sayısı, değişen DLL/INI/kayıt özeti, kayıtla eşleşmeyen veya bilinmeyen Fast isteği, geçersiz süre ve bozuk çıktı reddedilir. `.lmr` dosyasının tamamını kapsayan girdi SHA-256 özeti; renk, varsa depth/motion, kayıtlı pozlama ve oturum ayarlarının aynı olduğunu doğrular. Fast isteğinin eşleşmesi uygulanan bütün işlemlerin aynı olduğunu tek başına kanıtlamaz.

`OLCUM.json` içindeki `A_cpu_gonderim_gpu_bekleme_ms` ve B karşılığı, **CPU gönderimi + GPU tamamlanmasını bekleme** süresidir. p50/p95/p99 en yakın sıra yöntemiyle hesaplanır. Üç çift yalnız aracın çalıştığını denemek içindir; 10 örnekte p95/p99 maksimuma eşittir. Daha fazla örnek de bunu oyun FPS, saf GPU Stage süresi veya sunum gecikmesine dönüştürmez. Araç hız kazanım yüzdesi veya kalite kabulü üretmez.

`kanal_hatasi` RGB ve alfayı ayrı ölçer: MAE, RMSE ve maksimum mutlak hata. Desteklenen çıktı biçimleri DXGI 2 (RGBA32F), 10 (RGBA16F), 24 (RGB10A2 UNORM), 28 (RGBA8 UNORM), 87 (BGRA8 UNORM). UNORM kanalları 0..1'e çevrilir; float/HDR değerleri kırpılmaz. Ton eşleme, pozlama telafisi veya renk uzayı dönüşümü uygulanmaz. NaN/Inf varsa hata ölçümü reddedilir. Diğer biçimler desteklenene kadar reddedilir. Bu analiz süre ölçümü bittikten sonra CPU üzerinde yapılır; büyük görüntülerde yavaş olabilir.

Bayt eşliği yalnız bu kayıtlı ham NR çıktısını kapsar. Sayısal fark veya eşlik; algısal kalite, ghosting, HUD, cilt, son kompozisyon ya da oyun içinde görüntü bozulmaması için tek başına kabul ölçütü değildir. Tekrarlar arası A/B bayt kararlılığı ayrıca raporlanır. Optimized/INT4 gibi başka ağırlık kimliği kullanan yollar bu aynı-model kıyasına zorla dahil edilmez; ayrı referans ve görsel değerlendirme gerekir.

## Interleaved ayar kıyası

`--config-mode interleaved` yalnız `[Network] Interleaved Passes` (0 veya 2..8) ve `Interleaved Preset` (1 veya 2) farklarına izin verir. Diğer bütün INI anahtarları aynı kalmalıdır; yinelenen anahtarlar reddedilir. İki tarafta da Fast Passes kapalı olmalıdır. Her kayıt karesinde hareket girdisi gerekir. Derinlik kaydı yoksa derinliğe bağlı disocclusion koruması değerlendirilmiş sayılmaz.

Bu modda harness, yeni NR-TEKRAR'a açık `--interleaved-ab` bayrağını geçirir. Kayıttaki gerçek geçiş sayısıyla zorunlu eşlik bu modda 1..8 aralığı içinde kaldırılır; aynı model/ağırlık, kayıt/girdi, kayıtlı ayar ve çıktı kimliği denetimleri devam eder. A ve B gerçek geçiş sayıları ayrı raporlanır ve her tarafta tekrarlar arasında aynı kalmalıdır. Normal moddaki katı eşlik korunur. Eski NR-TEKRAR bu yeni bayrağı reddeder; **bu kaynakla yeniden derlenmiş EXE gerekir**.

Örnek: A'da `Interleaved Passes=0`, B'de `Interleaved Passes=3`; diğer değerler aynı. Yukarıdaki komuta `--config-mode interleaved` ekleyin. İki INI'nin ayrı SHA-256 kimliği ve izin verilen anahtar farkları rapora yazılır. Bu, ayar isteğini ve gerçek geçiş sayısını kaydeder; Interleaved'in fiilen etkin olduğunu tek başına kanıtlamaz. Sekiz kare, özellikle N=8 ve ısınma için kısa olabilir; kararlı durum/ghosting kabulü açık kalır.

Optimized için yalnız kapalı veya mevcut Quality yolu desteklenir. INI'de `Optimized Layers`, `Optimized Level` veya `Optimized Quality` adıyla Balanced/Performance/Ultra Performance talebi varsa araç bunu reddeder; bu adlar yeni motor ayarları oluşturmaz. Optimized=1 isteği etkin çalışma kanıtı değildir. Normal/Optimized arasında model hashini gevşeten bir mod yoktur.

## Kullanıcının belirlediği HUD/ten bölgeleri

ROI, kullanıcının sabit piksel koordinatlarında seçtiği dikdörtgendir. `hud`, `ten`, `custom` yalnız kullanıcının verdiği etiketlerdir; araç HUD, yüz veya ten tespit etmez. Bölgeler bütün sekiz karede aynı koordinatları kullanır; yüz/kamera hareketini takip etmez. En fazla 32 bölge ve toplam 262144 piksel kabul edilir.

Önce ROI olmadan bir A/B tekrarı çalıştırın. A tarafındaki `sonuc.json` dosyasından `capture_sha256` ve ilk karenin `texture` alanını alın. Aşağıdaki **örnek koordinatları** kendi çıktınıza göre değiştirin; `KAYIT_MANIFEST_SHA256` yerine gerçek 64 karakterli özeti yazın:

```json
{
  "schema": 1,
  "capture_sha256": "KAYIT_MANIFEST_SHA256",
  "texture": {"width": 1920, "height": 1080, "format": 10, "bytes": 16588800},
  "regions": [
    {"id": "nisangah", "role": "hud", "rect": [940, 520, 40, 40]},
    {"id": "ten_bolgesi", "role": "ten", "rect": [500, 300, 100, 100]}
  ]
}
```

`rect`: `[sol, üst, genişlik, yükseklik]`. ROI bildirimi kayıt SHA-256'sına, çıktı boyutuna ve DXGI biçimine bağlanır. Bildirimin kendi SHA-256'sı raporlanır ve yeni ölçüm sırasında sabitlenir. Sınır dışı, boş veya kesirli dikdörtgenler reddedilir.

Mevcut çıktıları ek GPU işi yapmadan inceleyin:

```powershell
python tools/nr-compare-136.py --a C:/sonuc/000-A --b C:/sonuc/000-B --roi C:/sonuc/roi.json --rapor C:/sonuc/roi-fark.json
```

Yeni toplu ölçümde aynı `--roi C:/sonuc/roi.json` seçeneğini kullanabilirsiniz. Her ROI için kare başına RGB/alfanın MAE/RMSE/maksimum hatası ve yedi ardışık kare çiftinde **A/B farkının zamansal değişimi** raporlanır:

`|(B_t - A_t) - (B_(t-1) - A_(t-1))|`

Bu değişimin RGB ve alfa örnekleri için p50/p95/p99/maksimumu verilir. Medyan uç değer etkisini sınırlar; p95/p99/maksimum kısa sıçramaları görünür kılar. Bu bir algısal titreşim veya ghosting testi değildir: hareket telafisi yoktur; sahne hareketi ve kareler arası pozlama değişimi sonucu etkileyebilir. Karşılaştırılan A/B girdileri aynı kayıtlı pozlamayı taşır; farklı karelerin pozlamaları birbirine eşit sayılmaz. Renk uzayı/transfer fonksiyonu bilinmediği için ΔE üretilmez; float değerler otomatik olarak sahne doğrusal ışık kabul edilmez. Ham HDR değerleri ve alfa kırpılmadan kendi birimlerinde karşılaştırılır.

Önceden üretilmiş iki sonuç için sayısal karşılaştırma:

```powershell
python tools/nr-compare-136.py --a C:/sonuc/A --b C:/sonuc/B --rapor C:/sonuc/fark.json
```

CPU test komutları:

```text
python tests/test_nr_reference_155.py
python tests/nr_capture_files_tests.py
python tests/replay_capability_139.py
```

Test verisi örneği: RGB `(0, 1, 2)` ve `(1, 3, 4)` için MAE `1,6666666666666667`, RMSE `1,7320508075688772`, maksimum hata `2`. Bunlar bilinen RGBA16F **CPU test verisi** sonuçlarıdır; oyun/GPU ölçümü değildir. Bu ortamda fiziksel RX 9070 XT ve gerçek sekiz karelik oyun kaydı bulunmadığından GPU performansı ve görüntü kalitesi ölçülmedi. EXE'nin çapraz derlenmesi veya CPU testlerinin geçmesi bu kabulü sağlamaz.
