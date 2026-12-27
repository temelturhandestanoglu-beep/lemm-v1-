# Lantern27 · Girdi ön kaydı

**Dört koşul, 400×224 piksel, kesintisiz 20 kare.** Aynı hareket 30 ve 60 Hz’de örneklenir. Her hızda iki yerel aydınlatma olayı uygulanır. Bu [kayıt](evidence/lantern27_input.json) hazırlanırken yöntemler puanlanmadı, gölgelendirici veya ağ çalıştırılmadı. [Girdi üreteci](lantern27.py) ve [testleri](test_lantern27.py) adaylardan ayrı tutulur.

Girdi kaydının SHA-256 özeti `071db0e8874ae64ba97d98783676c0b1f6be530647e6d79f646bc42989cd0aee`. Sıra `flare/fps30`, `flare/fps60`, `shadow/fps30`, `shadow/fps60`. Bir yöntem ve bir ağ için 4 × 2 × 20 = 160 kare, 32.746 merkez kaydı, 196.476 eşli yaş ve 1.178.856 ham RGB8 baytı. İki ışık koşulu aynı merkezleri paylaşır.

## Hareket ve görüntü

Zaman dizisi 1/60 saniyelik aralıklara bölündü. 60 Hz koşulu her anı, 30 Hz koşulu çift numaralı anları alır. 0–2 arası sabit başlangıç, 3–6 hareket, 7–8 duruş, 9–14 ikinci hareket ve ardından duruş var. Her iki koşulda da 20 kare bulunduğundan 30 Hz dizisinin son beklemesi daha uzundur. Ortak zamanlarda görünür renk ve derinlik aynıdır. Hareket, her hızın kendi önceki örneğine göre hesaplanır. Bu süreler ölçülmüş donanım performansı değildir.

Önde çentikli bir panel, onun üstünde panelden bağımsız olarak aşağı kayıp geri çekilen bir parça ve karşı yönde hareket eden yarıklı, oval bir parça bulunur. Çakışmalarda en yakın yüzey görünür. Her parçanın deseni kendi koordinatına bağlıdır. RG16F vektör, görünür parçanın önceki merkezinden güncel merkezi çıkararak piksel cinsinden hesaplanır. İlk karede ve sabit arka planda sıfırdır. Aynı yüzey önceki karede de açıksa vektör o parçanın aynı renk örneğine geri götürür. R32F derinlikler yakından uzağa 0,1875, 0,25, 0,5625 ve 0,875.

Duvarın x<138 bölgesi koyu ve ince dokulu. Sağ tarafta ikinci bir doku ve her satırda bir piksel genişliğinde eğimli çizgiler var. İki farklı noktada, zaman dizisinin 6–9 ve 14–15 aralıklarında yerel ışık birden değişir. `flare` sıcak bir parlama ekler, `shadow` aynı alanda ışığı azaltır. Eşlenik temiz kare ön planı kaldırır ve duvarın aynı andaki ışığını, vektörünü ve derinliğini korur. Böylece sabit fiziksel yerlerin doğal aydınlatma değişimi eşler arasındaki hataya doğrudan eklenmez. x≥330 denetim şeridinde ışık ve ön plan hareketi yoktur.

## Merkezler ve ayrıntı

Her pikselde son örtülü kare bulunur. Sonraki kare ilk açık yaştır. Altı yaş sığmalı ve merkezin 5×5 çevresi açılıştan dizinin sonuna kadar temiz kalmalıdır. Aynı hızdaki parlama ve gölge aynı koordinatları, başlangıç zamanlarını ve sınıfları kullanır. Hızlar arasında örneklenmiş örtülme zamanları değiştiğinden indislerin birebir karşılığı varsayılmaz. 30 Hz’de altı örneğin ilk ve sonuncusu arası 166,7 ms, 60 Hz’de 83,3 ms’dir.

|Her ışık koşulunda|30 Hz|60 Hz|
|---|---:|---:|
|Merkez|9.101|7.272|
|Koyu doku|4.712|4.031|
|Çizgi|209|159|
|Diğer doku|4.180|3.082|
|Altı yaşta aydınlatması değişen|6.573|4.322|
|Aynı anda açılan tam 5×5 yama|4.836|2.010|
|Çizgi sınırındaki yatay / dikey çift|375 / 117|253 / 83|
|Koyu alandaki yatay / dikey çift|4.406 / 4.363|3.483 / 3.700|

`detail_pairs(case, axis)` aynı açılış zamanını paylaşan hemen sağ veya alt komşu indislerini döndürür. `all` bütün çiftleri, `line` tam bir ucu çizgide olanları, `dark` iki ucu da koyu dokuda olanları içerir. Çiftlerin sayıları ve sıralı indis özetleri ilk kayıtta sabittir. Tam 5×5 yama, komşu 25 merkezin de aynı ilk yaşta olması şartıyla sayılır. Bu ikinci şart girdi çevresinin temiz olmasından daha sıkıdır.

## Ölçüm bağlantısı

3,00 düzeyinde aynı V3 karşılaştırmaları korunur. [Phaseveil ölçümleri](PHASEVEILSCORE.md) için iki eşin işaretli farkı, altı yaş, beş geçiş, yön dönüşleri, V3 sabitken bir kodu aşan RGB ve renk adımları, en kötü piksel ve tam yama birlikte saklanmalıdır. Ayrıntıda iki komşunun olaylı RGB farkı ile temiz eşteki RGB farkı karşılaştırılır. Temiz eşteki kenarın zayıflaması, sıfırlanması, ters dönmesi ve önceden düz yerde oluşan yeni kenar ayrı sayılabilir. Çizgi ve koyu doku çiftleri genel sonucun içinde kaybolmamalıdır. Bu kayıt başarı eşiği tanımlamaz.

[Phaseveil](phaseveil.py) ve [Blind26](blind26.py) yardımcıları kendi kapsamlarında bağlanır. Asıl karşılaştırma, çağrı sayısı ve eşlenik girdi denetimleri korunur. Aydınlatma değiştiği için her temiz duvar karesi o ana ait analitik duvarla denetlenir. Eski sabit duvar şartı uygulanmaz. Geçici C++ çalışma dizinine `fixture()` çıktısı `fast217_fixture.inc`, `harness()` çıktısı `surface.cpp` olarak yazılır. `fixture()` yalnız [mevcut yardımcı kaynaktan](../../../tests/fast217.cpp) gerekli baş bölümü alır. Boyut ve uzunluk bu kopyada değişir, böylece 12. karede zamanından önce sıfırlama oluşmaz. `lab.inc`, `stage.inc` ve `reversal.inc` değişmez. `staged()` bu tek yardımcı dosya için kayıtlı özeti doğrular. Puanlayıcıda en geç başlangıç 14, sessiz şerit için sayım 19 × (224−10) × (400−5−330) × 3 olmalıdır.

## Tekrar

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
taskset -c 1 python3 -B lantern27.py --check
taskset -c 1 python3 -B -m unittest -v test_lantern27
```

İlk üretimdeki `--record` yalnız yeni dosya yazar. `--check` geçici dizinde yalnız CPU kullanan C++ üretecini derler. Dört koşulun tüm olay ve temiz karelerindeki RGBA8, RG16F, R32F baytlarını, merkez sırasını ve altı yaşın adres işaretlerini Python ile karşılaştırır. Yedi test geçti. Tam C++ çalışma programı da ayrı geçici dizinde derlenip yalnız `--self-check` ile sınandı. Gerçek GPU, oyun görüntüsü veya model kalitesi hakkında çıkarım yapılmadı.
