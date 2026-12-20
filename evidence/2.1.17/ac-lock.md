# Black Flag için 2,00 görüntü karşılaştırması

Black Flag Resynced günlüğünün 12:46:32'de başlayan oturumu `7c08ee452aca8a351d7e0329cb8e290e9546d0ef` sürümünü gösteriyor. Bu sürümde Hızlı 2 Geçiş seçiliydi ve güç sürgüsü henüz yoktu. NR girişi 2128 × 1200 RGBA8 renk ve aynı boyutta RG16F hareket vektörleriydi. NR'ye derinlik ulaşmamıştı.

## Referansın bağımsızlığı

[Karşılaştırma betiği](../../tests/fast217.sh) her tam Vulkan koşusunda bu sabit commit'ten RenoDX C++ kaynaklarını, başlıklarını, tüm RenoDX gölgelendiricilerini, test sahnelerini ve yapay ağ işlevlerini ayrı bir geçici dizine alır. Referansı ve güncel adayı ayrı işlemlerde derleyip çalıştırır. [Referans okuyucusu](../../tests/fast217_reference.cpp.in) eski testin giriş noktası yeniden adlandırıldıktan sonra onun kendi `run()` işlevinin ürettiği RGB baytlarını kaydeder. Eksik geçmişte veya başarısız derlemede karşılaştırma durur. Güncel görüntüden otomatik referans üretilmez.

## Kabul ölçütleri

İki farklı yapay dönüşüm, altı sahne, sahne başına 12 kare ve beş girdi biçimi kullanılır. Hareket ve derinlik birlikte, yalnız hareket, ikisi de eksik ve hareketin 1–3 kare kesildiği derinlikli ve derinliksiz diziler sınanır. Bazı kesintilerde hareket dokusu bağlı kalır, ancak geçersiz işaretlenir.

| Güncel yol | İki dönüşüm için karşılaştırılan piksel sayısı |
|---|---:|
| Soğuk başlangıç ve kopyalı okuma | 6.635.520 |
| Hazırlanmış işlem hatları ve görüntülerle doğrudan okuma | 6.635.520 |
| Güç değişimi sırasında 2,00'a dönülen doğrudan okuma kareleri | 2.764.800 |

Her pikselde üç renk kanalı eşit olmalı. Alfa ayrıca 255 olmalı. İlk farkta yol, kare, koordinat, kanal ve iki değer yazılır. Kısa veya fazla veri de hatadır. Tek bir rengin eski ve yeni hesapta aynı biçimde bozulmasını önlemek için önceki çekirdek kendi gölgelendiricileriyle birlikte çalıştırılır.

Yerel işlemci kontrolünde gerçek karşılaştırma işlevine sahte klipler verildi. Aynı görüntüler geçti. Kopyalı yolun son karesindeki son pikselde, hazırlanmış doğrudan okumada ve 2,00 dönüşünde uygulanan tek kanallık birer kod farkı reddedildi. Değiştirilmiş referans, eksik bayt ve fazla bayt da reddedildi.

## Tekrar ve sınırlar

Tam Git geçmişi, Slang 2026.19, glslangValidator ve uygun Vulkan sürücüsüyle [Vulkan testini](../../tests/lemmylevni2/reno_gpu216_vk.sh) çalıştırmak yeterli. Kaynak denetimi bunu Lavapipe üzerinde Vulkan doğrulama ve eşzamanlama denetimleri açıkken çalıştırır. İki dönüşüm için de `PASS AC 7c08ee4 independent core` beklenir.

Görüntüler 128 × 72 boyutunda yapay sahnelerdir. Bu test gerçek oyun görüntülerinin, eğitilmiş modelin, FSR veya XeFG sonucunun, FPS'nin ya da gecikmenin ölçümü değildir. 2128 × 1200 boyutundaki ayrı komut sırası deneyiyle sayılar birleştirilmemelidir.
