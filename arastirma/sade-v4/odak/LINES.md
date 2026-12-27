# İnce çizgiler ve komşu rengi

**Üç aday da normal akışta gerilediği koşullar yüzünden eleniyor.** Secant, V3 sabitken en az yeni renk sıçramasını üretti. Buna karşılık 192 koşulun 92'sinde renk adımlarının RMS değeri V3'ten büyüktü. Odak grubundaki Solo, [Eksen'de aynı adla denenen](../eksen/solo.py) yöntemden farklı bir formül kullanıyor.

## Hareketli çizgi

Koyu merkeze hiç değmeyen bir çizgiyi iki ayrı renkte ve çizgisiz yüzeyle birlikte izledik. **Renk** eş parlaklıktaki iki çizginin tam farkını, **boş** her rengin çizgisiz yüzeyle farkını ölçüyor. Tablodaki her çift **renk / boş** sırasındadır.

Her koşulda R−G ve B−G farklarının ardışık karelerdeki değişiminin RMS değerini hesapladık. Ortalamada 32 dikey, 128 yatay ve 32 çapraz koşul eşit ağırlık taşıyor. Kötü koşullarda bu RMS değeri V3'ü aşıyor. Yeni adım için V3'te iki eksenin de sabit kalması ve adayda en az bir eksenin bir kodu aşması gerekiyor. [Önceki ölçümdeki](../omuz/FILAMENT.md) 10⁻¹⁰ kod toleransını koruduk.

| FP16 → RGB8 | Ortalama RMS | Kötü koşul / 192 | Yeni adım | Yeni adımın tepesi | Tüm adımların tepesi |
| --- | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,5264 / 1,5520 | 0 / 0 | 0 / 0 | — | 19 / 16 |
| Shield | 2,0356 / 1,3045 | 0 / 0 | 196 / 260 | 7 / 5 | 21 / 18 |
| Solo | 2,3579 / 1,4680 | 66 / 54 | 16 / 40 | 2 / 2 | 19 / 18 |
| Union | 2,3775 / 1,4769 | 70 / 74 | 24 / 38 | 2 / 2 | 20 / 18 |
| Secant | 2,5119 / 1,5473 | 92 / 68 | 6 / 32 | 2 / 2 | 21 / 18 |

Renk testinde 18.432 geçişin 11.932'sinde, boş yüzeyde 36.864 geçişin 24.738'inde V3 sabitti. Shield'ın yeni adımlarından 86 / 78'i iki kodu da aştı. Üç adayın bütün yeni adımları tam iki koddu. Solo'da 12 / 40, Union'da 16 / 38 ve Secant'ta 6 / 32 olay Shield'ın sıçrama üretmediği konum ve zamanlarda ortaya çıktı.

| Ham kod | Ortalama RMS | Kötü koşul / 192 | Yeni adım | Yeni adımın tepesi |
| --- | ---: | ---: | ---: | ---: |
| V3 | 2,4858 / 1,5126 | 0 / 0 | 0 / 0 | — |
| Shield | 1,9893 / 1,2492 | 0 / 0 | 124 / 144 | 6,0717 / 3,9766 |
| Solo | 2,3345 / 1,4315 | 68 / 62 | 0 / 0 | — |
| Union | 2,3575 / 1,4434 | 80 / 76 | 0 / 0 | — |
| Secant | 2,5011 / 1,5217 | 108 / 88 | 0 / 0 | — |

Ham ölçümde V3'ün sabit kaldığı geçiş sayısı 11.284 / 22.560 oldu. Yuvarlama hem adımın büyüklüğünü hem de V3'ün sabit kaldığı örnekleri değiştirebiliyor. Üç adayın RGB8'deki yeni adımlarının **tamamında** V3 ham değerde hareket ediyordu. Aynı konum ve zamanda adayın ham adımı Solo'da 8 / 22, Union'da 4 / 16, Secant'ta 0 / 12 kez bir kodu aştı. Secant'ın altı yeni renk adımının ham tepe değeri 0,4050 koddu. Bu denetimde [İzlek'teki](../izlek/stage.md) Shield sayıları da tekrarlandı. 196 / 260 yeni adımın 178 / 248'i hamda da bir kodu aştı.

**Yalıtılmış akışta** çizginin yolu dışındaki girdiler ve geçmiş çizgisiz yüzeyden alındı. Aynı 192 koşulda beş yöntemin de iki karşılaştırmada, ham ve yuvarlanmış renk adımları sıfırdı. Normal akışta çizgi, merkezdeki ilk iki katkıyı değiştirebiliyor.

## Doku ve komşu rengi

[Doku deneyinde](../eksen/terrain.py) merkez, birinci ve ikinci katkılarıyla birlikte sabit kaldı. İki vekil model, 219 parlaklık düzeyi, dört ton, dört renk çifti ve dokuz komşu düzeni kullandık. Üç aday da 63.072 eş parlaklık takasında ve 126.144 boş yüzey karşılaştırmasında merkez rengini korudu. Yalnız merkezden hesaplanan düzeltme için bu beklenen sonuçtu.

| Boş yüzey | Sabit V3 | Shield'da yeni fark | Üç adayın her birinde |
| --- | ---: | ---: | ---: |
| Ham, tüm düzenler | 69.456 | 1.532 | 0 |
| FP16 → RGB8, tüm düzenler | 84.650 | 1.744 | 0 |
| FP16 → RGB8, 32 kod doku ve tek komşu | 9.020 | 592 | 0 |
| FP16 → RGB8, 32 kod doku ve iki komşu | 5.750 | 1.018 | 0 |

Son iki satır ikinci satırın alt kümeleridir. Burada tek karedeki fark ölçülür. Çizgi deneyindeki zaman adımlarıyla toplanamaz.

## Tekrar

Odak dizininde Python 3 ve NumPy ile çalıştırın.

```sh
python3 -B lines.py --candidate model.py --out evidence/lines.json
```

Betik, 384 çizgi koşulunda ve dokuz yüzey düzeninde V3 ve Shield ölçülerini [Eksen kayıtlarıyla](../eksen/evidence) tek tek doğrular. V3'ü karşılaştırma için ayrıca hesaplar. Çizgi deneyinde boş V3 girdisinin yerine yapay değer verildiğinde aday çıktısının değişmediğini de denetler. Geçmişe yalnız ilk iki katkı yazılır.

[Sonuç dosyasında](evidence/lines.json) diziler `names` sırasındadır. `groups` toplu sonuçları, `regions` yön ve bölge ayrımını, `terrain` doku genliği ve değişen komşu sayısını, `sha256` kullanılan girdilerin özetlerini içerir. Bu CPU deneyleri önceki geliştirme örneklerini tekrarlar. Oyundaki görünürlük, kare süresi veya gecikme hakkında kanıt sağlamaz.
