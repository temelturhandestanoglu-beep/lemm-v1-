# Çift geçiş · 22. seriyi tekrarlama

Komutlar tam depo kökünden başlar. Python 3, NumPy, SciPy ve Pillow gereklidir. [Temel kurulum](MERKEZ-REPLAY.md), [önceki deneyler](GLADE-REPLAY.md), [Mesa ve LLVM](LAVASTUDY.md). İndirilebilir arşivde araştırma betikleri ve kanıtlar var. Dokuz NVIDIA JPEG dosyası, derleyiciler ve oyun dosyaları ayrıca sağlanır. Yeniden ölçüm kayıt yazabildiği için tekrarları ayrı çalışma kopyasında yürütün.

## Kayıt denetimi

~~~sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
d=arastirma/sade-v4/odak
sha256sum -c arastirma/sade-v4/v3.sha256
python3 -B "$d/boughaudit.py"
python3 -B "$d/boughreport.py" Sade-V4-Cift-Gecis.html
python3 -B "$d/oraclebound.py" --check
python3 -B "$d/share.py"
init=$(mktemp -d)
python3 -B "$d/boughshader.py" "$init"
export LARCH_SOURCE="$init/larch_clean.comp"
for t in timing reference izlek/donanim; do
  (cd "arastirma/sade-v4/$t" && python3 -B -m unittest discover)
done
(
  cd "$d"
  python3 -B -c 'import os,unittest,test_occupancy; from pathlib import Path; test_occupancy.SOURCE=Path(os.environ["LARCH_SOURCE"]); unittest.main(module=None,argv=["unittest","discover"])'
  python3 -B -m unittest material_test
)
~~~

Ek olarak `python3 -B arastirma/sade-v4/odak/boughaudit.py --require-clean` çalıştırıldığında tüm eski denetimler de çalışır. Sonuçta dört adayın her birinde kayıtlı görüntü kaybı olduğu için durum kodu 1 beklenir. Salt durum kodu yeterli değil. Son satırda dört adayın reddedilme açıklaması bulunmalı. Eksik ölçüm veya bozuk dosya hatası bu sonuç yerine geçmez.

## Görüntülerden ve test dizilerinden tekrar

`DATA` dizininde orijinal dokuz görüntü, `V3DIR` içinde dondurulmuş V3 derlemesi olmalıdır. İki değişkeni de mutlak yol ile ayarlayın. Aşağıdaki `out` geçici çıktı içindir. Gerçek oyun ölçümü yapılmaz.

~~~sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 LP_NUM_THREADS=1
d=arastirma/sade-v4/odak
out=$(mktemp -d)
(
  cd "$d"
  python3 -B boughfit.py "$DATA"
  python3 -B branchfit.py --train "$DATA"
  python3 -B stills.py "$DATA" --candidate boughmodel.py --out evidence/stills_bough.json
  python3 -B material.py "$DATA" --candidate boughmodel.py --out evidence/material_bough.json
  python3 -B boughenergy.py "$DATA"
  python3 -B blind.py --candidate boughmodel.py --out evidence/blind_bough.json
  python3 -B lines.py --candidate boughmodel.py --out evidence/lines_bough.json
  python3 -B boughsteps.py --check
  python3 -B boughtransfer.py
  python3 -B boughprobe.py --rerun
  python3 -B boughage.py --rerun
  python3 -B boughjac.py --rerun --check
  python3 -B boughlong.py --rerun --jobs 1
  for p in chase glint driftwall fern ridge; do
    python3 -B boughpaired.py "$p" --rerun
  done
  python3 -B boughcanopy.py --rerun
  python3 -B boughprism.py --check
  python3 -B latticewall.py --check
  python3 -B forkedaxis.py --train "$DATA"
  python3 -B shiftband.py "$DATA"
  python3 -B shiftreach.py
  python3 -B regiontail.py "$DATA"
)
python3 -B "$d/cost.py" bough
python3 -B "$d/boughparity.py" --phase bough
for net in base alt; do EDIT="$net" OUT="$out" bash "$d/run.sh" "$V3DIR" bough; done
for net in base alt; do cmp "$out/bough-$net.txt" "$d/evidence/bough-$net.txt"; done
python3 -B "$d/boughaudit.py"
~~~

Boughparity yalnız sunum fonksiyonunun hesabını karşılaştırır. Tam işlem sırası için iki GitHub işi kullanıldı. Geçici yerel yakalamaları gerektiren deneyler sırasıyla [önceki iki geçiş](STILLPAIR.md), [yaş](PAIRAGE.md), [Bough yüzeyi](BOUGHSURFACE.md), [geçiş desteği](PAIRSUPPORT.md) ve [ışık uyumu](LIGHTCOHERENCE.md). Yüzey kaydında iki ağ için ayrı ayrı eski 24 ve yeni 60 CI satırı karşılaştırılır. Her ağda 12 V3 satırı ortak olduğundan benzersiz satır sayısı 72'dir.

## Deney sırası ve kimlikler

[Latticewall sahne girdisi](LATTICEWALL-SCENE.md) `b50d304`, sabit adaylar ve ölçüm tanımı `634448d3a288c0a9c5d1eaf28a2e0c775087aaaa`. [İki ağın CI işi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52071386931) `b49599b92238a033ad178e94738cdaed99a0f875` ile tetiklendi. [İlk ağ](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52071386931/job/161006798483) ve [ikinci ağ](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52071386931/job/161006798160) günlüklerinden 691'er satır alınarak zaman bilgileri çıkarıldı. Son satır sonu dahil iki dosya da işlerin hesapladığı SHA-256 değerlerini verdi.

~~~text
11e0d543cfb5d87fa1f4ce76d2e42888b6f336400f0df1ccf917790d3feeaa5d  evidence/bough-base.txt
d5feb10f9739bfa935dbf2ddc9c7cf7733a850c5db837fe727b0a6564fcf6b9d  evidence/bough-alt.txt
~~~

Toplam 22 seri ve 44 işte tekrarlanan kontroller dahil 363.264 yazılımsal Vulkan karesi. Bu seride 16.512 kare. Piksel bankaları, yerel tanılar ve CPU benzetimleri bu toplama eklenmedi. Eski sürücü deneyi için kaynak zinciri [20. seri](history20/) ve [21. seri](history21/) olarak korundu. Yeni sürücü betikleri [22. seri özetleriyle](evidence/lava_sources_22.json) doğrulanır.

[Loopshade](LOOPSHADE-SCENE.md) yalnız sonraki bağımsız sınavın girdisidir. Bu seride o sahnede aday puanı çıkarılmadı.

## Son denetimler

Beş grupta 5 + 10 + 9 + 710 + 8 = 742 test geçti. Bu toplu sayı Çift geçiş, ilk beşli ışık deneyi, bölge ve kod aralığı incelemelerini kapsar. 23. seri için sonradan eklenen tanılar bu toplama dahil değil. Sekiz V3 dosyasının SHA-256 özetleri korundu. `--require-clean` ile 44 ölçüm dosyasına dokuzar bozuk girdi uygulandı ve 396 bozuk kayıt reddedildi. Ardından dört adayın tümü için ayrı görüntü kayıpları bulundu. Bu nedenle komut beklenen durum kodu 1 ile bitti.

## Sonraki serinin ek tanıları

[İki girişin uzamsal düzeni](EXPOSUREPAIR.md) 768 ek yerel Vulkan karesini içeriyor. [Aydınlanma ile örtülmenin ayırt edilemediği örnekler](PRELIGHT.md) CPU üzerinde 16.384 sentetik çifti kullanıyor. İki deney 22. seri ölçümlerine eklenmez. Kayıtların denetimi aşağıdaki komutlarla yapılır.

~~~sh
cd arastirma/sade-v4/odak
python3 -B -m unittest test_exposurepair test_prelight
python3 -B prelight.py
~~~
