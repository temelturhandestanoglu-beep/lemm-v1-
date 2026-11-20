# Vulkan FFX son bağımsız incelemesi

**Karar: Düzeltme gerekli.** Önceki önemli bulgu ve iki minör bulgu kapandı. Dondurulan kaynakta, geçici yedek seçeneğin ikinci feature başlangıcında kullanıcı tercihi olarak kaydedilmesine yol açan bir hata kaldı.

| Denetim | Sonuç |
|---|---|
| Hata ve yeniden deneme | `FFXFeature_Vk.cpp:177` son tam katalogdaki kimlik/ad dizilerini koruyor. `:181` sorgu başarısız olunca geri yüklüyor, `:183` bağlam yaratmadan dönüyor. Ters sıralı sonraki katalogda hem önceki seçim hem de kullanıcının arada yaptığı yeni seçim kendi sürüm kimliğini korudu. |
| Cihazsız menü | `FFXFeature.cpp:180` ikinci çizimde global spoof kapsamını atlıyor. Bu bayrağın bulunmadığı canlı `InitFFX` SDK sayımını ve dolumunu gerçekleştiriyor. |
| Efekt türü | `tests/ffx_vulkan_query20.cpp.in:106` istenen efekt türünü bire bir denetliyor. Her iki ters tür değişikliği doğru vaka ve assertion ile yakalanmış. |
| İndeksi 0 olan açık driver tercihi | Canlı katalogda aynı driver indeks 2'ye geçince `FFXFeature_Vk.cpp:193` yeni indeksi açık tercih olarak atıyor. Gerçek `value_for_config()` 2 veriyor. Temiz seçenek nesnesinde `set_from_config` ve aynı katalog sırasıyla gerçek başlatma yeniden driver'ı seçiyor. Bu test INI seçenek dönüşümüyle sınırlıdır. |
| Unset/volatile-only | Önceden açık seçimi bulunmayan değer driver-only katalogdan dolayı açık driver tercihine dönüşmüyor. |

## Açık bulgu

**Önemli — Geçici yedek seçeneğin ikinci başlatmada kalıcılaşması.** `OptiScaler/upscalers/ffx/FFXFeature_Vk.cpp:163` eski kaydedilmiş tercihin varlığını denetleyip sürüm kimliğini *etkin* indeksten alıyor. Geçici bir düzeltmeden sonra bu iki değer farklı anlamlara sahip. Bir sonraki yenilemede etkin yedek kimliği bulununca `:193` normal atama yapıyor. Böylece hâlâ geçerli olması gereken eski kayıtlı tercih siliniyor.

Dondurulmuş üretim gövdeleri ve gerçek `CustomOptional` ile iki ek kontrol yürüttüm. Mevcut testin ilk çağrısından sonra kullanıcıdan yeni bir seçim gelmeden, aynı SDK kataloğuyla ikinci bir feature başlattım. Her iki bağlam da başarıyla açıldı.

| Vakaya eklenen ikinci başlangıç | Önce kayda giden indeks | Sonra kayda giden indeks | Beklenen |
|---|---:|---|---:|
| `missing-id-fallback` | 1 | `auto` | 1 |
| `fresh-invalid-index` | 8 | `auto` | 8 |

Her iki ek davranış kontrolü de çıkış kodu 1 verdi. İkinci başlatma sonunda etkin indeks 0, `value_as_chosen()` 0 ve `value_for_config()` boştu. Mevcut 38 vaka ilk geçici fallback’i kontrol ediyor, sonrasında yeni bir feature başlatmıyor.

Düzeltme, bulunan kimliği kalıcıya taşımadan önce önceki etkin değerin gerçekten açık bir kullanıcı tercihi olup olmadığını ayırt etmeli. Önceki etkin değer geçici fallback ise yeniden eşlemesi de geçici kalmalıdır. Sayısal eşitlik tek başına yeterli bir ayrım sağlamaz. Açık 0'ın eski kimliği kaybolduğunda varsayılan fallback de 0 olabilir. Bir sonraki katalog sırası değiştiğinde fallback sağlayıcısı için yeni ve açık bir tercih yazılmamalı. `Config.h:22` bu ayrım için kullanılan `_volatile` bilgisini zaten tutuyor. Küçük, salt okunur bir erişim sağlanması veya eşdeğer bir kaynak bilgisi kullanılabilir. Açık driver 0'ın meşru 2'ye taşınması sürmeli.

## Kimlik, test ve kapsam

Manifest SHA-256 değeri `d879513b22405f99613583c4c61c947b9dc44e66df4b4269dd04e9da94e9f87a`. Dokuz dosyanın ham baytları, manifestte kayıtlı 15 kanıt dosyasının hash'i ve taban HEAD `a7629f2a347b798b859a03c217f78bda9efd4131` eşleşti. `git diff --check` temiz. İlk inceleme ve kanıt dosyaları korundu.

Odaklı paketi ayrı çıktı dizininde bağımsız çalıştırdım. **38/38** geçti, ASan/UBSan açıktı ve derleyici çıkışı 0'dı. İnceleme düzeltmesinden önceki kayıtta aynı genişletilmiş paket **30/38**, mevcut upstream regresyon kaydında **30/30**, yanlış efekt türü deneylerinde yakalama **2/2**. Açık bulgu yukarıdaki ayrı iki deneye dayanır.

Bu karar belirtilen dokuz dosyanın tam içeriği içindir. Commit veya kaynak düzenlemesi yapılmadı. Katalog sırası iki süreç arasında değiştiğinde sayısal INI indeksi kalıcı sağlayıcı kimliği garantisi vermiyor. Birleşik kaynaktan tam CI, temiz Windows ikilileri, paket ve kurulum ile ayrı depolama doğrulaması bu incelemenin dışında. Gerçek Vulkan sürücüsü/GPU, oyun, host ve model çalışması doğrulanmadı.
