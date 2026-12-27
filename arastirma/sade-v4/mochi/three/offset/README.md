# Bir kare bekleme ile aynı açılışı karşı yuvada ölçme

[Sekiz karelik deneyde](../COHORTS.md) ilk açılan yedi konum grubunun tamamında Spar'ın şerit yönündeki izi V3'ten yüksek çıktı. Bu ek çalıştırıcı, başlangıçta şeridi bir kare tutar. Sonra aynı hareket dizisini verir. Şeritsiz eşte aynı süre beklenir. Gösterim programı, shader, ağ ve çekirdek kodu değişmez.

| Yeni kare t | Önceki görüntü k | Şeridin sol ucu | Şeritte yatay hareket | Ağ yuvası |
|---|---|---|---|---|
| 0 | 0 | 32 | 0 | 0 ve 1, sıfırlama |
| 1 | 0 | 32 | 0 | 1 |
| 2 | 1 | 40 | −8 | 0 |
| 3…8 | 2…7 | 48…88 | −8 | 1, 0, 1, 0, 1, 0 |

Kareler sıfırdan sayılır. İlk dokuz karede k = max(0, t−1). Şerit x = 32+8k…55+8k, y = 21…299. Dışarıda ve şeritsiz eşin tamamında hareket sıfır. Yeni kare 1…8'in RGBA8 ve RG16F girişleri özgün kare 0…7 ile birebir aynı olmalı. Şeridin ilk hareketi t=2'de. Her ilk açılan grup 8 × 269 piksel, y = 26…294. Aynı konumda etkin yuva değişirken birikmiş geçmiş, ağın tohum sayacı ve ilk konumda örtülü kalma süresi de değişebilir. Dolayısıyla tek başına yuva nedenselliği veya oyunda görünürlük çıkarılamaz.

## Derleme ve CPU kontrolü

[Üretici](build_offset.py), [önceki toplu deneyin](../../batch/README.md) doğrulanmış C++ kaynağını kullanır. Aynı üç çekirdek nesnesi ve derleme bayraklarıyla yalnız yeni sunucuyu bağlar. [Derleme kaydı](build.json) kaynakları ve ikilileri tanımlar. `trained_offset` SHA-256 özeti `3c59e13011351a4aee49c5d5009e50ef53ebc2c9d8dab0d3b154b08fc10a998d`. Çocuk süreç başına 500.000.000 bayt adres alanı sınırında derleyici tepe belleği 189.532 KiB ölçüldü.

[Bağımsız CPU denetimi](offset_inputs.py) Vulkan'a bağlanmayan `check_inputs` ile aynı iki C++ döngüsünü çalıştırır. Ayrı bir Python üreticisi 32 × 32 duvar dokusunu döşeyip şerit satırlarını değiştirir. Özgün ve beklemeli, şeritli ve şeritsiz toplam **34 karede iki düzlem de bayt bayt eşleşti**. [Girdi özetleri](inputs.json) kare başına ayrı kimlik içerir. Yedi CPU testi geçti. Bu adımlar gerçek ağın başarısı hakkında sonuç vermez.

```bash
cd /workspace/sade/arastirma/sade-v4/mochi
source /workspace/scratch/env.sh
lab=/workspace/scratch/mochi40
# Yalnız ilk kez, offset41 henüz yokken
# taskset -c 0 nice -n 18 python3 -B three/offset/build_offset.py "$lab"
export TMPDIR="$lab/offset41"
taskset -c 0 nice -n 18 python3 -B three/offset/offset_inputs.py "$lab"
(cd three/offset && taskset -c 0 nice -n 18 python3 -B -m unittest -v test_offset)
```

## Ayrı ağ koşusu

[Başlatıcı](offset.py) varsayılan olarak yalnız doğrular. Aşağıdaki örnek **gerçek ağı çağırır**. Yeni deneme adı gerekir. Aynı veriyi sonradan doğrulamak için `--execute` kaldırılır. Small ayrı deney adıyla seçilir. Tekrar için iki yöntem ve iki eş farklı etiketlerle aynı komuta yeniden eklenebilir.

```bash
export LD_LIBRARY_PATH="$lab/deps/root/usr/lib/x86_64-linux-gnu:/workspace/scratch/lavastudy/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
ulimit -c 0
python3 -B three/offset/offset.py "$lab" silver offset_a \
  --job v3 3 stripe orig --job spar 3 stripe candidate \
  --job v3 3 bare oldbare --job spar 3 bare newbare --execute
```

Her yöntem ve güç için olay ve eş sayısı aynı olmalı. Özel sürücü ve ısınmış önbellek, bellek ve Wave32 kayıtları, model, 43 shader dosyası ve doğrulama katmanları denetlenir. Her blok yeni Stage ve görüntülerle başlar. Yalnız t=0 sıfırlanır. Her blokta 10 çağrı, 8 geçmiş tüketimi, çağrı başına Small için 77 veya Silver için 153 gönderim ve iki uçta sıfır canlı özellik gerekir. Günlükte her kare için `source frame=2 original=1 reset=0` benzeri bir satır ve tek tek ağ çağrıları bulunur. Yeni giriş izi GPU'ya aktarılmadan önce satır dolgusu atılarak yazılır.

`$lab/offset41/offset_a` altında her etiket için `.rgba` 3.686.400 bayt, `.rgba.inputs` 7.372.800 bayt (her karede önce RGBA8, sonra küçük uçlu RG16F) ve `.log` oluşur. Toplu `launch.json`, `run.log`, `status` ve `record.json` da denetlenir. Giriş izinin her baytı CPU denetimine uymalı. Aynı blok yinelenirse çıktı özetleri ve sayımları eşleşmeli. Şeritli çıktı kendi şeritsiz eşiyle aynı olamaz.

[Önceki çözümleyiciye](../cohorts.py) 9 × 320 × 320 × 4 dizinin `rgba[1:, :, :, :3]` kesitini olay ve eş için ayrı verin. Çözümleyici içindeki açılış ve gözlem zamanına yeni dosya konumu için bir eklenir. Yaş ve ekran adresi değişmez. Dört dosyanın da aynı modelde ve aynı güçte doğrulanmış dokuz kareli koşudan gelmesi gerekir. Önceki sekiz kareli olaysız eş yeni olaydan çıkarılmamalı.

## İki ayrı süreci birlikte denetleme

[reopen.py](reopen.py) iki ayrı çalıştırmada alınan her bloğun komutlarını, girdi ve çıktılarını başlatıcıyla yeniden doğrular. Her karşılıkta günlük süresi dışındaki ölçümlerin ve bütün renk baytlarının aynı olması gerekir. Ölçüm için gecikmeli koşunun ilk karesi atılır. 1–8 arası fiziksel karelere 0–7 arası geometri uygulanır. En yüksek hata konumundaki kareye bir eklenince gerçek zaman dizisindeki kare bulunur. İlk açılma gecikmeli dizide 2. fiziksel karedir. Aynı yaştaki karşıtlıklar [ilk denemeyle](../COHORTS.md) karşılaştırılır. İkinci bağımsız koşu olmadan sonuç dosyası üretilmez.

```bash
cd arastirma/sade-v4/mochi/three/offset
python3 -B -m unittest test_reopen test_offset
for m in small silver
do
  for t in a b
  do
    python3 -B offset.py "$lab" "$m" "shift${m}${t}" \
      --job v3 3 stripe orig --job spar 3 stripe candidate \
      --job v3 3 bare oldbare --job spar 3 bare newbare --execute
  done
  python3 -B reopen.py "$lab" "$m"
done
```
