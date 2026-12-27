# Sabit duvarda etkideki değişimi ve dalgalanmayı ayırma

Her ağ, güç ve yöntem için birbirinin aynı iki gerçek çıktı arandı. Sekiz karede de hiç örtülmeyen 80.080 konum seçildi. Her konumda girişin değişmediği doğrulandı. Hareketli nesneye yakın ama hiç örtülmeyen bölgeler de örneklemde. Bu, siyah doku, cilt veya bütün oyun hakkında hüküm vermez.

RGB8 düzeyinde işaretli etki E(t) = görüntü(t) − giriş(t). Önce her pikselin sekiz karedeki ortalama etki vektörü M bulunur. Sabit bileşen M'nin RMS düzeyi, zamansal bileşen E(t) − M'nin RMS düzeyidir. Bu iki düzeyin kareleri toplamı toplam etkinin karesine eşittir. Görüntü üzerinde herhangi bir filtre veya düzeltme uygulanmaz. Bu ölçüm, [ardışık farkların](../TABLO-41.md) yerine geçmez. İki karenin sırasını değiştirmek yeni ölçümde sonucu değiştirmez, ardışık farkları değiştirebilir.

Aşağıdaki değerler aynı model ve güçteki V3'e göre yüzde değişimdir. Chime, Aralık ve Spar'ın her biri kendi gücünde ölçüldü. Son iki sütun aynı yönteme alıcıda geçmiş düzeltmesi eklendiğindeki değişimi gösterir. Sabit bileşenin artması da tek başına kalite artışı anlamına gelmez.

| Model ve güç | İlk yöntem | Sabit etki | Zamansal | Onarımla sabit etki | Onarımla zamansal |
|---|---|---:|---:|---:|---:|
| [Small 1,00](small-1.json) | Chime | +4,12 | +12,31 | −5,23 | −2,43 |
| [Silver 1,00](silver-1.json) | Chime | −4,46 | +17,36 | −7,17 | +9,06 |
| [Small 2,00](small-2.json) | Aralık | +2,05 | +21,08 | −8,03 | +0,94 |
| [Silver 2,00](silver-2.json) | Aralık | +0,20 | +17,71 | −2,75 | +15,33 |
| [Small 3,00](small-3.json) | Spar | −28,60 | −22,24 | −31,62 | −28,29 |
| [Silver 3,00](silver-3.json) | Spar | −24,04 | −5,64 | −26,72 | −12,17 |

3,00'da daha az dalgalanma, aynı zamanda daha az sabit etkiyle birlikte geliyor. Üstelik aynı alıcı onarımının 3,00 ve 2,00 çıkışları karşılaştırıldığında sabit bileşen Small'da 1,31762 ve 1,40754, Silver'da 3,27196 ve 3,50538 kod. V3'te sıralama tersidir. 3,00 ve 2,00 ayrı algoritmalardır. Bu gözlem ara güçlerdeki tepki eğrisini belirlemez.

Sabit renk bileşeni R−G ve B−G karşıtlıklarıyla ölçüldü. Parlaklık için RGB kodu uzayında 0,2126 / 0,7152 / 0,0722 katsayıları kullanıldı. Bunlar fiziksel ışık enerjisi veya NVIDIA hedefi değildir. Onarımlı 3,00'da sabit renk etkisi Small'da %24,15, Silver'da %21,04 azaldı. Parlaklık etkisi ise Small'da %1,16 arttı, Silver'da %35,19 azaldı. Tüm kanalları ortak bir katsayıyla büyütmek bu gözlemlerle desteklenmiyor.

Yeni öneri, ölçüldüğü fazda ağ artımını değiştirmeden bırakıp eksik fazın renk ve parlaklık tahminlerini ayrı sınamaktır. Aynı yüzeyde hareket güveni yüksekken düşük zaman değişiminin sürekli bir kazanç kesintisine dönüşmemesi gerekir. Bu hipotez henüz kabul edilmiş aday değildir.
