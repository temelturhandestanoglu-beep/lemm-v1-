# Işık ve malzeme sonrası biçim denetimi

Açık sentetik geliştirme tanısı. Bütün resimlerde X=T, amaç geometri ve renk koruması. Bu kümede kimlik işlevi iyi sonuç verir. Bu yüzden olumlu koruma sonucu, ışık etkisinin veya gerçek oyunun kabulü değildir.

* Eski P1, 10.080 kesit, eksik geçiş ve en kötü konum, kalınlık ve %10–90 genişlik. İki aktarım da ayrı ayrı geçmeli. Hedefte tanımlı olup çıktıda kaybolan geçiş, şerit, yön, konum veya kalınlık geçmez. Yeni kenar, bölünme ve tüm ölçülebilir hatalarda 0,1 piksel üzeri geçmez.
* Önceki sekiz hareketli aile aynı ölçekler ve pozlarda taranır. Geriye dönük eski sayımların yanında yönü ve sırayı koruyan dinamik eşleme uygulanır. Sekiz ailenin yeni kıvrım, renk, kontrast ve sekizde bir piksel hareket çeşitleri hazırlanır. Kimlikte kayıp, yeni kenar, ikiye ayrılma ve titreşim sıfır olmalıdır. Hedefte %10 veya %90 kesişimi olmayan ince çizgide orta geçiş ve kayıplar ayrı sayılır.
* Yatay, dikey ve çapraz yönde iki kutup, gri, koyu gri ve renkli basamak, toplam 18. Eski 36×36 konfigürasyonda önceki G32 pozitif ve negatif tepe değerleri ile karşılaştırma. Geniş bağlam için ek 96×96 konfigürasyonda 24 pikselden uzaktaki kendi platosunun RGB hatası çıkarılır. İki yanda, iki işarette ayrı tepe, p95, etkilenen alan, 0,001 üstü alan, eşdeğer genişlik, enerji ve karşı renk doğrultusu. Kırpma öncesi ve sonrası, FP32 ile sRGB8 ayrı. Konum ve geçişte 0,1 piksel sınırı.
* Renk paletleri ve 0,10→0,80 gri kontrolü. Yeni beyaz ve siyah sıfır. Gri kontrolde en yüksek mutlak hata ve kanal aralığı 0,001'i aşmamalı. Renkli örneklerde işaretli kroma, doygunluk ve parlaklık raporlanır. Fiziksel renkli ışık hedeflerinde bu kimlik ölçütü kullanılmaz.
* Farklı ve tek boyutlar, 16 tamsayı konumu, tam 4×4 dönemi ve 24 piksel çevreli karolar. FP32 iç hata p99 en çok 1e−5 ve tepe en çok 5e−5. sRGB8 ayrı raporlanır. Çerçeve sınırı ayrı. Sekizde bir piksel faz ve titreşim ayrı. Boş payda null. Eşit aile istatistiğinde tohum 2027 ile 4.000 örnek.

## Geniş alan için ek karar

İlk pilot sonrasında, son ağın gerektireceği çevre payı 31 piksel olarak bildirildi. Geçerli iç ölçümün sınırını ve her karonun çevresini 31 piksele çıkar. İki yanın uzak plato denetiminde 128×128, bant yarıçapında 32 piksel kullan. Eski 18 basamak ve bütün eşikler korunur. Bu değişiklikten sonra pilota ve C7'ye aynı düzen uygulanır.
