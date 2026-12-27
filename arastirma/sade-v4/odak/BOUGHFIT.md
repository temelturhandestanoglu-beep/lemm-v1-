# İki geçiş için kısa parlaklık modeli

Kayıt [boughfit.json](evidence/boughfit.json), uygulama [boughfit.py](boughfit.py), seçim [boughplan.py](boughplan.py). 3,00 düzeyinde yalnız eğitim alanındaki 96 bölge, faz 0. Önce 130 ortak parlaklık teriminden bir altküme seçildi. Her çözüm ayrıca P − X için altı işaretli doğrusal parça içeriyor. Her parçanın eğimi [0,1] aralığında. Üç kanala aynı parlaklık katkısı eklendiği için kanal farkının ham değişimi bu katkıdan bağımsız. Kutu sınırı, yarım duyarlık ve RGB8 bu özelliği bozabilir.

## Seçim

Her eklemede mevcut en kötü hatayı küçülten kısıtlı bir çözüm aranıyor. Etkin kısıtların çarpanlarıyla oluşturulan ikinci dereceden formun Schur tümleyeni, yeni terimin sağlayabileceği düşüşü tahmin ediyor. İkinci terimde hiçbir aday geçerli pozitif eğrilik vermedi. İlk iki keşif taramasında ilk sütunun eklendiği yol ayrıca saklandı. Eğim cezası kullanan taramada kalan 129 sütuna ayrı ayrı tam çözüm uygulandı. Dolayısıyla yöntemler arasındaki farkı tek başına cezaya bağlayamayız.

Her katsayı 1/8192 aralıklı ızgaraya yuvarlandı. Üçüncü taramada her iki yönde bir ızgara adımlık değişimle en kötü kısıt yeniden küçültüldü. 4.096 sentetik merkezde X ve Q sabitken P'nin her kanalına ayrı ayrı +1 RGB8 kod uygulandı. Bu 12.288 farkın ortak parlaklık katkısı için ortalama karesinin 0,8 katı optimizasyona eklendi. Değerlendirme özgün 15 koşul ve yedi saklama aşamasında, bu ceza olmadan yapıldı. Dört denemeye kadar önceki saklama kaybı bir sonraki çözümde hesaba katıldı.

| Seçim | Terim | Son denemedeki başarısız koşul / 105 | En büyük kısıt değeri | Sentetik RMS |
|---|---:|---:|---:|---:|
| unpriced | 10 | 34 | 0,143510 | 0,3421 |
| unpriced | 12 | 18 | 0,054138 | 0,4542 |
| unpriced | 14 | 12 | 0,018176 | 0,5982 |
| unpriced | 16 | 0 | -0,015375 | 0,5675 |
| cheap | 10 | 45 | 0,162950 | 0,3584 |
| cheap | 12 | 28 | 0,087516 | 0,4305 |
| cheap | 14 | 16 | 0,027449 | 0,5926 |
| cheap | 16 | 14 | 0,018677 | 0,5999 |
| slope | 10 | 15 | 0,035012 | 0,1755 |
| slope | 12 | 0 | -0,009885 | 0,1866 |
| slope | 14 | 0 | -0,028947 | 0,1840 |
| slope | 16 | 0 | -0,056078 | 0,1498 |

Başarılı eğitim koşulu kesinlikle negatif olmalı. İşlem sayısına yaklaşık maliyet veren cheap yolu 16 terimde dahi 14 koşulu kaçırdı. Maliyeti hesaba katmayan unpriced yolu yalnız 16 terimde geçti. slope/12 en kısa geçen çözüm olarak Hazel ve Holly için donduruldu. Aspen ile Rowan için bağımsız [geniş model](BRANCHFIT.md) kullanıldı. Bu deney ne saklama sonrası yeni sıçrama olmadığını ne de hareket ve donanım koşullarını kanıtlar.

Aynı ortamda kayıtlı istatistikleri denetlemek için `python3 -B boughfit.py`, görüntülerden tekrarlamak için `python3 -B boughfit.py "$DATA"` çalıştırılır. İkinci komut eğitim kaydını tekrar yazar.
