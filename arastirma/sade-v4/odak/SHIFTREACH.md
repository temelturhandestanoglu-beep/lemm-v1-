# İki tamsayı renk hedefi aynı anda erişilebilir mi?

**16/2500 ters hareketinde görülen 1.341 RGB8 aşımının 719’unda iki hedefin tüm kanal farklarını aynen koruyan ve her kanalda en çok bir kod hareket eden bir çıktı çifti var.** Bunun için iki uçtaki ortak parlaklığı birlikte seçmeye izin verildi. İlk çıktı önceden gösterilen değerde sabit kalınca yalnız 128 olayda tam renk korunarak ikinci çıktı düzeltilebiliyor.

Kalan 622 olayda kutu en az bir uçtaki tam renk hedefini engelliyor. İki uçta da erişilebilen en düşük renk hatasını kabul edersek bunların ikisi mevcut renk farklarıyla, biri aynı maliyetli başka bir renk farkıyla çözülebiliyor. **619 olayda en düşük renk hatasını korumak ile RGB adımını bir kodda tutmak bağdaşmıyor.** Renk koşulu kaldırıldığında yalnız RGB kutusunun zorladığı aşım sayısı sıfır.

## 69’dan 1.341’e geçiş

[Önceki kayıttaki](evidence/shiftband.json) ideal adım, üç kanala aynı tamsayıyı ekliyor. Gerçek çıkış, kutuyu ve Common taşımasını uyguladıktan sonra FP16 ve RGB8’e yuvarlanıyor. Her kanalda mutlak değişimi bir kodu aşmayan çift güvenli sayıldı. Birden çok kanal aşsa bile olay bir kez sayıldı.

16/2500 ters harekette idealdeki 69 aşımın 29’u kayboldu ve 40’ı kaldı. 1.301 yeni aşım geldi. Yeni olayların 679’unda iki tam hedefi koruyan bir çözüm var. Bunların 90’ında ilk gösterilmiş kod aynı kalabiliyor. 622’sinde tam renk erişimi yok. Tabloda **yeni** ve **kaybolan**, ideal ile RGB8 arasındaki değişimlerdir. Önceki kayıttaki `incoming` ve `outgoing` ise taşımasız RGB8 ile Common arasındaki değişimlerdir.

| Hareket | Yöntem | İdeal aşım | Kaybolan | Kalan | Yeni | RGB8 aşım |
|---|---|---:|---:|---:|---:|---:|
| P | 16/0 | 9 | 8 | 1 | 0 | 1 |
| P | 16/2500 | 3 | 1 | 2 | 0 | 2 |
| P | Hazel | 2 | 2 | 0 | 0 | 0 |
| Q | 16/0 | 1.936 | 989 | 947 | 1.254 | 2.201 |
| Q | 16/2500 | 221 | 54 | 167 | 1.021 | 1.188 |
| Q | Hazel | 1.795 | 930 | 865 | 1.162 | 2.027 |
| Ters | 16/0 | 2.797 | 1.519 | 1.278 | 1.457 | 2.735 |
| Ters | 16/2500 | 69 | 29 | 40 | 1.301 | 1.341 |
| Ters | Hazel | 2.348 | 1.211 | 1.137 | 1.396 | 2.533 |

## Aşımın ne kadarı seçimden geliyor?

Her yöntemde, her yön için 24.576 hareket var. Yöntemler aynı renk eğrisini kullanıyor. Hedeflerin ikisine de kendi kutusunda erişilebilen hareket sayısı P’de 21.061, Q’da 21.065, ters harekette 20.812. **Bu kümedeki her hareket için bir kod içinde kalan bir tam hedef çifti bulundu.** Her iki hedefe ayrı ayrı erişilip birlikte erişilemeyen olay bu sınavda yok. Bu gözlem tüm kutular için matematiksel bir garanti vermiyor.

Aşağıdaki sayılar yalnız RGB8 aşımına giren hareketler içindir. Son dört sütunun toplamı RGB8 aşım sayısıdır. Parantezli değer, tam hedef sütununun ilk çıktı sabitken de çözülebilen alt kümesidir.

| Hareket | Yöntem | İki tam hedef (ilk sabit) | Mevcut yaklaşık renk | Eş maliyetli başka renk | En düşük hata korunursa zorunlu |
|---|---|---:|---:|---:|---:|
| P | 16/0 | 1 (1) | 0 | 0 | 0 |
| P | 16/2500 | 2 (2) | 0 | 0 | 0 |
| P | Hazel | 0 (0) | 0 | 0 | 0 |
| Q | 16/0 | 1.694 (1.563) | 0 | 3 | 504 |
| Q | 16/2500 | 681 (603) | 0 | 3 | 504 |
| Q | Hazel | 1.520 (1.370) | 0 | 3 | 504 |
| Ters | 16/0 | 2.112 (1.331) | 3 | 1 | 619 |
| Ters | 16/2500 | 719 (128) | 2 | 1 | 619 |
| Ters | Hazel | 1.910 (1.223) | 3 | 1 | 619 |

**Örnek.** 16/2500 ters hareketinde sıfırdan sayılan 39. merkezin kırmızı kanalı oynatılıyor. İlk hedef (1, 222, 214), ikincisi (0, 222, 214). Kırmızının izin verilen kod aralıkları [1,4] ve [1,2]. Common çıktıları (4, 225, 217) ve (2, 224, 216). Kırmızı iki kod değişiyor. (2, 223, 215) ve (1, 223, 215) çifti ise ikisinde de istenen kanal farklarını koruyor. İlk kırmızı 4’te kalırsa ikinci kırmızının üst sınırı 2 olduğundan bir kodluk çözüm yok.

## Kesin aralık hesabı

Renk hedefi c, [SHIFTBAND](SHIFTBAND-PLAN.md) ile aynı şekilde `nearest(255·(Q+e))`. e sabit işaretli renk eğrisinden geliyor. Renk farkı O(y) = (R−G, B−G). O(y) = O(c) sağlayan tüm tamsayı çıktılar y = c + h·1 biçiminde, h tamsayı. Diğer kanal farkı R−B de böylece korunur.

Her uçta [RGB kutusunun](rgbprojection.py) gerçek alt ve üst uçlarını [FP16 → RGB8](cell.py) ile kodlayarak L ve U hesaplanıyor. Kodlama azalmayan bir işlev. 0–255 arasındaki her j için j/255 tam j koduna dönüyor. Dolayısıyla L ≤ j ≤ U olduğunda j/255’i gerçek aralığa kırpmak j kodunu veren bir değer üretiyor. Program bu özelliği tüm kodlarda ve bulduğu tam hedef tanıklarında sınar.

```text
I₀ = [maksᵢ(L₀ᵢ − c₀ᵢ), minᵢ(U₀ᵢ − c₀ᵢ)] = [a,b]
I₁ = [maksᵢ(L₁ᵢ − c₁ᵢ), minᵢ(U₁ᵢ − c₁ᵢ)] = [u,v]
d = c₁ − c₀
J = [u−b, v−a] ∩ [−1−minᵢ dᵢ, 1−maksᵢ dᵢ]
```

İki hedefi koruyan güvenli bir çiftin varlığı için I₀, I₁ ve J’nin üçü de dolu olmalı. Bu yeterli de olur. J içinden bir tamsayı s seçildiğinde h₀ = maks(a,u−s), h₁ = h₀+s geçerli tanıktır. İlk çıktı sabitken ilk kutu gösterilmiş tek RGB koduna daraltıldı.

Tam hedef erişilemediğinde [Common](sprigcarry.py) yordamının her uçta en aza indirdiği ‖O(y)−O(c)‖² kullanıldı. İzin verilen tüm tamsayı yeşiller sayılıyor. Sabit yeşilde en iyi kırmızı ve mavi, hedef farkların yeşile eklenip kendi kutularına kırpılmasıyla tekil olarak bulunuyor. Tüm eş maliyetli renk vektörleri tutuldu. Yordamın seçtiği renk hatasının bu asgari değere eşit olduğu doğrulandı. Yukarıdaki aralık hesabı önce seçilmiş renk farklarıyla, ardından bütün asgari hata çiftleriyle tekrarlandı.

Çiftin birlikte seçilebilmesi iki çıkışın parlaklığının değişebileceği anlamına geliyor. Bu bir varlık hesabı. Tüm komşu hareketlerle uyumlu tek bir seçim kuralı, geçmişe erişim, görüntü hatasının korunması veya gerçek zamanlı uygulama gösterilmedi.

## Kapsam ve tekrar

Yalnız [dondurulmuş sınavın](shiftband.py) 776802 tohumlu 8.192 merkezi, her merkezde üç ayrı kanal. P +1, Q +1 ve aynı kanalda P +1 ile Q −1. V3 maskesi yok. Hazel’in sabit parlaklık katsayıları ve diğer iki koşunun son kayıtları alındı. 16/2500 önceki eğitimde 43 koşulu kaçırdı. Burada tüm yöntemler tanı amacıyla tutuldu. Eğitim, katsayı ayarı ve görüntü açma yapılmadı.

[Ölçüm](shiftreach.py) sekiz gösterim aşamasının RGB ve renk aşım sayılarını, tepelerini ve RGB tepe indislerini önceki kayıtla karşılaştırır. [Dört test](test_shiftreach.py) küçük kutularda tam sayımı, karşı örnekleri, kod aralıklarını ve [kayıtlı tanıkları](evidence/shiftreach.json) denetler. Yeni kaydı oluşturmak için son komuta `--write` eklenebilir.

```sh
source /workspace/scratch/env.sh
taskset -c 2 python3 -B test_shiftreach.py
taskset -c 2 python3 -B shiftreach.py
```

Kayıt SHA-256 değeri `693a014ba6abdeeaa67278a66574d7795dc6bc3d467d768483aef973d0c0ae5f`.
