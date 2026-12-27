# 16 × 16 sınırında ve kare geçişinde iki ayrı renk riski

**Reach ve Witness, ikinci ağın düz 30 koşulunda Cadence'e göre 319 yeni renk sıçraması üretti.** Hepsi ilk açık yaştan ikinci yaşa geçişte, hedef yuva 0 iken oldu. Bu adımların tamamında her RGB kanalı en çok bir kod oynadı. İki kanal ters yönde değişince aralarındaki fark iki kod sıçrayabildi.

Aynı koşulda iki eksende de grup sınırında uzamsal hata arttı, içeride azaldı. Buna karşılık yeni zamansal sıçramalar sınırda yoğunlaşmadı. Yalnız işlem grubunun kenarlarını değiştirmek zaman içindeki sorunun büyük kısmını yerinde bırakır.

[Ölçüm](blockrisk25.py) · [Yedi test](test_blockrisk25.py) · [Tüm yön, yaş, yuva ve tepe kayıtları](evidence/blockrisk25.json) · [Konum seçimleri](REACH-PLAN.md)

## Aynı adımları karşılaştırmak

Önceki beş geliştirme kaydının iki vekil ağı ve dört koşulu kullanıldı. Her yöntem için sekiz koşulda toplam 208.268 merkez ve beşer adım var. A birinci, B ikinci ağ. Olaylı RGB8 görüntüsüne E, aynı yöntemin olaysız eşine F, işaretli artığa D = E−F diyelim. Renk ölçüsü (R−G, B−G). Farklar tamsayıya genişletildikten sonra alındı.

Olay ve artık yolları için ayrı ayrı, V3'ün bütün RGB kanallarının veya iki renk farkının sabit kaldığı ardışık adımlar seçildi. Sütunlarda önce bu adımlarda sıfırdan farklı hareket sayısı, ardından mutlak değeri bir kodu aşan hareket sayısı var. Bir veya birkaç kanalda eşiği aşmak aynı adımda bir kez sayılır. Paydalar olayda RGB için 573.757, renk için 588.444. Artıkta RGB için 573.742, renk için 588.430.

| Yöntem | Olay RGB | Olay renk | Artık RGB | Artık renk |
|---|---:|---:|---:|---:|
| V3 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Variance | 34342 / 394 | 37117 / 2488 | 34340 / 395 | 37117 / 2489 |
| Bridge | 28493 / 394 | 31301 / 1718 | 28491 / 395 | 31301 / 1719 |
| Relay | 22043 / 394 | 24851 / 1351 | 22041 / 395 | 24851 / 1352 |
| Cadence | 20731 / 394 | 23539 / 1351 | 20729 / 395 | 23539 / 1352 |
| Reach | 18530 / 394 | 21338 / 1670 | 18528 / 395 | 21338 / 1671 |
| Witness | 18477 / 394 | 21285 / 1670 | 18475 / 395 | 21285 / 1671 |

Reach ve Witness'ta sıfırdan farklı adımların sayısı azalırken büyük renk adımları arttı. V3 sabitken altı karşılaştırmanın hepsindeki en yüksek RGB adımı B aydınlanmada (378, 210) konumunda 6 kod. En yüksek renk adımı aynı koşulda (349, 197) konumunda 7 kod. İkisi de kare 7, ikinci açık yaş, yuva 1. Olay ve artık yolları bu iki tepede eşleşti.

B düz 30'da V3 renk sabitken bir kodu aşan olaylar Cadence'te 7, Reach ve Witness'ta 326. Yalnız ilk→ikinci yaşın hedef yuva 0 grubunda 3.828 sabit adımın sırasıyla 4 ve 323'ü bu eşiği aştı. Eş adımlarda iki yöntemin de eklediği sayı 319, giderdiği sayı 0. Örnek konum (58, 57), ikinci yaş, kare 2, renk değişimi (−1, −2). Olaylı çıktı ve artıkta sayılar aynı.

Bu eklemelerin konumunu ayrıca denetledik. x veya y koordinatı 16'ya bölündüğünde 0 ya da 15 kalanını verenler sınırın iki yanındaki pikseller. Seçili geçiş ve yuvada bu piksellerde 70/849 (%8,24), diğerlerinde 249/2979 (%8,36) yeni adım var. Bu sınıflama aşağıdaki uzamsal çift ölçümünden ayrıdır.

## Grup sınırı boyunca uzamsal hata

[Centerstats](centerstats.py) ile aynı açılma karesine sahip yatay veya düşey iki bitişik merkez tek kez eşleştirildi. x satırı soldan sağa, y satırı yukarıdan aşağıya fark alıyor. Bir çiftin sağ veya alt ucunun ilgili koordinatı 16'nın katıysa çift sınırı geçiyor. Diğerleri içeride. Hücreler altı yaş ve üç kanalda **sınır / iç** RMS değerleri. Ölçülen fark D(sağ)−D(sol) veya D(alt)−D(üst). Böylece olaysız eşteki doku farkı işaretli olarak çıkarıldı. Olayın ve olaysız eşin kendi kenar enerjileri de JSON içinde bulunuyor.

| Ağ ve koşul | Yön | V3 | Variance | Bridge | Relay | Cadence | Reach | Witness |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| A Düz 30 | x | 0,2866 / 0,0972 | 0,2404 / 0,1313 | 0,2259 / 0,0889 | 0,2274 / 0,0939 | 0,2274 / 0,0939 | 0,2274 / 0,0939 | 0,2274 / 0,0939 |
| A Düz 30 | y | 0,0393 / 0,0419 | 0,0729 / 0,0797 | 0,0262 / 0,0368 | 0,0444 / 0,0433 | 0,0444 / 0,0433 | 0,0444 / 0,0433 | 0,0444 / 0,0433 |
| A Işık | x | 1,7201 / 1,4446 | 0,7851 / 0,6556 | 0,7851 / 0,6556 | 0,7851 / 0,6556 | 0,7851 / 0,6556 | 0,7851 / 0,6556 | 0,7851 / 0,6556 |
| A Işık | y | 1,5325 / 1,6591 | 0,7006 / 0,7492 | 0,7006 / 0,7492 | 0,7006 / 0,7492 | 0,7006 / 0,7492 | 0,7006 / 0,7492 | 0,7006 / 0,7492 |
| A Düz 60 | x | 0,3261 / 0,1232 | 0,2830 / 0,1745 | 0,2456 / 0,1102 | 0,2447 / 0,0910 | 0,2447 / 0,0910 | 0,2447 / 0,0910 | 0,2447 / 0,0910 |
| A Düz 60 | y | 0,0287 / 0,0361 | 0,1092 / 0,1124 | 0,0454 / 0,0426 | 0,0380 / 0,0285 | 0,0380 / 0,0285 | 0,0380 / 0,0285 | 0,0380 / 0,0285 |
| A Doku 30 | x | 1,6375 / 1,6011 | 0,5828 / 0,5322 | 0,5828 / 0,5322 | 0,5828 / 0,5322 | 0,5828 / 0,5322 | 0,5828 / 0,5322 | 0,5828 / 0,5322 |
| A Doku 30 | y | 1,7975 / 1,7729 | 0,5976 / 0,5818 | 0,5976 / 0,5818 | 0,5976 / 0,5818 | 0,5976 / 0,5818 | 0,5976 / 0,5818 | 0,5976 / 0,5818 |
| B Düz 30 | x | 0,4847 / 0,1354 | 0,1652 / 0,1000 | 0,1615 / 0,0967 | 0,1610 / 0,0857 | 0,1615 / 0,0855 | 0,1757 / 0,0812 | 0,1757 / 0,0807 |
| B Düz 30 | y | 0,0516 / 0,0600 | 0,0548 / 0,0648 | 0,0507 / 0,0565 | 0,0507 / 0,0508 | 0,0532 / 0,0505 | 0,0812 / 0,0459 | 0,0849 / 0,0456 |
| B Işık | x | 1,1877 / 0,9357 | 0,4667 / 0,3870 | 0,4667 / 0,3870 | 0,4667 / 0,3870 | 0,4667 / 0,3870 | 0,4667 / 0,3870 | 0,4667 / 0,3870 |
| B Işık | y | 0,9437 / 1,0874 | 0,3865 / 0,4231 | 0,3865 / 0,4231 | 0,3865 / 0,4231 | 0,3865 / 0,4231 | 0,3865 / 0,4231 | 0,3865 / 0,4231 |
| B Düz 60 | x | 0,4707 / 0,1490 | 0,1998 / 0,1659 | 0,1834 / 0,1325 | 0,1593 / 0,1010 | 0,1593 / 0,0994 | 0,1705 / 0,0831 | 0,1705 / 0,0827 |
| B Düz 60 | y | 0,0517 / 0,0547 | 0,1014 / 0,1083 | 0,0717 / 0,0754 | 0,0497 / 0,0469 | 0,0537 / 0,0455 | 0,0609 / 0,0372 | 0,0591 / 0,0364 |
| B Doku 30 | x | 1,2873 / 1,1272 | 0,9344 / 0,6715 | 0,9344 / 0,6715 | 0,9344 / 0,6715 | 0,9344 / 0,6715 | 0,9344 / 0,6715 | 0,9344 / 0,6715 |
| B Doku 30 | y | 1,1269 / 1,2667 | 0,6806 / 0,8093 | 0,6806 / 0,8093 | 0,6806 / 0,8093 | 0,6806 / 0,8093 | 0,6806 / 0,8093 | 0,6806 / 0,8093 |

B düz 30'un x yönünde 639 sınır çifti ve 9.819 iç çift, y yönünde 648 sınır ve 10.092 iç çift var. Sınırı on altı farklı piksel konumundan geçirip çift başına düşen enerjiyi sıralayınca, Reach ve Witness için iki eksende de asıl grup sınırı birinci. B düz 60'ta x yönünde ikinci, y yönünde birinci. Aynı çizgilerde V3 ve diğer yöntemlerde de farklı büyüklükte hata bulunduğundan bu sıralama tek başına çizginin nedenini kanıtlamıyor.

Cadence ile karşılaştırıldığında Reach ve Witness'ın eşleştirilmiş uzamsal farkları yalnız B düz 30 ve B düz 60'ta değişti. B düz 30 y yönünde Reach, 3.888 sınır çifti ve yaş birleşiminin 52'sinde, 60.552 iç birleşimin 89'unda farkı değiştirdi. Witness için sayılar 59 ve 85. Karşılaştırmada Cadence'in aynı adresteki kenar farkı çıkarıldı. Bu iki koşulda sınırdaki artık farkının tek kanal tepesi iki yöntemde de 1 kod.

Tüm koşullarda en büyük sınır−iç RMS farkı V3 için B düz 30 x yönünde +0,3493. Diğer altı yöntemin her birinde B doku 30 x yönünde +0,2629. Sınırdaki tek kanal tepesi A ışık x yönünde V3 için (191, 104) ile sağı arasında 13 kod. Diğer altı yöntemde (95, 202) ile sağı arasında 12 kod. Her iki çift de ilk açık yaşta.

## Yeniden doğrulama

On ham dosyanın SHA-256 özetleri ve her yöntem dizisinin ayrı özeti önceki beş sabit kayda karşı doğrulandı. Her yaşın kanal hata toplamları ve beş geçişin hareket enerjisi tekrar hesaplandı. Plum tekrarları ve sonraki deneylerin olaysız eşleri önceki kayıtla bayt düzeyinde karşılaştırıldı. Yuva, açılma karesi ile yaşın toplamından hesaplanıp eski işaretlerle doğrulandı. Dizi satırları uzamsal ölçülerde 1–6. yaşları, adımlarda 2–6. hedef yaşları, iki sütun sırasıyla yuva 0 ve 1'i gösterir. Konum ve kare sıfır tabanlı.

```sh
taskset -c 1 python3 -B blockrisk25.py
taskset -c 1 python3 -B test_blockrisk25.py
taskset -c 1 python3 -B blockrisk25.py --check "$ORCHARD" "$WEIGHT" "$TRANSPORT" "$RELAY" "$REACH"
```

İlk iki komut depodaki kaydı ve birim testlerini denetler. Son komut sırasıyla Orchard, gözlem ağırlığı, girdi taşıma, Relay ve Reach yakalamalarındaki base.bin ile alt.bin dosyalarını kullanarak tüm ölçümü yeniden hesaplar. İlk üretimde `--write` kullanıldı. Sonuçlar örtücü öncesi kareleri, saklı sahneleri, gerçek ağları veya fiziksel GPU'yu kapsamıyor.
