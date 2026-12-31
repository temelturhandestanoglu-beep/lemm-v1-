# G2-T geçmiş deneyi

Bu yol PyTorch CPU üzerinde dondurulmuş uzamsal tahminin etkisini araştırır. Oyun ve bağımsız C++ yollarının kanıtı ayrı tutulur. Çalışma girdileri doğrusal RGB X, kesme ve isteğe bağlı hareket ile derinliktir. T, nesnesiz ikiz, yüzey yaşı, gerçek görünürlük ve HUD etiketi çıkarıma verilmez.

## Tekrarlama ve bileşim

S geçerli karede [0,1] aralığındaki dondurulmuş uzamsal çıktı, d=S−X. W, önceki düzeltmenin güncel pikselden geçmişe hareketle çift doğrusal örneğidir. İlk kare, kesme, geçersiz akış ve ekran dışındaki örneklerde ağırlık sıfır. Diğer karelerde yalnız bir önceki D saklanır.

    H = w × (W(Dönceki) − d)
    D = d + H
    Y = clip(S + H, 0, 1)

Bileşim bir konveks birleşimdir. D sınırlı kalır. Geçmiş iptal edilince güncel öğrenilmiş d korunur. `diagnose` ayrı ayrı Y, d, H, w ve kırpma öncesi S+H döndürür.

* `off` w=0. `simple` geçerli örneklerde w=0,30.
* `geometry` ve `learned` için verilen derinlikte geçersiz değer, geçersiz önceki örnek veya hizalı |Δz|>0,03 geçmişi reddeder. Eksik kılavuz ayrı bir durumdur. Geometri kuralı w=0,30 max(0,1−10‖ΔX‖∞). Akış eksikse çarpan 0,5'tir.
* `learned` w=0,5 sigmoid(θ·φ) kullanır. Yedi girdi sırayla 1, 10‖ΔX‖∞, 10‖W(Dönceki)−d‖∞, |Δz|/0,03, hız/8, akış var ve derinlik var bilgisidir. Ağırlıklar standart sapması 0,02 olan normal dağılımdan tohum 391 ile başlar. Ölçüm ve eğitim aynı `_unroll` işlemini kullanır. Geçmiş hedefle beslenmez.
* Dört kliplik yığında her klip üç ardışık kareden 24² ortak bir penceredir. Dondurulmuş S tam karede önceden hesaplanır. A yalnız renk, B bloklara ayrılmış, yarım piksele yuvarlanmış, zaman zaman geciken veya düşen akış, C geçerli hareket ve derinlik. Her adımda A, B, C ve C örneklenir. B, gerçek hareket etiketinden kontrollü bozulmadır. Eski oyunlarda optik akış başarısı anlamına gelmez.
* Adam, 0,04 öğrenme oranı, 80 adım, 552.960 örnek piksel-zaman konumu. Son durum kullanılır. Hata, kırpma öncesi S+H ile T farkıdır. Sağlam ağırlık ρ(e)=√(e²+1e−6). HUD dışı RGB ortalamasına, yaş 1 ve 2 hatasının 0,25 katı ve geometriyle eşleştirilmiş görünür yüzeylerde ρ(E−W(Eönceki)) ortalamasının 0,25 katı eklenir. Gerçek hareket kayıp için ayrıca taşınır. Geçersiz alanlar kayba girmez. Her adımın etkin sayısı ve kayıp bileşenleri `curve` içindedir.

## Karşılaştırma

`fit(train_paths, spatial_fn)` sıralı eğitim yollarını okur. `spatial_fn` F×H×W×3 NumPy float32 renk alır ve aynı boyda kırpılmış tahmin döndürür. `run(d, spatial_fn, mode, fit_result, guide="true")` maskesiz Y verir. Nesnesiz oynatmada x0, mv0 ve depth0 ayrı geçirilir. `stress(dev_paths, spatial_fn, fit_result)` hiçbir dosya yazmadan geliştirme sözlüğünü döndürür.

Dört kip doğru kılavuzlarda karşılaştırılır. Öğrenilen kapıda ayrıca renk, tahmini akış, derinliksiz, hareketsiz kılavuz, sıfır akış, ters işaret, çift ölçek, birleşik yanlış akış, bir kare gecikme, yarı boyutta kılavuz, ters derinlikten normalleştirme, geçersiz derinlik, ekran dışı, NaN akış ve her kare sıfırlama ayrı satırlardır. Yanlış akış tanı kontrolüdür. `patch` aynı UV parçasını dener. `stability` 192 karelik sabit, flaş, gidiş-dönüş, duruş ve sıfırlama deneyinde S'ye göre en büyük kanal farklarını verir. Bunlar T ile kalite ölçüsü veya gerçek oyun kararlılığı değildir.

## Ön pilot

`G2T-pilot-391` ilk uzamsal pilotla yapılan tanıdır. [Özet](../evidence/temporal-pilot.json) 16 ray2 eğitim ve dört geliştirme dizisini kapsar. Dondurulmuş ilk S, önceki kısa döngüde eğitildi. Bu kayıt yeni ray2 ana modelinin kararı için kullanılamaz.

|Kip|MAE|Titreşim|Yaş 1 iz|Yaş 2 iz|Yüzey 2→3|
|---|---:|---:|---:|---:|---:|
|Kapalı|0,0542294|0,0189927|0,0076789|0,0000002|0,0229823|
|Basit|0,0539070|0,0185802|0,0178595|0,0046427|0,0250539|
|Geometrik|0,0542057|0,0187946|0,0076971|0,0012042|0,0232646|
|Öğrenilmiş|0,0541064|0,0183925|0,0075937|0,0019717|0,0238648|

Dört sahnede titreşim ortalaması düşse de ikinci yaşta üç geçmişli kipte de ortalama iz artışı 0,001 sınırını aşıyor. Bu pilotta ana aday olarak seçilmediler. Nihai kabul için bağımsız sahne sayısı da yetersiz. Sabit hâldeki azami uzamsal sapma 2,98×10⁻⁸, sıfırlama sonrası fark 0. Öğrenilen kapıda flaştan bir kare sonra S'ye göre en büyük kanal farkı 0,01688. Geometrik kurala göre daha yüksek.

`python -m unittest discover -s tests -p test_temporal2.py -v` komutu sekiz küçük testi çalıştırır. İlk tanımda eksik kipler ve uzun dizi testi hata verdi. Tek değişkenli işaret, ölçek, geçersiz hareket ve ekran dışı kipleri ile 192 karelik sınama eklendi. Veri ayrımı, nedensellik, tekrar, kılavuz varlığı, ters derinlik, bozuk değer, etkinliğin korunması ve yedi parametrenin gerçekten güncellenmesi de denetlenir.

## Ana eğitim öncesi maske uyumu

İlk G2T-pilot-391 ve ek ret deneyi yaş kaybında ve genel piksel kaybında HUD dışı alanı kullanıyordu. Uzamsal ana eğitim, 3×3 girdisi aynı olduğu halde hedefi farklı eşleri ayrıca dışlıyor. Ana G2-T koşusunda destek bu açıdan eşitlendi. Önceki denemeler kendi koşullarıyla korunur.

Tekrar örneği, sıfır tabanlı 6. karede (x=5, y=4) işaretli belirsiz hedefin hem piksel kaybına hem 6. ve 7. karelerin zamansal kaybına girdiğini gösterdi. `test_training_excludes_unobservable_targets` aynı sorunu önceki 2. indis ile ve 3. indiste yarım piksellik ek destekle sınar. Yeni `visible-unambiguous-v2` maskesi piksel ve yaş terimlerinde HUD ve belirsiz alanı çıkarır. Zamansal terim ayrıca önceki renk örneğinin pozitif ağırlıklı tüm kaynak noktalarında geçerli hedef ister. Kılavuzlar, değerlendirme alanları ve eşikler değişmedi.
