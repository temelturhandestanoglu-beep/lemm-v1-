# 3,00 · Merkez gözleminin bilgi sınırı

Aynı sabit başlangıçtan ilk fazın yenilendiği iki farklı akış başlat. Birinde yalnız merkezden Manhattan uzaklığı 2 olan pikselleri değiştir. Diğer deneyde uzaklık 3 olsun. Önceden belirlenen iki vekil modeli kullan. İlk katkının yarıçapı bir olduğundan iki akışta da merkez rengi, ölçülen ilk katkı ve eski ikinci katkı eşit olmalı. Aynı faz geçmişi, dört uzak çapraz değişim, yaş, güven ve hareket de eşit kalmalı. Bu eşitlikleri hesapla denetle.

İkinci halkadaki değişim tam güncel B'yi, üçüncü halkadaki değişim ise tam üç geçiş hedefini etkileyebilir. Eşit girdilerden aynı sonucu üreten bir kestirimin iki akışta da sıfır hataya ulaşması ancak iki hedefin eşit olmasıyla mümkündür. Merkez dışındaki bilgiyi kullanmak yeni sıçrama riski de taşır. Bu deney, yeni komşu renklerini görüntüye ekleme önerisi değildir.

Tohum 316227. İki model, iki uzaklıkta 256'şar değişim. Güncel ilk katkı komşularının ortalamasının ve ham girdi komşuluğunun birlikte hangi bilgiyi verdiğini ölç. Yalnız tanı için bilinen vekilin yanıtını merkezde doğrudan matematikle yeniden hesapla. Gerçek ağın işlemi, performansı ve NVIDIA referansına göre üstünlük hakkında sonuç çıkarma.

## Sonuç

Merkezdeki gözlemler ve V3 çıktısı her çiftte birebir aynı kaldı. Aşağıdaki sayılar aynı giriş çifti için iki tam hesap arasındaki en büyük kanal farklarıdır. Ham ölçüm birimi 8 bit renk kodudur.

| Vekil | Uzaklık | Komşu A ortalaması tepe | Güncel B tepe | Tam üçüncü tepe | Yuvarlanmış üçüncü farklı / 256 |
|---|---:|---:|---:|---:|---:|
| wide | 2 | 10,804 | 0,931 | 2,651 | 235 |
| wide | 3 | 0 | 0 | 0,048 | 13 |
| fine | 2 | 26,414 | 5,176 | 12,317 | 256 |
| fine | 3 | 0 | 0 | 0,517 | 152 |

Üçüncü geçişin FP16 → RGB8 çıktısı 1.024 çiftin 656'sında farklı. En büyük ham fark 12,31686 kod. Yalnız bu gözlemlere dayanan bir hesap bu çiftin en az bir tarafında en az 6,15843 kod hata yapar. Bu sınır yalnız tanımlı yapay hedef ve tek çift için geçerlidir. V3 ile karşılaştırmalı bütün koşulların imkânsız olduğu sonucunu vermez.

A'nın dört doğrudan komşusu ikinci halkadaki farkı görünür yaptı. Aynı bilgi üçüncü halkayı ayırmaya yetmedi. Sonraki deneme için komşu RGB'yi merkeze taşımadan, yalnız karşılıklı iki komşunun katkı değişiminin aynı yönde olup olmadığını ölç. Tek tarafta ince temas varsa merkezi düzeltmenin yönünü o temasla değiştirme. Renk ve açık duvar hatalarını ayrı ölç.

[Kod](scope.py) · [Ham sonuç ve en kötü örnek](evidence/scope.json)
