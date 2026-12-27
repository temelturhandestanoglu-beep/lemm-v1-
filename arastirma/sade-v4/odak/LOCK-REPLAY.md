# 18. seri ve 19. seri ön deneylerini tekrarlama

[Önceki seri](SUPPORT-REPLAY.md) ve [derleme ortamı](MERKEZ-REPLAY.md) geçerli. Komutlar aynı kayıttaki tam depoda, kök dizinden başlar. Arşivde JPEG’ler, oyun dosyaları ve bağımlılıklar yok. İlk blok kaynak görüntüsü olmadan çalışır. Kayıt denetimleri bazı özetleri yeniden üretir. Python denetimlerini açık tutun.

~~~sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
d=arastirma/sade-v4/odak
sha256sum -c arastirma/sade-v4/v3.sha256
python3 -B "$d/lockaudit.py"
for t in timing reference izlek/donanim odak; do
  (cd "arastirma/sade-v4/$t" && python3 -B -m unittest discover)
done
(cd "$d" && python3 -B -m unittest material_test)
python3 -B "$d/oraclebound.py" --check
for p in share transportcost glintlock colourfloor cellcheck qsteps anchorbound greybox sparsegrey roomfit rimfit teacher; do
  python3 -B "$d/$p.py"
done
python3 -B "$d/lockreport.py" Sade-V4-Renk-Yonu.html
~~~

337 test geçti (5 + 10 + 9 + 305 + 8). Ayrı çalıştırılan `lockaudit.py --require-clean` beklenen 1 koduyla çıktı. Dört yeni adayın tümünde doğrulanmış görüntü kayıpları var. Normal denetimin geçmesi kayıtların tutarlılığını gösteriyor. Raporun masaüstü ve telefon genişliklerinde 71 aday × iki karşılaştırma × yedi ölçüm grubu, her genişlikte 994 seçim denendi. Temiz kaynak ağacından arşivlemek için `python3 -B "$d/package.py" --yon "$OUTPUT"` kullanılır. OUTPUT için depo dışında bir dizin seçin.

## Yeniden üretim

DATA dokuz sabit JPEG’in, V3DIR özgün V3 SPIR-V dosyalarının bulunduğu mutlak dizin. Aşağıdaki komutlar yeni kayıt yazar. Eski hesapları saklamak için aynı sürümün ayrı kopyasında çalışın. Bir dosyanın içeriği değişirse SHA-256 ile sabitlenmiş bağımlılıkları kontrol edin.

~~~sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 LP_NUM_THREADS=2
d=arastirma/sade-v4/odak
(
  cd "$d"
  python3 -B lockfit.py "$DATA"
  python3 -B -m unittest test_lockfit test_lock test_fern_scene
  python3 -B stills.py "$DATA" --candidate lockmodel.py --out evidence/stills_lock.json
  python3 -B lockenergy.py "$DATA"
  python3 -B material.py "$DATA" --candidate lockmodel.py --out evidence/material_lock.json
  python3 -B blind.py --candidate lockmodel.py --out evidence/blind_lock.json
  python3 -B lines.py --candidate lockmodel.py --out evidence/lines_lock.json
  python3 -B locktransfer.py
  python3 -B lockprobe.py --rerun
  python3 -B locklong.py --rerun --jobs 1
  python3 -B lockpaired.py chase --rerun
  python3 -B lockpaired.py driftwall --rerun
  python3 -B glintlock.py --rerun
  python3 -B fern.py
  python3 -B test_fern.py
  python3 -B test_fern.py --case 30x22/30/fine/0/exact 45x33/30/fine/1/exact 45x33/50/fine/1/broken
  python3 -B transportcost.py --write
  python3 -B colourfloor.py "$DATA"
  python3 -B cellcheck.py "$DATA"
  python3 -B celllines.py
  python3 -B qsteps.py --write
  python3 -B anchorbound.py "$DATA"
  python3 -B greybox.py "$DATA"
  python3 -B greybox.py --check "$DATA"
  python3 -B sparsegrey.py "$DATA"
  python3 -B roomfit.py "$DATA"
  python3 -B rimfit.py "$DATA"
  python3 -B teacher.py "$DATA"
  python3 -B -m unittest test_ridge_scene
)
python3 -B "$d/cost.py" lock
python3 -B "$d/lockparity.py" --phase lock
out=$(mktemp -d)
for net in base alt; do EDIT="$net" OUT="$out" bash "$d/run.sh" "$V3DIR" lock; done
sha256sum "$out"/*.txt
~~~

[Ön tasarım](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/8dfa277) · [Katsayılar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/1fdd0d0) · [Dört shader ve Fern hesabı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/fe265d4cfa594413fa765174ea7760bb07844675) · [İki Vulkan işi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52052005658)

Her işte 691 kayıt satırı. Çıkarılan dosyaların SHA-256 özetleri iş günlüğündeki özetlerle aynı. İki yeni iş 16.512 kare. Öncekiler ve tekrar eden kontrollerle 36 × 8.256 = 297.216 yazılımsal Vulkan karesi. Her işte dokuz, toplam 324 bozulmuş kontrol kopyası reddedildi. Sayısal bankalar ve diğer tüm işlemci sahneleri bu toplama dahil değil. Fiziksel donanım sonucu yok.

~~~text
527b14450380c4358eaf2a406790e674f7c19870688826f22016b79c072cdd66  evidence/lock-base.txt
e81cdaf3b478e2dbeab42d34af145cad5bd79660ccb743fc45b3493ff1759fab  evidence/lock-alt.txt
~~~

## Glint kaydında neden iki ayrı adres var?

İlk tekrarda `lockpaired.check` durdu. 32 koşulun bütün eski sayıları ve görüntü özetleri eşleşti. Olay dizisinin iki tepe kaydında V3’ün sıfır değerli konum işareti farklıydı. [Olay kodu](veil.py) herhangi bir yöntemde yeni adım görülünce tepe arıyor. V3 kendi karşılaştırmasında hep sıfır olduğu için eşitlikte ilk işlenen maske noktasını saklıyor. Eski yöntemlerle FP16 → RGB8, off2 adımında ilk olay koşul 4’te, Jasper eklendiğinde koşul 2’de. İkisinde de kare 12, x = 24, y = 7. İndisler sıfırdan başlıyor.

[Denetleyici](glintlock.py) her iki adresi bağımsız olarak sayımlardan ve maskeden hesaplıyor. Sıfır değerleri, iki adres, yöntem sırası ve değişmeyen eski ölçümler doğrulanıyor. Önceki grup görünümü yalnız bellekte kuruluyor. Olaysız pikselin sahte bir olay gibi değerlendirilmemesi için [testler](test_glintlock.py) yanlış adres, eski ölçüm değişikliği ve eksik yeni olay durumlarını ayrı reddediyor. Ham kayıt yeniden yazılmadı. Girdi üreteci ve olay eşikleri değişmedi.
