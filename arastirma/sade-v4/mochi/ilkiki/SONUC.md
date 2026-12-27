# Sade V3 · Açığa çıkan yüzeyin ilk iki karesi

27 Aralık 2026 · [Deney dalı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/work/lemmylevni-2.1.19-sade-ilk-iki/arastirma/sade-v4/mochi/ilkiki) · [Yöntem ve tekrar adımları](README.md)

**V3'ün üç gücü de korundu.** Öncelik Silver Optimized Quality 2.00. Ölçülen ağlar standart Silver ve Small. Deneysel onarım kurulum paketinde veya oyun kodunda etkinleştirilmedi.

## Deney

İz, bir nesne çekildikten sonra açılan yüzeyin ilk iki görünür karesinde ölçüldü. Bir sahnenin başındaki ilk iki kare anlamına gelmiyor. Her sahne aynı zamanda nesnesiz çalıştırıldı. Ölçümde hareketli görüntünün arkasındaki duvar ile nesnesiz duvarın o anki ağ çıktısı karşılaştırıldı. Yöntem bu ikinci görüntüyü kullanmıyor.

Mochi'nin 2.1.19 arşivindeki **CC_SMALL_FP8** ve **CC_SILVER_AARDWOLD** ağırlıkları, V3'ün iki orijinal SPIR-V dosyası ve özel CPU Vulkan sürücüsü kullanıldı. Yürütülen katmanlar, ağ çağrıları, geçmiş okumaları ve derinlik yolu denetlendi. Onarım, kaydedilmiş gerçek V3 RGB8 çıktısına NumPy ile uygulandı. Ağa geri beslenmedi. Bu çalışma bir GPU shader entegrasyonu, oyun testi veya NVIDIA görüntü karşılaştırması içermiyor.

İki deney aynı 320 × 320 geometride, her karede 8 piksel kayan 24 piksel genişliğinde bir şerit kullanıyor. Her blok sekiz kare. İlk karede iki, sonraki yedi karede birer ağ çağrısı var. Her ağ ve güçte ilk iki yaşın toplamı 27.976, ilk altı yaşın toplamı 58.104 piksel-kare. Komşu örnekler ve kareler birbirinden bağımsız değil. Tekrarlardan biri tutarlılığı sınamak için kullanılıyor.

## İlk sahne · Geliştirme

[Koşu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52131778678) · [Tüm sonuçlar](evidence/warm-1.csv) · [Kayıt kimlikleri](evidence/warm-1.json)

Turuncu şerit desenli koyu duvarı açıyor. İki ağda 14'er blok ikişer kez çalıştı. 504 gerçek ağ çağrısı yapıldı. İki süreçte RGBA ve derinlik kayıtları aynıydı. Önceki laboratuvarın 12 Small ve 9 Silver çıktısının dosya özetleri de eşleşti.

**Tabloları okurken** aynı güçteki V3 baz alınır. Eksi işareti hatanın azaldığını gösterir. Nesne yönü ve ters yön, renk farkının iki zıt bileşenidir. RGB hatası kanal başına ortalama mutlak uzaklıktır. Hale sayısı eşiği aşan merkezleri, daha iyi ve kötü sütunu hatası azalan ve artan piksel-kareleri gösterir. Son sütun ikinci kareden üçüncüye geçişte nesnesiz görüntüye göre artık değişimidir. Sonuçlar `guard_flat` adayı içindir.

| Ağ | Güç | Nesne yönü | Ters yön | RGB hatası | Hale | Yeni hale | Daha iyi / kötü | 2 → 3 RMS |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Small | 1.00 | aynı | aynı | aynı | 3 → 3 | 0 | 0 / 0 | aynı |
| Small | 2.00 | −%26,17 | −%7,49 | −%5,86 | 289 → 196 | 0 | 7249 / 832 | −%4,98 |
| Small | 3.00 | −%27,50 | −%5,03 | −%4,42 | 273 → 157 | 0 | 6892 / 1094 | −%6,34 |
| Silver | 1.00 | aynı | aynı | aynı | 4747 → 4747 | 0 | 0 / 0 | aynı |
| Silver | 2.00 | −%4,57 | aynı | −%2,60 | 10366 → 10354 | 0 | 6309 / 0 | −%3,55 |
| Silver | 3.00 | −%4,49 | aynı | −%2,43 | 10952 → 10944 | 0 | 6317 / 1 | −%3,67 |

### Özellikle 2.00

- **Small** tarafında nesne yönü 0,6440 → 0,4755, ters iz 0,4700 → 0,4348, ortalama RGB hatası 1,3051 → 1,2287. İlk kare ile ikinci kare arasındaki değişim %2,14 azaldı. En kötü pikselin mutlak RGB hata toplamı 12 olarak kaldı. Aynı anda açılan komşularda 31, farklı zamanda açılanlarda 86 ek RGB kenar zayıfladı. Yeni silinen veya ters dönen RGB kenarı bulunmadı. Bir yeni renk kenarı ölçüldü.
- **Silver** tarafında nesne yönü 3,8135 → 3,6392, ters iz 0,00744 olarak sabit, ortalama RGB hatası 2,8893 → 2,8141. İlk kare ile ikinci kare arasındaki değişim %3,41 azaldı. En kötü pikselin mutlak RGB hata toplamı 26 → 25. İki komşuluk grubunda sırasıyla 29 ve 42 ek RGB kenar zayıfladı. Yeni silinen veya ters dönen RGB kenarı bulunmadı. İki yeni renk kenarı ölçüldü.
- İki ağda da zamansal renk sıçraması ölçütünde yeni olay yok. Kenarlardaki küçük renk değişikliklerini ayrıca izlemek gerekiyor. Ayrıca Small'da 2 → 3 geçişi ortalamada iyileşse de 10.760 geçişin 1.349'unda fark büyüdü.
- Geçmişten kalma izle nesnenin yakındaki ağ çıktısını değiştirmesi birbirine karışabilir. Aynı uzaklıktaki hiç kapanmamış ön bölgeyle eşleştirilebilen dar alt kümede, ilk iki yaştaki arka bölge mutlak RGB hata toplamı Small'da 26.839 → 25.472, Silver'da 42.565 → 42.565. Bu nedenle tablodaki yönlü iz azalışı, oyundaki ghosting'in aynı oranda azaldığını kanıtlamıyor.

### Elenenler ve yan etkiler

- **local2** Small 2.00'da nesne yönünü %30,49 azaltırken ters izi %31,37 artırdı. Silver 2.00'da aynı değerler %15,17 azalış ve %39,27 artış. Bu yüzden yalnız yönlü iz düşüşüne göre seçilmedi.
- **depth2** iki farklı gerçek derinlik kaydı gerektiren bir teşhis yöntemi. Small 2.00'da 48, Silver 2.00'da 470 yeni hale merkezi oluşturdu. Tek ağ maliyetiyle yapılabileceği gösterilmedi.
- **same_surface** Small 2.00'da yalnız 34 noktayı değiştirdi. **donors** aynı dokuyu aradı fakat Silver 2.00'da 11 yeni ters RGB kenarı üretti.
- **region** ilk olarak Small'da geliştirildi. Silver puanlamasından [önce kaydedilen](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/b007e7b568892d68b227161b28bea71cd94ab729) sürüm Small 2.00'da nesne yönünü %30,32 düşürdü. Silver 2.00'da ters iz 0,00744 → 0,02924 ve yeni hale sayısı 96 oldu. **region_pair** ilk sahnede iki ağda da yeni haleler ekledi.
- **guard** ve **guard_flat** iki ağın ilk sahne sonuçları görüldükten sonra tasarlandı. İlk sahne için bağımsız sınama sayılmaz. İkinci aday ek olarak ham görüntü ve V3'te birlikte düz kalan renk kanallarını korur. Bir kanalda en fazla bir RGB8 kodu değiştirir. Bu koruma 3.00’da Small'da bir renk kenarının, Silver'da bir RGB ve bir renk kenarının yön değiştirmesini önleyemedi. Silver 3.00'ın altı yaşta renk hatası RMS değeri %0,11 arttı.
- **1.00** için bu iki son aday ilk sahnede hiçbir pikseli değiştirmedi. Bu bir iyileşme sayılmadı.

## İkinci sahne · Kural sabitlendikten sonra

[Koşu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52136080408) · [Tüm sonuçlar](evidence/cool-2.csv) · [Yüzey dökümü](evidence/materials.csv) · [Kayıt kimlikleri](evidence/cool-2.json)

[Onarım ve sahne tanımı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/ce2a696b3c3188acb86d02e34ad60fe83898603d) çalıştırılmadan önce sabitlendi. Bu kez şerit mavi. Aynı hareket sırasında düz koyu duvar, ince desen ve dama deseni açılıyor. İki sahne aynı hız ve hareket yönünü kullandığı için bu test yalnızca renk ve doku değişimine ilişkin ek kanıt sağlar.

| Ağ | Güç | Nesne yönü | Ters yön | RGB hatası | Hale | Yeni hale | Daha iyi / kötü | 2 → 3 RMS |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Small | 1.00 | aynı | aynı | aynı | 7763 → 7763 | 0 | 0 / 0 | aynı |
| Small | 2.00 | aynı | aynı | aynı | 10149 → 10149 | 0 | 0 / 0 | aynı |
| Small | 3.00 | aynı | aynı | aynı | 10910 → 10910 | 0 | 0 / 0 | aynı |
| Silver | 1.00 | aynı | aynı | aynı | 3739 → 3739 | 0 | 0 / 0 | aynı |
| Silver | 2.00 | −%13,79 | +%0,33 | −%5,46 | 8786 → 8554 | 0 | 11488 / 0 | −%8,62 |
| Silver | 3.00 | −%13,94 | +%0,73 | −%5,30 | 9416 → 9201 | 0 | 12983 / 0 | −%4,70 |

Bu koşuda iki ağ, üç güç, nesneli ve nesnesiz görüntüler için toplam 216 gerçek ağ çağrısı yapıldı. Ham kayıtlar iki bağımsız süreçte eşleşti. İki ana koşunun toplamı 720 ağ çağrısı, 640 kare ve 560 geçmiş okumasıdır. Ek tekrarlar bu toplama dahil edilmedi.

### Silver 2.00 için bulgular

| Yüzey | Nesne yönü | Ters yön | Hale merkezleri | Hatası azalan piksel-kare |
|---|---:|---:|---:|---:|
| Düz koyu | 0,00405 → 0,00405 | 1,2315 → 1,2315 | 0 → 0 | 0 |
| İnce desen | 4,2372 → 3,6762 | 0,00013 → 0,00027 | 4150 → 3967 | 6247 |
| Dama | 3,2809 → 2,8023 | 0,00168 → 0,00555 | 4564 → 4518 | 5241 |

Yüzeyleri ayırırken iki malzemenin sınırını kesen 3 × 3 pencereler çıkarıldı. Bu yüzden hale sayılarının toplamı ana tablodan biraz düşüktür.

**En önemli açık düz koyu yüzey.** Buradaki ters iz aynı kaldı. İyileşme desenli yüzeylerden geldi. İlk iki karede mutlak RGB hatası artan piksel bulunmamasına rağmen komşu piksellerin birbirine göre yönü bozulabildi. Aynı anda açılan komşularda 3 yeni RGB ve 17 yeni renk yönü değişimi oldu. Farklı yaşların sınırında 14 yeni renk yönü değişimi daha görüldü. 2 → 3 geçişindeki ortalama hata düşerken 912 noktada artış oluştu. Bu durum tek bir ortalama puana göre karar vermeyi riskli kılıyor.

Small'da üç güçte de iki aday aynı görüntüyü verdi. 2.00'da yeterli büyüklükteki 28 bağlı bölgenin 24'ünde renk sapması ve yeterli çoğunluk eşiği, 4'ünde kanal yönü veya büyüklüğü koşulu düzeltmeyi durdurdu. Bu sahne için eşikler değiştirilmedi.

## Silver 2.00 · Derinlik olmadığında

[Derinliksiz deney](evidence/motion.csv) · [Ek kanal kontrolleri](evidence/channels.csv) · [Diğer yöntemler](evidence/alternatives.csv)

Hareket vektörleri kullanılarak, düzelticiye hiçbir derinlik bilgisi verilmeden iki sahne de yeniden puanlandı. Standart Silver 2.00'da bu deney `guard_flat` ile aynı görüntüyü verdi. Aynı kayıtların yalnız onarıma giren hareket vektörleri iki kare sıfırlandığında ilk sahnede hiçbir onarım yapılmadı. İkinci sahnede yönlü iz 2,5746 → 2,4067 ile sınırlı kaldı. Bu koşul ağa verilen karelerin veya ağ geçmişinin kesintiye tepkisini temsil etmiyor.

İkinci test görüldükten sonra yalnız standart Silver 2.00 için dört ayrı kanal koruması daha denendi. Bunlar bağımsız doğrulama sonuçları sayılmadı.

| Deneme | İlk sahne, yönlü iz | İkinci sahne, yönlü iz | İkinci sahne, sınırdaki yeni renk yönü değişimi |
|---|---:|---:|---:|
| V3 | 3,8135 | 2,5746 | 0 |
| Hareket tabanlı onarım | 3,6392 | 2,2196 | 14 |
| 1 · Ham kenara ters sapmayı sınırlama | 3,7574 | 2,2934 | 7 |
| 2 · V3'te düz kalan kanalı da koruma | 3,8135 | 2,3256 | 5 |
| 3 · Ham kenardan uzaklaşmaya izin vermeme | 3,8134 | 2,5745 | 0 |
| 4 · Zayıflamayı da engelleme | 3,8135 | 2,5746 | 0 |

İkinci kural ince desendeki 3 yeni RGB ters dönüşünü giderdi. İkinci sahnenin nesne yönündeki izini %9,67 azaltmasına karşın ters iz %0,32 arttı. Üçüncü korumada değişim yalnız 8 ve 2 piksel-kareye düştü. Dördüncüde hiç uygulama kalmadı. Bütün korumaları sıkılaştırmak tek başına yeterli olmadı.

## Silver Optimized için karar

Ana hedef **Silver Optimized Quality 2.00**. Standart Silver sonuçları araştırma için kullanılır. [Model seçimi](../../../../third_party/mochizuki/windows/src/core/nr_runtime.cpp) ve [laboratuvar](../../real/trained.cpp) farklı yürütme yollarına sahip. Kullanılan CPU Vulkan ortamı RDNA4 ve ACO çalıştırmıyor. Gerçek Optimized görüntü sonucu, RX 9070 XT kare süresi, FPS, gecikme ve NVIDIA'ya yakınlık bilinmiyor.

Bundan sonraki karar için en değerli ölçüm, gerçek Optimized Quality çıktısında derinlik olmadan, hareket vektörü varken ve kesildiğinde aynı sahnenin eşleştirilmiş kareleridir. Özellikle düz koyu yüzeyde ters iz ve ince desende komşu renk yönü ayrı izlenmeli. Şimdiki bulgular V3'ü değiştirmeyi desteklemiyor.
