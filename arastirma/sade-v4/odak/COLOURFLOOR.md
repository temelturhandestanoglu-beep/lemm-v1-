# 19. seri öncesi · Aynı giriş renginde çıkış ne kadar değişmeli?

**Aynı X renginde her örneğe aynı renk farkını vermek, eğitimdeki N1 ve toplam etki koşullarını birlikte sağlayamıyor.** Üç kanala eklenen ortak değer her piksel ve stil için serbest bırakılsa bile toplam etki en çok 13,99604 kod. Alt sınır 14,03. Daha sıkı N1 koşulunda ulaşılabilecek en büyük etki 13,91218’e düşüyor.

Aynı renkteki farklı konumlara ayrı renk düzeltmeleri tanıyınca koşullar matematiksel olarak sağlanabiliyor. Ancak her konumda üç stil de aynı renk düzeltmesini kullanırsa N3 hatası en az 4,81380 kod. İkinci geçiş Q’nun stiller arasında taşıdığı renk bilgisini ortak bir katsayıyla kullanmak bu sınırı 2,84841’e indiriyor. Bunlar **yalnız eğitim örnekleri üzerindeki teorik sınırlar**. Çözümde NVIDIA hedefleri de kullanılıyor.

## Tekil renk öngörüsü neden tutmadı?

İlk öngörü, X renklerinin çoğunun tekil olması nedeniyle aynı X’e aynı renk farkını verme şartının zayıf kalacağıydı. [Girdi denetimi](calibration.py) ve [sayım](evidence/colourfloor.json) bu öngörüyü çürüttü. Standard, Natural ve Cinematic için faz sıfırdaki 32’şer bölgenin X değerleri konum konum aynı. Her bölge 108 × 108 piksel. Üç stilin 1.119.744 gözlemi yalnız 373.248 farklı konuma karşılık geliyor.

| Gruplama | Grup sayısı | Bir kez görülen | En büyük grup |
| --- | ---: | ---: | ---: |
| Tek stilde RGB8 değeri | 25.951 | 10.643 | 5.096 |
| Üç stilde birlikte RGB8 değeri | 25.951 | 0 | 15.288 |
| Üç stilde birlikte konum | 373.248 | 0 | 3 |

Birleşik sayımdaki sıfır, üç kez kullanılan aynı girişin doğal sonucu. Stilleri tek kopyaya indirince bile yalnız 10.643 pikselin rengi benzersiz. Bu, 373.248 konumun %2,85’i. Her RGB kanalı eşit ağırlıkta olduğundan sık tekrarlanan renkler sonucu daha çok etkiliyor. Konumla gruplama, aynı X renginin farklı yerlerde bulunmasından doğan kısıtı kaldırıyor ve yalnız aynı konumun üç stilini bağlıyor.

## Ölçülen koşullar

X giriş, P ve Q sırasıyla birinci ve ikinci ara görüntü, N1 ve N3 NVIDIA karşılaştırmaları, Y varsayımsal son görüntü. Amaç RMS(Y−N3) değerini en aza indirmek. Tüm uzaklıklar üç stilin 96 bölgesi birlikte alınarak 8 bit kod cinsinden hesaplandı.

- N1 hatası RMS(Y−N1) en çok 7,46 veya sıkı deneyde 7,38.
- Toplam etki RMS(Y−X) en az 14,03.
- Üçüncü aşama etkisi RMS(Y−Q) en az 1,94.

Burada renk bileşeni, RGB vektöründen o pikselin üç kanal ortalamasının çıkarılmasıyla elde ediliyor. Her örnekte ortak kanal kayması serbest. Geriye kalan renk bileşeni için tek kural var. Bir grubun içinde Y−X’in renk bileşeni, gruba özgü bir sabit ile Q−X’in renk bileşeninin α katının toplamı olmalı. α bütün renklerde, konumlarda ve stillerde aynı.

- **α = 0** iken her grupta renk düzeltmesi sabit.
- **α = 1** iken her grupta Y−Q’nun renk bileşeni sabit. Q’daki grup içi renk farkları çıkışa aynen taşınıyor.
- **Serbest α** için tek katsayı gerçek sayılar üzerinde eniyileniyor. **Sınırsız RGB** kontrolünde grup içindeki renkler de bağımsız.

P ayrı bir renk girdisi olarak kullanılmıyor. Serbest ortak kanal kayması P’den, Q’dan veya başka bir kaynaktan elde edilebilecek herhangi bir ortak kaymayı zaten kapsıyor. RGB kanallarının sonradan ayrı ayrı kırpılması renk bileşenini değiştirebilir. Bu sınırlara dayanarak yorum yapmak için kuralın son Y üzerinde korunması gerekir.

## N3 hatasının alt sınırı

Sütun başlığındaki sayı N1 üst sınırı. Her hücredeki değer, belirtilen renk kuralı altında bütün koşulları birlikte sağlayan en küçük N3 hatası.

| Q katsayısı α | X rengi · 7,46 | X rengi · 7,38 | Konum · 7,46 | Konum · 7,38 |
| --- | ---: | ---: | ---: | ---: |
| 0 | Olanaksız | Olanaksız | 4,81380 | 5,16885 |
| 0,25 | 4,82252 | 5,28478 | 3,99867 | 4,25220 |
| 0,50 | 3,81484 | 4,08995 | 3,40316 | 3,61402 |
| 0,75 | 3,19814 | 3,41233 | 3,01267 | 3,20086 |
| 1 | 2,94052 | 3,12224 | 2,85139 | 3,02566 |
| 1,25 | 3,05633 | 3,21971 | 2,93619 | 3,10218 |
| 1,50 | 3,50643 | 3,66907 | 3,25132 | 3,41704 |
| Serbest α | 2,93411 | 3,11078 | 2,84841 | 3,02082 |
| Sınırsız RGB | 2,62537 | 2,79637 | 2,62537 | 2,79637 |

| Gruplama | N1 üst sınırı | En iyi α | α = 1’e göre N3 azalması | RMS(Y−Q) |
| --- | ---: | ---: | ---: | ---: |
| X rengi | 7,46 | 1,04601 | 0,00641 | 2,48369 |
| X rengi | 7,38 | 1,06060 | 0,01147 | 2,41555 |
| Konum | 7,46 | 1,03865 | 0,00298 | 2,55095 |
| Konum | 7,38 | 1,04878 | 0,00485 | 2,48637 |

**Q’nun renk farklarını taşımak belirleyici.** Konum ve 7,46 koşulunda α’yı 0’dan 1’e getirmek alt sınırı 1,96240 kod düşürüyor. Katsayıyı 1’den en iyi değere taşımak yalnız 0,00298 kod daha kazandırıyor. Bu sayıların gerçek bir adayın hatasında aynı azalmayı sağlayacağı söylenemez. Örneğin 1,04601 yalnız Q−X’in grup içi renk bileşenini çarpıyor.

## Hesap ve bağımsız kontroller

[Hesap](colourfloor.py) dört vektörü N3−X, N1−X, 0, Q−X sırasıyla ele alıyor. Her vektörün her pikseldeki ortak kayması ve her gruptaki ortalama renk bileşeni korunuyor. Bunların toplamı A, geriye kalan grup içi renk farkı E olsun. İki parça dik. A ve E’nin kanal başına ortalama iç çarpım matrisleri kayıttaki H ve R. H + R, [stil matrislerinde](evidence/stylebound.json) başlangıç noktası Q’dan X’e taşındığında elde edilen matrisle eşleşiyor.

α sabitken her hedef j için kalan zorunlu hata karesi `cⱼ = RMS(Eⱼ − α E_Q)²`. Her koşulun karesinden kendi cⱼ değeri çıkarılıyor. Örneğin X rengine göre gruplamada α = 0 iken N1 üst sınırı L altında üçgen eşitsizliği şu üst sınırı veriyor.

```text
RMS(Y−X) ≤ √47,2684342052 + √(L² − 4,9453375736)
```

Bu değer iki L için de 14,03’ün altında. Dolayısıyla X rengi için α = 0 satırındaki olanaksızlık, eniyileme yordamının bir çözüm bulamamasından bağımsız.

α serbestken Q’nun kalan renk vektörü E_Q, izin verilen uzaya tek yön olarak ekleniyor. Bulunan α sabitlenerek hesap tekrarlanıyor. [Küre kesişimleri ve ikil alt sınır](frontier.py) kullanılarak olurlu her noktada N3 karesinin alt sınırı ile elde edilen hata karesi karşılaştırılıyor. 34 olurlu çözümün tümünde N1 ve X eşiklerine sayısal duyarlık içinde ulaşılıyor. Q uzaklığı 1,94’ün üstünde kalıyor. Q koşulunun bu çözümlerde etkin olmaması, Q’nun renk bilgisinin önemsiz olduğu anlamına gelmiyor.

Bağımsız sağlamada özgün eğitim pikselleri üzerinde renk düzlemini (1, −1, 0)/√2 ve (1, 1, −2)/√6 yönlerine ayırdık. Bu iki yönde grup ortalamasını çıkardık. Tek stil sayımında X’in ilk kopyasındaki farklı RGB8 üçlülerini saydık. H ve R ile kayıt arasındaki en büyük mutlak fark 1,5 × 10⁻¹⁴ kod² altında kaldı. Kayıttaki dört katsayıyla A sütunlarını birleştirip α E_Q ekleyerek Y−X’i doğrudan yeniden kurduk. Sınırsız kontrolde katsayıları tam vektörlere uyguladık. Doğrudan N3 karesi ile ikil alt sınır arasındaki en büyük mutlak fark 1,5 × 10⁻¹² kod² altında. Sınırsız kontrol iki gruplamada aynı sonucu veriyor. 7,46 satırı ayrıca [önceki serbest uzay hesabıyla](ORACLEBOUND.md) örtüşüyor.

## Yorum sınırları

- **Olurluluk gerçek görüntü garantisi vermiyor.** N1 üst sınırı 7,46 iken konuma göre α = 0 çözümünde 3.359.232 kanalın 82.767’si sıfırın altında, 7’si 255’in üstünde. Kırpma hem kısıtları hem grup içi renk kuralını bozabilir.
- **Konum bilgisi iyimserlik yaratıyor.** Her konuma özgü renk düzeltmesi, sahneyi ezberlemeye izin veriyor. Tek sahnenin üç stilindeki aynı X kırpmaları, üç bağımsız sahne sağlamıyor. RGB8 JPEG sıkıştırması ve nicemleme, tekrar sayılarını ve grup içi farkları etkileyebilir.
- **Bu tanı birleşik eğitim sınırlarını kullanıyor.** [Stil başına koşullar](STYLEBOUND.md), tekil bölge gerilemeleri, ayrılan 288 bölge, zamansal geçmiş ve gerçek donanım ölçülmedi. V3 değerleri çözümde kullanılmadı. Verilen α değerleri eğitim hedefleriyle hesaplandığından uygulama katsayısı olarak doğrulanmadı.

## Kaydı değiştirmeden tekrarlama

Odak dizininde ilk iki Python komutu [dört birim testini](test_colourfloor.py) ve [arşiv denetimini](evidence/colourfloor.json) çalıştırır. Son komut eğitim kırpmalarından hesabı bellekte tekrarlayıp kaydın tümüyle karşılaştırır.

```sh
source /workspace/scratch/env.sh
taskset -c 0 python3 -B -m unittest test_colourfloor
taskset -c 0 python3 -B colourfloor.py
taskset -c 0 python3 -B - <<'PY'
from pathlib import Path
import colourfloor as cf
doc = cf.run(Path("/workspace/scratch/data"))
cf.verify(doc)
assert doc == cf.read("colourfloor")
PY
```
