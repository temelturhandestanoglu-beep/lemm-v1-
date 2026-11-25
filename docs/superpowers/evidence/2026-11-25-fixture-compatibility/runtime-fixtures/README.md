# 2.3.8.2 test fixture uyumluluk yaması

Taban: `5d8ff6536853d50e0c98cc30ca799e74e1b45197`. İzole çalışma ağacı: `/tmp/lemmylevni-v2382-fixture-repair`. Ana ürün ağacına değişiklik, commit veya push yapılmadı. Yama yalnız `review.json` içindeki sekiz test dosyasını içerir; diğer ajanın tarihsel release-source değişiklikleri dışarıda bırakıldı.

## Düzeltmeler

- Daniel present-failure, provider-retirement ve native Vulkan admission runner'ları, ortak runtime prefix'inin yeni DiagnosticLog fonksiyonunun kullandığı event sink'ini tanımlamıyordu. Üçüne thread-local capture eklendi. Gerçek logger çağrıları korunur; provider ve presenter thread'leri arasında ortak vector yarışı eklenmez. Native dönüş kodu veya kabul kapısı değiştirilmedi.
- Swapchain interface runner'ı yalnız eski `presentResult = ...` biçimini çıkarıyordu. Ana wrapper'ın artık `forwardNative` lambda'sında olan gerçek `return Present/Present1` dalı oradan çıkarılır; erken shutdown dalı seçilmez. Reprojection'ın assignment biçimi de çalışır. Sıfır veya birden çok eşleşme açık hata verir. Asıl C++ interface/retained-alias/refcount/retirement fixture'ı değişmedi.
- Depth v24 runner'ı güncel kaynakta v25 native fixture'ını kullanır. Ortak caller scaffold'una gerçek provider enum değerleri ve State alanları eklendi. Warning logger bütün gerçek argümanlarını değerlendirir; `-Werror` kapatılmadı. Sonraki guide tanısı depth extraction'ının dışında olduğu için hesaplanan provider adı ayrıca gözlenir. Üç dar input kontrolü DLSSG/ANR/Daniel adlarını ve aynı depth çıktısının korunmasını doğrular; mevcut XeFG alias kontrolü de adı sınar. Tarihsel v24 yolu bu yeni gözlemi zorunlu kılmaz.

## RED → GREEN

| Hedef | RED | GREEN |
| --- | --- | --- |
| `test_daniel_present_failure.py` | diagnosticEvents tanımsız, derleme hatası | 14/14 |
| `swapchain_interfaces_140.py` | eski regex eşleşmiyor | main/factory/reprojection 3/3 |
| `test_ngx_retirement_s12_provider.py` | diagnosticEvents tanımsız, derleme hatası | 11/11 |
| `test_native_vk_admission23.py` | diagnosticEvents tanımsız, derleme hatası | 38/38 |
| `test_depth_perf24.py` | bridge 11 geçiş; native State/enum ve unused providerName derleme hataları | 50/50: 11 bridge + 39 native |

`intermediate/` yalnız State/enum eklemesinin yeterli olmadığını gösteren ikinci depth derleme hatasını saklar. Son yama uyarıyı bastırmak yerine ifadenin anlamlı gözlemini ekler. Eski depth CHECK asertlerinin tamamı yeni kaynakta mevcuttur; `review.json` bunların karşılaştırmasını içerir. Diğer davranış fixture metinleri değişmedi.

Her hedef yalnız kendi başarısızlığı ve onarımı için çalıştırıldı. ASan/UBSan etkin; ptrace ortamında LeakSanitizer kapalıdır. Bunlar fiziksel GPU, vendor DLL veya Windows yürütme kanıtı değildir. Tam 41 grupluk son kaynak koşusu ve sürüm paketi ayrı kabul kapılarıdır.

Yama: `fixture-compatibility.patch`. Makbuzlar: `red/`, `green/`, `intermediate/`, `review.json`. Root, donmuş tam koşu bittikten sonra yamayı gözden geçirip ana ağaca uygulayabilir. Bu yama yeni bir ürün commit'i oluşturmaz.
