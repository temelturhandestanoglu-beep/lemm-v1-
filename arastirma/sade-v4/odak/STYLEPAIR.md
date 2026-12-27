# Stil başına N1 ve N3 hatası aynı anda düşebilir mi?

**Evet, X ve Q etki alt sınırları birleşik eğitim kümesinde uygulanırsa.** Signed için tek bir 22 katsayılı çözüm, üç stilin her birinde N1 ve N3’ü V3’e göre düşürdü. Her stilde X ve Q’ya olan uzaklıklar da V3’ten daha büyük kaldı. Aynı sonuç [yedi hesaplama aşamasının](lockfit.py) tamamında elde edildi. En dar birleşik pay, X uzaklığında 0,000498 kod. Renk kaybı sürüyor.

**Önceki orantılı veya eşit X ve Q sınırları her stile ayrı uygulanırsa bu üç doğrusal uzayda ortak çözüm yok.** Genişletilmiş 25 katsayılı uzayda bile yalnız orantılı X ve Q şartlarını eklemek, en kötü karesel ihlali en az 0,03168 kod² yapıyor. Sonuç ham çıkışa ve aynı ölçüm uzayına ait. Sonraki sınırlama aşamasını tek başına veya başka özelliklerle kurulan modelleri kapsamıyor.

Bu çalışma yalnız 3,00 düzeyinde aynı sahnenin 96 eğitim bölgesini kullandı. Dışarıda tutulan bölgeler, hareket, gölgelendirici ve gerçek cihaz davranışı ölçülmedi. Bu nedenle bulgular örnek dışı başarım veya sürüm uygunluğu göstermiyor.

## Signed tanığı

X giriş, P ve Q sırasıyla ilk ve ikinci ara görüntüler. Y çıkış. N1, N3, X ve Q sütunları Y’nin o görüntüye RMS uzaklığıdır. Birim 8 bit koddur. V3 kıyas değerleri kendi sürekli CPU çıktısına aittir ve aşamalar arasında sabittir.

| Eğitim stili | Hesap | N1 | N3 | X | Q |
| --- | --- | ---: | ---: | ---: | ---: |
| Standard | V3 | 7,596866 | 4,256395 | 13,870332 | 1,791376 |
| Standard | Signed, RGB sınırlı | 7,566032 | 4,245094 | 13,980183 | 1,880524 |
| Natural | V3 | 7,754831 | 4,087312 | 14,174573 | 1,923878 |
| Natural | Signed, RGB sınırlı | 7,735825 | 4,075800 | 14,231303 | 2,093623 |
| Cinematic | V3 | 7,050289 | 3,234404 | 13,814622 | 1,686985 |
| Cinematic | Signed, RGB sınırlı | 7,027520 | 3,218618 | 13,877648 | 1,857116 |

Birleşik koşullar N1 ≤ 7,46, X ≥ 14,03 ve Q ≥ 1,94. Son iki sütun, üç stil içinde V3 hatasından sağlanan en küçük düşüşü gösterir. Değerlerin pozitif olması her stilde iyileşme demektir.

| Aşama | N1 | X | Q | N3 | En az N1 düşüşü | En az N3 düşüşü |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Ham | 7,457606 | 14,035894 | 1,978860 | 3,870002 | 0,006476 | 0,009503 |
| RGB sınırlı | 7,449247 | 14,030498 | 1,946665 | 3,872659 | 0,019006 | 0,011301 |
| Korumalı | 7,449272 | 14,030521 | 1,946703 | 3,872657 | 0,018991 | 0,011320 |
| FP16 | 7,449247 | 14,030498 | 1,946667 | 3,872660 | 0,019001 | 0,011307 |
| FP16 korumalı | 7,449272 | 14,030522 | 1,946713 | 3,872662 | 0,019008 | 0,011333 |
| FP16 → RGB8 | 7,453902 | 14,032547 | 1,964690 | 3,881482 | 0,014279 | 0,003154 |
| FP16 → RGB8 korumalı | 7,454072 | 14,032713 | 1,964859 | 3,881317 | 0,014222 | 0,003414 |

[Kayıtta](evidence/stylepair.json) `trials.signed.pooled` ve `trials.signed.no_loss` aynı son katsayılara ulaştı. Her dizinin ilk öğesi başarısız denemedir. Son öğe `weights`, `measures`, `loss`, `labels`, `violations` ve `passed` içerir. Aşağıdaki tamsayıları 8192’ye bölün. İlk 16 ağırlık [Grove’daki ACTIVE](groveplan.py) sırasındadır. Son altı değer P−X için [Signed](sprigfit.py) eğimleridir. Kırılma noktaları −24, −6, 0, 6 ve 24 kod. Bütün eğimler [0,1] aralığındadır.

```text
-15369 -14080 2348 -3036 3748 129 -1074 -4333
2832 -1065 892 1703 -848 -3720 3078 27693
457 1834 1803 1617 373 1129
```

Ham formül Y = Q + g·1 + C(d), C(d) = d − ort(d)·1. g, X, P ve Q’dan hesaplanan ortak parlaklık terimidir. d, her kanalda Signed eğrisiyle ölçülen değişimdir. Eğimler kanal başına bu eğrinin tekdüzeliğine aittir. Son RGB çıktısında tonun, renk uzunluğunun veya kareler arası kararlılığın korunmasını garanti etmez. Doğrudan dilimleri toplayıp sonra kanal ortalamasını çıkaran ayrı işlem sırası ile matris hesabının yedi aşamadaki en büyük RMS farkı 1,78 × 10⁻¹⁵ kodun altındaydı.

**Renk bedeli.** Q ve N3’ün zaten aynı olduğu 76.719 pikselin 29.981’inde sürekli ve 17.227’sinde FP16 → RGB8 çıktıda ‖(R−G,B−G)‖ uzunluğu Q’ya göre azaldı. [Glade Joint 7,46 eğitim kaydında](GLADE-PLAN.md) sayılar 2.558 ve 1.446 idi. Bunlar 10⁻⁹ kod toleranslı uzunluk sayaçlarıdır. Olay, yön hatası veya algısal kayıp sayısı olarak yorumlanamaz.

## Hangi kısıt engel oluyor?

[Stylebound](STYLEBOUND.md) ve [Stylejoint](stylejoint.py) önceki çalışmada ortak katsayılar altında birleşik N3’ü en aza indiriyordu. Burada her stilde iki ayrı hata üst sınırı var. Üç uzay aynı 16 ortak parlaklık terimini kullanıyor. Signed altı renk dilimi, [Soft](arborfit.py) üç yumuşak renk doğrultusu, birleşim bu dokuz renk doğrultusunun tümünü kullanıyor. Uygunluk için bir katsayı vektörü üç stile aynı şekilde uygulanmalı.

Aşağıdaki beş durumda her stilin N1 ve N3 hatası kendi V3 değerini aşmamalı. Hepsinde birleşik koşullar da doğrudan veya stil sınırlarının kareli ortalaması üzerinden sağlanmalı.

- `pooled` yalnız birleşik eğitim bütçelerini ekler.
- `no_loss` ayrıca her stilde X ve Q etkisinin V3’ten düşmemesini ister.
- `effects` X ve Q’yu stilin RMS(Q−X) değerine orantılı dağıtır. N1’in 7,46 sınırı birleşiktir.
- `relative` aynı etki dağılımına ek olarak N1’in 7,46 sınırını her stilin RMS(Q−N1) değerine orantılı dağıtır. V3 ile bu sınırın küçüğü geçerlidir.
- `equal` üç bütçeyi de her stilde doğrudan uygular. N1 için V3 koşulu yine geçerlidir.

| En kötü ihlalin alt sınırı, kod² | Signed | Soft | Birleşim |
| --- | ---: | ---: | ---: |
| Birleşik | −0,11382 | −0,08777 | −0,12962 |
| Her stilde V3 etkisi de korunsun | −0,11382 | −0,08777 | −0,12962 |
| Yalnız X ve Q orantılı | +0,07450 | +0,08041 | +0,03168 |
| Üç bütçe orantılı | +0,21585 | +0,21693 | +0,17191 |
| Üç bütçe eşit | +0,71590 | +0,74861 | +0,68558 |

Pozitif sayı, ham hesapta eşitliğe izin verilse bile ortak bir çözümü dışlar. Eğim ve katsayı sınırları bu hesapta serbest bırakıldığı için bunları sonradan eklemek olanaksızlığı gidermez. Negatif alt sınır tek başına olurluluk kanıtı vermez. Kayıttaki `certificates` her hücrede ayrıca serbest katsayılardan doğrudan hesaplanan bir üst sınır içerir.

**Gerçek hesap.** İlk iki senaryoda ham en büyük ihlali küçültüp 1/8192 adımına yuvarladık. Her denemede ham kısıt ile yedi aşamadaki en kötü değer arasındaki farkı bir sonraki iç sınırda telafi ettik. Kabul sınırları aynı kaldı. Signed ve birleşim iki denemede tüm koşulları sağladı. Birleşimin sürekli N1 / X / Q / N3 değerleri 7,449345 / 14,032102 / 1,951550 / 3,870949. Soft’un son katsayısı için 0,125 ve 0,375 mutlak sınırlarının ikisinde de dört denemede yedi aşamayı geçen bir tanık bulunmadı. Bu son arama başarısızlığı Soft’un olanaksızlığına kanıt oluşturmaz.

## Matematiksel denetim

Her kısıt gᵢ(w) ≤ 0. Üst sınırda hata karesinden sınır karesi, alt sınırda bunun tersi alındı. Ortak v = [w,1] için gᵢ(w) = vᵀMᵢv. Negatif olmayan ve toplamı 1 olan λ katsayılarında en büyük ihlal, ağırlıklı toplamdan küçük olamaz. Toplam matrisin katsayı bloğu pozitif tanımlıysa kare tamamlama ile bu toplamın en küçük değeri doğrudan bulunur.

Ağırlıklar tamsayılara yuvarlanıp toplamlarıyla yeniden normalize edildi. Dokuz pozitif alt sınırda L tabloda verilen değer olmak üzere ΣλᵢMᵢ − L·eeᵀ matrisinin pozitif tanımlılığı, son koordinat vektörü e ile sınandı. [Testler](test_stylepair.py) ikinci derece formların ondalık değerlerinde tam kesirli Schur elemesi uygular. Kesinlik yalnız bu temsil içindir. JPEG çözme, Gram matrisi oluşturma ve eşik hesabı çift duyarlıkta yapıldı.

**Tanısal gevşetme.** Sırayla bir bileşeni tamamen serbest bıraktık. İlkinde dokuz renk terimi ortak kalırken her pikselin parlaklığı, ikincisinde 16 parlaklık terimi ortak kalırken her pikselin sıfır ortalamalı rengi serbest. Her stil için serbest alanı N1−Q, N3−Q, X−Q hedeflerinin ilgili bileşenlerine izdüşümü ve bunların tümüne dik tek bir kalıntı uzunluğu temsil ediyor. Bu üç hedefe ve sıfıra uzaklıklar aynen korunur. `relaxed` bölümünde her iki gevşetmenin beş koşulunda da tüm form değerleri negatif olan birer nokta saklandı. Bu noktalar hedef bilgisine ve stil başına ayrı serbest alanlara dayandığından uygulanabilir tahminler değildir. Olanaksızlık iki bileşenin de belirtilen ortak özelliklerle sınırlandırıldığı hesap içindir.

## Kapsam ve tekrarlama

[Ölçüm programı](stylepair.py) sabit JPEG özetlerini doğrular. Üç stilin her birinde (2i+j) mod 4 = 0 olan 32 eğitim bölgesinin 108 × 108 iç piksellerini kullanır. V3 yalnız kıyas eşiğini belirler. [V3 komşuluğu](../koruma/quiet/quiet.py) için X’te gereken tek piksellik çerçeve aynı 120 × 120 eğitim bölgesinin içinde kalır. Formüle stil adı, V3 veya NVIDIA çıktısı girmez. Eğitimdeki hedefler ve V3’ten türetilen sayısal sınırlar katsayı seçimini etkiler.

Odak dizininde ilk Python komutu bütün tanıkları eğitim JPEG’lerinden üretir. Sonraki iki komut görüntülere gereksinim duymadan kayıtlı matrisleri, kısıtları, eğimleri ve bozulma denemelerini denetler. Piksel düzeyinde yedi aşamanın bağımsız yeniden hesabı için ilk komut gerekir.

```sh
source /workspace/scratch/env.sh
DATA=/workspace/scratch/data
taskset -c 0 python3 -B stylepair.py "$DATA"
taskset -c 0 python3 -B stylepair.py
taskset -c 0 python3 -B test_stylepair.py
```
