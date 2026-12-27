# İlk geçişteki küçük değişim neden büyüyor?

[Glade](GLADE-PLAN.md) renk cevabı, eğitimde zaten doğru olan noktalarda daha az renk kaybetti. Buna karşılık yalnız P değiştiğinde sıçramalar arttı. [Aynı 32.768 merkez](test_nullprobe.py) üzerinde P’nin bir kanalını ±1 kod oynattık. X ve Q sabit. [Özgün ölçümle](evidence/gladeprobe.json) aynı 196.608 yönün 162.196’sında V3’ün saklanan R−G ve B−G değerleri değişmedi. Tam güven ve yaş sıfır olduğundan Ash ile Birch, Beech ile Maple aynı. Sonuçlar deneysel CPU tanısıdır.

| Eşik üstü hareket | Ash | Beech |
|---|---:|---:|
| Sınırlamadan önce | 53.400 | 55.729 |
| RGB sınırları uygulandığında | 28.641 | 28.548 |
| FP16 sonrası | 27.269 | 27.049 |
| Son RGB8 | 12.663 | 12.476 |
| Son olaylardan ham sınırlı değerde de eşik üstü | 9.201 | 8.864 |
| Son olaylardan yuvarlamayı gerektiren | 3.462 | 3.612 |

Her aşamada en büyük mutlak kanal farkı değişiminin bir kodu aşmasına baktık. Aynı piksel bir aşamada girip diğerinde çıkabildiği için farklı satırlar doğrudan birbirinden çıkarılamaz. [Kod](gladejac.py) son iki satır için aynı merkezdeki olayı eşliyor. [Kayıt](evidence/gladejac.json) koyu alanları ve kalanını ayrı gösteriyor.

## İşaretli sonlu fark

Renk terimi G I, burada I = (a + cZ + eW)s + (b + dZ + fW)t. Katsayı harfleri bu denklemde sabit sayıları gösterir. s = C(Q−X) sabit, t = C(Q−2P+X). C kanal ortalamasını çıkarıyor. İki uç arasındaki çarpım farkını Δ(uv) = ort(u) Δv + ort(v) Δu ile tam olarak ayırdık. Önce dıştaki G, sonra içteki çarpımlar ayrıldı. Son üç terim RGB kutusu, FP16 ve 8 bit dönüşümlerinin eklediği farklar. Her merkezde yedi işaretli terimin toplamı doğrudan ölçülen farka 10⁻¹¹ kod içinde eşit. Bu aritmetik ayrım tek başına karşı olgusal bir etki tahmini değildir.

| Son sıçrama yönünde ortalama katkı | Ash | Beech |
|---|---:|---:|
| G değişimi | 0,259 | 0,287 |
| t değişimi | 0,687 | 0,753 |
| Z değişimi | 0,264 | 0,176 |
| W değişimi | 0 | −0,007 |
| RGB kutusu | −0,002 | −0,002 |
| FP16 | 0,004 | 0,004 |
| RGB8 | 0,825 | 0,828 |

En kötü Ash olayında R−G altı kod arttı. G’nin payı 5,253 kod. Beech’te altı kodluk düşüşün 4,954 kodu aynı terimden. En kötü durumu üreten terim ortalamadaki en büyük terimden farklı. Yalnız yuvarlamayı değiştirmek iki sorunu çözmüyor. Bir sonraki hipotez, G’yi yalnız Q−X’e bağlamak ve ilk geçişin etkisine her kanalda sonlu fark sınırı koymak.
