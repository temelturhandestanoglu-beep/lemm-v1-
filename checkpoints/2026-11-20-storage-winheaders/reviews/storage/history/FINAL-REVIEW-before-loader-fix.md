# Depolama kökleri için bağımsız kapanış incelemesi

**Karar** Bu kaynak anlık görüntüsünün birleştirilmesi için onay verilmedi. Beş önceki bulgu ve iki ek kontrol kapandı. DLL seçiminin doğrulama sırası için bir önemli bulgu açık.

## Açık bulgu

**Önemli · LmxxfBackend.cpp satır 392, 396 ve 585.** Menü paketteki kopyayı gerçek host modül kökünden doğruluyor. Buna karşılık EnsureRuntime önce kurucudan gelen directory altında LoadLibraryW çağırıyor. Satır 413 aynı istek yoluna karşı yükleyicinin döndürdüğü dosya adını karşılaştırıyor. Bu iki yolun eşleşmesi istek yolunun host modülüne ait olduğunu kanıtlamıyor. GetApi ve isteğe bağlı runtime girişleri çağrıldıktan sonra EnsureSession satır 585 gerçek host kökünü karşılaştırıyor.

Bu ayrım üretimde erişilebilir. AmdBridge.cpp satır 336 ve 601 bu dizini Util::DllPath üzerinden alıyor. Util.cpp satır 309–311 MAX_PATH ile kesilebilen bir yol kullanıyor. Kesim bir klasör bileşenine denk geldiğinde dönen üst dizin gerçek bir üst klasör olabilir. O dizinde aynı adlı DLL varsa yanlış kopyanın yükleme giriş noktası ve API işlevleri daha sonra reddedilen oturumdan önce çalışabilir. Bu bulgu kaynak kodun çağrı sırasına dayanıyor. Windows yüklemesi gerçekleştirilmedi.

Düzeltmeyi Mochizuki yükleyicisiyle sınırlamak yeterli. Gerçek host modül kökünü ve istenen dizini yüklemeden önce doğrulayın. Uyuşmazlıkta mevcut bekleme politikasını koruyun. Uyumlu yolda yüklenen modülün karşılaştırmasını sürdürün. Üretim EnsureRuntime yolunu kullanan testte uyumsuz veya göreli dizin için yükleyici ve dışa aktarılan API çağrı sayaçları sıfır kalmalı. Global Util ve AmdBridge değişikliği gerekmiyor. Mevcut test arayüzü tests/mochizuki_storage_roots20.cpp.in satır 78'de EnsureRuntime yerine başarı döndürüyor.

## Önceki bulguların kapanışı

| Konu | Dondurulmuş kaynaktaki sonuç |
|---|---|
| Sürücü kökü ve uzun yol | ParentDirectory son ayırıcıyı koruyor. Host ve runtime, modül ile EXE için büyüyen tamponla sorgu yapıyor. Sürücü kökü, genişletilmiş yol, UNC, Unicode metin, üst sınır ve Linux üzerinde uzun dizin testleri geçti. |
| Sonradan değiştirilen veri dizini | DataDirectory bağlı kök kopyasını koruyor ve güncel kullanılabilirliğini sorguluyor. BuildMarker yıkıcısı bu sorgu başarısızken silme yapmıyor ve istisnayı dışarı taşımıyor. Builder ve PrepareSession/PrepareFrame dosya erişimlerinin hata sınırlarını kaynakta denetledim. |
| Yeniden deneme | Veri kökünü bağlayamayan EnsureSession bekleme durumunu ayrıntılı COM sorgularından önce güncelliyor. İki deneme aralığı ve ACO yeniden denemesinde 7 → 5 bayrak geçişi doğrulandı. |
| Menü sonucu | El ile denetlenen güvensiz kök sonucu sonraki karede gösteriliyor. Tamirden sonra bir saniyelik denetimde sonuç geçersizleşiyor. El ile yeniden denetim anında çalışıyor. |
| İlk hatadan toparlanma | Binding::Read geçerli sonucu saklıyor. İlk geçersiz çözüm veya Create sonrası sonraki çağrı onarılmış dizine bağlanabiliyor. Başarısız Create çıkış işaretçisine yazmıyor. |
| Önbelleğe alınan günlük | LogLine her yazmadan önce DataDirectory çağırıyor. Veri dizini değiştirildiğinde eski günlük baytları ve dış hedefteki marker dosyaları korunuyor. |

## Kanıt ve sınırlar

Git tabanı a7629f2a347b798b859a03c217f78bda9efd4131. Kaynak manifestinin SHA-256 değeri 7765255c60be5e8ea07b21add0c412965735ccde7696034665ba6422c55c592d. Değişmiş 18 dosyayı ve iki nihai raporu yeniden özetledim. Dosya bazında kimlik FINAL-REVIEW-IDENTITY.json içinde.

Bağımsız olarak tests/test_mochizuki_storage_roots20.py ile üretim gövdelerini yeniden derledim. Derleme ve çalıştırma çıkışları 0. 23 senaryoda 119 koşul geçti. Yeniden üretilen C++ girdisinin SHA-256 değeri saklanan son test girdisiyle aynı. Altı ilk düzeltme senaryosunun kayıtlarında derleme başarılı, düzeltme öncesinde 17 koşul başarısız ve düzeltme sonrasında 29 koşul başarılı. Kaynakla eşleştirilen önceki profil raporunda 111 host koşulu ve varlık doğrulama programı başarılı. Bu incelemede profil programını ikinci kez çalıştırmadım.

Kod ve testler; ayrık veri kökünü, eski runtime için geçerli yerel veri zorunluluğunu, ACO bayrağı geri alındığında kök bitinin korunmasını, INI yazımı başarısız olduğunda özgün baytların kalmasını ve Optimize tercihini kapsıyor. Varlık denetimi manifesti ve model/gölgelendiricileri veri kökünden, DLL'i modül kökünden alıyor. Ayrık test gerçek DLL-fixture baytlarını SHA-256 ile doğruluyor. Resmî model ağırlıkları yapay verilerle temsil ediliyor.

Windows dosya sistemi ve gerçek yükleyici davranışı, oyun/GPU, özel host, tam PE derlemesi, paket ve kurulum kabulü bu incelemenin dışında. Kimlik inceleme ve I/O arasındaki eşzamanlı dosya değiştirmeye karşı atomiklik iddiası yok. Üretim kaynaklarına, testlere ve iş akışına değişiklik yapmadım.
