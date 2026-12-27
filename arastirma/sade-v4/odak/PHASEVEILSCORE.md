# Phaseveil eşli iz değerlendirmesi

Bu sürümde yalnız sentetik sınamalar yapıldı. Ağ, yöntem, derleyici veya Vulkan yürütmez. Bir yöntem seçmez, ürün kabulü vermez. [Girdiler](PHASEVEIL.md) ve [yakalama](PHASEVEILRUN.md) ayrı sabitlenir.

## Tekrar

Odak dizininde sekiz birim sınaması şu komutla çalışır.

```bash
source /workspace/scratch/env.sh
taskset -c 2 python3 -B -m unittest -v test_phaseveilscore
```

İleride yakalama tamamlandığında `prepared_sha` hazırlıkta, `record_sha` çalıştırma sonunda kaydedilen SHA-256 değeridir. `run_dir` yakalamanın dizinidir. Eski Orchard ve yöntem dizinlerinin durması gerekir.

```bash
taskset -c 2 python3 -B phaseveilscore.py "$run_dir" "$prepared_sha" "$record_sha" --out "$run_dir/score.json"
taskset -c 2 python3 -B phaseveilscore.py "$run_dir" "$prepared_sha" "$record_sha" --verify "$run_dir/score.json"
```

İlk çağrı yeni dosya ister. İkinci çağrı tüm izleri baştan hesaplar ve JSON metnini karşılaştırır. Python arayüzü `collect(run_dir, prepared_sha, record_sha)`. Yöntem sayısı manifestten okunur. İki ağ ve altı koşulun her biri `records[ağ/zemin/yörünge]` altında ayrı tutulur.

### Bütünlük

Hesap öncesinde ve sonrasında yakalama denetimi tekrarlanır. Manifest, C++ hostu, SPV, kaynak ve ağ özetleri ile her yöntemin koşul bazındaki RGB8 bloğu doğrulanır. Satır sıralı merkezler, başlangıçlar, katmanlar ve maske özetleri sabit sahne kaydıyla eşleşmelidir. İşaretli hata dizisinin SHA-256 değeri de saklanır. Yaş, merkez ve RGB sırasında, düşük baytı önce gelen 16 bit işaretli tamsayılar kullanılır.

`AROW`, `AAGE` ve `RROW` satırları korunur. Kırpılmış izdeki bütün hesaplanabilir alanlar yeniden ölçülür. Metne yuvarlama için mutlak fark 10⁻¹⁰ altında olmalıdır. Tüm görüntüde değişen kanal sayıları ile sağdaki sessiz şeridin RMS değeri kırpılmış izden geri kurulamaz. Bu alanlar günlük karması, sayı aralığı, şerit örnek sayısı ve değişen kanal alt sınırıyla denetlenir. Tutarsız kayıt puanlanmaz.

### Ölçüler

- `scores[ad].all` ve `means[ad]` Centerstats ile aynı. Her yaşın işaretli RGB hatası **e = olay − yöntemin kendi olaysız eşi**. N merkezde iz mutlak kanal toplamı / (18N), renk RMS'si R−G ve B−G hata kareleri toplamı / (12N) değerinin karekökü. Zamansal RMS ardışık beş hata değişiminin kareleri toplamı / (15N) değerinin karekökü. İlk açılıştan önceki geçiş dahil edilmez.
- `scores[ad].reversal` her RGB kanalında yaklaşma, büyüme, sıfırdan karşıya geçiş, yön dönüşü, işaret dönüşü ve yeniden belirmeyi sayar. `groups` doku ve örtülme maskelerinde aynı toplamları verir. Birbiriyle örtüşebilen gruplar toplanmaz.
- `contrasts[önceki/sonraki]` tüm sıralı yöntem çiftlerinde **sonraki eksi önceki** farklarını tutar. `positive` ve `negative` yaş veya adım başına pozitif ve negatif farkların ayrı büyüklükleri, `worse` ve `better` sayılarıdır. `paths_worse` ve `paths_better` aynı merkezin altı yaş ya da beş adım toplamlarını karşılaştırır. Yaklaşma, uzaklaşma ve işaret değiştirme sayıları tanı amaçlıdır.
- `peaks` tek yöntem için, `contrasts` çiftler için `worst`, `worst_step`, `worst_chroma` verir. Sırayla mutlak RGB toplamı, hareket ve renk kare toplamları kullanılır. `pixel` tek merkez, `patch` aynı açılma kareli ve aynı yaşlı 25 merkez toplamı, `frame` gerçek karede kapsanan merkez başına en yüksek ortalamadır. Karede farklı yaşlar yer alabilir. Geçişte sonraki karenin zamanı kullanılır. Kareler sıfırdan, yaşlar birden başlar. Bir fark tepesi sıfır veya eksi ise o ölçekte pozitif artış yoktur. `spots[x/y]` seçilen merkezlerde yöntemlerin altı işaretli RGB değerini verir.

### V3'e göre yeni olaylar

`jumps` eşli hata, olay ve olaysız eş için ayrı ölçülür. Önce V3'te ardışık farkın üç RGB kanalında veya iki karşıt renk kanalında tam sıfır olduğu merkez-adımlar seçilir. Aynı sinyalde en büyük mutlak değişimi bir kodu **aşan** yöntem için yeni olay sayılır. `new_area`, V3'ün en çok iki kod saptığı merkez-yaşta yöntemin iki kodu aşmasıdır.

`edges` aynı yaşta sağ ve alt komşuları ayrı sayar. Olay ve olaysız eşin yönlü RGB gradyanları karşılaştırılır. `new`, eşteki sıfır gradyanın olayda sıfırdan farklı olmasıdır. `added` bunun V3'te bulunmadığı yerleri, `stable_new` V3 olayında da gradyanın sıfır olduğu alt kümeyi sayar. `halo` tam 3×3 olaysız eş çevresinin parlaklık aralığı dışına taşmayı inceler. Kod uzayında (2126 R + 7152 G + 722 B) / 10000 kullanılır. V3 en çok bir kod taşmış ve yöntem bir kodu aşmışsa yeni sayılır. Tepe bu ölçümde 1/10000 kod birimindedir. Bu bir dışa taşma vekilidir, gözle doğrulanmış hale değildir.

`regressions` her koşulda V3'e göre büyüyen ortalama ve tepeleri, kötüleşen yaşları ve yeni olay sayılarını gösterir. Bir başka koşuldaki kazanç bu kaybı silmez. Yeni eşik veya ağırlıklı puan eklenmedi.
