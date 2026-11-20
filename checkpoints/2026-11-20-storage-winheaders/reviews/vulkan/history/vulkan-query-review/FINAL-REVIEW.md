# Vulkan FFX son bağımsız incelemesi

**Birleştirmeye hazır. Açık bulgu yok.** Önceki incelemede ikinci Vulkan feature başlangıcı, geçici yedek değeri kaydedilmiş kullanıcı tercihine dönüştürüyordu. Son üretim gövdeleriyle yaptığım bağımsız CPU çalıştırmasında **42/42** vaka geçti. Derleyici çıkışı 0, ASan ve UBSan denetimleri açıktı.

## Önceki bulgunun kapanışı

`OptiScaler/Config.h:51` yalnız mevcut `_volatile` bilgisini okuyan bir erişim işlevi ekliyor. Taban commit ile bayt karşılaştırması, bu iki satır çıkarıldığında dosyaların özdeş olduğunu gösterdi. Veri alanları, kurucular ve ayar kaydı aynı. `OptiScaler/upscalers/ffx/FFXFeature_Vk.cpp:161` sorgudan önce etkin tercihin geçici olup olmadığını kaydediyor. Eski kimlik için geçerli açık tercih ve önceki katalog gerekir. `:196` bu kimliğin yeni konumunu önceki değer geçiciyse geçici olarak, kullanıcının etkin seçimi açıksa normal atamayla uygular. Burada sıfır değerlerinin sayısal eşitliğinden kullanıcının niyeti çıkarılmıyor.

| Gerçek üretim gövdeleriyle kontrol | Gözlenen sonuç |
|---|---|
| Kimliği kaybolmuş sürüm, açık eski indeks 1, ikinci başlangıç | Etkin 0 kaldı. Seçilen ve kayda giden değer 1 kaldı. |
| Katalog dışında kalan kayıtlı indeks 8, ikinci başlangıç | Etkin 0 kaldı. Seçilen ve kayda giden değer 8 kaldı. |
| Açık 0'ın kimliği kayboldu, geçici 0 kullanıldı, katalog ters sırayla geldi | Etkin yedek sağlayıcı indeksi 1'e taşındı. Özgün açık 0 korundu, INI dönüşümü `auto` kaldı. |
| Aynı dizide kullanıcı geçici 0'dan sonra yeniden açıkça 0 atadı | Aynı sağlayıcı yeni indeks 1'e taşındı, bu kez kayda da 1 gitti. |
| Sürücü kataloğunda açık 0, başa iki SDK sürümü eklendi | Sürücü indeksi 2 oldu. Gerçek `value_for_config()` ve `set_from_config()` üzerinden yeni başlangıçta aynı tam katalog sırasıyla sürücü yeniden seçildi. |

İlk dört kontrolün üretim çağrıları ve doğrudan ayar gözlemleri `tests/ffx_vulkan_query20.cpp.in:487` ve `:509` bloklarında yer alıyor. Önceki kaynak aynı test kodu ve test verileriyle derlenmişti. **39/42** sonucundaki üç hata, eksik kimlik sonrası ikinci başlangıç, sınır dışı 8 sonrası ikinci başlangıç ve geçici 0 sonrası katalog sıralamasıydı. Önceki kaynakta zaten geçen açık yeniden seçim senaryosu da son kaynakta geçti.

## Kapsam ve doğrulama

On dosyanın bağımsız hesaplanan SHA-256 değerleri ve manifestin bağladığı 22 kanıt dosyası eşleşti. Manifestin SHA-256 değeri `2e3a7d6b3ca079e2f9bdcbf2de612e2fe36ecfbde0b42353aaea585b7deb66d9`. Kaynak tabanı `a7629f2a347b798b859a03c217f78bda9efd4131`. `git diff --check` temiz. Önceki onaysız inceleme ve kimlik kaydı ayrı arşiv dosyalarında korunuyor.

42 vaka ayrıca başarısız yenilemede son tam kataloğa dönülmesini, kısmi veriden bağlam oluşturulmamasını, menüdeki seçimin aradaki değişikliğini, sürücüye dönüşü, doğru Vulkan cihazıyla iki aşamalı sorguyu, FG/upscaler ayrımını ve D3D12 kontrollerini kapsıyor. Ek H026 kaydındaki gerçek CustomOptional derleme ve yürütme çıkışları 0. Önceki turdaki 30/30 upstream regresyonu ve yanlış efekt türlerinin 2/2 yakalanması tarihsel sonuçlardır.

Onay, kimlik JSON'undaki on dosya içindir. Sayısal INI indeksi, katalog sırası süreçler arasında değiştiğinde aynı sağlayıcıyı garanti etmez. Birleşik commit'in tam CPU iş akışı, temiz ürün derlemeleri, paket/kurulum ve Windows depolama kontrolü ayrı entegrasyon adımlarıdır. Gerçek Windows Vulkan sürücüsü, fiziksel GPU, oyun, host ve model çalışması bu CPU doğrulamasının kapsamı dışındadır.
