# Lemmylevni 1.1 Base değişiklikleri

## Mochi 0.1.0

Mochizuki çekirdeği, kesin `a0b75c37f9cb78d59fee830301607f1a5f72c875` kaynağından alınmıştır. Resmî modeller, optimize kalite düzeyleri, katman zinciri, RenoDX, wilsjo2, Present/Frame Reuse, Passthrough, resmî arayüz ve tanılama kodu ürünün native adaptörüne bağlanır. Özelliklerin kontrol, parser, yürütme ve test eşlemesi `evidence/1.1/mochi110-features.json` içindedir.

Eski Lemmylevni denetimleri, aynı yeni çekirdeğe bağlı uyumluluk adaptöründe korunur. Fast/Neural Detail uzantıları, resmî Fast yöntemleriyle aynı enum gibi yorumlanmaz. Daniel'in kullandığı eski yardımcı kod ayrı tutulur.

## Geçiş ve kaynak ömrü

Mochi yolu veya ayar kuşağı değişirken yeni iş kabulü durur. Önceki kabul edilmiş işin ve GPU kaynaklarının tamamlanması izlenir. Geç kalmış hazırlık sonucu, eski seçim kuşağına aitse yeni seçim adına yayımlanmaz.

İptal veya süre aşımı, kabul edilmiş GPU yüklemesinin tamamlandığı anlamına gelmez. Bu durumda veriler erken serbest bırakılmaz. Cihaz kaybı ve tamamlanması bilinmeyen işler ayrı ele alınır.

Ayar yazımları eski editörün yeni dosyayı ezmesini engeller. INI yorumları ve kullanıcıya ait ek alanlar korunur. Yerel model dosyası seçimi hash ile doğrulanır.

Mochi katmanlarının geçici görüntü listesi büyürken bellek tahsisi başarısız olursa görüntü sahipsiz bırakılmaz. Kullanımı biten görüntünün sahipliği aktarılmadan önce tamamlanma kayıtları ve hedef listenin belleği hazırlanır. Böylece tahsis hatası kaynak kaybına veya sonraki temizlemede boş kayda erişilmesine dönüşmez.

## Korunan model davranışı

Optimized Quality'nin eski ve yeni ağırlık farkları karşılaştırılmıştır. Eski Small Experimental ve INT4 farklı veriler kullandığından ayrı `legacy104` verileriyle yeni çekirdeğe bağlanır. Kayıtlı kalite, Fast yöntemi, geçiş sayısı, çözünürlük ve sıfır ısınma tercihi korunur.

## Kapsam

Mochi dışındaki tek üretim düzeltmesi mevcut Vulkan kare üretimi bağlantısındadır. HUD ayırma kapalıyken HUD düzeltmesi çalıştırılmaz; istenen HUD işlemi başarısız olursa kare üretimi sağlayıcısına başarılı hazırlık yapılmış gibi devam edilmez. Bu davranış mevcut D3D12 yoluyla eşleştirilmiştir. Yeni sağlayıcı veya özellik eklenmemiştir.

Diğer sağlayıcıların, x86 köprülerinin ve yardımcı sürecin teslim edilmiş dosyaları korunur. F5 çıkarılmaz; tam çözülmüş bir özellik olarak yeniden etiketlenmez. Vulkan HUD düzeltmesi, geçmiş F5 takılmalarının çözümü olarak sunulmaz.

Bu notlar gerçek oyun veya performans kabulü değildir. Ayrıntılı sınır ve kanıt açıklamaları `KNOWN-LIMITATIONS.md` ve `RAPOR-KAPSAMI.md` içindedir.
