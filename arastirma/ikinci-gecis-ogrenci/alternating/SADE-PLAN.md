# Sade ve yüzey yaşı deneyi için ön karar

22 Aralık 2026. [Claude'un sabit Sade sürümü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/41f5f01395b56c863d442646bf54c48f5689cfde/arastirma/claude-ogrenilmis-gecis/model/sade.py). Dosya SHA-256 değeri `cfc2b2ba67e9e72fd5b3d8e6a5037b8e8d4bf362a2d14a9ffe24316ef6f6de78`. Kural ve aday bu çalışmada yeniden ayarlanmaz. Otomatik maske açık, Silver. İki referansın tohumları t+1009 ve t+2027. Çapraz hata kod² olarak saklanır. Mevcut ağ geçmişi, sayaç ve hareketle hizalama aynen korunur. Ayrı kontroller kendi doğal geçmişlerini üretir.

## Hipotezi ayırma

- Yalnız eğitim kaynakları 0–7. 256×256 hareketli diziler ilk on kareyle aynı başlar. Onuncu görüntü, hareket sıfır olacak şekilde 11 kare daha gösterilir. 3–9'da açılıp 12 yaş boyunca aynı albedo ve ışıkta görünür kalan arka plan noktaları izlenir. Piksel kümesi 12 yaşta sabittir. Aydınlatma değişimi açılma sayılmaz. Bu uzun kuyruğun hareketli oyun karşılığı sınırlıdır.
- Ayrı bir kontrol her eğitim dokusunu 128×128 üzerinde iki fazda ölçer. Sabit nesne t=3 veya t=4'te kaldırılır. Kamera ve açılan arka plan sabittir. Böylece aynı yüzeyin her yaşında hem taze A hem taze B ölçümü vardır. Bu kontrol yarı hız varsayımını hareket ve dolgu etkilerinden ayırır.
- Her taze katkı için Gerçek 2'de aynı yaştaki hedeften fark ile aynı sayıda yeni yüzey gözlemi yapmış hedefe uzaklık karşılaştırılır. Ek olarak ilk kareyi dışarıda bırakıp yaş 4–12'ye bakılır. Her iki koşuda da x gören A en doğrudan kontroldür. B'yi ayrıca 0,1,3,5,… zamanlarında normal iki geçişi arka arkaya çalıştıran, aynı sayacı kullanan ayrı akışla karşılaştırırız. Bu kol kendi P1'ini alır, dolguya ihtiyaç duymaz. Hiçbir çalışma kolu diğerinin geçmişini almaz.
- Oran sıfıra yakın piksel farklarına tek tek bölünmez. Her sahne, yaş, geçiş ve rol için gerçek/sıralı yönlü kazanç `Σ(M·(R1+R2)/2) / Σ(M·M)`. Enerji oranı ayrıca `sqrt(Σ(R1·R2)/Σ(M·M))` olarak hesaplanır. İşaretli kanal sapması, iki hakemli fark ve sahneler arası yayılım ayrı verilir. Rol, ölçümün o karede taze veya diğer yuvadan taşınmış olduğunu gösterir. Doldurulmuş katkı da taşınan gruptadır.

## Yaşa bağlı düzeltme için karar

Hareketli eğitim dizilerinde sırayla bir kaynak dışarıda bırakılır. Her seferinde kalan yedi kaynaktan taze ve taşınan için yaş başına ortak RGB kazancı en küçük karelerle hesaplanır. Karşılaştırmalar birim kazanç ve aynı yedi kaynaktan yaşsız iki sabit kazançtır. Her katsayı yalnız kendi katkısına uygulanır. Sade'nin 0,6 terimi sabit tutulur. Ekran ve renk sınamasında son toplam kırpılır.

Yaşın genellenebilir sayılması için **her iki rolde** yaşa bağlı kuralın katkı hatası hem birim hem sabit kazançtan en az 6/8 dışarıda bırakılmış kaynakta daha düşük olmalı. Ayrıca toplam ekran hatası her iki kontrolden düşük, toplam renk ve aynı yüzeyin üç karelik titreme hatası Sade'yi aşmamalı. Bunlar bu çalışma için önceden seçilen pratik kontrollerdir, istatistiksel anlamlılık testi değildir. Başarısızlık halinde katsayı üretilip sınava taşınmaz. Koşul sağlanırsa eğriler sekiz eğitim kaynağında sabitlenir ve sınav bir kez açılır.

## Ayrı sınav

Sade ve dört sabit kontrol, 10 yerel ve 8 ortak dizide önceki protokolle bir kez puanlanır. Ek olarak nesnesiz üç tekrar ve 27 numaralı dizi incelenir. Ortak kaynaklar ve yerel sınav görüntüleri yaş, katsayı veya yöntem seçimine katılmaz. Önceki çalışmanın referans ve kontrol çıktıları kullanılır. Ürün, menü, sürümler ve Claude'un dalı değişmez.
