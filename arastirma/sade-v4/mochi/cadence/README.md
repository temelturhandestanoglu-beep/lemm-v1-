# Kaynak kare hızı ve gerçek kare üretimi

[scene.py](scene.py) Small ve Silver için **yapay sahne girdisi** hazırlar. Ağ veya sürücü çalıştırmaz. [capture.py](capture.py) ayrı bir kayıt okuyucusudur. Gerçek 30 + 2× kaydı sağlanmadan üretilmiş kare sonucu yoktur. Doğal 60 Hz girdileri 30 + 2× ölçümü yerine kullanılamaz.

## Bir saniyenin altı örneklemesi

Her hızda iki akış vardır. Olayda üstte yürüyen ve altta ters yöne koşan iki temsilî silüet bulunur. İkizde ikisi de yoktur. Duvar, kamera, aydınlatma ve hareket vektörü bozma düzeni aynıdır. [inputs.json](inputs.json) bütünü ve tek tek kareleri SHA-256 ile sabitler. `frames` satırları zaman tiki, kamera konumu, duvarın gerçek geri hareketi, yeni açılan piksel sayısı ve iki karenin özetleridir. Konum ve hareket birimi pikselin 1/16’sıdır.

| Kaynak FPS | Bir akışta kare | İki akışta MiB | Tam açılan piksel | Parlamada açılan | Hatalı MV ile açılan |
|---:|---:|---:|---:|---:|---:|
| 24 | 24 | 37,5 | 64.390 | 2.942 | 24.772 |
| 30 | 30 | 46,875 | 68.393 | 5.282 | 25.396 |
| 45 | 45 | 70,3125 | 73.305 | 5.690 | 27.173 |
| 48 | 48 | 75 | 73.484 | 5.168 | 27.685 |
| 60 | 60 | 93,75 | 74.658 | 5.620 | 27.508 |
| 90 | 90 | 140,625 | 68.506 | 5.093 | 25.067 |

Zaman aralığı [0, 1) saniyedir. Saniyede 720 tik kullanılır. Kaynak kare `i` için zaman `i/FPS` saniyedir. Aynı fiziksel zamanda görüntü içeriği birebir eşleşir. Hareket vektörü her hızda bir **önceki kaynak karesine** baktığından farklı olabilir. Örnek sayısı ve alt piksel örtüşmesi değiştiği için tablodaki ham sayılar kalite karşılaştırması değildir.

- Kamera ilk 200 ms boyunca sağa 90 piksel/sn ilerler. Sonraki 200 ms’de yavaşlar, 400–600 ms arasında durur. Ardından sola 120 piksel/sn döner ve 800 ms’de aniden durur. `phase(k)` bu aralıkları sırasıyla `pan`, `brake`, `rest`, `reverse`, `halt` diye ayırır. Durma anındaki ilk örnek önceki hareketi kapsayabilir.
- Üstteki silüet duvar üzerinde sağa 209, alttaki sola 352 piksel/sn ilerler. Kol ve bacaklar farklı frekanslarda salınır. Dört adet 80 satırlık bant sırasıyla koyu düz duvar, koyu sert doku, çapraz ince tel örgü ve parlak kenarlardır. Dünya x konumu 105–219 aralığındaki duvar, kamera dururken [336, 384) tik boyunca 66,67 ms aydınlanır. Üst sınırlar hariçtir. Renkler RGB kodları üzerinde işlenir.
- `frames(fps)` sırayla `(event, bare, masks)` verir. İki akışta da başlıksız C sıralı `[FPS,2,320,320,4]` bayt düzeni kullanılır. Düzlem 0 RGBA8, alfa 255. Düzlem 1 küçük uçlu iki FP16 piksel hareketidir. Önceki adres şimdiki konuma (dx,dy) eklenerek bulunur. Bu sınavda dy sıfırdır. İlk karede iki akışın da vektörleri sıfırdır. Yükleme tarafı normalizasyonu iki eksende 1/320 olmalıdır. Mevcut 640 × 384 çalıştırıcısı bu boyutu doğrudan kabul etmez.
- Her yüzeyin yerel satırları 24–39 arasında yatay harekete 6,5 piksel eklenir, 56–71 arasında vektör silinir. Diğer satırlarda doğru vektör kullanılır. `correct`, `wrong`, `zeroed` uygulanan işlemi gösterir. `bad_event` ve `bad_bare` gerçekten yanlış hale gelen vektörleri seçer. Gerçek hareket zaten sıfırken silmek hata üretmez. Karma kenarda en az yarı örtünün hareketi öne aittir. Bu düzen belirli satırlarla bağlantılıdır. Tek başına neden ya da tüm oyunlardaki yaygınlık tahmini sağlamaz.

### Açılma ve alt kümeler

Maskeler 320 × 320 mantıksal dizilerdir. Ölçüm için dıştan beş piksel ayrılır. `visible` örtüsüz, `mixed` kısmi, `occluded` tam örtülü piksellerdir. Bir önceki silüet aynı duvar konumuna **gerçek kamera konumu** ile yeniden çizilir. `opened` önceden tam kapalı ve şimdi tamamen açık pikselleri, `edge_open` önceden kısmen kapalı ve şimdi tamamen açık olanları seçer. Bozuk hareket bu sınıflandırmaya girmez. Görünür alanda olay ve ikiz hem renk hem hareket bakımından özdeştir.

`walker` ve `runner` ilgili yarıları, `dark_wall`, `dark_texture`, `wire_field`, `bright_field` yüzeyleri seçer. `fine` tel veya parlak çizgiye dokunan örnekleri, `flash` anlık ışığın eriştiği iç alanı belirtir. Örneğin `masks["opened"] & masks["wire_field"] & masks["fine"]` yeni açılmış tel ayrıntısıdır. `opened_intersections` her maskenin tam açılmalarla kesişimini sayar. Örtücü ve bozuk vektörlü alanlar dışında kalan uzamsal etkiler de ağ yanıtına girebilir.

## Tekrar

```sh
source /workspace/scratch/env.sh
cd /workspace/sade/arastirma/sade-v4/mochi/cadence
taskset -c 0 nice -n 19 python3 -B -m unittest -v test_cadence
taskset -c 0 nice -n 19 python3 -B scene.py --verify
```

Doğrulama dosya üretmez. Gerekirse yalnız bir çift için `scene.py --export 30 --out /workspace/scratch/mochi40/cadence/pair30` yeni dizine `event.raw` ve `bare.raw` yazar. Yeterli depolama yoksa `frames` üzerinden akış halinde okuyun. İki düzlem birlikte tek karede 819.200 bayt tutar. İlk sabitlemede altı hız toplam 594 kare ve yaklaşık 35 MiB azami süreç belleğiyle işlendi. Bu süre veya bellekten ağ ya da oyun performansı çıkarılamaz.

## Gerçek 30 + 2× kaydını doğrulama

```sh
taskset -c 0 nice -n 19 python3 -B capture.py /veri/kayit.json --sha256 "$KAYIT_SHA256"
```

Her yöntem, güç, ağ ve olay/ikiz için ayrı, bağımsız olarak özeti kaydedilmiş bir JSON gerekir. Görüntülerde veya zaman dizisinde boşluk doldurulmaz.

| Alan | Sözleşme |
|---|---|
| `schema`, `real_capture` | `cadence-capture-1`, `true` |
| `capture_id`, `provider`, `method` | Kayda, üretim sağlayıcısına ve yönteme ait boş olmayan kimlikler |
| `role`, `input_sha256` | `event` veya `bare` ve bu akışın **30 Hz** ham girdi özeti |
| `model`, `strength` | `small` veya `silver` ve metin olarak 1–3 arası çeyrek güç, örneğin `"1.5"` |
| `source_fps`, `multiplier`, `size`, `format` | 30, 2, [320, 320], `RGBA8` |
| `origin_ns` | Ortak tekdüze saatte bir saniyelik pencerenin başlangıcı |
| `provider_trace`, `source_rgba`, `presented_rgba` | Her birinde aynı dizindeki ayrı dosyanın `file` adı ve `sha256` özeti. Sırasıyla sağlayıcı izi, üretim öncesi 30 kaynak kare, sunulan 60 kare |
| `frames` | Gerçek izden aktarılmış 60 sıra. Her satırda ardışık tamsayı `present_id`, artan tamsayı `time_ns`, tek karenin `sha256` özeti ve açık `kind` etiketi. Kaynakta `source` ve 0–29 `source_index`, üretilmişte `generated` ve kaynak indisi yok |

İki RGBA8 kaydı kayıpsız ve opak olmalıdır. Tam bir saniyelik kesitte 30 kaynak ve 30 üretilmiş kare dönüşümlü bulunmalıdır. İlk etiketin türü tahmin edilmez. Kaynağın sunulmuş hali aynı indeksli özgün kareyle bayt bayt karşılaştırılır. Doğrulayıcı iki zaman dizisini ayrı döndürür. Sağlayıcı izinin dosya özetini denetler. Özel sağlayıcı biçimini çözmez ve etiketlerin gerçekten donanımdan çıktığını tek başına kanıtlayamaz. İz kaynağının doğrulanması ayrıca gerekir. Bu çalışmada gerçek FG kaydı yoktur. Testler etiketler ve zaman damgalarıyla sınırlıdır, yapay ara kare içermez.
