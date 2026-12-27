# Karşılıklı komşuluk ve merkezdeki renk yönü

**Ön tanı, yalnız eğitim.** 3,00 durağan merkezinde 35 terimle görülen en küçük ortak düşüş N1'de 0,000017 ve N3'te 0,000659 RGB kodu. 7,458 başlangıcında bu iki sonuç da sınırlama sonrasında görülüyor. Sınırlamadan önce N1 az da olsa kötüleşiyor. Stil ayrımında her üç stilde de iki ölçüden biri kötüleşiyor. Bu bulgu tek başına yeni bir aday seçimini desteklemiyor.

## Hangi bilgi ekleniyor?

`calibration.read` ve sabit JPEG özetleriyle üç stilin her birinde faz 0'a ayrılmış 32 eğitim karesi kullanıldı. Her 120 × 120 bölgenin içerisindeki 108 × 108 merkez toplam 1.119.744 piksel veriyor. Yalnız X'in dört komşusu için aynı bölge içinde bir piksel genişliğinde ek çerçeve okundu. P ve Q ilk iki geçişten, N1 ve N3 eğitim hedeflerinden geliyor. Tahminin girdilerinde hedef, stil etiketi ve V3 çıktısı yok.

32 sütunlu temel uzay, `bandbasis.features` içinden `nullplan.T_INDICES` ile P'ye bağlı renk yönlerini çıkaran `stylebound.common` seçimidir. Merkezde s = Q − X ve t = (Q − P) − (P − X). Sol, sağ, üst ve alt X komşularından merkezin parlaklığı çıkartılarak sırasıyla l, r, u ve d elde edilir. Hesap 0–1 RGB üzerinde (0,2126, 0,7152, 0,0722) ağırlıklarını kullanır.

```
φ = 2(lr + ud) / (l² + r² + u² + d² + 72/255²)
```

Doğrusal rampada işaret eksi, iki yanda merkezden aynı yönde ayrılan detayda artıdır. Yalnız tek komşu değişmişse veya değişen iki komşu birbirine dikse diğer komşular merkezle aynı kaldığı sürece sonuç sıfırdır. Karşılıklı komşular birlikte değişirse merkez sabitken φ değişebilir. |φ| < 1 eşitsizliği 2|lr| ≤ l² + r² ve pozitif sabit terimden gelir.

Üç ek terim φs, mean(φs), mean(φt). Son ikisi RGB ortalamasını üç kanala eşit uygular. 35 ağırlık birlikte yeniden hesaplanır. Komşudan renk eklenmez. `../eksen/ridge.py` ikinci küçük mutlak farkı, `../omuz/taps.py` kırpma ve ortalamayı sınamıştı. [FidelityFX CAS](https://github.com/GPUOpen-Effects/FidelityFX-CAS/blob/master/ffx-cas/ffx_cas.h#L448-L520) yerel uçlar ile komşu renkleri kullanır. Bu deneyde işaretli karşılıklı çarpımlar merkezdeki yönleri tartıyor. Maliyet veya donanım ölçümü yapılmadı.

## Eş hedefli karşılaştırma

`tonalbound.projection` birleşik N3 RMS hatasını küçültür. Her iki uzayda N1 üst sınırı aynı koşuda 7,46 veya 7,458, X alt sınırı 14,03, Q alt sınırı 1,94. Ağırlıklar 1/8192 adımına yuvarlanır. Ham çıkış Q + düzeltme, sınırlı çıkış Q + `echomodel.limit(Q, düzeltme)`. FP64 üzerinde her ikisinin de üç koşulu sağlaması gerekir. Pikseli FP16 veya RGB8'e yuvarlama yapılmadı.

İlk turda her iki koşunun iki çözümü de sınırlama sonrası X ve Q tabanlarını kaçırdı. Her koşul için en büyük ihlal kadar ve 0,002 ek payla **iki uzayda aynı** iç hedef sıkılaştırıldı. Her ikisi de ikinci turda baştaki koşulları sağladı. Son iç hedefler (N1, X, Q) sırasıyla (7,45700642, 14,04026117, 1,95738910) ve (7,45517312, 14,03926300, 1,95662771) oldu. Tablodaki ilk sütun başlangıç hedefidir.

| N1 sınırı | Terim | Çıkış | N1 | N3 | X | Q |
|---|---:|---|---:|---:|---:|---:|
| 7,46 | 32 | ham | 7,457460 | 3,849617 | 14,040692 | 1,957788 |
| 7,46 | 35 | ham | 7,457895 | 3,848701 | 14,041299 | 1,957944 |
| 7,46 | 32 | sınırlı | 7,450154 | 3,851534 | 14,033027 | 1,942159 |
| 7,46 | 35 | sınırlı | 7,450544 | 3,850703 | 14,033615 | 1,942378 |
| 7,458 | 32 | ham | 7,456293 | 3,851375 | 14,040374 | 1,957603 |
| 7,458 | 35 | ham | 7,456338 | 3,850624 | 14,040423 | 1,957599 |
| 7,458 | 32 | sınırlı | 7,449040 | 3,853265 | 14,032749 | 1,941983 |
| 7,458 | 35 | sınırlı | 7,449023 | 3,852606 | 14,032763 | 1,942024 |

Stil başına sınırlı RMS farkları 35 eksi 32 olarak gösterildi. Pozitif N1 veya N3 daha büyük hata demektir. Kısıtlar birleşik örneklere uygulandı. Örneğin 7,458 koşusunda 35 terimin natural N1 değeri 8,052971. Standard ve cinematic için Q sırasıyla 1,692189 ve 1,734142.

| Sınır | Stil | ΔN1 | ΔN3 |
|---|---|---:|---:|
| 7,46 | standard | +0,001480 | −0,001556 |
| 7,46 | natural | −0,001336 | +0,001573 |
| 7,46 | cinematic | +0,001245 | −0,002607 |
| 7,458 | standard | +0,000716 | −0,001345 |
| 7,458 | natural | −0,001275 | +0,001497 |
| 7,458 | cinematic | +0,000670 | −0,002204 |

`evidence/axisfit.json` içinde `targets → paired` her iki turu, stil başına ham ve sınırlı ölçüleri, katsayıları ve ikil alt sınır farkını taşır. Dizi sırası N1, X, Q, N3. `independent` ilk keşifteki her uzayı ayrı sıkılaştıran yordamı izlemek içindir. İç hedefler farklılaştığından buradaki değerler yukarıdaki karşılaştırmaya katılmadı.

## P bir kod değişirse

X, Q ve komşular sabitken P'nin tek RGB kanalına sığan tüm ±1 değişimleri sayıldı. Her çözüm için 6.614.692 karşılaşma var. Yeni üç terimden yalnız mean(φt) değişir. P artınca bu terimin kanal başına farkı −2φ/3 koddur. Her iki çözümde de ek üç katsayı (−50, 180, 788)/8192. Son terimin tek başına kanal ortalaması RMS etkisi 0,012825 kod.

Işık ölçüsü RGB ortalamasındaki değişimin RMS'i, renk ölçüsü R−G ve B−G farklarındaki değişimlerin ortak RMS'idir. Ham renk etkisi tam sıfır. Kanal başına ayrı sınırlama bunu bozabiliyor. Aşağıdaki tepe, sınırlı çıkıştaki en büyük mutlak kanal değişimidir. Dört çözümde de bir kodu aşan karşılaşma sayısı sıfır.

| Sınır | Terim | Ham ışık | Sınırlı ışık | Sınırlı renk | Tepe |
|---|---:|---:|---:|---:|---:|
| 7,46 | 32 | 0,230303 | 0,222244 | 0,055511 | 0,504464 |
| 7,46 | 35 | 0,229632 | 0,221698 | 0,055018 | 0,505498 |
| 7,458 | 32 | 0,230962 | 0,222876 | 0,055683 | 0,505085 |
| 7,458 | 35 | 0,230264 | 0,222303 | 0,055185 | 0,506061 |

Bu tek görüntüye dayalı eğitim tanısı hareketli kenarları, tutulmuş değerlendirme bölgelerini, Vulkan paritesini ve oyun davranışını ölçmüyor. Küçük farkların genelleneceğine dair kanıt yok.

## Tekrarlama

`odak` içinde Python 3, NumPy ve Pillow gerekir. Kayıt NumPy 2.3.5, Pillow 13.0.0 ile üretildi. `DATA`, `../koruma/pins.json` özetleri tutan dokuz JPEG'in dizinidir. Aşağıdaki örnekte Linux çekirdeği 3 kullanıldı.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
taskset -c 3 python3 -B axisfit.py "$DATA"
taskset -c 3 python3 -B axisfit.py
taskset -c 3 python3 -B -m unittest test_axisfit
```

İlk komut eğitimi ve P denetimini tekrarlayıp kaydı yazar. İkincisi mevcut kaydı ve kaynak özetlerini doğrular. Sonuncusu ayrıca geometri, eşit kanal adımı, sınırlama ve hedef, katsayı veya stil ölçüsü bozulduğunda kayıt reddini sınar.
