# 26. seri · 16 geliştirme koşulunu tekrarlama

[Önceki sınavdaki](evidence/scoreblind26.json) iki ağ ve sekiz sahne artık geliştirme verisi. [Çalıştırıcı](rerunblind26.py) V3’ü ve eklenen yöntemleri çalıştırır. Aspen, Plum, Variance, Bridge, Witness ve Echo için önceki ham kayıtları kullanır. Sonuçlar 3,00 için aynı sırada, her yöntem kendisinden önce gelenlerin tamamıyla karşılaştırılarak yazılır.

## Kullanım

Odak dizininden başlatın. Aşağıdaki yollar mevcut yazılımsal Vulkan ortamına aittir. `aday` dizininde `v.comp`, `renodx_il_sade.spv` ve `renodx_il_sade_ga.spv` bulunmalı. Bu çalıştırıcı önceden derlenmiş dosyaları alır. İlk komut grubunda ağ çalışmaz.

```sh
source /workspace/scratch/env.sh
export VK_DRIVER_FILES=/workspace/scratch/lavastudy/root/usr/share/vulkan/icd.d/lvp_icd.json
export VK_ICD_FILENAMES="$VK_DRIVER_FILES"
export LD_LIBRARY_PATH="/workspace/scratch/lavastudy/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
old=/workspace/scratch/blind26a
work=$(mktemp -d /workspace/scratch/rb26.XXXXXX)
aday=/workspace/scratch/yeni/aday
pin=$(taskset -c 1 python3 -B rerunblind26.py manifest "$work/methods.json" --aday="$aday")
printf '%s\n' "$work" "$pin"
```

Ek yöntemler için aynı satıra `--ikinci=/tam/yol` gibi girdiler ekleyin. `ad=dizin` biçimi de geçerli. Kaynak başka yerdeyse sonuna `--source aday=/tam/yol/dosya.comp` eklenebilir. Sabit adlar ve çift adlar reddedilir. Ek yöntem olmadan oluşturulan listede yalnız V3 yeniden çalışır.

Listeyi, sırasını ve özetini kaydettikten sonra ağ çağıran tek komut `run`. Her çalışmada yeni bir `work` dizini kullanılır. `run` alt dizinini betik oluşturur. Aynı dizinde ikinci yakalama yapılmaz.

```sh
taskset -c 1 python3 -B rerunblind26.py run "$old" "$work/methods.json" "$pin" "$work/run"
taskset -c 1 python3 -B rerunblind26.py verify "$old" "$work/methods.json" "$pin" "$work/run"
```

`verify` ham izlerden ve günlüklerden `score.json` dosyasını bellekte üretip bayt bayt karşılaştırır. Önceki çalışma dizini, eski ve yeni yöntem dizinleri, kaynaklar ve ikililer doğrulama sırasında erişilebilir olmalı. İki ağın süreçleri paralel başlatılır. Her biri `LP_NUM_THREADS=1` kullanır. Örnekte ikisi de CPU 1’e bağlıdır.

## Korunan koşullar

[Özgün puanlayıcı](scoreblind26.py) ve [çalıştırma denetimi](blind26run.py) aynı kalır. Eski kayıt için puanlar depodaki `evidence/scoreblind26.json` dosyasındadır. Önceki dizinde ayrıca `score.json` bulunması gerekmez.

|Sabit dosya|SHA-256|
|---|---|
|[Yöntemler](evidence/blind26_method.json)|`b9baf236c1c36afa062e877d81bd48afe112b91d259bc05c5b4110319120cad4`|
|Önceki prepared.json|`c47bae0aaccc947e5bdf5143852a11d07006be0450f0a5aa3c2d3bcdbabf03c3`|
|[Önceki record.json](evidence/blind26_capture.json)|`886a106c6409e3dbd30c5f4b4559300ea39a1f240b7385447372e08278718b48`|
|[Önceki puanlar](evidence/scoreblind26.json)|`794a51338821ac3faad5c30d4621c64d3fa0520cb9a475e516ea4c4a0c9e158e`|

- Eski yedi yöntemin yolları, kaynak ve SPIR-V özetleri, çalışma programı, ağlar, destek ikilileri ve sahne üreteci denetlenir. Yeni listede ilk yedi girdi aynen korunur. Yeni çalışma programı öncekinden birebir kopyalanır ve özdenetimden geçer.
- Her ağda V3’ün hem olay hem olaysız eş için altı yaştaki 8.486 merkezin bütün RGB8 baytları ve AROW, AAGE, RROW satırları özgün kayıtla aynı olmalı. Dosya boyutu, sıra, aygıt, merkez konumları, başlangıç kareleri, örtü katmanları, alt kümeler ve yöntem özetleri de denetlenir.
- [Phaseveil](phaseveilscore.py) işaretli hataları, yaş toplamlarını, dönüşleri, adımları, kenarları, tam yamaları, en kötü konumları ve tüm ikili farkları hesaplar. Eski alanlar korunur. Yeni yöntemler eski uçların puan sözlüklerine eklenir. `small_steps` içinde tek kodluk değişimler de sayılır. Bir kodu geçen olaylarla sayısal tutarlılık aranır.
- `twins` her ağda dört öteleme, dört hareket ve dört renk çifti içerir. Fiziksel adres ve alt küme eşlemesi, olay, olaysız eş ve bunların farkı yeniden hesaplanır. Ötelemede grup değiştiren 5.120 merkezin sonuçları kalan 3.366 merkezle ayrı saklanır. Önceki yedi yöntemin bütün eski çift değerleri korunur.
- Yeni `score.json` içinde `names` tam sırayı, `live` yeni çalıştırılanları, `cached` tekrar kullanılanları gösterir. `files` ve `cached_files` ayrı tutulur. N ek yöntem için yeni ölçüm sayısı 384 × (N + 1) karedir. Eski 2.688 kare tekrar sayılmaz.

## Aygıtsız sınama

```sh
BLIND26_ARCHIVE=/workspace/scratch/blind26a taskset -c 1 python3 -B -m unittest -v test_rerunblind26
```

[Altı test](test_rerunblind26.py) geçti. Son test geçici bir dizinde eski V3 ve Echo baytları ile günlük satırlarını kullanır. Echo ikinci bir adla eklenerek 16 koşul ve 24 çiftte eşlik sınanır. Bozulmuş bir çift veya küçük adım sayısı reddedilir. `BLIND26_ARCHIVE` verilmezse bu son test atlanır. Sınamalar yeni bir ağ çağrısı veya performans ölçümü içermez.
