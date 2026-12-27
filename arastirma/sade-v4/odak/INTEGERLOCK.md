# Ortak parlaklık kayması FP16 → RGB8 sonrasında hangi renk farklarını korur?

**Ortak gerçek kayma için geçerli aralıkların tamamı bulunabiliyor.** Ancak saklanan Q’nun renk farklarını koruyan her seçim Q’daki iki kodluk renk sıçramalarını da aynen taşır. Üstelik en yakın aralığı seçmek tek kodluk bir Q adımında 15 kodluk RGB sıçramasına yol açtı. Bu [işlemci tanısı](integerlock.py) bir görüntü adayı değildir. Öğrenilmiş katsayı, sürücü dönüşümü veya hareketli görüntü değerlendirmesi içermez.

## Gerçek aralıklar

Tüm skalerleri 0–255 kod ölçeğinde ele alalım. T(z) = çifte_yuvarla(255 × FP16(z/255)). FP16 dönüşümü de en yakına, eşitlikte çifte yapılır. Çarpım FP64 düzeyindedir. R−G ile B−G’nin T(Q) karşılıklarını değiştirmemek tam olarak şu koşuldur.

```
T(Q_R + g) − T(Q_R) = T(Q_G + g) − T(Q_G) = T(Q_B + g) − T(Q_B) = k
```

Burada k tamsayı, g gerçektir. Kutu [özgün RGB sınırlarını](rgbprojection.py) kullanır. Bir kanalın değeri q iken c = min(14, q, 255−q). Kaymanın alt sınırı −min(c, max(q−0,6, 0)), üst sınırı min(c, max(254,4−q, 0)). Üç kanalın kapalı aralığının kesişimine J diyelim.

1. Sıfırdan bire kadar negatif olmayan 15.361 binary16 değeri h sıralanır. Saklanan koda geçişte komşu iki değerin tam orta noktası, kod ölçeğinde 255 × (h₀+h₁)/2, iki hücrenin ortak sınırıdır. Ortak uç, düşük biti sıfır olan FP16 değerine aittir. Tam 0,5 değeri 127,5 koda gider ve RGB8 aşamasında 128 olur. 0 ve 255 dış uçları kapalıdır.
2. Cⱼ, T’nin j kodunu verdiği bu aralığı göstersin. Her k için geçerli küme J ile üç kanalın C[T(q)+k] − q aralıklarının kesişimidir. Aynı uçta birden fazla sınır buluşursa hepsi dahil ettiğinde uç dahildir. İki uç eşitse her ikisi de kapalı olduğu durumda tek nokta kalır. Hücre numarası 0–255 dışında kalan k elenir.
3. |g| ≤ 14. T’nin toplam yuvarlama hatası en çok ½ + 255/4096 koddur. Dolayısıyla |k| ≤ 14 + 2 × (½ + 255/4096) < 16. **−15…+15** taraması tamdır. Bankada her iki uç da çıktı. g = 0 her zaman yasaldır.

`real_intervals([R,G,B])` rasyonel Q için her k’nın iki kesin kesir ucunu ve iki dahil olma bayrağını üretir. Örneğin Q = (128,5 / 143,5 / 239,5) için k = 0 hücresi (−1/4096, 239/4096] aralığıdır. Daha aşağıda uygun g yoktur. −14 talebine en yakın gerçek sayı bu açık uç yüzünden mevcut değildir.

## Sayısal tanık ve maliyet

[32.768 merkez](test_nullprobe.py) çeyrek kodlu. Orta noktalar, 0,6 kod, girişler ve aşağıdaki kayma talepleri için U = 15 × 2²⁵ ortak paydası yeterlidir. `regions` aralıkları tam sayılarla bulur. Açık uçta 1/U kod içeri gidilir. Ayrıca FP64’te ayrı ayrı hesaplanan Q + kutu sınırına göre dışarı taşan uçta aynı daraltma yapılır. Bu ikinci denetim 17.037 merkezde en az bir kutu ucunu etkiledi. Matematiksel aralıklar daraltmadan önce sayıldı.

İzdüşüm, U ızgarasındaki en yakın izinli g’yi seçer. Eşitlikte daha düşük g kazanır. Her kanalın tam sayı toplamı bir defada 255U’ya bölünür ve gerçek FP16 → RGB8 dönüşümüyle sınanır. Q/255 ve g/255’i önce ayrı ayrı yuvarlayıp toplamak farklı sonuç verebilir. Her örnekte kapalı aralıklar üzerindeki en küçük uzaklık ile gerçekten kullanılan uzaklık arasındaki fark en çok 1/U, yaklaşık 1,99 × 10⁻⁹ koddur. X = P = Q için g sıfıra zorlanır. Bankada bu özdeşlikte bir merkez bulunmadığından gri ve renkli 2.042 yapay merkez ayrıca sınandı.

| Geometrik ölçü | Sonuç |
| --- | ---: |
| Boş olmayan k aralığı | 730.945 |
| Tam sayı g içeren aralık | 519.585 |
| Yasal tam sayı g denemesi | 765.836 |
| T(Q) renk farkını koruyan tam sayı g | 519.597 |
| Sıfır dışında uygun tam sayı g bulunmayan merkez | 229 |
| Kanal başına ayrı kaymalarla izinli ortak k | 764.038 |
| Bunlardan ortak gerçek g ile erişilemeyen | 33.093 |
| Erişilemeyen en az bir k bulunan merkez | 5.666 |

Aynı k aralığı birden fazla tam sayı içerebilir. Komşu k aralıkları birbirine değebilir. Tablodaki sayılar bağlantılı bileşen sayıları değildir. İzinli aralıkların toplam uzunluğu merkez başına ortalama 10,8931 kod, ortalama kutu genişliği 22,7230 kod. Merkez başına uzunluk oranlarının ortalaması %48,10.

Bir modele bağlı kalmamak için iki ayrı talep tanımladık. İlkinde g₀ = Σ(Q−P)/6, ikinci geçişteki ortalama kanal artışının yarısı. İkincisinde her merkez için −14 ile +14 arasında çeyrek kod aralıkla 113 talep. Dört işlem de kutuyu koruyor.

- **Doğrudan** talep yalnız ortak kutuya sınırlanır.
- **Yuvarlak** önce en yakın tam sayı g seçilir, eşitlikte çift tercih edilir ve geçerli tam sayı kutusuna sınırlanır.
- **Korumalı tam** ve **korumalı gerçek** T(Q) farklarını tam koruyan en yakın tam sayı veya 1/U ızgara noktasıdır.

Aşağıdaki ek RMS, doğrudan sınırlı kaymayla farkı, toplam RMS ise ilk g₀ isteğiyle farkı verir. RGB RMS doğrudan işlemden sonraki kodların değişimidir. Renk değişimi sütunu, iki renk farkından en az birinin T(Q)’dan ayrıldığı merkezleri sayar. Bu ölçü doygunluk yönünü belirtmez.

| Talep | İşlem | Renk değişimi | Ek RMS | Toplam RMS | RGB RMS | Sıfıra inen sıfır dışı kayma |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Σ(Q−P)/6 | Doğrudan | 16.779 | 0 | 1,4127 | 0 | 0 |
| Σ(Q−P)/6 | Yuvarlak | 7.200 | 0,3266 | 1,5447 | 0,5088 | 8.078 |
| Σ(Q−P)/6 | Korumalı tam | 0 | 1,5872 | 2,3545 | 1,6320 | 10.251 |
| Σ(Q−P)/6 | Korumalı gerçek | 0 | 0,5972 | 1,5945 | 0,7384 | 0 |
| 3.702.784 istek | Doğrudan | 2.039.270 | 0 | 2,3858 | 0 | 0 |
| 3.702.784 istek | Yuvarlak | 1.180.374 | 0,3690 | 2,5685 | 0,5245 | 163.580 |
| 3.702.784 istek | Korumalı tam | 0 | 2,2747 | 3,5760 | 2,3097 | 332.535 |
| 3.702.784 istek | Korumalı gerçek | 0 | 0,8698 | 2,6309 | 0,9755 | 0 |

Sıfır dışı bir gerçek kayma saklamada sıfır k verebilir. Örneğin 25.852 numaralı merkezde −14 isteğine −0,0002441386 kod uygulanabiliyor. Doğrudan çıktı (114 / 129 / 225), korumalı çıktı (128 / 144 / 240). Merkez indisleri sıfırdan başlar.

## Bir Q kanalı bir kod oynadığında

X ve P sabit kalır. Her merkezde R, G ve B için önce −1, sonra +1 hareketi uygulanır. İki uçta da Σ(Q−P)/6 yeniden hesaplanır. Renk adımı R−G ve B−G değişimlerinin büyük mutlak değeri, RGB adımı üç kanal değişiminin büyük mutlak değeridir. Bir adreste birkaç kanal eşiği geçse de olay bir kez sayılır. V3 yalnız sabit kalan alt kümeyi seçer. Tüm olaylar ve alt kümeler [kayıtta](evidence/integerlock.json) ayrıdır.

| İşlem | 196.608 adreste renk >1 | RGB >1 | En yüksek RGB | V3 renk sabit 2.424 adreste renk >1 | V3 RGB sabit 2.302 adreste RGB >1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Doğrudan | 25.616 | 30.855 | 3 | 310 | 344 |
| Yuvarlak | 9.011 | 35.560 | 3 | 224 | 416 |
| Korumalı tam | 7.431 | 32.888 | 16 | 40 | 701 |
| Korumalı gerçek | 7.431 | 34.678 | 15 | 40 | 403 |
| Yalnız T(Q) | 7.431 | 7.431 | 2 | 40 | 34 |

Korumalı iki seçim de her uçta T(Q)’nun iki farkını aynen tutuyor. Bu yüzden farkların adımı da T(Q)’nun adımına her adreste eşittir. V3 renk sabitken doğrudan işlemin 310 olayından 305’i gider, 5’i kalır, 35 yeni olay doğar. 9.478 numaralı merkezde Q’nun kırmızısı 4,5’ten 3,5’e inerken saklanan T(Q) kırmızısı 5’ten 3’e iner. Başka bir izinli g seçilse de iki kodluk renk adımı zorunludur.

**En yakın parlaklık seçimi süreksizdir.** 12.776 numaralı merkezde Q = (100 / 63,5 / 98,5) iken mavi 97,5’e iner. Seçilen g 13,97742’den 0,02380’e düşer. Doğrudan RGB (111 / 75 / 110) → (111 / 74 / 108), korumalı RGB (114 / 78 / 112) → (100 / 64 / 97). Bu örnek en yakın g kuralına aittir. g = 0 seçeneği her zaman vardır.

Tüm yönlerde doğrudan işleme göre 26.831 yeni RGB olayı doğdu, 23.008 olay gitti. Yeni RGB olaylarından hiçbiri giderilen bir renk olayının adresiyle çakışmadı. V3’ün üç RGB kanalı sabit olduğunda 325 yeni RGB olayı, 266 giderilen ve 78 kalan olay var. Sayılar oyun içi görülme sıklığı değildir.

## Önceki tanılardan ayrım

[Cell](CELL.md) sürekli y renginden iki tamsayı fark ister. Hedefe ulaşmak için üç kanalı ayrı ayrı taşıyabilir. Burada yalnız T(Q) farkları istenir ve üç kanalı aynı gerçek g taşır. [Qsteps](QSTEPS.md) çeyrek kod ızgarasında farklı renk hedeflerinin tek kod adımlarını inceler. Burada T(Q)’daki adımı zorunlu kılan eşitliği kullanıp hangi g değerlerinin bunu sağladığını ve parlaklık bedelini ölçüyoruz. Gerçek sürücünün FP16 dönüşümü veya FP32 toplaması bu hesapla doğrulanmış olmaz.

## Tekrarlama

[Denetleyici](test_integerlock.py) tüm 15.360 komşu FP16 orta noktasını, açık ve kapalı uçları, rasyonel çözümü, özdeşliği, en yakın aralık aramasını ve kayıt sayılarını sınar. NumPy ile `odak` dizininde çalışır.

```sh
source /workspace/scratch/env.sh
taskset -c 1 python3 -B -m unittest -v test_integerlock
taskset -c 1 python3 -B integerlock.py
```

İkinci komut tüm ölçümleri yeniden üretip kayıtla karşılaştırır. Yeni bir kopyada kanıt oluşturmak için `--write` kullanılır. Tüm aralıklar `regions` ile yeniden üretilir. Kayıt dosyası her aralığı tekrar yazmak yerine sınırların, dahil olma bayraklarının ve geçerlilik matrisinin ortak SHA-256 özetini içerir.
