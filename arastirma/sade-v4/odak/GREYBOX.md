# 19. seri · RGB sınırları içinde yalnız parlaklığı değiştirmek

**Q’nun üç kanalına aynı değeri ekleyerek 96 eğitim bölgesinin birleşik koşulları sağlanabiliyor.** Her piksele bağımsız kayma tanındığında N3 hatasının ulaşabileceği en düşük değer, N1 üst sınırı 7,46 için yaklaşık **3,436545 kod**. Üst sınırı 7,38’e indirmek en düşük N3 hatasını yaklaşık **3,790677 koda** çıkarıyor.

Bu hesapta her pikselin en iyi kayması o pikseldeki NVIDIA hedefleri kullanılarak belirlendi. Eğitim görüntülerini ezberleyebilen bu ideal çözüm, aynı renk kuralına uyan bir kestiricinin bu veride inebileceği sınırı gösteriyor. Gerçek zamanlı bir yöntemin bu değere yaklaşabileceği henüz bilinmiyor.

| N1 üst sınırı | N3 alt sınırı | N3 üst sınırı | Uygun örneğin Q uzaklığı | Alt ve üst kare hata farkı |
| ---: | ---: | ---: | ---: | ---: |
| 7,46 | 3,43654513422 | 3,43654513425 | 2,691917 | 1,2801 × 10⁻¹⁰ |
| 7,38 | 3,79067702359 | 3,79067702363 | 2,751856 | 2,1281 × 10⁻¹⁰ |

Alt ve üst RMS sınırları dışarı doğru yuvarlandı. Son sütun kod² biriminde, yukarı yuvarlanmış fark. İki deneyde de N1 ve X kısıtları sayısal olarak sınırda, Q uzaklığı ise 1,94 koddan büyük.

## Soru ve veri

Seviye 3,00. [Faz sıfırdaki](calibration.py) Standard, Natural ve Cinematic stillerinde 32’şer bölge, her bölgede 108 × 108 piksel var. Toplam 1.119.744 örnek ve 3.359.232 kanal. Üç stil aynı sahneyi kullanıyor. X giriş, Q ikinci ara görüntü, N1 ve N3 NVIDIA karşılaştırma görüntüleri. Ölçüm birimi 8 bit kod. Çıkışlar sürekli değerli.

Her pikselde `Y = Q + g · (1,1,1)`. Böylece R−G ve B−G aynen korunuyor. Bu, [tek Q katsayısı deneyinde](ANCHORBOUND.md) α = 1 ve X’e bağlı renk terimi F = 0 koşulu. Burada ortak kayma g, 22 ortak yönden bağımsız olarak piksel başına seçilebiliyor. [Renk gruplama deneyindeki](COLOURFLOOR.md) α = 1 ise ayrıca her X rengine ayrı bir renk düzeltmesi tanıyordu.

Her kanalın izin verdiği aralığı [mevcut sınırlayıcı](rgbprojection.py) belirliyor. Q’nun bir kanal değeri q için koda çevrilmiş sınırlar

```text
a = min(14, q, 255−q)
lo = −min(a, max(q−0,6, 0))
hi =  min(a, max(255−q−0,6, 0))
```

oluyor. Ortak g, üç kanalın kesişiminde kalmalı. Alt uç en büyük lo, üst uç en küçük hi. Bu aralık her zaman sıfırı içeriyor.

| N1 üst sınırı | Yalnız sıfır | Alt uçta | Üst uçta | İçeride |
| ---: | ---: | ---: | ---: | ---: |
| 7,46 | 81.362 | 61.824 | 36.134 | 940.424 |
| 7,38 | 81.362 | 70.490 | 44.063 | 923.829 |

Sütunlar birbirini dışlıyor. Örneğin Q’nun yalnız bir kanalı bile siyah veya beyaz sınırındaysa o kanal g = 0 gerektiriyor. Diğer iki kanal da değişmeden kalıyor.

## Alt sınır ve uygun çözüm

Her hedef T için `f_T(g) = RMS(Y−T)²`. Koşullar `f_N1 ≤ L²`, `f_X ≥ 14,03²` ve `f_Q ≥ 1,94²`. Amaç `f_N3` değerini en aza indirmek. X ve Q koşulları kürelerin dışında kalmayı gerektirdiğinden sorun genel olarak konveks değil. Bu nedenle yalnız yerel bir eniyilemenin yakınsamış olması yeterli olmaz.

Negatif olmayan λ₁, λₓ, λq için

```text
D(g) = f_N3(g) + λ₁(f_N1(g)−L²)
               − λₓ(f_X(g)−14,03²) − λq(f_Q(g)−1,94²)
```

yazılır. Uygun bir g için eklenen üç terim de sıfır veya negatif. Dolayısıyla kutuda D’nin en küçük değeri, her uygun çıkışın N3 hata karesi için alt sınırdır.

Her pikselde u_T, T−Q’nun üç kanalının aritmetik ortalaması olsun. Kare teriminin katsayısı `k = 1 + λ₁ − λₓ − λq`. **k > 0** olduğunda D, piksel başına bağımsız birer ikinci derece fonksiyona ayrılıyor. Her birinin en küçük noktası

```text
g* = kırp((u_N3 + λ₁u_N1 − λₓu_X) / k, max(lo), min(hi))
```

ile elde ediliyor. Bu g* ayrıca üç birleşik koşulu sağlıyorsa `f_N3(g*)` bir üst sınır veriyor. Alt ve üst sınır arasındaki fark doğrudan hesaplanabiliyor.

| L | λ₁ | λₓ | λq | k |
| ---: | ---: | ---: | ---: | ---: |
| 7,46 | 1,68264570810825 | 0,87885075190556 | 0 | 1,80379495620269 |
| 7,38 | 2,75223835430273 | 1,50455327209059 | 0 | 2,24768508221214 |

[Betik](greybox.py), λq = 0 ile başlayıp N1 ve X koşullarını iç taraftan yaklaşık 5 × 10⁻¹¹ kod² payla karşılayacak iki çarpanı Newton adımlarıyla arıyor. Bu küçük pay yalnız uygun bir üst sınır bulmak için kullanıldı. Son denetim ve ikil alt sınır başlangıçtaki eşikleri aynen kullanıyor. Q kısıtı ayrıca denetlendi. Her iki durumda da yeterli pay bulunduğu için λq = 0 geçerli.

## Tam aritmetikle doğrulama

Arama kayan noktayla yapıldı. Son çarpanlar yukarıdaki tam ondalık sayılar olarak alındı. B = 10¹⁴, çarpanların payları A₁, Aₓ, Aq ve K = B + A₁ − Aₓ − Aq. Her pikselde S_T, T−Q’nun üç kanal toplamıdır. Kaymanın paydası 15K, payı ise

```text
G = kırp(5(B S_N3 + A₁ S_N1 − Aₓ S_X), 3K · max(5lo), 3K · min(5hi))
```

oluyor. G ve iki sınırı tam sayı. Çarpımların 64 bit aralığına sığdığı doğrulandı. Büyük kare toplamları Python’ın sınırsız uzunlukta tamsayılarıyla hesaplandı. N piksel, d = 15K ve T’ye ait toplam kare kanal farkı H_T için

```text
f_T = ΣG² / (N d²) − 2Σ(G S_T) / (3N d) + H_T / (3N)
```

eşitliği kullanıldı. Tüm uygunluk payları ile ikil ve uygun çözümün hata kareleri kesir olarak [sayısal kayıtta](evidence/greybox.json) bulunuyor. Elde edilen kayma ayrıca gerçek `rgb.protect` işleminden geçirildi. Çıkış ile tam kesirli çözüm arasındaki en büyük kanal farkı 10⁻¹¹ kodun altında.

## Birleşik ölçümün sınırı

| N1 üst sınırı | Stil | N3 hatası | N1 hatası | X uzaklığı | Q uzaklığı |
| ---: | --- | ---: | ---: | ---: | ---: |
| 7,46 | Standard | 3,82665 | 7,27870 | 13,67086 | 2,51141 |
| 7,46 | Natural | 3,32114 | 8,06857 | 14,53411 | 3,01172 |
| 7,46 | Cinematic | 3,12352 | 6,99096 | 13,87047 | 2,52222 |
| 7,38 | Standard | 4,26221 | 7,12032 | 13,62667 | 2,52515 |
| 7,38 | Natural | 3,61649 | 7,96915 | 14,49271 | 3,01202 |
| 7,38 | Cinematic | 3,44416 | 7,01333 | 13,95700 | 2,69620 |

Birleşik koşullar sağlanırken Natural’da N1 hatası iki üst sınırı da aşıyor. Standard ve Cinematic’te toplam etki 14,03’ün altında. Bu çözümün tekil bölgeleri veya her stili ayrı ayrı koruduğu söylenemez. Ayrıca g’nin P = Q = X iken sıfır olması koşulu eklenmedi. Bu ek koşul ya da erişilebilir girişlerle sınırlı bir kestirici, olası en düşük hatayı yükseltebilir. Ayrılan 288 bölge, hareketli geçmiş, FP16 saklama ve RGB8 yuvarlama bu tanıya girmedi.

## Tekrarlama

Odak dizininde önce [birim testleri](test_greybox.py), sonra kayıtlı toplamların denetimi ve ardından özgün piksellerle tam doğrulama çalışır. `--check` seçeneği kayıtlı çarpanları kullanır ve arşivi değiştirmez. Son komut çarpanları baştan arayıp kaydı yeniden üretir.

```sh
source /workspace/scratch/env.sh
DATA=/workspace/scratch/data
taskset -c 0 python3 -B test_greybox.py
taskset -c 0 python3 -B greybox.py
taskset -c 0 python3 -B greybox.py --check "$DATA"
taskset -c 0 python3 -B greybox.py "$DATA"
```
