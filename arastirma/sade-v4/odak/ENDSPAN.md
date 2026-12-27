# Tek kanalın uçtan uca adım sınırı

**Uçları koruyan bir çıktı, Q’nun her bir kodluk hareketinde ilgili kanalı en fazla bir kod oynatacaksa o kanal bütün tamsayı girişlerde Q’ya eşit olmak zorunda.** Bu sonuç, X ve P sabitken Q’nun tek kanalında 0’dan 255’e kesintisiz ilerleyebildiğimiz durumda geçerli.

**V3 sabitken uygulanan koşul daha dar.** 73.440 adımın yalnız 1.008’inde V3’ün saklanan RGB çıktısı sabit kaldı. Plum için bütün adımlarda aynı kanalın sapma aralıklarından gelen alt sınır 4.769 kod ve gözlenen toplam aşım 4.901 kod. Yalnız V3 sabitken 98 kod aşım var. Bu 98, tam yol sınırından çıkarılamaz. Maske içindeki kesimlerin kendi uçlarıyla ayrıca hesaplanır.

## Uçların verdiği genel sınır

X, P, diğer iki Q kanalı ve kalan durum girdileri sabit. Bir Q kanalını sıfırdan 255’e kadar birer kod artırıp aynı çıkış kanalına H(t) diyelim. [Kutu](rgbprojection.py) düzeltme payını en fazla min(14, t, 255−t) kodla sınırladığı için H(0)=0 ve H(255)=255. Kanıtın geri kalanı yalnız bu iki eşitliği kullanıyor. Her yöntem ve her çıktı biçiminde uçlar hesaplanarak doğrulandı.

ΔH(t)=H(t+1)−H(t), k(t)=H(t)−t olsun. Her adım ΔH≤1 ise toplam 255 için 255 adımın her biri tam 1 olmalı. Dolayısıyla tüm tamsayı düğümlerde H(t)=t. Tek kanal boyunca her seçilmiş X, P ve kalan Q için bu koşul istenirse o çıkış kanalı Q’ya eşittir. Aynı şart üç kanalda birden istenirse çıktı tamsayı ızgarasında Q’dur.

Aşımın miktarı daha güçlü bir sonuç veriyor. k iki uçta sıfıra döndüğü için artışlarının toplamı azalışlarının büyüklüğüne eşit. Böylece

```text
E₊ = Σ maks(ΔH−1,0) = Σ maks(Δk,0) = ½ Σ |Δk|
E  = Σ maks(|ΔH|−1,0) = E₊ + Σ maks(−ΔH−1,0)
E ≥ E₊ ≥ maks k − min k ≥ maks |k| ≥ |k(t*)|
```

En küçük ve en büyük k’nın hangisi önce görülürse görülsün, sıfırdan başlayıp sıfıra dönen yol bu aralığın en az iki katını kat eder. Bu yüzden tek noktadaki k kodluk sapma bile en az |k| kod toplam aşım gerektirir. Bir büyük adım birden çok kod taşıyabilir. Alt sınır olay sayısına doğrudan uygulanamaz.

## Ölçüm

[Ön kayıt](ENDSPAN-PLAN.md) 36c9e54 sürümünde sabitlendi. Dörder koyu ve açık X rengi, üç ölçek, dört yön çifti ve üç kanal 288 yol oluşturdu. Her yoldaki 256 çıktı arasında 255 adım var. İşaretli t* merkezini aynı yol için Q* değerinden aldık. Q’nun hareket eden kanalı yol boyunca tüm kodlara gider. Koyu ve açık grupları yalnız X’e göre adlandırıldı.

Seviye 3,00, düz X ve P komşuluğu, tam güven, geçmişsiz slot 0. V3 ayrı bir kontrolde hesaplandı. Adaylar V3’ü veya maskesini almadı. Hiçbir görüntü, eğitim ya da önceki sınav girdisi kullanılmadı. Yolların dağılımı oyun görüntülerindeki olay sıklığını göstermiyor.

### FP16 → RGB8 · tüm 73.440 adım

İlk beş sayısal sütun yol başına hesaplanan kod miktarlarının toplamları. Kendi kanalı sütunu yalnız Q’da hareket ettirilen kanalın, RGB sütunu herhangi bir kanalın bir kodu geçtiği adım sayısı. Tepe, kendi kanalındaki en büyük mutlak adım.

| Yöntem | İşaretli sapma | En büyük sapma | Aralık | E₊ | E | Kendi kanalı | RGB | Tepe |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 356 | 861 | 1.251 | 1.254 | 1.254 | 1.254 | 1.259 | 2 |
| Shield | 853 | 3.575 | 4.631 | 4.661 | 4.661 | 4.661 | 4.661 | 2 |
| Hazel | 581 | 1.800 | 2.098 | 2.221 | 2.221 | 2.221 | 2.221 | 2 |
| Aspen | 504 | 2.170 | 2.876 | 3.105 | 3.105 | 3.105 | 3.107 | 2 |
| Olive | 613 | 2.027 | 2.560 | 2.783 | 2.783 | 2.783 | 2.790 | 2 |
| Plum | 778 | 3.784 | 4.769 | 4.901 | 4.901 | 4.901 | 4.901 | 2 |

### Kutu sonrası FP64 · tüm 73.440 adım

İlk beş sayısal sütun yol başına hesaplanan kod miktarlarının toplamları. Kendi kanalı sütunu yalnız Q’da hareket ettirilen kanalın, RGB sütunu herhangi bir kanalın bir kodu geçtiği adım sayısı. Tepe, kendi kanalındaki en büyük mutlak adım.

| Yöntem | İşaretli sapma | En büyük sapma | Aralık | E₊ | E | Kendi kanalı | RGB | Tepe |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 362,277 | 860,470 | 1250,127 | 1250,127 | 1250,127 | 8.118 | 8.136 | 1,590 |
| Shield | 850,107 | 3571,284 | 4638,935 | 4638,935 | 4638,935 | 25.283 | 25.283 | 2,000 |
| Hazel | 586,251 | 1794,435 | 2091,662 | 2098,828 | 2098,828 | 12.552 | 12.552 | 2,000 |
| Aspen | 514,125 | 2168,646 | 2874,785 | 2973,537 | 2973,537 | 6.400 | 6.400 | 2,000 |
| Olive | 621,311 | 2024,026 | 2563,206 | 2717,060 | 2717,060 | 8.901 | 8.901 | 2,000 |
| Plum | 786,056 | 3779,662 | 4764,804 | 4898,332 | 4898,332 | 8.758 | 8.758 | 2,000 |

## V3’ün sabit kaldığı adımlar

Maske, FP16’dan sonra RGB8’e yuvarlanan V3’te üç kanalın da değişmediği kenarları seçiyor. Bu, her yolun başından sonuna birbirine bağlı bir kısıt oluşturmayabilir. Örneğin H(t)=t+1 yalnız t=20,…,39 arasında, kalan noktalarda H(t)=t olsun. Bir kodu aşan tek adım 19→20. Sabitlik maskesi yalnız 10→11 ve 11→12 adımlarını seçerse, yoldaki sapmaya rağmen maskede aşım yok. Genel alt sınır bu yüzden V3 sabit alt kümesinde geçerli olmak zorunda değil.

Ardışık seçilmiş her [u,v] kesiminde üçgen eşitsizliği ayrı bir alt sınır verir. Mutlak aşım toplamı en az maks(|H(v)−H(u)|−(v−u),0). Seçilen 1.008 adım 1.000 ayrı kesim oluşturdu. Aynı kesimler iki çıktı biçiminde de kullanıldı. Bu sınıra kesimin iki uçtaki aday değerleri giriyor. V3 maskesi tek başına pozitif alt sınır sağlamıyor.

| Yöntem | FP64 alt sınır | FP64 E | FP64 kendi kanalı | FP64 RGB | RGB8 alt sınır | RGB8 E | RGB8 kendi kanalı | RGB8 RGB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,115 | 0,115 | 5 | 5 | 0 | 0 | 0 | 0 |
| Shield | 70,971 | 70,986 | 462 | 462 | 59 | 59 | 59 | 59 |
| Hazel | 80,195 | 80,217 | 398 | 398 | 76 | 76 | 76 | 76 |
| Aspen | 91,510 | 91,529 | 233 | 233 | 96 | 96 | 96 | 96 |
| Olive | 86,346 | 86,374 | 305 | 305 | 78 | 78 | 78 | 78 |
| Plum | 100,299 | 100,609 | 225 | 225 | 98 | 98 | 98 | 98 |

V3 maskesinde 288 yolun 227’sinde en az bir adım kaldı. Bunlardan işaretli merkezde Q’dan sapıp maskede yine de hiç aşım göstermeyenlerin sayısı Shield için 116, Hazel için 90, Aspen için 79, Olive için 99, Plum için 96. Sayım saklanan çıktının hareket eden kanalında yapıldı. Dolayısıyla bu maske içindeki başarısızlıkları yalnız tam yoldaki zorunlulukla açıklamak mümkün değil.

Kutu sonrası V3 satırında beş aşım var. Maske saklanmış üç kanalın eşitliğine baktığı için FP64 düzeyinde bir kodu geçen küçük farklar aynı RGB8 koduna yuvarlanabiliyor. RGB8’de ölçülen en büyük adım iki kod olduğundan bu deneyde E ile aşım sayısı eşit çıktı.

### Koyu ve açık yollarda saklanan çıktı

İkili değerler koyu / açık sırasındadır. Her grupta 144 yol ve 36.720 adım var. V3 sabit adım sayıları 605 ve 403.

| Yöntem | İşaretli merkez değişen yol | Aralık toplamı | E | Kendi kanalı | Sabit kendi kanalı | Sabit RGB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 63 / 40 | 754 / 497 | 754 / 500 | 754 / 500 | 0 / 0 | 0 / 0 |
| Shield | 78 / 92 | 1.722 / 2.909 | 1.752 / 2.909 | 1.752 / 2.909 | 54 / 5 | 54 / 5 |
| Hazel | 75 / 78 | 1.047 / 1.051 | 1.106 / 1.115 | 1.106 / 1.115 | 43 / 33 | 43 / 33 |
| Aspen | 82 / 69 | 1.306 / 1.570 | 1.462 / 1.643 | 1.462 / 1.643 | 55 / 41 | 55 / 41 |
| Olive | 90 / 85 | 1.386 / 1.174 | 1.502 / 1.281 | 1.502 / 1.281 | 55 / 23 | 55 / 23 |
| Plum | 78 / 88 | 2.598 / 2.171 | 2.681 / 2.220 | 2.681 / 2.220 | 70 / 28 | 70 / 28 |

## Denetim

[Sayısal kayıt](evidence/endspan.json) her yolun girdilerini, V3 sabit kenarlarını ve yol başına sonuçları saklıyor. Özetler toplam, koyu, açık ve hareket eden kanal bazında ayrı. Bir kodu aşma sayımında tolerans 10⁻¹⁰ kod. E ve E₊ doğrudan toplanıyor. Tamsayı uçlu bu deney kesirli bir başlangıç, değişen geçmiş, hareketli görüntüler veya donanım davranışı için bir sınır vermiyor.

[Altı test](test_endspan.py) küçük tamsayı yollarını tam saydı, alt küme karşı örneğini, koşu uçlarını, kanal ayrımını ve girdi düzenini denetledi. V3’ün yalıtılmış orta satırı ayrıca tek satırlık kontrolle karşılaştırıldı. [Kod](endspan.py) dosya yazmadan tüm hesabı tekrarlar. Yeni kayıt üretmek için son komuta --write eklenebilir.

```sh
source /workspace/scratch/env.sh
nice -n 13 taskset -c 1 python3 -B test_endspan.py
nice -n 13 taskset -c 1 python3 -B endspan.py
```

Kayıt SHA-256 değeri `e37c4b10d518a202642215210868878d180519ec2149ca362912960b2a6697b3`.
