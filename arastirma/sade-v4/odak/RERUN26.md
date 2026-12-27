# Phaseveil · 26. seri geliştirme tekrarı

[25. serinin altı sahnesi](PHASEVEIL25.md) artık geliştirme verisidir. Burada iki vekil ağ ile yeni yöntemleri bu kayıtlarla karşılaştırıyoruz. Eski denetimlerin tamamını her defasında hesaplamak yerine **V3'ü iki ağda da yeniden çalıştırıyoruz**. Bu seçim, C++ programının ilk yöntemi tam kare farkları için başvuru olarak kullanmasını korur.

## Girdiler ve sıra

[Önceki yöntemler](evidence/phaseveil25_methods.json), [yakalama](evidence/phaseveil25_capture.json) ve [puanlar](evidence/phaseveil25_score.json) ayrı SHA-256 değerleriyle sabit. Eski çalışma dizini, hazır program, önceki kaynaklar ve ikililer yerinde kalmalı. [Çalıştırıcı](phaseveilrun.py) önceki çalışma alanını, ilk Orchard kaydını ve dosya özetlerini yeniden denetler. Yeni çalışmada aynı program ve `surface.cpp`, aynı iki ağ, aynı destek modülleri, altı sahne, adresler, olay ve olaysız eş sırası, güç 3,00 ve bütün C++ denetimleri kullanılır.

Manifest önce V3, Aspen, Plum, Variance, Bridge, Relay ve Witness'ı içerir. Yeni adlar verilen sırada sona eklenir. Her dizin `v.comp`, `renodx_il_sade.spv` ve `renodx_il_sade_ga.spv` içermelidir. Diğer SPIR-V dosyaları varsa V3 ile aynı olmalı. `--source ad=/mutlak/kaynak.comp` yalnız ek yöntem için kaynak yolu değiştirir. Betik dosyaları özetleriyle sabitler. Kaynağın ikiliye derlenme süreci ayrıca belgelenmelidir.

## Çalıştırma

Odak dizininde aşağıdaki örnek daha önce ölçülen Cadence'i ek yöntem olarak tanımlar. Diğer yöntemler aynı komuta `ad=/mutlak/dizin` biçiminde eklenebilir. Yalnız V3 özdenetimi için ek yöntemleri çıkartın. Her çalışma yeni çıktı dizini gerektirir.

```sh
source /workspace/scratch/env.sh
export VK_DRIVER_FILES=/workspace/scratch/lavastudy/root/usr/share/vulkan/icd.d/lvp_icd.json
export VK_ICD_FILENAMES="$VK_DRIVER_FILES"
export LD_LIBRARY_PATH="/workspace/scratch/lavastudy/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
old=/workspace/scratch/veil25
work=$(mktemp -d /workspace/scratch/r26.XXXXXX)
pin=$(taskset -c 2 python3 -B rerun26.py manifest "$work/methods.json" cadence=/workspace/scratch/reach25/cadence)
printf '%s\n' "$pin"
```

Ölçümden önce manifest özetini ve aday sırasını kaydedin. Yalnız `run` ağ çalıştırır. İki ağ paralel süreçlerde, her biri `LP_NUM_THREADS=1` ile çağrılır. `taskset` iki sürecin ortak işlemci sınırını belirler.

```sh
taskset -c 2 python3 -B rerun26.py run "$old" "$work/methods.json" "$pin" "$work/out"
taskset -c 2 python3 -B rerun26.py verify "$old" "$work/methods.json" "$pin" "$work/out"
taskset -c 2 python3 -B -m unittest -v test_rerun26
```

Ağ başına N ek yöntem için 144 × (N + 1) kare yeni ölçülür. Eski kontrol kareleri bu sayıya eklenmez. Programın denetim kayıtları `prepared.json`, `record.json`, `score.json` ve iki ağın `.bin`, `.txt` dosyalarıdır. Ana özetleri terminale yazar. `verify` kaynakları, girdileri, kayıtları ve ölçüm satırlarını yeniden denetler. Ardından puan dosyasını bayt bayt tekrar üretip karşılaştırır. Kaynakların ve çalışma dizinlerinin yerinde kalması gerekir.

## Ölçüm ve sınırlar

Her ağın olaylı ve olaysız V3 blokları eski kayda bayt düzeyinde eşit olmalı. V3'ün RROW, AAGE ve AROW satırları da aynı olmalı. Tek bir fark puanlamayı durdurur. Yeni yöntemlerin girdileri özgün programın V3 başvurusuyla aynı çalışmada denetlenir. Bu denetim, yeniden çalıştırılmamış eski yöntemlerin başka bir sürücüde mutlaka aynı sonucu vereceğini göstermez.

`score.json` içindeki `live`, `files` ve `frames` yeni yakalamaya aittir. `cached` altı eski yöntemi gösterir. `cached_files` eski V3 dahil önceki dosyaların kimliklerini taşır. `records` iki ağ × altı sahnenin tamamında yedi başvuru ile ek yöntemleri aynı sırada içerir. [Özgün puanlayıcı](PHASEVEILSCORE.md) çalışır. Ortalamalar, geçişler, işaret dönüşleri, yerel uçlar, yeni renk adımları, kenarlar ve taşma göstergeleri korunur. `contrasts` anahtarında ilk yöntem referanstır. Örneğin `witness/ad` farkında pozitif değer ilgili hata ölçüsünün arttığını gösterir. Yeni karşılaştırmalar eklenirken önceki puanların bütün alanları eski kayıtla uyuşmalıdır. Hiçbir yöntem kaybı başka bir yöntemle kapatılmaz.

## V3 denetimi

Sadece V3 yeniden çalıştırılarak 288 yazılımsal Vulkan karesi ölçüldü. İki ağdaki 12 koşulun bütün `records` alanları eski yedi yöntemli puan dosyasıyla birebir eşleşti. Aygıtsız `verify` aynı puan dosyasını yeniden üretti. Beş birim sınaması geçti. Bu denetimde ek bir aday çalıştırılmadı.

| Dosya | SHA-256 |
|---|---|
| Önceki manifest | `9cb1f46bd0cde5eaf08467551513c92eed7864f1f3eeadba0fdcabb672c6412b` |
| V3 A ham izi | `eb12470c269ad5e1282c6fdfbde2b86cefb939f29e93ca19372f46b0b41bb91d` |
| V3 B ham izi | `e196b5d26a72e530ef3839f79241887c88c764d371d162b2eeea2cd9573d6d46` |
| Tekrar puanı | `81a61db5fff14a1e667ddc912162d8635e3d819f2d2aa5cbb5f1253b7b8c3498` |

Bu çalışma fiziksel GPU performansını, gerçek oyun görüntüsünü veya yeni koşullara genellemeyi ölçmez.
