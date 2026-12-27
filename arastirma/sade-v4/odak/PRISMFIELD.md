# Prismfield · Ardışık üç doğrusal olmayan dönüşüm için bağımsız girdiler

Bu çalışma yalnızca [girdi üretecini](prismfield.py), [birim testlerini](test_prismfield.py) ve [özet kayıtlarını](evidence/prismfield.json) içerir. Hazır bir algılayıcı, oyun görüntüsü veya dış görüntü kaydı kullanılmaz. Sahne seçimi ve üretim aday çıktılarından bağımsızdır. Yeni verileri katsayı, eşik veya aday seçimine taşımamak için ölçüm ancak adaylar sabitlenince yapılmalı.

## Üretim düzeni

Dört aile, aile başına sekiz dönüşüm, her dönüşümde üç ışık aralığı ve iki doku var. Toplam 192 ayrı girdi, her biri 64 × 64 × 3. X tek bir sentetik görüntü. Aynı fonksiyon ve aynı parametrelerle tam olarak üç işlem yapılır.

```text
P = T(X)
Q = T(P)
R = T(Q)
```

Temiz çift P ve Q’dur. Hedef R ve gerçek üçüncü katkı R−Q. Geçişler arasında kırpma, nicemleme, parazit, konum değişimi ya da başka görüntü girişi yok. Tüm değerler [0,1] aralığında FP64. Dört dizi de salt okunur. Dönüşümün anahtarı ve R yalnız ölçüm için kullanılmalı.

`cases()` sırasıyla `(key, x, p, q, target)` döndürür. Anahtarın alanları aile, dönüşüm sıra numarası, ışık aralığı ve doku. `specs()` aynı sırada üretim bilgilerini verir. İki doku da aynı dönüşümü kullanır, başlangıç görüntülerinin rastgele akışları ayrıdır.

| Aile | Dönüşüm tohumunun tabanı | İlke |
|---|---:|---|
| hermite | 44317000 | Diğer kanalların düzeyi ve renk ayrımına bağlı uç eğimleri |
| mixed | 70948000 | Kanal karışımı, kontrast ve iki kanalın çarpımı |
| turn | 82513000 | Gri ekseni çevresinde renk dönüşü ve radyal sıkıştırma |
| spatial | 96724000 | Yatay ve dikey türev, komşu ortalaması, renkler arası bağ |

PCG64’te dönüşüm tohumu taban + i. Görüntü tohumu taban + 1000 + 16i + 2j + k. i = 0,…,7. j koyu, orta, açık için sırasıyla 0, 1, 2. k düz ve yüksek frekanslı için 0, 1. Koyu kanallar (0,012, 0,19), orta (0,13, 0,87) ve açık (0,74, 0,988) aralığından başlar. Bu adlar X’i gösterir. Düz görüntü tek uzamsal renktir. Diğer görüntüde belirgin yüksek frekanslı yatay ve dikey bileşenler, eğik renk bileşenleri ve daha yavaş değişen bir dalga bulunur.

## Dönüşümler neden sınırlı?

- **Hermite.** Her kanalın kübik eğrisi 0 ve 1 uçlarını sabit tutar. Diğer iki kanaldan gelen düzgün katsayılar m₀ ve m₁, 0,6 ile 1,4 arasında. Kendi kanal türevinin ikinci derece Bernstein katsayıları m₀, 3−m₀−m₁, m₁ pozitiftir. Bu yüzden diğer kanallar sabitken eğri artar ve uçları aşmaz.
- **Mixed.** İşaretli RGB bileşenleri, komşu iki kanalın çarpımı ve ortalamadan sapma birlikte karıştırılır. Sınırlı düzeltme x + ρx(1−x)tanh(u). 0 < ρ < 1 olduğundan sonuç x² ile 1−(1−x)² arasındadır.
- **Turn.** Kanal ortalaması çıkarılır. Gri eksenine dik vektör, yerel parlaklık ve renk gücüne bağlı açıyla döndürülür, pozitif bir doygunluk çarpanı alır. Dönen değer için z = 2y−1. Çıktı ½ + ½z/(1+Σzᵢ³²)^(1/32). Payda her |zᵢ| değerinden büyük. Tüm kanallara aynı pozitif ölçek uygulandığı için döndürülmüş renk yönü korunur. Uçlara yaklaşınca parlaklık da değişebilir.
- **Spatial.** Her çağrıda o anki tam görüntüden yansımalı sınırlarla merkezi yatay ve dikey farklar, dört komşunun ortalamasından sapma ve yönlü türevlerin çarpımı hesaplanır. Uzamsal terimler ve kanal karışımı Mixed ile aynı sınırlı düzeltmeye girer. Bir merkezdeki değişiklik komşuları etkiler. Üç uygulamanın bağımlılık yarıçapı üç pikseldir.

## Sonraki ölçüm için tanım

Aday yalnız X, P, Q ve önceden belirlenmiş durum girdilerini görür. Tam boyutlu görüntüde hesap yapılır. Ölçüm için dört taraftan dört piksel atılıp içteki 56 × 56 alan kullanılmalı. Yatay ve dikey farkların iki ucu da bu iç alanda kalmalı. Aile ve ışık aralığı, düz ve yüksek frekanslı alanlar ayrı tutulmalı. Düz görüntüde tekrarlanan aynı renk bağımsız örnekler sayılmamalı. Her sahne bir gözlem, her dönüşüm kendi altı sahnesinin ortak grubudur.

- Mutlak hata için kanal başına 255·|Y−R| ortalaması ve 255·(Y−R) karesinin ortalamasının karekökü. Y = Q ile aynı ölçüm, üçüncü katkının büyüklüğünü ve hiç değişiklik yapılmayan karşılaştırmayı verir.
- Yön için U = 255·(Y−Q), V = 255·(R−Q). Her pikselde U·V/(‖U‖‖V‖) yalnız iki norm da 10⁻⁹ kodu aşarsa tanımlı. Negatif iç çarpım, tanımlı örnek sayısı, gerçek sıfır katkı ve tahminin sıfır kaldığı etkin piksel sayısı ayrıca kaydedilmeli. Yön ve mutlak hata ayrı raporlanmalı.
- Ayrıntı için l = (0,2126, 0,7152, 0,0722) ve e = 255·l·(Y−R). Önerilen hata √((ortalama((Δₓe)²) + ortalama((Δᵧe)²))/2). Burada farkların kareleri ortalanır. Düz görüntülerde mutlak renk hatası yüksekken bile bu ölçü sıfır olabilir. Bu yüzden yüksek frekanslı grup kendi başına gösterilmeli.

Bu tanımlar bir kabul eşiği veya gerçek donanım doğrulaması oluşturmaz.

## Tekrar

Kayıt her görüntü için düşük anlamlı baytı önce gelen FP64 dizisinin C sırasındaki baytlarından SHA-256 özeti alır. Her çağrıya aynı girdilerle dönülüp tüm diziler kontrol edilebilir. NumPy veya işlemci değişince aşkın fonksiyonlarda son bitler değişebilir. 16 bitlik sabit nokta özetleri, farklı ortamların karşılaştırmasına yardımcı olmak için ayrıca saklanır. Dönüşümlerde bu yuvarlama kullanılmaz.

Kayıt Python 3.12 ve NumPy 2.3.5 ile alındı. Aynı NumPy sürümünü etkin bir Python 3.12 sanal ortamına kurup komutları bu dizinde çalıştırın. Başka Python paketi gerekmez.

```sh
python3 -m pip install 'numpy==2.3.5'
python3 -B prismfield.py
python3 -B test_prismfield.py
```

İlk üretimde `prismfield.py --write` kullanılır. Varsayılan doğrulama dosya yazmaz.
