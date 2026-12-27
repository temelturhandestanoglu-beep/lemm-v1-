# 20. seri · Yeni yüzey ve net renk değişimi

3,00 ön kaydı. [Canopy](CANOPY-SCENE.md) f3ee51a ile önceden sabit. [Önceki bileşen sınavı](COMPONENT.md) sabit parlaklığı başka bir renk yönüne bağlarken etki bütçesinin bozulduğunu gösterdi. Bu kez parlaklık ve renk eğrisi birlikte eğitildi. Katsayılar [yalnız faz 0’daki 96 bölge](evidence/crownfit.json) üzerinden seçildi. Ayrılmış bölgeler, hareket testleri ve yeni Canopy bu seçimden sonra çalıştırılacak. Eşikler korunuyor.

## Ortak kestirim

s = Q−X ve C(s) = s−ort(s). D = g·1 + a(X,s) C(s). g için 19. serideki 16 ifade yeniden eğitildi. a negatif olamıyor. Kanal farkının ek etkisi net değişime ters dönmüyor. Bu kısıt sonucun Q’ya göre daha az renkli olmasını matematiksel olarak engellemez. Bu nedenle Q ile N3’ün zaten tamamen eş olduğu piksellerde renk normu azalmalarını da kaydettik. Rengi solduran ek bir terim, bulanıklaştırma ve V3 geçişi yok.

Beş seçenek iki N1 bütçesinde denendi. Peak ve Spread sırasıyla s’nin en büyük mutlak bileşenini ve kanal açıklığını alır. 3, 9, 24, 56 kodda kırılan sürekli doğrusal eğrinin her bölümünün eğimi ayrı ve negatif olmayan bir katsayı. Diğer üç seçenek net renk enerjisini girişle yön ilişkisi veya ışık düzeyiyle birleştiriyor. Gram matrisinden etkin yüzleri taradık. N1, X ve Q için çarpanlar bulunduktan sonra dışarıda kalan renk katsayılarının türevlerinin negatif olmadığı denetlendi. Ağırlıklar 1/8192 adımlı. [Yedi aşama](LOCKFIT.md) ve önceki iç sıkılaştırma kullanıldı.

| Model | N1 sınırı | Sürekli N3 | Saklanan N3 | Q = N3 iken renk normu düşen |
|---|---:|---:|---:|---:|
| Peak | 7,46 | 3,82848 | 3,83792 | 15.090 |
| Spread | 7,46 | 3,83351 | 3,84282 | 16.918 |
| Align | 7,46 | 3,83572 | 3,84499 | 33.519 |
| Signed | 7,46 | 3,83138 | 3,84050 | 33.504 |
| Light | 7,46 | 3,82915 | 3,83800 | 33.513 |
| Peak | 7,38 | 4,01042 | 4,01877 | 15.080 |
| Spread | 7,38 | 4,01025 | 4,01853 | 16.911 |
| Align | 7,38 | 4,01756 | 4,02626 | 33.483 |
| Signed | 7,38 | 4,01033 | 4,01908 | 33.476 |
| Light | 7,38 | 4,01017 | 4,01856 | 33.499 |

Aynı doğru rengi en az bozan Peak iki bütçede de seçildi. 7,38’de sürekli N3, Light’tan 0,00025 kod yüksek. 7,46’daki sonuç eğitimde V3’ün N3 değerinden iyi, 7,38’de geri. İki yönün 288 ayrılmış bölge ve hareket kayıpları ayrı sınanacak.

## Dört sabit aday

Elm ve Cedar 7,46, Pine ve Spruce 7,38 kullanacak. Her çiftte ilk üye eksik katkının renk yönünü boşluk oranıyla taşır. İkinci üye ek olarak yeni açılmış yüzeyi kullanır. Her dört aday da geçmişin tam uyumla kabul edildiği erken dönüşte geçmiş hareket düzeltmesi için değişimi sıfır sayar. [Önceki yerel tanı](FITRETURN.md) bu kararın ışık kaybını azaltabileceğini gösterdi. Bu tanı GitHub ile eşdeğer kabul edilmedi.

Güncel katkı f, diğer katkı r, boşluk b, yeni yüzey miktarı n. Mevcut eksik katkı adımı d₀ [Support](SUPPORT.md) ile aynı. e = r−0,6 b f−(1−b)f. Sinyal oranı ρ = ‖e‖²/(‖e‖²+σ²), σ² aynı fazdaki önceden sabitlenmiş kestirimden. Yeni h = n(1−b)ρ. Düzeltilmiş katkı adımı d₀ + h(f−r−d₀), taşınan renk oranı b+h. Merkezdeki veri yeniden geçerliyken yeni yüzey işareti birkaç kare sürebilir. Okuma, yazma ve bariyer ekleme. Bilinmeyen geçmişi okuma.

n = b = 0 olduğunda iki üye eşit olmalı. b = 1 olduğunda iki üye aynı tam onarımı vermeli. b = 0 ve n > 0 durumunda bir önceki serinin çift eşitliği ayrıca raporlanacak. Geçersiz geçmişteki rastgele değerler sonuçlara etki edemez. CPU vekilinde n ve b genellikle aynı, Vulkan’da bu iki değişken birbirinden bağımsız. Ham 0,0001 kod, FP16 ve RGB8 farklarını ayrı say. Önceki dokuz bankayı koru. Onuncu bankada yeni yüzey, renk eğrisinin kırılmaları ve güven uçlarını sına.

Hiçbir ölçüm eksikliğini veya farklı adayların ayrı kazanımlarını geçiş olarak kabul etme. 2,00 ve 1,00 için geçiş açma.
