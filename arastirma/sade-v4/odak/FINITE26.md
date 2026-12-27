# İki aşamalı büyütmeyi sınırlamak

[İlk tanı](PROBE26.md) · [Matematik](FINITE26-PLAN.md) · [Kaynak](finite26.py) · [Kaynak ve derleme kimliklerini denetleyen karşılaştırma](matrix26.py) · [Üç ayrı grup](evidence/rb26b_matrix.json)

**3,00.** Üç aday da eski sekiz ve kamera frenli on iki geliştirme koşulunda Echo ile karşılıklı ham RGB dizilerinde birebir aynı. Yalnız eski testleri tekrar etmek kızarma hatasını açığa çıkarmayacaktı. Yeni saçak sınavı Echo için bağımsızdı. Sonraki bütün adaylar için geliştirme verisi. Tablodaki sayılar yalnız bu 16 koşulu içeriyor.

|Aday|İz, V3'e eşit veya iyi|Dalga, V3'e eşit veya iyi|Renk, V3'e eşit veya iyi|En kötü dalga değişimi|En yüksek tek adım, kod²|Yeni renk adımı|
|---|---:|---:|---:|---:|---:|---:|
|V3|16|16|16|0|334|0|
|Echo|16|4|9|+%62,89|63925|2315|
|Origin|16|4|9|+%61,18|63925|1748|
|Contour|16|4|9|+%60,99|63925|1713|
|Orbit|16|4|9|+%61,16|63925|1779|
|Slope|16|12|16|+%10,72|5334|2315|
|Secant|16|12|16|+%10,72|6729|2315|
|Tangent|16|12|16|+%10,72|1445|2315|

Alt ağında cool_near/clear sahnesi, (193,112), 6. karedeki geçişte V3 41, Echo 63925, Slope 5188, Secant 6405, Tangent 362 kod² verdi. Sahne dalgalanması V3'e göre Echo'da %62,89 daha yüksek, Tangent'ta %8,44 daha düşük. Yine de bu pikselde Tangent'ın kaybı sürdü. Bütün koşullarda en yüksek 5×5 toplamları V3 için 2036, Echo için 61732 ve Tangent için 2337 kod². Tepe adresleri yöntemler arasında değişebilir.

Base ağının dört ötelenmiş koşulunda dalga hâlâ V3'ten fazla. İlk açık yaşta ince parlak çizgide ölçülmeyen katkı düşük kalıyor. Düz yüzey hesabının kapalı olduğu bölgeler için [ayrı modeller](RIDGE26-PLAN.md) kurduk. Önceki yöntemlerin birbirinden farklı iyi sonuçları bir adaya yazılamaz.

[Yakalama](evidence/rb26b_record.json) ve [puan](evidence/rb26b_score.json) için 2688 yeni yazılımsal Vulkan karesi. Her iki ağda V3 tekrar çalıştırıldı. Altı eski kontrolün kayıtları doğrulanarak kullanıldı. [Statik sayımda](evidence/finite26cost.json) Tangent 11255 matematik komutu, V3 10754. Bu farktan oyun performansı çıkarılamaz.
