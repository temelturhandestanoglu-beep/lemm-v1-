# Sade V4 · Eksen

**Kullanımda V3 kalıyor.** Shield, ince çizgi testinde 192 koşulun tamamında ortalama renk değişimini V3’ün altına indirdi. Buna rağmen tekil renk sıçramaları ve koyu renk hataları kaldı. Araştırma 3.00 üzerinde yapıldı. V3 yalnız karşılaştırmada kullanıldı.

## Birbirinden farklı iki hata

**Çizgi geçerken** en büyük etki komşunun güncel renginden geliyor. **Çizgi çekildikten sonra** yalıtılmış merkezdeki kalıntı komşunun ilk geçiş katkısıyla taşınıyor. İlk boş kare A aşamasına denk geldiğinde iki kare, B aşamasına denk geldiğinde bir kare sürdü. Bu süre yalnız iki vekil modelle yapılan kontrollü CPU deneyine ait.

Dört komşu ortalamasını aynı karenin boş duvarından sırayla aldık. N ilk aşama düzeltmesinin, M giriş renginin komşu ortalamasıdır. Yalnız N değişirken dikey adım 0,5148, yalnız M değişirken 1,0469, ikisi değişirken 1,1499 kod oldu. Etkiler birbirine bağlı. İki RMS değeri toplanamaz.

## Hareketli çizgide 192 koşul

İnce çizgi gözlenen pikselin üzerinden geçmiyor. Aynı parlaklıktaki iki çizginin renkleri farklı. Normal akışta ara görüntü ve geçmiş doğal tepki veriyor. Yalıtılmış ölçümde çizginin yolu dışındaki girdiler boş duvardaki değerlerinde tutuluyor.

Ölçü, R−G ve B−G renk farklarının kareler arasındaki değişiminin RMS değeridir. Önce her koşulun RMS değeri alınır, sonra bunların ortalaması hesaplanır. Birim 8 bit renk kodu. Daha düşük değer daha az değişim demek. Dikeyde 32, yatayda 128, çaprazda 32 normal koşul var. Aynı koşullar yalıtılmış akışta tekrarlandı.

| Yöntem | Dikey iç | Dikey kenar | Yatay iç | Yatay kenar | Çapraz iç | Çapraz kenar | Kötü koşul | Yeni adım | Boşta yeni |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 3,3602 | 3,3166 | 2,0714 | 2,0482 | 3,6251 | 3,5367 | 0 | 0 | 0 |
| Glide | 3,1458 | 3,2590 | 2,0582 | 2,0040 | 3,7726 | 3,8611 | 104 | 880 | 824 |
| Direct | 3,8041 | 3,7742 | 2,3097 | 2,1914 | 4,0469 | 4,0540 | 154 | 256 | 524 |
| FlatCap | 3,1054 | 3,1050 | 1,7723 | 1,7345 | 3,4610 | 3,5072 | 22 | 230 | 340 |
| Reserve | 2,9729 | 2,9741 | 1,5974 | 1,6411 | 3,3256 | 3,3351 | 4 | 196 | 282 |
| Prism | 2,8930 | 2,8949 | 1,5333 | 1,5088 | 3,2315 | 3,2402 | 0 | 196 | 260 |
| Shield | 2,8930 | 2,8949 | 1,5333 | 1,5088 | 3,2315 | 3,2402 | 0 | 196 | 260 |

**Tekil adımlar** çok sayıda düşük hatalı geçişin arasında kaybolabiliyor. V3’ün iki renk ekseninde de sabit kaldığı bir anda adayın eksenlerden en az birinde bir kodu aşması yeni adım sayılıyor. Renk deneyinin toplam 18.432 geçişi var. İki çizgi rengini ayrı ayrı çizgisiz yüzeyle karşılaştıran boş yüzey deneyinde 36.864 geçiş var. Bir kod sınırı, gözle algılama eşiği olarak yorumlanamaz.

| Yöntem | Renk kötü /192 | Yeni /18.432 | Boş kötü /192 | Yeni /36.864 | Yalıtılmış renk | Yalıtılmış boş |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 0 |
| Glide | 104 | 880 | 118 | 824 | 2972 | 4108 |
| Direct | 154 | 256 | 170 | 524 | 0 | 0 |
| FlatCap | 22 | 230 | 16 | 340 | 0 | 0 |
| Reserve | 4 | 196 | 8 | 282 | 0 | 0 |
| Prism | 0 | 196 | 0 | 260 | 0 | 0 |
| Shield | 0 | 196 | 0 | 260 | 0 | 0 |

Glide’dan Shield’a yeni adım sayısı 880’den 196’ya indi. Dikeyde 62, yatayda 98, çaprazda 36 kaldı. Çizgisiz yüzey karşılaştırmasında 824’ten 260’a indi. Yalıtılmış ölçümlerin ikisinde de Shield sıfır verdi. İnce çizginin ağın önceki aşamalarını etkilediği normal akışta risk sürüyor.

## Parlak bölgede gözden kaçan renk yolu

Koyu merkezde komşu renk katkısını kaldırmak yeterli görünüyordu. Merkez parlaklığını 12’den 230 koda çıkarınca 28 kod eşiğinin üzerinde kenar koruması da komşunun rengine tepki verdi. Önceki katsayı, en büyük RGB kanal farkını kullanıyordu.

- LightEqual ve LightReserve aynı kontrolü ortalama parlaklık farkına taşıdı.
- Prism koyu, az doygun merkezlerde düzeltmenin renk bileşenini sınırlandırdı.
- Shield, Prism ile aynı renk kuralını korudu. Dört komşunun merkezle mutlak parlaklık farklarından ikinci en küçüğünü kullandı. İki komşu merkezle eşleştiğinde kalan ikisi kenar düzeltmesini değiştiremiyor.

| Yöntem | Renk /14.016 | Boş /28.032 | Düz üç /3.460 | Doku 8 /14.016 | Doku 16 /10.456 | Doku 32 /5.750 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 0 |
| Glide | 6230 | 20764 | 1176 | 6609 | 4655 | 2022 |
| Equal | 4380 | 18169 | 914 | 5664 | 3720 | 1358 |
| Reserve | 4369 | 18099 | 904 | 5534 | 3592 | 1278 |
| LightEqual | 0 | 10606 | 62 | 3420 | 2038 | 420 |
| LightReserve | 0 | 10550 | 62 | 3352 | 1970 | 372 |
| Prism | 0 | 10602 | 62 | 3336 | 1954 | 370 |
| Shield | 0 | 0 | 62 | 0 | 10 | 1018 |

İlk iki sütun düz paneldeki tüm renk değişimlerini sayar. Son dört sütun, V3’ün sabit kaldığı örneklerde bir kodu aşan yeni renk değişimlerini sayar. Doku sayıları çevredeki parlaklık değişiminin genliğidir. “Düz üç” sütununda komşulardan üçü aynı anda değişir. Diğer üç sütunda iki komşu değişir.

Shield düz duvarda tek veya iki komşu değiştiğinde 14.016 renk takasında ve 28.032 boş yüzey karşılaştırmasında merkezi korudu. Ancak üç komşu etkilenince 62 yeni hata oluştu. Doku genliği 32 koda çıktığında iki komşu için 5.750 sabit örneğin 1.018’inde bir kod aşıldı. Aynı koşulda Prism 370 hata verdi. Bu yüzden iki komşudan destek almak, doku sertleştikçe her durumda avantaj sağlamıyor.

**Ek denetim.** Solo sürümünde son komşu etkisi de kapatıldı. 126.144 yapay karşılaştırmada merkez değişmedi. Sabit görüntüde ayrılan bölgelerin N3 RMS değeri 3,5213 oldu. Bu testte komşulardan bağımsızlık formül gereği sağlanıyor. Önceki aşamaların değişebildiği normal hareket için başarı kanıtı vermiyor. Solo yalnız CPU’da bu iki denetimde kullanıldı.

## NVIDIA referansına yakınlık

[Dokuz sabit JPEG karşılaştırması](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/tree/e9c63bd1e93a9e92fbd46ebcec8c29b88d7a5432/docs/ngx-verification/310.9.16/renodx-style-stack) tek bir The Witcher 3 sahnesinin üç stilinden ve üç geçişinden geliyor. N3, üçüncü NVIDIA çıktısına RGB uzaklığını gösterir. Birinci ve ikinci aşama girdileri aynı karşılaştırma görsellerinden alındı.

Her stilde 128 bölgenin 32’si katsayı hesabına ayrıldı. Tabloda kalan 288 bölge var. Bu sahne önceki turlarda da görüldü ve aynı konumlar farklı stillerde tekrarlandı. Ayrım yalnızca bu turdaki katsayı hesabı için geçerli. Bağımsız oyun veya hareketli NVIDIA değerlendirmesi yapılmadı.

| Yöntem | N3 RMS | Koyu RMS | Koyu renk | Yatay fark | Kötü bölge | Renk arttı | Yatay arttı |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 4,0588 | 2,6305 | 1,9896 | 2,4991 | 0/288 | 0/9 | 0/9 |
| Glide | 3,4714 | 2,5081 | 1,8891 | 2,4395 | 70/288 | 0/9 | 0/9 |
| Direct | 3,4268 | 2,4934 | 1,9293 | 2,5812 | 84/288 | 1/9 | 9/9 |
| FlatCap | 3,6938 | 2,6689 | 2,2089 | 2,4344 | 150/288 | 9/9 | 0/9 |
| Reserve | 3,5195 | 2,5875 | 2,0311 | 2,4429 | 98/288 | 5/9 | 0/9 |
| Prism | 3,5218 | 2,5964 | 2,0531 | 2,4478 | 103/288 | 5/9 | 0/9 |
| Shield | 3,5220 | 2,5964 | 2,0531 | 2,4478 | 104/288 | 5/9 | 0/9 |

Direct ortalama N3 hatasını 4,0588’den 3,4268’e indirdi. Dokuz grubun dokuzunda yatay fark hatası büyüdü. Shield için N3 hatası yaklaşık %13,22 azaldı ama 288 bölgenin 104’ünde yerel hata ve dokuz grubun beşinde koyu renk hatası arttı. Aynı hedefte Glide’ın ortalama N3 hatası Shield’dan daha düşük.

## Vulkan hareket ölçümü

İki vekil düzenleme modeliyle yazılımsal Vulkan üzerinde aynı RenoDX yolu çalıştırıldı. İlk dört yöntemde Glide ışık kuralı sabitken iki komşu terimi ayrı ayrı kapatıldı. OnlyA yalnız ilk aşamanın komşu katkısını, OnlyX yalnız girişin komşu renk katkısını kullanır. Neither iki ayrıntı terimini de kapatır. Ortak kenar kontrolü korunur. Bu müdahale, boş duvar değerlerini kullanan tanı testinden farklıdır.

| Yöntem | Düz iz | Daha kötü | Düz değişim | Daha kötü | Renkli iz | Daha kötü | Renkli değişim | Daha kötü |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,0965 | 0/8 | 0,0746 | 0/8 | 0,4077 | 0/8 | 0,4325 | 0/8 |
| Glide | 0,0951 | 5/8 | 0,0747 | 5/8 | 0,3633 | 0/8 | 0,5190 | 8/8 |
| OnlyA | 0,0951 | 5/8 | 0,0747 | 5/8 | 0,3630 | 0/8 | 0,4956 | 7/8 |
| OnlyX | 0,0951 | 5/8 | 0,0747 | 5/8 | 0,4006 | 3/8 | 0,5210 | 8/8 |
| Neither | 0,0951 | 5/8 | 0,0747 | 5/8 | 0,4015 | 3/8 | 0,5047 | 8/8 |
| Direct | 0,0951 | 5/8 | 0,0747 | 5/8 | 0,3586 | 0/8 | 0,4568 | 6/8 |
| FlatCap | 0,0546 | 0/8 | 0,0669 | 2/8 | 0,3344 | 0/8 | 0,4588 | 4/8 |
| Reserve | 0,0720 | 2/8 | 0,0869 | 5/8 | 0,3260 | 0/8 | 0,4708 | 7/8 |
| Shield | 0,1064 | 3/8 | 0,1002 | 7/8 | 0,3425 | 0/8 | 0,4781 | 8/8 |

Dalgalanma, nesnenin geçtiği ve geçmediği iki akışın arasındaki hatanın kareden kareye ne kadar değiştiğini gösteriyor. Hızlı sönme de bu ölçüyü büyütebildiğinden artış, sönme ve ters yöne geçiş ayrı kaydedildi. Shield için renkli duvarda iz 0,3425, değişim 0,4781. Değişim ölçüsünde gerileme sayısı 8/8.

**Düz ve renkli yüzeyler farklı davranıyor.** Düz koyu duvarda toplam değişim V3’e göre %34,4 arttı. Hatanın büyüme bileşeni 0,01183’ten 0,02946’ya, sönme bileşeni 0,06263’ten 0,07070’e çıktı. Artışın önemli bölümü hata büyümesinden geliyor. Renk şeritli duvarda ise büyüme 0,05756’dan 0,04730’a düştü. Bu kez toplamı yükselten en büyük bileşen sönme oldu. Hatanın yön değiştirme bileşeni sekiz koşulun altısında yükseldi. Bunlar doğrudan görünür titreme yüzdesi vermiyor.

## Ani ışık ve açılan yüzey

| Yöntem | Dokuda iz | Daha kötü | Dokuda değişim | Daha kötü | Işık 6 kare | Daha kötü | Parlama 3. kare | Daha kötü |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,8202 | 0/4 | 0,6493 | 0/4 | 0,7145 | 0/18 | 0,0000 | 0/6 |
| Glide | 0,6397 | 0/4 | 0,6683 | 2/4 | 0,4169 | 2/18 | 0,00000361 | 1/6 |
| Direct | 0,6846 | 0/4 | 0,6886 | 4/4 | 0,4188 | 1/18 | 0,0000 | 0/6 |
| FlatCap | 0,6374 | 0/4 | 0,6516 | 2/4 | 0,4950 | 4/18 | 0,0000 | 0/6 |
| Reserve | 0,6401 | 0/4 | 0,6395 | 1/4 | 0,5198 | 4/18 | 0,00000144 | 1/6 |
| Prism | 0,6393 | 0/4 | 0,6380 | 0/4 | 0,5276 | 4/18 | 0,00000144 | 1/6 |
| Shield | 0,6393 | 0/4 | 0,6380 | 0/4 | 0,5276 | 4/18 | 0,00000144 | 1/6 |

Shield’da koyu dokunun ilk altı karesindeki iz 0,6393, hareket boyunca değişim 0,6380. Işık olaylarından sonraki ilk altı karenin ortalama hatası 0,5276. İlk altı karesi aynı iki olayı iki kez saymayan 18 koşulda gerileme sayısı 4/18. Beş karelik parlamanın ardından üçüncü kare ayrıca incelendi. Koyu dokudaki dört koşulun tamamında iz ve değişim birlikte azaldı. Ortalama azalma izde %22,05, değişimde %1,74. Işık ortalaması %26,17 düştü ancak en büyük gerileme ikinci vekil modelin koyu yüzeydeki beş karelik parlama olayında görüldü.

## Uzun akış ve maliyet

| Yöntem | Duruş | Hareket | Frenleme | B bölgesi | A bölgesi | Parlama |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,4037 | 0,4391 | 0,2105 | 4,5571 | 3,5897 | 12,4721 |
| Glide | 0,1948 | 0,3619 | 0,2203 | 4,6285 | 4,0332 | 10,6299 |
| Direct | 0,2003 | 0,3669 | 0,2251 | 4,6315 | 4,0343 | 10,6193 |
| FlatCap | 0,2121 | 0,3704 | 0,2349 | 4,6174 | 4,0190 | 10,5862 |
| Reserve | 0,2200 | 0,3737 | 0,2407 | 4,6153 | 4,0149 | 10,5805 |
| Prism | 0,2258 | 0,3729 | 0,2458 | 4,6199 | 4,0143 | 10,5763 |
| Shield | 0,2257 | 0,3742 | 0,2474 | 4,6320 | 4,0165 | 10,5709 |

Yeni açılan yüzeyin 96 CPU koşulunda Shield eski nesnenin rengine doğru kaymada 19, ters yöne taşmada 28 koşulda V3’ten daha kötü ölçüldü. Bunlar farklı hata ölçüleri olduğu için sayılar toplanmadı.

Dört akışın her biri 4.096 zaman adımı içeriyor. Duruş, hareket, frenleme, iki geçişte eski bilginin kalması ve ışık sıçraması ayrı ölçüldü. Hedef, CPU vekilinin aynı kareye art arda uygulanmasından elde edildi. Shield hareket ortalamasında önde olsa da frenlemedeki hata 0,2105’ten 0,2474’e çıktı.

| Yöntem | Okuma | Yazma | Bariyer | Matematik | Dal | Toplam |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 674 | 131 | 15 | 10754 | 1771 | 40884 |
| Glide | 674 | 131 | 15 | 10887 | 1782 | 41334 |
| Direct | 674 | 131 | 15 | 10868 | 1778 | 41181 |
| FlatCap | 674 | 131 | 15 | 10857 | 1778 | 41163 |
| Reserve | 674 | 131 | 15 | 10873 | 1778 | 41187 |
| Prism | 674 | 131 | 15 | 10872 | 1778 | 41183 |
| Shield | 674 | 131 | 15 | 10884 | 1778 | 41195 |

Bu sayımlar optimize SPIR-V koduna ait. Yeni bir ağ çalıştırması, görüntü okuması, yazması veya bariyer eklenmedi. Değişen matematik ve dallanma maliyetinin oyun içi etkisi bilinmiyor. Fiziksel RX 9070 XT ile FPS, kare süresi ve giriş gecikmesi ölçülmedi.

## Karar ve kapsam

- Beş GitHub Actions çalışmasında 10 yazılımsal Vulkan işi tamamlandı. İş başına 384 × 216 çözünürlükte 8.256 kare, kontrollerle toplam 82.560 kare işlendi. Aynı sahneler tekrarlandı. 20 shader seçeneğine Glide kontrolü dahil. Her biri en az bir gerileme üretti.
- CPU tarafında [beş farklı dış doku](https://github.com/GrimsVerk/nr-runtime-research/tree/4999b78c9c47ab0ee1b6763bf5f4dafdb86fbbc5), kamera, ton geçişi, gürültü ve dört uzun akış denendi. Gerçek oyun videosu kullanılmadı.
- 1.00 ve 2.00 denetimlerinde örneklenen görüntüler ve ağ girdileri korunuyor. 3.00 araştırmasında V3 çıktısı adaya verilmedi. Kontroller karşılaştırma için ayrı hesaplandı.
- **Geçiş yok.** Sonraki araştırmada öncelik, hareketin ilk iki aşamada oluşturduğu renk farkını ölçmek. Görüntü kaybını daha fazla renk bastırarak gizlememek için koyu renk, yatay ayrıntı ve V3 sabitken oluşan yeni adımlar birlikte değerlendirilmeli.

[Katkılar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52021353369) · [Merkez](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52021617746) · [Doku](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52021908329) · [Renk](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52022115266) · [Kenar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52022740814)
