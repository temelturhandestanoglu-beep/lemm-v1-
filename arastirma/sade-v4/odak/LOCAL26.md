# Echo · düz yüzeyde aynı merkezden cevap doğrulama

Yalnız 3,00. İlk iki [hatalı örneği](FOOTPRINT26.md) dışarıda bıraktım. [Özgün hipotezler](LOCAL26-PLAN.md) aynı kaldı. İki düzeltilmiş yöntemin adları Domainfix ve Accordfix. Sekiz eski koşulda 768, kamera ve çizgilerde 1440 yeni yazılımsal Vulkan karesi çalıştı. İkinci bölümde altı eski kontrolün kayıtları yeniden kullanıldı, V3 yeniden çalıştırıldı. Echo için ilk üretim ile bugünkü üretimin kaynak, derleme ve 20 ham piksel çifti özetleri [birebir aynı](test_fix26.py).

Aşağıdaki sayılar ilk 20 geliştirme koşulunda her yöntemin V3'ten kötü olmadığı koşul sayısını ve toplam yeni olayları gösterir. Bir kodu aşan renk adımında V3'teki renk farkı sabittir. Kenar ve taşma sayıları yerel risk göstergeleridir.

|Yöntem|İz|Dalga|Renk RMS|Yeni renk adımı|Taşma|Kenar|
|---|---:|---:|---:|---:|---:|---:|
|Variance|19|17|18|7995|779|38283|
|Bridge|20|17|19|8673|882|12353|
|Relay|20|15|20|8021|1737|20636|
|Cadence|20|15|20|8434|2019|22986|
|Witness|20|16|20|7768|1480|19992|
|Echo|20|20|20|6985|687|17100|
|Domainfix|20|18|20|8316|839|14573|
|Accordfix|20|18|20|7982|794|15176|

İki düzeltilmiş yöntemde dalga kaybı iki ağın da flat/walk60 koşulunda. Echo bütün satırlarda iz, dalga ve renk ortalamalarını düşürüyor. Ancak 6985 yeni renk adımı var. Bunların 4889'u renkli çaprazlarda. Base ağında tel ve kamera freninde, ikinci karede (183,188) merkezli 5×5 bölgede adım hatası kareleri toplamı V3 için 675, Echo için 1203. [Ayrılmış sınavda](SCOREBLIND26.md) 16 koşulun 12'sinde dalga arttı. Bu iki küme toplanarak geçiş kararı verilemez.

Optimize edilmiş statik SPIR-V sayımında V3 ve Echo için görüntü okuma 674, yazma 131 ve bariyer 15. Matematik komutu V3'te 10754 ve Echo'da 11245. Gerçek kare süresi çıkarılamaz. [Sabit sahne](ECHOSTILL26.md) sonuçları da tek yönlü bir kazanım göstermiyor.

[Kaynak](local26.py) · [Sekiz koşul](evidence/fix26_old.json) · [Kamera](evidence/fix26_camera.json) · [Kamera doğrulama](evidence/fix26_veil.json) · [Maliyet](evidence/fix26cost.json) · [Yama incelemesi](ECHOREGRET26.md)
