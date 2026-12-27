# İki eksenli renk artışı · faz 0

**Q değişirken pozitif ortak parlaklık artışına yer açmak mümkün.** Ortak parlaklığı sabit tutma şartı koymadan, üç yöndeki ham kanal farkı değişimini bir kodla sınırlayan iki tek değişkenli eğri kullandım. Ceza ağırlığı 400 iken ayrı sentetik örneklerde Q hareketinde pozitif parlaklık adımı 2.709’dan 5.425’e çıktı. Buna rağmen ham RGB’de bir kodu aşan hareket 2.709’dan 924’e indi. Ters harekette 332’den 96’ya indi. P hareketinde 22’den 45’e yükseldi.

**Bu iyileşme saklanan RGB için korunmadı.** Q ve ters harekette saklanan RGB aşımı arttı. P hareketinde saklanan kanal farkı aşımı 7’den 448’e çıktı. Deney 3,00 düzeyinde, 96 eğitim bölgesinde ve yeni yapay girdilerde yapıldı. Ayrılan görüntü bölgeleri, hareketli sahneler ve önceki tanı bankası kullanılmadı.

## İki eğri ve sınırın kanıtı

Her RGB kanalı için u = P−X ve v = P+Q−2X alalım. İki bağımsız sürekli, parçalı doğrusal eğrinin sıfırdaki değerleri sıfır. F ve K eğimleri [0,1] aralığında, kırılma noktaları −24, −6, 0, 6 ve 24 kod. H = F(u)−K(v) olsun. Kontrolde K = 0. Ham çıktı

```
Y = Q + g·1 + H − ortalama(H)·1
```

Burada g üç kanala aynı eklenen parlaklık. X sabit, tek kanalda hareket var. Bir kodluk ileri farkları f = F(u+1)−F(u) ve k = K(v+1)−K(v) ile gösterelim. Her iki fark da [0,1] içinde. Adım bir kırılma noktasını geçse bile toplam artış geçilen aralıkların uzunluklarıyla ağırlıklandırılmış eğimlerden oluşuyor.

| Girdi adımı | Δu | Δv | ΔH | Δ(Q+H) |
|---|---:|---:|---:|---:|
| P +1 | 1 | 1 | f−k | f−k |
| Q +1 | 0 | 1 | −k | 1−k |
| P +1 ve Q −1 | 1 | 0 | f | −1+f |

Tüm satırlarda hem |ΔH| hem |Δ(Q+H)| en çok bir. Ters işaretli adım iki uç yer değiştirince aynı sonucu verir. Diğer iki kanalda H ve Q değişmiyor. Ortak terimler kanal farklarında silindiği için R−G, B−G ve R−B değişimlerinin hiçbiri ham çıktıda bir kodu aşamaz. Kesintisiz ve parçalı türevlenebilir daha genel H(u,v) için 0 ≤ Hᵤ ≤ 1 ve −1 ≤ Hᵥ ≤ 0 yerel olarak da yeterli. Her iki büyüklükte bütün küçük adımlar için aynı Lipschitz koşulu aranırsa, Q ve ters yönleri bu iki türev aralığını zorunlu kılar.

Mutlak kanal değişimi için ayrıca Δg etkili. d = ΔH ve z = ΔQ alınırsa hareketli kanal Δg+z+2d/3, öteki iki kanal Δg−d/3 değişir. Her iki büyüklüğün [−1,1] içinde olması gerekir ve yeterlidir. Örneğin Q hareketinde

```
−1−k/3 ≤ Δg ≤ 2k/3
```

Ters harekette −2f/3 ≤ Δg ≤ 1+f/3 gerekir. P hareketinde d’nin iki işareti de mümkün olduğundan iki sınır doğrudan kullanıldı. K=0 kontrolü Q hareketinde Δg≤0 gerektirir. [Önceki 16 terimli sınırın](SLOPEBOUND.md) varsayımları ve kanıtı değişmedi. Burada hem parlaklık terimlerinin kapsamı hem Q’ya renk bağımlılığı farklı.

## Eğitim

- [130 parlaklık sütununu](slopefamily.py) kullanan uzaydan 36 doğrusal bağımlılık çıkarıldı. a=P−X, b=Q−P, s=a+b ve t=b−a. s ve t’nin `plain, dark, sat, sun, bowl, edge` terimleri kanal başına yalnız X’e bağlı bir çarpanla doğrusal. Bunlar a ve b sütunlarının toplamı veya farkı. Diğer 94 sütun korundu. İlk 94 terim ve ilk altı renk eğimi için Gram değerleri önceki kayıtla denetlendi.
- Katsayı dizisi 94 parlaklık, 6 F ve 6 K eğimi sırasını izliyor. K sütunlarında işaret [tasarım matrisine](forkedaxis.py) dahil. Kontrolde K’nın altı eğimi tam sıfır. Algoritma her iki modelde bütün diğer katsayıları yeniden öğreniyor.
- Görüntüler üç stil için 32’şer adet 108 × 108 iç bölgeden geliyor. `(2i+j) mod 4 = 0`. Önceki [15 koşulun](STYLEPAIR.md) 12’si her stilde V3’e göre N1 ve N3 hatalarının düşmesi ve X ile Q uzaklıklarının artması. Diğer üçü birleşik N1 ≤ 7,46, X ≥ 14,03 ve Q ≥ 1,94. V3 yalnız eşikleri belirler.
- Tohum 2391467, 1.024 yapay merkez, her yönde üç kanalda birer adım. Her harekette iki ayrı RGB farkı eşit ağırlıklı. SLSQP, 15 karesel kısıt artığının son işlem payı eklenmiş üst sınırı ile α·ortalama(maks(0,|ΔY|−1)²) toplamını küçültür. İlk paylar [slope/12](evidence/boughfit.json) eğitiminden. α sırası 0, 4, 40 ve 400. Her eğri düzeni sıfırdan başlar, bir düzeyin son çözümü sonraki düzeyin başlangıcı olur.
- 1/8192’ye yuvarlanan katsayılarla ham, RGB kutusu, güvenlik sınırlı kutu, iki FP16 ve iki RGB8 aşamasında 105 kontrol yapıldı. α=400’de iki düzen de ilk denemede bir veya daha çok koşulu kaçırdı. En büyük karesel artık tek eksende +0,005478, iki eksende +0,042091 idi. Önceki ölçümle son işlem payı güncellenince ikisi de geçti. [Kayıt](evidence/forkedaxis.json) başarısız denemeleri de içeriyor. Bu sayısal arama küresel eniyilik garantisi vermiyor.

### RGB kutusu sonrası eğitim RMS uzaklıkları

| Model | α | N1 | X | Q | N3 | En büyük artık, yedi aşama |
|---|---:|---:|---:|---:|---:|---:|
| K=0 | 0 | 7,44183 | 14,04255 | 1,96917 | 3,85501 | −0,06033 |
| K=0 | 4 | 7,44101 | 14,03953 | 1,96673 | 3,85873 | −0,06289 |
| K=0 | 40 | 7,44461 | 14,04096 | 1,96576 | 3,86144 | −0,00247 |
| K=0 | 400 | 7,44444 | 14,03104 | 1,95558 | 3,86726 | −0,02925 |
| F−K | 0 | 7,43392 | 14,04175 | 1,99877 | 3,85720 | −0,09530 |
| F−K | 4 | 7,43487 | 14,04152 | 1,99959 | 3,85936 | −0,06493 |
| F−K | 40 | 7,43481 | 14,04075 | 1,99883 | 3,86225 | −0,02217 |
| F−K | 400 | 7,43607 | 14,03712 | 1,98043 | 3,85616 | −0,14492 |

## Ayrı sentetik denetim

Tohum 2391468 ile sonradan üretilen 4.096 merkez için her yönde 12.288 adım. Kanal başına +1 yönü, ters harekette aynı anda Q için −1. P ve Q başlangıçta 1–254 kod aralığında. Eşik bir kod artı 10⁻¹⁰ sayısal tolerans. Hareket başına en büyük mutlak RGB değişimi için aşım sayıları aşağıda. Bu örneklerle yeniden öğrenme veya seçim yapılmadı.

| Model | α | Ham P | Ham Q | Ham ters | RGB8 P | RGB8 Q | RGB8 ters |
|---|---:|---:|---:|---:|---:|---:|---:|
| K=0 | 0 | 2.653 | 6.277 | 6.753 | 281 | 1.677 | 2.209 |
| K=0 | 4 | 74 | 4.467 | 1.976 | 2 | 881 | 860 |
| K=0 | 40 | 29 | 3.534 | 763 | 3 | 725 | 706 |
| K=0 | 400 | 22 | 2.709 | 332 | 2 | 670 | 692 |
| F−K | 0 | 2.890 | 5.134 | 5.291 | 273 | 1.370 | 1.785 |
| F−K | 4 | 246 | 2.846 | 1.032 | 3 | 807 | 854 |
| F−K | 40 | 114 | 1.719 | 322 | 1 | 730 | 789 |
| F−K | 400 | 45 | 924 | 96 | 1 | 715 | 789 |

### α=400 için ara aşamalar ve renk

Renk sütunları üç kanal çiftindeki en büyük mutlak fark değişimini sayıyor. Her iki yöntemin ham renk aşımı üç yönde de sıfırdı. Kutu, yarı duyarlık ve tam koda yuvarlama bu sınırı korumak zorunda değil. RGB8 önce FP16’ya, sonra en yakın koda yuvarlandı.

| Model | Yön | Ham RGB tepe | Kutu RGB aşımı | Kutu renk aşımı | FP16 renk aşımı | RGB8 renk aşımı |
|---|---|---:|---:|---:|---:|---:|
| K=0 | P | 1,18855 | 15 | 0 | 0 | 7 |
| K=0 | Q | 1,26727 | 2.467 | 202 | 4.530 | 1.346 |
| K=0 | Ters | 1,39110 | 973 | 267 | 285 | 1.662 |
| F−K | P | 1,16756 | 7 | 0 | 0 | 448 |
| F−K | Q | 1,15847 | 1.258 | 414 | 527 | 623 |
| F−K | Ters | 1,20962 | 868 | 453 | 548 | 541 |

## Tekrar

[Beş test](test_forkedaxis.py) doğrusal bağımlılıkları, iki işaretli sentetik hareketleri, merkezleme ve sonlu farkları, ceza türevini ve kayıt bozulmasını denetliyor. İkinci komut görüntü olmadan kayıtlı momentlerden çözümleri ve sentetik sonuçları tekrarlar. Son komut eğitimden başlayarak kaydın tamamını dosya yazmadan karşılaştırır.

```sh
source /workspace/scratch/env.sh
taskset -c 1 python3 -B test_forkedaxis.py
taskset -c 1 python3 -B forkedaxis.py --replay
taskset -c 1 python3 -B forkedaxis.py --train /workspace/scratch/data
```

Kod ve girdi özetleri `pins` alanındadır. Kaydın SHA-256 değeri `acf3b465c45ba6000232e14ae92291bbfe43fe481d5fd9d07225d5c3d12701d7`.
