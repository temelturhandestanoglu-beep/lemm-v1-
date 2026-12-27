# Koyu frende renk adımı ile hareket hatası

[Harbor fren tanımı](BRAKECHECK34.md) · [Önceki ölçüm](BRAKE37.md) · [CPU hesabı](brakecolour39.py) · [Sınamalar](test_brakecolour39.py) · [Sayısal döküm](evidence/brakecolour39.json)

Güç 3,00. Bu çalışma açık Harbor kayıtlarındaki sekiz koşulu inceler. İki vekil ağ, ışık ve gölge, 24 ve 48 kare/sn. Koyu dünya merkezinin giriş RGB8'i iki açık karede aynı ve kamera kayması pozitifken küçülüyor. Toplam 46.752 merkez-adım var. Renk sıçramasının paydası V3 olay akışında R−G ve B−G'nin ikisi de sabit olan **11.540** adım. Hareket enerjisi ise seçilen bütün adımlarda ölçülür.

## Tanımlar

Her yöntemin örtücülü RGB8 çıktısına E, aynı yer ve zamandaki örtücüsüz çıktısına C diyelim. Δ sağ uç eksi sol uç, O ise (R−G, B−G). Olayın renk adımı O(ΔE), temiz eşin renk adımı O(ΔC), artık renk adımı bunların farkı. V3 sabitken O(ΔE) bileşenlerinin en az birinde mutlak değişim bir kodu kesin aştığında bir olay sayılır. Hareket enerjisi ‖ΔE−ΔC‖². Renk ve hareket enerjisi farklı büyüklüklerdir.

İki açık uçta da girişin tüm RGB kanalları, derinlik 0,875 ve geriye bakan yatay vektörler üreticiden kontrol edildi. İki uç arasındaki rehber görünen zemine doğru gider. İlk açık karedeki geri vektör önceki örtünün bulunduğu adrese varabilir. Harbor'da bu geçiş için yanlış veya eksik vektörle ikinci bir kontrollü çekim yok. Önceki ışık değişimi sınıfı, örtü olmasa görülecek zemin RGB'sini kullanır. Etiketler iyi ya da kötü geçmişi doğrudan ölçmez.

## Sıçramalar ile hareket kaybı nerede çakışıyor?

**Spar'ın 1.837 sıçramasının 1.090'ında V3'e göre hareket hatası büyüyor, 514'ünde küçülüyor, 233'ünde aynı kalıyor.** Bu adımlarda V3 10.572, Spar 18.187 kod² harcıyor. Aradaki +7.615 kod², tüm 46.752 geçişteki +9.027'nin büyük kısmı. Aynı renkte girdi, önceki karenin de aynı pozlamada olduğu anlamına gelmiyor.

| Spar olayında bir kodu aşan bileşen | Adım | Daha kötü | Daha iyi | Enerji farkı, kod² |
|---|---:|---:|---:|---:|
| Yalnız temiz | 138 | 0 | 138 | −462 |
| Yalnız artık | 585 | 387 | 189 | +2.405 |
| İkisi de | 1.094 | 703 | 177 | +5.697 |
| İkisi de tek başına eşiğin altında veya eşikte | 20 | 0 | 10 | −25 |

Temiz adımı da sıçrayan 1.232 olayda V3'ün temiz renginin sabitliği aranmadı. Ayrı temiz ölçüsünde V3'ün temiz rengi sabit 20.759 adımda 12 sıçrama var. Bu iki sayım farklı sorulara yanıt verir. Spar olaylarındaki karşıt renk enerji toplamı 36.101 = 16.266 + 27.227 − 7.392 kod². Son terim temiz ve artık adımlarının iç çarpımları toplamının iki katı.

Tiller ile Spar bu seçili uçlarda aynı temiz RGB baytlarına sahip. Tiller'ın 158.461 kod² toplamı V3'ün 219.380 değerinin altında. Ancak 3.785 olay sıçramasının 2.760'ında temiz renk de sıçrıyor. Spar'a göre 485 olay kaybolurken 2.433 başka olay geliyor. Yeni 2.433 konum-zamanda V3 11.810, Spar 15.414, Tiller 2.383 kod². Bunların 1.212'sinde Tiller'ın iki ucu da zaten temiz eşiyle aynı. Daha az iz enerjisi renk sıçramasını her zaman azaltmıyor.

## Işık, kamera ve yuva

| Kamera kayması, piksel | Hız | Kare | Yuva | V3 sabit | Spar olay | Temiz de sıçrıyor | Yalnız bu olaylarda Spar − V3, kod² |
|---|---:|---|---|---:|---:|---:|---:|
| 6→5 | 24 | 3→4 | 1→0 | 3.843 | 1.510 | 1.227 | +6.965 |
| 5→1 | 24 | 4→5 | 0→1 | 1.481 | 180 | 5 | +236 |
| 3→2 | 48 | 7→8 | 1→0 | 2.088 | 94 | 0 | +257 |
| 2→1 | 48 | 8→9 | 0→1 | 4.128 | 53 | 0 | +157 |

1→0 yönünde toplam 1.604 olayın 1.227'si temiz eşte de sıçrıyor. 0→1 yönünde yalnız 5/233. İlk açık 1→2 yaşta 1.176, ikinci 2→3 yaşta 590, sonraki üç geçişte 61, 8, 2 olay var. Panel son örtücüdür. Diğer örtücü için alt küme boş. Yanlış vektör veya örtücü türü etkisi buradan çıkarılamaz.

24 Hz gölge 3→4 adımında ilk ağ 310 olay ve +4.162 kod², ikinci ağ 1.199 olay ve +2.767 kod² getiriyor. Bu geçişin sol ucundan hemen önce duvarın RGB'si değişmiş olabilir. Önceki zemin kodu değişen tüm grupta 1.510/3.831, değişmeyen grupta 327/7.709 olay var. Bu ayrım, hızlı fren ile ışık değişimini nedensel olarak ayırmaz.

En sık olay görülen sabit girişlerden RGB (6,7,9) için 379/1.135, (7,8,10) için 249/1.018, (8,9,12) için 228/901 olay var. Paydalar V3 olay rengi sabit adımlar. Bir önceki zeminden bağımsız tek bir karanlık eşiği önermek için bu örnekler yeterli değil.

## Kusursuz eş varsayımı neyi değiştirir?

Bu karşı hesapta kusursuzluk yalnızca yöntemin kendi örtücüsüz RGB8 çıktısını aynen elde etmektir. İki uçta da E=C olursa hareket enerjisi sıfır olur. Yine de V3'ün sabit olduğu 11.540 adımın **3.197'sinde** temiz rengin kendisi sıçrıyor. Bunun 3.183'ü 24 Hz 3→4 aralığında. Spar'ın 75, Tiller'ın 1.930 olayında iki RGB ucu şimdiden temiz eşle birebir aynı.

| Spar için geçiş başına karşı hesap | Korunan olay | Giden | Yeni | Sonuç |
|---|---:|---:|---:|---:|
| İki uç temiz | 1.232 | 605 | 1.965 | 3.197 |
| Sol uç gösterildiği gibi, sağ uç temiz | 1.240 | 597 | 2.804 | 4.044 |

Sağ uç değiştirme her ölçülmüş geçişe ayrı uygulanıyor. Bir diziyi peş peşe çalıştırma sonucu veya önceki tek ortak kare deneyi değildir.

## Sıçramasız kalmanın en küçük bedeli

Temiz eşin iki ucu sabit kalsın. Bir olay adımının RGB vektörü d, temiz adım c olsun. Gölgelendirici kısıtlarını kaldırıp tamsayı RGB8 ile izin verilen her d'yi ele alıyoruz. Renk sıçraması olmaması için |dR−dG| ≤ 1 ve |dB−dG| ≤ 1 gerekir. İki olay ucu serbestse her bileşen için −255 ≤ d ≤ 255. Sol uç L önceden gösterilmişse her kanalda −L ≤ d ≤ 255−L.

Yeşil adımı g seçilince kırmızı ve mavinin aralıkları kendi kutuları ile [g−1,g+1] kesişimleridir. İki kesişim doluysa her birinde kendi temiz adımına en yakın tamsayıyı seçmek karesel maliyeti en aza indirir. İzin verilen tüm g değerleri tarandı. En küçük ‖d−c‖² her geçiş için kesindir. Renk koşulu bulunmasa d=c seçimi serbest uçlarda her zaman mümkündür. Sol uç sabitken RGB kutusu tek başına da maliyet getirebilir.

Hesap yalnız V3 olay renginin sabit olduğu adımlarda uygulanır. Aynı kare iki komşu geçişin ucu olabilir. Her geçişte başka uç değerleri seçilebildiği için serbest uç tabanlarının toplamı bütün dizi için iyimser alt sınırdır. Sabit sol uç hesabı her ölçülmüş geçişi kendi geçmişiyle ayrı ele alır. Ne temiz eşin uygulamada bilindiğini ne de bu adımların ağdan elde edilebildiğini varsayıyoruz.

| V3 sabit 11.540 adım | Spar | Tiller |
|---|---:|---:|
| Ölçülen enerji, kod² | 38.875 | 11.412 |
| Sıçramasız serbest uç tabanı, kod² | 8.819 | 8.819 |
| Sıçramasız sabit sol uç tabanı, kod² | 9.673 | 8.986 |
| Serbest uç tabanı kendi enerjisini aşan adım | 94 | 2.419 |
| Serbest uç tabanı V3 enerjisini aşan adım | 7 | 7 |
| Sabit sol uç tabanı V3 enerjisini aşan adım | 16 | 7 |

Bu paydada V3 toplamı 24.982 kod². Ortak yedi zorunlu yerel kayıp birer kod². **Yalnız Spar'ın 1.837 olayında** iki uç serbestse V3'ü aşmak zorunlu olan adım yok. Sol uç sabitken dört istisna var. Dördü de ikinci ağ, gölge 24 Hz, yaş 3→4, yuva 0→1. Spar'ın kendi enerjisini aşmanın kaçınılmaz olduğu 94 olayın 92'si tek başına temiz renk sıçrayan grupta. Yerel engel, toplam enerjinin mutlaka artacağını göstermez.

## Sonraki deney

İlk sınamayı yalnız geçmişi daha güçlü bastırmakla sınırlamayın. Önceki aynı yüzeyden doğrulanmış bir çıktı mevcutsa fiziksel giriş değişiminin öngördüğü karşıt renk adımını merkez alıp yalnız bunu aşan düzeltmeyi sınamayı öneriyoruz. Doğrulanamayan açılışta eski örtücünün rengini bağlamayın. Aynı kural temiz kolda da çalışmalı. Önceki RGB gösterime erişim ve maliyet ayrıca kontrol edilmeli. Sonraki açık yaşta karşı yönde bir adımın belirmesi veya temiz çizgi kontrastının düşmesi bu önerinin aleyhine kanıttır. Buradaki temiz eş ve V3 verileri yalnız ölçüm içindir.

## Tekrar

```sh
nice -n 12 taskset -c 3 python3 -B -m unittest -v test_brakecolour39
nice -n 12 taskset -c 3 python3 -B brakecolour39.py /workspace/scratch
```

İkinci komut `harbor28a`, `harbor34a`, `harbor36a` kayıtlarını aynı sabit okuyucularla doğrular, ölçümü CPU'da yeniden hesaplar ve bayt düzeyinde karşılaştırır. `--record` yalnız kayıt yoksa ilk dosyayı açar. JSON'da `methods[ad].by` tüm koyu geçişleri, `among_jumps` olay sıçramasıyla kesişimi, `instead` iki karşı hesabı tutar. `floor` sütunları yalnız V3'ün sabit olduğu satırlara uygulanır. `spar_to_tiller` olay maskelerinin kesişim ve farklarını aynı adreslerde karşılaştırır. Küçük kod kutusunda tüm tamsayı adımları doğrudan taranarak sınır denetlenir. Donanım, ürün veya bağımsız sahne doğrulaması yok.
