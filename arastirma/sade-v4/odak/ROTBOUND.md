# 20. seri öncesi · Q’ya göre renk farkı küçülmezse

**Her pikselde (R−G, B−G) vektörünün uzunluğunu en az Q’daki kadar tutmak, üç birleşik eğitim koşuluyla matematiksel olarak bağdaşıyor.** N1 üst sınırı 7,46 iken en küçük N3 hatası yaklaşık 2,941874 kod, üst sınır 7,38’e indiğinde yaklaşık 3,143123 kod. Bu sonuçlar tek sahnenin 96 eğitim bölgesi için, RGB kanal aralıkları serbest bırakılarak hesaplandı.

| N1 sınırı | N3 alt sınırı | N3 üst sınırı | Tanıkta RMS(Y−Q) | Kare hata aralığı, kod² |
| ---: | ---: | ---: | ---: | ---: |
| 7,46 | 2,94187413947 | 2,94187413990 | 2,788319 | 2,506 × 10⁻⁹ altında |
| 7,38 | 3,14312304536 | 3,14312304590 | 2,757500 | 3,360 × 10⁻⁹ altında |

Alt sınır her uygun çıkış için geçerli. Üst sınır bütün matematiksel koşulları sağlayan örnek bir çıkıştan, yani tanıktan geliyor. İki RMS sınırı dışarı doğru yuvarlandı.

## Sonucun kapsamı

X giriş, Q ikinci ara görüntü, N1 ve N3 NVIDIA karşılaştırmaları. [Girdi okuyucusu](calibration.py) yalnız faz sıfırın 32’şer Standard, Natural ve Cinematic bölgesini okuyor. Her bölge 108 × 108 piksel. Toplam 1.119.744 piksel gözlemi ve 3.359.232 kanal var. Seviye 3,00. Piksel değerleri 8 bit kod biriminde, Y sürekli değerli.

[Önceki renk kaybı ölçümüyle](chromaloss.py) aynı vektör kullanıldı. Her piksel için şu eşitsizlik zorunlu.

```text
(R_Y − G_Y)² + (B_Y − G_Y)² ≥ (R_Q − G_Q)² + (B_Q − G_Q)²
```

Yön değişebilir, vektör uzayabilir. Uzunluğun tam olarak sabit kaldığı saf döndürme daha dar bir sınıftır. Buradaki alt sınır o sınıfa da uygulanır. Üst sınır ve tanığın olurluluğu yalnız uzunluğun azalmadığı daha geniş sınıfa aittir. Bu ölçü renk tonunu, algısal doygunluğu veya her kanal farkını ayrı ayrı korumayı garanti etmez. Norm artışı, N3’e yaklaşma anlamına da gelmez.

Amaç RMS(Y−N3) değerini en aza indirmek. [Chromagate](chromagate.py) ile aynı üç sınır kullanıldı. Bütün stiller birlikte alındığında RMS(Y−N1) ≤ L, RMS(Y−X) ≥ 14,03 ve RMS(Y−Q) ≥ 1,94. Her örneğin Y değeri ayrı seçilebiliyor. X, P ve Q’dan öğrenilebilir bir fonksiyon şartı yok. N1 ve N3 doğrudan hesapta kullanılıyor.

**Gerçek RGB kutusu bu gevşetmenin dışında.** İlk tanıkta 59.323 kanal sıfırın altında, 6 kanal 255’in üzerinde. İkinci tanıkta bu sayılar 60.744 ve 7. Kanal sınırlarını geri eklemek en küçük hatayı düşüremez. Ancak tanığı kırpmak hem renk normu koşulunu hem de birleşik koşulları bozabilir. Bu yüzden sonuçlar, geçerli aralıktaki bir uygulamanın aynı hata değerlerine erişebileceğini göstermiyor.

## Önceki eğitim hesaplarıyla karşılaştırma

[Sparsegrey](evidence/sparsegrey.json) ve [Chromagate](evidence/chromagate.json) içindeki sabit katsayıları aynı eğitim piksellerinde, [RGB sınırlamasından](rgbprojection.py) sonra yeniden ölçtük. Sütunlardaki kayıp, Q’ya göre renk farkı uzunluğu 10⁻⁹ koddan fazla azalan piksel sayısı. Sınır hesabında bu tolerans yok. Her pikselin eşitsizliği tamsayılarla kontrol edildi.

| Yöntem | 7,46 · N3 | 7,46 · kayıp | 7,38 · N3 | 7,38 · kayıp |
| --- | ---: | ---: | ---: | ---: |
| Serbest piksel tanığı | 2,94187 | 0 | 3,14312 | 0 |
| Sparsegrey 8, serbest α | 3,89233 | 657.497 | 4,02178 | 657.279 |
| Sparsegrey 16, serbest α | 3,83302 | 657.580 | 4,01237 | 656.650 |
| Sparsegrey 24, serbest α | 3,83081 | 657.484 | 4,01278 | 656.602 |
| Chromagate, α = 1 | 3,82475 | 1.077.879 | 4,00737 | 1.077.868 |
| Chromagate, serbest α | 3,82826 | 875.445 | 4,00719 | 831.249 |

Karşılaştırmada önceki eğitim kayıtlarının başarılı son denemeleri kullanıldı. Sparsegrey’nin α = 1 denemeleri üç koşulu birlikte sağlayamadı. Tablodaki on eski çözümün tümünde renk uzunluğu küçülen pikseller var. Bu yöntemler daha sıkı piksel kuralı için uygun örnek oluşturmuyor. Tanıkla aradaki fark, bir yön düzeltmesinden beklenebilecek gerçek kazancı ölçmüyor. Tanığın eğitim hedeflerine doğrudan erişimi ve serbest kanal aralığı da bu farkta etkili.

## Alt sınır nasıl doğrulandı?

X ve Q için en az uzaklık koşulları kürelerin dışını, renk koşulu bir çemberin dışını gerektiriyor. Problem konveks değil. [Denetim](rotbound.py) yerel bir çözümle yetinmeden her uygun görüntü için geçerli ikil alt sınırı kuruyor.

Her RGB vektörü için üç koordinatı şöyle seçelim.

```text
a = R + G + B
b = R − B
h = R − 2G + B
```

Kanal farkı normunun karesi (b² + h²)/2. Bir hedefe göre koordinat farkları Δa, Δb, Δh ise kanal başına ortalama kare hata (2Δa² + 3Δb² + Δh²)/18. Dolayısıyla izin verilen b ve h değerleri çemberin üzerinde veya dışında. Hata hesabında b yönünün ağırlığı h yönünün üç katı.

Her T hedefi için f_T = RMS(Y−T)². Negatif olmayan λ₁, λₓ, λq ile şu fonksiyonu tanımlayalım.

```text
D = f_N3 + λ₁(f_N1 − L²) − λₓ(f_X − 14,03²) − λq(f_Q − 1,94²)
k = 1 + λ₁ − λₓ − λq
p = N3 + λ₁ N1 − λₓ X − λq Q
```

Burada p hedeflerin a, b, h koordinatlarında hesaplanıyor. Uygun çıkışlarda D ≤ f_N3. Her pikselde r² = b_Q² + h_Q² olsun. Her piksel için k μ (r² − b² − h²) terimini hesaplayalım. Bu terimlerin toplamını 18 × piksel sayısına bölerek D’ye ekleyelim. k > 0 ve 0 ≤ μ ≤ 1 için bu işlem de geçerli alt sınır veriyor. Yeni fonksiyonun piksel başına ikinci derece katsayıları 2k, k(3−μ) ve k(1−μ).

Kare tamamlama, her pikselin sabit hedef terimlerine ek olarak aşağıdaki en küçük değeri veriyor. Bu ifade de 18 × piksel sayısına bölünmeden önceki ölçekte.

```text
k μ r² − 2 p_a²/k − 9 p_b²/[k(3−μ)] − p_h²/[k(1−μ)]
```

μ = 1 yalnız p_h = 0 durumunda kullanıldı. Bu durumda son terim sıfır. Diğer durumlarda en küçük noktada a = p_a/k, b = 3p_b/[k(3−μ)], h = p_h/[k(1−μ)]. μ = 0 iken p/k noktasının renk normu zaten yeterliyse bu nokta değiştirilmeden kullanılıyor. Aksi halde b² + h² = r² olacak çarpan aranıyor. μ = 1 ve p_h = 0 olduğunda h’nin iki işareti de aynı maliyeti verebilir. İşaret Q’daki h ile uyumlu seçildi.

| L | λ₁ | λₓ | λq | k | μ > 0 olan piksel | μ = 1 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 7,46 | 0,8972304260539 | 0,3546483367780 | 0 | 1,5425820892759 | 672.381 | 311 |
| 7,38 | 1,1764352380908 | 0,5022944999591 | 0 | 1,6741407381317 | 675.192 | 312 |

Son iki sütun alt sınırda kullanılan çarpanlara ait. Bir çarpanın sıfır olması tanıktaki norm eşitsizliğinin kesinlikle gevşek olduğunu göstermez. Q uzaklığı ise iki tanıkta da 1,94’ün belirgin biçimde üzerinde kaldı.

## Kesirli tanık ve denetim

Kayan nokta hesabı λ₁ ve λₓ için uygun değerler arıyor. Aramada N1 ve X koşullarının içine yaklaşık 2 × 10⁻⁹ kod² pay bırakıldı. Son kanıt özgün eşiklerle yapıldı. Ortak çarpanların paydası 10¹³, piksel çarpanlarının ve tanık koordinatlarının paydası 10¹². Alt sınır formülündeki dört terimin her biri, 10¹³ ile çarpıldıktan sonra aşağı yuvarlandı. Sıfır paydalı özel durum ayrıca sınandı. Bu yönlü yuvarlama alt sınırı koruyor.

Tanığın b ve h koordinatları dışa doğru yuvarlandı. Tüm gözlemlerde b² + h² ≥ r² eşitsizliği tam sayı çarpımlarıyla, üç birleşik kısıt ise kesirlerle doğrulandı. [Sonuç kaydı](evidence/rotbound.json) payları, her stil için tam toplamları, piksel dizilerinin SHA-256 özetlerini ve ilgili kaynak özetlerini içeriyor. Elde edilen aralıklar dar olduğu için arama yordamının küresel en iyi çarpanları bulduğunu varsaymak gerekmiyor.

Stil ayrımı hâlâ önemli. Örneğin 7,46 tanığında Natural’ın N1 hatası 7,93062 kod, Standard’ın X uzaklığı 13,96582 kod. Birleşik koşullardan tek tek stillerin veya bölgelerin de korunduğu çıkarılamaz. Ayrılan 288 bölge, hareketli geçmiş, depolama duyarlığı ve GPU uygulaması bu çalışmaya dahil edilmedi.

## Tekrarlama

Odak dizininde ilk iki Python komutu [birim testlerini](test_rotbound.py) ve kayıtlı toplamların denetimini çalıştırıyor. `--check` seçeneği kaydı değiştirmeden katsayıları ve her pikseldeki tanığı yeniden denetliyor. Son komut çarpanları yeniden arayıp kaydı üretiyor.

```sh
source /workspace/scratch/env.sh
DATA=/workspace/scratch/data
taskset -c 0 python3 -B test_rotbound.py
taskset -c 0 python3 -B rotbound.py
taskset -c 0 python3 -B rotbound.py --check "$DATA"
taskset -c 0 python3 -B rotbound.py "$DATA"
```
