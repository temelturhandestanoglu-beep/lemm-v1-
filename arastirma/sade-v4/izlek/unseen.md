## Bağımsız koyu zemin testi

**Eski üç çizgi dizisinde Tether'in ulaştığı sıfır olay sonucu yeni zeminlerde tekrarlanmadı.** Bu testteki 12 dizi katsayı seçimine girmedi. Aynı diziler gelecek çalışmalarda regresyon kontrolü olarak kullanılabilir. Sonuçlara bakarak seçilecek yeni bir yöntem için ayrıca değerlendirme verisi gerekir.

Sabit 245936 tohumu ile 7, 12, 17 ve 22 kodluk dört taban üzerine gren, dalga ve karo dokuları üretildi. Kenar aydınlatma farkı 9, 24, 58 veya 105 kod oldu. Renk, doku ve ışık birlikte değiştiği için tek bir etmenin bağımsız etkisi bu tablodan çıkarılamaz. Dikey, yatay ve çapraz hareket geometrileri korundu. 72 farklı RGB çiftinde 2126R + 7152G + 722B tam eşit. İki vekil model, iki başlangıç fazı ve her dizi için 192 normal + 192 yalıtılmış koşul var. Merkezde hareket vektörü sıfır. Bu nedenle Orbit ile Tether eşleşiyor.

Önce eski 192 normal ve 192 yalıtılmış koşulda referans kayıtların tüm ortak yöntem ve ölçüleri doğrulandı. Yeni 2.304 normal koşulda renk kıyası 221.184, çizgisiz zemin kıyası 442.368 geçiş içeriyor. İki renk ekseninde V3 sabitken adayda bir kodu aşan adım olay sayılıyor. Kötü koşul, aynı koşuldaki adım RMS değerinin V3'ü geçtiği durum. Tepe, yeni olaylar içindeki en yüksek değer. Her hücrede renk / çizgisiz zemin sırası korunuyor.

| Yöntem | Ham olay | FP16 → RGB8 olay | RGB8 tepe | RGB8 kötü koşul |
| --- | ---: | ---: | ---: | ---: |
| Shield | 2.114 / 3.320 | 2.862 / 4.644 | 8 / 8 | 130 / 112 |
| Anchor | 0 / 0 | 146 / 194 | 4 / 4 | 32 / 8 |
| Tether ve Orbit | 0 / 0 | 94 / 118 | 3 / 3 | 28 / 0 |
| Elastic | 0 / 0 | 80 / 108 | 5 / 4 | 24 / 4 |
| Pulse | 589 / 768 | 563 / 731 | 6 / 6 | 40 / 9 |
| Ripple ve Wake | 542 / 723 | 910 / 1.104 | 8 / 10 | 532 / 523 |
| Bank | 681 / 902 | 869 / 1.229 | 9 / 12 | 513 / 501 |

Tether'de normal akışta en çok renk olayı yatay geçişte (48), çizgisiz yüzeye göre en çok olay dikey geçişte (88) görüldü. En ağır renk sıçraması çapraz geçişte oluştu. Yalıtılmış akışta hiçbir yöntemde yeni olay görülmedi. Uzak kontrol piksellerinde V3, üç akışta da eşit kaldı.

**Ham ve yuvarlanmış sonuçların farkı iki etkiden geliyor.** Tether'in RGB8'deki 94 renk olayının 26'sında ve 118 çizgisiz yüzey olayının 64'ünde adayın adımı daha hamdayken bir koddan büyüktü. V3 hamda aynı konumların yalnız 2 ve 0 tanesinde sabit kaldı. FP16 adımını atlayıp doğrudan RGB8'e geçince, V3'ün sessiz sayıldığı konumlar sabit tutulduğunda 90 ve 118 olay aynı yerde kaldı. FP16 tek başına çözüm sunmuyor.

Tekrar için `izlek` dizininde `python unseen.py --root .. --candidate axis.py --out evidence/unseen.json`. Çıktı dizilerindeki sıra `names` alanından okunur. `by_suite` iç/kenar ayrımını, `by_bank` her diziyi, `worst_new` ve `worst_step` en kötü konumun koşulunu verir. Sıra dizi / geometri / bölge / yan / yön / model / başlangıç fazı ve yatayda renk çifti numarasıdır. Bu sonuçlar yalnız CPU benzetimine ait. Oyun, donanım maliyeti ve görsel kalite kararı için yeterli veri sunmuyor.

### Çapraz dört örnek

Merkezden dört satır ve dört sütun ötede bulunan dört noktanın her birinde yenilenen katkıdan kendi eski katkısı çıkarılır. RGB farklarının ortalaması alınır. Yalıtılmış deneyde çizgi yolunun dışındaki örnekler çizgisiz yüzeyden alınır. İki aşamalı hesabın komşu pikselleri için her yönde altı piksel korundu. Görüntü sınırında ilk ve son satır yinelenerek yansıtıldı. Eski dizi ve yeni 06 dizisi üzerinde her geometride iki modelle tam görüntüden hesaplanan değerler, sıkıştırılmış hesapla eşleşti. İlk 13 yöntemin iki modda kayıtlı 15.340 değeri, en kötü koşul kimlikleri dahil değişmedi.
