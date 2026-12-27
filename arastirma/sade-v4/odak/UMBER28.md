# Umber · 3,00 düzeyinde koyu ayrıntı

[Yordam](umber28.py) · [Testler](test_umber28.py) · [Kayıt](evidence/umber28.json) · [Filament ölçümü](STILL27.md)

## Soru ve sınırlar

Yerleşmiş görüntüde Filament’in komşu aktarımı devreye girmiyor. [Önceki Vulkan ölçümünde](evidence/still27.json) Filament ile Plum aynı gösterimi verdi. Saklanan N3, V3’e göre 4,06554’ten 4,03870’e düşerken N1 7,60752’den 7,62522’ye, koyu N3 2,64152’den 2,73307’ye ve koyu kenar N3 3,96559’dan 4,12622’ye çıktı. Aynı gösterim hesabını değiştirerek bu dört hatayı birlikte azaltmak mümkün mü?

Yalnız eski dokuz JPEG kullanıldı. Bunlar aynı The Witcher 3 sahnesinin Standard, Natural ve Cinematic görünümleridir. Bir bölge 108×108 merkez içeriyor. Bir piksellik komşuluk kendi 120×120 kutusunun içinde kalıyor. Katsayılar yalnız faz 0’daki 96 bölgede hesaplandı. Kalan 288 **önceden görülmüş** bölge son tanıyı sağlıyor. Bağımsız yeni sınav açılmadı. Bu deney CPU üzerinde sabit ve tam güvenli gösterimi modelliyor. Hareket, geçersiz geçmiş, tam ağ, Vulkan, GPU maliyeti ve oyun içi sonuç ölçülmedi.

Yeni hesap X, P, Q ve X’in hemen sağ, sol, üst ve alt komşularının ortalamasını alır. Görünüm etiketi, koordinat, önceki görüntüler veya V3 bu hesabın girdisi değildir. Eğitimde N1 ve N3 referans olarak kullanıldı. Öğrenme ve yeni gösterim kodu V3’ü, Filament’i veya Plum’ı yüklemez. Ayrı karşılaştırmada eski CPU Plum formülü kullanıldı. V3 için yalnız önceki saklanmış hata sayıları ve bölge sıraları okundu.

## Işık ve renk

Her RGB vektörünü kanal ortalaması u ile toplamı sıfır olan c’ye ayırdım. Burada u, nötr eksendeki ortak kod kaymasıdır. Fiziksel ışık şiddeti veya insan gözünün parlaklık algısı olarak yorumlanmamalı. İki bileşen dik olduğu için hata tam ayrışır.

    ort(e²) = ort(u²) + ort(c²)

Bu ayrışım N1 ve N3 için tüm merkezlerde, koyuda ve koyu kenarlarda **saklamadan sonra** yeniden ölçüldü. Kaydın neutral2 ve colour2 alanları bu iki terimdir. Önceki renk ölçüsü ayrıca R−G ve B−G hatalarını kullanır.

0–255 ölçeğinde a=P−X, b=Q−P, s=a+b, t=b−a. Düşük aydınlıkta ve nötre yakın bölgelerde aynı artış farklı anlam taşıyabilir. Örneğin koyu bir yüzeydeki zayıf çizgi tüm kanalları birlikte değiştirebilir. Bir renkli kenar ise ortalama parlaklık neredeyse değişmeden kanal ilişkilerini değiştirebilir. Bu yüzden ortak ton ile renk düzleminin katsayılarını ayırdım. X’in yerel farkı, P ve Q’da ölçülebilir etki olduğunda katkı sağlıyor.

- Vektörlerde μ kanal ortalaması, C ortalamadan fark. d = 1/(1+(μ(X)/32)²), n = 324/(324+‖C(X)‖²), E = μ(a²+b²), g = E/(E+4), h = E/(E+256).
- On altı ortak özellik, s ve t ile bunların karanlık, nötr yakınlığı, etki düzeyi, geçişlerin uyuşması ve orta ton ağırlıklarıyla çarpımlarını, mutlak değerleri ve s|s|/(8+X+|s|) eğrisini içerir. Kesin sıra [features](umber28.py) içindedir.
- Nötr kola her özelliğin μ bileşeni, renk koluna C bileşeni girer. Nötr kolda ek altı terim kırmızı ve yeşil sapmalarını ve s,t ile X renk yönünün bağını kullanır. Renk kolunda dört ek terim X’in renk yönünü ölçekler.
- Her kolda iki komşuluk terimi vardır. H = X−ortalama(dört komşu), F = gH/(1+μ(|H|)/16). F ve dF de aynı ayrıma girer. Toplam 24 ortak ve 22 renk katsayısı var. X=P=Q olunca her terim sıfırdır. Üç giriş ve komşu ortalaması nötr olduğunda yeni renk oluşmaz.

## Eğitim geometrisi

İç çarpım kanal ve örnek başına ortalamadır. Ağırlıklı ve düz Gram matrisleri hesaplanır. Ham düzeltme z için ‖z‖ = r, X etkisi en az L, N1 hatası en çok B olsun. S = Q−X, U = N1−Q, V = N3−Q alınır. Kısıtlar sabit yarıçap üzerinde iki yarı uzaya dönüşür.

    2⟨z,S⟩ ≥ L² − ‖S‖² − r²
    2⟨z,U⟩ ≥ ‖U‖² + r² − B²

r = 1,96, L = 14,05, B = 7,44 eğitim payı bırakır. Önceki birleşik eğitim kontrolleri saklanan çıktıda X ≥ 14,03, Q ≥ 1,94, N1 ≤ 7,46 olarak yeniden sınanır. Bunlar 288 bölgeye ait yeni bir kabul kuralı oluşturmaz.

Koyu maske D, (R+2G+B)/4 ≤ 0,105×255 ile tanımlanır. Koyu kenar K için ayrıca en büyük mutlak H bileşeni en az 5 koddur. Dört yordam şu maliyette farklılaşır.

    ‖z − V‖² + λ ort((D + 4K) · (z − ((1−m)V + mU))²)

| Ad | λ | m |
|---|---:|---:|
| equal | 0 | 0 |
| shade | 0,5 | 0 |
| umber | 1 | 0 |
| tandem | 1 | 0,25 |

Düz Gram matrisi özvektörleriyle birim ölçeğe geçilir. En büyük özdeğerin 10⁻¹¹ katının altında kalan yönler atılır. İki yarı uzayın dört etkinlik durumu ayrı denenir. Her yüz için eşitliklere en kısa çözüm c, kalan dik uzayın bazı Z alınır. Kalan yarıçapın karesi r²−‖c‖². Bu uzayda karesel maliyet köşegenleştirilir. Özdeğerler δ ve doğrusal katsayılar t olduğunda tᵢ/(δᵢ−min δ+τ) yönünün normunu kalan yarıçapa eşitleyen τ, 64 ikili arama adımıyla bulunur. Diğer eşitsizlikleri de sağlayan noktalar arasında en küçük maliyet kullanılır. Sıfır doğrusal terim, sıfır yarıçap ve tekil uç çözümler için tamlık iddiası yoktur. Yöntem genel bir olurluluk kanıtı sağlamaz.

Katsayılar 1/8192’ye yuvarlanır. Sonuç Q+[rgbprojection.protect](rgbprojection.py)(Q,z), ardından FP16 ve en yakın RGB8 kodudur. Kutu ve saklama sonrası ölçüler ayrıca hesaplanır. Sınır Q=0 veya 255 iken o kanalı sabit tutar. İç kodu uçtan en az 0,6 kod uzakta tutması FP16 çevriminde 0,5 kod eşiğinin aşılmasını önler. Bütün eski 288 bölgede yeni yöntemlerin uç değer maskeleri Q ve CPU Plum ile eşlendi. Önceki kayıtta CPU Plum’ın V3’e göre yeni kırpımı sıfır olduğundan aynı sonuç bu yöntemler için de geçerlidir.

## Sonuçlar

**Dört yaklaşımın hiçbiri tüm kontrolleri geçmedi.** Umber N3’te genel hata, koyu alan, koyu kenar ve koyu renk ölçülerini V3’ün altına indirdi. Ancak N1 hatası arttı ve 149 bölgede N3 geriledi. Shade, N3 genel hatasını daha çok düşürdü. Bunun bedeli daha yüksek N1 ve koyu kenar hatası oldu.

### 96 eğitim bölgesi

Birim, saklamadan sonra RGB8 kodu cinsinden RMS. X ve Q etki uzaklığıdır. X ve Q için büyük, hedef hataları için küçük değer aranır. Stil başına 32 bölge var.

| Yordam | N1 | N3 | X | Q | Koyu N3 | Koyu kenar N3 |
|---|---:|---:|---:|---:|---:|---:|
| CPU Plum | 7,43900 | 3,87725 | 14,03325 | 1,97376 | 2,62074 | 4,10568 |
| equal | 7,44128 | 3,83156 | 14,04664 | 1,96819 | 2,67549 | 4,16677 |
| shade | 7,43903 | 3,85205 | 14,04680 | 1,96596 | 2,52434 | 3,90640 |
| umber | 7,43946 | 3,87733 | 14,04802 | 1,96397 | 2,45785 | 3,80368 |
| tandem | 7,44348 | 3,84209 | 14,05002 | 1,97105 | 2,64237 | 4,03581 |

Dört yaklaşım da üç birleşik eğitim kontrolünü sağladı. Bu karşılaştırma eski stil başına koşulların tamamını sınamıyor. Koyu ağırlık ve özellik kapsamı faz 0 denemelerinden sonra belirlendi. 288 bölgeyi ölçmeden önce dört ayar da sabitlendi.

### 288 eski değerlendirme bölgesi

Her stil ve fazın hata karesi önce kendi içinde ortalanır. Dokuz grubun ortalamasının karekökü alınır. Böylece koyu merkez sayısı değişse bile önceki gösterim ölçüsünün grup ağırlıkları korunur. Bölge kaybı, ortalama karesel hatanın saklanan V3’e göre 10⁻⁹ kod² üzerinde artmasıdır.

| Yordam | N1 | N3 | Koyu N3 | Koyu kenar N3 | Koyu renk | N1 kaybı | N3 kaybı | Yeni kırpım |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| V3, önceki kayıt | 7,60752 | 4,06554 | 2,64152 | 3,96559 | 2,00113 | 0 | 0 | 0 |
| Filament, önceki kayıt | 7,62522 | 4,03870 | 2,73307 | 4,12622 | 2,04792 | 86 | 195 | 0 |
| CPU Plum | 7,62522 | 4,03870 | 2,73307 | 4,12622 | 2,04792 | 86 | 195 | 0 |
| equal | 7,65290 | 3,98699 | 2,79373 | 4,17972 | 2,07518 | 64 | 200 | 0 |
| shade | 7,64152 | 4,00744 | 2,62619 | 3,90521 | 1,99008 | 80 | 163 | 0 |
| umber | 7,63007 | 4,03569 | 2,55512 | 3,80199 | 1,95270 | 101 | 149 | 0 |
| tandem | 7,66481 | 3,99804 | 2,76444 | 4,04854 | 2,01477 | 61 | 188 | 0 |

CPU Plum ayrı hesaplandı ve eski CPU değerlerini 10⁻¹⁰ içinde tekrar verdi. Önceki Vulkan Filament ile CPU Plum’ın 10.077.696 kanalın 19’unda farklı saklandığı biliniyor. Yeni yöntemlerin karşılaştırması bu küçük farkı sıfır kabul etmiyor.

| Yordam | Koyu N1 | Koyu kenar N1 | X | Q | Plum’a göre N1 kaybı | Plum’a göre N3 kaybı |
|---|---:|---:|---:|---:|---:|---:|
| CPU Plum | 3,74661 | 5,41436 | 14,46915 | 2,03007 | 0 | 0 |
| equal | 3,61261 | 5,12223 | 14,50984 | 2,04208 | 91 | 169 |
| shade | 3,89671 | 5,49644 | 14,50309 | 2,03079 | 154 | 93 |
| umber | 4,04316 | 5,69588 | 14,49413 | 2,01923 | 170 | 83 |
| tandem | 3,56656 | 5,07736 | 14,52515 | 2,06269 | 86 | 135 |

Umber’ın Q uzaklığı Plum’dan 0,01084 kod az. Buna karşın X uzaklığı 0,02498 kod daha büyük. Tandem’de N1 koyu kenar hatası üç stilde de Plum’a göre düştü, fakat genel N1 yükseldi. N1 kaybı yalnız 61 bölgeye düşerken en kötü artış Natural 39’da 2,65561 koda ulaştı. Kaybedilen bölge sayısı tek başına en kötü artışı sınırlamıyor.

### Koyu kenarda hata nereden geliyor?

Birim kod². Yatay toplamlar ilgili RMS değerinin karesini verir. Yuvarlama son basamakları etkileyebilir.

| Yordam | N3 nötr | N3 renk | N1 nötr | N1 renk |
|---|---:|---:|---:|---:|
| CPU Plum | 11,50770 | 5,51797 | 21,41535 | 7,89990 |
| equal | 11,86730 | 5,60272 | 19,62610 | 6,61115 |
| shade | 10,38634 | 4,86431 | 23,00663 | 7,20424 |
| umber | 9,81783 | 4,63728 | 24,77886 | 7,66416 |
| tandem | 11,48891 | 4,90177 | 19,66384 | 6,11576 |

Umber’da koyu kenar N3 karesel hatasının Plum’a göre 2,57056 kod² azalmasının 1,68987’si nötr, 0,88069’u renk bileşeninden geldi. Aynı yerde N1 renk bileşeni 0,23574 kod² düşerken nötr bileşen 3,36351 kod² arttı. Bu özel durumda karşıt yönlü ödünleşimin ana kaynağı ortak parlaklıktı.

Umber’ın koyu kenar N3 hatası Standard, Natural ve Cinematic’te sırasıyla 0,37946, 0,26010 ve 0,33151 kod düştü. Genel N3 farkları aynı sırada +0,01735, −0,12196 ve +0,11001 oldu. Natural’daki kazanç birleşik değeri etkiliyor. Aynı hesap V3’e karşı Cinematic 113’te N1 hatasını 7,84746’dan 10,30509’a, Cinematic 5’te N3 hatasını 6,65339’dan 7,79345’e çıkardı. Umber 25 bölgede iki hedefi de kötüleştirdi. Bu tek sahne ailesiyle sınırlı bulgular sürüm kararı oluşturmaz.

## Tekrar

Ölçüm tek CPU çekirdeğinde Python, NumPy 2.3.5 ve Pillow ile yapıldı. Odak dizininde aşağıdaki ikinci komuta dokuz JPEG’in klasörü verilir. Kayıt varsa program onu değiştirmeden yeniden hesaplanan metinle karşılaştırır. İlk üretimdeki `--record` yalnız yeni dosya açar.

```sh
taskset -c 1 python3 -B -m unittest -v test_umber28
taskset -c 1 python3 -B umber28.py /workspace/scratch/data
```

Yedi test ayrışımı, sıfır ve nötr girişleri, saklama uçlarını, ağırlıklı Gram hesabını, analitik küre örneğini ve kayıt toplamlarını doğrular. Girdi özetleri ve katsayılar [ölçüm kaydında](evidence/umber28.json). Sonucun SHA-256 özeti `896542d1bedf168c20dedaaab072e0a1c396a520d28f377b4bf487481c3d2f38`.
