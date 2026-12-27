# Witness ve güvenilir karşı ölçüm

[Hipotez](REACH-PLAN.md) · [Üreteç](reach25.py) · [Kayıt](evidence/reach25stats.json) · [Maliyet](evidence/reach25cost.json) · [Bağımsız sınav kaydı](PHASEVEIL25-PLAN.md)

**3,00 geliştirme verisi**. 768 yazılımsal Vulkan karesi, iki vekil ağ, dört koşul, karakterli ve karaktersiz eşler. Tek yöntem Witness, V3 ile kıyaslandı. İz, altı açık yaşta kanal başına mutlak hata ortalaması. Dalgalanma, bu hatanın işaretli değerindeki beş geçişin kare ortalamasının kökü. Renk ölçümü iki karşıt kanal farkının karesel ortalamasının kökü. Negatif fark iyileşme. En sağda V3'e göre en çok kötüleşen 5×5 alanın toplam renk hata enerjisindeki artış var.

|Koşul|İz %|Dalgalanma %|Renk %|En kötü yerel fark (kod²)|
|---|---:|---:|---:|---:|
|Düz 30 A|−83,96|−21,83|−44,06|+125|
|Düz 30 B|−73,56|−35,19|−40,49|+113|
|Düz 60 A|−96,06|−38,12|−76,62|+23|
|Düz 60 B|−88,91|−55,03|−68,87|+15|
|Doku 30 A|−84,62|−35,45|−48,99|+71|
|Doku 30 B|−71,91|−10,41|−20,41|+527|
|Işık A|−77,99|−47,02|−61,69|+1|
|Işık B|−76,31|−44,87|−60,92|+623|

## İkinci ağın düz 60 sınaması

|Yöntem|Mutlak hata toplamı|Geçiş enerjisi (kod²)|
|---|---:|---:|
|V3|4841|2967|
|Aspen|4277|1866|
|Variance|6682|6331|
|Bridge|4777|4315|
|Relay|2444|3318|
|Cadence|1783|2003|
|Reach|541|602|
|Witness|537|600|

Önce yeterli geçmişi olan yakın bir katsayı bulmak, sonra erişimi grup sınırına taşımak etkili oldu. Witness'ta merkezi açıklayamayan örnekleri reddetmek ile sekiz ek konum birlikte değişti. Son iki satırın farkı bu iki etkinin toplamı, yalnız reddetmeye bağlanamaz. 30 B’de son üç yöntemin iki toplamı sırasıyla 5244 / 5608, 4123 / 4571, 4060 / 4508. Doku ve ışık koşullarında önceki Variance görüntüsü korundu. En kötü alanlar V3'ün gerisinde. Yöntem geçiş için hazır değil.

Gölgelendiricinin komşu adresleri 16×16 grubun önceden yüklediği 896 farklı konumda. İlk yazılan adres testi 928 bekledi. İki tam 256'lık küme ve 384 dış konumun birleşimi 896. Bağımsız şekilde her satırın alanı ve çakışma denetlendi. Görüntü kabul ölçütleri değişmedi. Witness toplam 12342 statik matematik komutu, V3 10754. Her ikisi 674 okuma, 131 yazma ve 15 bariyer. Aynı sayıda görüntü işlemi ek grup belleği, dallanma ve hesap süresini ortadan kaldırmaz. Gerçek FPS bilinmiyor.

```
python3 -B reach25.py "$ORCHARD" "$REACH"
python3 -B -c "import transportstats as t,reach25 as r;t.main(r,'reach25stats')" "$ORCHARD" "$WEIGHT" "$REACH"
python3 -B phasecost.py --out reach25cost "$REACH"
```
