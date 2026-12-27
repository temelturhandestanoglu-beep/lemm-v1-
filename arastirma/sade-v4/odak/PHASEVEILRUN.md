# Phaseveil için ayrı Vulkan çalıştırıcısı

Bu aşamada yalnız derleme ve özsınama yapıldı. Altı sahneden hiçbiri bir ağ veya yöntemle çalıştırılmadı. Yeni bir başarı ölçütü tanımlanmadı. Girdiler ve eşleme [PHASEVEIL.md](PHASEVEIL.md) içinde.

## Kaynağı sabitleme

`phaseveilrun.py` dört sabit kontrolü sırayla ister. Sonuna istenen sayıda yöntem eklenebilir. Aynı etiket iki kez kullanılamaz. `_clean` ile biten adlar, C++ etiket okuyucusu bu eki kaldırdığı için kabul edilmez.

| Etiket | Kaynak | SPV doğrulaması |
|---|---|---|
| V3 | Depodaki `renodx-fast/il.comp` | Ayrı `/workspace/scratch/v3` dizinindeki 42 dosya, Orchard ve freshgate kayıtları |
| aspen | Orchard içindeki `aspen/v.comp` | Orchard kaydı |
| plum | `weight24/plum/v.comp` | Orchard ve weightstats kayıtları |
| variance | `weight24/variance/v.comp` | weightstats kaydı |

Orchard klasörü V3 ikililerini içermiyor. Kayıttaki `binaries` alanı bu dış dosyaların özetlerini taşıyor. Her kontrolün iki Sade ikilisi dışındaki 40 destek dosyası V3 ile aynı olmalı. Yeni bir yöntem dizininde yalnız `v.comp`, `renodx_il_sade.spv` ve `renodx_il_sade_ga.spv` yeterli. Ek SPV varsa aynı V3 kümesine ait olmalı. Çalışma kopyasında destek dosyalarının tamamı V3 dizininden gelir. GLSL derlenmez. Gelecekteki yöntemler için kaynak ve ikili özetleri dosyaları sabitler. Bunların aynı derlemeden çıktığını ispatlamak, ayrı derleme kaydının işidir.

Odak dizininde kontrol listesini hazırlama örneği aşağıdadır. Yeni yöntemler varsa ilk komutta `variance` satırının sonrasına `ad=/mutlak/dizin` biçimiyle eklenir. Özel kaynak yolu için `--source ad=/mutlak/dosya.comp` kullanılabilir.

```bash
source /workspace/scratch/env.sh
old=/workspace/scratch/orchardsurface/tmpil6ayty9
work=$(mktemp -d /workspace/scratch/phaseveil-blind.XXXXXX)
taskset -c 3 python3 -B phaseveilrun.py manifest "$work/methods.json" \
    V3=/workspace/scratch/v3 aspen="$old/aspen" \
    plum=/workspace/scratch/weight24/plum variance=/workspace/scratch/weight24/variance
```

Python karşılığı `save_manifest([(name, directory), ...], out, sources=None)`. Oluşan JSON, sırası korunmuş bir listedir. Her satırda `name`, `directory`, `source`, `source_sha256`, iki dosya adına göre `spv_sha256` bulunur. Komut dosyanın SHA-256 özetini yazdırır. Sadece yukarıdaki dört kontrol için değer `5f5ef67aebf8aac3b09b63961c9343693c368fe0a3ccf3cd11d179707dfcac78`. Yol veya liste farklıysa sonuç da değişir. Yöntemleri ve bu özeti görüntü ölçümünden önce kaydedin.

## Ayrı derleme ve denetim

`manifest_sha` yukarıda sabitlenen değerdir. `prepare` yeni dizin ister. Eski kaydın kaynaklarını, oluşturulan girdilerini ve çıktı karmalarını, V3 kaynak listesini ve sahne üreticisini denetler. C++ metnini Orchard kaynağından üretir, [Phaseveil kaydı](evidence/phaseveil_scene.json) ile eşler, dört include dosyasını ve önceden derlenmiş ikilileri kopyalar. C++ hostunu derleyip yalnız `--self-check` çağırır. Sonuçta `prepared.json` dosyasının özetini yazdırır. Bu değerle `prepared_sha` ayarlanır.

```bash
taskset -c 3 python3 -B phaseveilrun.py prepare "$old" "$work/methods.json" "$manifest_sha" "$work/run"
taskset -c 3 python3 -B phaseveilrun.py inspect "$work/run" "$prepared_sha"
taskset -c 3 python3 -B -m unittest -v test_phaseveilrun
```

Beş birim testi geçti. Geçici dizinde dört kontrolle host derlendi, dokuz yön değişimi ve altı sahne özsınaması geçti. Denetim, ikinci SPV'nin geçici kopyası bozulan örneği reddetti. Önceki dosyalar değiştirilmedi. Hazırlık tek başına iz veya yöntem puanı üretmez.

## Yalnız daha sonraki ölçüm için

`run` tek ölçüm komutudur. Bu turda çağrılmadı. Yöntem listesi kesinleştikten sonra bağımsız olarak kaydedilmiş hazırlık özetiyle çalıştırılabilir. Eski kayıtlar ve yöntem dizinleri tekrar denetlendiği için yerinde kalmalıdır. `verify` mevcut sonucu ağ çalıştırmadan denetler.

```bash
taskset -c 3 python3 -B phaseveilrun.py run "$work/run" "$prepared_sha"
taskset -c 3 python3 -B phaseveilrun.py verify "$work/run" "$prepared_sha"
```

İki ağ `base` ve `alt` sırayla, `LP_NUM_THREADS=1` ile işlenir. Host her yöntemi V3 ile aynı kaynak görüntüsü, ağ girdileri, sıfırlama ve sürüm açısından kontrol eder. Ağ başına yöntem sayısı N ise beklenen kapsam 144 × N kare, 1.406.376 × N iz baytı ve 18 × N ölçüm satırıdır. Çalıştırıcı satır sırasını, örnek sayılarını ve sonlu değerleri sınar. `record.json` iki günlük, iki iz ve koşul başına yöntem blokları için SHA-256 özetlerini tutar. Daha önce başlatılmış bir iz üzerine yazılmaz.
