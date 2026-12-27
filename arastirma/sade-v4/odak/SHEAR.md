# Yerel eğim yaklaşımında son görüntü

[Ön kayıt](SHEAR-PLAN.md) · [Üç çözüm](shear25.py) · [Altı yaş ve beş geçiş](evidence/shear25stats.json) · [Derleme sayımı](evidence/shear25cost.json)

Etkin güç 3,00. İki ağda aynı dört sahne, 768 yeni yazılımsal Vulkan karesi. Sütunlar mutlak iz toplamını ve zamansal hata değişiminin kareleri toplamını gösterir. Her iki büyüklük için de düşük daha iyi.

|Düz yüzey|V3|Bridge|Shear|Gain|Ridge|
|---|---:|---:|---:|---:|---:|
|30 A|24993 / 6312|6873 / 6538|20700 / 42041|8401 / 8360|19545 / 39534|
|30 B|15356 / 10734|7302 / 7825|22809 / 58910|8332 / 8643|22630 / 58021|
|60 A|13155 / 1366|2987 / 2890|7732 / 16309|3392 / 3297|7660 / 16157|
|60 B|4841 / 2967|4777 / 4315|10674 / 23562|4059 / 3317|10658 / 23538|

Ham N eğimini kullanmak ilk ve ikinci artımın bütününü doğru kurmaya yetmedi. Bir ara artımın daha düşük hatası, iki katkı ve görüntü dönüşümünden sonraki RGB8 hatasını sınırlamıyor. Normalleştirilmiş Gain, 60 B'de Bridge'i geçti. Aynı koşulda V3'ün hareket toplamı hâlâ düşük. Diğer üç koşulda Gain her iki ölçümde de Bridge'in gerisinde. Doku ve ışık koşullarında üçü de Variance ile aynı. Ek hesap maliyeti de var. Üçü de elendi. Bütün eşler ve destek dışı çıktılar Variance ile karşılaştırıldı.

```
python3 -B shear25.py "$ORCHARD" "$SHEAR"
python3 -B -c "import transportstats as t,shear25 as s;t.main(s,'shear25stats')" "$ORCHARD" "$WEIGHT" "$SHEAR"
python3 -B phasecost.py --out shear25cost "$SHEAR"
```
