# Sürekli harekette Hızlı 2 Geçiş

[continuous.py](continuous.py) kamera ve nesneler hareket hâlindeyken önceki rengin etkisini ölçer. Ayrıca Gerçek 2 ve Gerçek 3 çıkışlarıyla karşılaştırarak görüntüdeki ve kareler arasındaki sapmayı ayrı ayrı raporlar.

## Çalıştırma

[Hareket testinin](README.md) Linux, Python 3.10+, NumPy, Vulkan 1.3, C++20 ve glslangValidator ortamını kullanır. Depo kökünden ilk parametreye 2.2 ana paketinin, ikinciye adayın tam RenoDX SPIR-V klasörünü verin. Her iki çalışma aynı C++ aşamasını kullanır. Gerçek geçişler ilk klasörle çalışır. Sahne üretimi, derleme ve ölçüm geçici bir dizinde yapılır.

```bash
export VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation
export VK_LAYER_ENABLES=VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT
python3 -B tests/fast_surface/continuous.py ../spv-22 ../spv-aday --strict --strict-frame --require-quality --jobs 1
```

Varsayılan giriş 128 × 48 SDR’dir. `--fp16` diğer [yüzey testindeki](README.md) doğrusal RGBA16F dönüşümünü kullanır. `--extrapolation` ilk klasörle Ekstrapolasyon referansını da çalıştırır. `fast` yolunda hareket verisi vardır, derinlik dokusu verilmez. `--paths fast depth nomv` tam derinlik ve hareket dokusu olmayan yolları ayrıca ölçer.

## Denetimler

- `--strict` eski rengin etkisinin arka planın açıldığı bölgede sıfır olmasını ister.
- `--strict-frame` aynı koşulu giriş renklerinin eşitlendiği andan itibaren tüm ekranda arar.
- `--require-quality` her güç ve seçili çalışma yolu için iki filtrenin ortalama `realMAE` değerinin 2.2 sonucunu aşmamasını ister.

Bu seçenekler birbirinden bağımsızdır. Seçilen denetimlerden biri geçmezse komut ölçümleri yazdıktan sonra hata koduyla çıkar. Üç seçeneği de kaldırarak eşik uygulamadan karşılaştırma yapabilirsiniz. Özdeş kontrol dizisinde veya Gerçek geçişlerin eşit girdi bölümünde fark çıkması her durumda hatadır.

## Sahne ve ölçüm

Her sahnede 18 kare boyunca ön ve arka plan ayrı hızlarla kayar ve döner. Bir özdeş kontrol ve yedi sentetik sahne vardır. Kayalık yüzey, ağaç dalları, dalgalı su, gece pencereleri, hareketli siluet, karanlık yüzey ve ince saplar temsil edilir. İki dizinin geometrisi, derinliği ve hareket vektörleri aynıdır. Başlangıçta yalnızca ön plan rengi değişir. Yedi veya sekiz kare sonra iki dizinin bütün renkleri eşitlenir. O anda hareket devam eder ve geçmiş sıfırlanmaz.

[İki filtreden](continuous.comp) `film` bir ton eğrisi ve renk doygunluğu, `local` ise yakın çevrenin parlaklığına göre gölge ve aydınlık bölge düzeltmesi uygular. Her filtre için ayrı satır basılır. `all` satırı iki filtrenin örneklerini birleştirir. Özdeş kontrol örnekleri ölçüme girmez.

| Sütunlar | Ölçüm |
|---|---|
| `revealMAE`, `revealChanged`, `peak` | İki dizinin eşitlendiği anda açılan yüzeylerde ilk dört karede ortalama mutlak fark, sıfırdan farklı kanal sayısı ve en büyük fark. İki filtrede 24.162 örnek. |
| `postMAE`, `postChanged`, `postPeak` | Eşitlenme anından itibaren tüm ekranda aynı üç ölçüm. İki filtrede 2.691.072 örnek. |
| `realMAE` | İlk dizinin tüm etkin karelerinde ilgili Gerçek geçişe ortalama mutlak uzaklık. |
| `uncoverMAE` | İlk dizide her karede yeni açılan arka planın Gerçek geçişe ortalama mutlak uzaklığı. İki filtrede 129.330 örnek. |
| `temporalMAE` | İlk dizi ile Gerçek geçiş arasındaki hatanın aynı ekran koordinatında ardışık karelerdeki mutlak değişiminin ortalaması. Sahne sıfırlamaları değerlendirilmez. |

Açılma maskesi için en az yarısı örtülü piksel, arka plan hareketiyle en yakın piksele taşınır. Ekran kenarları ve hâlâ kısmen örtülü pikseller dışarıda kalır. Renk farkları SDR’de 0–255 kanal birimindedir. Filtreler eğitilmiş modelin yerini alır. Ölçümler gerçek oyun görüntüsü, algısal kalite yüzdesi, FPS veya gecikme sonucu vermez.
