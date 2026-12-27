# Birleştirilmiş gösterim yolunun aynı örneklerde doğrulanması

[Ön kayıt](POSTMERGE-PLAN.md) · [Üretim](shared25.py) · [Ölçüm](evidence/shared25stats.json) · [Sayım](evidence/shared25cost.json) · [Eşlik denetimi](test_sharedmatch25.py)

3,00 ve değişmeyen dört koşul, iki ağ. 768 yeni yazılımsal Vulkan karesi. Özgün kayıtlardaki 104134 merkez × iki eş × altı yaş × üç renk kanalı × iki ağ × üç karşılaştırma. 22.492.944 RGB8 baytının tamamı birebir aynı. Ham karşılaştırma ve her koşulun özeti eşleşti. Yalnız bu örneklerdeki gösterim renkleri denetlendi. Tüm karelerin tamamı, diğer stiller, sürücüler, gerçek ağlar ve oyun verisi için sayısal özdeşlik kanıtlanmadı.

|Yeni ad|Denetim|Özgün matematik komutu|Yeni komut|V3 farkı|
|---|---|---:|---:|---:|
|Span|Bridge|11943|11217|+463|
|Joint|Witness|12342|11616|+862|
|Loop|Witness|12342|11254|+500|

Loop iki ardışık çağrıyı tek döngüde tutuyor. Çalışma zamanında iki adım yine yapılıyor. Görüntü okuma, yazma ve bariyer sayıları sırasıyla 674, 131, 15. Ölçüm gerçek FPS, kare süresi veya gecikme hakkında güvence vermez. Kaynak modeliyle aynı yerel renk kayıpları sürdüğü için bu düzenlemeler de geçişe uygun değil.

```
python3 -B shared25.py "$ORCHARD" "$SHARED"
python3 -B -c "import transportstats as t,shared25 as s;t.main(s,'shared25stats')" "$ORCHARD" "$WEIGHT" "$SHARED"
python3 -B phasecost.py --out shared25cost "$SHARED"
python3 -B -m unittest test_postmerge25 test_shared25 test_sharedmatch25
```
