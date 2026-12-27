# Sade V4 · 35. tur · 3,00

**V3 kullanımda kalıyor.** Davit önceki yöntemde çok ağır bir renk hatası olan noktayı V3'ün altına indirdi. Koyu alanda kamera freni ve farklı bir kenardaki tek piksel kaybı devam ediyor. Kararlı test paketi için teslim tarihi çıkarılamıyor.

[Plan](MAST35-PLAN.md) · [Kaynak](mast35.py) · [İlk 44 koşul](evidence/mast35_44.json) · [Aynı 52 koşul](evidence/mast35_review.json) · [Fren denetimi](evidence/mast35brake.json) · [Statik sayım](evidence/mast35cost.json) · [Çevrimdışı rapor](durum35.py)

## Hangi kazançlar aynı programda görüldü?

6.528 yeni yazılımsal Vulkan karesi, iki vekil ağ. Her yöntem için karşılaştırma 613.080 açılma merkezinde 6 görünür kare ve 3.065.400 geçişi kapsıyor. Yüzdeler V3'e göre hata azalışı. İz MAE, dalga ve renk RMS. Son iki sütun Heddle ile aynı yer ve zamandaki hareket enerjilerinin karşılaştırması. Heddle'ın V3'e göre kayıplarını düzeltmiş olma koşulu aranmadığı için bunlar V3'e göre değişim sayılarıyla karıştırılmamalı.

| Yöntem | İz | Dalga | Renk | Sıçrama | Taşma işareti | İyileşen | Kötüleşen |
|---|---:|---:|---:|---:|---:|---:|---:|
| Heddle | %71,096 | %31,505 | %43,834 | 17.188 | 5.606 | — | — |
| Mast | %71,098 | %31,543 | %43,875 | 17.188 | 5.606 | 20 | 0 |
| Davit | %71,099 | %31,547 | %43,880 | 17.188 | 5.606 | 18 | 0 |
| Cleat | %71,369 | %31,866 | %43,918 | 17.248 | 5.566 | 22.918 | 13.329 |

Her üçünde de V3'ten kötü üç ana ortalamadan birini veren koşul yok. Buna rağmen **Davit'te 275.004 geçişte V3'ten yüksek yerel hareket hatası** var. Cleat'te 271.380. Her biri tek programla yeniden ölçüldü. Heddle'a göre Mast ve Davit'in sabit V3 üzerinde eklediği ya da giderdiği renk sıçraması yok. Pinion'a göre 657 eski olay giderildi ve 499 yeni olay geldi. Cleat Heddle'a göre 146 sıçramayı düzeltti fakat 206 yenisini getirdi. Üç yöntemde ölçülen örtücüsüz eşler Heddle ve Pinion'a göre değişmedi.

## Kritik konumlar ve kamera freni

- Soğuk kenarda ikinci ağ, (200,117), 5 → 6. kare. İki vektör koşulunda Heddle 1.445 ve Mast 326 kod². Davit ve Cleat 6 kod². V3 30 ve 33. Yakındaki (164,121) noktasında aynı iyileşme yok. Yeni programlar 51, V3 9 ve 10.
- Yeni üçlünün en yüksek tek piksel hatası ikinci ağda sıcak kenar, kaymalı ve titreşimli rehber, (259,82), 2. kare. Hareket enerjisi 1.337, V3 aynı konumda 10. Önceki [Pawl](PAWL33.md) ile elde edilen daha düşük genel tepeyi bu adaylar korumadı.
- Koyu ve giriş rengi iki karede eşit 46.752 fren adımında V3 hareket enerjisi 219.380. Heddle 228.419, Mast ve Davit 228.407 (**%4,11 daha yüksek**), Cleat 229.315. Sıçramalar için V3'te karşıt rengin aynı olduğu 11.540 adım var. Heddle, Mast ve Davit 1.837, Cleat 1.853. Cleat 6 sıçramayı gideriyor ve 22 yeni olay oluşturuyor.
- Tüm 75.416 fren adımında V3 478.930, Davit 391.245 ve Cleat 385.069. Cleat bu geniş alanda Heddle'dan dört eksik sıçrama veriyor. Koyu alt gruptaki artış, yalnız bu geniş alandan karar vermenin sakıncasını gösteriyor. [Tiller](RUDDER34.md) koyu enerji kazanımı başka bir programa aittir.

Ardışık gösterim ve ton dönüşümü öncesi yarım kod içindeki iki artımı kabul etmek çıktıdaki renk değişimi için güvence vermedi. Yeni doğrulama için bu seçimi son gösterim dönüşümüne taşımanın maliyeti araştırılmalı. Bir diğer sorun ilk açılan tepe renginin **fazla** küçültülmesidir. [Spar ailesi](SPAR36-PLAN.md) bu sorunu ayrı ele alıyor. [Kısıtlı minimaks hesabı](MODEL36.md) 26 gözlemde fazla kısıtlayıcı olduğu için GPU deneyine alınmadı.

## Geçiş kararı ve tekrar

[Bağımsız Drift](DRIFT34.md) yalnız Pinion'a, [Cut](CUT35.md) yalnız Pawl'a ait. Yeni adaylar bunların sonuçlarını devralamaz. Drift'in Mast grubu ile [tekrarı](DRIFTRERUN35.md) geliştirme kapsamındadır. Etiketlenmiş yeni bir sürüm yok. Fiziksel RX 9070 XT, gerçek oyun performansı, eşlenmiş NVIDIA üstünlüğü, 2,00 ve 1,00 açık. Görüntü okuma 674, yazma 131, bariyer 15. Aritmetik sayıları V3 10.754, Mast 12.054, Davit 12.066 ve Cleat 12.079. Statik sayımdan FPS ve gecikme sonucu çıkartılamaz.

```bash
source /workspace/scratch/env.sh
python3 -B -m unittest test_mast35 test_review33 test_brakecheck34 test_durum35 test_cutread35
python3 -B review35.py /workspace/scratch --first44
python3 -B review35.py /workspace/scratch
python3 -B brakecheck35.py
python3 -B durum35.py /workspace
```
