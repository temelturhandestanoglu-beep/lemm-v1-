# 3,00 · Renk adımı nerede önlenebilir?

**Harbor frenindeki altı büyük adımın tamamı son kodlamadan önce oluşuyor.** [Kaydedilmiş 3×3 bölgede](BRAKEPROBE33.md) sürekli karşıt rengi koruyan hiçbir ortak parlaklık kayması bu altı adımı bir koda indiremez. Daha küçük sıçramaların bir bölümü saklama evresinde önlenebilir. Bunun da hareket enerjisini artırdığı örnekler var. Bu yüzden sonraki araştırma için önceliğim, **ölçülen katkıyı sabit tutup diğer katkının mümkün renk aralığını çözmek**.

Bu bir CPU tanısı. [Hesap](chroma39.py) ve [altı test](test_chroma39.py) bir shader adayı, cihaz ölçümü veya kabul sonucu oluşturmuyor. V3'ün arşivlenmiş RGB8 değerleri yalnızca karşılaştırma paydasını belirliyor.

## İki geçişten çıkan renk

[Davit'in](MAST35-PLAN.md) gösterim gövdesi ve [mevcut merkez hesabı](orchardmodel.py) incelendi. Aşağıdaki değerler 0…255 kod ölçeğinde. X oyun girdisi, P ve Q sırasıyla `v4_picture` işlevine ulaşan ilk ve ikinci görüntüler. P ve Q için işlevin başındaki kırpma uygulanıyor. O(z) = (R−G, B−G).

- `g_first` ve `g_both` başlangıçtaki iki `post` çıkışıdır. Diğer yuvanın katkısını `joined` geçmişten ve dolgu hesabından getirebilir. Bunlar iki yeni ağ ölçümü anlamına gelmez.
- `v4_valid` merkezde ve yakın çevrede yeniden izdüşüm kullanılabilirliğini sınar. `g_new` beş konumdaki yaş göstergelerinin ortalamasının 1,5 katından başlayıp 1'de sınırlanır. Kullanılamayan geçmişte ek alan düzeltmesi vardır. İkisi aynı anda etkin olabilir. Yeni açılmada yerel veya duvar hesabı ve bazı koşullarda merkez düzeltmesi P ile Q'yu değiştirir.
- `v4_gap=0`, grup içi ve 3,00 için ortak kaymanın bütün kanallara sığdığı durumda gri terim ile geçerli geçmişten gelen ortak düzeltme O içinde yok olur. Kutuya sığmayan bağımsız kanal kırpmaları ve pozitif boşluğun taşıdığı ikinci renk hesabı bu sadeleşmenin dışındadır.

```text
A = P − X        B = Q − P        S = A + B
T(A,B) = S + H(A) − J(A+S)
O(Y−X) = O(T(A,B))
```

H ve J, [fork katsayılarıyla](orchardplan.py) −24, −6, 0, 6 ve 24'te eğim değiştiren, sıfırdan geçen kanal başına doğrusal parçalardır. J'nin girdisi 2A+B'dir. Q sabitken P'nin bağımsız etkisi H′−J′, P sabitken Q'nunki 1−J′. Mutlak üst sınırlar sırasıyla 0,9129638671875 ve 0,939697265625. Parça sınırı geçilse de toplam değişim bu sınırlarla kısıtlıdır.

## Önerilen katkı çözümü

Bir tek katkının doğrudan gözlendiği ve aynı girişe ait olduğunun doğrulandığı durumda, o katkıyı değiştirmeden eksik katkıya U diyelim. X, P, Q ve gerçek ağ ölçümünün aynı ölçekte olması gerekir. Bilinen stil dönüşümü veya kırpma F'yi değiştirdiyse taze F'yi doğrudan A ya da B diye kullanmak geçersizdir.

| Sabit gözlem | U | Kanal türevi | Alt ve üst sınır |
|---|---|---|---|
| Yuva 0, A | B | 1−J′ | 0,567505 … 0,939697 |
| Yuva 1, B | A | 1+H′−2J′ | 0,318970 … 1,852661 |

Her iki işlev de kesin artıyor. U için kanal başına izin verilen [Lᵢ, Hᵢ] aralığı verilsin. Öncelikle P ve Q birim kutuya sığmalı. Örneğin A sabitse B için [−P,255−P] uygulanır. B sabitse A için [−X,255−X] ile [−X−B,255−X−B] kesişir. Varsa ölçümün haklı çıkardığı daha dar aralık da buna eklenir.

Hedef karşıt etki θ olsun. d = (θ₁,0,θ₂). Her kanal için Tᵢ(Uᵢ) = z+dᵢ olmalı. Hedefin erişilebilirliği tam olarak şu kesişimin boş olmamasına bağlıdır.

```text
maxᵢ(Tᵢ(Lᵢ)−dᵢ) ≤ z ≤ minᵢ(Tᵢ(Hᵢ)−dᵢ)
```

Her z için üç Uᵢ tektir. `invert` ortadaki z için bir tanık bulur. Doğrusal parçaların sınırları kullanılarak doğrudan ters çözüm de mümkündür. Bu işlem sabit bir etki azaltma katsayısı, komşu görüntüsü veya kanalların ortalamasıyla renk taşıması kullanmaz.

**Hedef ve güven sınırı.** Önceki gösterilmiş renk aynı yüzeyde doğru hizalanarak gerçekten biliniyorsa, önceki kodun renk farkına iki eksende −1, 0, +1 ekleyen dokuz olasılık düşünülebilir. Her birinden O(X) çıkarılarak θ hedefi kurulur. İlk olarak özgün adım korunabiliyorsa değiştirilmez. Diğer seçeneklerin yasal kutu, gerçek stil, iki etki uzaklığı, renk doygunluğu ve aşağıdaki hareket kısıtlarını birlikte sağlaması gerekir. Uygun çözümler arasında eksik katkı tahmininden en az sapma seçilebilir. Kesişim yalnız sürekli renk için ön koşuldur. Son kutu, yeniden hesaplanan gri, depolama ve hareket ayrı doğrulanmalıdır.

Mevcut yolda önceki tam gösterimin doğru dünya adresindeki kodu verilmiş değildir. `own_at` eski katkıyı, `g_first` ve `g_both` o andaki ara görüntüleri verir. `v4_change=-1` bilinmeyen değişimdir. Bunlardan geçmiş gösterim eşitliği çıkarılamaz. Hareketli yüzeye bir önceki ekran pikselini dayatmak, gerçek ışık geçişini kilitlemek, V3'e bakarak hedef seçmek veya temiz eşin çıktısını çalışma zamanında kullanmak uygun değildir. Modelin bu tam hali bir **koşullu erişilebilirlik sınavı** olarak kullanılabilir.

## Son kodlama tek başına ne yapabiliyor?

[QUANT](QUANT.md) ve [CELL](CELL.md) iki tam renk farkı için kanalları ayrı taşıyabiliyor. [QUANTGUARD](QUANTGUARD.md) FP16'ya en yakın yuvarlamayı inceliyor. [INTEGERLOCK](INTEGERLOCK.md) saklanmış Q'nun renk farklarını koruyor. Buradaki değişken yalnızca son sürekli Y'nin üç kanalına eklenen **aynı** g. Hedef floor(O(Y)+½). Böylece sürekli karşıt renk, onun X ve Q'ya göre etkisi ve karşıt renk hareketi aynen kalır.

Bir k koduna yuvarlanan ilk binary16 değerine hₖ diyelim. Kod biriminde 255hₖ alt sınırdır. 255hₖ₊₁ ile onun hemen öncesindeki değerin orta noktası üst sınırdır. Bu üst ucu açık tutmak hem en yakına hem sıfıra doğru FP16 dönüşümünü güvenceye alır. 255 kodunda kutunun üst sınırı kullanılır. Yeşil hedefi floor(Y.G)−1 … floor(Y.G)+2 arasında aranır. |g| ≤ ½ ve toplam yuvarlama hatası bir koddan küçük olduğundan başka yeşil kodu gerekmez. Üç hücre ve özgün RGB kutusu kesiştirilerek 1/4096 kod ızgarasındaki en küçük |g| aranır.

Korumalı biçim sürekli ve iki ayrı kodlama sonrasında X ve Q'ya RGB kare uzaklıklarını azaltmıyor. Saklanmış rengin kendi kanal ortalamasına kare uzaklığı azalamıyor, R−G veya B−G işareti tersine dönemiyor. Tam özdeşlik korunuyor. Değiştirilebilir bir nokta yoksa g sıfır. Bunlar yerel koşullardır. N1, N3 veya komşu çizgi kontrastı koşullarının sağlandığını göstermez.

İki uçta da hedef saklanıyorsa ve iki uçta renk formülü geçerliyse, X sabitken yalnızca P veya yalnızca Q'nun tek kanalındaki bir kodluk adım yeni bir kodu aşan renk sıçraması oluşturamaz. Diğer uç bu koşulları sağlamıyorsa güvence kalkar.

## Açık fren izi

[Önceden kaydedilmiş](evidence/brakeprobe33.json) ikinci ağ, gölge, 24 Hz, dünya (68,107) çevresindeki dokuz piksel ve 3…6. kareler. Yöntem başına 72 olay ve eş örneği sıfıra doğru FP16 ardından RGB8 ile birebir okunuyor. En yakın FP16 varsayımı bir kanalda ayrışıyor. (69,106) 3. kare olayında yeşil 9,49994054, en yakın FP16 ardından 10, kayıt 9.

Her uç ve kanal için saklama hatası en fazla ½+255/2048 kod. İki karede iki kanalın hatası birlikte en fazla dört katı. Dolayısıyla sürekli karşıt renk adımının bir bileşeni **3,498046875 kodu aşıyorsa** ortak g ile bir kod sınırına inilemez. Pinion merkezinde adım (−8,555287,−1,291325). V3 renginin sabit olduğu dokuz geçişin altısında Pinion ve Shuttle bu engelle karşılaşıyor.

| Yöntem | Değişen örnek / 72 | V3 sabitken >1 / 9 | 3×3 hareket kareleri toplamı, ardışık üç adım |
|---|---:|---:|---|
| Pinion özgün | 0 | 6 | 92, 30, 18 |
| Pinion ortak faz | 25 | 6 | 140, 57, 19 |
| Pinion korumalı | 0 | 6 | 92, 30, 18 |
| Shuttle özgün | 0 | 6 | 664, 30, 18 |
| Shuttle ortak faz | 25 | 6 | 718, 57, 19 |
| Shuttle korumalı | 2 | 6 | 728, 30, 18 |

## Tek kod ve enerji karşı örneği

Tohum 39003. 4.096 eşit dağılımlı RGB8 X, ardından iki kez −12…12 çeyrek kodlu katkı, P ve Q için [1,254] sınırı. Merkezde özgün fork eğrisi ve kutusu, boşluk ve ek geçmiş kayması sıfır. Her kanalda ±1 kod. V3 filtresi yok. Enerji sütununda örtücüsüz dizinin hareketsiz olduğu varsayılıyor. P ve Q iki ayrı sınavdır.

| Değişim | Çift | Güvenceli çift | Güvencelide >1 önce → sonra | Toplam >1 önce → sonra | Giden / yeni | Hareket enerjisi önce → sonra |
|---|---:|---:|---:|---:|---:|---:|
| P | 24.576 | 10.759 | 108 → 0 | 1.226 → 721 | 513 / 8 | 17.745 → 19.853 |
| Q | 24.576 | 11.789 | 228 → 0 | 1.198 → 882 | 407 / 91 | 36.001 → 38.107 |

Özgün olay adımı d, önerilen e, yöntemin değiştirmediği temiz eş adımı c olsun. Temiz adımın her kanalı en çok r ise olabilecek **en yüksek enerji artışı** tam olarak

```text
max (‖e−c‖² − ‖d−c‖²) = ‖e‖² − ‖d‖² + 2r ‖e−d‖₁
```

çünkü her cᵢ en olumsuz işarette seçilebilir. Sağ taraf pozitif değilse bu kutuda artış olmaz. Bütün c'lerde eşitlik istenirse r>0 için e=d zorunludur. Temiz eş de değişebiliyorsa bu hesap tek başına geçerli değildir.

Bağımsız ikili geçişlerde yalnız >1 olayını düzelten seçenekler sınandı. Temiz eş durağanken enerjiyi tam koruyan P için 165, Q için 35 geçiş var. Yalnız ikinci uca müdahale edilirse 91 ve 16. Temiz eşin bilinmeyen bir kod hareketine karşı artış olmaması istendiğinde iki uçta P için 0, Q için 165, yalnız ikinci uçta 0 ve 91 kalıyor. Her geçiş ayrı incelendi. Ortak kare içeren ardışık kararların tutarlılığı gösterilmedi.

**Karar.** Tek kareye dayalı ortak fazı aday olarak önermiyorum. Kutu ve renk etkisi korunsa bile hareket gerileyebiliyor. Ölçülen katkıyı koruyan ters çözümde bir sonraki asıl soru güvenilir renk hedefi ve diğer katkı için fiziksel aralığın mevcut bilgilerden belirlenip belirlenemediğidir.

```sh
source /workspace/scratch/env.sh
taskset -c 1 nice -n 12 python3 -B -m unittest -v test_chroma39
taskset -c 1 nice -n 12 python3 -B chroma39.py
```
