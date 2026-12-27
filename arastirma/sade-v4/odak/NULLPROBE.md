# Sabit merkezde iki ardışık katkının duyarlılığı

[Örnek üreticisi](test_nullprobe.py) adaylar ölçülmeden önce b5c8ff2 sürümünde sabitlendi. Tohum 38116403. Merkezler ve değişim vektörlerinin SHA-256 özeti `fe78675138d240a3237ad6dd207160d4624d96c82b88f1084613b0300294f6a5`. Bu bağımsız işlemci tanısında hiçbir eğitim görüntüsü okunmaz. Ölçüm, aday seçimi veya yeniden eğitim için kullanılmaz.

## Düzen

32.768 ayrı merkezde başlangıç X, ilk geçiş P ve ikinci geçiş Q çeyrek kod cinsinden üretildi. X kanalları tam sayıların arasında. Eğitim JPEG’lerinden bir RGB üçlüsüyle birebir çakışamaz. Merkezlerin yarısı (R + 2G + B)/4 ≤ 26,775 koşulundaki koyu örneklerdir. İki aydınlık grubunun her birinde 4.096’şar merkezde ardışık iki katkı kanal başına en fazla 3, 12, 30 veya 56 kodla üretildi. P ve Q, her iki işaret için de en az bir kodluk pay bırakır. Her 3×3 alanın yalnız ortası ölçülür. Çift indisli alanlar düzdür. Tek indisli alanlarda X’in sağ ve sol komşusuna 32 kodluk aydınlatma veya karartma uygulanıp görüntü aralığına kırpılır.

Her merkez için bir seferde tek kanal ve tek işaret uygulanır. Üç kanal ve iki işaret her koşulda 196.608 karşılaşma verir. A = P − X, B = Q − P ve e = ±1 kod alınır.

| Koşul | ΔP | ΔQ | ΔA | ΔB |
|---|---:|---:|---:|---:|
| P | e | 0 | e | −e |
| Q | 0 | e | 0 | e |
| Ters | e | −e | e | −2e |

[Ölçüm](nullprobe.py) güç 3,00 için NumPy FP64 kullanır. Önceki katkı aynı fazın başlangıçtaki A veya B değeridir. Yaş sıfırdır. Tam güvende önceki merkez kullanılabilir ve X değişmediği için merkez farkı sıfırdır. İki fazın çıkışları birebir karşılaştırılır. Sıfır güvende geçmiş kapalıdır, merkez bilinmiyor ve boşluk çarpanı 1’dir. Bu durumda ilk faz A’ya, ikinci faz B’ye duyarlıdır. Test bir duruş anını yalıtır. Kamera geçmişi, gerçek hareket, tam görüntü ve Vulkan çalışması içermez.

[Bandsteps](bandsteps.py) ile aynı V3 vekili Q + `quiet.boost(X,P,Q)` ayrı hesaplanır. V3 hiçbir adaya girdi olmaz. Her çıkış FP16’ya çevrilir ve 255 ile çarpılıp en yakın tamsayıya yuvarlanır. Renk adımı, R−G ve B−G farklarının mutlak değişimlerinden büyük olanıdır. V3’ün bu ölçüde sıfır verdiği karşılaşmalarda adayın bir kodu aşan adımları sayılır. V3’te üç kanalın da değişmediği daha dar alt küme ayrıca kaydedilir.

## Ölçümler

Hücreler adım sayısı / yuvarlanmış tepe kodu biçimindedir. Tam güvende iki faz eşit olduğundan tek faz gösterilir. Sayılar fazlar arasında toplanmaz.

| Koşul | Güven ve faz | V3 sabit | Sector | Canal | Ellipse | Quartz | Basalt | Lumen | Helium | Horizon |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| P | Tam, iki faz | 162196 | 6181 / 2 | 8171 / 3 | 4042 / 3 | 6930 / 3 | 0 / 0 | 0 / 1 | 1 / 2 | 0 / 1 |
| P | Sıfır, ilk | 162196 | 4372 / 2 | 4372 / 2 | 4372 / 2 | 4372 / 2 | 4372 / 2 | 4372 / 2 | 4372 / 2 | 4372 / 2 |
| P | Sıfır, ikinci | 162196 | 4412 / 2 | 4412 / 2 | 4412 / 2 | 4412 / 2 | 4412 / 2 | 4412 / 2 | 4412 / 2 | 4412 / 2 |
| Q | Tam, iki faz | 2424 | 387 / 3 | 374 / 3 | 420 / 4 | 430 / 3 | 324 / 3 | 458 / 4 | 562 / 4 | 446 / 4 |
| Q | Sıfır, ilk | 2424 | 325 / 3 | 325 / 3 | 325 / 3 | 325 / 3 | 325 / 3 | 325 / 3 | 325 / 3 | 325 / 3 |
| Q | Sıfır, ikinci | 2424 | 346 / 3 | 346 / 3 | 346 / 3 | 346 / 3 | 346 / 3 | 346 / 3 | 346 / 3 | 346 / 3 |
| Ters | Tam, iki faz | 2695 | 328 / 3 | 301 / 3 | 434 / 3 | 434 / 3 | 346 / 3 | 673 / 4 | 704 / 4 | 578 / 4 |
| Ters | Sıfır, ilk | 2695 | 324 / 3 | 324 / 3 | 324 / 3 | 324 / 3 | 324 / 3 | 324 / 3 | 324 / 3 | 324 / 3 |
| Ters | Sıfır, ikinci | 2695 | 524 / 5 | 524 / 5 | 524 / 5 | 524 / 5 | 524 / 5 | 524 / 5 | 524 / 5 | 524 / 5 |

## Yorum ve tekrarlama

P tek başına değiştiğinde tam güvende Basalt’ın ham ve yuvarlanmış yanıtı sabit kaldı. Lumen ve Horizon’da bir kodu aşan adım çıkmadı. Helium’da tek adım çıktı. Bu sonuç Q değişimine taşınmıyor. Q ve Ters koşullarında Basalt, Ellipse’ten az adım üretirken Lumen, Helium ve Horizon daha çok adım üretti. V3’ün sabit kaldığı payda bu iki koşulda çok daha küçük. Bu nedenle koşulların toplamından bir başarı sırası çıkarılamaz.

Helium’un tek P aşımı 15.583 numaralı koyu merkezde ayrıca tekrarlandı. X = (20,75 / 0,25 / 13,25) ve Q = (45,5 / 9,75 / 67,75) sabitken P’nin mavi kanalı 13,75’ten 12,75’e indi. V3 her iki durumda da (46 / 10 / 68) verdi. Helium’un yeşil kanalı 0,60 kodda sınırlanırken kırmızı ve mavi 1,11463 kod azaldı. Yuvarlanmış sonuç (34 / 1 / 59) değerinden (32 / 1 / 58) değerine geçti. Sınır öncesi ortak renk kayması, bir kanal sınırlanınca renk farkını korumaya yetmedi.

Sıfır güvende bütün adaylarda adım sayıları aynı. İkinci fazda Ters koşulunda B’nin iki kod oynamasıyla tepe beş koda çıkıyor. Sıfır güvende boşluk karışımı `z + (light − z)` olarak hesaplanır. Ham değerlerde bit düzeyinde eşitlik varsayımı ilk denemede doğrulanmadı. Bunun üzerine Sector ile aradaki en büyük fark ve yuvarlanmış kanal ayrımı `cancellation` alanında kaydedildi. Ölçülen tepe 2,8311 × 10⁻¹⁴ koddu. RGB8 ayrımı sıfırdı. Renk adımı ölçütü aynı kaldı.

[Kaydın](evidence/nullprobe.json) her sonuç satırında aday dizilişi `names` alanındadır. `new` V3’ün renk farkları sabitken, `new_rgb_stable` V3’ün üç kanalı da sabitken bir kodu aşan adım sayısıdır. `rounding_required` yuvarlama öncesinde bir kodu 10⁻¹⁰ toleransla aşmayan yeni adımları sayar. `worst`, ilk yuvarlanmış tepe için sıfırdan başlayan merkez ve kanal indisini, ardından işareti verir. `dark` ve `rest` toplamı bütün sayımlar için denetlenir.

Depo kökünden tek işlemci çekirdeğinde tekrarlama komutları

```bash
source /workspace/scratch/env.sh
python3 -B arastirma/sade-v4/odak/test_nullprobe.py
python3 -B arastirma/sade-v4/odak/nullprobe.py
```
