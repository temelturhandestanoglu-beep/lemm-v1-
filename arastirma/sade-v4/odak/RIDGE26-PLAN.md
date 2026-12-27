# İlk açık yaş ve ayrıntı · ayrı 3,00 modelleri

İki saçak girdisinin önceki 16 koşulu artık geliştirme verisi. Base/warm_near/offset için V3'ün 1084 ince açık çizgi merkezinde beş adımın toplam hareket karesi 74613. Echo 122546. Tüm merkezlerin ilk adımı en ağır kaybı veriyor. Örnek (125,118) merkezinde temiz Echo rengi (150,135,109) iken ilk açık yaş (136,125,102), ikinci yaş temiz eşle aynı. Daha az değişim uğruna temiz eşteki kontrast düşürülemez.

İlk açılışta ölçülmeyen cevabı başka bir yüzeyden almak yerine eksik girdiyi merkezin kendi artımından hesaplamak mümkün. Açık çizginin çevresinde aynı renk bulunmasa bile ölçülen artım var. Yanlış yüzeye ait katsayının büyümesini engelleyen Tangent koşulu üç tasarımda ortak. Her biri tek bir bağımsız shader olarak çalıştırılır. Önceki sonuçlardan piksel seçimi yok.

- **Keel**. Düz çevrede sonlu artım ve Echo denetimi. Düz olmayan çevrede yalnız aynı merkezdeki güvenilir ikinci yuvayı kullanan Origin. İki ayrı varsayımın birlikte denetimi.
- **Ridge**. Düz olmayan yüzeyde de güvenilir merkez yoksa komşu aramadan yalnız merkez ölçümünü diğer girdiye taşı. Ek görüntü okuması yok. Düz yüzeyde komşu denetimini koru.
- **Spoke**. Düz olmayan yüzeyde de aynı merkez cevabıyla ölçüm uyumu olan eşlere izin ver. Karşı örneğin kaynak rengi tam aynı olmalı. Düz çevrede mevcut yakın renk koşulu. Karşı örnek kabul edilmezse merkezin kendi artımıyla devam et.

Ölçümler aynı 8+12+16 kümede. İlk iki yaş, son üç yaş, V3 sabitken yeni renk adımları, kenar ve en yüksek yama kaybı. Kontrol eşinde ayrıntı korunmalı. Sonraki ayrılmış sınavda yalnız önceden seçilmiş tek aday kullanılacak.
