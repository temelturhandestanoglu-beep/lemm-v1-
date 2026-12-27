# 30 · NVIDIA panellerinde ayrıntı ölçümü konuma ne kadar duyarlı?

**Sonuç.** Kaydedilmiş AMD üçüncü geçişi (A3), kayma yokken NVIDIA üçüncü geçişinin (N3) ayrıntılarına ikinci geçişten (A2) daha yakın. Aynı kesirli konumdan örneklenen N3 ile bu sıra, iki eksende birer **sekizde bir piksel** oynamayla bile dönebiliyor. RGB, parlaklık ve karşıt renkte ise yarım piksellik kutunun tamamında genel sıra korunuyor. Bu deney gözlenen bir hizalama hatasının büyüklüğünü ölçmüyor. Kesirli örnekleme hem konumu hem yüksek frekansların gücünü değiştiriyor.

## Kayıt ve ortak kırpım

[Kaynak listesi](../koruma/pins.json) ile SHA-256 doğrulaması yapılan dokuz Witcher 3 JPEG'i kullanıldı. Üç stilde üçer geçişin 5760×1170 dosyalarında üstteki 192 satır atıldı. Kalan 1920×978 panellerde soldaki X'in çözümlenmiş RGB baytları dokuzunda da aynı. Ortadaki AMD panelinden A2 ve A3, sağdaki NVIDIA panelinden ayrı ayrı N1 ve N3 alındı. Tüm dosyalarda JPEG renk örneklemesi 4:4:4 ve nicemleme tablolarının özeti aynı. Kayıplı kodlamadan önceki değerler bilinmiyor.

İlk 960 satırda 120×120 boyutlu 8×16 karodan sıfır tabanlı satır ve sütun için `(2*satır+sütun)%4 != 0` olanlar alındı. Her karoda her koşulda aynı `[6:114,6:114]` alanı ölçüldü. Yalnız hedefi örneklemek için dıştaki birer piksel de gerçek görüntüden okundu. Dolgu, kenar tekrarı, kaymaya göre piksel eleme veya en iyi hizayı seçme yok. Daha önce kullanılan **96 konum × 3 stil = 288 bölge**, tek sahnenin 3.359.232 piksel örneğini içeriyor. Stiller bağımsız sahne sayısını artırmıyor.

## Sabit konum ile olası sıra değişimini ayırmak

İlk iki sütun kaymasız hata kareleri ortalamasının karekökü (RMSE, kod). Δ, A3 ile A2 arasındaki **ortalama karesel hata farkı** (kod²). Negatif işaret A3'ü, pozitif işaret A2'yi gösteriyor. Dönüş sayısı, her biri kendi izinli konumunda iki işareti de alabilen bölgelerin sayısı. Son sütun tüm bölgeler aynı konumdayken görülebilecek tam aralık.

| Hedef ve ölçü | A2 | A3 | Δ sıfırda | Dönüş ±¼ | Dönüş ±½ | Ortak Δ aralığı ±½ |
|---|---:|---:|---:|---:|---:|---:|
| N3 RGB | 5,127 | 2,017 | −22,214 | 6 | 48 | −22,214 … −16,698 |
| N3 parlaklık | 4,512 | 1,742 | −17,322 | 15 | 74 | −17,322 … −11,649 |
| N3 ayrıntı | 2,607 | 2,090 | −2,425 | 186 | 223 | −2,425 … +5,723 |
| N3 karşıt renk | 3,310 | 1,661 | −8,198 | 2 | 5 | −8,198 … −8,116 |
| N1 RGB | 5,975 | 10,361 | +71,654 | 0 | 0 | +71,654 … +72,538 |
| N1 parlaklık | 4,940 | 8,862 | +54,130 | 0 | 0 | +54,130 … +55,759 |
| N1 ayrıntı | 2,262 | 3,488 | +7,048 | 3 | 25 | +7,048 … +8,499 |
| N1 karşıt renk | 4,373 | 6,866 | +28,016 | 0 | 3 | +26,539 … +28,016 |

N3 ayrıntısında sıfırda A3'e yakın 264 ve A2'ye yakın 24 bölge var. Tüm hedeflerde tek **(−¼, +¼)** örnekleme konumu kullanıldığında 177 bölge A2'ye dönüyor. Toplam 201 bölgede A2 daha yakın ve Δ +2,182 oluyor. Ayrı ayrı stillerde de bu konuma geçişte işaret dönüyor.

| Stil | N3 ayrıntı Δ sıfırda | Δ (−¼, +¼) | ±¼ içinde dönebilen bölge |
|---|---:|---:|---:|
| Standard | −4,913 | +5,013 | 72/96 |
| Natural | −1,505 | +1,168 | 66/96 |
| Cinematic | −0,856 | +0,366 | 48/96 |

Ölçülen ayrıntının gücüyle eşleşme hatası farklı bilgiler veriyor. Örneğin Standard'da A2, A3 ve N3 gradyanlarının kendi RMS değerleri sırasıyla 5,207, 6,760 ve 6,731 kod. A3 ile N3'ün bu büyüklüklerde birbirine yakın olması, her kenarın aynı konumda olduğunu göstermiyor. N1, ilk geçişin ayrı bir karşılaştırması. Üçüncü aşama için hedef değiştirilmedi.

## Sürekli kutunun tam sınırı

Her konumda hedef **iki karşılaştırma için ortak**. T(x,y) = N(x+δx,y+δy) iki eksende doğrusal ara değerlemeyle hesaplanıyor. Pozitif δx daha sağdan, pozitif δy daha aşağıdan okuyor. Böylece içerik sola ve yukarıya taşınmış görünüyor. Her eksende |δ| ≤ r, köşegen uzaklığı en çok √2·r piksel. Çözümlenmiş 0–255 RGB kodları kullanılıyor. Doymuş kanallar da dahil. Ağırlıklar negatif olmadığı ve toplamları bir olduğu için ara değer aralık içinde kalıyor. Temel hesapta yeniden kırpma, yuvarlama ve doğrusal ışığa dönüşüm yok.

L, aşağıdaki sabit doğrusal dönüşümlerden biri. m, karodaki çıkış bileşeni sayısı.

* RGB için üç kanal olduğu gibi alınır. m = 3×108².
* Parlaklık için Y = (R+2G+B)/4 kullanılır. Bu, kod alanında bir gösterge. m = 108².
* Ayrıntı için Y'nin karo içindeki yatay ve dikey ileri farkları birlikte alınır. m = 2×108×107. Karoların arasından fark alınmaz.
* Karşıt renk için (R−G, B−G) kullanılır. m = 2×108². Bu ölçü doygunluğu veya ton açısını tek başına ayırmaz.

Ortak hedefin karesel terimi açılımda yok olur.

```text
Δ(T) = (‖L(A3−T)‖² − ‖L(A2−T)‖²) / m
     = (‖L A3‖² − ‖L A2‖² − 2⟨LᵀL(A3−A2), T⟩) / m
```

Bu yüzden her çeyrek düzlemde Δ, kesirli konumun iki ekseninde ayrı ayrı doğrusaldır. Dikdörtgenin içindeki her değer, köşe değerlerinin ağırlıklı ortalamasıdır. Dört dikdörtgenin birleşiminde uçları bulmak için {−r, 0, r}² üzerindeki dokuz düğüm yeterli. Aynı ispat, tek kayma kullanılan tüm bölgelerin ortalaması için de geçerli. Kayıttaki `common` bu ortak aralığı, `independent` her bölgeye kendi kayması tanındığında çıkan aralığı verir. `changed_ids` iki işareti de alabilen karoları sıralar.

Program önce {−1, 0, 1}² tam piksel konumlarındaki Δ paylarını kaydeder. r = 1/d ve i,j ∈ {−1, 0, 1} için şu ara değer tam sayılarla hesaplanır. Y içeren ölçümlerde 4² çarpanı paydaya taşınır.

```text
d² Δ(i/d,j/d) = (d−1)² Δ(0,0) + (d−1)[Δ(i,0)+Δ(0,j)] + Δ(i,j)
```

`test_detail_transition` bu hesabı iki ek rasyonel yarıçapla doğrudan denetler. Ortak N3 ayrıntısında 0,1243 pikselde dokuz düğüm de negatif. (−0,1244, +0,1244) konumunda Δ pozitif. Süreklilik ve kutuların iç içe olması nedeniyle genel eşitliğin mümkün olduğu ilk yarıçap bu iki sayı arasındadır.

**Geçerlilik sınırı.** Sıra RMSE için de aynı, sayısal uçlar yalnız Δ için geçerli. Ayrı RMSE değerlerinin farkına, mutlak hataya, renk açısına, değişken maskelere veya A2 ve A3 için ayrı kaydırılmış hedeflere bu sınır uygulanamaz.

## Yeniden RGB8'e yuvarlama

Yalnız ara değerlenen hedef en yakın koda yuvarlanırsa her kanalın ek hatası en çok ½ kod. Testte tam yarımda çift sayıya yuvarlama kullanıldı. Formülde T'nin yerine T+e yazıldığında değişim mutlak değerce en çok **‖LᵀL(A3−A2)‖₁ / m** olur. Bu nedenle `common_rounding_outer`, tam düğüm aralığının bu miktarda genişletilmesiyle elde edilen güvenli bir dış sınır. Sıfırı kapsaması yuvarlamanın gerçekten sırayı değiştireceğini göstermez.

N3'te ±½ piksel ve bu ek belirsizlik birlikte hesaba katıldığında ortak Δ üst uçları RGB için −13,652, parlaklık için −8,924 ve karşıt renk için −4,845 kod². Bölge düzeyinde A3'ün kesin korunabildiği sayılar aynı sırada 181, 159 ve 145. Ayrıntıda yalnız 3 bölge için A3 yönü bu geniş sınırla doğrulanabiliyor. N1'de dört genel alt uç da pozitif. Bu sınırlar JPEG sıkıştırma hatasını, kameranın hareketini veya ağın gerçek çalışma davranışını kapsamıyor. Bir aday çalıştırılmadı ve V3 ile V4 arasında sonuç çıkarılamaz.

## Tekrar

NumPy 2.3.5 ve Pillow 13.0.0 ile `odak` dizininden yerel dosyaları doğrulamak için aşağıdaki komutlar yeterli. İlk komut JPEG gerektirmeyen sekiz denetimi, ikincisi tüm görüntülerden bayt düzeyinde tekrarı çalıştırır. Yeni kayıt oluşturan `--record` yalnız dosya henüz yoksa kullanılabilir.

```bash
source /workspace/scratch/env.sh
nice -n 14 taskset -c 4 python3 -B -m unittest -v test_refscope30
nice -n 14 taskset -c 4 python3 -B refscope30.py /workspace/scratch/data
```

[Kanıt](evidence/refscope30.json) dosyasında kaynak ve girdi SHA-256 değerleri, konumlar, tam sayı payları, stil kırılımları, sinyal büyüklükleri ve aralıklar bulunuyor. Dosyanın yeniden hesaplanan SHA-256 değeri `d5726c066cb9170837a06cc1ae8aca178742acfb32ae2197265717f17f0bc96a`.
