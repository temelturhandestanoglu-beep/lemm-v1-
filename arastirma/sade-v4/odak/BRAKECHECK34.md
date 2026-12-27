# Harbor · 3,00 fren adımlarını yeniden okuma

[Denetleyici](brakecheck34.py) yalnız doğrulanmış Harbor kayıtlarını ve bunların ham RGB8 izlerini okur. Ağ veya Vulkan çalıştırmaz, dosya yazmaz. Varsayılan gruplar 28, 31a, 32a. 33a ve 34a ancak `--add` ile açıkça istenirse okunur. Bu ön denetimde yeni iki grup açılmadı.

## Kullanım

`odak` dizininden

```sh
source /workspace/scratch/env.sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
taskset -c 4 python3 -B -m unittest -v test_brakecheck34.py
taskset -c 4 python3 -B brakecheck34.py
```

Yeni Harbor doğrulaması tamamlanıp `evidence/harbor33a_{record,score}.json` ve `evidence/harbor34a_{record,score}.json` kopyaları sabitlendikten sonra

```sh
taskset -c 4 python3 -B brakecheck34.py --add 33a 34a
taskset -c 4 python3 -B brakecheck34.py --add 33a 34a --json
```

Tek grubun tamamlanması yeterli. Örneğin yalnız 34a için, depoya kopyalanmadan önce doğrulanmış iki SHA-256 kimliği eldeyse

```sh
taskset -c 4 python3 -B brakecheck34.py --add 34a --pin "34a=$record_sha:$score_sha" --json
```

`--root` varsayılanı `/workspace/scratch`. İlk kayıt `harbor28a/run` içinde, ilk puan bir üst dizinde. Tekrarlar `harbor31a/run`, `harbor32a/run` ve açıkça eklenen benzer dizinlerde. Her grupta kayıt ve puan kimlikleri, önceki kontrol bağlantısı, hazırlık, yöntem sırası, girdi özeti, günlükler, iki ağın ham izleri ve koşul dilimleri doğrulanır. Her tekrarda tüm V3 baytlarının ilk kayıtla eşitliği aranır. Beş hareket enerjisi ve V3 sabitken oluşan RGB ile renk adımları olay, temiz eş ve artık için yeniden hesaplanıp ilk puanla karşılaştırılır. Ek grupların `live` listesindeki V3 dışındaki yöntemler adları korunarak eklenir.

## Ölçüler

Fren adımı, dünya merkezinin ilk açılma zamanından bağımsız olarak iki ardışık kamera hareketinin `0 < yeni < önceki` koşulunu sağladığı geçiştir. Tam duruş ve geri hareket bu sınıfa girmez. [HarborPhase30](harborphase30.py) kuralı, [düzeltilmiş Harbor maskesi](HARBOR28FIX.md) ve önceden kayıtlı dünya ile ekran adresleri kullanılır. Adres, örtülme ve ekran izi özetleri de denetlenir.

- Hareket enerjisi iki yaş arasındaki (olay − temiz eş) RGB değişiminin kareler toplamıdır. İşaretli tam sayı kullanılır.
- Olay sıçraması, V3’ün örtücülü R−G ve B−G bileşenleri sabitken aynı yerde ve zamanda yöntemin en az bir bileşenindeki değişimin bir kodu aşmasıdır. Temiz sıçramada ölçü de payda da V3’ün örtücüsüz akışındadır. `also_clean` ise olay sıçramasının aynı yöntemin temiz eşinde de bir kodu aştığını gösterir. Bu son sayımda V3 temiz sabitliği aranmaz.
- Giden, gelen, kazanç ve kayıp sütunlarında başlangıç yöntemi Heddle. `RGBΔ-O` ve `RGBΔ-T` Heddle’dan en az bir baytı farklı olan olay ve temiz merkez-kare sayılarıdır. Aynı kare iki fren adımına değerse grup içinde bir kez sayılır. Bu nedenle farklı yaş gruplarındaki tekil uç sayıları doğrudan toplanmaz.
- `all_steps` sekiz koşuldaki bütün hareketleri, `braking` tüm fren adımlarını, `dark_same` yalnız koyu yüzeyde fiziksel giriş RGB’si değişmeyen fren adımlarını kapsar.

Düz metinde merkez izleri olay/temiz RGB, beş hareket enerjisi ve sıçrama olan sağ uç yaşlarıyla gösterilir. JSON’da `totals` altında ağ ve yaş, `records` altında koşul başına zaman, yaş, tepe ve değişim bilgileri vardır. `points` iki ağın `shade/fps24` koşullarındaki altı yaşı içerir. `colour` ile `jump` sırası olay, temiz, artıktır. `peaks` içine hareket, Heddle’a göre en büyük kayıp ve kazanç ile yeni olay veya temiz sıçramasının tepe adresi girer. `worse_cases` fren adımlarında toplam enerji, olay veya temiz sıçrama sayısının Heddle ya da V3’ü aştığı koşullardaki pozitif farkları listeler.

## Sabit kontrollerle ön denetim

[Altı test](test_brakecheck34.py) geçti. Eski grupların 627.060 adımında Heddle, Pinion’dan yedi olay merkez-karesinde farklı. Temiz eşleri aynı. Frene değen 119.180 tekil merkez-karede hem olay hem temiz eş birebir aynı.

|Kapsam|Adım|V3 sabit olay|Heddle sıçraması|V3 enerjisi|Shuttle enerjisi|Pinion ve Heddle enerjisi|
|---|---:|---:|---:|---:|---:|---:|
|Tüm frenler|75.416|18.756|2.025|478.930|392.670|391.257|
|Koyu ve girdi aynı|46.752|11.540|1.837|219.380|229.832|228.419|
|Fren, yaş 1 → 2|19.468|3.214|1.312|178.807|165.923|164.510|
|Fren, yaş 2 → 3|21.732|4.976|624|174.590|139.252|139.252|
|Fren, yaş 3 → 4|17.680|4.302|79|90.558|71.828|71.828|
|Fren, yaş 4 → 5|9.920|2.461|8|29.396|12.871|12.871|
|Fren, yaş 5 → 6|6.616|3.803|2|5.579|2.796|2.796|

Koyu ve aynı girdili alt grupta Heddle enerjisi V3’ten 9.039 kod² yüksek. Bütün frenlerde V3’ün temiz rengi sabit 49.423 geçişten 12’si Heddle’ın temiz eşinde sıçrıyor. Hepsi `alt/shade/fps24` içinde. Bu koşulda olay sıçraması 1.416.

(68,107) için ekran x sırası 56, 51, 50, 50, 51, 55. (69,108) için 57, 52, 51, 51, 52, 56. İkisinde de 3 → 4 ve 4 → 5. kareler fren. [Alt ağın iç izindeki](BRAKEPROBE33.md) ilk merkezde Shuttle enerjisi 329, Pinion ve Heddle 9. İkinci merkezde üçü de 11. İki ağda da iki merkezin her birinde ilk adım Heddle renk sıçramasıdır. Bu veriler geliştirme tanısıdır.
