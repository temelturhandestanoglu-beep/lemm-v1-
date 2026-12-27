# Fern · Aynı merkez rengi, farklı yüzey

Bu kayıt 18. serinin yalnız girdilerini tanımlar. [Üreteç](fern_scene.py) ve [altı denetim](test_fern_scene.py) görüntü modeli çağırmaz. Girdi görüntülerinin, hareket rehberlerinin, güven alanının, geometri ve maskelerin birlikte hesaplanan SHA-256 özeti `7cf56db5a5609208daf25056332454c647e930151ac13cbf7a1b5983f4839560`. Üreteç dosyasının özeti `572e6c937a6ce87d5a93354f57992007e6ea2511d10aadf491b12b36bdc5b07b`.

## İki ayrı belirsizlik

1. Öndeki yaprak çekildiğinde arkadaki yaprak veya koyu duvar görünebilir. İki ayrı yüzey aynı pigmenti taşır. Merkez RGB değeri **tam olarak (18, 23, 25)** kalabilir. Doğru hareketle izlenen 12.392 böyle gözlemin 8.688’inde en az bir komşunun rengi değişiyor. Kalan 3.704’ünde merkez ve dört komşunun tamamı aynı kalıyor.
2. Işık değiştiğinde merkez rengi değişebilir. Duvarın aynı noktası önceki karede de görünür olan 29.288 gözlemde değişimi yalnız aydınlatma oluşturuyor. Bunların 17.920’sinde güven tam. Önceki maddedeki 12.392 örneğin 7.880’inde de güven tam.

İlk kümede renk farkının sıfır olması yanlış yüzeyi gizler. İkincisinde sıfırdan farklı renk farkı doğru eşleşmeyle uyumludur. Bu kümelerin tanımında aday çıkışı, hedef veya öğrenilmiş eşik kullanılmıyor.

## Sahne

Birbirini örten iki eğrelti dalı, farklı derinliklerde ters yönlere hareket eder. Her dal kıvrımlı ince sap ve yedi çift sivrilen yapraktan oluşur. Öndeki dal her zaman arkadakini örter. Yaprak uçları ve saplarında farklı yeşiller bulunur. Duvar çizgili ve koyudur. Soğuk ve sıcak renklerdeki eğik ışık şeridi yalnız duvara düşer. Duvarın en yüksek kanal değeri 80 koddur. Girişlerde örnekleri karıştırma, kenar yumuşatma veya uzaysal filtre yoktur. Her merkez tek bir yüzey kimliğine aittir.

`event` bitkili görüntü, `wall` aynı kamera, malzeme ve ışıkla bitkisiz eştir. Açık duvar noktalarında iki giriş birebir eşittir. İlk dört kare sabit ısınmadır. Sonraki 0,6 saniyenin 0,3 saniyesinde kamera hareket eder ve aniden durur. Dallar ve ışık 0,4 saniyeye kadar hareketlerini sürdürür. Son 0,2 saniyede her şey sabit kalır. Kamera ve dallar tamsayı piksellerle ötelenir. Böylece önceden görünür olan tek bir malzeme noktasının önceki rengi doğrudan saptanabilir. Çözünürlükler aynı kompozisyonu farklı piksel ızgaralarında örnekler.

| Parametre | Önceden seçilen değerler |
| --- | --- |
| Boyut | 30 × 22, 45 × 33 |
| Hız | 30, 50 kare/s |
| Rehber | `exact`, `broken` |
| Ağ vekili adı | `wide`, `fine` |
| Başlangıç fazı | 0, 1 |

Dört fiziksel dizi, iki rehber, iki ağ adı ve iki başlangıç fazıyla 32 koşula karşılık gelir. Her kayıt türü için 896 kare ve 960.960 piksel vardır. İki kayıt birlikte 1.921.920 piksel tutar. Sayılarda ısınma bulunur. Aşağıdaki maske toplamları ise ısınma ve dıştaki beş piksel çıkarılarak hesaplanır. 5 × 5 yerel ölçüm merkezi için ayrıca iki piksel daha içeride kalan örnekler vardır.

## Rehber, güven ve erişim

Doğru rehber güncel pikselden önceki ekran konumuna gider. Duvar için kamera konumu farkı, bitkiler için bundan ilgili dalın yer değiştirmesi çıkarılır. Işık hareketi duvarın vektörünü değiştirmez. Doğru vektörle gidilen noktada önceki karede başka bir yüzey bulunabilir. Bozuk rehber aynı ekran koordinatındaki bir kare eski vektörü alır. 4 × 3 piksellik karo gruplarının yedide birinde bu vektör sıfırlanır. Her bileşenin mutlak değeri en çok üç pikseldir.

Güven 3 × 2 piksellik karolarda önceden belirlenmiş sekiz değerlik diziden gelir. Dizi 1, 1, ¼, 1, ¾, 1, 0, 1 sırasındadır. İndis, sıfırdan başlayan kare t için (⌊x/3⌋ + ⌊y/2⌋ + 3t) mod 8 olur. İlk dört karede ve tüm hareketin bittiği ilk kareyi izleyen karelerde güven 1’dir. İki rehber ve iki görüntü türü aynı güven alanını alır. Güven üretimi renk ve yüzey kimliğinden bağımsızdır.

```python
import fern_scene as scene

images, guides, trust = scene.inputs(30, 22, 30)
x = images["event"]
mv = guides["event"]["broken"]

# Yalnız değerlendirme için ayrı çağrı
_, _, common, by_guide, labels = scene.layers(30, 22, 30)
```

Görüntüler kare × yükseklik × genişlik × 3 biçiminde, 0–1 aralığında ve salt okunurdur. Vektörlerin son ekseni x, y bileşenleridir. Güven alanı üç boyutludur. Denenecek yöntem her dizide yalnız kendi girişini ve seçili rehberini kullanır. Önceki renk örneği kullanılacaksa aynı dizinin önceki karesinden seçili rehberle okunur. Diğer rehber, bitkisiz eş, kimlikler, maskeler ve hedef adaylara verilmez. Üreteç hedef oluşturmaz.

## Sabit değerlendirme kümeleri

| Ortak maske | Merkez | Tanım |
| --- | ---: | --- |
| `all` | 401.280 | Ölçülebilen iç alan |
| `clear`, `covered` | 225.536 / 175.744 | Görünen duvar / öndeki veya arkadaki bitki |
| `stem`, `tips` | 26.056 / 27.536 | Görünür saplar / yaprak uçları |
| `border`, `track` | 300.728 / 14.760 | Dört komşudan en az biri farklı yüzey / açık duvardaki vurgu çizgileri |
| `overlap` | 23.392 | İki dalın aynı merkezi örttüğü konumlar |
| `reveal`, `hide` | 33.480 / 34.944 | Duvarın aynı noktasının açılması / kapanması |
| `switch` | 40.544 | Güncel yüzeyin doğru vektörle gidilen önceki kimlikten farklı olduğu örnekler |
| `alias` | 12.392 | Kimlik farklı, merkez RGB aynı |
| `alias_reveal` | 9.040 | Yukarıdaki örneklerden duvarı açığa çıkaranlar |
| `alias_neighbours` | 8.688 | Merkez RGB aynı ve kimlik farklıyken en az bir komşuda RGB değişimi |
| `illumination`, `stable_wall` | 29.288 / 162.768 | Ardışık görünür duvarda ışık değişti / sabit kaldı |
| `lamp_reveal` | 9.376 | Duvar açıldığı anda duvarın aldığı ışık da değişti |
| `pan_stop`, `settling` | 16.720 / 66.880 | İlk kamera duruşu / kamera sabitken hareket süren bölüm |
| `halt`, `final`, `last` | 16.720 / 117.040 / 16.720 | Tüm hareketin durduğu ilk kare / onu izleyen sabit bölüm / son kare |
| `final_wall` | 66.304 | Sabit bölümde açık duvar |
| `missing`, `partial`, `full` | 35.608 / 71.024 / 294.648 | Güven sıfır / ara / tam |
| `full_alias`, `full_light` | 7.880 / 17.920 | İki temel kümenin tam güvenli merkezleri |
| `open0`, `open1`, `open2` | Her birinde 15.320 | Aynı duvar noktasının kesintisiz üç açık karesi |

Komşu denetimi, doğru vektörle bulunan önceki merkezin sol, sağ, üst ve altındaki renkleri güncel merkezin aynı yönleriyle karşılaştırır. Her komşu için başka bir vektör seçilmez. Açılma üçlüleri, hareketli kamerada bile aynı dünya noktasını izler. Hareket bittiği anda bozuk rehber bir kare daha hareket taşıyabileceği için `halt` ile `final` ayrıdır.

Aşağıdaki kümeler her rehberin fiilen seçtiği önceki ekran örneğine göre yeniden belirlenir. İlk dört satır ayrık ve her sütunda 200.640 merkeze tamamlanır. Diğer satırlar alt kümelerdir.

| Rehbere bağlı maske | Doğru | Bozuk |
| --- | ---: | ---: |
| `other_equal` farklı kimlik, aynı merkez | 6.196 | 14.732 |
| `other_unequal` farklı kimlik, farklı merkez | 14.076 | 33.376 |
| `same_equal` aynı kimlik, aynı merkez | 165.724 | 118.608 |
| `same_unequal` aynı kimlik, farklı merkez | 14.644 | 33.924 |
| `same_lamp` gerçek ışık değişiminde aynı kimlik, farklı merkez | 14.644 | 12.272 |
| `full_other_equal` tam güvende farklı kimlik ve aynı merkez | 3.940 | 9.288 |

Burada merkez eşitliği üç RGB kanalında birebir eşitliktir. Bozuk rehber aynı yüzeyin başka bir noktasına gidebilir. Gerçek ışık değişimi için sabit `illumination` kümesi kullanılmalıdır. Farklı rehberleri aynı örnekler üzerinde karşılaştırmak için ortak maskeler korunur.

## Denetim

```sh
taskset -c 1 python3 -B fern_scene.py
taskset -c 1 python3 -B test_fern_scene.py
```

Özet, boyut ve hız ile sıralı dizi adlarını, şekillerini ve değerlerini içerir. Maskeler bir bayt, tamsayılar ve kayan noktalı diziler küçük uçlu sekiz bayt ile yazılır. İkinci komut hareket yönünü, örtülmeyi, gerçek aydınlatma değişimini, yüzey ayrımını, giriş sınırını, ani duruşları ve maske kapsamını denetler. Bu işlemler yalnız deney girdilerini doğrular.
