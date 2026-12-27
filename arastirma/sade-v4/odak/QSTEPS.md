# Q bir kod değiştiğinde renk farkları ne kadar oynuyor?

**α > 1 için hedefi tam izlemek ile her adımda en çok bir kod değişmek bağdaşmıyor.** α = 1 bu sorunu tamsayı hedefte çözüyor. Fakat hedefi RGB kutusunda ayrı ayrı en iyi karşılamak 26.448 yönde iki kodluk adım üretiyor. Hiç etki uygulanmayan noktaları aynen korumak da tek başına bir kod garantisine engel. Bu sayılar yalnız aşağıdaki sentetik düzene ait. Bir görüntü adayı, V3 çıktısı veya NVIDIA verisi kullanılmadı.

## Yol boyunca alt ve üst sınır

Bu notta X ve Q, 0–255 ölçeğinde çeyrek kodun katları. X sabit. Q'nun yalnız bir kanalı ±1 kod ilerliyor. C, R veya B için amaçlanan fark

```
r(t) = floor(t + 1/2)
d_C  = r((X_C − X_G) + α × ((Q_C − Q_G) − (X_C − X_G)))
```

Yarımda yukarı gidilir, dolayısıyla r(−0,5) = 0. Çıktıdaki adım, R−G ile B−G değişimlerinin mutlak değerlerinin büyüğü. Yeşil oynayınca iki fark da değişebilir. İkisi birden sınırı aşarsa olay bir kez sayılır.

Etkilenen tek farkı artan yönde ele alalım. Yuvarlama öncesi başlangıç t, n adım sonraki değer t + nα olur. Başlangıçta t + ½'nin kesirli kısmı f ise

```
d(n) − d(0) = n + floor(f + n(α − 1))
```

İncelenen katsayılarda her adım 1 veya 2. Dolayısıyla iki kodluk adım **sayısı** n(α−1)'in aşağı ya da yukarı yuvarlanmış hali. Ters yönde aynı kenarlar geçilir. Sınır her etkilenen fark için ayrı geçerlidir.

| α | 255 adımda iki kodluk adımlar | Hedefte toplam değişim | Her başlangıçta en az bir ihlal için yeterli uzunluk |
|---|---:|---:|---:|
| 1 | 0 | 255 | Yok |
| 1,09375 | 23–24 | 278–279 | 11 |
| 1,1123046875 | 28–29 | 283–284 | 9 |

Her adımı en çok 1 olan herhangi bir çıkışın aynı yoldaki toplam değişimi en çok n. Hedefteki fazlalık iki uçtaki mutlak hataların toplamı için alt sınırdır. 255 adımda en az bir uçta hata sırasıyla en az 12 veya 14 kod olur. Bu çıkarım tam hedef ve sabit α içindir. İzdüşüm uygulanınca hangi adımların büyüdüğünü söylemez.

## α = 1 için çeyrek kod ızgarasının tamamı

Her kanal 0, 0,25, …, 255 değerlerini alıyor. Böylece 1.021³ = 1.064.332.261 merkez var. Hareket eden kanal için 1.017 artış ve aynı sayıda azalış mümkün. Üç kanalın toplamı 6.360.974.982 yönlü geçiş. Aşağıdaki sayımlar olasılık veya oyun karesi sıklığı vermiyor.

| İşlem | Bir kodu aşan yönlü geçiş | Tepe |
|---|---:|---:|
| İki farkı ayrı ayrı yarımda yukarı yuvarla | 0 | 1 |
| Q kanallarını ayrı ayrı yarımda yukarı yuvarla, sonra fark al | 0 | 1 |
| Q kanallarını ayrı ayrı yarımda çifte yuvarla, sonra fark al | 794.340.042 | 2 |
| FP16 → RGB8(Q), sonra fark al | 131.347.566 | 2 |
| İki farkı RGB kutusunda en iyi karşıla, özdeşlik zorlaması kapalı | 26.448 | 2 |

Doğrudan kanal yuvarlamasında ve FP16 yolunda iki kodluk sıçramalar yalnız yarım koddan başlayan adımlarda oluştu. Bir kanalda 1.017 artışın 127'si doğrudan çifte yuvarlamada, 21'i FP16 yolunda iki kod. Doğrudan yarımda yukarı yuvarlanan 1.021 hedef kanal kodunun tamamı kutuda erişilebilir. Ancak bunların 127'si FP16 → RGB8(Q) ile farklı. Dolayısıyla bu kural tam özdeşliği sağlamıyor. Ayrıca yuvarlanmış kanal farkı ile farkın yuvarlanması genel olarak aynı sonucu vermiyor.

### Kutunun etkisi

[Gerçek düzeltme sınırları](rgbprojection.py) ile kanal değerlerinin ulaşabildiği uçlar a ve b olsun. T(z) = rint(255 × FP16(z/255)), çarpım FP64 düzeyinde. Her kanal için izinli tamsayılar u = T(a) ile v = T(b) arasındadır. İstenen iki fark için yasal yeşil değerlerinin aralığı

```
[u_G, v_G] ∩ [u_R − d_R, v_R − d_R] ∩ [u_B − d_B, v_B − d_B]
```

[Cell'in joint işlevi](cell.py) öncelikle tamsayı renk farklarındaki kare hataları, eşitlikte Q'ya RGB kare uzaklığını küçültüyor. Burada ikincil başvuru Q seçildi. α = 1 için **18.320 merkezde kesişim boş**. R, G, B yönlerinde sırasıyla 9.164, 8.120 ve 9.164 geçişte bir kod sınırı aşıldı. Bunların her birinde en az bir uçta hedef erişilemezdi.

Örneğin Q = (0,25 / 253,75 / 0,25) iken yalnız G'yi 254,75'e çıkaralım. İki farkın hedefi de −253'ten −254'e gider. R ve B yalnız 0 olabilir. İlk yeşilde izinli kodlar 253 ve 254, ikincisinde yalnız 255. Ayrı ayrı en iyi sonuçlar (0 / 253 / 0) ve (0 / 255 / 0). İlk noktada 254 seçmek bu geçişi bir koda indirir, ancak o noktada tam erişilebilir hedeften sapar.

Tam sayımda her kanalın tamsayı kısmını hem istekten hem kutudan çıkardık. Bu öteleme iki amaç fonksiyonunu da değiştirmez. Çeyrek kesir ve iki göreli uçtan oluşan 119 farklı kanal durumu, bir kodluk artış için 134 farklı durum çifti var. Çözümleri oluşum sayılarıyla ağırlıklandırarak bütün üçlüleri ve komşu çiftleri saydık. [Testler](test_qsteps.py) doğrudan çözümle bu indirgemeyi ayrıca karşılaştırıyor.

### Özdeşliğin etkisi

Her iki uçta da istenen görüntü tam olarak Q ise `cell.store(Q,Q)` özgün değeri korur. R = 3,5 → 4,5 ve G = B = 0 için hedef R−G = 4 → 5. Her ikisi de erişilebilir. Ancak FP16'dan genişletilen kırmızı kod değerleri 3,49994659 ve 4,50187683 olduğundan özdeş çıkış **3 → 5** olur. İlk uçta 4'ü seçebilmek için Q'yu değiştirmek gerekir. Bu karşı örnek her iki uçta etkinin sıfır tutulması koşuluna bağlıdır.

## Üç katsayının aynı yollarda karşılaştırılması

Ek tanıda X = (16 / 127,5 / 239). Her defasında bir Q kanalı tüm çeyrek kodları tarıyor. Diğer iki kanal bağımsız olarak 0–1,75, 127–127,75 ve 253,25–255 aralıklarından çeyrek adımla seçiliyor. Her katsayıda 1.200 tarama, kesişen taramalar dahil 1.225.200 merkez kullanımı ve 2.440.800 yönlü geçiş var. Aralık uçlarına yoğunluk verildiği için bu tablonun oranları tam ızgara oranlarıyla karşılaştırılmamalı.

| α | Hedefi erişilemez merkez kullanımı | Hedefte >1 | Kutuda >1 | Yeni | Giderilen | Kutuda tepe |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 18.944 | 0 | 432 | 432 | 0 | 2 |
| 1,09375 | 1.065.664 | 298.212 | 198.922 | 41.584 | 140.874 | 3 |
| 1,1123046875 | 1.088.172 | 355.132 | 221.092 | 47.728 | 181.768 | 3 |

Örneğin α = 1,09375 ve Q = (1,25 / 0 / 0) → (2,25 / 0 / 0) için hedef R−G = 12 → 13. Kutudaki en büyük erişilebilir kırmızı 2'den 5'e geçer ve seçilen fark üç kod oynar. Giderilen olay sayısı tek başına başarı ölçüsü olamaz.

[Betik](qsteps.py) tamsayı hedefleri 4.096 paydasıyla hesaplar. Yollar 0, ¼, ½ ve ¾ kesirlerine ayrılır. Her satırdaki seçilmiş kodu `cell.carry` ile gerçek aralığa yerleştirip T ile tekrar doğruladık. Bu ek tanıda yerleştirme hatası yok. Erişilemeyen hedef ile seçilmiş kodun saklama hatası ayrı konulardır. Sonuçlar CPU ortamında en yakına FP16 dönüşümü içindir. [Kayıt](evidence/qsteps.json) kanal bazında sayımları, uç örneklerini ve kaynak özetlerini içerir.

`odak` dizininde NumPy ile tekrarlama ve kayıt doğrulaması

```sh
taskset -c 4 python3 -B qsteps.py --write
taskset -c 4 python3 -B qsteps.py
taskset -c 4 python3 -B -m unittest test_qsteps
```
