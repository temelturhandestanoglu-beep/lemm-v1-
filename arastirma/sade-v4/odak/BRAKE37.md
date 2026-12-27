# Harbor freninde dört yöntemin V3 karşılaştırması

**Spar, Ballast, Fender ve Mooring için sekiz koşuldaki fren sonuçları aynı.** Her yöntem bütün frenlerde V3’ten %18,31 düşük enerji verdi. Koyu ve girdi rengi değişmeyen alt grupta enerji %4,11 yükseldi. Tüm yaşları kapsayan ham kayıtlarda üç yeni yöntemin de dört `shade` dilimi Spar’dan farklı. Fren ölçülerinin aynı çıkması bütün çıktıların eşit olduğunu göstermez.

|Kapsam|Adım|V3 enerjisi|Her bir yöntem|V3’e göre fark|Olay sıçraması|Temiz sıçrama|Artık sıçraması|
|---|---:|---:|---:|---:|---:|---:|---:|
|Tüm frenler|75.416|478.930|391.245|−87.685|2.025 / 18.756|12 / 49.423|545 / 14.866|
|Koyu, girdi aynı|46.752|219.380|228.407|+9.027|1.837 / 11.540|12 / 20.759|357 / 7.650|

Tüm frenlerde enerjisi azalan 36.740 adımda 208.674 kod² kazanılırken, artan 21.134 adımda 120.989 kod² kaybedildi. Koyu alt grupta azalan adım sayısı yine daha yüksek. Ancak 20.230 adımdaki 77.200 kod² kazancı, 15.288 adımdaki 86.227 kod² kayıp aşıyor. İki kapsamda da 1.232 olay sıçraması aynı yöntemin temiz eşinde de bir kodu aşıyor.

## Koşul başına fark ve uçlar

Her satır dört yöntemin her biri için geçerli. Enerji farkı yöntem eksi V3, birim kod². Renk sütununda örtücülü akıştaki yeni sıçramalar sayılıyor.

|Ağ / sahne / kare/sn|Tüm fren farkı|Renk|Koyu farkı|Koyu renk|
|---|---:|---:|---:|---:|
|base / beam / 24|−33.897|22|−10.257|7|
|base / beam / 48|−4.958|25|−1.824|17|
|base / shade / 24|−7.614|338|+16.026|323|
|base / shade / 48|−5.973|15|−2.839|7|
|alt / beam / 24|−4.994|58|+12.309|1|
|alt / beam / 48|−11.364|32|−7.085|18|
|alt / shade / 24|−14.562|1.416|+2.741|1.359|
|alt / shade / 48|−4.323|119|−44|105|

Her iki kapsamda da en yüksek tek adım enerji kaybı `base/beam/fps48` dünya merkezi (81, 91), 7 → 8. karelerde +205 kod². En yüksek yeni olay renk adımı `alt/shade/fps24` içinde (69, 69), 3 → 4. karelerde 9 kod. Temiz renk sıçramalarının 12’si de bu koşulda, tepe 2 kod.

## Ölçü ve kapsam

[Okuyucu](brakecheck37.py) aynı sekiz Harbor geliştirme koşulunu inceliyor. İki ağ, iki sahne ve 24 ile 48 kare/sn kayıtlarında güç 3,00. Yerel yazılımsal Vulkan ile daha önce üretilmiş RGB8 çiftleri CPU’da yeniden sayıldı. Bu işlem yeni bağımsız sınav, donanım hızı veya gerçek oyun ölçümü sağlamaz.

- Fren, ardışık kamera hareketlerinde `0 < yeni < önceki` olan geçiştir. Tam duruş ve geri hareket kapsam dışı. `dark_same` bu geçişlerde koyu yüzeyli, iki uçta giriş RGB’si aynı dünya merkezlerini seçer.
- Enerji, örtücülü çıktı ile temiz eşi arasındaki RGB farkının bir sonraki yaşa geçerken ne kadar değiştiğini ölçer. Üç kanalın işaretli değişim kareleri tüm geçişlerde toplanır. Daha düşük toplam her merkezin iyileştiği anlamına gelmez.
- Renk sayımı V3’te R−G ve B−G değişmeyen geçişlerde, yöntemin bu bileşenlerinden en az birinin mutlak değişimi bir kodu aşınca bir artar. Olay, temiz eş ve artık için V3 sabitliği ayrı aranır. `also_clean` olay sıçramalarından hangilerinde aynı yöntemin temiz eşinde de bir kodun aşıldığını sayar. Bu kesişimde V3 temiz eşinin sabit kalması gerekmez.

## Doğrulama

[35. okuyucudaki](brakecheck35.py) gibi [34. okuyucunun](brakecheck34.py) banka ve toplama işlevleri yerel bir ad alanında çalışır. 35a, 36a, 37a grupları eklendi. Kayıt ve puan SHA-256’ları, sıra, hazırlık, girdi, günlük, iki ağın ham verisi, koşul dilimleri ve tekrarların V3 baytları denetlenir. Aynı beş geçişin enerjisi ve sıçramaları ilk puanlarla eşleşmelidir. Ek alan ve yöntemler çıkarıldığında [35. kaydın](evidence/mast35brake.json) tüm içeriği yeniden elde edildi. Mast ile Spar’ın sekiz koşuldaki altı yaş boyunca olay ve temiz eş baytları aynı. Bu eşitlik yalnız bu Harbor örneklerini kapsar.

[Kaydın](evidence/ballast37brake.json) `totals`, `groups`, `peaks` alanlarında ilk Heddle karşılaştırması korunur. Doğrudan V3 karşılaştırmaları her koşulun `vs_v3` alanında, iki maske için ayrı tutulur. `counts.delta` V3’e göre enerji farkı, `peaks.loss` aynı dünya adresi ve zamanındaki en yüksek pozitif farktır. `peaks.scene_added` ile `peaks.control_added` renk sıçramasının en yüksek kod değişimini ve konumunu verir.

## Tekrarlama

Özgün ham arşivler `/workspace/scratch/harbor28a/run` ile `harbor31a/run`–`harbor37a/run` altında bulunmalı. İlk puan bir üst dizindedir. Betik aynı kaydı tekrar doğrular, var olan kaydın üzerine yazmaz.

```sh
source /workspace/scratch/env.sh
taskset -c 0 nice -n 8 python3 -B brakecheck37.py
taskset -c 0 nice -n 8 python3 -B -m unittest -v test_brakecheck37
```
