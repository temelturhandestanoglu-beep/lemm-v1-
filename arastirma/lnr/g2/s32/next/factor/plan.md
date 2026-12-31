# R42 izinin kaynağı

Önceden açılmış ray2 ve Light32 eşlerini kullan. Ağırlıkları ve kabul eşiklerini değiştirme. X ve nesnesiz X₀, aynı örnekleme ve aktarım. Her eşte önce R42'nin ayrı çıktısını yeniden hesapla. Yeni bir kör sınav açılmayacak.

İki faktörlü değişim çalışması. Her iki görüntüde de nesneli karenin 1) tek karışım katsayısını, 2) yerel destek, çukur ve koyuluk katsayılarını, 3) ikisini birden kullan. Sonra aynı üç kontrolü nesnesiz kareden türetilen değerlerle yinele. Bir kareye ilişkin bilgi öbür tekil girdide yoktur. Bu altı karşılaştırma yalnız tanı içindir. Nihai uygulama olamazlar.

İlk, ikinci, 3–6 ve 7+ yaşta aynı maskede ileri ve ters izleri, örnek sayılarını ve en büyük etkiyi aile başına sakla. En az 64 geçerli pikseli olan ailelerin eşit ortalamasını kullan. Eski tüm aile değerleri R42 ile uyuşmalı. Sonuçlar durum kararını değiştirmez.

## Yeni eğitim

R42’de ray2 ilk yaş hayalet izi karışım kararını eşleyince 0,001149’dan sıfıra yakın düzeye indi. Yerel destek eşlemesi tek başına bu sonucu vermedi. Yeni deneyde tam 32×32 örnekleri ve karşılık gelen örtücüsüz ikizleri kullan. R49 karışım katsayısının doyma eşiğinin 0,25 ötesine ulaşmayı öğrenir. R50 her karede 1.024 örneğin en fazla 40’ını altı düzeyli RGB paletinden en olumsuz renge çeviren durum için aynı kaybı kullanır. Eğitim yalnız train ve işlemsel örnekleri okur. Paylaşılan iki uzman sabittir. Aynı tohum 391, aynı 1.200 adım, aynı Adam. İki alanda iki aktarım, yaş ve malzeme kaybı ile yalıtılmış Neverball’da hangi uzmanın yanıt verdiğini kaydet. Önceki kabul eşikleri yürürlükte. Açık regresyon başarı onayı veremez.

## Sabit iki uzmanın erişebileceği taş hatası

ray2 FP32’de taş ve metal gruplarında sahne ölçerini değiştirmek yeterli olabilir mi? R42, R49 ve R50'nin ortak iki uzman çıktısıyla, her karede her grup için T'ye bakarak en iyi tek karışım değerini seç. Ayrıca her piksele ayrı değer vermeye izin ver. Sınırlama ve mutlak hatanın tüm kırılma noktalarını kontrol et. Bir grubun erişebildiği en düşük ortalama hata S32'den kötüyse aynı ağırlıklar ve aynı görüntü desteği ile yalnız ölçeri değiştirmek o grubu kurtaramaz. Bu sonuç eğitim veya kabul ölçüsü olamaz. Yeni bir sınav açılmaz.

## Doğrudan kolu değiştirme

Kare başına en iyi katsayı taşta 0,027855 hataya erişti. Piksel başına bile arch-0, prism-0, stair-0 ve vault-0 S32'nin 0,001 sınırını aştı. Karışım kararını yeniden ayarlamak aynı iki uzmanla yeterli olamaz. R49'un karışım ölçeri ve film uzmanını sabitle. R51 ve R52’de doğrudan kolu aynı gerçek ışın hedefi, dengeli malzeme örnekleri ve yalnız eğitimde S32'nin daha yakın, yönü doğru, aralık ve enerji taşması olmayan önerisiyle güncelle. Girdi, hedef ve öğretmen aynı gözlem ve aktarımda olsun. İkinci ağda yalnız ilk katmanın yerel değişim ve gradyan girişlerini serbest bırak. Yinelemeler ve sıralama ortak. Hareketli nesne için arka plan ikizlerindeki farkı cezalandır. Açık iki regresyon, hareketli yüzey ve Neverball etkisi değerlendirilecek. S32 öğretmeni dağıtılan çalışma zamanında yoktur.
