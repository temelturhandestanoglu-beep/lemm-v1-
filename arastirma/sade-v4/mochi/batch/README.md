# Tek çalışma zamanında sekiz karelik ayrı deneyler

Amaç aynı modelin ağır kurulumunu bir kez yapmak ve sonuçları [ayrı süreç denetimleriyle](../GRAPH.md) karşılaştırmak. **Ana koşu değişmedi.** Derleme ve altı CPU testi tamamlandı. Silver 3,00 için [ilk üç blok](proofa.json), [bağımsız kayıtlarla birebir eşleşti](proofa-verified.json). V3, Spar, V3 sırasındaki 24 karenin RGBA8 baytları ile komut ve geçmiş sayıları aynı çıktı. Bu kontrol diğer güçleri, ters sırayı, şeritsiz sahneyi, Small ağını veya bir hız kazancını doğrulamıyor. Aşağıdaki komutta kayıtlı deneyin adı `proofa` idi.

## Durum ayrımı

[Üretici](build_batch.py) mevcut özel `large/build/trained.cpp` dosyasının özetini denetleyip yeni bir kaynak türetiyor. Aynı `nr_runtime.o`, `nr_native_plan.o` ve `nr_renodx.o` bağlanıyor. [Kayıtta](build.json) kaynak, nesne ve program SHA-256 değerleri var. Çalıştırılabilir dosya `/workspace/scratch/mochi40/batch/trained_batch`, özeti `9ab7fc756fe1f1f0a86ff99a2bc0d22f32ec6c96f53fb29282dbfa370ae52693`.

Her süreçte bir llvmpipe aygıtı, bir Wave32 denetimi ve bir Small veya Silver çalışma zamanı var. Her blokta yeni Stage, renk ve hareket görüntüleri, iki yeni özellik geçmişi ve sıfırdan başlayan sekiz kare var. Sadece `reset` verilmesi çekirdekte önceki pariteyi ve özellik görüntüsünü bırakabilir. Her gönderimde kuyruk bekleniyor. Son kareden sonra komut tamponu sıfırlanıyor, `release_feature(1)`, `release_feature(2)` ve `forget_history()` çağrılıyor. Başta ve sonda canlı özellik sayısı sıfır olmalı. Çekirdek kullanılmayan bazı görüntüleri gecikmeli serbest bırakıyor. Model ağırlıkları, ağın çalışma alanı ve sürücü önbelleği ortak kaldığından geçmişin sızmadığını ancak çıktı karşılaştırması gösterebilir.

İlk kare yuva 0 ve 1 için sıfırlama açık ve geçmiş tüketimi yok. Sonraki yedi kare 1, 0, 1, 0, 1, 0, 1 sırasında tek çağrı ve tek geçmiş tüketimi gerektiriyor. Her çağrı Small için 77, Silver için 153 gönderim içeriyor. Her blok sonunda 9 çağrı, 7 geçmiş ve 3.276.800 bayt RGBA8 gerekiyor.

## Kullanım

İşlem dizini `arastirma/sade-v4/mochi`. Derleme komutu yalnız henüz `$lab/batch` yoksa kullanılır. Mevcut dizinin üzerine yazılmaz.

```bash
source /workspace/scratch/env.sh
lab=/workspace/scratch/mochi40
export LD_LIBRARY_PATH="$lab/deps/root/usr/lib/x86_64-linux-gnu:/workspace/scratch/lavastudy/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
ulimit -c 0
# İlk kurulumda
# taskset -c 0 nice -n 12 python3 -B batch/build_batch.py "$lab"
export TMPDIR="$lab/batch"
(cd batch && taskset -c 0 nice -n 12 python3 -B -m unittest -v test_batch)
```

Aşağıdaki örnek **gerçek ağı çalıştırır**. [Başlatıcı](batch.py) sürücü ve LLVM kimliğini, dalga ve bellek kayıtlarını, ağırlıkları, 43 dosyalık her shader dizinini ve doğrulama ayarlarını denetler. Özel sürücünün ortak `$wd/cache` dizini zorunlu. Her denemede ayrı bir model kökü kopyalanır. Yalnız kontrol için `--execute` kaldırılır. `--match` önceki bağımsız kayıt dizinini bir blok etiketiyle eşler.

```bash
wd="$lab/large/wave-2eb220aef4dd605d"
python3 -B batch/batch.py "$lab" silver short01 \
  --job v3 3 stripe orig --job spar 3 stripe alt --job v3 3 stripe repeat \
  --match orig="$wd/silver-v3-c" --match alt="$wd/silver-spar-event" \
  --match repeat="$wd/silver-v3-c" --execute
```

Yeni deney adı ve blok etiketleri küçük harf, rakam ve alt çizgi kullanır. Her `--job` sırasıyla yöntem, tam güç (1, 2 veya 3), sahne (`stripe` veya `bare`) ve benzersiz etiket alır. Yöntemler önceki [derleme](../build.py) ve [ek çiftler](../pairs41.json) ile sınırlı. Yerel C++ programı bağımsız yolları da kabul eder. `trained_batch ROOT small|silver SHADERS POWER SCENE OUT.rgba [SHADERS POWER SCENE OUT.rgba ...]`. Bu arayüzde ortam ve SHA denetimlerini çağıran sağlamalı.

## Günlük ve eşlik

Örnek Silver blok biçimi aşağıda kısaltıldı. Süreç sonu başarı satırı tüm bloklardan ve aygıt kapanışından sonra gelir.

```text
BLOCK_BEGIN index=0 strength=3 scene=stripe frames=8 live=0
Sade slot=3 strength=3
scene=stripe
call frame=0 slot=0 reset=1 history=0 dispatches=153
call frame=0 slot=1 reset=1 history=0 dispatches=153
frame=0 calls=2 dispatches=306 cumulative_history=0 changed=... R=.....
...
BLOCK_END index=0 calls=9 history=7 live=0
...
TRAINED_BATCH_PASS blocks=3
```

`$lab/batch/short01/` altında `launch.json`, `run.log`, `status`, her blok için `ETİKET.log`, `ETİKET.rgba` ve bütün blokların `record.json` özeti oluşur. Karşılaştırma çıktısı standart çıktıya yazılır. Eski yöntemin, gücün, sahnenin, adımların, tam kare SHA'larının ve doğrudan her RGBA baytının eşliği denetlenir. Fark varsa `changed_frames` ve `changed_rows` raporlanır, süreç başarısız olur. `unpaired` altında kalan bloklar için eşlik sınanmamıştır. V3 → aday → V3 sırası, ters sıra, olaysız eş, iki model ve farklı güçler ayrı kontrol edilmeden bu teknik ana ölçümlere taşınmamalı.

## Farklı sıralama ve üç güç

[Small beş blok kaydı](proofb.json) ve [ayrı süreçlerle karşılaştırması](proofb-verified.json) 40 karenin her birinde aynı RGBA8 baytlarıyla aynı sayaçları verdi. Spar 3,00 şeritsiz, V3 2,00, V3 1,00, Spar 3,00 şeritli ve V3 3,00 sırasıyla çalıştırıldı. Her blok geçmişi sıfırlıyor. Bir bloktan ötekine geçiş, oyuncunun güç ayarını değiştirdiği canlı geçişi temsil etmiyor. Silver 24 ve Small 40 karenin eşliği yeni görüntü kalitesi örnekleri olarak sayılmadı.

```bash
wd="$lab/large/wave-2eb220aef4dd605d"
python3 -B batch/batch.py "$lab" small proofb \
 --job spar 3 bare altbare --job v3 2 stripe medium --job v3 1 stripe soft \
 --job spar 3 stripe alt --job v3 3 stripe hard \
 --match altbare="$wd/small-spar-twin" --match medium="$wd/p2-small-v3-power" \
 --match soft="$wd/p1-small-v3-power" --match alt="$wd/small-spar-event" \
 --match hard="$wd/small-v3-c"
```
