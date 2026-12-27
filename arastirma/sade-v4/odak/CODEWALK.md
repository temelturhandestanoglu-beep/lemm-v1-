# Tüm kod aralığında bir kanalı yürütmek

**RGB sınırları altında tüm Q adımlarını bir kodla sınırlamak, tam kod ızgarasında çıkışın o kanalını Q’ya eşit olmaya zorlar.** İstenen sıçrama sınavı V3’ün sabit kaldığı adreslerde yapılır. Tüm adresler için aşağıdaki gözlem, bu asıl sınavı geçmenin olanaksız olduğunu göstermez.

## Uç noktalar

X, P ve Q’nun diğer iki kanalı sabit olsun. Değişen Q kanalının kodu k ve aynı çıkış kanalının son kodu y(k). [Kanal kutusu](rgbprojection.py) 0 ve 255’te düzeltme aralığını sıfıra kapatır. Bu yüzden y(0) = 0 ve y(255) = 255. 255 adımın toplamı 255’tir. Her artış en çok bir olsaydı her biri tam bir olmalıydı. Başka bir ifadeyle herhangi bir noktada y(k) ≠ k ise en az bir yerde artış birden büyüktür. Başka kanallardan yararlanmak bu toplamı değiştirmez.

d(k) = y(k) − k için artan adımların toplamı azalan adımların mutlak toplamına eşit. Bu toplam en az en büyük d ile en küçük d arasındaki fark kadardır. [Program](codewalk.py) sapmanın sıfır olmadığı her yürüyüşte bu üç ilişkiyi doğrudan denetler. Kanalın girişini tek tek gezen deney, oyunda Q’nun bu yolu izleyeceğini varsaymaz.

## Yeni CPU sınavı

[Crossroom](CROSSROOM.md) altı eğitim kaydı 1bf1d4a ile sabitlendikten sonra yeni üretilen 64 ayrı X, P ve Q üçlüsü kullanıldı. Yarısında X koyu. Her üçlüde R, G ve B ayrı ayrı 0’dan 255’e yürüdü. V3 için merkezle aynı 3 × 3 yama verildi. 192 yol, 48.960 geçiş. V3’ün son üç kanalı 829, R−G ve B−G farkları 856 geçişte sabit kaldı. Son iki sütun bu ayrı kümelerde bir kodu aşan en büyük mutlak adımları sayar. Tüm adımlardaki artış sütunu ise yalnız yürüyen kanalın kendi pozitif artışını sayar.

| Yöntem | Q’dan ayrılan yol | Artış > 1 | En büyük artış | Yeni RGB | Yeni renk |
|---|---:|---:|---:|---:|---:|
| V3 | 170 | 1.360 | 2 | 0 | 0 |
| Ash | 189 | 4.297 | 3 | 71 | 84 |
| Beech | 189 | 4.241 | 3 | 71 | 103 |
| Common/16 | 188 | 3.227 | 2 | 36 | 0 |
| Base/b | 186 | 2.449 | 2 | 41 | 24 |
| Base/t | 186 | 2.137 | 2 | 39 | 29 |
| X/b | 183 | 2.130 | 2 | 43 | 26 |
| X/t | 186 | 2.100 | 2 | 37 | 28 |
| SplitX/b | 186 | 2.106 | 2 | 38 | 26 |
| SplitX/t | 185 | 2.079 | 2 | 38 | 32 |

Örneğin SplitX/b ilk üçlünün kırmızısında Q 254’ten 255’e gelirken 253’ten 255’e çıktı. Bu bir uç örneği. O adımın V3’te sabit olduğuna dair varsayım yapılmadı. [Bütün toplamlar ve tepe adresleri](evidence/codewalk.json) · [Dört test](test_codewalk.py) · [Daha dar aralıkta P ve Q adımları](ROOMSTEP.md).

[Ortam](GLADE-REPLAY.md) içinde Odak dizininde `python3 -B test_codewalk.py` ve `python3 -B codewalk.py` ile tekrar edilir. Yeni tanılarda saklama payını hesaplarken uçlara yakın hatayı başka bir kod düzeyine taşıyıp taşımadığımızı ayrı karşılaştırmak gerekiyor. Bu çalışma V3’ün davranışını adayın içine taşımaz.
