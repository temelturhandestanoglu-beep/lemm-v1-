# Odak • Koyu zeminde 2.304 çizgi koşulu

**Arc, Bow ve Span ilk 192 koşulda sıfır olay verdi. Daha geniş çizgi deneyinde üçünde de renk sıçramaları görüldü.** Arc, 15 Odak adayı arasında en az olay üretti. Yine de V3’ün sabit kaldığı geçişlerde 72 renk ve 126 çizgisiz yüzey olayı oluştu. Bunlar sırasıyla 70 ve 92 farklı koşula yayıldı.

## Normal akış

Her hücrede ilk sayı iki çizgi renginin, ikinci sayı her çizginin boş yüzeyle karşılaştırılmasının sonucudur. İlk sütundaki küçük sınavda 18.432 / 36.864 geçiş var. Diğer sütunlar 221.184 / 442.368 geçiş içeriyor. İki sınavdaki ham sayılar doğrudan oran olarak karşılaştırılamaz.

| Yöntem | İlk 192 koşulda olay | 2.304 koşulda ham olay | FP16 → RGB8 olay | Yuvarlama sonrası tepe | Kötü koşul / 2.304 |
| --- | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| shield | 196 / 260 | 2114 / 3320 | 2862 / 4644 | 8 / 8 | 130 / 112 |
| solo | 16 / 40 | 0 / 0 | 274 / 380 | 3 / 3 | 578 / 540 |
| union | 24 / 38 | 0 / 0 | 334 / 348 | 4 / 3 | 648 / 602 |
| secant | 6 / 32 | 0 / 0 | 180 / 208 | 3 / 3 | 744 / 630 |
| plain | 54 / 122 | 0 / 0 | 458 / 672 | 5 / 4 | 836 / 974 |
| level | 44 / 90 | 0 / 0 | 354 / 510 | 6 / 4 | 528 / 620 |
| ratio | 52 / 78 | 0 / 0 | 394 / 638 | 5 / 4 | 734 / 796 |
| localfit | 60 / 84 | 0 / 0 | 418 / 556 | 5 / 3 | 772 / 822 |
| grad | 40 / 72 | 0 / 0 | 320 / 340 | 4 / 3 | 410 / 380 |
| track | 18 / 44 | 0 / 0 | 288 / 292 | 3 / 3 | 172 / 84 |
| tangent | 14 / 10 | 0 / 0 | 286 / 166 | 6 / 3 | 272 / 146 |
| firm | 20 / 8 | 0 / 0 | 366 / 676 | 7 / 6 | 790 / 976 |
| arc | 0 / 0 | 0 / 0 | 72 / 126 | 5 / 4 | 34 / 8 |
| bow | 0 / 0 | 0 / 0 | 100 / 140 | 5 / 4 | 36 / 4 |
| span | 0 / 0 | 0 / 0 | 98 / 188 | 5 / 4 | 46 / 8 |
| impulse | 4 / 0 | 0 / 0 | 180 / 212 | 4 / 3 | 714 / 608 |

İlk 192 koşulun FP16 → RGB8 değerleri dört kayıt grubundan geldi. [İlk üç aday](evidence/lines.json), [katsayı uyarlaması](evidence/lines_fit.json), [türev ölçüleriyle uyarlama](evidence/lines_grad.json) ve [karma adaylar](evidence/lines_mix.json) aynı ölçümleri kullanıyor. Önceki 192 koşulda V3 ve Shield’ın ortak ölçüleri hem normal hem de yalıtılmış akışta yeniden denetlendi. Geniş deneyin iki akışı, yönleri ve zeminleri için V3 ve Shield sonuçları ile koşul sayıları dahil 2.398 kayıt önceki sonuçlarla birebir eşleşti.

## Arc’taki sıçramalar nerede oluştu?

Arc’ın renk değişimi için koşul başına RMS değerlerinin ortalaması 1,5972 koddu. V3’te 2,4680, Shield’da 1,8780 koddu. Arc bu ortalamayı düşürürken 34 tekil koşulda V3’ün üstüne çıktı. En büyük yeni renk adımı 03 numaralı grenli zeminde, çapraz çizginin iç bölgesinde 5 koda ulaştı. Boş yüzeyle karşılaştırmada 126 olayın 94’ü dikey harekette görüldü. Yalıtılmış akışta bütün yöntemlerin yeni olay sayısı sıfırdı.

Arc’ın yuvarlama sonrasındaki 72 / 126 olayının 34 / 82’sinde ham aday adımı zaten bir kodu aşmıştı. V3 bu konumların hiçbirinde ham değerlerle sabit değildi. V3’ün yuvarlama sonrası sabit kaldığı konumları koruyarak adayın FP16 adımını atladığımızda 72 / 126 konumun tamamında doğrudan RGB8 sonucu da bir kodu aştı. Bu sayım yalnız aynı konumları kapsar.

## Deney düzeni

[İzlek’in çizgi deneyindeki](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/c8218a699fdf9bb989bb3fd869f29621757d1f08/arastirma/sade-v4/izlek/unseen.py) 12 zemin yeniden kullanıldı. Bu sahneler daha önce incelendiği için sonuçlar bilinen koşullardaki gerilemeleri gösterir. Odak’ın 15 adayına aynı sahneler ve sabit katsayılar uygulandı. Bu çalıştırmada katsayı seçimi yapılmadı.

Dört parlaklık düzeyi (7, 12, 17, 22) ve üç doku (gren, dalga, karo) var. Her zeminde dikey, yatay ve çapraz çizgiler, iki vekil ağ ve iki başlangıç fazı bulunuyor. Toplam 72 renk çiftinde 2126R + 7152G + 722B eşit. İzlenen merkezleri çizgi örtmüyor. Her zeminde 192 koşul, toplam 2.304 koşul var. Her koşulda önceki ve sonraki karelerdeki R−G ve B−G değerleri karşılaştırılıyor.

- **Renk** iki eş parlaklıktaki çizginin farkını ölçüyor. **Boş** her iki çizgiyi ayrı ayrı aynı çizgisiz yüzeyle karşılaştırıyor. Her hücrede renk / boş sırası kullanıldı.
- **Olay** V3’te iki renk farkı da sabitken adayda en az bir farkın bir koddan fazla değişmesidir. **Tepe** yalnız bu olaylar içindeki en büyük değişimdir. **Kötü koşul** aynı koşuldaki değişimin RMS değeri V3’ten yüksek olduğunda sayılır. Bir koşul birden çok olay içerebilir. Ölçüm toleransı 1e−10.
- Ham ölçüm doğrudan hesaplanan RGB değerlerinden gelir. Yuvarlanmış ölçümde önce FP16 depolama, sonra en yakın 8 bit RGB koduna yuvarlama yapılır. V3’ün sabit kaldığı örnekler iki hesapta farklı olabildiğinden sayıların farkı doğrudan FP16 etkisini vermez.
- Yalıtılmış akışta merkez ve geçmiş çizgisiz görüntüden alınıyor. Normal akışta ilk iki aşama çizginin gelişine tepki verebiliyor. Merkezde hareket vektörü sıfır, güven tam, yaş sıfır. Bu CPU deneyi oyun izini, fiziksel GPU süresini veya NVIDIA eşleşmesini ölçmez.

## Tekrar

Git deposunda `c8218a699fdf9bb989bb3fd869f29621757d1f08` nesnesi ile Python ve NumPy gerekir. `odak` dizininde çalıştırın.

```sh
python3 -B transfer.py --out /tmp/transfer.json
cmp evidence/transfer.json /tmp/transfer.json
```

[Betik](transfer.py) önceki deneyin kodunu ve sonuçlarını `git show` ile okur. Önce `unseen.py` ve `unseen.json` için sabit SHA-256 özetleri doğrulanır. Kalan deney dosyaları, doğrulanmış sonuç kaydındaki özetlerle karşılaştırılır. Eski deney geçici dizinde değişmeden çalışır. Odak yöntemleri yalnız merkezdeki giriş, ilk iki çıktı, geçiş sırası ve güven kaybını alır. Shield kendi karşılaştırma girdilerini korur. V3 çıktısı herhangi bir adayın girdisine veya geçmişine eklenmez.

[Sonuç dosyasında](evidence/transfer.json) dizi sırası `names` alanındadır. `normal` ve `isolated` altında `by_suite` yön ve bölgeyi, `by_bank` zeminleri ayırır. `worst_new` en ağır yeni olayın, `worst_step` ise V3’e göre en büyük RMS artışının koşulunu gösterir.
