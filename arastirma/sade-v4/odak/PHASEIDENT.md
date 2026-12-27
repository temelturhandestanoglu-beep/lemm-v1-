# İlk açık karede hangi katkı belirlenebilir?

**Merkezdeki temiz X ve P ile iki temiz komşu bile aynı kalırken üçüncü çıkış 12 RGB kodu değişebilir.** Tek belirlenimci kestirim iki durumda aynı yanıtı verir. Bu örnekte tahminin iki gerçek çıktıdan en az birine Öklid uzaklığı en az 6 koddur. Aynı girişlerle ikinci katkıyı kesin bilip üçüncü katkıyı yine ayıramadığımız başka bir örnekte sınır 3 kod.

[Ön kayıt](PHASEIDENT-PLAN.md) · [NumPy hesabı](phaseident.py) · [Sekiz test](test_phaseident.py) · [Matrisler ve sonuçlar](evidence/phaseident.json)

## Model ve kesinlik koşulu

Bir yüzeyde üç çağrıda aynı yerel afin dönüşümün geçerli olduğunu varsayalım. RGB değerleri 0–255 kod biriminde. X ile P = T(X) temiz. Geçersiz ikinci faz ve geçmiş değerleri iki dünyada aynı tutulabilir. Ölçülmüş geçersiz katkıdan gerçek katkıya ilişkin ek bilgi varsayılmıyor.

```
T(z) = P + A(z−X)
a = P−X
b = Q−P = Aa
c = R−Q = Ab
```

Merkez dışındaki her temiz komşu bir kiriş verir. U sütunları Xᵢ−X, V sütunları Pᵢ−P. Aynı yüzey varsayımı V = AU gerektirir. Komşularda yalnız ilk katkılar saklanıyorsa V sütunu, Xᵢ−X ile katkı farkının toplamıdır. S, U'nun sütun uzayıdır. U⁺ Moore–Penrose tersi, B = VU⁺, M = I−UU⁺. M, S'ye dik uzaya izdüşürür. BU = V ise bütün tutarlı matrisler A = B + ZM biçimindedir.

| Aranan | Gerekli ve yeterli koşul |
|---|---|
| b ve Q | a ∈ S |
| c ve R | a ∈ S ve Ba ∈ S |
| T'nin tamamı | U'nun rütbesi 3 |

Çünkü AU = V yalnız S üzerindeki etkiyi sabitler. a ve ardından b bu uzaydaysa iki çarpım da kesindir. a = 0 ise komşusuz b = c = 0. Bir kiriş a ile aynı doğrultudaysa b belirlenir. Ayrıca b aynı doğrultuda kalıyorsa c de belirlenir. İki doğrultu a'yı içerse bile kanal karışımı b'yi düzlemin dışına taşıyabilir. Merkez zaten biliniyor. Üç bağımsız komşu farkı bütün A'yı verir. Dördüncü komşu ancak ek tutarlılık ve gürültü bilgisi sağlar.

## Tek adım için sıkı hata sınırı

L > 0, ‖A‖₂ ≤ L ve ‖B‖₂ ≤ L olsun. Başka kısıt yok. Bilinen herhangi bir d vektörü için Ad yanıtının en küçük olası en kötü Öklid hatası

```
min_y max_A ‖y−Ad‖₂ = L ‖Md‖₂.
```

y = Bd için hata ‖AMd‖₂ ile verilir ve sağ tarafı aşmaz. Md sıfır değilse n = Md/‖Md‖₂ ve Bᵀy₀ = 0 sağlayan birim y₀ seçelim. B'nin rütbesi üçün altındadır. A± = B ± L y₀nᵀ aynı U için özdeş V üretir. Bn = 0 ve Bᵀy₀ = 0 sayesinde bu iki matrisin normu L'dir. Ad yanıtları 2L‖Md‖₂ ayrılır. Üçgen eşitsizliği alt sınırı verir.

d = a ikinci katkıyı kapsar. b biliniyorsa d = b üçüncü katkı ve R için aynı sıkı sonucu verir. b belirsizse iki yarıçap toplanamaz. İki adımda aynı A kullanılır.

**b belirsizken c ve R neden kesinleşemez?** d = a ile A(t) = B + t y₀nᵀ, |t| ≤ L alalım. A(t)²a içinde doğrusal terim ‖Ma‖₂By₀ + (nᵀBa)y₀ ve ikinci derece terim ‖Ma‖₂(nᵀy₀)y₀ katsayısına sahiptir. R'nin doğrusal katsayısına ayrıca ‖Ma‖₂y₀ gelir. By₀ sıfırdan farklı seçilebiliyorsa bu bileşen y₀'a diktir ve her iki doğrusal katsayıda korunur. Tüm seçimlerde By₀ sıfırsa ker Bᵀ = ker B. O zaman y₀ = n ile ikinci derece katsayısı sıfırdan farklıdır. Sonuç ‖B‖₂ = L sınırında da geçerli.

Bu zorunluluk ispatı tutarlı afin sınıf ve operatör normuyla sınırlı. Örneğin önceden bilinen köşegen yapı veya küpün tamamında ek kısıtlar çözüm kümesini daraltabilir. Aşağıdaki özdeş gözlem tanıkları ayrıca sekiz köşede sınandı. Her biri RGB küpünün tamamını kendi içine götürüyor.

## Aynı girişli tanıklar

X = (128,128,128), L = 0,75. İki komşu kırmızı ve yeşil yönünde 16 kod ötede. A'nın yalnız mavi sütunu değişiyor. e₁, e₂, e₃ sırasıyla kırmızı, yeşil ve mavi birim eksenleri.

- **b belirsiz.** a = 8e₃ ve A = diag(½, ½, t), t ∈ {−¾, 0, ¾}. b = 8te₃, c = 8t²e₃. Üç tanığın en büyük ayrımlarının yarısı b için 6, c için 2,25, R için 6 kod. Son ikisi bu tanıklardan gelen alt sınırlardır.
- **b kesin.** a = 8e₁. A'nın sütunları 0,5e₃, 0,5e₂ ve te₁. b = 4e₃ sabit. c = 4te₁. R en fazla 6 kod ayrılır, en kötü hatanın sıkı sınırı 3 kod.

## Uzamsal fark ve koşullanma

Dört uzamsal komşuyu tek ortalamaya düşürmek en çok bir, yatay ve dikey iki fark almak en çok iki RGB doğrultusu verir. [Eksen'in N ve M ortalamaları](../eksen/DIAGNOSTIC.md) aynı yüzeyde birlikte kullanılsa bile ilk türden tek kiriş sağlayabilir. Düzgün bir yüzeyin iki yerel türevi en çok iki boyut tarar. Sonlu örneklerde eğrilik üçüncü bir doğrultu taşıyabilir. Deneyde dört fark 16e₁+8e₃, −16e₁+8e₃, 16e₂ ve −16e₂. İki merkezi fark kırmızı ve yeşili, ortalama 4e₃'ü verir. Üçü birlikte tam boyutlu. Tek doğru üzerinde dört farklı renk ise bir doğrultuda kalır.

Tam rütbe de güvenilirlik için yeterli koşul sunmaz. U sütunlarını 16e₁, 16e₁+he₂, 16e₁+he₃ ve a = 8e₃ seçtik. Gerçek A = 0,5I. Temiz merkez sabitken V üzerindeki E hatasının Frobenius normu 0,25. Kısıtsız doğrusal çözümün b hatası için keskin üst sınır 0,25‖U⁺a‖₂. Hata satırı U⁺a yönünde seçilerek eşitlik sağlandı.

| h | Koşul sayısı | b hatası | R hatası |
|---:|---:|---:|---:|
| 16 | 3,73 | 0,177 | 0,357 |
| 4 | 12,17 | 0,707 | 1,477 |
| 1 | 48,04 | 2,828 | 6,657 |
| 0,25 | 192,01 | 11,314 | 38,627 |
| 0,0625 | 768,00 | 45,255 | 346,510 |

Son satırlar kısıtsız ters çözümün büyümesini gösterir. Tahmin edilen matris norm sınırını, R ise kod aralığını aşabilir. Bunlar fiziksel hata alt sınırları olarak kullanılamaz. Ayrı bir tanıkta h = 0,25 iken A = diag(½, ½, ±¾) seçildi. Xᵢ'ler tam biliniyor. Yalnız Pᵢ'ler tam koda yuvarlanınca her iki açıklama özdeşleşiyor. Gerçek R değerleri 12 kod ayrılıyor.

## Tek yanlış yüzey

Dört kiriş 16e₁, 16e₂, 16e₃ ve 16(e₁+e₂+e₃). Her üçlü bağımsız. a = 8e₃. İki gerçek dönüşümün mavi kazançları 0,75 ile −0,5, diğer ikisi 0,5. İlk üç gözlem birinci dönüşümden, sonuncu ikinciden. İlk iki gözlem ikisinde de aynı. Üçüncü veya dördüncü örneği dışarıda bırakmak iki geçerli açıklama veriyor. Q farkı 10, R farkı 12,5 kod. Bu çiftte R için en kötü hata en az 6,25 kod.

Başka bir düzende son kiriş 16(e₁+e₂). Gerçekte mavi yönlü tek komşu farklı yüzeye aitse diğer üçü yanlış mavi kazancını çürütemiyor. Tüm gözlemler tam rütbeli yanlış açıklamaya **sıfır artıkla** uyuyor. Beş komşunun her üçü bağımsız, en çok biri yanlış ve ölçüm hatasızsa dört gözleme uyan herhangi iki açıklama en az üç ortak bağımsız gözleme uyar. Böylece aynı A'yı vermeleri gerekir. Bu sonuç gürültüye veya birden çok yanlış komşuya taşınamaz.

[PRELIGHT](PRELIGHT.md) olay türünün, [PAIRWEIGHT](PAIRWEIGHT-ERRATUM.md) ise gözlem ağırlığının sınırlarını ele alıyordu. Burada ilk geçişin bütünüyle doğru olduğunu varsaysak bile geçersiz ikinci katkının hangi koşullarda hesaplanabildiğini ayırdık. [İlk açık karelerdeki yerel hatalar](WEIGHTSTATS.md) ve [İzlek'in farklı yüzeylerindeki kayıplar](../izlek/README.md) için ölçülmüş bir nedensellik iddiası yok. Bir komşu kestiriminin bilgi kazanımını sınamak için a'nın ve varsa b'nin kiriş uzayına uzaklığı, U⁺a büyüklüğü ve yüzey tutarlılığı ayrı gözlenmeli. Hatalı konum veya sahte yüzey yalnız düşük artıkla elenemez.

## Tekrar

NumPy yeterli. İlk komut tanıkları baştan hesaplar ve JSON ile karşılaştırır. İkinci komut sekiz testi çalıştırır. İlk üretim için `--write` kullanıldı. Tekil değer ayrışımı ve sözde ters sonuçlarının son bitleri NumPy ve doğrusal cebir kitaplığı sürümüne bağlı olabilir.

```sh
taskset -c 2 python3 -B phaseident.py
taskset -c 2 python3 -B test_phaseident.py
```
