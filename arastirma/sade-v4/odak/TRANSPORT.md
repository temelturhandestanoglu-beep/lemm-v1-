# Yanlış girişte ölçülen cevabı taşımak

[Ön kayıt](TRANSPORT-PLAN.md) · [GLSL üretimi](transport25.py) · [ölçüm kodu](transportstats.py) · [kayıt](evidence/transportstats.json)

İki vekil ağ, 3,00, değişmeyen dört sahne ve eşleri, 768 ek yazılımsal Vulkan karesi. Bütün karşılaştırmalarda aynı merkezler ve altı yaş kullanıldı. Aşağıdaki çiftlerin birincisi mutlak RGB8 hata toplamı, ikincisi ardışık hata değişiminin kareleri toplamı. Düşük daha iyi. Olaysız eş her yöntem için kendi çıktısı. Yeni yöntemlerin olaysız eşleri ile erken maske dışındaki merkezler Variance’la bayt bayt aynı.

|Düz yüzey|V3|Aspen|Variance|Odds|Curve|Bridge|
|---|---:|---:|---:|---:|---:|---:|
|30 A|24993 / 6312|10857 / 7341|13272 / 12406|10857 / 14494|10845 / 14482|6873 / 6538|
|30 B|15356 / 10734|13685 / 5975|9641 / 8094|13914 / 22009|11431 / 18033|7302 / 7825|
|60 A|13155 / 1366|3806 / 2720|5772 / 5217|5522 / 8045|5607 / 8130|2987 / 2890|
|60 B|4841 / 2967|4277 / 1866|6682 / 6331|7354 / 9881|7333 / 9427|4777 / 4315|

İlk iki model ikinci yuvaya gelen güvenilir çifti de yeniden kurarken yeni hatalar ekledi. Bridge geçerli merkezde iki katkıyı koruyarak dört koşulun tamamında Variance'ın izini ve dalgalanmasını düşürdü. V3'e karşı iz dört koşulda azaldı, dalgalanma ise yalnız 30 B'de iyileşti. Örneğin 60 A'da ilk yaşta yuva 0 için 20, yuva 1 için 2756 mutlak hata kaldı. 60 B'de bu iki değer 1182 ve 2077. Aynı anda hem kayıp hem kazanç var. Doku 30 ve ışık değişiminde iki ağda da üç yöntem Variance ile aynı sonuçları verdi.

Kalan ana hata, ikinci yuvanın I üzerine ölçülen etkisinden X üzerindeki ilk etkiyi tahmin etmek. Aynı komşunun her iki katkısına güvenmek yerine, güvenilir yeni ölçüm ve doğrulanabilen önceki ölçüm ayrılacak. Hiçbir yaklaşım kabul edilmedi. Bu geliştirme verisi NVIDIA ya da gerçek oyun performansını ölçmüyor.

```
python3 -B transport25.py "$ORCHARD" "$TRANSFER"
python3 -B transportstats.py "$ORCHARD" "$WEIGHT" "$TRANSFER"
python3 -B -m unittest test_transport25 test_transportstats
```
