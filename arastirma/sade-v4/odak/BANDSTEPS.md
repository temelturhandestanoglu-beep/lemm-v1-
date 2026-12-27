# Bir kodluk değişim ne zaman iki kodluk renk adımına dönüşür?

**Sector’da ilk ara görüntüye bir kod eklenince ya da çıkarılınca V3’ün renginin sabit olduğu 141.141 geçişte 5.259 yeni renk adımı oluştu.** Bunların 4.962’si ham değerlerle bir kodu aşmıyordu. Başka bir yuvarlama eşiği seçmek de kalıcı bir çözüm sağlamıyor.

## Ara görüntüleri ayrı oynatma

[Betik](bandsteps.py) 96 eğitim bölgesinin her 6 × 6 bloğundan aynı konumu alır. V3’ün sabit durum karşılaştırması için 3 × 3 komşuluk korunur. Dört Bant modeli ve iki eski V4 adayı yalnız merkezi kullanır. Ölçüm 31.104 konum ve RGB kanalı başına iki yön kullanır. Kod aralığının dışına çıkan değişimler atılır. İlk görüntü X ve geçmiş durum sabittir. P ilk geçiş, Q ikinci geçiş. P tek başına değiştiğinde iki artış zıt yönde, Q tek başına değiştiğinde yalnız ikinci artış, ikisi birlikte değiştiğinde yalnız ilk artış değişir.

FP16 ardından RGB8’de R−G veya B−G farklarından en az biri bir kodu aşarken V3’ün iki renk farkı da sabitse yeni adım sayılır. Aynı sayım ham değerde de eşiğin aşılıp aşılmadığını ayrıca izler. Kümelerin sabit V3 sayısı farklıdır. Tablodaki son iki sütun diğer sütunlarla aynı paydayı kullanmaz.

| Yöntem | P ham ortalama | P ham %99 | P yeni | P yalnız yuvarlamayla | Q yeni | P ve Q yeni |
|---|---:|---:|---:|---:|---:|---:|
| V3 | 0,248 | 0,500 | 0 | 0 | 0 | 0 |
| Ochre | 0,584 | 0,930 | 7.278 | 7.278 | 44 | 954 |
| Axial | 0,609 | 2,299 | 13.320 | 4.185 | 45 | 867 |
| Sector | 0,559 | 1,016 | 5.259 | 4.962 | 16 | 888 |
| Canal | 0,649 | 1,088 | 6.191 | 5.415 | 21 | 1.131 |
| Ellipse | 0,549 | 1,238 | 5.260 | 3.841 | 25 | 973 |
| Quartz | 0,656 | 1,278 | 7.266 | 5.079 | 21 | 1.129 |

Sabit V3 geçişleri P için 141.141 / 183.768, Q için 295 / 184.277 ve birlikte 3.524 / 182.846. P değişirken Sector’ın 4.086 adımı koyu konumlarda. [Ham kayıt](evidence/bandsteps.json). Ara görüntüleri değiştirmek fiziksel bir oyun karesini temsil etmez. Gerçek giriş gürültüsünün dağılımı burada ölçülmedi.

## Ortak yuvarlama eşiğini sürekli gezdirme

[İkinci betik](bandphase.py) P deneyinde iki görüntü ve iki yöntem için aynı u değerini kullanarak FP16 sonrasındaki z kodunu ⌊z + u⌋ ile yuvarlar. 0 ≤ u < 1. Her kanal yalnız u = 1 − kesir(z) konumunda değişebilir. On iki sınırın sıralanmasıyla elde edilen aralıkların her birinde olay sabittir. Olay görülen aralıkların uzunlukları toplanınca sayısal örnekleme yapmadan tüm eşikler için olay oranı bulunur. Standart en yakın çifte yuvarlama ile gerçekleşen olaylar ayrıca tekrarlandı ve önceki kayıtla birebir eşleşti.

| Yöntem | Standart | Eşik boyunca ortalama | Bazı eşiklerde | Bütün aralıklarda |
|---|---:|---:|---:|---:|
| Ochre | 7.278 | 7.059,05 | 83.147 | 0 |
| Axial | 13.320 | 12.821,55 | 74.262 | 336 |
| Sector | 5.259 | 5.196,98 | 76.081 | 0 |
| Canal | 6.191 | 6.292,14 | 87.103 | 0 |
| Ellipse | 5.260 | 6.296,18 | 71.079 | 0 |
| Quartz | 7.266 | 8.411,61 | 90.342 | 0 |

[İntegralde](evidence/bandphase.json) V3’ün sabit kaldığı ortalama 137.737,85 geçiş var. Eşik sabit bir tasarım seçeneği olarak eniyilenmedi. Bu sonuç bütün olası eşiklerde en az bir hata olduğuna dair bir ispat sunmaz. Örneğin olayların her birinin belirli eşiklerde yok olması, hepsinin aynı eşikte yok olacağını da göstermez. Ürün çıkışı veya testin yuvarlama kuralı değiştirilmedi.

Sonraki matematiksel hedef, P ve Q yönlerinde karşıt renklerin sonlu farkını ayrı cezalandırmak. P yönünde ∆a = −∆b olduğunda toplam katkı sabitken eğrilik sinyali iki kat oynar. Bu yüzden Q sabitken eğrilik üzerinden taşınan renk ile yalnız parlaklıkta taşınan etkiyi ayırmak gerekiyor. Etki ve ayrıntı ölçülerini korumak şart.
