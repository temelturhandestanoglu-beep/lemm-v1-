# Drift 36 · Mast'a göre değişen yerler

**Spar, Yard ve Jib aynı 188 sıcak çizgi merkezinde ilk açık çıktı rengini değiştirdi.** Yalnız ikinci ağda, tek numaralı karede açılan bu merkezlerin 1→2 yaş geçişleri iyileşti. Üç rehber ve iki duruş zamanıyla 1.128 gözlem var. Bunlar aynı 188 yerin tekrarı. İlk ağda, taneli ve koyu zeminde, çift karede açılan çizgilerde veya sonraki yaşlarda Mast'a göre çıktı değişmedi.

[Deney planı](SPAR36-PLAN.md) · [Mast kaydı](evidence/drift35a_review.json) · [Yeni kayıt](evidence/drift36a_review.json) · [Ölçüm](driftlocal36.py) · [Yerel karşılaştırma](evidence/driftlocal36.json) · [Sınamalar](test_driftlocal36.py)

Güç 3,00. Bu çalışma Drift'in açılmış geliştirme koşullarını kullanıyor. [İlk bağımsız ölçüm](DRIFT34.md) Pinion'undu. 12 koşulu önceki 52 ile toplamadık.

## Kazanç ve kayıp

Her yöntemde işaretli artık e, aynı dünya merkezindeki olay çıktısı eksi kendi örtücüsüz RGB8 eşidir. Hareket enerjisi ‖e(a+1)−e(a)‖². İzde mutlak RGB toplamı, renkte R−G ve B−G artıklarının kareleri kullanıldı. Aşağıdaki ilk üç sütun Mast karşısında kurtarılan toplamı verir. Üçünde de bu ölçülerde Mast'a göre kötüleşen merkez-yaş ya da merkez-adım sayısı sıfır. Son iki sütun V3'e göre aynı yerdeki hareket farklarının ayrı işaretli kısımlarının büyüklüğüdür.

| Aday | İz, kod | Renk, kod² | Hareket, kod² | V3'e göre kurtarılan | V3'e göre eklenen |
|---|---:|---:|---:|---:|---:|
| Spar | 14.181 | 246.081 | 147.511 | 1.549.881 | 675.165 |
| Yard | 12.622 | 243.618 | 131.724 | 1.542.603 | 683.674 |
| Jib | 10.542 | 233.475 | 105.132 | 1.532.851 | 700.514 |

V3'ün altında veya ona eşit olan bir Mast adımını V3'ün üstüne çıkaran yeni örnek yok. Yine de 984.120 geçişte Spar 121.137, Yard 121.178, Jib 121.443 kez V3'ten kötü. Bunların 91.131'i taneli, 26.687'si koyu zeminde. İnce çizgide kalan sayılar sırasıyla 3.319, 3.360 ve 3.625. En büyük kayıp ikinci ağda taşan rehberle geç duruşta dünya (143,101), açılış 9, yaş 2→3, kare 10→11. Enerji üçünde ve Mast'ta 677, V3'te 6. Önceden kalan fark **+671 kod²**.

Doğru rehberli erken duruşta ikinci ağın (218,119) noktasında yaş 1→2, kare 17→18, Mast 269, Spar 17, Yard 20, Jib 32, V3 22 kod². Bu örnekte üç aday da Mast'a göre en yüksek kazancına ulaşıyor. Jib aynı yerde V3'ten hâlâ 10 kod² daha yüksek.

## Hangi olaylar değişti?

* V3 olay çıktısında iki karşıt renk bileşeni sabitken bir kodu kesin aşan **4.783** sıçramanın konum ve zaman maskesi Mast ile üç adayda birebir aynı. Yeni ya da silinen sıçrama yok.
* Aynı açılışlı 3×3 temiz çevrenin parlaklık aralığını bir koddan fazla aşan ve V3'te güvenli olan 1.221 işaretin 474'ü giderildi. Yeni işaret yok. Kalan 747 işaretin 471'i çizgi, 222'si taneli, 54'ü koyu zeminde. Giderilen 474 işaret üç yöntemde de aynı adresler. Hepsi ilk yaşta. Her rehberde erken duruşta 58, geç duruşta 100. Dünya adreslerini tekilleştirince 100 nokta kalıyor.
* Örtücüsüz eşte 1.180.944 merkez-yaşın hiçbirinde Mast'a göre RGB8 değişmedi. V3 ile kıyaslandığında 1.178.370 merkez-yaş farklı. Dolayısıyla etkiyi V3'e geri döndürdüğümüz sonucuna varamayız.

## Kırmızı hatasının yönü

İyileşen 1.128 örnekte üç adayın da kırmızı artığı Mast'a göre ters işaretli. Kırmızı ve mavinin mutlak hatası örneklerin tamamında küçülüyor. **Yeşil mutlak hata 1.105 örnekte büyüyor.** B−G mutlak hatasının arttığı örnek sayısı Spar'da 168, Yard'da 114, Jib'de 107. Toplam karşıt renk kazancı her kanalda kazanç anlamına gelmiyor.

| Yöntem | Kırmızı artık karesi toplamı | Yeşil | Mavi | R−G artığı ters işaretli | R−G sıfıra indi |
|---|---:|---:|---:|---:|---:|
| Mast | 238.855 | 451 | 6.374 | — | — |
| Spar | 5.162 | 4.407 | 1.028 | 366 | 686 |
| Yard | 13.960 | 4.819 | 851 | 1.045 | 66 |
| Jib | 32.498 | 5.030 | 824 | 1.108 | 7 |

**Dünya (221,159)**, ikinci ağ, doğru rehber, erken duruş. Kare 11→12, ekran (197,159). Mast ve üç yeni yöntemin temiz eşi iki karede de (231,232,191), V3'ünki (236,230,192).

| Yöntem | İlk olay RGB | İlk artık | Artığın RGB adımı | Olayın (R−G, B−G) adımı | Enerji |
|---|---|---|---|---|---:|
| V3 | 233,233,192 | −3,3,0 | 1,0,0 | 1,0 | 1 |
| Mast | 246,231,193 | 15,−1,2 | −16,4,−1 | −20,−5 | 273 |
| Spar | 229,230,192 | −2,−2,1 | 1,5,0 | −4,−5 | 26 |
| Yard | 227,230,192 | −4,−2,1 | 3,5,0 | −2,−5 | 34 |
| Jib | 225,229,192 | −6,−3,1 | 5,6,0 | −1,−6 | 61 |

Burada V3'ün R−G adımı +1. V3 rengi sabit olmadığı için büyük hareket kazancı sıçrama sayacını değiştiremez. Kırmızının temiz eşin öte yanına geçmesi, ilk artım modelinin geçerli alanını başka renk ve yönlerde ayrıca sınamayı gerektiriyor.

## Tekrar

```sh
nice -n 15 taskset -c 0 python3 -B -m unittest -v test_driftlocal36
nice -n 15 taskset -c 0 python3 -B driftlocal36.py /workspace/scratch
```

İkinci komut iki eski çalışmanın ham bloklarını, günlüklerini, yöntem ve hazırlık dosyalarını, puanlarını ve inceleme özetlerini SHA-256 ile doğrular. V3'ü iki çekimde bayt düzeyinde eşler. Dünya, ekran, maske, olay ve yaş toplamlarını eski puanla sınar. Yerel kaydı yeniden hesaplayıp baytlarını karşılaştırır. `--record` yalnız yeni dosya açar. JSON içinde `records[koşul].compared[yöntem]` altında `surfaces`, `events` ve `signs` bulunur. Değişen olay adresleri hedef yaş, dünya x, y, açılış karesi sırasındadır. Taşma değerleri 10.000 ile ölçeklidir. `sample` on iki koşulun her birinde (221,159) adresinin altı yaşını verir.
