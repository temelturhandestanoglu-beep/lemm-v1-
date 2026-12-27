# Işık değişiminde birinci yuvadan ikinci katkıyı tahmin etmek

[Ön kayıt](CURVATURE-PLAN.md) · [Üç yöntem](curvature25.py) · [Analiz](curvstats.py) · [Ölçüm](evidence/curvstats.json) · [Komut maliyeti](evidence/curvature25cost.json)

**Üç yöntem de elendi.** Yerel kayıp, her iki ağda toplam iz ve dalgalanma iyileşirken büyüdü. 768 ek yazılımsal Vulkan karesinde 3,00 kullanıldı. Geçmişi eksik ilk yuva koşulu yalnız ışık değişiminde her ağda ilk yaştaki 40.962 merkezde oluştu. Tüm olaysız eşler ve bu küme dışındaki bütün örnekler Witness ile birebir aynı.

|Ağ|Yöntem|İz|Dalgalanma|Renk RMS|En kötü 5×5 renk artışı|Yeni renk adımı|Yeni taşma göstergesi|
|---|---|---:|---:|---:|---:|---:|---:|
|A|Witness|0,20144|0,70838|0,58886|1|93|0|
|A|Radial|0,14667|0,54846|0,55300|65|45|45|
|A|Diffuse|0,14252|0,54711|0,54537|74|48|747|
|A|Tensor|0,14246|0,54711|0,54542|74|48|736|
|B|Witness|0,16333|0,60002|0,73058|623|118|371|
|B|Radial|0,14781|0,58178|0,79737|1944|125|121|
|B|Diffuse|0,14579|0,57751|0,79419|1912|125|120|
|B|Tensor|0,14581|0,57749|0,79416|1912|125|120|

Artışlar ve yeni olaylar V3'e göre hesaplandı. B ağında asıl pencere (373,199) için V3 renk enerjisi 105, Witness 728, Radial 1534, Diffuse 1538, Tensor 1526 kod². Yeni en kötü pencere (372,206). Tensor için V3'te 190 olan enerji 2102 oldu. Renk kanalı başına ayrı eğim bu gerilemeyi çözmedi. Güncel ölçümü ikinci geçişte tekrarlamak ve yerel uzamsal farkı modellemek, eksik geçmiş ile gösterim yolundaki renk hesabının bileşimini güvenilir biçimde tahmin etmeye yetmedi.

Ağ başına tek ışık geçişi var. Bu sayılardan gerçek oyunda ışık değişimlerine ilişkin genelleme yapılamaz. Yeni ortak yol maliyetli, statik matematik komutu 13076–13133. Fiziksel GPU çalıştırılmadı.

```
python3 -B curvature25.py "$ORCHARD" "$CURVATURE"
python3 -B curvstats.py "$ORCHARD" "$WEIGHT" "$REACH" "$CURVATURE"
python3 -B -m unittest test_curvature25 test_curvstats
python3 -B phasecost.py --out curvature25cost "$CURVATURE"
```
