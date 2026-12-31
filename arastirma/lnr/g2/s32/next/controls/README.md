# Yalnız yeni fiziksel sahnelerde karşılaştırma

Bu deneyde ağ ve renk katsayısı güncellemeleri yalnız `field.stage.sequence("train", i)` ile üretilen sekiz ailede yapıldı. Her aile bir adet 24×88×128 dizidir. ray2 veya Light32 örneği birleştirilmedi. Silver verisi kullanılmadı. Ayrılmış yeni sınav açılmadı. Karşılaştırma yalnız sekiz geliştirme ailesi için geçerlidir.

## Gruplar

* refit, G2 fit2.Control içinde eski A1 özellikleri ve katmanlarıyla sıfırdan başlar. RGB, dört komşuya göre ayrıntı ve 4×4 düşük frekans kolu kullanır. pixel yalnız o pikselin RGB değerini kullanır.
* s32-391, s32-947 ve s32-2027 özgün iki 3×3 evrişim ve bir 1×1 başlık yapısıyla **yeni** eğitilen modellerdir. `s32` özgün donmuş modeldir. `fresh`, önceki Light32 deneyindeki donmuş sıfırdan eğitimdir. Tohum son ekleri dağılımları birleştirmez.
* `color` yalnız eğitimdeki 2.162.688 geçerli pikselin tamamında doğrusal küçük kareler çözümüdür. Üç RGB katsayısı ve bir öteleme, her çıkış kanalı için ayrı. Rastlantısal değişkeni yoktur.
* X, tüm ağırlıkları sıfır aynı boyutta ağ, 391 ile başlatılan rastgele aynı boyutta ağ, klasik doğrusal düzeltme, donmuş A1, F, S32, G32, N32, fresh ve Q32 de aynı maske ve hedeflere karşı ölçülür. Değerlendirici, sıfır ağın X ile tüm ölçülerde birebir eşleşmesini ister.

Her öğrenilen ağ için 391 ana, 947 ve 2027 tekrar. Yeni Adam, öğrenme hızı 0,003, gradyan norm sınırı 1, 400 adım, dört adet 24×24 yama. Her adımda G2 fit2.objective tüm terimleriyle uygulanır. Görünürlük kaybı birinci ve ikinci yüzey yaşını kullanır. Her tohumdaki üç ağın görüntü ve hedef yama dizisinin SHA-256 değerleri aynı olmalı. Son model her zaman 400. adımda alınır. Model, Adam, iki rassal üreteç, sıralama ve eğri 1. adımda ve sonra 40 adımda bir özel dizine yazılır. Dosya özeti veya ayarlar uyuşmazsa devam edilmez. [Model kimlikleri ve eğriler](models/training.json) kaydedilmiştir.

## Değerlendirme

Sekiz geliştirme ailesini eşit ağırlıklandırıyoruz. FP32'de X ve nesnesiz X₀ doğrudan işlenir. sRGB8'de bunların ikisi önce sRGB8'e kodlanıp tekrar doğrusal RGB'ye döner. Model çıktılarına aynı dönüşüm bir kez uygulanır. Hedef iki durumda da doğrusal T'dir. Gölge ve siyah metrikleri önceki protokolün T parlaklığı 0,2 ve 0,05 altındaki parlaklık hatasını ölçer. Fiziksel gölge ve temas alanlarında ayrıca RGB hatası ölçülür. Tüm-piksel MAE silueti içerir. balanced, altı malzemenin MAE ortalamasıdır. Eşli kazanç, denetim hatasından adayın hatasını çıkarır.

Tüm aile/ölçü çiftlerinde en az 64 piksel aranır. Özetin %95 aralığı yalnız sekiz bağımsız aile tamamlandığında verilir. 2027 tohumu, 4.000 geri koymalı aile örneği. En kötü aile farkı ile ortalama kazanç ayrı tutulur. Sonuçlar bir gelişim teşhisidir. Farklı veri karışımı, mimari veya yama bütçesi kullanan adaylarla karşılaştırma, bu değişkenlerin ayrı nedensel etkisini göstermez. [Aile bazında değerler](development.json.gz) sahne, ölçer ve denetim kimliklerini de içerir.

## Tekrar ve aday ekleme

G2 dizininden araştırma ortamında çalışır. İlk komut eğitim dosyalarını yeni özel köke yazar. İkinci komut teslim edilmiş denetimleri kullanır. Yarım kalan değerlendirme yalnız aynı dosya kimlikleriyle devam eder.

```sh
export PYTHONPATH=.:s32:s32/next PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -P -m controls.train .work/field-training .work/field-weights
python3 -P -m controls.score .work/field-dev.json.gz --cache .work/field-score
python3 -P -m unittest controls.test_controls -v
python3 -P -m controls.score .work/field-candidate.json.gz --candidate "$MODEL"
python3 -P -m controls.compare .work/field-candidate.json.gz s32/next/controls/development.json.gz .work/field-pairs.json.gz
```

Birinci komutla üretilen modelleri ayrı değerlendirmek için Python'da `controls.score.evaluate(*controls.train.methods(Path(".work/field-weights")))`. Aday için `controls.score.evaluate_candidate(Path(...))` bağımsız dosyayı radiance.load ve radiance.infer ile çalıştırır. `controls.compare.compare(candidate, controls)` iki sözlüğü alır ve veri ile ölçer kimliklerini kontrol eder. Sınav parametresi yoktur.

## İlk çalıştırma hatası

Geçici kökün önce arandığı bir ilk çağrıda yerel bir yardımcı betik G2'nin fast modülü yerine yüklendi. NameError nedeniyle bu çağrı eğitim başlamadan sonlandı. PYTHONPATH içinde G2 köküne öncelik verilip -P ile çalışma dizininin otomatik eklenmesi engellendi. Başka bir çalışanın betiğine veya eski dosyalara dokunulmadı.

## Geliştirme sonuçları

Her satır sekiz aileyi eşit ağırlıklandırır. MAE sütunlarında kodlama belirtilmiştir. Diğer sütunlar doğrusal FP32. İz ve ters iz ilk görünürlük yaşındadır.

|Denetim|MAE FP32|MAE sRGB8|Altı grup|Doku|Fiziksel gölge|Hareketli|İz|Ters iz|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|X|0,019292|0,019351|0,019987|0,010090|0,038385|0,020916|0,000000|0,000000|
|zero|0,019292|0,019351|0,019987|0,010090|0,038385|0,020916|0,000000|0,000000|
|random|0,020355|0,020381|0,020848|0,010140|0,038272|0,022235|0,000132|0,000612|
|classic|0,019444|0,019471|0,019252|0,011315|0,044454|0,021914|0,000130|0,004127|
|color|0,017956|0,018015|0,018298|0,010051|0,041749|0,019966|0,000000|0,000000|
|pixel-391|0,017559|0,017608|0,018032|0,009807|0,041258|0,019302|0,000000|0,000000|
|pixel-947|0,017955|0,017989|0,018417|0,009957|0,040584|0,019816|0,000000|0,000000|
|pixel-2027|0,017683|0,017727|0,018144|0,009894|0,040812|0,019510|0,000000|0,000000|
|A1|0,020720|0,020750|0,019791|0,011229|0,044787|0,024116|0,001653|0,000094|
|refit-391|0,017592|0,017628|0,018015|0,009954|0,041921|0,019358|0,000310|0,000258|
|refit-947|0,017695|0,017724|0,018156|0,009868|0,040668|0,019437|0,000458|0,000524|
|refit-2027|0,017678|0,017713|0,018131|0,009820|0,040613|0,019343|0,000638|0,000355|
|F|0,019351|0,019397|0,020010|0,010298|0,038406|0,020935|0,002081|0,000212|
|s32|0,022542|0,022576|0,023020|0,011139|0,050384|0,023391|0,003707|0,004669|
|s32-391|0,017437|0,017475|0,017892|0,009901|0,041173|0,019149|0,000410|0,000442|
|s32-947|0,017419|0,017451|0,017874|0,009838|0,040499|0,018931|0,000497|0,001249|
|s32-2027|0,017494|0,017535|0,018001|0,009867|0,039905|0,018805|0,000465|0,001568|
|fresh|0,018246|0,018279|0,018802|0,010599|0,041122|0,019710|0,002997|0,000798|
|g32|0,018488|0,018576|0,019031|0,010114|0,039738|0,020353|0,000828|0,000433|
|n32|0,023498|0,023520|0,023920|0,011629|0,048405|0,024877|0,004167|0,004796|
|q32|0,018413|0,018478|0,018960|0,010172|0,039860|0,020197|0,001175|0,000500|

|FP32|Ten|Saç|Kumaş|Metal|Taş|Bitki|
|---|---:|---:|---:|---:|---:|---:|
|X|0,016178|0,007429|0,014953|0,053418|0,017020|0,010922|
|zero|0,016178|0,007429|0,014953|0,053418|0,017020|0,010922|
|random|0,016962|0,008532|0,016202|0,053613|0,017780|0,011996|
|classic|0,013091|0,007297|0,013400|0,055339|0,016696|0,009692|
|color|0,013327|0,006122|0,012901|0,054157|0,015264|0,008015|
|pixel-391|0,013518|0,006029|0,012283|0,053745|0,014847|0,007769|
|A1|0,014582|0,006737|0,014864|0,055882|0,017552|0,009129|
|refit-391|0,013156|0,006200|0,012241|0,053947|0,014874|0,007669|
|F|0,016281|0,007390|0,015066|0,053408|0,016948|0,010970|
|s32|0,022788|0,006996|0,015377|0,058622|0,018108|0,016227|
|s32-391|0,013047|0,005920|0,012133|0,053513|0,014886|0,007853|
|fresh|0,014950|0,006727|0,012268|0,053641|0,014933|0,010296|
|g32|0,015833|0,006470|0,012758|0,053541|0,016269|0,009317|
|n32|0,027142|0,008129|0,014116|0,056941|0,017997|0,019194|
|q32|0,015581|0,006443|0,012431|0,053521|0,016223|0,009559|
