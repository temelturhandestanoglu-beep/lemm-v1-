# G2-S çevrimdışı Vulkan maliyet deneyi

Ön ölçüm s8-391, 1920×1080, doğrusal RGB, tohum 2027. Üç FP32 karede ikinci ve üçüncü kare model süresi 6018,49 ve 6652,67 ms, toplam 6199,19 ve 6863,41 ms. Mesa llvmpipe, LP_NUM_THREADS=2, eşzamanlı CPU yükü. GPU hesap yolu yazılımda pahalı. Bu süreler oyun veya donanım hızı değildir.

Aynı girdide iki tek değişkenli hipotez sınanacak. 64 satır tam çözünürlükte yalnız çarpımı FP16 yapmanın işlem süresini azaltması bekleniyor. Ayrı FP32 denemesinde şerit yüksekliğini 128'e çıkarmanın bariyer ve yinelenen sınır maliyetini azaltması, ayırmayı büyütmesi bekleniyor. Aynı hassasiyette 17 ve 64 satır denetimi bit düzeyinde eşit kalmalı. Üç koşul aynı yükleme ve okuma yöntemi, 1920×1080 ve 2560×1440, LP_NUM_THREADS=1 ve düşük CPU önceliği ile çalışır. Her koşulda bir ilk ısınma ve iki ölçüm. Yazılım üzerinde bu kısalıkta yüzdeliklerden oynanabilirlik veya hız üstünlüğü çıkarılmayacak. Cihaz zamanları ve ana işlemci ayrı. Görsel aday veya hassasiyet kuralı değişmeyecek.

## G2-F maliyet hipotezi

İlk 41 katsayılı rastgele tanı ağı 640×360 görüntüde, ayrı son bileşim aşamasında ısınmadan sonraki üç karede 4,05–14,51 ms harcadı. Aynı merkez rengi ve öğrenilmiş deltayı tek shader'da toplamanın tam çözünürlüklü düzeltme tamponunu ve ikinci dispatch'i kaldırması bekleniyor. Bu deney yalnız G2-F için, düzeltme ve sonucun tanıda ayrı yazıldığı birleştirilmiş ve normal çıktılar aynı sayısal sınırlarda kalacak. Aday etkinleştirilmeden önce etkin olmayan ve birleştirilmiş yol aynı dosyada karşılaştırılacak. Üç G2-S karşılaştırmasına 64 satır FP32'de yalnız aşama birleşimi eklenir. Süreler kısa yazılım denemesi olarak kalır.
