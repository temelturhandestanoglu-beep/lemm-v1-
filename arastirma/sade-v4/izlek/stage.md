## Shield 3.00'da yerel renk sıçramasının kaynağı

CPU benzetiminde Eksen'in 192 normal koşulunu yeniden oynattık. V3 ve Shield'ın her koşulda her iki karşılaştırma için ham ve FP16 → RGB8 sonuçlarını önceki kayıtlarla doğruladık. V3 yalnız ölçümde yer aldı. Gözlenen koyu piksele çizgi değmiyor. Renk testi eş parlaklıktaki iki farklı çizginin, boş yüzey testi her çizgiyle çizgisiz görüntünün farkını ölçüyor. Bu ikinci test tek renkli düz duvar deneyiyle karıştırılmamalı.

V3'te R−G ve B−G adımları sıfırken Shield'da en az biri bir kodu aştığında yeni olay sayıldı. Zaman, çizginin ortasının geçişine göre ölçüldü. +1 karesi yatayda çizginin çekildiği, dikey ve çaprazda temasın sürdüğü kare.

| Ölçü | Renk | Boş yüzey |
| --- | ---: | ---: |
| Yeni olay / geçiş | 196 / 18.432 | 260 / 36.864 |
| +1 karesinde | 196 | 256 |
| +5 karesinde | 0 | 4 |
| A yenilenirken / B yenilenirken | 118 / 78 | 144 / 116 |
| Ham Shield'da da bir kodu aşan | 178 | 248 |
| Yalnız RGB8'e yuvarlanınca eşiği aşan | 18 | 12 |
| FP16 atlandığında aynı yerlerde kalan | 194 | 260 |

V3'ün sessiz kaldığı yerler bu tabloda yuvarlanmış ölçüme göre sabit tutuldu. V3 hamda renk olaylarının 94'ünde, boş yüzey olaylarının 108'inde sabitti.

### Aşama etkileri

Sıçramanın en büyük olduğu renk eksenini ve yönünü yuvarlanmış Shield belirledi. Eşitlikte R−G alındı. Her katkı bu yöne izdüşürüldü. Ortalama işaretli katkılar kod cinsinden birbirine eklenebilir. Eksi değer sıçramaya karşı çalışıyor.

| Katkı | Renk | Boş yüzey |
| --- | ---: | ---: |
| A | 0,0000 | −0,0004 |
| B | −0,0761 | −0,0406 |
| Son düzeltmenin tamamı | +2,4594 | +1,9205 |
| FP16 | +0,0001 | +0,0004 |
| RGB8 | +0,4534 | +0,5432 |
| Toplam | +2,8367 | +2,4231 |

Geçmişle güncel katkı arasındaki farkın son düzeltmeye etkisini ayırmak için yalnız bu hesabın geçmiş girdisini güncel katkıya eşitledik. İki çıktının çizgiler arası renk farkında bu etki sıçramadan önce 184 olayda bir kodu aştı, sıçrama karesinde 196 olayın tamamında 0,046 kodun altına indi. Boş kıyasında önce 244 olay bir kodu aştı, sonra 260 olay da 0,058 kodun altına indi. Ana sorun, iki aşama arasında geçmişe duyarlı düzeltmenin aniden sönmesi.

### Kontrollü müdahaleler

A, ilk aşamanın gerçekleşen RGB artışı. B, bu görüntü üzerindeki ikinci artış. Her müdahale yalnız gösterilecek kareye uygulanıyor. Geçmiş güncellemeleri ve diğer artışlar doğal akıştan alınıyor. Bir artışı sabitlemek diğer aşamayı yeniden çalıştırmıyor. Rakamlar müdahale sonrasındaki toplam olayları kapsıyor. Müdahaleler örtüştüğü için sayıları toplanamaz.

| Müdahale | Renk | Boş yüzey |
| --- | ---: | ---: |
| Shield | 196 | 260 |
| A çizgisiz akıştan | 552 | 852 |
| B çizgisiz akıştan | 68 | 118 |
| Geçmiş çizgisiz akıştan | 460 | 592 |
| A ve B çizgisiz akıştan | 0 | 70 |
| A, B ve geçmiş çizgisiz akıştan | 0 | 0 |
| Son düzeltme çizgisiz akıştan | 22 | 38 |
| Yalnız A ve B toplamı | 28 | 54 |
| Geçmiş girdisi güncel katkıya eşit | 22 | 8 |
| RGB farkı için ortalamanın mutlak değeri | 108 | 134 |
| RGB farkı için medyanın mutlak değeri | 94 | 78 |
| RGB farkı için üç kanalın ortak hareketi | 42 | 28 |

Denenecek yön, güncel katkı eksi kendi geçmişi olan δ için tepe değer yerine `max(0, min(δ), −max(δ))` kullanmak. İşaretler karışıksa ortak hareket sıfır. Bu ölçü eşiklere ve görüntünün doygunluğuna doğrudan dokunmuyor. Ancak renk deneyinde 32 eski olay kalırken farklı konumlarda 10 olay oluştu. Geçmiş etkisini tamamen sıfırlayan tanı kontrolünde bile 22 ve 8 olayın hepsi B yenilenirken oluştu. Yeni çalışmada B'nin renk tepkisi ve hızlı ışık değişimindeki iz birlikte izlenmeli. Bunlar tanı sonuçları. Oyun, donanım ve performans hakkında hüküm vermiyor.

Tekrar için `izlek` dizininde `python stage.py --root .. --candidate ../eksen/axis.py --out evidence/stage.json`.
