# Tam kare denetimi

Bu dizin açılmış gerileme ve geliştirme kümeleri için. Hiçbiri bağımsız kabul üretmez. Kaynaklar yalnız g2 altındaki sabit kodu kullanır. Önce eski üreticilerden doğrulanmış ray2 ve Light32 önbellekleri gerekir. Çıktı dosyalarını ayrı geçici dizine yazın. Yeni araştırma kökünden komut çalıştırmak yerine aşağıdaki örnekte g2 kökü kullanılır.

```sh
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONPATH="$PWD/s32/next/pixel/geometry_motion:$PWD/s32/next/pixel:$PWD/s32/next:$PWD/s32:$PWD"
MODEL=s32/next/pixel/geometry_motion/models/D16.lnr
out=.work/geometry_motion/measure/replay
mkdir -p "$out"
python3 -B -m unittest discover -s s32/next/pixel/geometry_motion/measure
python3 -B -m measure.fault "$out/fault.json.gz"
python3 -B -m measure.levels "$out/levels.json.gz"
python3 -B -m measure.baseline "$out/plain.gz"
python3 -B -m measure.baseline --steps 1200 "$out/plain1200.gz"
python3 -B -m measure.disocclusion "$out/disocclusion.json.gz"
python3 -B -m measure.learn_visibility "$out/learn-visibility.json.gz"
python3 -B -m measure.regress "$MODEL" "$out/open.json.gz"
python3 -B -m measure.borders "$MODEL" "$out/borders.json.gz"
python3 -B -m measure.motion "$MODEL" "$out/motion.json.gz"
python3 -B -m measure.power "$MODEL" "$out/open.json.gz" "$out/power.json.gz"
```

## Hatanın başladığı yer

`p07m-fault.json.gz` kaydı her aile için en kötü ikinci yaş pikselinin sıfırdan başlayan kare, y, x indislerini, 28 komşuyu, derinlik ve hareket farkını, 27 giriş özelliğini, karışımı ve ayrı RGB düzeltmelerini verir. Sabit, hareketli ve hedefi değişen yüzeylerde ek hata (Y−Y₀)−(T−T₀). Eski renk yönü tanımsızsa mutlak hata ve parlaklık hatası korunur. Eski ölçerle ikinci yaş düz ve ters işaretleri birebir karşılaştırılır. Aynı girdinin ve iki ayrı ikizin tüm aile satırları eski P07m kaydına tam eşleşmek zorundadır.

| FP32 ikinci yaş ters iz | Açılmış sekiz aile | Ayrı sekiz geliştirme ailesi |
|---|---:|---:|
| X | 0 | 0 |
| P07m | 0,00507495 | 0,00136240 |
| İkizle aynı seçici | 0,00509510 | 0,00136385 |
| Serbest terim olmadan | 0,00385197 | 0,00117665 |
| Sadece uzak kroma eşlenmiş | 0,00084664 | 0,00246560 |
| Uzak 12–23 eşlenmiş | 0,00020880 | 0,00011665 |
| Uzak 12–26 eşlenmiş | 0,00006966 | 0,00007341 |

Örtücüsüz ikizden özellik taşıma sadece neden araştırmasıdır. Bu bilgiler oyunda kullanılamaz. Eşleme aynı yüze ait temel bilgiyi ve gerçek ışığın çevrede değiştirdiği renkleri birlikte etkileyebilir. Kroma ile sınırlı müdahale geliştirmede ters sonuç verdi. İki kümede ortak ilk hata, karışım öncesi uzak özelliklerin gövdeye girmesi. Sekiz açılmış ailede de 12–23 eşlemesi iz ortalamasını azalttı. İkinci yaşın en kötü örneği tripod-0, kare 20, x 81, y 6. D 120 ve V sıfırken sağ tarafta D farkı −42 ve Vx farkı −5,15 olan örtücü örnekleri var. İşaretli tepe −0,3948515. mill-0 kare 14, x 42, y 21 üzerinde tepe −0,3196075. Burada merkez Vx −3,285 iken uzak örneklerde fark −6,8 pikselin üzerinde.

`p07m-levels.json.gz` gerçek sRGB8 girişte ilk bozulan kodları gösterir. Örneğin hair near, 0. kare 5. satırda iki komşu 177/170/160 kodu 178/171/162 ve 178/171/161 oluyor. Yarım seviye kesişimi kayboluyor. Doğrusal uzayda tek renk doğru parçası oluşturan örnekler kodlamada kaydı. Sadece izdüşümlü renk uzayında yanlış destek oluştu. Tanı için yalnız ham uzaydaki desteğe geçildiğinde hair, reticle ve fence alt kümelerindeki sırasıyla 316, 48 ve 3 değişen piksel sıfıra indi. Sekiz yeni geliştirme deseninde toplam 7 değişim de sıfırlandı. Bu deney fiziksel ışık korumasına kanıt sağlamaz.

## Geometri ve tekrar

`inputs.geometry` ray2 yüzey yüksekliklerini o üreticinin bağıl biriminde tutar. Düzlem içi kamera dönüşünde aynı maddesel noktada Z değişmez varsayımı atlas dikişinde hata verebilir. Light32'de u merkezden yatay uzaklık, c ve s kamera açısının kosinüs ve sinüsü olmak üzere dünya Z değeri (120−D)c−us. Örtücü yalnız dünya X yönünde hareket ettiğinden Z korunur. Önceki kamera derinliği 120−(Z+(u+Vx)sₚ)/cₚ. Kamera deneyi aynı dünya noktasını önceki pozla yansıtır. İkizler daima kendi depth0 ve mv0 alanlarını kullanır. İlk kare, kesme, HUD ve ekran dışı eşleşme hareketi geçersiz kılar. Tam görüntü hatasında zor alanlar korunur. İdeal kimlik, yaş, karışmış kenar ve hedef yalnız ölçümde.

`borders` iki koşul kullanır. `missing` tüm geometri bulunmadığında eski renk girişidir. `plane` aynı deseni uzaklığı 8 olan ortografik bir yüzey üzerinde taşır. Piksel merkez dönüşümü ve bilinen düzlem ötelemesi analitik D,V üretir. Ayrı basamaklar ve sabit pozlama tablolarının önceki pozu aynıdır. Hareketli kalınlık çizelgelerinin ilk karesinde ve iki sabit kalibratörde önceki poz kullanılmaz. Bu çalışma, yüzeydeki doku ve çizgiyi inceler. Bağımsız hareket eden farklı derinlikteki örtücü ve yeni açılan arka plan ayrıca `motion` ile ölçülür. Orada 0,25 derinliğindeki kart kaldırılınca 0,8 derinliğindeki yüzey ve yalnız kamera hareketi kalır. Eski nedensellik denetiminin tek kare tekrarında aynı gerçek önceki derinlik saklanır. Kimlik zamanında 32 koyu koşul tek aileden gelir.

`baseline` ana denetim için 391 tohumlu 400 adımlık yeni 39→26→26→3 MLP eğitir. 1.823 katsayı, D16'nın 1.854 katsayısına yakındır. Aynı eğitim bankası ve satır sırası kullanılır. Ağa ham P07m ağırlığı yüklenmez. Girdide gözlenen 27 RGB özelliği ve 12 geometri özelliği vardır. `plain` kaydı D16 ile aynı 400 adım ve bankada. Eğitimin maliyeti ve GPU çalışma süresi aynı ölçülmedi. Metal ve taş kayıp çarpanları basit denetimde 0,45 ve 0,55, D16'da 0,85 ve 1,00. D16'da ilk 100 adım gövde donuk ve sonraki gövde öğrenme oranı daha düşük. Dolayısıyla fark doğrudan mimari katkı sayılamaz. `plain1200` aynı bankada ayrı uzun bütçe. `plain-initial` ise ikiz yüzey hesabı düzeltilmeden önceki bankadan gelen ilk çalışma. Son karşılaştırmaya katılmadı. Ayrıca dört komşuda derinlik ve akış anlaşmasını ölçen öğrenmesiz süzgeç, hafif bulanıklık, F, klasik, A1, renk, rastgele, tek piksel ve yeniden eğitilmiş A1 denetlenir. X ve diğer donmuş denetimlerin aile satırlarını `regress` üst dizindeki özetleri doğrulayarak açar. `power` denetim başına tek katsayıyı ray2 geliştirmede belirler, diğer panellere olduğu gibi taşır. Eşleşmeyen güç için sonuç belirsizdir. `check.review` karar girdilerini ham aile satırlarından tekrar üretir.

## İkiz verisi olmadan uzak örnek deneyi

`python3 -B -m measure.context "$out/context.json.gz"` gerçek D,V ile P07m uzak örneklerini eğitim yapmadan değiştirir. Her görüntü dizisinden aynı 2.048 HUD dışı piksel ve ölçülebilir ikinci yaş izlerinin tamamı alındı. İki ana ray2 ailesinin ikişer türevi ve sekiz Light32 geliştirme ailesi kullanıldı. ray2 sonuçları bağımsız sekiz aile desteğine sahip değildir. Eski modelin aynı seçkideki ilk tam kare hesabı ve yeniden kurulan örneklerin çıktısı arasındaki fark denetlenir. Uzak renk, büyüklük, koyu destek, tepe, izdüşüm ve güven hesapları modelden önce değişir. Hareket ve derinlikteki eksik değerler yeni kanıt sağlamaz.

| FP32 geliştirme | ray2 MAE | ray2 ters 2 | Light32 MAE | Light32 düz 2 | Light32 ters 2 |
|---|---:|---:|---:|---:|---:|
| P07m | 0,042683 | 0,012733 | 0,022654 | 0,000705 | 0,001362 |
| Öndeki derinlik | 0,045925 | 0,002190 | 0,022063 | 0,000465 | 0,000891 |
| Akış farkı | 0,046337 | 0,002994 | 0,022151 | 0,000564 | 0,000890 |
| İki koşul birlikte | 0,044421 | 0,004139 | 0,022458 | 0,000543 | 0,000888 |
| İki koşul ve karşı yönden örnek | 0,043956 | 0,006075 | 0,022426 | 0,000496 | 0,000933 |
| Uzak kanallar sıfır, kalan güven yeniden hesaplı | 0,056713 | 0,000001 | 0,020855 | 0,000134 | 0,000212 |

Burada öndeki derinlik merkezin %94'ünden yakın bir örnek, akış farkı bir eksende 1 pikselden fazla ayrışmadır. Bunlar deneme hipotezidir. Zorunlu eşik olarak kullanılmaz. Varsayılan müdahale kopuk örneği merkezle değiştirir. Karşı yön seçeneğinde karşı örnek de kopuksa merkez korunur. Uzak renkleri kesmek ray2'nin gerekli aydınlatma bilgisini de götürdü. Yalnız iz sayısını azaltmak bu kaybı gidermiyor. Bu tabloda ağırlık seçimi veya yeni kabul kararı yoktur.

## Açılmış ailelerde D16

Aday özeti 9a419b340f7427f0193d4a16d090f858def5fd0f554c892a633baa40a8e413eb. Her panelde sekiz aile var. `open.json.gz` içindeki aile satırlarından `check.replay` ile yeniden hesaplandı. Aşağıdaki değerler gösterim için yuvarlandı.

| Panel | Genel | Hareketli | Metal | Taş | Genel %95 aralık |
|---|---:|---:|---:|---:|---:|
| ray2 FP32 | 0,033885 | 0,027091 | 0,105052 | 0,028835 | 0,031770–0,035805 |
| ray2 sRGB8 | 0,033944 | 0,027165 | 0,105135 | 0,028875 | 0,031842–0,035872 |
| Light32 FP32 | 0,027282 | 0,027674 | 0,055506 | 0,029732 | 0,017594–0,037517 |
| Light32 sRGB8 | 0,027363 | 0,027776 | 0,055473 | 0,029815 | 0,017656–0,037618 |

| Light32 yaş | Düz FP32 | Ters FP32 | Düz sRGB8 | Ters sRGB8 |
|---|---:|---:|---:|---:|
| 1 | 0,000957 | 0,004609 | 0,001140 | 0,004776 |
| 2 | 0,000936 | 0,004102 | 0,001089 | 0,004220 |
| 3–6 | 0,000779 | 0,001232 | 0,000876 | 0,001327 |
| 7+ | 0,000162 | 0,000124 | 0,000185 | 0,000138 |

İki aktarımda da ray2 genel ve hareketli hata R42'nin üzerinde. Metal P07m ve R52'yi kaybetti. Taş R52 düzeyini korudu, P07m ve S32 düzeylerine erişemedi. FP32 ray2 genel K 1,002724 ve hareketli K 1,030315 iken sabit K 0,960766, taş K 0,771304. Light32 için B desteği yetersiz. K tanımsız. S32 karşılaştırması Silver oranı vermez.

İkinci yaş ters iz ortalaması P07m'ye göre FP32'de %19,18, sRGB8'de %17,35 azaldı. Buna rağmen tripod-0 ile mill-0 ailelerinin toplam katkısı hâlâ FP32'de %88,36. Kalan altı ailenin sekize bölünmüş toplamı 0,00047748. R52 düzeyi yine kaçıyor. Tripod-0 üzerinde FP32 en büyük ters iz 20. karede x 81, y 5 ve 0,427543. P07m tepesinden yüksek. Mill-0 üzerinde 14. karede x 42, y 21 ve 0,295295. Düz izde 2 ve 3–6 yaşları R50'yi, 3–6 ve 7+ P07m'yi aşmış. Her iki aktarımda tüm yaş ve yönler G32 engeline takıldı.

`motion.json.gz` içindeki tek koyu ailenin 32 koşulu da çözümsüz. FP32'de 109 ve sRGB8'de 110 sıfır ihlali çıktı. Aynı yüzeyde kamera tepe farkı sırasıyla 0,00726032 ve 0,00686763. İdeal kimlik ve gerçek aydınlatma hedefleri ayrı değerlendirildi.

## Açılma algısı

`disocclusion.json.gz` yalnız geliştirmede 12 bağıl tolerans, eğim kapalı/açık ve üç oy eşiği içeriyor. Kalan sekiz deneyde en küçük kareler ve üç yinelemede artıkla ağırlıklandırılmış ortografik kamera modeli kullanıldı. Kamera ile açıklanamayan hareket önceki görüntüye dağıtıldı. Ön yüzeyin geçerli, aynı derinlikteki dört komşu desteğine göre önceki örtücü hareketi sınandı. Ayrı deneyde önceki karede ölçülen hareket artığı bir kare saklandı. Geçmiş RGB kullanılmadı.

| Aile ortalaması, kesinlik / duyarlılık | Sabit 0,0075 | 0,20 ve oy 0,65 | Dağıtma | Dağıtma ve önceki artık |
|---|---:|---:|---:|---:|
| ray2 | 0,684 / 0,937 | 0,935 / 0,917 | 0,919 / 0,882 | 0,937 / 0,924 |
| Light32 | 0,746 / 0,976 | 0,916 / 0,944 | 0,972 / 0,938 | 0,989 / 0,974 |
| field | 0,553 / 0,983 | 0,993 / 0,934 | 0,962 / 0,991 | 0,979 / 0,980 |
| studio | 0,853 / 0,957 | 0,981 / 0,908 | 0,939 / 0,768 | 0,957 / 0,798 |

İlk üç üreticide en düşük kesinlik ve duyarlılığı yükselten yöntemler geliştirmede seçildi. Studio'da ayrıca denendi. Ray2 geliştirmede yalnız iki ana soy var. Gerçek dağıtma deneyi D16'nın içinde değil. İlk koşulda yanlış pozitiflerin ray2'de 3.424, Light32'de 14.562, field'da 34.057 tanesi önceki hareketli örtücüye hiç dokunmuyor. Sabit yüzeyin derinlik basamağı da örtülme gibi görünebiliyor. Önceki akış artığı ile bu sayılar 363, 0 ve 0'a indi. Studio'da hız ve dönme çeşitliliği sonucu zayıflattı. Burada %1,5 ve eğim denetimi ile 0,957 / 0,956 bulundu. Tek ayar bütün üreticilerde başarılı olmadı. Bölgeler, yanlış ret, yanlış kabul, eksik gözlem, ham sayılar ve yeterli aile bulunan yerde %95 aralık kayıtta.

İlk araç çalışmasında olumlu kestirimi bulunmayan aile için kesinlik hesaplanamadı. Bu durum eksik ve başarısız olarak kodlandı. Değişken gölgelemesi nedeniyle yarım kalan tarama da düzeltilip tüm ailelerde tekrarlandı. İlk geometrik tekrar denemesinde JSON sırasına göre ayrılan aileler yeniden örnekleme sırasını değiştirdi. Sabit ölçerin aile sırası geri yüklenerek ham satır ve özet eşitliği yeniden denetlendi.

## Aynı girdide diğer denetimler

| MAE | MLP 400 | MLP 1.200 | D,V süzgeci | Hafif bulanıklık | F | A1 |
|---|---:|---:|---:|---:|---:|---:|
| ray2 FP32 | 0,040717 | 0,035854 | 0,050553 | 0,051608 | 0,051717 | 0,043840 |
| ray2 sRGB8 | 0,040755 | 0,035894 | 0,050570 | 0,051641 | 0,051701 | 0,043802 |
| Light32 FP32 | 0,031309 | 0,038154 | 0,021643 | 0,021683 | 0,021533 | 0,044592 |
| Light32 sRGB8 | 0,031314 | 0,038208 | 0,021715 | 0,021744 | 0,021603 | 0,044611 |

Basit ağın uzun eğitimi ray2 hatasını düşürürken Light32 hatasını büyüttü. İki ağın D16 ile eşleştirilen girdi ve destek sayıları aile bazında tutuldu. F, klasik, renk, A1 ve diğer donmuş RGB denetimleri derinlik ya da vektör almadı. `power.json.gz` içindeki eşleme katsayıları S32 için 0,9204289741 ve R42 için 0,4421023581. FP32 geliştirme kümesinde tekrar farkı 0 ve tolerans 0,000001. Burada güç eşleşti. sRGB8 geliştirmede ve dört gerileme panelinde eşleşme doğrulanamadı. Eş güç sonucu belirsiz.

`borders.json.gz` hem eksik geometri hem analitik düzlemde D16'yı ölçer. P1 10.080 örnek, 18 basamak ve sıralı 74.830 sRGB8 kenarı tamamlandı. P1 konum ve kalınlık sapması sıfır. Kayıp, ek, çift kenar, ayrılma, ince şerit kaybı ve yeni kırpma sıfır. Uzatılmış şekiller de geçti. `guard.lnr` ve `guard-borders.json.gz` eğitimden önce P07m ağırlıkları ile güven sınırlamasını ayrı ölçer. Aynı kenar kusurları bu pilotta da sıfır. Düzlemde desen korunması, hareket eden bağımsız yüzeylerdeki koyu iz sorununu çözmedi.

## Eğitimden öğrenilen görünürlük

`learn-visibility.json.gz` tanı için dört ayrı ağın ağırlıklarını, adımlarını ve ham sayımlarını verir. Bu tahminler D16'nın oyun yoluna ve kabul hesabına bağlanmadı. 40 eğitim dizisinin her birinden hareketle eşlenmiş, önceki derinliklerden en az biri ön yüzey gösteren 4.096 ayrı konum seçildi. Toplam 163.840 gözlemin 61.094'ünde üreticinin bağımsız örtücü doğrusu var. Diğer tüm konumlar ve eksik ölçümler sınamada korundu. Öğrenciler yalnız eğitimde 391 tohumuyla aynı örnek sırasını, 1.200 adımı ve 512 örnekli yığınları kullandı. Geliştirmede eşik 0 logit. Hiçbir girişte üretici adı, yüzey kimliği ya da ideal açılma yok.

Doğrusal deneyde 17 giriş ve bir sabit olmak üzere 18 katsayı kullanıldı. İlk sekiz giriş V ile izdüşürülmüş D farklarının ayrı örnek destekleri. Sonraki beş girişte kamera artığı, hız ve önceki görüntüye dağıtılmış hareket, son dört girişte ayrıca önceki çerçevenin hareket artığı ve hızı var. Bu son dört özellik bir önceki geometri ölçümünün saklanmasını gerektirir. İlk sekiz giriş bile eşleme için V ister. Yalnız D sınaması olarak sayılmadı. MLP deneylerinde bir gizli katman ve 16 ReLU var.

| Aile ortalaması, kesinlik / duyarlılık | Doğrusal | 8 girişli MLP | 13 girişli MLP | 17 girişli MLP |
|---|---:|---:|---:|---:|
| ray2 | 0,965 / 0,956 | 0,938 / 0,952 | 0,946 / 0,976 | 0,959 / 0,971 |
| Light32 | 0,985 / 0,981 | 0,919 / 0,969 | 0,974 / 0,996 | 0,975 / 0,993 |
| field | 0,981 / 0,978 | 0,999 / 0,915 | 0,960 / 0,993 | 0,966 / 0,990 |
| studio | 0,965 / 0,898 | 0,974 / 0,925 | 0,939 / 0,893 | 0,927 / 0,903 |

Doğrusal modelin Light32 aileleri için %95 aralığı kesinlikte 0,9818–0,9889 ve duyarlılıkta 0,9788–0,9836. Field için sırasıyla 0,9716–0,9897 ve 0,9723–0,9833. Aynı tahminde Light32 sabit yüzeyde kaçan açılma yok. Karışmış kenarlarda 2.443 açılmanın 911'i kaçmış ve 706 yanlış pozitif eklenmiş. Studio'da ince aralıklı kömür rengi şeklin duyarlılığı 0,5942'ye düşüyor. Bu sonuçlar genel geçer %95 başarısı göstermiyor. Öğrenilen tespit, görüntü hatasını azalttığına da tek başına kanıt sağlamaz.

## Ön planın kamera kestirimine etkisi

```sh
python3 -B -m measure.boundary "$out/learn-visibility.json.gz" "$out/boundary.json.gz"
python3 -B -m measure.isolation "$out/learn-visibility.json.gz" "$out/isolation.json.gz"
```

İlk on müdahale aynı doğrusal kestiricinin eşiğini ve hareketli ön yüzey desteğini değiştirdi. `front-0.35` ile studio duyarlılığı 0,9405'e yükselirken kesinlik 0,9252'ye düştü. Her iki sınır birlikte sağlanamadı.

İlk kamera hesabı, en yakın beşte birlik kısmı yalnız ilk yinelemede dışarıda bırakıyordu. İnce, bağımsız hareket eden bir yüzey sonraki yinelemelerde kamera hareketine katılabilir. İkinci deneyde aynı doğrusal kestiriciyi dondurup her yinelemede en yakın dörtte birlik bölümü kamera hesabının dışında tuttuk. Bu alan puanlamaya tam katılıyor. `extend-0.5` için merkez akışının bu ikinci kamera tahminine uzaklığı 0,5 pikselden az olmalı. Önceki yüzey Z beklentisinin %3'ünden daha fazla öndeyse, hızı 0,05 pikseli ve kamera hareketinden farkı 0,5 pikseli aşıyorsa o komşunun oyu dikkate alınır. Toplam ağırlık 0,5'i aştığında açılma eklenir. Diğer piksellerde doğrusal karar korunur. Koşullar geliştirmede denenmiştir. Ayrı bir geçmiş hız ve artık tamponu gerekir.

| Geliştirme aile ortalaması | Kesinlik | Duyarlılık | Yanlış kabul | Yanlış ret | Kapsama |
|---|---:|---:|---:|---:|---:|
| ray2 | 0,962762 | 0,960368 | 0,039632 | 0,001734 | 0,990256 |
| Light32 | 0,984831 | 0,981584 | 0,018416 | 0,000727 | 0,997178 |
| field | 0,977125 | 0,983349 | 0,016651 | 0,000538 | 1,000000 |
| studio | 0,956162 | 0,956019 | 0,043981 | 0,001829 | 1,000000 |

Bu birleşim dört genel ortalamada %95'i aştı. Studio kesinlik aralığı 0,9189–0,9804 ve duyarlılık aralığı 0,9177–0,9806. İki alt sınır da %95'in altında. Light32 karışık kenarların ham toplamında kesinlik 0,6820 ve duyarlılık 0,6390. Ray2 yalnız iki ana soya sahip. Eşik araması ve zayıf alt gruplar nedeniyle bu yöntem bir sonraki çalışma için tanı sonucu olarak saklandı. D16 kabulüne eklenmedi. `plain` için ikinci 400 adımlık çalışma ile aynı ağırlıklar ve tüm ölçerlerin tam tekrarı bayt düzeyinde doğrulandı.
