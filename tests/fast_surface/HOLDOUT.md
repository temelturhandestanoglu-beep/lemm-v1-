# Daha geniş görüntüde hareket ve ton testi

İlk 31 sahnede çıkışlar aynı olduktan sonra farklı bir görüntü boyutu, farklı bir sentetik filtre ve sekiz sahne daha denendi. Bu kümede hata görüldü ve düzeltme sırasında kullanıldı. Son aday açısından bu artık bir regresyon testidir.

## Tekrar

[Önceki testin](README.md) Linux ve Vulkan bağımlılıkları ile 2.2 ana sürümü ve adayın tam SPIR-V dizinleri gerekir. Depo kökünden çalıştırılır.

```bash
export VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation
export VK_LAYER_ENABLES=VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT
python3 -B tests/fast_surface/holdout.py ../spv-22 ../spv-aday --jobs 2 --strict
```

[Üreteç](holdout.py) her biri 15 kare olan 256 × 144 SDR dizileri hazırlar. Hareketli parmaklık, karanlıkta gezinen ışık, kesirli kamera kaydırması, aniden yön değiştiren nesne, üst üste binen yüzeyler, sabit nişangâh, yarı saydam duman ve ince çapraz çizgi sınanır. Dört sahnede hareket dokusu mevcut olmasına rağmen bütün vektörler sıfırdır. [Filtre](tone.comp) yerel keskinleştirme, parlama ve doğrusal olmayan renk düzenlemesi uygular. Kendi geçmişi yoktur. Eğitimli model ve kare üretimi kullanılmaz.

## Sayım

Her sahnenin iki kopyası başlangıçta farklı ön plan renklerine sahiptir. Girişler eşitlenmeden hemen önce çıkışların farklı olması denetlenir. Eşitlenirken geçmiş temizlenmez. Dokuzuncu dizi iki tarafta baştan sona aynıdır. Bu kontrolün çıkışları aynı olmak zorundadır ve kontrol toplamların dışında tutulur.

| Bölge | Güç başına RGB kanal örneği | Ölçüm |
|---|---:|---|
| Whole | 6.635.520 | Eşitlenme anından klip sonuna kadar bütün ekran |
| Screen | 73.458 | Son kapalı kareden sonra ilk dört karede aynı ekran konumunda açık kalan alan |
| Tracked | 77.994 | İlk dört karede arka plan hareketine göre taşınan alan. Nişangâh kapsamı ve kadraj dışına çıkan noktalar çıkarılır |

İki maske tüm ekranın alt kümeleridir. Sayıları toplanmaz. Tracked ölçümünde kaydırmanın toplamı en yakın tam piksele yuvarlanır. Yarım piksel sıfırdan uzaklaşacak yönde yuvarlanır.

`--strict` her iki güçte üç bölge için geçmişten kalan toplam mutlak kanal farkının en az %95 düşmesini ve aday ile Ekstrapolasyonda sıfır olmasını ister. Gerçek geçiş de sıfır fark vermelidir. Ayrıca ilk dizilerin tüm karelerinde aynı güçteki Gerçek geçişe mutlak uzaklık ve art arda iki karede bu hatanın değişimi ayrı ölçülür. Bu iki ortalamanın hiçbiri aynı güçteki 2.2 değerini aşamaz. Kararlar ekrana yuvarlanmış değerlerden önce verilir.

Bu deney, belirli bir geçmiş renk farkının taşınıp taşınmadığını gösterir. Her iki klipte de aynı kalan gölgelenmeyi, fiziksel ekranın tepkisini veya oyundaki görünürlüğü ölçemez.

## İkinci sekizli

[İkinci üreteç](blind.py) farklı hareketler ve yüzeyler kullanır. Panjuru andıran bir nesne, kesişen iki nesne, sabit nişangâh, kamerayla yakınlaşma, hareketli gölge, karanlık bir siluet, parlak ışık ve yanıp sönen yüzeyler bulunur. Girdi oluşturulduktan sonra dosya özeti kontrol edilir. Adayı düzeltmek için kullanılan bu dizi yeniden üretilebilir bir regresyon testidir.

```bash
python3 -B tests/fast_surface/holdout.py ../spv-22 ../spv-aday --jobs 2 --strict --blind
```

Bu kümede aydınlatmanın değiştiği, geometrinin ise değişmediği sahneler bulunur. Bu nedenle yalnızca tam ekran farkı, Gerçek geçişe uzaklık ve zamansal hata sınanır. İlk sekizlinin ölçüm sınırları tam ekran için de geçerlidir. Kontrol sahnesi hariç her güçte 6.635.520 kanal örneği sayılır.
