# Az okumalı geçmiş onarımı

[CPU hesabı](lowtap.py) ve [GLSL işlevi](lowtap.glsl) yalnız hareketi sıfır olan alıcının geçmişindeki büyük renk ayrılığına bakar. **Uç başına en çok 4, pre ve post toplamında en çok 8 ek doku okuması** gerekir. Bu sınır, hedef piksel için kaynak kodda istenen örnek sayısıdır. Hız, dalga başına gerçek bellek işlemi veya kalite ölçümü değildir. Vulkan ve gerçek ağ çalıştırılmadı. Geçerli pilotlar ve V4 adayları değiştirilmedi.

## Matematik

Koordinatları piksel indeksleriyle gösteriyoruz. X alıcının güncel rengi, H mevcut beş örnekli geçmiş okuması, v mevcut geri hareket, D = ‖H−X‖∞. Renkler işaretli hesaplanır. İşlev pre ve post'un özgün geçmiş kapısının içinde, örneklemeden sonra çağrılır.

1. Yalnız v = (0,0) ve D > 0,25 ise yoklama yapılır. 0,25 [özgün post formülünde](../../../../third_party/mochizuki/linux/shaders/rdna2/include/fswin_imgout.glsl#L63) bir çıktı artım biriminin RGB karşılığıdır. Bu bir araştırma varsayımıdır. Geçerli renklendirmenin fiziksel üst sınırı değildir.
2. Ardışık dört şerit, piksel başına en çok bir hareket örneği okuyarak sağ, sol, alt, üst yönlerinden birini inceler. Uzaklık [yerel ağ hücresinin](../../../../third_party/mochizuki/linux/shaders/rdna2/include/fswin_native.glsl#L1082) sekiz piksellik genişliğidir. Bir yönün hareketi u ters tarafa bakıyorsa sıfırdan farklı d = roundEven(−u) vektörünü önerebilir. İlk etkin öneri dört şeritle paylaşılır. d'nin uzunluğu sahnenin hızıyla belirlenir.
3. Her uygun alıcı, p+d konumunun hareketini **tekrar ve kendi adresinde** okur. Geri eşleme iki eksende de p'ye yarım pikselden yakın olmalıdır. Ekran dışına taşan öneri, tanık veya geri eşleme reddedilir. Ölçülen hareket alanına göre p ve p+d aynı eski piksel hücresine gider. Alt piksel örneklerinin birebir eşliği, yüzey kimliği ya da hangi alıcının geçmiş rengini hak ettiği bu koşuldan çıkmaz.
4. Karşı taraftaki a = p−d adresinin güncel Xₐ ve eski Hₐ renkleri tek tek alınır. E = Hₐ−Xₐ. Hem ‖Xₐ−X‖∞ hem ‖E‖∞, D/4'ten küçük olmalıdır. X+E herhangi bir kanalda [0,1] dışına çıkıyorsa öneri reddedilir.
5. Bitişik başka bir alıcı da aynı d'yi kendi adresinde doğrulamalıdır. Onun artımı F ile E·F ≥ 0 ve ‖E−F‖∞ < D/4 gerekir. Yalnız bu durumda sonuç X+E olur. Diğer durumlarda özgün H korunur.

Bir komşunun renkleri karıştırılmaz. İşaretli E vektörünün üç kanalı birlikte ve ölçeklenmeden taşınır. Ortak geçmişe yazma, alfa çıkarmak için maskeleme, yeni birleşim katsayısı veya güç değişimi yoktur. Bununla birlikte farklı bir ağ girdisi elde edilebilir. Dolayısıyla son görüntüdeki etki, keskinlik ve renk korunumu ayrıca ölçülmelidir.

## Maliyet ve belirsizlikler

| Durum | Uç başına ek okuma |
|---|---:|
| Özgün geçmiş kapısı kapalı, hareket sıfırdan farklı veya D ≤ 0,25 | 0 |
| D büyük ancak bakılan yerde hareket yok ve ortak öneri yok | 1 |
| Öneri var, diğer alıcının hareketi doğrulanmadı | 2 |
| Diğer alıcının hareketi doğru, tanık rengi uyuşmadı | 3 |
| Tanığın güncel ve eski rengine kadar ulaşıldı | 4 |

Dört ballot ve üç shuffle çağrısı, aritmetik ve dallanma ayrıca maliyet getirir. `textureSize` sorguları örnek sayısına dahil değildir. Şeritler arası etkinlik farklıysa donanımın işlem maliyeti tabloya göre tahmin edilemez.

- Normal durağan alanda ek okuma yapmama koşulu D ≤ 0,25'tir. Büyük bir sabit stil farkı ile yeni açılmış bir duvar, X, H ve v bakımından aynı olabilir. Bütün durağan yüzeyler için ilave bilgi almadan sıfır okuma garantisi verilemiyor.
- İkinci adresin hareketi yeniden doğrulanır. Ancak o adresin güncel rengi ve tanığın hareketi okunmaz. Tanık için sıfır hareket varsayılır. Tanığın eski rengi tam hücreden alınır. Tanık yanlış yüzeydeyse veya aydınlatma iki yüzeyde birden değişmişse iki onay da yanıltıcı olabilir.
- Karşı örnekte iki alıcının güncel rengi aynı derecede koyudur. Önceki renk parlaktır ve vektörler aynı eski piksele gider. Kural tanığa göre aktarım yapar. Oysa parlak geçmişin ikinci alıcıya ait olduğunu kanıtlayamaz. Bu belirsizlik testte açıkça saklanır.
- Tek öneri paylaşmak kararın yön sırasına ve grup hizasına bağlı olmasını sağlar. Eksik grup, çerçeve sınırı veya ince örtücü onarımı engelleyebilir. Kaynak filtreyle zaten bozulmuş bir H veya geçersiz bir ilk örnekleme bu işlevle geri kazanılamaz.

## Şerit güvenliği

Aday için hesap aşamasında 32 şerit ve `VK_SUBGROUP_FEATURE_BASIC_BIT | VK_SUBGROUP_FEATURE_BALLOT_BIT | VK_SUBGROUP_FEATURE_SHUFFLE_BIT` (0x19) gerekir. Çalıştırıcı bu özellikleri ve hesap aşamasında istenen 32 şeridin kullanılabildiğini kontrol etmelidir. [CPU sözleşmesi](lowtap.py) yanlış genişlik veya eksik özellikleri reddeder. GLSL farklı genişlikte onarımı açmaz. Eski WAVE32 shuffle deneyi tek başına BALLOT desteğini belgelemez.

Ön ve son çekirdeklerin çağrı noktalarında etkin şeritler farklı olabilir. Her iki paylaşımda da koşullu okumalar tamamlandıktan sonra, aynı akış içinde etkin küme yeniden alınır. Oylar o anki katılımcılarla kesiştirilir. Dördün biri bile eksikse okuma kaynağı şeridin kendisidir ve aktarım kabul edilmez. İkinci onay ayrıca çiftteki iki şeridin geçerli oyunu ve gerçek piksel komşuluğunu arar. Paylaşımın sonucu ön ve son uçlar arasında saklanmaz.

## Doğrulama

[On test](test_lowtap.py) dört şeridin tüm katılım ve oy maskelerini sekiz grup konumunda denetler. Bir okumanın etkin olmayan şeride gitmesi, WAVE32 dışındaki ortamın kabul edilmesi, yanlış vektör ve ekran sınırları sınanır. Tam pikselli örneklerde 5 ve 8 piksellik hareket ayrı doğrulanır. 8 piksellik örnekte duran duvarın dört alıcısı da tam (0,03125, −0,015625, 0,0078125) artımını alır. Aynı eski adreslere giden hareketli alıcılarda ek okuma yoktur.

```sh
cd /workspace/sade/arastirma/sade-v4/mochi/lowtap42
source /workspace/scratch/env.sh
export TMPDIR=/workspace/scratch/mochi40/lowtap42
taskset -c 0 nice -n 16 python3 -B -m unittest -v test_lowtap
```

[Özel derleme](build_low.py) [önceki doğrulanmış derleyiciyi](../posttap42/build_tap.py) yalnız kaynak üretimi ve derleme hizmeti olarak kullanır. Eski deney işlevi çağrılmaz. İlk denemede post kaynağı `GL_EXT_control_flow_attributes` bildirimini gerekli noktadan önce görmedi. Yeni özel kaynak üreticisi bu bildirimi başa aldı. Çıktılar yalnız /workspace/scratch/mochi40/lowtap42 altında tutulur. Boş bir derleme dizininde `taskset -c 0 nice -n 16 python3 -B build_low.py` kullanılabilir. Ürün ve lisanslı özgün kaynaklar korunur.

[Derleme kaydı](build.json) üç modülün SHA-256 değerlerini içerir. Üçü de derleyici ve SPIR-V doğrulamasından geçti. Alt süreçlerde ölçülen en yüksek yerleşik bellek 110.212 KiB oldu.

## Özel gerçek ağ başlatıcısı

[Alt grup denetimi](probe42/README.md) gereken BASIC, BALLOT ve SHUFFLE işlemlerini özel lavapipe ile iki kere sınadı. İki grubun her biri 32 şeritli. Birbirinden ayrı oy ve etkinlik maskeleri denetlendi. Bu sonuç ağ görüntü testi değildir.

[Başlatıcı](network.py) özel laboratuvarda her iki model için Chime 1,00, Aralık 2,00 ve Spar 3,00'ın kimliği sabitlenmiş iki ekran modülünü yeniden denetler. Önceki alıcı deneyinden yalnız doğrulanmış orijinal malzemeleri ve shader dizinlerini salt okunur alır. Eski değiştirilmiş ön ve son işlem modüllerini yüklemez. Geçici ağaçta özgün modelin yalnız üç dosyası Lowtap dosyalarıyla değişir. Kayıttan önce ve sonra dosya kimlikleri doğrulanır. Her denemede ayrı geçici kurulum kullanılır. Modelin bu geçici kopyası işlem sonunda kapanır. Modelin kaynağı, çalıştırma komutu, çağrı ve dosya açma kaydı, gerçek ham görüntüler ve bunların kimlikleri korunur.

Koşular özel ortamda mochi dizininden başlatılır. Aynı isimli önceki bir denemenin üzerine yazılmaz. Ayrı süreçler tamamlandığında aynı modelin tüm çıktı baytları ve sayaçları denetlenir. Güç başına ayrıca V3 ve özgün V4 için hem hareketli hem şeritsiz ikizlerin bağımsız tekrarları zorunludur.

```bash
python3 -B lowtap42/network.py small a --execute
python3 -B lowtap42/network.py small b --execute
python3 -B lowtap42/network.py small verify
python3 -B lowtap42/network.py small 3
```

Ayrı Silver koşusu ve her modelin diğer iki gücü için aynı sırayla değerlendirme yapılır. Test işlemlerinin CPU saatleri ve en fazla sekiz ek örnek sınırı, donanım üzerinde FPS kanıtı vermez.
