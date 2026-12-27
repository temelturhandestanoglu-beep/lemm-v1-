# 19. seri · Parlaklık ve ikinci geçiş rengi

**Altı serbest renk çözümü yedi eğitim aşamasını da geçti.** En küçük N3 hatası 24 terimde 3,83081, 16 terimde 3,83302. V3’ün aynı eğitim kümesindeki değeri 3,8852. Daha sıkı N1 hedefinde 16 terimin N3 hatası 4,01237’ye çıktı. Bu çalışma 96 eğitim bölgesiyle sınırlı. Ayrılmış görüntü, oyun veya 19. seri shader sonucu yok.

[İlk arama](sparsegrey.py) · [Kayıt](evidence/sparsegrey.json) · [Kutu payı](roomfit.py) · [Pay kaydı](evidence/roomfit.json) · [Sınır düzeltmesi](rimfit.py) · [Düzeltme kaydı](evidence/rimfit.json)

## Hesap

X giriş, P ve Q ardışık ara görüntüler, s = Q−X, t = (Q−P)−(P−X). C(s) üç kanaldan ortalamayı çıkarır. Yeni tahmin

    Y = Q + g(X,P,Q) × (1,1,1) + (α−1) C(s)

biçimindedir. Üç kanalda ortak g, renk farkını değiştirmez. α = 1 olduğunda yalnız ortak parlaklık eklenir. Serbest α ikinci geçişin girişe göre iki renk farkını tek katsayıyla taşır. X=P=Q olunca bütün terimler tam sıfır. X’e tek başına bağlı bir renk düzeltmesinin [düz girdideki hatası](ANCHORBOUND.md) bu yapıda oluşmaz.

Yeni arama 22 eski parlaklık yönüne s, t, P−X, Q−P için 26’şar skaler yön ekliyor. Bunlar kanal değişimleri, mutlak değerler, koyuluk, yumuşak doyma, eğrilik, farklı aralıklarda kırpma ve köklü sıkıştırma, uç değerler, renk açıklığı, renk yönüne izdüşüm ve ortanca. 126 yönün bazıları doğrusal bağımlı. Tam 126 boyutta tek seferde çözüm yapılmadı.

Seçim s ve t ortalamalarıyla başlıyor. Serbest hesap renk yönünü daima içeriyor. O adımın etkin Lagrange çarpanlarıyla oluşan birleşik hedefte kalan hatayı, mevcut uzaya dik her aday yönle karşılaştırıyoruz. Sıra puanı korelasyon karesinin kalan yön enerjisine oranı. Enerjisi 10⁻⁷ veya altında olan yön seçilmiyor. Sonraki adımda çarpanlar yeniden çözülüyor. Her genişlikte doğrulanan alt sınır o seçilmiş uzaya ait. Bu açgözlü yöntem tüm alt kümelerin en iyisini garanti etmiyor.

Yön sırası 7,46 birleşik N1 bütçesiyle belirleniyor. İlk 8, 16 ve 24 yönle 7,46 ve 7,38 ayrı çözülüyor. X ≥ 14,03 ve Q ≥ 1,94. Ağırlıklar 1/8192 adımında. [Önceki yedi aşama](LOCKFIT.md) ve iç sıkılaştırma kuralı değişmedi. N1, X, Q koşulları her aşamada sınanıyor. Ayrı stil değerleri kayıtta var. Aşağıdaki birleşik başarı stil başına başarı anlamına gelmiyor.

## Serbest α

İlk dört ölçü sürekli RGB sınırlamasından sonra. Son sütun FP16 → RGB8 sonrasını gösteriyor. Hata ve uzaklıklar kanal başına RMS kod biriminde.

| Terim | N1 sınırı | α | N1 | X | Q | N3 | Saklanan N3 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 8 | 7,46 | 1,100586 | 7,43407 | 14,03409 | 1,94161 | 3,89233 | 3,90124 |
| 16 | 7,46 | 1,098877 | 7,45597 | 14,03721 | 1,94044 | 3,83302 | 3,84239 |
| 24 | 7,46 | 1,101685 | 7,45460 | 14,04128 | 1,94122 | 3,83081 | 3,83959 |
| 8 | 7,38 | 1,116333 | 7,37041 | 14,03338 | 1,94006 | 4,02178 | 4,03067 |
| 16 | 7,38 | 1,122070 | 7,37506 | 14,04693 | 1,94265 | 4,01237 | 4,02151 |
| 24 | 7,38 | 1,124878 | 7,37519 | 14,05199 | 1,94199 | 4,01278 | 4,02138 |

Tüm serbest katsayılar birden büyük. [Adım hesabına](QSTEPS.md) göre geniş aralıkta uçları tam izleyen bir yöntem her ardışık kodda en çok bir adım garantisi veremiyor. Bu bağımsız tanı herhangi bir belirli V3 maskesindeki olay sayısını belirlemiyor. Kısmi güvende eksik ölçümü düzeltirken bu renk yönü ayrıca sınanmalı.

## α = 1 ve yasal aralık

[İdeal piksel hesabında](GREYBOX.md) iki N1 bütçesinde de uygun sonuç bulundu. Ancak bu her piksele NVIDIA hedefinden hesaplanan bağımsız g verilmesini gerektiriyor. Üç uygulanabilir kestirim ailesini aynı sınırlarla denedik.

1. Doğrudan g için altı çözümde de ilk geçişte X eksiği 0,20403 ile 0,29873 kod. Sıkılaştırılmış karşılıkların hiçbirinde doğrulanmış çözüm bulunamadı.
2. [Kutu payı](evidence/roomfit.json) için 8 veya 24 terimi mevcut ortak yasal pay h ile h/(h+c) biçiminde yeniden ölçekleyip bütün katsayıları baştan eğittik. h, iki yönde ve üç kanalda en dar pay, c = 1, 4 veya 16 kod. 12 birleşimden hiçbiri geçmedi. 8 terim, c=16 ve N1 sınırı 7,46 iken ilk X açığı 0,04396 koda indi. Sıkılaştırma sonunda açık 0,04632. Bu yöntem kullanılmayacak.
3. [Sınır düzeltmesi](evidence/rimfit.json) için önceki kestirim ile uygulanabilen ortak kaymanın farkını yeni skaler girdi yapıp her aşamada katsayıları yeniden çözdük. Dört başlangıcın hiçbirinde en çok dört ek yönle geçiş yok. 8 terim ve 7,38 hedefinde dördüncü ek yönün Gram matrisinin en küçük özdeğeri 8,57 × 10⁻¹⁰ oldu. Eski 10⁻⁹ denetimi ilk çalışmayı durdurdu. Tekrarda aynı eşiği koruyup bağımlı durumunu kaydettik. Kalan üç yolun dördüncü aşamasında da X eksiği sürdü.

Bu sonuçlar tek bir ortak parlaklık kestiriminin olanaksızlığını göstermiyor. Filtrelenmiş veya sınıra takılmış değerleri hedeflemeden önce ham N3’e göre seçilen yönler, yasal RGB kutusunda yetersiz kalıyor. Bir sonraki araştırma için seçenek, ortalamaya dayanan ham hedef yerine g’nin yasal aralıkta çözülen ideal karşılığını yalnız eğitimde öğretmen olarak kullanmak. Ekran kodu hiçbir hedef görüntüsünü almayacak.

## Ek deney · Öğretmene göre seçim

[Uygulama](teacher.py) · [Kayıt](evidence/teacher.json)

Yukarıdaki öneriyi iki N1 hedefi için ayrı uyguladık. [İdeal ortak kaymanın](GREYBOX.md) aynı eğitim piksellerindeki değerini tam sayı pay ve paydadan tekrar elde ettik. 126 giriş teriminin her biri 1/4 ve 1 ölçeklerinde ortak yasal aralığa kırpıldı. Bu 252 terim arasından her adımda daha önce seçilenlere dik bileşeniyle hedefin kalan karesel hatasını en çok azaltanı seçtik. Önceki katsayılar her adımda yeniden çözüldü. Ardından 8, 16, 32 terim için asıl kısıtlı N3 hesabını, katsayı yuvarlamasını, RGB aralığını ve yedi aşamayı aynı biçimde sınadık.

| N1 hedefi | Terim | İdeal kaymaya RMS uzaklık | İlk çözümde en büyük X açığı |
|---|---:|---:|---:|
| 7,46 | 8 | 1,71283 | 0,11166 |
| 7,46 | 16 | 1,70120 | 0,12309 |
| 7,46 | 32 | 1,69413 | 0,12708 |
| 7,38 | 8 | 1,68432 | 0,26426 |
| 7,38 | 16 | 1,66990 | 0,23422 |
| 7,38 | 32 | 1,66403 | 0,23993 |

Öğretmene göre hata terim arttıkça azaldı. İstenen X uzaklığına yine ulaşılamadı. Altı durumda da iç sınırları sıkılaştırdıktan sonra alt sınırla eşleşen çözüm bulunamadı. Bu altı modelin hiçbiri hareket sınavına alınmadı. Yalnız eğitim verisinin kullanıldığı bu sonuçtan başka bütün parlaklık kestiricileri için bir olanaksızlık çıkarılamaz.
