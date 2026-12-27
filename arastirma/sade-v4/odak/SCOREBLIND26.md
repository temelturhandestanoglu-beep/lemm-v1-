# Echo · iki örtücüde ilk bağımsız sonuç

**3,00 başarısız.** İzin ortalama mutlak değeri 16 koşulda daha düşük. Dalgalanma 12 koşulda, renk RMS hatası 7 koşulda daha yüksek. V3'ün iki renk farkı sabitken bir kodu aşan 2315 yeni adım ve 1373 yeni parlaklık taşması işareti var. İşaret sayısı gözle doğrulanmış hale sayısı anlamına gelmiyor.

[Ön kayıt](ECHO26-PLAN.md) · [Girdi](BLIND26.md) · [Yakalama](evidence/blind26_capture.json) · [Sonuç](evidence/scoreblind26.json) · [Ölçüm](scoreblind26.py)

Ön kayıttaki Accord karşılaştırmasını [adres denetiminden](FOOTPRINT26.md) sonra geçersiz saydım. Echo'nun kaynak ve iki SPIR-V özeti [aynı kaldı](ECHOSTILL26.md). Bu sınavda Accord ve Domain yok. Önceden belirlenen tek aday Echo. 384×216, yazılımsal Vulkan, iki ağ, yedi yöntem, sekiz sahne, olay ve temiz eş, 12 kare. Toplam 2688 işlenmiş kare. Her koşulda aynı 8486 merkez, ilk altı açık yaş. Yüzdeler her satırın kendi V3 sonucuna göre. Daha düşük daha iyi.

|Ağ ve koşul|İz %|Dalga %|Renk %|Yeni renk adımı|Taşma işareti|
|---|---:|---:|---:|---:|---:|
|base/warm_near/clear|-47,94|-0,59|-34,79|165|9|
|base/warm_near/offset|-39,09|+10,68|-29,15|78|11|
|base/warm_near/jitter|-47,90|-0,62|-34,65|166|10|
|base/warm_near/jitter_offset|-39,09|+10,72|-29,24|88|11|
|base/cool_near/clear|-48,66|-1,39|-35,74|162|11|
|base/cool_near/offset|-39,57|+9,78|-30,81|125|15|
|base/cool_near/jitter|-48,59|-1,42|-35,55|172|11|
|base/cool_near/jitter_offset|-39,65|+9,42|-30,90|122|15|
|alt/warm_near/clear|-60,44|+39,83|+4,53|200|182|
|alt/warm_near/offset|-61,18|+32,71|-2,13|142|155|
|alt/warm_near/jitter|-60,48|+35,83|+3,15|198|201|
|alt/warm_near/jitter_offset|-61,11|+38,29|+1,97|142|178|
|alt/cool_near/clear|-60,18|+62,89|+20,65|163|146|
|alt/cool_near/offset|-61,26|+46,31|+7,87|115|131|
|alt/cool_near/jitter|-60,33|+57,70|+17,91|162|151|
|alt/cool_near/jitter_offset|-61,40|+45,03|+6,89|115|136|

## Yerel kayıp

En kötü dalgalanma oranı alt/cool_near/clear. 6. karede (193,112) ikinci açık yaşta adımın kareler toplamı V3'te 41, Variance'ta 67, Witness'ta 542, Bridge ve Echo'da 63925. Echo olay çıktısı (255,3,7) ardından (3,18,21). Temiz eş iki yaşta da (4,18,21). En kötü 5×5 bölge bu pikselden ayrı, ikinci karede (244,81). Bölge toplamı V3'te 872 ve Echo'da 1751. Adım hatası ortalaması en yüksek kare de ikinci kare. Tek pikselle tüm kayıp açıklanamıyor.

Aynı fiziksel merkezde başka her şey sabitken yalnız öteleme, hareket veya örtücü rengi değiştirildi. Temiz eş çıkarıldıktan sonra alt ağında tek kanaldaki en yüksek mutlak tepki sırasıyla V3 için 8, 3, 10 ve Echo için 250, 248, 251 kod. Base ağında aynı değerler V3 için 11, 2, 8 ve Echo için 9, 4, 6 kod. Bu değişimler hatanın nedenini tek başına kanıtlamaz.

Aspen, Plum ve Variance kontrollerinin her birinde 16 iz, 8 dalga ve 16 renk ortalaması V3'ü aşmadı. En az yeni renk sıçraması bile 1039 adet (Aspen). Kontrolleri birleştirmedim. Bu sınav artık yeni yöntemler için geliştirme verisi. Sabit JPEG, gerçek oyun ve fiziksel kart sonuçları ayrı tutuluyor.
