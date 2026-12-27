# Cut 33 · 34. tur yakalama ve ham kayıt denetimi

[Ön kayıt](CUT33-PLAN.md) · [Seçim](SELECT34.md) · [Koşucu](cutrun34.py) · [Yapay sınamalar](test_cutrun34.py) · [Bağımsız puanlama](CUTSCORE34.md)

**Hazırlık denetimi** sekiz yapay sınamadan ve iki C++20 sözdizimi denetiminden geçti. Koşucu geliştirilirken tam sahne, gerçek yöntem, ağ veya Vulkan çalıştırılmadı. Bu belge ölçüm sonucu sunmuyor.

## Sıralama ve kimlikler

- Güç 3,00 ve sürüm 3. İki vekil ağ sırasıyla `base` ve `alt`. Her biri aynı yöntemi aynı sırada görür. [Drift listesinden](evidence/drift31_methods.json) V3 ile Pinion, [Harbor kaydından](evidence/harbor32a_record.json) Heddle, ardından seçilen tek yöntem gelir. İki önceki kayıttan yalnız kimlik bilgileri alınır.
- Dört yöntemle toplam 6.144 kare ve 6.184 ağ çağrısı vardır. Pinion veya Heddle yeniden seçilir ve hem kaynak hem iki SPIR-V özdeşse üç yönteme inilir. Toplam 4.608 kare ve 4.638 çağrı kalır. V3 başvurudur. Aynı adlı kontrolü başka içerikle değiştirmek, aynı ikili çiftini farklı kaynakla sunmak veya V3'ü aday göstermek hata verir.
- `manifest` aday seçmez. [Seçim kuralı](SELECT34.md) dışarıda uygulanır. Seçilen yöntemin adını, GLSL ve iki SPIR-V özetini yöntem listesindekiyle birebir karşılaştırın. Betik ikililerin kaynağından üretildiğini yeniden derleyerek doğrulamaz. Dosyaları ve önceden yayımlanmış kontrolleri SHA-256 ile kilitler.
- İlk gerçek girdi üretilmeden önce seçim, yöntem listesi ve SHA-256 değeri, koşucu, puanlayıcı, ağlar ve testlerle birlikte sabitlenmelidir. Liste, puanlayıcı dâhil kaynak kümesinin ve iki ağın özetlerini bağlar. Doğrulama için bellekteki veya diskteki dosyadan o anda türetilmiş yeni bir özeti ilk kaydın yerine koymayın.

## Komutlar

`odak` dizininde yapay test için yalnız bu blok yeterlidir.

```bash
source /workspace/scratch/env.sh
taskset -c 3 python3 -B -m unittest -v test_cutrun34
```

Aşağıdaki adımlar yetkilendirilmiş ilk ölçüm içindir. Python, NumPy, C++20 destekli g++, Vulkan üstbilgileri ve yükleyicisi, sabit yerel destek dosyaları ile Mesa 25.2.8 ve LLVM 20.1.2 ortamını kullanır. `DIR` seçilen yöntemin dizini, `NAME` yöntem adıdır. İçinde `v.comp`, `renodx_il_sade.spv` ve `renodx_il_sade_ga.spv` beklenir. Kaynak farklı yerdeyse `--source yol` verilebilir. Mevcut kontrolü seçerken `"$NAME=$DIR"` yerine `pinion` veya `heddle` kullanılır.

```bash
source /workspace/scratch/env.sh
L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES"
export LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1 NR_RDX_DIRECT_READBACK=1
OLD=/workspace/scratch/orchardsurface/tmpil6ayty9
D=/workspace/scratch/cut34a
ROOT="$D/run"
mkdir "$D"
taskset -c 3 python3 -B cutrun34.py manifest "$D/methods.json" "$NAME=$DIR"
```

Bu komutun yazdırdığı SHA-256 değeri ayrı sabitlenince `MANIFEST` olarak kullanılır. `prepare` boş ve yeni bir dizin oluşturur. Yalnız gerekli destek kaynaklarını ve SPIR-V dosyalarını kopyalar. İki C++ programını derler. CPU programı ilk tam oyun girdisini bu aşamada oluşturur. NumPy ile üç düzlemdeki her kare bayt bayt denetlenir. Bu komutun son satırı `prepared.json` özeti olan `PREP` değeridir.

```bash
taskset -c 3 python3 -B cutrun34.py prepare "$OLD" "$D/methods.json" "$MANIFEST" "$ROOT"
```

`inspect` derlenmiş iki yürütülebilir dosya, aşama kaynakları, yöntemler, iki ağ, yardımcı ikililer, giriş baytları ve ön kayıt kimliklerini yeniden denetler. Yalnız `run` Vulkan ile iki ağı çağırır. Yeni çıktıları var olanların üzerine yazmaz. Ağlar sırayla çalışır. Son satır `record.json` özetini verir. Bu değeri `RECORD` olarak ayrı sabitleyin.

```bash
taskset -c 3 python3 -B cutrun34.py inspect "$ROOT" "$PREP"
taskset -c 3 python3 -B cutrun34.py run "$ROOT" "$PREP"
```

```bash
taskset -c 3 python3 -B cutrun34.py verify "$ROOT" "$PREP" --record-sha "$RECORD"
```

İlk ortamı, yürütülebilir dosyaları ve yöntem dizinlerini doğrulama bitene kadar saklayın. [Puanlayıcının](CUTSCORE34.md) `--draft` ve `--verify` çağrılarına aynı `ROOT`, `PREP`, `RECORD` verilir. Başarısızlığın çıktısını saklayın. Eksik ölçüm ve eşlik ihlali geçerli sonuç sayılamaz. İlk açılıştan sonraki tekrarlar geliştirme kapsamındadır.

## Ham sözleşme

`inputs.bin` her karenin RGBA8, RG16F hareket ve R32F derinlik düzlemlerini satır dolgusu olmadan tutar. Her yöntem aynı oyun akışının başından okur. Sabit sahne işlevi etrafındaki denetim, Vulkan yüklemesinden önce satırları bu akışla birebir karşılaştırır. Tam akış 264.241.152 bayttır. `inputs[kol][t]` üç düzlemin ayrı SHA-256 değerleridir.

Her ağda `base.bin` veya `alt.bin` başlıksız RGB8 içerir. Sıra yöntem → kol → kare → y → x → kanal. Her yöntem 66.060.288 bayt verir.

| Kol | Kare | Ortak başlangıcın yerel indisi |
|---|---:|---:|
| cold | 128 | 0 |
| a | 160 | 32 |
| b | 160 | 32 |
| join | 160 | 32 |
| repeat_a | 160 | 32 |

- Her yöntemden önce önceki düzenek temizlenir. Her kol tek çağrıda ilk karesinden başlar. İlk kare sıfırlanır ve iki yuvayı da çalıştırır. Daha sonra yerel kare indisinin ikili kalanı tek yuvayı belirler. Sıcak kolların 32. karesi sıfırlanmaz. Her yöntemde ağ başına 768 kare ve 773 çağrı gerekir.
- Aynı ağ ve kolda her yöntemin oyun RGB'si, ağa giden tüm ara baytları, sürümü ve sıfırlamaları V3 ile eşleşmelidir. A ve A′ ayrıca aynı ara girdileri ve son RGB8 çıktısını vermelidir. Farklı geçmişler arasında ara ağ girdileri değişebilir. Bu ara görüntüler çağrı anında karşılaştırılır. RGB8 arşivinden geri üretilemez.
- `verify_capture(root, prepared_pin)` kayıt SHA-256 değerini döndürür. Denetim aygıtı, yöntem ve kol sırasını, kare ve çağrı sayısını, ham uzunluğu, A/A′ eşliğini, dosya ve her kol özetini yeniden karşılaştırır. `blocks(path,names)` her yöntem için `(ad, {kol: dizi})` verir. Her dizi `uint8[T,128,224,3]` biçimindedir. `files[ağ].arms[ad][kol]` ilgili ham bloğun SHA-256 değeridir.
- Yerel denetimler seçilmiş vekil ağlara ve yazılımsal Vulkan'a aittir. Zamana, fiziksel oyuna veya ürün uygunluğuna ilişkin sonuç çıkarılamaz.
