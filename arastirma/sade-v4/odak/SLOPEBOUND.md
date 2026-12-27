# Q adımında ortak parlaklığın sınırı

**Mevcut 16 parlaklık ve altı renk terimiyle, üç stile ait eğitim koşullarını sağlayan her katsayı dizisi iki örnekten en az birinde bir kodluk Q hareketini ham RGB’de 1,10 kodun üzerine çıkarır.** Bu, [Signed](STYLEPAIR.md) ailesinin saklama öncesi doğrusal özellikleri ve kayıtlı eğitim matrisleri için bir alt sınır. Ürün ölçütü eklemedik. Örneklerin ikisinde de [Common](SPRIGJOINT.md) saklandıktan sonra birer kod değişiyor.

[Hesap](slopebound.py) · [Kayıt](evidence/slopebound.json) · [Denetimler](test_slopebound.py) · [P hareketindeki farklı sorun](SPRIGPHASE.md)

## İki eğitim noktası

Faz 0’daki üç stilde 32’şer eğitim bölgesinin 108 × 108 iç alanları kullanıldı. Her stilin sıfırdan başlayan düz dizisinde her 127. noktada bir Q kanalı ±1 kod oynatıldı. Aralığın dışına taşmayan 52.223 hamle iki yönden sınırlandı. İlk nokta Common’ın en büyük ihlalinden, ikincisi ilk eşitsizliği içeren problemdeki en büyük ihlalden geldi. Ayrılmış 288 bölge ile Latticewall açılmadı.

| Stil ve indis | X | P | Q | Değişen kanal | Common ham | Kutu sonrası | Ortak kesir sonrası | FP16 → RGB8 |
|---|---|---|---|---|---:|---:|---:|---:|
| Cinematic 343027 | 172 102 0 | 161 114 34 | 153 115 66 | G −1 | 1,65598 | 1,65598 | 1,65598 | 1 |
| Standard 341757 | 117 52 0 | 131 44 16 | 125 54 26 | R −1 | 1,20330 | 1,20330 | 1,18647 | 1 |

X ve P sabit kaldığında renk hesabı değişmiyor. Q bir kanalda azalırken o kanaldaki çıktı farkı, hareketten önceki değer eksi sonraki değer olarak, 1 + Δg. g ortak parlaklık. Her iki hareketi de en çok 1,10 kodda tutabilmek için Δg ≤ 0,10 gerekli. Bu eşitsizlikler katsayılar üzerinde doğrusal.

## Doğrulama

Üç stilde N1, N3, X, Q ve üç birleşik sınır için önceden kullanılan 15 karesel hata farkını ele aldık. Her koşulun sağlanması için kendi farkı sıfır veya negatif olmalı. Onlara iki Δg − 0,10 eşitsizliğini ekledik. [Kayıtta](evidence/slopebound.json) yer alan 17 negatif olmayan tam sayı ile ağırlıklandırıp topladık. Her eşitsizlik sağlansa bu toplam pozitif olamaz.

Sabit terim için sonuna 1 eklenen 22 katsayı üzerinden bu toplam bir karesel biçimdir. Program, kayıtlı ikili kayan nokta matrislerinin elemanlarını kesir olarak okuyor. Ağırlıklı toplam ve ardışık Schur tümleyenleri rasyonel aritmetikle hesaplanıyor. 23 köşegen elemanının tamamı pozitif. Dolayısıyla toplam tüm katsayılar için pozitif. Son elemanın iki adım ağırlığının toplamına oranını 0,10’a ekleyince en büyük Δg için yaklaşık 0,103779 alt sınırı çıkıyor. Renk katsayılarını [0,1] aralığında tutmak veya 1/8192 adımla sınırlamak bu çelişkiyi gideremez.

Sonuç görüntülerin kod çözümünden ya da eğitim matrislerinin oluşturulmasından önceki olası sayısal farkları kapsamaz. RGB kutusu, ortak kod seçimi ve saklama doğrusal modelin dışındadır. Yeni bir modelin farklı bir parlaklık uzayı veya farklı bağımlılıklar kullanması mümkün.

## Tekrar

Odak dizininde `python3 -B test_slopebound.py` ve `python3 -B slopebound.py` kayıt üzerinden çalışır. `python3 -B slopebound.py "$DATA"` özgün dokuz JPEG’nin özetlerini denetler, iki noktayı eğitimden yeniden bulur ve sayısal ağırlıkları yeniden çözer. [Ortam](GLADE-REPLAY.md).
