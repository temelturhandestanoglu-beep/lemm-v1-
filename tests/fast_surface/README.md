# Hızlı geçişte önceki rengin etkisi

İki dizinin geometrisi, hareket vektörleri ve derinliği aynıdır. Başta yalnızca ön plan rengi farklıdır. Altı veya yedi kare sonra iki girdinin tüm renkleri de eşitlenir. Bu andan sonra çıkışlar arasındaki fark geçmişin etkisini gösterir. Her dizinin başında geçmiş sıfırlanır. Eşitlenme anında sıfırlanmaz.

## Tekrar

Linux’ta Python 3.10+, NumPy, C++20, Vulkan 1.3 ve glslangValidator gerekir. [Vulkan testi](../fast217.md) ile aynı ortam ve iki tam RenoDX SPIR-V klasörü kullanılır. İlk klasör 2.2 ana paketinden, ikincisi adaydan gelir. Örnek komut depo kökünden çalıştırılır.

```bash
export VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation
export VK_LAYER_ENABLES=VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT
python3 -B tests/fast_surface/compare.py ../spv-22 ../spv-aday --strict --strict-frame --require-quality --check-static --jobs 2
```

Karşılaştırma iki sürümde de çalışma ağacındaki C++ aşamasını kullanır. [fast217.cpp](../fast217.cpp) kaynaklarından geçici bir test programı oluşturulur. Sahne yükleme ve yöntem seçimi bu deneye özgüdür. Ekstrapolasyonun 3,00 gücünü de denemek için bu yöntemin güç değeri ve ona ait doğrulama geçici kopyada birlikte ayarlanır. Gerçek 2 ve 3 ile Ekstrapolasyon 2 ve 3 referansları ilk klasörle çalışır. İki dizi grubunda da birer kontrol ve 12 sahne bulunur. Her sahne 128 × 72 piksel ve 14 karedir. Varsayılan giriş SDR’dir. Aynı komuta `--fp16` eklenince test doğrusal RGBA16F ile tekrarlanır. Her kanal `2,5375 × (SDR / 255)^2,2` ile dönüştürülür. Çıkış farkı `255 / 2,5375` ile ölçeklenir. Bu değer SDR ile aynı aktarım eğrisini kullanmaz. Test sonlu değerleri ve alfanın korunmasını da denetler.

Varsayılan `fast` testinde hareket verisi vardır, derinlik dokusu sağlanmaz. `--paths fast depth nomv` tam derinlik ve hareket dokusu olmayan yolu da ölçer. Sıfır vektör içeren bir doku ve tamamen eksik doku farklı durumlardır. `--strict` seçili aday yollarında açılan yüzeyde tek bir farklı kanal örneğinde bile hata verir. Tüm ekran için ayrı sayım raporlanır.

`--strict-frame` tüm ekranda eski rengin etkisinin sıfır olmasını, `--require-quality` her grupta ve her güçte Gerçek geçişe ortalama uzaklığın başlangıç sürümünü aşmamasını ister. `--check-static` iki gücü ve iki filtreyi 13 sabit gradyan ve 13 donmuş sahnede ayrıca karşılaştırır. Bu kontrol 2.2 ile bayt düzeyinde eşitlik ister. Denetimler bağımsızdır. Bir koşul sağlanmazsa komut hata koduyla çıkar. [Kesintisiz kamera ve nesne hareketi](CONTINUOUS.md) ayrı filtrelerle sınanır. [Hizalanmış geçmiş testi](HISTORY.md) önceki görüntünün yapay ağ tarafından okunmasını ayrıca sınar. Yalnız açılan yüzeyleri sınamak için `--strict` tek başına kullanılabilir.

## Ölçüm

- `fixed` tam piksel hareketi, ince teller, örgü, düşük kontrast, eşit derinlik ve aniden açılan geniş yüzeyler içerir. `stress` kesirli hareket, dönen yüzeyler, kamera kaydırma, titreşim ve arka planla aynı renkteki eski ön planı sınar. Rastgele desenlerin tohumu 84729’dur.
- Son kapalı karedeki bölge arka planla birlikte taşınır. İlk dört kare boyunca yeniden örtülen alanlar ve ekran kenarları dışarıda kalır. Kesirli hareket en yakın piksele yuvarlanır. İki filtre toplamında sırasıyla 316.998 ve 531.780 kanal örneği değerlendirilir.
- `mean` bu örneklerin mutlak fark ortalamasıdır. `balanced` her sahneye aynı ağırlığı verir. `peak` en yüksek farkı, `changed` farklı örnek sayısını gösterir. `postPeak`, `postChanged` ve `postMean` girdiler eşitlendikten sonra tüm görüntüdeki en yüksek farkı, farklı örnek sayısını ve ortalama mutlak farkı gösterir. Her grupta 4.976.640 kanal örneği içerir.
- `realMAE` ilk dizide tüm etkin sahneler boyunca aynı güçteki Gerçek geçişe ortalama mutlak uzaklıktır. Bütün renk farkları 0–255 birimindedir. İki doğrusal olmayan filtre keskinleştirme ve yumuşatma davranışlarını taklit eder. Eğitilmiş model, kare üretimi ve oyun sunumu bu testin dışındadır. Sayılar algılanan iz veya kalite yüzdesi vermez.

[İki ek hareket kümesi](HOLDOUT.md) 256 × 144 SDR girişte parlama, kesirli kamera hareketi, nişangâh, ters yönde hareket eden nesneler ve durgun zemindeki ışık değişimlerini sınar.
