# Ridge · Derinlik, fren ve kamera kesmesi

Bu kayıt 19. serinin bağımsız CPU sınavı için 3,00 düzeyindeki **girdileri** sabitler. [Üreteç](ridge_scene.py) ve [altı test](test_ridge_scene.py) yalnız geometri, renk, hareket ve maske üretir. Herhangi bir görüntü modeli, çıktı hedefi veya eski puan yüklenmez.

- İçerik SHA-256 özeti `acc8a5b0c3566c3f1ebedcce2712c50a78426cf628a8d30ed57439ae6708d928`
- Üreteç dosyası SHA-256 özeti `28374b82c64d3210f86a1118b36fb3ea67bf61d5979d22cf2565b4aa8d0f9d00`

## İki çekim

İlk çekimde dik kabartmalı, soğuk tonlu bir duvarın önünden dikdörtgen delikli metal bir şerit geçer. Kamera frenleyip durduğunda duvarın bir kısmını aydınlatan ışık renk değiştirir. İkinci çekimde sert bir kesmeyle başka bir duvara geçilir. Kabartmalar, ışık tonu, hareket yönü, derinlikler ve delikler değişir. Yeni şeritte eşkenar dörtgen biçimli boşluklar vardır.

Her merkez ya duvara ya da şeride aittir. Deliklerden doğrudan duvar görünür. Kaynak renkleri filtrelenmez. Duvarın olukları, kabartmaları ve renkli taş parçaları sabittir. Işık duvar üzerinde bağımsız hareket eder. Şeritte koyu metal, açık kenar ve renkli boya çizgileri vardır. `event` iki yüzeyi birleştirir. `wall` aynı kamerayı, duvarı ve ışığı şeritsiz gösterir. Duvarın açık olduğu bütün merkezlerde iki RGB girdisi birebir aynıdır.

| Değişken | İlk çekim | İkinci çekim |
| --- | ---: | ---: |
| Yakın şeridin derinliği | 2 | 1,5 |
| Uzak duvarın derinliği | 5 | 4,5 |
| Kamera hareketinin şeritteki katsayısı | 2,5 | 3 |
| Duvardaki toplam kamera ötelemesi, x ve y | 1,875 / −0,625 | −1,625 / 0,75 |
| Şeridin kendi ötelemesi, x ve y | −8,5 / 1,25 | 8,25 / −1,5 |

Ötelemeler 32 piksel genişlikteki birimlerdir. 48 pikselde 1,5 ile çarpılır. Duvarın görüntü koordinatına eklenen konum C, şeridinki (uzak/yakın) × C − şeridin kendi ötelemesidir. Konumlar 1/64 piksele yuvarlanır. Geçen sürenin ilk çeyrek saniyeye oranı u, 0–1 aralığına kırpılır. Kamera u(2−u) ile yavaşlar, şerit u ile ilerleyip aniden durur. Şeridin kendi hareketi ile derinlik etkisi böylece ayrı kontrol edilir.

## Zaman ve kayıt sayısı

Her çekim 3/8 saniyedir. İlk çekimin önünde dört sabit ısınma karesi vardır. İkinci çekimin ilk karesi kameranın başlangıç konumundadır. Bu karede önceki sahneyle fiziksel eşleşme yoktur. İki çekimde de ilk sıfır hız karesinde lamba renk değiştirir. Bu anda iki görüntü düzlemi de bir önceki kareyle aynı konumdadır. `illumination` maskesinde aynı malzemenin rengini yalnız ışık değiştirir. `stable_halt` aynı karede değişmeyen açık duvarı seçer.

| Kare/s | Isınma | İlk duruş | Kesme | Kesme sonrası iki kare | İkinci duruş | Son kare |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 32 | 0–3 | 12 | 16 | 17–18 | 25 | 27 |
| 48 | 0–3 | 16 | 22 | 23–24 | 35 | 39 |

32 × 20 ve 48 × 30 piksel, iki hız, iki rehber, iki ağ vekili adı (`wide`, `fine`) ve iki başlangıç fazı 32 koşul oluşturur. Dört fiziksel dizinin bu tekrarlarıyla her kayıt türü 1.088 kare ve 1.131.520 piksel içerir. İki kayıt birlikte 2.263.040 pikseldir. Sayılar ısınmayı içerir. Ölçüm maskeleri ısınmayı ve dıştaki beş pikseli çıkarır. 5 × 5 pencerenin tümü ölçüm alanında kalacaksa merkez en az yedi piksel içeride olmalıdır.

## Rehber ve güven

- `exact` güncel yüzey konumundan önceki ekran konumuna gider. Duvar ve şerit kendi konum farklarını kullanır. Işık yüzey hareketini değiştirmez.
- `broken` aynı ekran yerindeki bir kare eski vektörü yarım piksele yuvarlar. 3 × 4 piksellik karo gruplarının altıda birinde bu vektörü siler.
- En büyük mutlak bileşen doğru rehberde 3,265625, bozuk rehberde 3,5 pikseldir. Kesmede iki rehber de sıfırdır. Bu değer geçersizliğin yerini tutmaz. Kesme ayrıca güven ve geçiş maskesiyle belirtilir.
- Güven, hareket ve ilk duruş sırasında 4 × 3 karolarda 0, ⅛, ½, ⅞ ve 1 değerlerini alır. İki dizi ve iki rehber için aynıdır. Renk veya yüzey kimliği kullanılmaz. Isınmada ve duruş sonrası sabit bölümde güven tamdır.

**Kesme kuralı.** Kesme karesinde güven bütün görüntüde sıfırdır. Önceki sahnenin iki katkısı da kullanılmadan yeni ölçüm yapılmalıdır. Sıfır güveni kullanan bir karşılaştırıcıda bu işlem ilk kareye özgü iki katkılı başlatmadan farklıdır. Önceki merkez rengi bu karede geçersizdir. Kesme karesinin tek kare hatası `all` ve `cut` içinde kalır. Önceki kare ile fark alan zaman, iz adımı veya renk adımı ölçülerinde güncel merkez ayrıca `valid` olmalıdır. Böylece ilgisiz iki sahne arasındaki sıçrama ölçülmez. İlk iki toparlanma karesi `cut1` ve `cut2` içinde ayrı izlenebilir.

## Maskeler

Aşağıdaki sayılar ağ ve faz tekrarları dahil tüm 32 koşul içindir. Alt kümeler örtüşebilir.

| Ortak anahtar | Merkez | Tanım |
| --- | ---: | --- |
| `all` / `valid` | 470.400 / 454.720 | İç alan / kesme dışındaki geçerli geçişler |
| `clear` / `covered` | 354.496 / 115.904 | Görünür duvar / metal |
| `thin` / `border` | 29.128 / 190.168 | Bir eksende iki yanı açık metal / dört komşudan biri farklı yüzey |
| `aperture` / `rim` | 82.424 / 26.680 | Delikten görünen duvar / şeridin dış kenarı |
| `track` / `groove` | 75.112 / 40.056 | Açık duvarda kabartma şeridi / oluk |
| `reveal` / `hide` | 39.600 / 40.024 | Aynı duvar noktasının açılması / kapanması |
| `motion` / `brake` | 313.600 / 156.800 | Hareket / frenin ikinci yarısı |
| `halt` | 31.360 | İki çekimin ilk duruş kareleri |
| `illumination` / `stable_halt` | 10.016 / 13.840 | Duruşta ışığı değişen / değişmeyen açık duvar |
| `final` / `final_wall` | 109.760 / 84.064 | Her iki duruştan sonraki sabit alan / açık alt kümesi |
| `cut`, `cut1`, `cut2`, `last` | Her birinde 15.680 | Kesme, bir ve iki kare sonrası, dizinin son karesi |
| `post` | 235.200 | Kesme dahil ikinci çekim |
| `missing` / `partial` / `full` | 58.824 / 129.240 / 282.336 | Sıfır, kısmi ve tam güven |
| `open0`, `open1`, `open2` | Her birinde 20.368 | İlk üç açık kare için eşlenmiş örnekler |

Açılma ve kapanma için duvardaki aynı sürekli noktanın önceki karede metal tarafından örtülüp örtülmediği doğrudan geometriyle sınanır. Üçlülerde bu nokta iki kare daha açık kalmalı ve en yakın piksel merkezi de hem açık hem iç bölgede olmalıdır. Yarım pikselde büyük koordinat seçilir. Kesme geçilmez. Kesirli harekette en yakın merkez duvardaki izlenen noktadan eksen başına en çok yarım piksel uzakta olabilir.

### Önceki rasterde yüzey karışması

Seçili vektörle gidilen dört bilineer örneğin güncel merkezden farklı yüzeye düşen ağırlıklarının toplamı m olsun. Bu ölçüm geçmişteki renk veya katkı hatasını belirlemez. Doğru vektör bile bir delik kenarında iki farklı yüzeyden örnek alabilir. Bozuk rehberin sıfırlanmış veya yuvarlanmış hareketi daha az yüzey karıştırabilir ve yine de yanlış noktayı okuyabilir.

| Rehbere bağlı anahtar | Doğru | Bozuk |
| --- | ---: | ---: |
| `same` yalnız aynı yüzey | 169.748 | 186.252 |
| `other` farklı yüzeyin payı var | 57.612 | 41.108 |
| `mixed` 0 < m < 1 | 54.816 | 17.004 |
| `entirely_other` m = 1 | 2.796 | 24.104 |
| `other_wall` güncel merkez duvar | 29.508 | 12.868 |
| `other_thin` güncel merkez ince metal | 8.928 | 8.848 |
| `full_other` tam güvenle yanlış yüzey payı | 28.660 | 20.668 |
| `partial_other` kısmi güvenle yanlış yüzey payı | 21.692 | 15.208 |

Her sütunda yalnız `valid` gözlemler vardır. `same` ve `other` toplamı 227.360’tır. `other` sayımı güven sıfır olsa bile geometrik ağırlığı dikkate alır.

## Arayüz ve doğrulama

[Fern](FERN-SCENE.md) ile aynı veri düzeni kullanılır. Girişler salt okunur. RGB dizisinin eksenleri kare, y, x ve üç renk kanalıdır. Hareketin son ekseni x, y piksel bileşenleridir. Kesirli vektörlerle önceki görüntüyü okumak için `backward` kullanılır. Sınırlarda en yakın geçerli koordinata kırpılır.

```python
import ridge_scene as scene

images, guides, trust = scene.inputs(32, 20, 32)
x = images["event"]
mv = guides["event"]["broken"]

# Yalnız karşılaştırıcı için
_, _, common, by_guide, labels = scene.layers(32, 20, 32)
```

Karşılaştırıcı her görüntü dizisini ayrı işleyecek şekilde tasarlanabilir. Yöntemin erişebileceği girdiler kendi RGB dizisi, seçilmiş tek hareket rehberi ve ortak güven alanıdır. Diğer rehber, bitişik yüzeyler, derinlik, malzeme, eş görüntü ve maskeler değerlendirme içindir.

```sh
taskset -c 1 python3 -B ridge_scene.py
taskset -c 1 python3 -B test_ridge_scene.py
```

İlk komut dizi boyutlarını, hızları, sıralı alan adlarını, şekilleri ve değerleri yeniden özetler. Maskeler tek bayt, tamsayı ve kayan noktalı diziler küçük uçlu sekiz bayt olarak işlenir. İkinci komut hareketi, derinliği, açık merkez eşitliğini, kesme sıfırlamasını, duruştaki lambayı, üçlülerin takibini ve bilineer ağırlıkları denetler.
