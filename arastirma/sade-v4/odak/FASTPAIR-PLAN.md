# 24. seri ön tanısı · Plum ton hesabını paylaşmak

Başlangıç [23. serinin](ORCHARD-PLAN.md) değişmeyen Plum kaynağı. Yalnız bir yerel deneme kopyası üretilecek. Bunun görevi aynı işlemi daha az tekrarla yazmanın sonucunu ölçmek. Yeni aday, yeni katsayı veya yeni veri yok. V3 çalıştırılmayacak. Bu tanı için 24. seri sınav girdileri kullanılmayacak.

## Önceki ve yeni yol

Plum önce asıl tonu hesaplıyor. Boşluk b pozitifse temel onarımı uygulayıp taşınmış tonu da hesaplıyor. Sıfır boşlukta ikinci ton zaten yok. Açılma ağırlığı n sıfırken geçerli geçmişin hareket düzeltmesi hâlâ gerekebilir.

- Giriş rengine bağlı ortak terimleri bir kez hesapla. İki kopyadaki on altı parlaklık katsayısı ve iki renk eğrisinin altışar eğimini aynı sırayla kullan. İşlem sırasını, `precise` korumasını, temel onarım ve son kırpmayı koru.
- Tonu bir kez yazıp en fazla iki kez çalışan döngüden çağır. b = 0 iken yalnız asıl ton. b = 1 iken yalnız taşınmış ton. Tam boşlukta sonuç doğrudan kırpılmış istek olduğundan asıl ton ve iki tonun farkı gerekmiyor.
- 0 < b < 1 iken iki ton gerekir. Onarılan P ve Q bitleri başlangıçtaki kırpılmış değerlerin bitleriyle aynıysa ilk tonu yeniden kullan. Aynı tonda da istek kutusu ve renk karışımı korunur. Geçerli geçmişi, duvar işlemine ait koşulları ve güç ayarını değiştirme.

## Denetimler

1. [Orchard'ın 13 bankasını](evidence/parity_orchard.json) aynı sırada ve SHA-256 ile doğrula. İki fazı, 3,00 gücü ve grup içi varsayımı koru. Vulkan 1.3 için özgün ve deneme `v4_picture` çekirdeklerini derle. Özgün temiz kaynak, çekirdek ve SPIR-V özetlerini önceki kayıtla karşılaştır.
2. Vulkan çıktısını Vulkan çıktısıyla FP32 bitleri üzerinden karşılaştır. İşaretli sıfırlar dâhil her farkı say. Ham tepe, 0,0001 kod aşımı, FP16 ve son RGB8 farklılıklarını da kaydet. Bir bit farkı bile bit eşliği için başarısızlık. Başarısız sonuçları koru.
3. Yalnız gözlem için iki ek kopyada çalışılan ton gövdesi sayısını döndür. Sıfır, kısmi ve tam boşluğu, n=0 durumunu, geçerli geçmişe bağlı hareket yolunu ve yeniden kullanılan tonları ayır. Bu kopyalar maliyet veya kalite kıyasına girmeyecek.
4. İki tam kaynağı shaderc ile olağan ve performans derlemesinde denetle. Statik matematik, dal, erişim ve bariyer sayılarıyla döngü tekrarlarını ayrı raporla. Döngüde gövdenin bir defa yazılması her merkezde bir defa çalıştığını göstermez. Yerel yazılımsal Vulkan çalışması gerçek oyun, donanım süresi, dal ayrışması veya GPU hızı sonucu vermez.
