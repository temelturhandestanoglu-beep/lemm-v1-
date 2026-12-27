# Drift 35 · İlk iki yaşta sıcak çizgi rengi

**Pinion'un ikinci ağda erken duruşla birlikte görülen üç zamansal kaybı, 16.402 merkezin yalnızca 405'ini oluşturan sıcak çizgilerde yoğunlaşıyor.** Doğru vektör de kaybı taşıyor. Üç rehberde aynı 391 çizgi merkezinde beş adımın toplamı V3'ten kötü, yalnız yedisinde üçü birden iyi. Karşılaştırma, [Drift 30](DRIFT30.md) için daha önce açılmış [kayda](evidence/drift31_score.json) dayanıyor. Bu, güç 3,00 için sonradan yapılan bir tanı. Yeni sınav, ağ yürütmesi ya da kabul ölçütü eklenmedi.

## Aynı dünya konumunda ne değişti?

Her yöntem kendi örtücüsüz eşiyle karşılaştırılır. Altı açık yaşın her birinde işaretli RGB8 kod farkına `e = olay − eş` diyelim. Bir adımın enerjisi `‖e(a+1)−e(a)‖²`. Tablolarda artı işareti Pinion'un **V3'ten yüksek** enerji harcadığını gösterir. Her satır 82.010 merkez-adımı içerir. Asıl zamansal RMS için her yöntemin enerjisini ayrı ayrı 246.030'a bölüp karekökünü almak gerekir. Burada kod² farkları toplanabilir.

| Ağ B, erken duruş | Koyu 7.061 | Taneli 8.936 | Çizgi 405 | Tüm merkezler |
|---|---:|---:|---:|---:|
| Doğru | −8.999 | −24.191 | +43.392 | +10.202 |
| Önden taşan | −2.287 | −27.974 | +42.924 | +12.663 |
| Eksik | −9.050 | −25.916 | +43.386 | +8.420 |

Duvarın koyu kesimi RGB (10,16,23), taneli bölgeler (g+11,g,g+17), tek piksellik sıcak çizgiler (252,203,164). Renk ve çizgi geometrisi birlikte değiştiği için yalnız doygunluğa neden payı verilemez. Açılan yer, açılış karesi ve altı yaştaki sıralama tüm koşullarda aynı. Üç rehber bağımsız üç örneklem sayılmaz. Aynı 2.025 çizgi adımının 575'inde üçünde birden kayıp, 128'inde üçünde birden kazanç var.

En yüksek tek artış üçünde de **koyu** sınırda. Dünya (74,101), açılış karesi 2, yaş 2→3, kare 3→4. Pinion artığı (0,0,0) iken (−11,−15,−13) oluyor. V3'ün değişimi (0,−1,0). Fark +514. Çizgide en yüksek doğru rehber farkı +272. Dünya (221,159), ekran (197,159), kare 11→12. Pinion (15,−1,2) → (−1,3,1), V3 (−3,3,0) → (−2,3,0). Toplam kaybı açıklayan bölge ile tekil tepeyi birlikte izlemek gerekiyor.

## Açık yaş ve kamera saati

İlk görünür kare yaş 1. Yaş a→a+1 adımının hedef karesi açılış karesine a eklenerek bulunur. İlk duruş 9. karede. Örtücüler bundan sonra da hareket eder. Doğru rehberde tüm merkezler için dağılım aşağıdaki gibi.

| Kamera | 1→2 | 2→3 | 3→4 | 4→5 | 5→6 | Toplam |
|---|---:|---:|---:|---:|---:|---:|
| Hedef en geç 8 | +3.661 | +3.749 | +1.228 | −715 | −1.392 | +6.531 |
| 8→9 | −2.071 | +381 | +112 | +213 | −72 | −1.437 |
| Her iki kare durgun | +22.902 | +574 | −5.342 | −6.792 | −6.234 | +5.108 |
| Tümü | +24.492 | +4.704 | −4.002 | −7.294 | −7.698 | +10.202 |

Taşan ve eksik rehberde de duruşa giriş toplamı Pinion lehine (−657, −1.438). Buna karşılık ilk yaş geçişinin toplamı +28.011 ve +23.833. Duruşa girişle **ilk kez o karede açılmak** farklı olaylar. Doğru rehberde 9'da açılan merkezlerin sonraki beş adım toplam farkı +2.218.

## Vektörü değiştirmek neyi açıklıyor?

Hareket sırasında müdahale maskesinde doğru geri vektör (+3,0), ön katmandan taşan (−7,−2), eksik (0,0). İkizlerde her yöntemin örtücüsüz çıktısının baytları eşit. Aynı merkez ve yaşta doğru rehberle atılan artık adımı u, müdahalenin bu adıma etkisi h ise yöntem başına enerji değişimi `2u·h + ‖h‖²`. Pinion değişiminden V3 değişimini çıkarınca aşağıdaki farklar elde edilir.

| İlk açılış grubu | Merkez | Doğru rehberde Pinion−V3 | Taşanın ek etkisi | Eksiğin ek etkisi |
|---|---:|---:|---:|---:|
| Vektöre müdahale edilen konum | 1.932 | +418 | +2.360 | −886 |
| Hareketli, konumu seçilmemiş | 5.148 | +660 | +264 | −896 |
| Duruştan itibaren açılan | 9.322 | +9.124 | −163 | 0 |
| Tümü | 16.402 | +10.202 | +2.461 | −1.782 |

Taşan rehber Pinion enerjisini 5.854, V3'ü 3.393 artırıyor. Çizgide aynı değişimler yalnız +104 ve +572. Eksiğin çizgiye net ek etkisi −6. Önceki girdilerin etkisi komşudan veya geçmişten gelebilir. Örneğin iki durağan kare arasındaki 54.196 adımın 63'ünde Pinion, 172'sinde V3 artık adımı taşan rehber geçmişiyle değişiyor. Duruştan sonra yeni vektör hatası eklenmiyor.

## Ortak renk hatası ve ilk iki faz

Tek numaralı karelerde açılan 188 çizgi merkezinin beş adımı doğru rehberde +36.742, çiftte açılan 217'ninki +6.650. İlk grubun Pinion ortalama artığı ilk üç yaşta [14,49 | −0,18 | 2,27] → [1,88 | 5,85 | 0,04] → [0 | 0 | 0]. İkinci yaşta 180/188 tam **(2,6,0)**. Aynı artık çiftte açılan 217/217 konumun ilk yaşında görülüyor. Tekte açılanların ilk geçişinde şunlar ölçüldü.

| Yöntem | Kırmızı | Yeşil | Mavi | Toplam | Renk payı |
|---|---:|---:|---:|---:|---:|
| V3 | 2.853 | 1.978 | 1.342 | 6.173 | %10,19 |
| Pinion | 30.006 | 6.988 | 1.021 | 38.015 | %86,98 |

Ortak parlaklık ekseni (1,1,1). Renk enerjisi, üç ikili kanal farkının kare toplamının üçte biri. Kalan enerji parlaklık ekseninde. Bu RGB kodundaki ortogonal ayrım algısal ışık ölçüsü sağlamaz. Ayrıca adımların ortalaması ū ise `Σ‖u‖² = n‖ū‖² + Σ‖u−ū‖²`. İlk terimin Pinion enerjisindeki payı %99,04. Bu ikinci ayrım yön tutarlılığını gösterir, renk payıyla toplanamaz.

Çizginin olay ve eş baytlarında Shuttle ile Pinion tüm 12 koşulda aynı. Doğru rehberle B geç duruşta da çizgi kaybediyor (+26.472), toplam −73.187. Erken→geç duruşla çizgi enerjisi Pinion'da 53.986→54.784, V3'te 10.594→28.312. Aynı çizgide A erken duruş 12.116'dan 2.135'e düşüyor. **Hipotez** ilk açık fazın eksik katkı kestirimi bu renk ve ikinci ağda sistematik kırmızı artığı bırakıyor. Öbür fazda yeşil ağırlıklı artığa geçilmesi pahalı. Çıkış izleri iç hesapta hangi dalın sorumlu olduğunu kanıtlamaz. Bunu ayırmak için gelecekte aynı konumda ilk fazı ters çevirip, çizgi rengi ile genişliğini ayrı değiştirerek ölçmek gerekir. Artık açılış fazını izlemiyorsa bu açıklama zayıflar.

## Ara yaşları düzeltmenin sınırı

İlk ve son RGB artıklarını sabitleyelim. Tek kanalda k geçiş boyunca iki uç arasındaki uzaklık d tamsayı olsun. Sadece toplamları sabitlenmiş iki işaretli adım arasında en az iki kod fark varsa büyükten küçüğe bir kod aktarmak kare toplamını düşürür. Bu nedenle ideal eşit dağılımda `q, r = divmod(d,k)` için en düşük enerji `(k−r)q² + r(q+1)²`. Ayrı kanallarda ve konumlarda toplanır. Sürekli gevşetmede sınır `d²/k`. Hesapta gelecek biliniyor, RGB kutusunun ve ağın izin verdiği adımlar serbest bırakılıyor. Bu nedenle taban iyimser.

| B erken çizgi | 1 ve 3 sabit, ilk iki adımın tabanı | 1 ve 6 sabit, beş adımın tabanı | Gerçek V3 beş adım | Yerel olarak V3'ü aşması zorunlu merkez |
|---|---:|---:|---:|---:|
| Doğru | 24.720 | 10.622 | 10.594 | 281 / 405 |
| Taşan | 24.770 | 10.638 | 11.166 | 281 / 405 |
| Eksik | 24.720 | 10.622 | 10.614 | 281 / 405 |

Doğru rehberde sürekli beş adım tabanı 9.865,6. **28 kod² farkla aşım tamsayı koşuluna bağlı.** Taşanda toplam açısından zorunlu aşım çıkmıyor. Üçünde de yalnız ikinci yaşı düzeltmek çizginin V3 düzeyine dönmesine yetmez. Bu sonuç tüm yüzeylerin toplamını veya uçları değiştiren bir yaklaşımı sınırlamaz. Son yaş artığını büyütüp adımları küçültmek iz bırakabileceğinden ilk açık renk hatasını düşürürken son yaş yakınsamasını ayrıca denetlemek gerekir.

## Denetim

[Betik](driftloss35.py), [yedi sınama](test_driftloss35.py) ve [sayısal kayıt](evidence/driftloss35.json) birlikte okunabilir. Python ve NumPy ile odak dizininden çalıştırılır.

```sh
python3 -B -m unittest -v test_driftloss35
python3 -B driftloss35.py /workspace/scratch/drift31a/run
```

İkinci komut eski iki ham ağı, günlükleri ve giriş kimliklerini SHA-256 ile doğrular. Tüm yöntem bloklarını kontrol eder, üç yöntemin [eski özetini](evidence/drift31_review.json) ham veriden yeniden kurar, hareket toplamlarını yaş yaş karşılaştırır ve tanı kaydını bayt düzeyinde eşler. Ham dizin yoksa ilk komut sabit kayıt ve sentetik kontrolleri çalıştırır. `--record` yalnız özet dosyası henüz yoksa yeni kayıt açar. JSON'da `opening` açılış gruplarını, `clock` gerçek kamera geçişlerini, `line_endpoint` uçları sabitlenmiş sınırları içerir. `alt_early.same` içindeki diziler doğru, taşan, eksik sırasındadır. Kesişen gruplar ayrı bakışlardır.
