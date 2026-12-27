# 20. seri ve 21. seri tanılarını yeniden çalıştırma

Tam depo, Python 3, NumPy, SciPy ve Pillow kullanıldı. [Temel derleme](MERKEZ-REPLAY.md), [önceki deneyler](GROVE-REPLAY.md), [yerel Mesa ve LLVM sürümleri](LAVASTUDY.md). Komutlar depo kökünde başlar. Kayıt üretimi önceki ölçüm dosyalarını yazabileceği için tam tekrarı ayrı bir kopyada çalıştırın. Sabit görüntüler, derleyiciler ve oyun dosyaları arşivde bulunmuyor.

## Arşivin doğrulanması

~~~sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
d=arastirma/sade-v4/odak
sha256sum -c arastirma/sade-v4/v3.sha256
python3 -B "$d/crownaudit.py"
for t in timing reference izlek/donanim odak; do
  (cd "arastirma/sade-v4/$t" && python3 -B -m unittest discover)
done
(cd "$d" && python3 -B -m unittest material_test)
python3 -B "$d/oraclebound.py" --check
for t in share crownfit crownenergy crownprobe crownlong crownage fitmatched freshtrace lavastudy gateaudit roundpaths; do
  python3 -B "$d/$t.py"
done
python3 -B "$d/crownreport.py" Sade-V4-Yeni-Yuzey.html
~~~

Ayrı olarak `python3 -B arastirma/sade-v4/odak/crownaudit.py --require-clean` kayıp bulunduğunda 1 ile çıkmalı ve gerekçeyi bildirmeli. Bu komut eski zinciri de baştan doğrular. Arşivden sınanan sayısal sonuçlar gerçek oyun ve giriş gecikmesi ölçümü sayılmaz. [Çok koşullu donanım kontrolü](CAMPAIGN.md) ayrı girdilerle çalışır.

## Yeniden ölçüm

`DATA` dokuz orijinal JPEG’nin olduğu dizinin, `V3DIR` dondurulmuş V3 derlemesinin mutlak yoludur. Kaynak dışındaki geçici çıktı dizini kullanılmalı. Kullanılan yazılımsal Vulkan aygıtı llvmpipe, LLVM 20.1.2, 256 bit. Önceki sürücü karşılaştırmalarını koruyun.

~~~sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 LP_NUM_THREADS=1
d=arastirma/sade-v4/odak
out=$(mktemp -d)
(
  cd "$d"
  python3 -B crownfit.py "$DATA"
  python3 -B crowntrain.py "$DATA"
  python3 -B stills.py "$DATA" --candidate crownmodel.py --out evidence/stills_crown.json
  python3 -B material.py "$DATA" --candidate crownmodel.py --out evidence/material_crown.json
  python3 -B crownenergy.py "$DATA"
  python3 -B blind.py --candidate crownmodel.py --out evidence/blind_crown.json
  python3 -B lines.py --candidate crownmodel.py --out evidence/lines_crown.json
  python3 -B crownsteps.py --check
  python3 -B crowntransfer.py
  python3 -B crownprobe.py --rerun
  python3 -B crownage.py --rerun
  python3 -B crownlong.py --rerun --jobs 1
  for p in chase glint driftwall fern ridge; do
    python3 -B crownpaired.py "$p" --rerun
  done
  python3 -B canopy.py --check
  python3 -B test_canopy.py --case 45x30/30/fine/0/exact 45x30/30/fine/0/broken 36x24/30/fine/0/exact 36x24/30/fine/1/exact 36x24/45/fine/1/broken 45x30/45/fine/0/exact
  python3 -B roundpaths.py --rerun
  python3 -B wedgefit.py "$DATA"
)
python3 -B "$d/cost.py" crown
python3 -B "$d/crownparity.py" --phase crown
python3 -B "$d/crownknot.py"
for net in base alt; do EDIT="$net" OUT="$out" bash "$d/run.sh" "$V3DIR" crown; done
for net in base alt; do cmp "$out/crown-$net.txt" "$d/evidence/crown-$net.txt"; done
python3 -B "$d/crownshader.py" "$out/src"
python3 -B "$d/test_occupancy.py" --source "$out/src/larch_clean.comp"
python3 -B "$d/freshtrace.py" --clean "$out/src/larch_clean.comp" "$out/src/cedar_clean.comp"
python3 -B "$d/fitmatched.py" --fresh "$V3DIR" "$out/src/larch_clean.comp"
python3 -B "$d/freshgate.py" --fresh "$V3DIR" "$out/src"
python3 -B "$d/gateaudit.py" --write
python3 -B "$d/crownaudit.py"
~~~

## Kayıt kimlikleri

Canopy sahnesi `f3ee51a`, eğitim ve seçim `919e8dd`, sabit adaylar `d2490d88a6f2e2a8974b4b03fdf110912f3ef1c5`. [GitHub tekrarı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52060236856) iki işi de başarıyla bitirdi. [Base](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52060236856/job/160971335891) ve [alt](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52060236856/job/160971336375) için ayrı ayrı 691 satırlık tam ölçüm dosyası GitHub’ın yazdırdığı SHA-256 özetiyle karşılaştırıldı.

~~~text
346ae2f07036709c7a5035ebf5529a1f7bdeb5d7aa90868221bf7cfac91423a3  evidence/crown-base.txt
91d45a66693296205675939302c9d1ecb670a7889fbaf543c917e4c5c8a3dd75  evidence/crown-alt.txt
~~~

CI toplamı 20 seride 40 iş ve kontroller dahil 330.240 kare. Ayrı yerel tanılar, piksel aritmetiği ve işlemci simülasyonları toplamın dışında.
