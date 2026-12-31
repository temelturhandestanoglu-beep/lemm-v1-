# Nesne değiştiğinde R42 neden iz bırakıyor?

R42 tek kare okur. Yine de önceki nesnenin rengine benzeyen bir fark ölçülebilir. İki farklı RGB girdisi hem sahne genelindeki karışım oranını hem aynı konumdaki renk desteğini etkiler. Karışım oranı doğrudan ve film uzmanları arasında seçim yapar. İki uzmanın ilk altı girdiden sonraki tüm giriş ağırlıkları sıfır. Uzmanların son düzeltmesini çevreden türeyen üç ek katsayı denetler. Tanıda bunu ağırlıklardan doğruladık.

[Deney düzeni](plan.md) • [Yedi koşulda aile ölçümleri](cause42.json.gz). Her aktarımın sekiz ray2 ve sekiz Light32 ailesindeki özgün sonuçları mevcut R42 kaydına bağlandı. Kullanılan maskeler ve en az 64 piksel koşulu değişmedi. Aşağıdaki sayıların hepsi ileri iz. İlk iki sütun ray2 birinci yaş, diğer ikisi Light32 ikinci yaş.

| Eşleme | ray2 FP32 | ray2 sRGB8 | Light32 FP32 | Light32 sRGB8 |
|---|---:|---:|---:|---:|
| R42 | 0,0011494 | 0,0011427 | 0,0019212 | 0,0020126 |
| Karışım X | 0,0000000 | 0,0000003 | 0,0000254 | 0,0000279 |
| Karışım X₀ | 0,0000000 | 0,0000003 | 0,0000128 | 0,0000131 |
| Çevre X | 0,0011494 | 0,0011423 | 0,0020311 | 0,0021049 |
| Çevre X₀ | 0,0011494 | 0,0011423 | 0,0018964 | 0,0019856 |
| İkisi X veya ikisi X₀ | 0 | 0 | 0 | 0 |

İleri izdeki büyük farkı sahne geneli açıklıyor. Çevre etkisi de kaldı. Örneğin Light32 FP32 ikinci yaşta nesnesiz ikizin karışım oranını eşlemek ters izi 0,0009016’dan ancak 0,0001285’e indirdi. İki etki ayrı ayrı toplanamaz. Doyma ve sınırlama var. Oyunda iki ayrı karenin katsayıları eşlenemez. Nesnesiz X₀ çalışma zamanına, modele veya oyun bağlantısına verilmedi.

## Aynı girdilere daha dayanıklı bir karar öğrenme

R49 ve R50 yeni eğitimlerinde yalnız 16 birimli sahne ölçeri güncelledik. Her biri 1.200 Adam adımı kullandı. Her adımda aynı karelerde ve nesnesiz ikizlerde ölçer sınıflandırma payını, en büyük altı kaybı ve eşlerin ham karar farkını birlikte en aza indirdik. Önceki iki uzman donduruldu. Doğrusal son katmanın ortalama işlemiyle yer değiştirebilmesi sayesinde bir RGB örneğinin işaretli katkısı ayrı hesaplanabiliyor.

R50’de aynı eğitim karesinde 1.024 konumun en fazla 40 tanesini 216 renklik paletten seçerek değiştiriyoruz. En düşük işaretli katkıyı veren renkle değiştirildiğinde en çok kaybedecek konumları hesaplıyoruz. Kayıp vermeyen değişimler yapılmıyor. Bu en kötü durum hesabı yalnız bu sonlu palet ve bu örnekleme düzeni için geçerli. R49’da değişim sayısı sıfır. Öğrenme esnasında regresyon ve oyun görüntüsü kullanılmadı.

## Yeniden çalıştırma

G2 kökünde daha önce açılmış regresyon önbellekleri ile eğitim verileri gerekir. Girdi eksikse yeni sınav açmayın. Eğitim çıktıları .work/lumen/factor/ altında kaydedilir. Eski bir kontrol noktası ancak veri ve kaynak özetleri eşleşince yüklenir.

```sh
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=s32/next:s32:.
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 s32/next/factor/cause42.py .work/replay-cause42.json.gz
python3 s32/next/margin.py
for k in r49 r50; do
    cmp ".work/lumen/factor/$k/model.lnr" "s32/next/models/$k.lnr" || exit 1
    python3 -m benefit.compare "s32/next/models/$k.lnr" ".work/$k-benefit.json.gz"
    python3 s32/next/temporal/evaluate.py --model "s32/next/models/$k.lnr" --alpha 1 --out ".work/$k-temporal.json.gz"
done
```

## Taş düzeltmesinin sınırı

R42, R49 ve R50'nin iki uzmanı aynı. RGB çıktısı kırpılmadan önce aynı iki düzeltme arasında tek bir sayı ile karışıyor. [limit.py](limit.py) her kanalın 0, hedef ve 1 seviyelerinden geçtiği tüm noktaları bulur. Bu noktalar arasında mutlak hata doğrusal. Tek karedeki grubun en iyi ortak katsayısını sıralı eğim toplamıyla, pikselin en iyi katsayısını kendi kırılma noktalarında hesapladık. Çıktının iki ucu FP32, aradaki hesap FP64. Her ailede piksel sayıları, sonra sekiz ailenin eşit ağırlığı kullanıldı. Hedef ve malzeme kimliği yalnız bu sınırı hesaplamak içindir.

| ray2 FP32 | S32 | R42 | Hedefi gören kare başına seçim | Hedefi gören piksel başına seçim |
|---|---:|---:|---:|---:|
| Metal | 0,111229 | 0,109565 | 0,107874 | 0,100229 |
| Taş | 0,024312 | 0,031916 | 0,027855 | 0,023732 |

**Tek bir karışım değeri ile ortalama taş hedefi erişilemiyor.** Her karede taşı diğer tüm malzemelerden ayırıp yalnız taş hatasını azaltan, hedefi bilen bir seçiciye bile izin verdik. Bu koşulda S32'ye göre fark +0,003543. Her pikselde farklı karışım değerine izin verilirse ortalama erişilebilir. Ancak arch-0 (+0,002172), prism-0 (+0,005864), stair-0 (+0,003252) ve vault-0 (+0,005751) tek tek +0,001 sınırının dışında kalıyor. Bu yüzden R51 ve R52'de doğrudan uzmanı değiştirdik. Sonuç yalnız bu iki sabit uzman, bu destek biçimi ve bu açık örnekler için geçerli. [Aile ve kare kayıtları](limit.json.gz).

## Doğrudan uzmanı yeniden eğitme

R49 ölçeri ve film kolu korunur. R51 ilk altı girdiyle çalışır. R52 ek olarak sekiz komşunun sınırlı mutlak ve işaretli değişimlerini alır. Örtücünün bulunduğu ve kaldırıldığı eğitim ikizlerinde X ve T sabit kaldığı hâlde komşu farkı değişen 8.192 çift seçildi. Bu çiftlerde artık farkı cezalandırılır. Fiziksel hedef tüm eğitim örneklerinde kullanılır. S32 yalnız eğitimde, kendi düzeltmesi hedef yönünde, daha düşük hatalı, geçerli renk aralığında ve hedef değişiminin enerjisini aşmıyorsa bir ek hata sınırı sağlar. S32'nin çıktısına doğrudan uydurma yoktur. Öğrenci fiziksel hedefe daha yakınsa yardım terimi sıfır. Altı malzemede 8.192'şer örneğin sırasıyla 4.208, 5.601, 2.668, 4.215, 4.920 ve 5.372'si bu elemeden geçti.

| FP32 | ray2 hata | Metal K | Taş K | ray2 yaş 1 ileri iz | Light32 hata | Light32 yaş 2 ileri iz | Light32 yaş 2 ters iz |
|---|---:|---:|---:|---:|---:|---:|---:|
| R42 |0,031583|1,027|0,616|0,001149|0,023256|0,001921|0,000902|
| R49 |0,031507|1,033|0,611|0,000492|0,022256|0,001109|0,000200|
| R50 |0,031602|1,030|0,596|0,000119|0,024257|0,000545|0,000580|
| R51 |0,034455|1,114|0,768|0,000347|0,022131|0,001139|0,000172|
| R52 |0,034259|1,121|0,765|0,000351|0,022129|0,001136|0,000169|

R49 iki alanda da ortalama hatayı düşürdü, fakat taş kaybı arttı. R50’de ikinci yaş ileri iz R42’den %71,6 düşük. Light32'de G32'nin 0,000046 düzeyi hâlâ uzak ve toplam hata arttı. [R50 oyunu](../light50game/KULLANIM.md). R52'nin hareketli ray2 grubunda K=0,855. En kötü aile prism-0, S32'den +0,012077. R51 için aynı aile +0,012328. [R52 oyunu](../light52game/KULLANIM.md) sırasında dört ağ da aynı film uzmanını seçti. Bunlar ayrı oturumlar. Yalnız aynı oturumdaki aynı X üzerinde sayısal karşılaştırma yapılabilir. Dört aday da sekiz kontrollü hareketli yüzeyden ve her iki aktarımda [kenar sınamalarından](../geometry/evidence) geçti. Hiçbirinde fiziksel iki yönlü izler bütünüyle giderilmedi. [Ham karşılaştırmalar](../benefit) ve [yaş sonuçları](../temporal/evidence).

```sh
python3 -m factor.limit .work/limit-replay.json.gz
python3 s32/next/tutor.py
for k in r51 r52; do
    cmp ".work/lumen/factor/$k/model.lnr" "s32/next/models/$k.lnr" || exit 1
    python3 -m benefit.compare "s32/next/models/$k.lnr" ".work/$k-benefit.json.gz"
    python3 s32/next/temporal/evaluate.py --model "s32/next/models/$k.lnr" --alpha 1 --out ".work/$k-temporal.json.gz"
done
for k in r49 r50 r51 r52; do
    python3 s32/next/geometry/evaluate.py --model "s32/next/models/$k.lnr" --out ".work/$k-geometry.json.gz"
done
```

## Kesintiden devam

R50 ve R52'nin 400. adım özetleri ayrı bir dizine alındı. Sadece bu erken kontrol noktaları ve modelin sabit girdileriyle ilk çağrı R50, ikinci çağrı R52 eğitimini 1.200. adıma tamamladı. Model, Adam durumu ve Torch örnekleme sırası geri yüklendi. İki çıktı da kesintisiz üretilen sürümle bayt düzeyinde eşleşti. Üçüncü çağrı iki eğitimi de atladı. [İşlem sırası ve özetler](restart.json).

## Oyun kolunun karşı kontrolü

[Ek oturumda](../force52/KULLANIM.md) R52 normal çalıştı. Ayrı CPU çağrılarında aynı X'e yalnız doğrudan uzman uygulandı. R52'nin yeni doğrudan uzmanı eski R49 uzmanından daha düşük hata üretti. İki uzman da normal seçimden daha çok hata yaptı. Tek lambalı L hataları normal R52 için 0,006819, zorlanan R49 ve R52 için sırasıyla 0,031647 ve 0,029252. Bu deneyin hiçbir ayarı oyun paketine eklenmedi.
