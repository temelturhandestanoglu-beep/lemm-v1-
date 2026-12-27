# S0 ve S1 için Mochizuki girişleri

[scene_host.py](scene_host.py) dosyaları hazırlar, C++ giriş okuyucusunu ve güç ayarlarını sınar. İki kümede de **witcher3, satranc, kar** dizileri bu sırada yer alır. Her biri 640 × 384 boyutunda on karedir. Hazırlık sırasında Vulkan aygıtı açılmaz ve ağ çalıştırılmaz.

## Hazırlama

Bu ortamda [sahne dosyalarının](SCENES.md) ve [CPU derlemesinin](cpu_host.py) önceden hazır olması gerekir. Yeni derlemede C++20, Vulkan ve OpenSSL geliştirme başlıkları, libcrypto, SPIR-V araçları ve Python’da NumPy kullanılır. Aşağıdaki ilk çağrı boş bir dizin bekler. Hazır kurulumda doğrudan `--verify` adımına geçilebilir.

```sh
source /workspace/scratch/env.sh
cd /workspace/sade/arastirma/sade-v4/mochi
taskset -c 0 python3 -B scene_host.py
taskset -c 0 python3 -B scene_host.py --verify
taskset -c 0 python3 -B -m unittest -v test_scene_host
```

Varsayılan kök `/workspace/scratch/mochi40`. `--base` bunun altındaki `large/build` dizinini, `--scenes` hem `source` hem `output` içeren `scenes` dizinini, `--out` ise **`scenehost41`** dizinini gösterir. Eski 3,00 derlemesinin `scenehost` dizini yeni betikte çıktıya kapalıdır. Sabitlenen özgün CPU kaynak SHA-256 değeri `21fc350e2cdb120688de19739ba711467ced6d7b798f5c2cbfac7328fbccd548`. Betik yalnız türetilen ana C++ dosyasını derler. Mevcut `nr_runtime.o`, `nr_native_plan.o` ve `nr_renodx.o` nesnelerini özetlerinden doğrulayarak aynen bağlar.

## Bayt düzeni ve denetim

Önce `scenes.json` özetinin yanı sıra kaynak görseller, arşiv başvuruları, NPZ özetleri ve altı dizinin açılmış RGB ve hareket alanları denetlenir. Ham dosya konumuna yazıldıktan sonra ters yönde de her RGB ve hareket dizisinin özeti karşılaştırılır. İki ham dosyanın SHA-256 değerleri C++ içine sabitlenir. Okuyucu doğru boyut ve özeti zorunlu tutar. Doğruladığı bellekten yükleme yapar.

| Dosya | SHA-256 |
|---|---|
| `S0.raw` | `d0f959c79259a3588a97052243283f396b9d15e98afe136e0be25e61cecfd338` |
| `S1.raw` | `122d76ed0b350f06a2fd511d65c501692400a16c697333dfa461cd5ead88559e` |
| `scenehost41/trained` | `91b9a1dcdf7ed81ee0e786f2b98d4ccea7ee5301bd08593dc7154972723ba354` |
| `scenehost41/scene_host.json` | `29d4f4f39f5dd4c35de939d00814d9d928719c4dc87805275809cd105d1e09a3` |
| Eski `scenehost/trained` | `22e8ef9c68f2224306e371e0ceb457c8574126e9bc30115e1e065e677a34dae0` |
| Eski `scenehost/scene_host.json` | `369c85a67d9cc982ab1aeb12d9ec35f3b1de5bcd9d61a2c142cce03028d039f7` |

Her ham küme 58.982.400 bayttır. Dosya başlıksızdır. C sırası `[3,10,2,384,640,4]` şeklindedir. Son eksen dört bayttır. Düzlem 0 RGB8 kodlarını sırası değişmeden alır, alfa 255 eklenir ve Vulkan biçimi `R8G8B8A8_UNORM` olur. İlave gama, kanal değişimi ya da ön çarpma uygulanmaz. Düzlem 1 küçük uçlu ikişer FP16 bileşenlidir. `R16G16_SFLOAT` içinde önce dx, sonra dy yer alır. Kaynak hareket baytları yuvarlanmaz. Ham satır 2.560 bayt, her düzlem 983.040 bayttır.

Önceki karedeki adres, şimdiki `(x,y)` konumuna `(dx,dy)` eklenerek bulunur. İşaret çevrilmez. Aşama bunları yatayda 1/640 ve düşeyde 1/384 ile ölçekler. `network_motion()` hazır normalleştirilmiş doku döndürüyorsa iki ölçek de 1 kalır. Aksi halde özgün doku ve eksene göre aynı iki ölçek kullanılır. Sıfırlanan karelerde iki bileşen de sıfır olmalıdır. Her yüklemede görüntü ve hareketin kendi satır aralığı kullanılır. C++ denetiminde satır başına kasıtlı olarak ayrı 64 ve 256 bayt dolgu eklenip tüm satırların ve dolgunun değişmediği doğrulanır.

```sh
d=/workspace/scratch/mochi40/scenehost41
taskset -c 0 "$d/trained" --check-input "$d/S0.raw"
taskset -c 0 "$d/trained" --check-input "$d/S1.raw"
unset NR_IL_PRESET SADE_STRENGTH
SADE_STRENGTH=1.75 taskset -c 0 "$d/trained" --check-strength
taskset -c 0 "$d/trained" --check-transition
```

Her iki girişte de `INPUT_ONLY_PASS` alındı. On dört [test](test_scene_host.py) geçti. Bunlar arasında bozuk dosya uzunluğu, doğru uzunlukta yanlış içerik, FP16 sırası ve biçimi, sıfırlamada hareket, sonlu olmayan vektör, değiştirilmiş kaynak ve özet denemeleri bulunur. Ayrıca gerçek C++ güç okuma kodunda dokuz sabit değer, geçersiz yazımlar, altı yönlü geçiş ve karışan kipler sınandı. Hazır CPU kaynakları veya ikilisi yoksa bunlara ihtiyaç duyan testler atlanır.

## Sabit güçler

`SADE_STRENGTH` tam olarak `1`, `1.25`, `1.5`, `1.75`, `2`, `2.25`, `2.5`, `2.75` veya `3` olmalıdır. Değişken yoksa önceki varsayılan 3 korunur. Boş değer, `1.00`, `2,5`, NaN ve desteklenmeyen tüm değerler reddedilir. `NR_IL_PRESET` boş bırakılmamalıdır, değişkeni kaldırın veya `2` yapın. İlk program ayarı gücü devre dışı bırakabildiğinden bu denetim önemlidir. Her sabit süreç başında ayarlanan gerçek sayı `Sade slot=3 strength=1.75` biçiminde yazılır. Her güç için ayrı işlem, çıktı ve günlük kullanın.

## Sonradan ağ çalıştırma sözleşmesi

Özel llvmpipe sürücü ortamı ayrıca ayarlanmış olmalıdır. `env.sh` sürücü yolunu değiştirebildiği için özel ortam ondan sonra gelir. Aşağıdaki komutu hazırlama betiği çağırmaz.

```sh
lab=/workspace/scratch/mochi40
d="$lab/scenehost41"
dest=$(mktemp -d "$lab/scene-run.XXXXXXXX")
unset MOCHI_BARE NR_IL_PRESET
SADE_STRENGTH=3 SADE_RGBA="$dest/small-v3-S0-3.rgba" \
  "$d/trained" "$lab/assets/small" "$lab/build/renodx/v3" small "$d/S0.raw"
```

Ağ adı ve varlık kökü birlikte `small` veya `silver` olmalıdır. `SADE_STRENGTH=3` tam 3,00 ayarıdır. Önceki CPU aygıtı, 32 şeritli shuffle, doğru standart model, etkin Sade yuvası, ağ çağrıları, alfa ve değişen görüntü kontrolleri korunur. Her kümede 0, 10 ve 20. karelerde geçmiş sıfırlanır. Bu üç karede ikişer, kalan 27 karede birer olmak üzere toplam 33 ağ çağrısı beklenir. Her onlu dizide geçmiş tüketimi ayrıca denetlenir. Kimlik için kullanılan shader dosyalarının özetleri ve yükleme kaydı ayrıca gereklidir.

Çıktı 30 tam RGBA8 kareyle 29.491.200 bayttır. Arşiv kıyasında her dizinin yerel 0–2. kareleri ısınmadır, 3–9. kareleri puanlanır. S0 ve S1 ayrı kümelerdir. Birbirlerinin örtücüsüz eşi olarak kullanılmazlar. Bu hazırlıkta görsel kalite, hız veya iz sonucu üretilmedi.

## Ayrı geçiş deneyi

Sabit süreçlerde ayar kareler arasında değişmez. Aşağıdaki ayrı tanı, `SADE_STRENGTH` tanımlıysa başlatılmaz. Her dizide yerel kare 0–9 sırasıyla **1, 1, 1, 2, 3, 1, 3, 2, 1, 1** kullanır. Böylece altı olası yönlü geçişi de içerir. Ayar değiştiğinde `Stage::set` yalnız gücü değiştirir. Geçmişi sıfırlayan kareler ve çağrı denetimleri sabit koşuyla aynıdır. Günlükte `mode=transition` ve her karenin güç değeri yer alır.

```sh
unset SADE_STRENGTH MOCHI_BARE NR_IL_PRESET
SADE_RGBA="$dest/small-v3-S0-transition.rgba" \
  "$d/trained" "$lab/assets/small" "$lab/build/renodx/v3" small "$d/S0.raw" --transition
```

Beklenti, gücün yalnızca gösterimi değiştirmesidir. Bunu sınamak için aynı ağ, yöntem, girdi ve sürücüyle üretilmiş sabit 1, 2 ve 3 çıktılarından her karenin beklenen RGBA8 baytları alınır. Örneğin geçişteki yerel kare 5 sabit 1 çıktısının aynı karesiyle karşılaştırılır. Her fark için grup, sıra, kare, x, y ve kanal tutulur. Tekrarlanabilirlik için aynı sabit gücün iki koşusu da karşılaştırılmalıdır. Geçiş deneyi ayrı raporlanır. Bu hazırlıkta yalnız güç takvimi doğrulandı, ağ çıktılarının eşliği henüz sınanmadı.
