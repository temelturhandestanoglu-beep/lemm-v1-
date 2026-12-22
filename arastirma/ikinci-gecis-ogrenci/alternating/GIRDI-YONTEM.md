# Sıralı ölçümün girdisi ve geçmişi

22 Aralık 2026 · Yalnız araştırma · Güç 2,00 · Otomatik maske açık

Bu deneyde eğitim, ağırlık güncellemesi ve sınavdan eşik seçimi yapılmadı. 486 parametreli ağ bu akışta yok. Dondurulmuş büyük ağ kontrolleri [katsayı](../large/fit.json) ve [57 parametreli kazanç](../large/gain.json). Eski [deneydeki](TEKRAR.md) on sınav dizisinin görüntüsü, hareketi ve üç Gerçek 2 kaydı yeniden kullanıldı. Yeni birleştirme yöntemine veri verecek kısım [input_gate.py](input_gate.py) içinde.

## Ölçüm ve ekran birbirinden bağımsız

- `x` normalleştirilmiş SDR RGB. Gerçek 2 her karede önce P1, sonra P2 üretir. A = P1 − x, B = P2 − P1. Her geçişin kendi ham geçmişi vardır. Gerçek 1 kontrolü aynı P1'i kullanır.
- Sıralı ölçüm Claude'un [83959ac6](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/83959ac680bdce95a398d5eb0613af9cbefc3959/arastirma/claude-ogrenilmis-gecis) sayacını izler. t=0'da iki geçmişi kurmak için iki çağrı yapılır. Sonra B1, A1, B2, A2 biçiminde kare başına bir çağrı yapılır. Toplam 10 karede 11 çağrı olur. İlk B çağrısının geçmişi B0, sonraki çağrıların geçmişi aynı yuvanın iki kare önceki ham çıktısıdır. Sayaç pikselin türü değiştiğinde de o yuvaya aittir. Referansların ve diğer deney kollarının çağrıları bu sayıya dahil değildir.
- t=0 başlangıç çıktısı ölçüme girmez. `combine` dizinin bu konumunda yalnız P1 döndürür. İlk ölçüm t=3, son ölçüm t=9. A ve B geçmişleri ekrandaki düzeltmeyi hiçbir zaman okumaz. `old_t` yalnız yerel dizilerde önceki deneyin t=0'da tek çağrı ve t tohumlu eski örneğidir.
- Çift karede `m = N(x) − x`. Tek karede `z = clip(x + g × taşı(m_önceki))` ve `m = N(z) − z`. Çekirdekte g=0, güvenilir alanda g=1. 4 ve 8 pikselde dışa doğru Öklid uzaklığı / genişlik değeri 0–1'e kırpılır, `v²(3−2v)` uygulanır. Sıfırıncı genişlik sert sınırdır. Tek karede g=0 olan piksel A olarak işaretlenir. Yakın çevredeki B girdileri ve B geçmişi nedeniyle bu ölçüm temiz P1'e eşit olmak zorunda değildir.
- `raw` bütün tek karelerde g=1. `input0/4/8` yalnız ağın girdisini değiştirir. Bu dört kontrolün ekranı `clip(x + m + taşı(m_önceki))`. `type0/4/8` aynı ham ölçümleri kullanır. Tek karede diğer katkı `g × taşı(m_önceki) + (1−g) × k × m`. Çift karede `taşı(g_önceki × m_önceki) + taşı(1−g_önceki) × k × m`. Doğrusal örnekleme öncesinde türle çarpılması A'nın B kanalına karışmasını önler. k = 0,676693856716156. Yumuşak bantta g, B'nin karışım payı için bir varsayımdır. Ağ doğrusal çalışmak zorunda değildir.
- `_H` bütün bu kolların ayrı tekrarlarıdır. İki yuvada da yeni piksellerin hizalanmış geçmişine o anki ağ girdisi konur. Geçmişin geri kalanına dokunulmaz. Bu yerel işlem ağın son zamansal karışımını devre dışı bırakmaz. Değişen çekirdekte aynıdır, 4/8 genişliği yalnız g'ye uygulanır.
- Claude ekran birleştiricisi için `captures` dönüşü genişlik başına işaretli `m[t,y,x,c]`. `combine` sırasıyla kırpılmış ekranı, toplama öncesi diğer katkıyı ve `beta[t,y,x,1]` B payını verir. A payı `1−beta`. Ekranın öğrendiği çıktı geçmişe verilmez. `input` ve `type` arasında ağ ölçümü birebir aynıdır.

## Veri ve farkların kaynağı

Ortak diziler [diziler.py](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/83959ac680bdce95a398d5eb0613af9cbefc3959/arastirma/claude-ogrenilmis-gecis/sinav/diziler.py) ile üretildi. Dört kaynağın dosya özetleri ve sekiz dizinin hem x hem mv dizilerinin SHA-256 değerleri denetlendi. Üretici uzay istasyonu için uyarı veriyor. İki doğrulama da başarıyla bittiği için bu diziler ayrıca raporlandı. Eksik beşinci kaynağın yerine sahte bir görsel konmadı. Ortak kaynakların hiçbiri eğitime veya ayar seçimine girmedi.

- Ortak 640×384 dizilerde hareket geriye doğru, ayrık katkı taşıması çift doğrusal ve ekran dışında sıfırdır. İki karelik alan ardışık iki hareketten hesaplanır. Geçmiş beş örnekli Catmull–Rom ile hizalanır. Öğretmenin iç geçmişi FP16 çıkışı saklar. Kübik örneklemede küçük taşmalar olabildiği için dışarıdaki P1 ve P2 renkleri puanlamadan önce 0–1'e kırpılır. Model girdisine renk koruma veya ürün son işlemesi uygulanmaz.
- Ortak olay maskesi hareketle hizalanmış kaynakta kanalların mutlak fark ortalaması 10 kodu aşan veya ekran dışından gelen piksellerdir. Beyan edilen mantık aynı olsa da PyTorch ve OpenCV örnekleme ve kenar yuvarlaması farklıdır. `remap_new` aynı sonuçları ayrıca OpenCV INTER_LINEAR ve sıfır dolgu maskesinde puanlar. Bu ek maske ağa girmez. `published.max_share_gap` yayımlanan kare oranlarıyla en büyük mutlak farktır.
- Yerel 256×256 dizilerde tam sayılı, sarılan koordinatlar ve tam katman hareketi kullanılır. Yeni açılma veya hızlı aydınlatma değişimi önceki çalışmanın `age==1` maskesidir. Bu maske gerçek bir oyun dedektöründen daha fazla bilgi taşır. İki grubun sonuçları birbirine eklenmez.
- Özgün büyük Silver ağı, `dlssnr.bin` özeti `2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd`. Bu CPU uygulaması ağ uzayında hesaplar. Claude yazılımsal Vulkan ve ürünün B girdisindeki kısmi güven azaltmasını kullandı. Biz istenen doğrudan formülü ölçüyoruz. Aynı kaynak ve harekette farklı öğretmen yürütmelerinin sonuçları ayrı tutuldu.

## Puanlar nasıl okunur?

Ana ölçü `mean((M−R1) × (M−R2))`. İki artık da önce 255 ile çarpılır. RGB çarpımlar ve toplamlar float64, bölge havuzlaması örnek sayısına göredir. R1 ve R2 tohumları t+1009 ve t+2027. Her iki akış kendi geçmişini sıfırdan kurar. Yöntem ve R0 bu tohumları kullanmaz. Bağımsız referans gürültüsü beklenen değerde elenir. Yöntemin rastgeleliği ve ortak yanlılıklar kalabilir. İşaretli puan korunur, pozitif değilse dB boş kalır. R1–R2 ölçümü bir tavan değildir.

| Alan | Tanım |
|---|---|
| `frame_dB`, `screen`, `cross_dB` | Sırasıyla geleneksel R0 PSNR'larının kare ortalaması, iki ayrı referansla tam kare çapraz hata, bu hatanın dB karşılığı. Günlüklerin karşılaştırması ilk sütundadır. |
| `new`, `stable`, `recent` | Olay anındaki pikseller, o anda olay dışı, son 1–6 kare. Ortak dizilerde yaş çift doğrusal taşınıp yuvarlanır. `odd/even` ilk bölgeyi tek ve çift kareye böler. |
| `A`, `B`, `mix` | Sırasıyla beta=0, beta=1 ve ara değerlerde o anki ölçümün hatası. Hedef `(1−beta)A + beta B`. Aynı maskede B'nin yerini A aldığında B örneği kalmaz. Boş hücreye sıfır yazılmaz. |
| `carried`, `supplied` | Önceki ham ölçümün geleneksel takvimde beklenen eksik katkıya hatası ve fiilen eklenen diğer katkının `beta A + (1−beta)B` hedefine hatası. `measure` ölçülen kısmın hatasıdır. Kovaryans ve kırpma nedeniyle terimler doğrudan toplanamaz. |
| `_new`, `_odd`, `_even` | Katkı puanlarında olay çekirdeği ve bunun tek/çift alt kümeleri. `next_even` tek karedeki olayın hemen sonraki kararlı çift kareye taşındığı piksellerde ekran hatasıdır. |
| `chroma`, `biasR/G/B` | R−G ve B−G farklarının çapraz hatası ve iki referansa göre ortalama işaretli kanal sapmaları. Algısal renk uzaklığı ölçülmedi. |
| `seam`, `spot` | Tek karelerde olay sınırını kesen yatay ve dikey çiftlerin artık gradyanı ve sınırın iki yanında 4 piksel içinde 7×7 ortalama artığın çapraz hatası. `measure_` ölçülen katkıyı, `net_` ağ çıkışını hedef `x+A+beta B` ile sınar. Öneksiz alan ekrandır. `outside_1_4/5_8` olay dışı iki banttır. |
| `flick`, `flick_recent`, `flick_stable` | Hareketle hizalı iki artık için ayrı ayrı `(e[t]−2e[t−1]+e[t−2])/4` hesaplanır ve çarpılır. Tam ters fazlı ±a sinyalinde a². Diğer hızlı değişimler de bu ölçüye girer. |
| `trail` | Yerel 20, 21 ve 24 dizilerini öndeki nesne olmadan yeniden oynatma. Aynı yönlendirme maskesiyle, açılan piksellerde nesneli ve nesnesiz Gerçek 2 artıklarının farkının çapraz hatası. Genel ton ve çevre yanıtı da etkileyebilir. |
| `gate_reveal.json` | Üreticiden yalnız denetimde geri alınan derinlik katmanı. Önceki konumda ön plan payı >0,999 olup şu an arkada kalan yüzeyler. İlk üç yaş için ayrı ölçüm. `towards_old` eski nesne rengine doğru ortalama işaretli artık, `axis` bu eksendeki çapraz hata. Kaynak farkının RGB RMS değeri >10 kod. |
| `gate_follow.json` | Tek karede olay, sonra iki sağlam adım. `follow_pure_B` sekiz piksel genişliğinde bile g=1 olan ortak kümede gerçek B ölçüm hatasıdır. `edge_cross_over25` sınır çiftlerinde üç kanallı çapraz gradyan hatası 25 kod² üzerindeki paydır. Görülür piksel yüzdesi sayılmaz. |

## Yeniden çalıştırma

Çalışma dizini `arastirma/ikinci-gecis-ogrenci`. [CPU ortamını](../REPRODUCE.md) kurun. Python 3.12.16, CPU PyTorch 2.16.0, NumPy 2.3.5 ve SciPy 1.17.0 kullanıldı. Üretim için OpenCV 5.0.0 ve NumPy 2.5.3 ayrı ortamdaydı. Puanlama için OpenCV de gerekir. `CLA` yukarıdaki sabit commit'in araştırma klasörü, `SOURCES` doğrulanmış görsellerin özel dizini. Sil baştan tekrar için her seferinde boş bir `D` kullanın. Ara dosyalar önbelleğe alınır.

```bash
export OPENBLAS_NUM_THREADS=1
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
D=local/girdi
mkdir -p "$D"
python -m pytest -q alternating/test_gate.py
"$GEN_PYTHON" "$CLA/sinav/diziler.py" --kaynak "$SOURCES" --cikti "$D/clips"
python -m alternating.capture "$NR_BIG" local/alt test
python -m alternating.capture "$NR_BIG" local/alt paired
args=("$D" --cla "$CLA" --clips "$D/clips" --local local/alt --names witcher3 satranc kar alien)
python -m alternating.gate_run "${args[@]}" --weights "$NR_BIG"
python -m alternating.gate_score "${args[@]}"
python -m alternating.gate_report "${args[@]}" --out "$D/out"
python -m alternating.gate_reveal "${args[@]}" --sources "$SOURCES" --out "$D/out/gate_reveal.json"
python -m alternating.gate_follow "${args[@]}" --out "$D/out/gate_follow.json"
```

Aynı SHA-256 değerli World at War dosyası mevcutsa `--names` sonuna `waw_renk` eklenebilir. Yerel test ve eşlenmiş tekrar kayıtları hazırsa iki `capture` komutu atlanabilir.

İsteğe bağlı işlemci hızlandırması yalnız AVX-512F/DQ/BW destekli x86 işlemcide kullanılabilir. Derlemeden sonra `gate_run` komutuna `--accelerated` eklenir. Süreç içindeki öğretmenin hesap sırası küçük bloklara ayrılır. Bu deneyde standart ve hızlandırılmış yollar birlikte kullanıldı. S0 Witcher 3 başlangıç karesinde iki geçişte toplam 1.474.560 FP16 kanal değeri standart önbellekle bit düzeyinde eşleşti. Her işlemcide veya her karede özdeşlik iddiası yok.

```bash
g++ -shared -fPIC -std=c++17 -march=native -ffp-contract=off -O3 -fopenmp alternating/fast.cpp -o alternating/fast.so
python -m alternating.smoke_fp "$NR_BIG" "$D/clips/S0.npz" "$D/S0_witcher3_0.npz"
```

Özel görüntü, ham çıktı, çalıştırılabilir dosya ve Mochi ağırlıkları çalışma dalında tutulmaz.
