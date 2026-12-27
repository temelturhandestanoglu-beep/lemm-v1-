# Crossroom · Tek kod adımları

**Altı son turun tamamı Q adımında ham bir kod sınırını korudu.** Kutu ve saklama sonrasında altısında da daha büyük adımlar görüldü. [Eğitimde](evidence/crossroom.json) geçen üç yöntemden `x/b`, P ve ters harekette en az yeni renk ve RGB olayı verdi. P hareketinde yine de V3 sabitken 4.131 RGB olayı var.

[Ölçüm](roomstep.py) yalnız [Crossstep](CROSSSTEP.md) ile aynı 32.768 sentetik merkezi kullanır. Her kanalda ±1 kod, hareket başına 196.608 yön. P ve Q tek başına veya aynı kanalda ters yönde hareket eder. Aşağıdaki hücreler saklanan **renk / RGB** olay sayısıdır. Renk için V3’ün R−G ve B−G farkları, RGB için üç kanalı da sabit olmalıdır. Sırasıyla P’de 162.196 / 162.170, Q’da 2.424 / 2.302, ters yönde 2.695 / 2.424 adres var. Eşik en büyük mutlak adımın bir kodu aşmasıdır. V3 yalnız karşılaştırmada kullanıldı.

| Yöntem | Eğitim | P | Q | Ters |
| --- | --- | ---: | ---: | ---: |
| common/16 | Önceki | 0 / 388 | 0 / 179 | 0 / 258 |
| ash | Önceki | 12663 / 4283 | 256 / 300 | 264 / 393 |
| b/many/free | Önceki | 3586 / 1807 | 63 / 131 | 94 / 206 |
| t/many/free | Önceki | 11460 / 5578 | 98 / 150 | 159 / 245 |
| base/b | Kaldı | 3130 / 3513 | 73 / 133 | 88 / 243 |
| base/t | Kaldı | 9647 / 6876 | 100 / 144 | 153 / 246 |
| x/b | Geçti | 3267 / 4131 | 80 / 132 | 131 / 258 |
| x/t | Kaldı | 8924 / 6707 | 82 / 144 | 147 / 267 |
| splitx/b | Geçti | 4748 / 4777 | 75 / 131 | 156 / 273 |
| splitx/t | Geçti | 8836 / 7187 | 80 / 140 | 175 / 276 |

## Aynı adreslerde giden ve yeni RGB olayları

Her hücre **giden / yeni** sayısıdır. Örneğin `splitx/b` ve `b/many/free` Q’da 131’er olay verdi. Bunların yalnız 75’i aynı adreste kaldı.

| Yöntem | Karşılaştırma | P | Q | Ters |
| --- | --- | ---: | ---: | ---: |
| x/b | ash | 4172 / 4020 | 206 / 38 | 283 / 148 |
| x/b | b/many/free | 1360 / 3684 | 56 / 57 | 108 / 160 |
| splitx/b | ash | 4150 / 4644 | 208 / 39 | 281 / 161 |
| splitx/b | b/many/free | 1308 / 4278 | 56 / 56 | 105 / 172 |
| splitx/t | ash | 4105 / 7009 | 203 / 43 | 271 / 154 |
| splitx/t | t/many/free | 3047 / 4656 | 54 / 44 | 106 / 137 |

## Q sınırı

[Crossroom](crossroom.py) parlaklığı ve ilk renk terimlerini X ile P’den alır. Q değişimi yalnız diğer iki kanala verilen ek terimleri ve Q’nun kendisini etkiler. Crossstep’teki negatif olmayan eğimler ve her yön için en çok bir olan katsayı toplamı korunur. Hareketin işaretini çıkardıktan sonra ham çıktı değişimi her kanalda [0,1] içinde, oynayan kanalda birdir. Böylece üç olası kanal farkının adımı da bir kodu aşmaz. Tüm yönler tarandı. Oynayan kanalda sapma en çok 8,53 × 10⁻¹⁴ kod, sayısal pay 10⁻¹⁰ kod.

V3 maskesi olmadan `x/b` için Q renk olayları hamda 0, kutuda 1.825, FP16’da 9.047, RGB8’de 2.423. Son olaylardan 510’u eşiği ilk kez kutuda, 384’ü FP16’da ve 1.529’u RGB8’de aştı. [Tam kayıt](evidence/roomstep.json) altı modelin her birinde dört önceki yönteme göre eklenen, giden ve kalan olayları her aşama için saklar.

[Beş test](test_roomstep.py) son tur seçimini, Q sınırını, karşılaştırmaları ve tepe adreslerini sınar. Önceki dört yöntemin bütün ölçüleri Crossstep kaydıyla birebir eşleşti. NumPy ve SciPy ile `odak` dizininde tekrar için

```sh
source /workspace/scratch/env.sh
taskset -c 4 python3 -B -m unittest -v test_roomstep
taskset -c 4 python3 -B roomstep.py
```

Son komut tüm kaydı yeniden hesaplayıp karşılaştırır. Yeni kayıt için `--write` eklenir.
