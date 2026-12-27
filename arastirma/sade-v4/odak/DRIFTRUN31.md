# Drift 30 için koşucu · 31. seri

[Üretici ve ön kayıt](DRIFT30.md) değişmeden kalır. [Koşucu](driftrun31.py) önce kimlikleri denetler, sonra aynı 3,00 gücünde her yöntemi baştan çalıştırır. İki kamera duruşu × üç vektör durumu × iki vekil ağ = 12 koşul. Her yöntemde olay ve örtücüsüz eş için 24'er kare, iki ağda 576 kare vardır. On bir kontrol ve tek yeni aday toplam **6.912 kare** eder. Bu sayı planlanan kapsama aittir.

## Şimdi yapılabilen statik denetimler

Odak dizininde aşağıdaki komutlar ağı veya sahneyi çalıştırmaz. İlk komut Drift planını, ikinci komut buna ek olarak yayımlanan Harbor kimliklerini denetler.

```bash
source /workspace/scratch/env.sh
runner=(taskset -c 3 python3 -B driftrun31.py)
taskset -c 3 python3 -B drift30.py --check-plan
"${runner[@]}" plan
taskset -c 3 python3 -B -m unittest -v test_driftrun31
```

| Bağ | SHA-256 |
|---|---|
| [Drift planı](evidence/drift30_plan.json) | `0980e594e686a45ba2a4877c7ed6332a32e04a2fa7c17f2a690ce60b490a4c2b` |
| [Harbor yöntemleri](evidence/harbor28_methods.json) | `a5e9493ff2009176294da96f27f6474f111f194514d8aa95f32f746a8af55625` |
| [Harbor kaydı](evidence/harbor28_record.json) | `637c77db1361982db95ac1774121e738ed347bfde8712dc0b04f34a8160ac192` |
| [Harbor puanları](evidence/harbor28_score.json) | `532a5caa9861817ecf7bdafa8eeb4ecd17c947b4b5e64d19d04f4e11c56e4b94` |

İlk 11 sıra [Harbor geliştirme koşucusundaki](harborrun29.py) sıradır. V3, Aspen, Plum, Variance, Bridge, Witness, Echo, Filament, Rivet, Tenon, Shuttle. Kaynak ve iki SPIR-V özetiyle birlikte yolları korunur. İlk kayıt ile puanların yöntem, dosya, hazırlık ve kaynak kimlikleri `3d0e18d` içindeki yayımlanan özetlere bağlıdır. Harbor görüntüleri Drift ölçümünde kullanılmaz.

## Tek aday belirlendiğinde

Aşağıdaki bölüm ilerideki uygulama içindir. `ad` ile `dizin` değişkenlerini seçilen ad ve önceden derlenmiş aday diziniyle doldurun. Dizin `v.comp`, `renodx_il_sade.spv` ve `renodx_il_sade_ga.spv` içermelidir. Kaynak ayrıysa `--source "$ad=$kaynak"` ekleyin. Özgün dizinlerin erişilebilir kalması gerekir. Derleme bağı adayın kendi üretim kaydından ayrıca denetlenir.

```bash
work=$(mktemp -d /workspace/scratch/drift31.XXXXXX)
list="$work/methods.json"
pin=$("${runner[@]}" manifest "$list" "$ad=$dizin")
printf '%s\n' "$work" "$pin"
```

Adayı, yöntem listesinin tam baytlarını ve özetini **hazırlamadan önce** sabitleyin. `manifest` yalnız dosya kimliklerini okur ve listeyi yeni bir dosyaya yazar. `prepare` tam sahneyi açan ilk komuttur. Python ile CPU C++ girişlerini bayt bayt karşılaştırır. İkizlerin adres, renk, derinlik, kılavuz ve zaman eşlemelerini denetler. Hostu derler ve aygıtsız öz denetim yapar.

```bash
L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES" LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1 NR_RDX_DIRECT_READBACK=1
export TMPDIR="$work"
old=/workspace/scratch/orchardsurface/tmpil6ayty9
cap="$work/run"
prepared=$("${runner[@]}" prepare "$old" "$list" "$pin" "$cap")
printf '%s\n' "$prepared"
"${runner[@]}" inspect "$cap" "$prepared"
```

Yalnız `run` aygıtı açar ve iki ağı sırayla çalıştırır. Ağ başına 3.456 kare beklenir. `run` çıktısının son satırı kayıt özetidir. `verify` imzaları, günlük düzenini ve RGB8 bloklarını denetleyerek aynı değeri vermelidir.

```bash
"${runner[@]}" run "$cap" "$prepared" | tee "$work/run.txt"
record=$(tail -n 1 "$work/run.txt")
verified=$("${runner[@]}" verify "$cap" "$prepared")
test "$verified" = "$record" &&
  "${runner[@]}" score "$cap" "$prepared" "$record" --out "$work/score.json" &&
  "${runner[@]}" score "$cap" "$prepared" "$record" --verify "$work/score.json"
```

Son iki komut puanları ham izlerden bağımsız iki kez üretir ve JSON'un baytlarını karşılaştırır. Önceki kayıtlar üzerine yazılmaz.

## Puanların okunması

`records` aynı dünya merkezinde altı açık yaş ve beş geçişi izler. İz MAE, dalga ve karşıt renk RMS, yeni adımlar, taşmalar, ayrıntı çiftleri, 5×5 pencereler ve tüm yöntem çiftlerinin kayıpları [önceki hesapla](phaseveilscore.py) aynı kalır. Son açılış 18. karede, son örnek 23. karede olabilir. Sessiz bantta 1.918.062 örnek zorunludur. Günlük sapması 10⁻¹⁰ değerinden kesin küçük olmalıdır.

`twins[net][mode]` içinde her ağda `spill` ile `missing` ayrı tutulur. Her biri `early` ve `late` sırasında aynı kameranın `exact` durumuyla eşleşir. Her fark hatalı rehber eksi doğru rehber yönündedir. `event` iki olayın, `bare` iki örtücüsüz eşin, `residual` ise iki işaretli olay−eş hatasının farkıdır. Eşin RGB8 çıktısı değişirse yöntem adı `unmatched_bare` içinde korunur. Bu durumda olay farkının tamamı vektör müdahalesine yüklenemez.

- `scores[yöntem]` her işaret için yaş ve geçiş toplamlarını taşır. `windows[yöntem][işaret]` aynı gözlemleri kamera zamanına ayırır.
- `moving` son hareketli kareye kadarki gözlemler, `stop` ilk durağan kare, `after` daha sonraki karelerdir. İlk durağan kare 9 veya 15'tir. `post`, `stop` ile `after` toplamıdır. Dört alan birlikte toplanmamalıdır.
- Bir geçiş ikinci karesine yazılır. `stop.moving` duruşa girişteki kare farkının kareleri toplamını verir. `after.moving` iki durağan kamera karesi arasındaki değişimlere ayrılmıştır. Kameranın durması örtücülerin durduğu anlamına gelmez.
- `n` merkez-yaş sayısı, `transitions` geçiş sayısıdır. `mae_units/(3n)` ortalama mutlak farkı verir. RGB RMS için `squared/(3n)`, karşıt renk RMS için `chroma/(2n)`, dalga RMS için `moving/(3·transitions)` oranlarının karekökü alınır. Payda sıfırsa ölçü tanımsızdır. Tepe değerleri en büyük mutlak kanalı veya karşıt renk bileşenini verir.

[Sentetik testler](test_driftrun31.py) küçük dizilerde dönem sınırlarını, eş uyumsuzluğunu, son kareyi, özet bağlarını ve puan yapısını sınar. İlk yazımda gerçek yöntem listesi oluşturulmadı. Tam sahne, giriş eşliği, GPU ve gerçek ölçüm adımları henüz yürütülmedi.
