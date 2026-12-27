# Common/16’da P adımının kaynağı

**İki değişiklik de P hareketindeki saklanmış RGB olaylarını azalttı. İkisi de önceki eğitim denetiminde kaldı.** Maviye bağlı üç katsayıyı yarıya indirmek diğer iki harekette de RGB olaylarını azalttı. Ortak kod kararını değiştirmek P’de daha fazla olay giderdi, Q ve ters yönde olay sayısını artırdı.

[İşlemci tanısı](sprigphase.py) ve [tam kayıt](evidence/sprigphase.json) yalnız 3,00 düzeyinde [Common/16’nın son turunu](SPRIGJOINT.md) kullanır. Yeni eğitim, aday seçimi ve ayrılmış sahne ölçümü yapılmadı. V3 yalnız ölçümde karşılaştırma için kullanıldı.

## 388 olayın ayrımı

P’nin tek kanalı bir kod değişirken X ve Q sabit. [Önceki bankanın](test_nullprobe.py) 32.768 merkezinde altı yön tarandı. FP16 → RGB8 sonrasında V3’ün üç kanalı da aynı kalan 162.170 adreste Common/16’nın en büyük kanal adımı 388 kez bir kodu aştı. Bu 388 olayın tamamında iki uçta da istenen renk farkları tam karşılandı.

`h = floor(255Q + 255e + ½)` kanal başına hedeftir. Her kanalın e değeri P−X’e altı parçalı doğrusal bir işlev uygulanarak bulunur. Saklanan kodlar k, hedefin R−G ve B−G farklarına ulaştığında `k = h + c·(1,1,1)` biçimindedir. Her olayın iki ucunda da tamsayı c, kutuya yansıtılan y için `ortalama(255y − h)` değerine en yakın tamsayılardan biriydi.

| Karar | Negatif | Pozitif | Toplam |
| --- | ---: | ---: | ---: |
| Bir h kanalı ile c aynı yönde birer kod | 191 | 166 | 357 |
| h aynı, c tek başına iki kod | 14 | 17 | 31 |

İlk grupta değişen kanal 10 kez R, 13 kez G, 334 kez B. P’nin mavi kanalı hareket ettiğinde toplam 365 olay var. Dolayısıyla ikinci gruptaki 31 olayın tamamı da mavi P adımına ait. Renk adımının en çok bir kod olması mutlak RGB adımını sınırlamıyor.

## İki ayrı karşı deney

- **Mavi** yalnız parlaklık hesabındaki `b_curve_b`, `t_curve_b`, `a_dark_b` katsayılarını tam yarıya indirir. İndisler sıfırdan başlayarak 3, 12 ve 14. Başka katsayıya dokunulmadı ve tekrar yuvarlama yapılmadı.
- **Faz** yalnız [birlikte kod seçimindeki](cell.py) ikincil RGB uzaklığının başvurusunu değiştirir. 255y’nin her kanalından `½ × (h_B − (255Q_B + 255e_B))` çıkarılır. Böylece mavi hedefin yuvarlama farkı ortak kod kararına girer. Renk hedefi, kutu ve kazanan kodu taşıyan ortak kesir için ilk y korunur.

Tahminlerin Common/16’ya uzaklığı, adım öncesi bankada kanal başına RMS olarak Mavi için 1,71252, Faz için 0,05633 koddur. Tabloda sıralama P / Q / aynı kanalda ters yön. Ham ve saklanan renkte V3’ün iki renk farkı sabit, saklanan RGB’de üç kanalı da sabit. Eşik en büyük mutlak adımın bir kodu aşmasıdır.

| İşlem | Ham renk | Saklanan renk | Saklanan RGB | RGB giden | RGB yeni |
| --- | ---: | ---: | ---: | ---: | ---: |
| Common/16 | 9 / 17 / 18 | 0 / 0 / 0 | 388 / 179 / 258 | — | — |
| Mavi | 4 / 13 / 17 | 0 / 0 / 0 | 156 / 150 / 183 | 338 / 66 / 132 | 106 / 37 / 57 |
| Faz | 13 / 16 / 16 | 0 / 0 / 0 | 125 / 181 / 263 | 328 / 27 / 43 | 65 / 29 / 48 |

Saklanan renk sabitken P’deki RGB olayları Common/16, Mavi ve Faz için 31, 0 ve 53. V3 maskesi kaldırılınca üç işlemde de Q ve ters yönde bir kodu aşan renk adımları var. Sıfır sonuç yalnız tablodaki alt küme için geçerlidir.

## Eski eğitim denetimi

Önceki 96 eğitim bölgesi faz 0’da tekrar okundu. Üç stilde toplam 1.119.744 merkez var. Yedi aşama ham, izdüşüm, korumalı, FP16, korumalı FP16, saklanan ve korumalı saklanan. Her aşamada her stilin N1 ve N3 hatası V3’ten düşük, X ve Q uzaklığı V3’ten yüksek olmalı. Ayrıca birleşik N1, X, Q için eski 7,46 / 14,03 / 1,94 sınırları [aynı işaretli kare farkı](stylepair.py) üzerinden denetlendi. Her aşamada 12 stil koşulu ve 3 birleşik koşul var.

| İşlem | Saklanan birleşik N1 | X | Q | N3 | Stil geçişi | Birleşik geçiş | Bütün aşamalar |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Common/16 | 7,456371 | 14,036251 | 1,961408 | 3,882937 | 84/84 | 21/21 | Geçti |
| Mavi | 7,440143 | 13,978288 | 1,925778 | 3,907368 | 49/84 | 7/21 | Kaldı |
| Faz | 7,454745 | 14,034706 | 1,964450 | 3,887428 | 78/84 | 21/21 | Kaldı |

Mavi’de birleşik X ve Q her aşamada yetersiz. Natural stilinde X, Q ve N3, Cinematic’te N1 her aşamada kaldı. Standard’da ham N1, sonraki altı aşamada N3 kaldı. Faz’da yalnız iki saklama aşamasında, üç stilin de N3 hatası V3’ün üstüne çıktı.

| Saklanan N3 | Standard | Natural | Cinematic |
| --- | ---: | ---: | ---: |
| V3 | 4,256395 | 4,087312 | 3,234404 |
| Common/16 | 4,254501 | 4,086061 | 3,230311 |
| Mavi | 4,290944 | 4,161495 | 3,173694 |
| Faz | 4,257026 | 4,089820 | 3,238423 |

[Kayıtta](evidence/sprigphase.json) her aşamadaki dört RMS değeri stil stil saklandı. `failed` çiftlerinde ilk indis aşamayı, ikinci indis önce üç stilin N1, X, Q, N3 sütunlarını, ardından birleşik N1, X, Q sütunlarını gösterir. Common/16’nın önceki ölçüleri 10⁻¹⁰ içinde doğrulandı.

## Tekrarlama

[Altı test](test_sprigphase.py) katsayıları, özdeşliği, 400 kutuda bağımsız tamsayı taramasını, olay ayrımını, eğitim sınırlarını ve adım sayılarını doğrular. Son komut dokuz sabit eğitim görüntüsüyle tüm sayıları tekrar hesaplar. Görüntü dizini verilmezse kayıt doğrulanır ve adım sınavı tekrarlanır. Yeni kayıt üretmek için görüntü dizininden sonra `--write` eklenir.

```sh
source /workspace/scratch/env.sh
taskset -c 2 python3 -B -m unittest -v test_sprigphase
taskset -c 2 python3 -B sprigphase.py /workspace/scratch/data
```
