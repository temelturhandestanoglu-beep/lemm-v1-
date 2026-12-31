# Tek geçişli oyunda renk açılımı

[Ön kayıttaki](gl-aktarma-plan.md) hız koşulu **KALDI**. Aynı yazılım aygıtında 800×600, eş zamanlı diğer oyun ve derleme yükleriyle alınan kısa geliştirme koşusudur. Her çift iki farklı oturumdur. Daha yoğun geçiş ve değişken yük yüzünden işaret bile değişebiliyor.

|Çift|Üs p50 ms|Tablo p50 ms|Tablo kazancı|Üs p99 ms|Tablo p99 ms|
|---|---:|---:|---:|---:|---:|
|AB|141,53|125,20|%11,54|350,66|346,71|
|BA|128,98|140,39|−%8,84|511,71|298,43|
|AB|127,67|131,09|−%2,68|351,01|435,23|

Tablo yalnız girişte sRGB8 kodunu doğrusal değere açar. 256 kodda geri dönüşte en büyük fark sıfır, FP32'de en büyük fark 1,79×10⁻⁷. Dört ray2 geliştirme dizisinde tam çıktı farkı en çok 2,99×10⁻⁷, iki yolun iç faz hatası sıfır. Yaş ve doku değerleri [hazırlık kaydında](../evidence/gl-table-prepare.json). easy ve fence oynanışlarında son ekran ve kapalı yol doğrulandı. [Sayısal kanıt](../evidence/gl-table-run.json) yalnız yerel tanıdan gelir. İlk easy tanısında 56 etkin sunum olduğu için son durum az sayıda kare içeriyordu. Yeni paket tanı süresini ayrıca korur. Tablo etkin pakete alınmadı.

Tekrar için doğrulanmış oyunu ve ray2 geliştirme verisini hazırlayıp boş bir hedefle aşağıdaki sırayı kullanın.

```sh
python gl_table.py prepare .work/aktarim --data .work/ray2
python gl_table.py run .work/aktarim
```
