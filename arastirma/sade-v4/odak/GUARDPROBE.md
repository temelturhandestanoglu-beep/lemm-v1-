# Tek kodluk hareketlerde dönüş ağırlığının etkisi

**guard.turn, Q hareketinde kutu veya saklama uygulanmadan önce 2.424 renk sabit adımın 1.409'unda bir kodu aştı.** Ters yönde 2.695 adımın 778'inde aynı sorun var. Diğer dört yöntemin ham renk aşımı üç yönde de sıfır. P tek başına hareket ettiğinde guard.turn için 518 renk aşımının tamamı son RGB8 yuvarlamasında görülüyor. Bunların hiçbirinde tek bir RGB kanalının adımı bir kodu aşmıyor.

[Ölçüm](guardprobe.py) · [Dört test](test_guardprobe.py) · [Kayıt](evidence/guardprobe.json) · [Önceki kontrol](ORCHARDJAC.md)

## Ölçüm düzeni

Bilinen geliştirme bankasının 32.768 merkezi kullanıldı. X sabit, tam güven, değişim işareti sıfır ve güç 3,00. Her merkezde tek bir kanala ±1 kod uygulandı. Üç kanal ve iki işaret her yönde toplam 196.608 adım veriyor. Ters yönde aynı kanalda P ve Q karşıt hareket ediyor. Beş yöntemin gösteriminde yalnız X, P ve Q var. V3, örneklerin hangi altkümeye girdiğini hesaplamak için ayrı çağrıldı.

Renk sayımı, V3'te saklama sonrası R−G ve B−G sabitken bu iki farktan en az birinin bir kodu aşmasıdır. RGB sayımı, V3'ün üç kanalı sabitken herhangi bir kanalın bir kodu aşmasıdır. Alt kümeler farklı olduğundan sütunları birbirinden çıkarmak uygun olmaz. Her sütundaki dört sayı sırasıyla **ham / kutu / FP16 / RGB8** aşamalarına ait. Aynı adım birden fazla aşamada sayılabilir. Sınır önceki ölçümdeki gibi 1 + 10⁻¹⁰ kod.

| Giriş | Renk sabit adım | RGB sabit adım |
|---|---:|---:|
| P | 162196 | 162170 |
| Q | 2424 | 2302 |
| Ters | 2695 | 2424 |

| Giriş | Yöntem | Renk aşımı | RGB aşımı |
|---|---|---:|---:|
| P | olive | 0 / 0 / 0 / 377 | 0 / 0 / 0 / 0 |
| P | plum | 0 / 0 / 0 / 5515 | 75 / 3 / 2 / 0 |
| P | fixed/0.25 | 0 / 0 / 0 / 364 | 0 / 0 / 0 / 0 |
| P | turn/0.25 | 0 / 0 / 0 / 291 | 0 / 0 / 0 / 0 |
| P | guard.turn | 0 / 0 / 0 / 518 | 5 / 4 / 1 / 0 |
| Q | olive | 0 / 2 / 791 / 211 | 1071 / 753 / 826 / 238 |
| Q | plum | 0 / 74 / 104 / 153 | 819 / 458 / 466 / 234 |
| Q | fixed/0.25 | 0 / 2 / 790 / 189 | 1262 / 849 / 894 / 223 |
| Q | turn/0.25 | 0 / 2 / 803 / 191 | 1185 / 805 / 860 / 215 |
| Q | guard.turn | 1409 / 1409 / 1290 / 327 | 1393 / 1315 / 1208 / 310 |
| Ters | olive | 0 / 1 / 8 / 201 | 922 / 654 / 640 / 258 |
| Ters | plum | 0 / 69 / 85 / 86 | 700 / 366 / 394 / 255 |
| Ters | fixed/0.25 | 0 / 1 / 12 / 217 | 993 / 684 / 665 / 273 |
| Ters | turn/0.25 | 0 / 1 / 11 / 208 | 973 / 668 / 656 / 275 |
| Ters | guard.turn | 778 / 779 / 717 / 361 | 1078 / 918 / 871 / 373 |

## Q yönünde neden değişiyor?

O(v) = (vᵣ−vᵍ, vᵦ−vᵍ) olsun. Ortalama çıkarma ve ortak parlaklık kayması O içinde yok olur. A = P−X, B = Q−P, C = orbitfit.actions(A,B) içindeki dönüş vektörü, F ise altı eğimli kanal eğrisi. Ham Orbit merkezi için

```
O(Y) = O(Q) + O(F(A)) + w[23] O(C).
```

Q tek başına değişirken A sabit. fixed/0.25 ve turn/0.25 için son renk katsayısı tam sıfır. guard.turn için 571/8192 = 0,0697021484375. Böylece Q'nun kendi bir kodluk farkına yalnız dönüşün renk katkısı ekleniyor. Eski ve yeni çözümün parlaklık katsayıları da farklı olsa bile **Q hareketinin ham renk aşımını** bu son terime bağlamak mümkün. Ters harekette A da değişiyor. Kutu ve iki saklama aşaması kanallara farklı etki edebildiği için aynı ayrıştırma bu aşamalara taşınamaz.

turn/0.25 ile eş adımlar karşılaştırıldığında guard.turn son RGB8 renk sayımında P'de 502 yeni aşım oluşturdu, 275 aşımı giderdi. Q'da 273 geldi ve 137 gitti. Ters yönde 307 geldi ve 154 gitti. RGB sabit altkümesinde yeni ve giderilen RGB aşımları sırasıyla P için 0 ve 0, Q için 188 ve 93, ters yön için 198 ve 100.

Olive ve Plum önceki orchardjac kaydıyla üç yön, üç altküme ve sekiz ölçümün tamamında birebir eşleşti. Kaydın `peak` alanında tepe değeri, merkez indeksi ve çeyrek kod birimindeki hareket, `vs_turn` altında aynı adımlarda eklenen ve giderilen aşımlar var. Banka önceden kullanılmıştı. Bu ölçüm yalnız geliştirme tanısıdır. Sahne başarısı, bütün girdiler için sınır ya da yeni aday kabulü çıkarılamaz.

## Yeniden doğrulama

İlk komut tüm ölçümü bellekte tekrarlayıp kayıtla karşılaştırır. İkincisi birim testlerini çalıştırır. Kayıt oluşturulurken `--rerun` kullanıldı.

```sh
taskset -c 1 python3 -B guardprobe.py --check
taskset -c 1 python3 -B test_guardprobe.py
```
