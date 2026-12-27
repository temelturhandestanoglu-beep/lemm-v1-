# PRISM37 · 3,00 için yakalama düzeni

[Ön kayıt](PRISM37-PLAN.md) · [Seçim](SELECT37.md) · [Sahne](PRISM37.md) · [Koşucu](prismrun37.py) · [Yapay sınamalar](test_prismrun37.py) · [Puanlama](PRISMSCORE37.md)

## İlk açılıştan önce

Güç 3,00 ve sürüm 3. Yöntem sırası [Drift 35 listesindeki](evidence/drift35a_methods.json) V3, Mast ve [seçim dosyasındaki](evidence/selection37.json) tek satır. Koşucu sıralama yapmaz. Seçilen adı, aileyi, güç değerini, o ailenin Drift satırını, kaynak ve iki SPIR-V kimliğini karşılaştırır. Yöntem dizinlerindeki dosyaları da yeniden özetler. Yeniden GLSL derlemesi yoktur.

**Kilit aşaması** sahnenin yalnız C++ kaynak metnini ve biçim bildirimlerini ister. İki uzunluk için CPU ve Vulkan yürütülebilirlerini derler, hiçbirini çalıştırmaz. `lock.json` içinde seçim, yöntem listesi, iki ağ, destek dosyaları, üretilen kaynaklar, derleme komutları ve program özetleri birlikte yer alır. Sahne, koşucu, puanlama, bağımsız C++ denetimi, seçim betiği ve sınamaları da kaynak kimliklerine dahildir. Ek bir kaynak için `lock` komutuna tekrarlanabilen `--extra göreli/yol` eklenebilir. Bu yol odak içinde olmalıdır.

Bu düzen hazırlanırken 8 yapay test geçti. İki hızın iki programı da C++20 sözdizimi denetiminden geçti. İlk yapay kilit sınamasında eksik olan iki örnek alanı eklendi. Bu işlemler sırasında ayrılmış sahnenin görüntüsü, maskesi, kapsamı veya puanı üretilmedi. Bu belge başarılmış bir yakalama ya da kalite ölçümü bildirmez.

## Komutlar

`odak` altında birim sınamaları için ilk iki satır yeterlidir. İlk tam girdiden önce kaynaklar ve seçim kesinleşmeli, aşağıdaki kilit dosyası ve komutun yazdığı SHA-256 ayrıca saklanmalıdır. `ROOT` yeni bir çalışma dizinidir. Eski dosya üzerine yazılmaz.

```bash
source /workspace/scratch/env.sh
taskset -c 2 nice -n 12 python3 -B -m unittest -v test_prismrun37
L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES"
export LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1 NR_RDX_DIRECT_READBACK=1
OLD=/workspace/scratch/orchardsurface/tmpil6ayty9
ROOT=/workspace/scratch/prism37a/run
taskset -c 2 nice -n 12 python3 -B prismrun37.py lock "$OLD" "$ROOT"
```

**İlk tam girdi** aşağıdaki `prepare` çağrısında açılır. Yalnız yayımlanan kilit özeti `LOCK` kullanılmalıdır. İki CPU derlemesinin satır dolguları ayrı sınanır. C++'ın yazdığı tüm olay ve temiz eş düzlemleri NumPy karşılığıyla tek tek karşılaştırılır. İki hızın ortak fiziksel anlarında renk ve derinlik, rehber eşlerinde olayın renk ve derinliği ile temiz kolun üç düzlemi eşleşmelidir. Bu çağrı `prepared.json` özetini verir. Bu değer sonraki komutlardaki `PREP` değişkenidir.

```bash
taskset -c 2 nice -n 12 python3 -B prismrun37.py prepare "$ROOT" "$LOCK"
```

Yalnız `run` ağları yürütür. Masaüstü oyunu veya eğitilmiş NVIDIA modeli kullanılmaz. Kayıtlı iki vekil ağ, gerçek RenoDX aşaması ve LLVM 20.1.2 yazılım aygıtı kullanılır. İlk iki komutun ikincisi son satırda `run.json` özetini yazar. Bu değeri ayrı saklayıp `REC` olarak son komuta verin. Önceki özetler sonradan yeniden türetilmemelidir.

```bash
taskset -c 2 nice -n 12 python3 -B prismrun37.py inspect "$ROOT" "$PREP"
taskset -c 2 nice -n 12 python3 -B prismrun37.py run "$ROOT" "$PREP"
taskset -c 2 nice -n 12 python3 -B prismrun37.py verify "$ROOT" "$PREP" "$REC"
```

Doğrulama boyunca yöntem dizinlerini, eski destek dosyalarını, kilitli kaynakları ve çalışma dizinini koruyun. `ROOT` altına başka kaynak veya SPIR-V eklenmesi uyumsuzluk sayılır. Hazırlık sonrasında eksik, değişmiş veya eşleşmeyen sonuç geçersizdir. İlk açılıştan sonraki değişiklik ve tekrarlar geliştirme sayılır.

## Kayıt biçimi

- Her hızda sekiz koşul sırasıyla normal ve aynalı yön, RGB ve BGR, doğru ve taşan kılavuzun çarpımıdır. İçte önce olay sonra temiz eş bulunur. Sıfırıncı karede iki çağrı, sırasıyla 0 ve 1 yuvası, her ikisi sıfırlı. Sonrasında yalnız yerel kare indisinin çiftliği olan yuva, sıfırlamasız. Gösterim sürümü ve çağrı sayısı her karede denetlenir.
- 30 Hz kolunda yöntem ve ağ başına 208 kare, 224 çağrı. 60 Hz kolunda 400 kare, 416 çağrı. İki ağ ve üç yöntem için toplam 3.648 kare ve 3.840 çağrı. Üç düzlem yöntem başına yüklemeden hemen önce CPU kopyasıyla karşılaştırılır. Aynı ağdaki her çağrının ağ girdisi ve oyun RGB'si, yöntemler arasında V3'ün ilgili çağrısıyla bayt bayt karşılaştırılır. [Cut dersindeki](CUTFIX35.md) yedi açılış satırı her yöntemde bir kez doğrulanır. Aygıt, sıra, biçim, kapsam ve kapanış sayıları da zorunludur.
- `30/inputs.bin` ve `60/inputs.bin` sırasıyla koşul, kol, yerel kare ve düzlem düzeninde RGBA8, RG16F hareket ve R32F derinlik içerir. Kare SHA-256 özetleri `record["input"][str(fps)]["frames"][case][side][i]` üçlüsüdür. İki girdi toplamı 558.465.024 bayt.
- `base30.bin`, `base60.bin`, `alt30.bin`, `alt60.bin` başlıksız RGB8, C sıralı boyutlar `[3,8,2,Length,208,368,3]`. Uzunluk 13 veya 25. Dört dosyanın toplamı 837.697.536 bayt. Ekran koordinatları korunur. Dünya hizalaması ve açılma merkezleri [puana](prismscore37.py) aittir.
- `prismrun37.verify(root, PREP, REC)` doğrulanmış sözlüğü döndürür. `prismrun37.blocks(root, net, fps)` her koşul için adı ve salt okunur `[3,2,Length,208,368,3]` görünümünü verir. Yöntemin iki kolunun özeti `record["files"][net][str(fps)]["cases"][case][name]` alanında. [İkinci okuyucu](prismcheck37.py) ham RGB8 üzerinden sayısal puan eşliğini ayrıca denetler.
