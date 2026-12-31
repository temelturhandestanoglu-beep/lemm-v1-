# Tam kare ve kesit ek sınamasının ön kaydı

A13 ve R15 için ana geometri ve yaş tanılarının yanında açık geliştirme deneyi. Eski tanılar, eşikleri ve sonuçları korunur. Öğrenme, model seçimi ve sınav yok.

* 160×128 görüntünün ortasındaki 78×78 bölge sekiz farklı dış renkle aynı kalır. Koyu, açık, soğuk, sıcak, kırmızı, yeşil, mavi ve sarı arka planlar aynı dokuyu çevreler. Gri 0,10→0,80 basamak ayrı denetimdir. Ayrıca field.stage ile üretilen sekiz geliştirme ailesinin 0, 10 ve 20 indisli kareleri dahil edilir.
* Tam karedeki 16×16 merkezi, her yönde 31 piksel pay içeren 78×78 kesitin merkeziyle karşılaştır. Adayı değiştirmeden her iki görüntüde özgün çıkarımı çalıştır. Ağırlık, kanal başına ham ve sınırlanmış fark, ortalama mutlak hata, p99, tepe ve sRGB8 kod farkını sakla. Girdi ve çıktı aktarımı ayrı FP32 ve eşit sRGB8. Her örnekte doğrusal p99 ≤ 1e−5 ve tepe ≤ 5e−5. Tek kötü örnek de sayılır.
* Ek tanı olarak kesiti o anda tam kareden hesaplanan tek katsayı ile çalıştır. Katsayı yalnız aynı karenin verisidir. Bu yol ilk başarısızlığı geçersiz kılmaz. Sekiz dış renk arasında merkez aynıyken gözlenen en yüksek tam kare değişimini ve salt kesit değişimini de sakla. Ölçüm, iki koşulun eşdeğerliğini sınar. Doğru ışık görünümünü veya çalıştırıcının gerçekten katsayı paylaştığını kanıtlamaz.
