# S32'de hale ve yeniden görünme izi

**Karşı örnekli varyant elendi.** Geliştirmede birinci yaştaki ileri iz %49,5 azaldı. Buna karşılık dört dizinin tamamında fiziksel RGB hatası büyüdü. Ortalama artış %22,1 oldu. Ters iz alanı da arttı. Eşikleri karşılayan bir düzeltme bulunamadı.

Bu çalışma ana deney sonrasında yazılan [ayrı ön kaydı](hale-on-kayit.md) izledi. Veriler ray2-1'in eğitim ve geliştirme bölümleriyle sınırlı kaldı. İki geliştirme ailesindeki dört dizi sekiz aile koşulunu karşılamaz. Sonuçlar yalnız tanı amaçlıdır. Ana sınav ve oyun görüntüleri kullanılmadı.

## İz hangi katmandan geliyor?

İki 3×3 evrişimden birinde komşu girdilerini merkez değeriyle değiştirince her giriş ve çıkış kanal çifti için dokuz ağırlığın toplamı merkezde kalır. Sabit girişte yanıt korunur. Aynı donmuş ağı iki komşuluk da kapalı (C), yalnız ilki (A), yalnız ikincisi (B) ve ikisi açık (Y) olmak üzere dört kez çalıştırdık. ReLU, sapma, RGB çıkışı ve kırpma aynı kaldı. Birinci katman payı ((A−C)+(Y−B))/2, ikinci katman payı ((B−C)+(Y−A))/2. İki payla C'nin toplamı Y'yi verir. Paylar komşulukların doğrusal olmayan etkileşimini eşit böler. Eksi pay hatanın bir bölümünü diğer katmanın giderdiği anlamına gelir.

|Özgün S32 ölçüsü|Merkez C|İlk katmanın payı|İkinci katmanın payı|Tam ağ Y|
|---|---:|---:|---:|---:|
|İdeal basamak, parlak tepe|0|0,121867|−0,016378|0,105489|
|İdeal basamak, koyu tepe|0|0,033652|−0,003440|0,030212|
|Yaş 1, eski renk yönü|0|0,006184|0,006725|0,012909|
|Yaş 1, ters yön|0|0,003072|0,002820|0,005892|
|Fiziksel kenarda T'den açık kalan hata|0,006572|0,002179|−0,001818|0,006934|
|Fiziksel kenarda T'den koyu kalan hata|0,027111|−0,000808|0,002879|0,029182|

İdeal basamak için her katman tam ağın tepe noktasında, aynı işaretle ve kendi plato hatası çıkarılarak ölçüldü. Parlak tepe artan yatay koordinatlı gri basamakta, koyu tepe azalan düşey koordinatlı gri basamakta oluştu. İkisinde de kenara uzaklık 0,5 pikseldi. Koyu tepede etkileşim Y−A−B+C = −0,107418. İki komşuluğun etkisini bağımsız doğrusal terimler gibi okumak bu yüzden yanıltır. Fiziksel kenarlar X'in 3×3 parlaklık aralığının en az 0,10 olduğu HUD dışı piksellerdir. Burada ölçülen T'ye göre mutlak hatanın iki yönü gerçek aydınlatma farklarını da içerir.

İlk katmanın iki basamak tepesine daha fazla katkı verdiği hipoteziyle uyum var. İleri izde aynı hipotez tutmadı. İkinci katmanın katkısı az farkla daha yüksek çıktı.

Özgün yüzey ölçer 7.298 geçerli yaş 1 örneği buldu. Nesnesiz ikizle merkez RGB hepsinde aynıydı. İlk fark 2.795 örnekte 3×3 içinde, 2.604 örnekte yalnız dış 5×5 halkasında kaldı. Diğer 1.899 konumda 5×5 girdilerin tümü aynıydı ve iki ağın da en büyük ikiz RGB farkı sıfırdı. Özgün S32'de yalnız dış halkadan kaynaklanan ileri iz toplamı 24,424, tüm örneklerinki 94,069 oldu. Bu oranda pikseller birleştirildi. Tablolarda her dizi eşit ağırlıklıdır. S32 geçmiş okumaz. Önceki renk yalnız ölçüm yönünü tanımlar. Mevcut karedeki komşular, eski renk yönünde ölçülebilen bir farkı tek başlarına üretebiliyor.

## Tek eşli eğitim

Özgün tohum 391 kontrolünün ilk ağırlıkları, veri kimliği, dört başlangıç doğrulaması ve eğitim bütçesi doğrulandı. İki eğitim de 400 Adam adımı ve 921.600 örnek piksel konumu kullandı. Yalnız varyant yeniden eğitildi. Her çift adımın dördüncü yamasını ayrı tohumlu 100 basamak ile 100 hareketli daireden biri aldı. Hedefi girişine eşit olan bu yamalarda 2.291 yeni açılan konum vardı. Özgün ışık hedefli yama sayısı 1.600'den 1.400'e düştü. Kazanç veya kaybın ne kadarının daha az fiziksel veri görmekten geldiği ayrıştırılmadı.

İlk dört geliştirme karesindeki seçim hatası özgün S32'de adım 400'de 0,042582, varyantta adım 360'ta 0,054404 oldu. Aşağıdaki tablo geliştirmedeki **96 karenin tamamını** kapsar. Yaş ve yön, nesneli ve nesnesiz dizilerin iki ayrı çıktısından özgün ölçerle hesaplandı. 2→3 geçişinde 4.112 doğrulanmış yüzey örneği vardı.

|Ölçü|Ham X|Özgün S32|Karşı örnekli S32|
|---|---:|---:|---:|
|RGB MAE|0,062358|0,039732|0,048520|
|Doku|0,016343|0,016159|0,016224|
|Renk farkı|0,008843|0,009134|0,009409|
|Titreşim|0,018564|0,018868|0,018934|
|Koyu alan titreşimi|0,016512|0,014055|0,015216|
|Yüzeyde 2→3 sıçraması|0,029616|0,022310|0,026263|
|Yaş 1 ileri iz|0|0,012909|0,006518|
|Yaş 1 ters iz|0|0,005892|0,005892|
|Yaş 1 ileri iz alanı|0|%31,07|%29,39|
|Yaş 1 ters iz alanı|0|%36,20|%37,39|
|Yaş 1 arka plan hatası|0,075281|0,058279|0,068118|
|Yaş 2 ileri iz|0|0,00000026|0,00000062|
|Yaş 2 ters iz, yaş 3–6 ve 7+ iki yön|0|0|0|
|Kırpılan kanal oranı|0|0,000418|0,001477|
|Ten RGB MAE|0,035183|0,018284|0,018290|
|Saç|0,051072|0,034206|0,034978|
|Kumaş|0,019757|0,011985|0,014880|
|Metal|0,232214|0,144380|0,191866|
|Taş|0,050035|0,028802|0,039362|
|Bitki|0,032057|0,020753|0,021314|

En büyük sahne kaybı saddle-1'de +0,012266 MAE, aynı sahnede metal kaybı +0,063022 oldu. tent-1'de ters iz +0,001422 ile 0,001 sınırını aştı. Ortalama ters izin neredeyse aynı kalması bu kaybı gizliyor.

## Faz ve hareket

|[Faz taraması](faz.md)|Özgün S32|Karşı örnekli S32|
|---|---:|---:|
|En büyük iç faz ve dönem farkı|0|0|
|18 basamakta en yüksek parlak tepe|0,105489|0,061166|
|En yüksek koyu tepe|0,030212|0,004397|
|İlk neslin gri basamağında parlak genişlik, px|2,5|3,5|
|Aynı basamakta koyu genişlik, px|1,5|0|
|Alt piksel hareketinde işaret değişimi|12/2.496|0/2.496|
|Altı hareket boyunca ortalama profil titreşimi|0,000923|0,000425|

İki tepe %42,0 ve %85,4 küçüldü. Gri basamakta parlak genişlik bir piksel arttı. Her iki tepe de varyantta çapraz gri basamağa geçti. İleri izin azalması, tüm iz ve hale ölçülerinin geçtiğini göstermiyor.

**Sonraki deney önerisi.** Yeni bir ön kayıtta aynı fiziksel yama sayısını koruyarak, yalnız T ile T0 eşit ve X ile X0 merkezleri aynı olan yeni görünür konumlarda iki ağ çıktısına eşitlik kaybı uygulanabilir. Bu yaklaşım mutlak renk düzeltmesini yasaklamadan ikizler arası iki yönlü farkı cezalandırır. Hesap bütçesi çift geçişli eş denetimle karşılaştırılmalı. Metal, ters iz alanı ve parlak genişlik ayrıca izlenmeli. Bu ek eğitim yapılmadı.

## Yeniden üretim

`g2` içinde, sabitlenmiş PyTorch ortamı ve özgün eğitim/geliştirme dosyaları hazırken yeni bir çıktı dizini seçin.

```sh
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python halo2.py .work/scene2/.work .work/yeni-hale
```

[Ölçüm kaydı](../evidence/hale.json.gz) tam faz taramasını, dizi bazında yüzey ölçülerini, katman katkılarını, örnek sayılarını ve kimlikleri içerir. Yerel en iyi ağırlık özeti `946926ea6b294e89c700e4123ab72cbb265519edd12e39e6716a5601fd6c60ec`. Eğitim eğrisi, ağırlık ve devam dosyası yalnız özel çalışma dizininde kalır.
