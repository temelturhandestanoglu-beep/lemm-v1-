# Hızlı 2 Geçiş için uyarlanabilir doku ömrü

Hareket verisi kesildiğinde [RenoDX aşaması](../../third_party/mochizuki/windows/src/core/nr_renodx.cpp) iki geçişin geçmişini hemen geçersiz kılar. Hareket geri geldiğinde iki model çağrısıyla yeni bir çift başlar. Bellek uygunsa aynı görüntü kaynakları tekrar kullanılır. Güç, model, renk işlemleri, kare üretim çarpanı ve gecikme tercihleri değişmez.

## Bellek koşulları

Karar, güvenlik payları çıkarıldıktan sonra kalan bütçeyi ve Vulkan'ın bildirdiği gerçek görüntü tahsis boyutlarını kullanır. Uzatma yalnız Hızlı 2 Geçiş'in iki yuvalı ikinci önayarına uygulanır. Bütçe bilinmiyorsa, güncel değilse veya başka bir yöntem seçiliyse olağan 64 kayıt kuralı geçerlidir.

| Kaynak | Uzatma koşulu | Son kullanımdan itibaren kayıt sınırı |
|---|---|---:|
| İki geçişin dokuları | En az 128 MiB boş bütçe ve bir takım dokuya yetecek alan | 192 |
| İki geçişin dokuları | En az 512 MiB boş bütçe ve iki takım dokuya yetecek alan | 512 |
| Hareketsiz yoldaki yedi adet 1×1 yardımcı doku | En az 64 MiB boş bütçe ve yedisine yetecek alan | 1024 |

Sayaç her RenoDX komut kaydının başında ilerler. Örneğin 64 kayıp kareden sonra ilk geçerli kare 65. kayıttır. Eski kural bu noktada kaynakları bırakır. Yeni kural yeterli bütçeyle aynı dokuları 191 veya 511 kayıp kare sonrasında yeniden kullanabilir. Bunlar ekrana gelen kare sayıları veya sabit saniye değerleri değildir. Bütçe düşerse karar yeniden verilir. Kaynakların silinmesi için mevcut GPU tamamlanma denetimi korunur. Bu değişiklik yeni bir bekleme eklemez.

## Doğrulama

2128 × 1200 boyutunda RGBA8 renk ve RG16F hareket girdisiyle, doğrudan geri okuma yolunda gerçek RenoDX kayıt kodu ve taklit Vulkan sürücüsü kullanıldı. İlk geçerli hareket karesiyle başlatılan aşamada aşağıdaki döngüler 16 kez tekrarlandı. Her döngüde kesintiyi 128 geçerli kare izledi. İkinci sütunda varsayılan 64 kayıt kuralı, üçüncüde 1 GiB boş bütçe var. Sayım ilk hareketsiz karedeki yedi küçük yardımcı dokuyu içerir.

| Her döngüde kayıp hareket karesi | Eski doku oluşturma sayısı | Uzatmayla doku oluşturma sayısı |
|---:|---:|---:|
| 1 | 112 | 7 |
| 64 | 512 | 7 |
| 100 | 512 | 7 |

[Otomatik test](../../tests/lemmylevni2/lifetime217.py) bellek ve yaş için 19 sınır durumunu, bir bayt eksik bütçeyi, altı başka yöntem durumunu, kapatma ve bellek baskısını, geciken GPU tamamlanmasını ve her dönüşte iki taze model çağrısını doğrular. İlk yedi yardımcı doku hazırken 16 × (100 kayıp + 128 geçerli) kayıt boyunca yeni görüntü oluşturulmadı.

Ayrı bir yerel karşılaştırmada yalnız doku ömrü değişikliği 1 GiB boş bütçeyle etkinleştirildi. Black Flag ile aynı giriş boyutları ve biçimlerinde hazırlanan 65.536 sentetik karede 1.489 hareket eksikliği ve 102 açık sıfırlama isteği vardı. Vulkan görüntüsü oluşturma sayısı 33a9512 sürümündeki 1.673'ten 38'e indi. 66.331 model çağrısı, 706.403 hesaplama gönderimi ve Interleaved parametreleri için üretilen kayıt, 7c08ee4 referansıyla bayt bayt eşleşti. Bu veri komut sırasını doğrular, piksel karşılaştırması ayrı yapılır.

Bu testler nesne oluşturma sayısını ve kullanım ömrünü ölçer. Fiziksel kartta FPS, takılma veya gerçek VRAM kazancı ölçülmedi. Bellek elverdiğinde dokular daha uzun süre ayrılmış kalabilir.
