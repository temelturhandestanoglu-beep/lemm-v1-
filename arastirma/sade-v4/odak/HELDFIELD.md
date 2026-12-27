# Heldfield · Yeni dönüş ağırlığı üçüncü adımı ne kadar izliyor?

[Ön kayıt](HELDFIELD-PLAN.md) bfa5330 ile sabitlendi. [Üreteç ve ölçüm](heldfield.py), [birim testleri](test_heldfield.py) ve [koşul kayıtları](evidence/heldfield.json) aynı 72 koşulu kapsıyor. Ağırlıklar 0ed1ca5 durumundan alındı. Yeni eğitim ya da katsayı seçimi yapılmadı.

**guard.turn, önceki geçerli turn/0.25'e göre ortalama RGB hatasını ve ters yön sayısını azalttı. Ayrıntı hatası arttı.** İyileşme en çok çevresel ışık ile çapraz yansımada görülüyor. Önceki dönüş çözümüne göre 18 koşulda RGB RMS, 30 koşulda ayrıntı hatası daha yüksek. V3'e karşı bu sayılar 46 ve 38. V3'ten düşük toplu RMS birkaç büyük hatanın azalmasıyla, çoğu koşulda daha yüksek hata ile aynı anda görülebiliyor.

## FP16 ardından RGB8

Tüm hatalar 0–255 kod biriminde. RMS her kanaldaki farkın karesi üzerinden, ayrıntı ise parlaklık hatasının iki eksendeki bir piksellik farkları üzerinden hesaplanır. Tepe tek bir kanalın mutlak hatasıdır. En kötü RMS bütün bir koşulu ölçer.

| Yöntem | RGB RMS | Mutlak ortalama | Ayrıntı | Tepe | En kötü RMS | Ters / yönü tanımlı | Etkin hedefte sessiz |
|---|---:|---:|---:|---:|---:|---:|---:|
| Q | 6,1286 | 3,3660 | 3,3545 | 39 | 19,1771 | 0 / 0 | 169794 |
| V3 | 4,6620 | 2,3749 | 2,9767 | 39 | 15,0920 | 79 / 121243 | 48551 |
| Shield | 3,9723 | 1,9618 | 2,4920 | 32 | 10,1591 | 13263 / 160230 | 9564 |
| Aspen | 4,8340 | 2,7220 | 2,5152 | 36 | 14,7325 | 20067 / 138914 | 30880 |
| Olive | 4,6712 | 2,5905 | 2,1787 | 38 | 13,0052 | 18608 / 148369 | 21425 |
| Plum | 4,6718 | 2,5582 | 2,2212 | 43 | 14,0431 | 21909 / 142790 | 27004 |
| fixed/0.25 | 4,6017 | 2,5701 | 2,3567 | 36 | 12,4349 | 15263 / 144111 | 25683 |
| turn/0.25 | 4,5938 | 2,5624 | 2,3284 | 36 | 12,4423 | 14877 / 144756 | 25038 |
| turn/1 | 4,1719 | 2,3543 | 2,4612 | 30 | 10,0864 | 4543 / 145012 | 24782 |
| guard.turn | 4,3814 | 2,4603 | 2,4082 | 33 | 11,3450 | 9711 / 143957 | 25837 |

turn/1 eğitimde 105 koşulun 22'sini ihlal etmişti. Burada olumsuz kontrol olarak yer alıyor. guard.turn, fixed/0.25 ve turn/0.25 o 105 koşulu geçmişti. Shield toplu RMS, Olive ayrıntı hatası bakımından daha düşük değerler verdi. V3'ün sessiz kaldığı etkin hedef sayısı guard.turn değerinden yüksek olduğundan ters sayıları paydalarıyla okumak gerekli.

guard.turn için en yüksek RMS `ambient/1/edges`, en yüksek ayrıntı hatası 8,5918 ile `focus/1/dots`. Tek kanal tepesi `ambient/1/dots` iç alanının sıfırdan sayılan 2. satır, 1. sütunundaki yeşil kanalda. Yönü tanımlı piksellerde ortalama kosinüs turn/0.25 için 0,6284, guard.turn için 0,7075. Toplam 225792 pikselin 55998'inde saklama sonrası R = Q. Bunlar ters veya sessiz sayılmaz. Hesap `fieldscore.measure` ile aynı FP64 iç çarpım işaretine dayanır. Dike çok yakın yönler yuvarlamaya duyarlıdır.

## Hangi dönüşümler etkili oldu?

Aile başına 18 koşul. Tablo sütunlarında eski çözüm turn/0.25 ve yeni guard.turn yan yana. Her iki işlem de aynı X, P ve Q ile başlar.

| Dönüşüm | Eski RMS | Yeni RMS | Eski ayrıntı | Yeni ayrıntı | Yeni ters / tanımlı |
|---|---:|---:|---:|---:|---:|
| Çevresel ışık | 7,1359 | 6,7290 | 1,4562 | 1,3792 | 559 / 55186 |
| Keskinleştirme | 3,1497 | 3,1535 | 3,5953 | 3,7231 | 859 / 11553 |
| Parlama | 4,1273 | 4,1324 | 2,5513 | 2,7076 | 5843 / 42099 |
| Çapraz yansıma | 2,5568 | 2,1178 | 0,3596 | 0,3214 | 2450 / 35119 |

Sürekli kutu çıkışında eski ve yeni RMS sırasıyla 4,5793 ve 4,3746. Yalnız FP16'da 4,5806 ve 4,3750. Ayrıntı hatası aynı sıralamayla sürekli çıkışta 2,3322 ve 2,4305, FP16'da 2,3378 ve 2,4309. Bu ödünleşim RGB8'e yuvarlamadan önce de var.

## Deneyin kapsamı

Her dönüşüm altı tohumla ve üç farklı başlangıç görüntüsüyle sınandı. Görüntüye üç kez aynı işlem uygulandı. Pozlama ve güç eğrisi, binom bulanıklığından yerel fark, renkli radyal ışık ile yerel kontrast ve kanallar arası ağırlıklı yansıma dört ayrı aileyi oluşturuyor. Keskinleştirme terimi `ρx(1−x)tanh(8(x−B(x)))` için 0 < ρ < 1. Düzeltme yerel farkla aynı yönde ve büyüklüğü x(1−x) ile sınırlı. Parlama aşamasında da sınırlı yerel düzeltmenin ardından beyaza doğru kanal bazında karışım var. Çapraz yansıma pozitif ağırlıklı dışbükey karışım. Hiçbirinde üç çağrı arasında nicemleme yapılmadı.

Adaylar `fieldscore.show` üzerinden temiz çift ve tam güvenle çağrıldı. Dönüş çıktıları ayrıca düzleştirilmiş özelliklerden ve özgün kutu yordamından yeniden hesaplandı. Kontroller kendi çıktı kurallarıyla ölçüldü. `fieldscore.centre` ile dört piksel kenar payı çıkarıldı. Y, R ve Q aynı saklama biçimine çevrildi. Kayıtta her girdinin FP64 özeti, tek koşul ölçümleri ve gruplar var. Aynı dönüşümün üç başlangıcı ortak parametreler taşır. Işık ile doku birbirinden bağımsız sınanmadı. Sonuçlar gerçek oyun, NVIDIA eşleşmesi, zaman içi kararlılık veya ürün kabulü hakkında karar vermez.

## Yeniden çalıştırma

Projedeki NumPy ve SciPy ortamında bu dizinden çalıştırın. İlk komut kaynakları, girdileri ve toplu ölçümleri doğrular. İkinci komut altı testi çalıştırır. Üçüncüsü tüm yöntemleri yeniden ölçer ve kayıt dosyasını yeniler.

```sh
taskset -c 3 python3 -B heldfield.py
taskset -c 3 python3 -B test_heldfield.py
taskset -c 3 python3 -B heldfield.py --rerun
```
