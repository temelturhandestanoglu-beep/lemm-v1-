# 16. seri başlangıcı · Üç görsel stile ortak katsayılar

**Yalnız 96 eğitim bölgesinde ölçülen matematiksel sınırlar.** [15. seride](GAP.md) toplam N3 daha iyi görünürken yalnız Natural stili iyileşiyordu. Bu kez üç stile ayrı eğitim koşulları koymanın ortak katsayıları nasıl etkilediğini ölçtük. Yeni bir aday, kullanılan görüntülerin tümü üzerinde sonuç veya gerçek donanım ölçüsü yok. V3 model çözümüne girmiyor. Nihai kabul eşikleri değişmedi.

## Deney

X giriş, P ve Q iki ara görüntü, N1 ile N3 NVIDIA karşılaştırma görüntüleri. Tüm ölçüler 8 bit kod cinsinden RMS. [Bant tabanının](bandbasis.py) üç iç içe uzayı var.

- 20 katsayıyla tahmin yalnız X ve Q kullanır.
- 32 katsayıyla P değişimi ek olarak üç kanalı birlikte kaydırabilir. Sınır öncesi iki kanal farkını değiştiremez.
- 44 katsayı P’nin renk farklarına da etkisini serbest bırakır.

Her stilde fazı sıfır olan 32 bölge kullanıldı. Üç stilde eşit sayıda piksel var. Yalnız son sınırlama öncesi Y = Q + Fw ele alındı. Daha önceki birleşik eğitim şartları RMS(Y−N1) ≤ 7,46, RMS(Y−X) ≥ 14,03 ve RMS(Y−Q) ≥ 1,94 olarak korundu. Her stilde ayrı ayrı sağlanacak ilave şartlar iki şekilde denendi.

1. Aynı üç sınırı üç stilin her birine doğrudan koy.
2. N1 üst sınırını her stilin RMS(Q−N1) değeriyle orantılı dağıt. X ve Q alt sınırlarını RMS(Q−X) ile orantılı dağıt. Her sütunun üç stil üzerindeki kareli ortalamasının kökü birleşik sınırı aynen verir. Bu durumda üç stilin tüm ek şartlarını sağlayan bir model birleşik şartları da sağlar.

[İlk hesap](stylebound.py) her stile farklı katsayılar tanıyıp oluşabilecek en düşük N3 hatasını ölçüyor. [İkinci hesap](stylejoint.py) aynı üç stil için tek bir katsayı takımı arıyor. Birleşik sütunu yalnız özgün toplam şartlarla ortak katsayıyı gösterir. Diğerleri ek şartları içerir. Değerler doğrusal uzay için ulaşılabilen en küçük RMS(Y−N3) değerleridir.

| Boyut | Birleşik | Eşit ayrı | Eşit ortak | Orantılı ayrı | Orantılı ortak |
|---|---:|---:|---:|---:|---:|
| 20 | 3,91169 | 4,15585 | Uygun çözüm yok | 3,89179 | 3,98990 |
| 32 | 3,82812 | 3,95023 | 4,13746 | 3,80611 | 3,92953 |
| 44 | 3,78122 | 3,88579 | 4,07029 | 3,75552 | 3,86753 |

Orantılı ortak hesapta Standard, Natural ve Cinematic hataları 32 boyutta sırasıyla 4,21645, 4,08904 ve 3,43873. 44 boyutta 4,14921, 4,06658, 3,33471. Son sınırlama ve katsayıların 1/8192 adımla yuvarlanması bu ölçümün dışında. Aynı katsayıların uygulamada bu değerleri sağlayacağı varsayılmamalı. [Stil başına matrisler](evidence/stylebound.json) ve [ortak çözümler](evidence/stylejoint.json).

## Doğrulama ve başarısız çözüm

Her hata karesi [w,1] vektörünün bir ikinci derece formudur. Dokuz koşulun her biri gᵢ(w) ≤ 0 biçimine getirildi. Amaç fonksiyonuna negatif olmayan katsayılarla bu dokuz koşulu eklemek bir alt sınır verir. Toplamın katsayı matrisinin pozitif tanımlılığı, durağan noktası, bütün koşullar ve adayın hata karesiyle alt sınır arasındaki fark denetlendi. Beş başarılı ortak çözümde en büyük mutlak fark 8 × 10⁻¹⁴ kod karenin altında. Bunlar yalnız sayısal duyarlıkta doğrulandı.

20 boyut ve eşit dağılım birlikteyken SLSQP tekil matris hatasıyla durdu. [Ham sonuç](evidence/stylejoint.json) başarısız olarak tutuldu. Bu hata tek başına çözümsüzlük kanıtı oluşturmaz. Ayrı denetimde üç stil ve her birinde N1, X, Q sırasıyla şu negatif olmayan ağırlıklar kullanıldı.

~~~text
(325, 155, 21, 300, 176, 0, 23, 0, 0) / 1000
~~~

Tüm koşullar sağlansaydı ağırlıklı toplam en fazla sıfır olurdu. Oysa sabit terimden ayrıca 0,09 çıkardıktan sonra bile matris pozitif tanımlı. [Bağımsız test](test_stylejoint.py) dosyadaki ondalıkları kesirlere çeviriyor ve simetriyi, ardından her eleme adımındaki pozitif köşegen değerini tam aritmetikle denetliyor. Dolayısıyla bu kayıtlı matrislerle söz konusu toplam her w için 0,09’dan büyük. Sonuç yalnız bu 20 boyut, tek ortak katsayı vektörü ve ek eşit dağılım koşuluyla sınırlı. Görüntünün tümü veya diğer V4 mimarileri için genellenemez.

## Sonraki araştırma

Küçük uzayda renk farklarını P’ye kapatmanın sağladığı korumayı, X ile Q arasındaki yön ve kanal büyüklüğüne bağlı doğrusal olmayan terimlerle genişlet. Sabit görüntü için çalışma sırasında stil adı seçilmemeli. 96 bölgeyle sınırlı öğrenimde eğitim sonrası RGB sınırı, kanal yönü, etki ve kısmi güveni yeniden ölç. Başarısız girişimleri de kaydet. Glint, 18 ışık durumu ve 32.768 merkez daha önce incelendiği için gelecek sınavda bağımsız veri sayılmamalı.

Odak dizininde DATA dokuz JPEG’in bulunduğu mutlak dizindir. İlk iki komut girdilerden yeniden üretir. Diğerleri kaydı kullanır.

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -B stylebound.py "$DATA"
python3 -B stylejoint.py --rerun
python3 -B stylejoint.py
python3 -B -m unittest test_stylebound test_stylejoint
~~~
